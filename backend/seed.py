"""
backend/seed.py — Idempotent startup seeding for Bihar crops, verified RAG corpus,
and optional MVP demonstration accounts / sample screening history / weather alerts.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models_db import (
    Advisory,
    Alert,
    Crop,
    DiseaseDetection,
    Farmer,
    Field,
    KnowledgeDocument,
)
from backend.security import hash_password
from models.disease_catalog import BIHAR_DISTRICTS, get_disease_info

logger = logging.getLogger(__name__)

BIHAR_CROPS_SEED = [
    {
        "code": "rice",
        "name_en": "Rice (Paddy)",
        "name_hi": "धान",
        "scientific_name": "Oryza sativa",
        "season": "Kharif",
        "major_districts": "Rohtas, Kaimur, Purnia, Darbhanga, Gaya, Patna",
        "description_en": "Primary staple kharif crop across Bihar Gangetic plains.",
        "description_hi": "बिहार के मैदानी क्षेत्रों की प्रमुख खरीफ खाद्यान्न फसल।",
    },
    {
        "code": "wheat",
        "name_en": "Wheat",
        "name_hi": "गेहूँ",
        "scientific_name": "Triticum aestivum",
        "season": "Rabi",
        "major_districts": "Rohtas, Bhojpur, Patna, Saran, East Champaran",
        "description_en": "Major rabi cereal crop monitored for yellow & brown rust.",
        "description_hi": "प्रमुख रबी अनाज फसल, पीला रतुआ के प्रति निगरानी आवश्यक।",
    },
    {
        "code": "potato",
        "name_en": "Potato",
        "name_hi": "आलू",
        "scientific_name": "Solanum tuberosum",
        "season": "Rabi",
        "major_districts": "Nalanda, Patna, Vaishali, Samastipur, Saran",
        "description_en": "High-value winter tuber crop sensitive to late blight in fog.",
        "description_hi": "प्रमुख सर्दकालीन फसल, कोहरे में पछेती झुलसा से सुरक्षा आवश्यक।",
    },
    {
        "code": "tomato",
        "name_en": "Tomato",
        "name_hi": "टमाटर",
        "scientific_name": "Solanum lycopersicum",
        "season": "Rabi/Kharif",
        "major_districts": "Patna, Nalanda, Vaishali, Bhagalpur, Gaya",
        "description_en": "Key smallholder vegetable crop across Bihar peri-urban belts.",
        "description_hi": "बिहार के छोटे किसानों की प्रमुख सब्जी फसल।",
    },
    {
        "code": "maize",
        "name_en": "Maize",
        "name_hi": "मक्का",
        "scientific_name": "Zea mays",
        "season": "Rabi/Kharif",
        "major_districts": "Purnia, Katihar, Khagaria, Begusarai, Samastipur",
        "description_en": "Leading rabi maize producer belt across Kosi & Seemanchal.",
        "description_hi": "कोसी व सीमांचल क्षेत्र की प्रमुख मक्का फसल।",
    },
    {
        "code": "litchi",
        "name_en": "Litchi",
        "name_hi": "लीची",
        "scientific_name": "Litchi chinensis",
        "season": "Perennial",
        "major_districts": "Muzaffarpur, Vaishali, Samastipur, East Champaran",
        "description_en": "GI-tagged Shahi Litchi orchards of North Bihar.",
        "description_hi": "उत्तर बिहार की प्रसिद्ध जीआई-टैग शाही लीची।",
    },
]


def seed_database(db: Session, kb_path: Path, sample_dir: Path) -> None:
    settings = get_settings()

    # 1. Seed Bihar crops catalog
    for item in BIHAR_CROPS_SEED:
        existing = db.scalar(select(Crop).where(Crop.code == item["code"]))
        if not existing:
            db.add(Crop(**item))
    db.flush()

    # 2. Sync verified knowledge base documents from JSON into DB
    if kb_path.exists():
        raw_docs: List[Dict[str, Any]] = json.loads(kb_path.read_text(encoding="utf-8"))
        for doc in raw_docs:
            doc_key = str(doc["doc_id"])
            if not db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == doc_key)):
                db.add(
                    KnowledgeDocument(
                        doc_key=doc_key,
                        crop=doc.get("crop", "General"),
                        crop_hi=doc.get("crop_hi", doc.get("crop", "सामान्य")),
                        disease_key=doc.get("disease_key"),
                        title_en=doc.get("title", doc_key),
                        title_hi=doc.get("title_hi", doc.get("title", doc_key)),
                        source=doc.get("source", "ICAR"),
                        source_url=doc.get("source_url", ""),
                        source_type=doc.get("source_type", "ICAR / Government"),
                        region=doc.get("region", "Bihar"),
                        keywords_json=json.dumps(doc.get("keywords", []), ensure_ascii=False),
                        content_en=doc.get("content_en", ""),
                        content_hi=doc.get("content_hi", ""),
                        is_verified=bool(doc.get("verified", True)),
                    )
                )
    db.flush()

    if not settings.seed_demo_data:
        db.commit()
        return

    # 3. Seed demo admin / KVK agronomist & demo Bihar farmer account
    admin = db.scalar(select(Farmer).where(Farmer.email == settings.demo_admin_email.lower()))
    if not admin:
        admin = Farmer(
            name="Dr. Ananya Verma (KVK Agronomist)",
            email=settings.demo_admin_email.lower(),
            phone="+91-9431001122",
            password_hash=hash_password(settings.demo_admin_password),
            role="admin",
            district="Patna",
            state="Bihar",
            location_lat=BIHAR_DISTRICTS["Patna"]["lat"],
            location_lng=BIHAR_DISTRICTS["Patna"]["lng"],
            language="hi",
        )
        db.add(admin)

    farmer = db.scalar(select(Farmer).where(Farmer.email == settings.demo_farmer_email.lower()))
    if not farmer:
        farmer = Farmer(
            name="रमेश कुमार (Ramesh Kumar)",
            email=settings.demo_farmer_email.lower(),
            phone="+91-9835044512",
            password_hash=hash_password(settings.demo_farmer_password),
            role="farmer",
            district="Nalanda",
            state="Bihar",
            location_lat=BIHAR_DISTRICTS["Nalanda"]["lat"],
            location_lng=BIHAR_DISTRICTS["Nalanda"]["lng"],
            language="hi",
        )
        db.add(farmer)
    db.flush()

    # 4. Seed sample farmer fields if none exist
    if db.scalar(select(Field.id).limit(1)) is None:
        potato_crop = db.scalar(select(Crop).where(Crop.code == "potato"))
        wheat_crop = db.scalar(select(Crop).where(Crop.code == "wheat"))
        rice_crop = db.scalar(select(Crop).where(Crop.code == "rice"))
        db.add_all(
            [
                Field(
                    farmer_id=farmer.id,
                    crop_id=potato_crop.id if potato_crop else None,
                    name="उत्तरी प्लॉट — आलू (North Potato Plot)",
                    area_hectares=0.85,
                    crop_type="Potato",
                    district="Nalanda",
                ),
                Field(
                    farmer_id=farmer.id,
                    crop_id=wheat_crop.id if wheat_crop else None,
                    name="नहर किनारे — गेहूँ (Canal Wheat Field)",
                    area_hectares=1.20,
                    crop_type="Wheat",
                    district="Patna",
                ),
                Field(
                    farmer_id=farmer.id,
                    crop_id=rice_crop.id if rice_crop else None,
                    name="दक्षिणी खेत — धान (South Paddy Plot)",
                    area_hectares=1.45,
                    crop_type="Rice",
                    district="Rohtas",
                ),
            ]
        )
    db.flush()

    # 5. Seed initial sample screening history (clearly tagged model_mode='demo')
    if db.scalar(select(DiseaseDetection.id).limit(1)) is None:
        now = datetime.now(timezone.utc)
        demo_entries = [
            (
                "potato_late_blight.jpg",
                "Potato___Late_blight",
                "Potato",
                "Nalanda",
                0.70,
                "high",
                True,
                "pending",
                {"healthy_green_pct": 82.2, "chlorosis_yellow_pct": 3.1, "necrosis_lesion_pct": 6.2, "gray_white_patch_pct": 8.8, "estimated_damaged_pct": 16.8, "sharpness_score": 70.6, "vegetation_coverage_pct": 45.0},
                timedelta(hours=5),
            ),
            (
                "wheat_yellow_rust.jpg",
                "Wheat___Yellow_Rust",
                "Wheat",
                "Samastipur",
                0.85,
                "high",
                True,
                "pending",
                {"healthy_green_pct": 65.3, "chlorosis_yellow_pct": 32.6, "necrosis_lesion_pct": 0.0, "gray_white_patch_pct": 0.5, "estimated_damaged_pct": 33.1, "sharpness_score": 96.2, "vegetation_coverage_pct": 82.0},
                timedelta(days=1, hours=3),
            ),
            (
                "tomato_early_blight.jpg",
                "Tomato___Early_blight",
                "Tomato",
                "Patna",
                0.84,
                "moderate",
                False,
                "verified",
                {"healthy_green_pct": 72.1, "chlorosis_yellow_pct": 10.3, "necrosis_lesion_pct": 13.8, "gray_white_patch_pct": 0.2, "estimated_damaged_pct": 24.3, "sharpness_score": 75.2, "vegetation_coverage_pct": 46.0},
                timedelta(days=2, hours=7),
            ),
            (
                "rice_leaf_blast.jpg",
                "Rice___Leaf_Blast",
                "Rice",
                "Rohtas",
                0.83,
                "high",
                True,
                "verified",
                {"healthy_green_pct": 72.0, "chlorosis_yellow_pct": 15.6, "necrosis_lesion_pct": 1.3, "gray_white_patch_pct": 10.7, "estimated_damaged_pct": 26.0, "sharpness_score": 95.8, "vegetation_coverage_pct": 79.0},
                timedelta(days=4),
            ),
            (
                "healthy_crop_leaf.jpg",
                "Tomato___healthy",
                "Tomato",
                "Vaishali",
                0.85,
                "healthy",
                False,
                "auto",
                {"healthy_green_pct": 86.7, "chlorosis_yellow_pct": 5.3, "necrosis_lesion_pct": 1.6, "gray_white_patch_pct": 0.5, "estimated_damaged_pct": 7.3, "sharpness_score": 98.5, "vegetation_coverage_pct": 49.0},
                timedelta(days=6),
            ),
        ]
        for fname, dkey, crop, district, conf, sev, req_human, vstatus, metrics, ago in demo_entries:
            if not (sample_dir / fname).exists():
                continue
            info = get_disease_info(dkey, crop_hint=crop)
            top_preds = [
                {
                    "disease_key": dkey,
                    "disease_name": info["name_en"],
                    "disease_name_hi": info["name_hi"],
                    "crop": info["crop_en"],
                    "confidence": conf,
                }
            ]
            citations = [
                {
                    "doc_id": f"seed-{dkey.lower()}",
                    "title": info["name_en"],
                    "source": info["source"],
                    "source_url": info["source_url"],
                    "relevance": 0.92,
                }
            ]
            db.add(
                DiseaseDetection(
                    farmer_id=farmer.id,
                    crop_name=info["crop_en"],
                    district=district,
                    disease_key=dkey,
                    disease_name=info["name_en"],
                    disease_name_hi=info["name_hi"],
                    confidence=conf,
                    severity=sev,
                    is_uncertain=False,
                    model_mode="demo",
                    model_version="v1.0-demo-visual",
                    image_filename=fname,
                    image_url=f"/api/v1/samples/{fname}",
                    symptoms_en=info["symptoms_en"],
                    symptoms_hi=info["symptoms_hi"],
                    treatment_en=info["treatment_en"],
                    treatment_hi=info["treatment_hi"],
                    prevention_en=info["prevention_en"],
                    prevention_hi=info["prevention_hi"],
                    top_predictions_json=json.dumps(top_preds, ensure_ascii=False),
                    visual_metrics_json=json.dumps(metrics, ensure_ascii=False),
                    citations_json=json.dumps(citations, ensure_ascii=False),
                    requires_human_verification=req_human,
                    verification_status=vstatus,
                    verified_by=admin.id if vstatus == "verified" else None,
                    verification_notes="Sample MVP record verified against ICAR visual guide." if vstatus == "verified" else None,
                    verified_at=(now - ago + timedelta(hours=2)) if vstatus == "verified" else None,
                    detected_at=now - ago,
                )
            )
    db.flush()

    # 6. Seed Bihar weather & crop disease risk alerts
    if db.scalar(select(Alert.id).limit(1)) is None:
        now = datetime.now(timezone.utc)
        db.add_all(
            [
                Alert(
                    farmer_id=farmer.id,
                    district="Nalanda",
                    crop_name="Potato",
                    alert_type="weather_disease_risk",
                    title_en="High Late Blight Risk in Nalanda Potato Belt",
                    title_hi="नालंदा आलू क्षेत्र में पछेती झुलसा का उच्च खतरा",
                    message_en="Morning humidity (~84%) and cool fog (18.8°C) favor Phytophthora infestans. Inspect lower & border leaves daily and avoid evening irrigation. Verify any fungicide spray with KVK Harnaut.",
                    message_hi="सुबह अधिक नमी (~84%) और ठंडा कोहरा (18.8°C) पछेती झुलसा के लिए अनुकूल है। रोजाना पत्तियों की जाँच करें और शाम को सिंचाई न करें। छिड़काव से पहले KVK हरनौत से संपर्क करें।",
                    severity="high",
                    channel="in_app",
                    requires_human_verification=True,
                    is_read=False,
                    sent_at=now - timedelta(hours=2),
                ),
                Alert(
                    farmer_id=farmer.id,
                    district="Samastipur",
                    crop_name="Wheat",
                    alert_type="field_monitoring_escalation",
                    title_en="Suspected Wheat Yellow Rust — KVK Review Pending",
                    title_hi="गेहूँ में संभावित पीला रतुआ — KVK समीक्षा लंबित",
                    message_en="Sample screening flagged stripe-like yellowing in Samastipur. Check with finger-rub test for yellow dust and await RPCAU Pusa / KVK Birauli confirmation before village-level spraying.",
                    message_hi="समस्तीपुर में गेहूँ की पत्ती पर पीली धारियाँ चिन्हित हुईं। उँगली से हल्दी जैसे पाउडर की जाँच करें व छिड़काव से पहले RPCAU पूसा / KVK बिरौली से पुष्टि कराएं।",
                    severity="high",
                    channel="in_app_and_kvk_queue",
                    requires_human_verification=True,
                    is_read=False,
                    sent_at=now - timedelta(hours=11),
                ),
                Alert(
                    farmer_id=farmer.id,
                    district="Purnia",
                    crop_name="Maize",
                    alert_type="weather_advisory",
                    title_en="Heavy Dew Advisory for Seemanchal Rabi Maize",
                    title_hi="सीमांचल रबी मक्का हेतु भारी ओस सलाह",
                    message_en="Relative humidity ~86% in Purnia. Scout lower maize leaves for cigar-shaped Turcicum leaf blight lesions and ensure proper field drainage.",
                    message_hi="पूर्णिया में नमी ~86% है। मक्का की निचली पत्तियों पर सिगार जैसे झुलसा धब्बों की निगरानी करें और जल निकासी बनाए रखें।",
                    severity="moderate",
                    channel="in_app",
                    requires_human_verification=False,
                    is_read=False,
                    sent_at=now - timedelta(days=1),
                ),
                Alert(
                    farmer_id=farmer.id,
                    district="Patna",
                    crop_name="Tomato",
                    alert_type="preventive_reminder",
                    title_en="Weekly IPM Scouting Reminder — Patna",
                    title_hi="साप्ताहिक फसल निगरानी अनुस्मारक — पटना",
                    message_en="Check yellow sticky traps for whitefly activity in tomato plots and inspect leaf undersides early morning. Toll-free Kisan Call Centre: 1800-180-1551.",
                    message_hi="टमाटर के खेतों में सफेद मक्खी के लिए पीले चिपचिपे जाल और पत्तियों की निचली सतह की सुबह जाँच करें। किसान कॉल सेंटर: 1800-180-1551।",
                    severity="low",
                    channel="in_app",
                    requires_human_verification=False,
                    is_read=True,
                    sent_at=now - timedelta(days=2),
                ),
            ]
        )

    # 7. Seed one sample Hindi Q&A record
    if db.scalar(select(Advisory.id).limit(1)) is None:
        db.add(
            Advisory(
                farmer_id=farmer.id,
                crop_context="Potato",
                district="Nalanda",
                question="आलू में पछेती झुलसा से बचाव के लिए क्या करें?",
                answer=(
                    "प्रमाणित रोग-मुक्त बीज कंद चुनें, समय पर मिट्टी चढ़ाएं, जल निकासी सही रखें और घने कोहरे (नमी >80%) के समय "
                    "अधिक सिंचाई से बचें। रोग के धब्बे दिखने पर तुरंत जिला KVK हरनौत या किसान कॉल सेंटर (1800-180-1551) से "
                    "पुष्टि कराकर ही CIBRC अनुमोदित फफूंदनाशी का लेबल अनुसार उपयोग करें।"
                ),
                language="hi",
                confidence=0.89,
                needs_clarification=False,
                llm_mode="verified_local_rag",
                sources_json=json.dumps(
                    [
                        {
                            "doc_id": "icar-cpri-potato-late-blight",
                            "title": "आलू का पछेती झुलसा — बिहार कृषि सलाह",
                            "source": "ICAR-CPRI Shimla & RPCAU Pusa, Samastipur (Bihar)",
                            "source_url": "https://cpri.icar.gov.in/",
                            "relevance": 0.94,
                        }
                    ],
                    ensure_ascii=False,
                ),
            )
        )

    db.commit()
    logger.info("Seeded AI Crop Doctor database cleanly.")
