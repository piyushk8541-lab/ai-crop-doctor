"""Verify Vercel FastAPI entrypoint discovery, TOML/JSON config, /tmp defaults, and lite fallbacks."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import numpy as np
from fastapi import FastAPI
from PIL import Image

import agents.farmer_advisory_agent as rag_mod
import models.cnn_model as cnn_mod
from backend.config import Settings


def test_root_main_exports_fastapi_app() -> None:
    from main import app

    assert isinstance(app, FastAPI)
    paths = {route.path for route in app.routes}
    assert "/api/v1/health" in paths
    assert "/api/v1/detect-disease" in paths
    assert "/api/v1/monitor-field" in paths
    assert "/api/v1/ask-advisory" in paths


def test_pyproject_and_vercel_json_valid() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["vercel"]["entrypoint"] == "main:app"
    deps = [d.lower() for d in pyproject["project"]["dependencies"]]
    for required in ("fastapi", "sqlalchemy", "pillow", "numpy", "faiss-cpu", "langgraph"):
        assert any(d.startswith(required) for d in deps), f"Missing {required} in pyproject.toml"

    vercel_cfg = json.loads(Path("vercel.json").read_text(encoding="utf-8"))
    assert "main.py" in vercel_cfg["functions"]


def test_vercel_env_uses_tmp_storage_defaults(monkeypatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)
    cfg = Settings(_env_file=None)
    assert cfg.database_url == "sqlite:////tmp/crop_doctor.db"
    assert cfg.upload_dir == "/tmp/crop_doctor_uploads"


def test_pillow_leaf_fallback_and_lite_tfidf_fallback(monkeypatch) -> None:
    # Exercise pure Pillow/NumPy visual analyzer (used on Vercel without OpenCV)
    monkeypatch.setattr(cnn_mod, "HAS_CV2", False)
    predictor = cnn_mod.CropDiseasePredictor(checkpoint_path="models/checkpoints/nonexistent.pth")

    sample_cases = [
        ("data/samples/potato_late_blight.jpg", "Potato", "Potato___Late_blight"),
        ("data/samples/rice_leaf_blast.jpg", "Rice", "Rice___Leaf_Blast"),
        ("data/samples/tomato_early_blight.jpg", "Tomato", "Tomato___Early_blight"),
        ("data/samples/wheat_yellow_rust.jpg", "Wheat", "Wheat___Yellow_Rust"),
        ("data/samples/healthy_crop_leaf.jpg", "Tomato", "Tomato___healthy"),
    ]
    for path, hint, expected in sample_cases:
        res = predictor.predict(Image.open(path).convert("RGB"), crop_hint=hint)
        assert res["disease_key"] == expected, f"Pillow fallback mismatch for {path}: got {res['disease_key']} ({res['confidence']})"

    # Non-leaf & flat blur still rejected
    blue = Image.fromarray(np.full((256, 256, 3), [30, 80, 220], dtype=np.uint8))
    assert predictor.predict(blue)["is_uncertain"] is True
    blur = Image.fromarray(np.full((256, 256, 3), [60, 145, 65], dtype=np.uint8))
    assert predictor.predict(blur, crop_hint="Tomato")["is_uncertain"] is True

    # Exercise pure NumPy _LiteTfidfVectorizer + FAISS (used on Vercel without scikit-learn)
    monkeypatch.setattr(rag_mod, "HAS_SKLEARN", False)
    agent = rag_mod.FarmerAdvisoryAgent(knowledge_base_path="data/knowledge_base/bihar_icar_knowledge.json")
    assert agent.get_status()["vector_backend"] == "faiss"
    ans_hi = agent.query("आलू में पछेती झुलसा से बचाव कैसे करें?", language="hi", district="Nalanda")
    assert any("potato-late-blight" in s["doc_id"] for s in ans_hi["sources"])
    ans_en = agent.query("How to identify wheat yellow rust in Bihar?", language="en", district="Samastipur")
    assert any("wheat-yellow-rust" in s["doc_id"] for s in ans_en["sources"])
