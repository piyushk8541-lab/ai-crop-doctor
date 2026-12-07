"""Tests for bilingual FAISS RAG (FarmerAdvisoryAgent) and 5-agent LangGraph (CropMonitoringSystem)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from agents.crop_monitoring_system import CropMonitoringSystem
from agents.farmer_advisory_agent import FarmerAdvisoryAgent, chunk_text, detect_language
from agents.weather_service import WeatherService, compute_disease_risks


def test_chunk_text_and_language_detection() -> None:
    long_text = " ".join(f"Sentence number {i} discusses Bihar crop IPM guidance." for i in range(30))
    chunks = chunk_text(long_text, chunk_size=220, overlap=40)
    assert len(chunks) >= 3
    assert detect_language("आलू में पछेती झुलसा का बचाव कैसे करें?") == "hi"
    assert detect_language("How do I prevent rice leaf blast in Bihar?") == "en"
    assert detect_language("hello", preferred="hindi") == "hi"


def test_rag_bilingual_retrieval_and_safety() -> None:
    agent = FarmerAdvisoryAgent(use_hf_embeddings=False)
    status = agent.get_status()
    assert status["documents_indexed"] >= 10
    assert status["chunks_indexed"] >= status["documents_indexed"]
    assert status["vector_backend"] == "faiss"

    # Hindi query about Potato Late Blight
    hi_res = agent.query("आलू में पछेती झुलसा के लक्षण और रोकथाम बताएं", district="Nalanda")
    assert hi_res["language"] == "hi"
    assert hi_res["needs_clarification"] is False
    assert any("potato-late-blight" in s["doc_id"] for s in hi_res["sources"])
    assert "ICAR" in hi_res["sources"][0]["source"]

    # English query about Wheat Yellow Rust
    en_res = agent.query("How can I tell wheat yellow rust apart from yellowing?", language="en", district="Samastipur")
    assert en_res["language"] == "en"
    assert any("wheat-yellow-rust" in s["doc_id"] for s in en_res["sources"])

    # Dosage safety query must trigger safety notice & never give fabricated ml/L figure
    dose_res = agent.query("What exact fungicide dosage in ml per litre should I spray on potato?", language="en")
    assert dose_res["dosage_safety_triggered"] is True
    assert "CIBRC" in dose_res["answer"] or "KVK" in dose_res["answer"]
    assert "1800-180-1551" in dose_res["answer"]

    # Vague query asks for missing crop/location/symptoms
    vague_res = agent.query("नमस्ते, मेरी फसल खराब हो रही है")
    assert vague_res["needs_clarification"] is True
    assert "फसल का नाम" in vague_res["answer"]

    # Dynamic knowledge ingestion updates vector store immediately
    agent.add_knowledge(
        {
            "doc_id": "test-makhana-darbhanga",
            "crop": "Makhana",
            "crop_hi": "मखाना",
            "title": "Darbhanga Makhana Leaf Spot Care",
            "title_hi": "दरभंगा मखाना पत्ती धब्बा देखभाल",
            "source": "ICAR-NRC on Makhana, Darbhanga",
            "keywords": ["makhana", "मखाना", "darbhanga", "gorgon nut"],
            "content_en": "Maintain clean pond water depth and contact ICAR-NRC for Makhana Darbhanga for verified leaf blight guidance.",
            "content_hi": "तालाब में स्वच्छ जल स्तर रखें और मखाना रोग हेतु ICAR-NRC दरभंगा से संपर्क करें।",
        }
    )
    mk_res = agent.query("makhana leaf spot in darbhanga", language="en")
    assert mk_res["sources"][0]["doc_id"] == "test-makhana-darbhanga"


def test_weather_service_offline_baseline_and_risk_scoring() -> None:
    ws = WeatherService(allow_network=False)
    nalanda = ws.get_district_weather("Nalanda")
    assert nalanda["district"] == "Nalanda"
    assert nalanda["is_live"] is False
    assert len(nalanda["disease_risks"]) == 4
    assert len(nalanda["forecast"]) == 5

    cool_humid_risks = compute_disease_risks(temp_c=16.0, humidity=90.0, rain_mm=3.0)
    assert cool_humid_risks[0]["risk_level"] == "high"


def test_langgraph_5_agent_monitoring_confident_and_uncertain_routes(tmp_path: Path) -> None:
    system = CropMonitoringSystem(weather_service=WeatherService(allow_network=False))

    # 1. Confident disease route (Potato Late Blight sample)
    sample = Path("data/samples/potato_late_blight.jpg")
    res = system.run(sample, crop_hint="Potato", district="Nalanda", language="hi")
    agent_ids = [t["agent_id"] for t in res["agent_trace"]]
    assert agent_ids == [
        "agent_1_image_analysis",
        "agent_2_disease_classification",
        "agent_3_weather_monitoring",
        "agent_4_agricultural_advisory",
        "agent_5_farmer_notification",
    ]
    assert res["is_uncertain"] is False
    assert res["requires_human_verification"] is True
    assert res["should_create_alert"] is True
    assert res["notification"]["delivery_status"] == "held_for_human_verification"

    # 2. Uncertain / non-leaf conditional route
    non_leaf_path = tmp_path / "blue_wall.jpg"
    Image.fromarray(np.full((224, 224, 3), [30, 75, 210], dtype=np.uint8)).save(non_leaf_path)
    unc_res = system.run(non_leaf_path, crop_hint="auto", district="Patna", language="en")
    unc_ids = [t["agent_id"] for t in unc_res["agent_trace"]]
    assert "agent_4_uncertain_advisory" in unc_ids
    assert unc_res["is_uncertain"] is True
    assert unc_res["requires_human_verification"] is True
    assert "Do NOT Apply" in unc_res["advisory_text"]

    # 3. Missing/invalid image bypasses classification cleanly
    err_res = system.run(tmp_path / "does_not_exist.jpg", district="Patna", language="en")
    assert err_res["image_valid"] is False
    assert err_res["agent_trace"][-1]["agent_id"] == "agent_5_farmer_notification"
    assert len(err_res["errors"]) >= 1
