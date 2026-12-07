"""Tests for data_preprocessing.py, baseline_ml.py, models/cnn_model.py, training/train.py, and dags/data_pipeline.py."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from baseline_ml import BaselineModel, extract_handcrafted_features
from dags import data_pipeline
from data_preprocessing import DataPreprocessor, parse_crop_and_disease
from models.cnn_model import CropDiseasePredictor, analyze_leaf_visuals
from training.train import create_synthetic_smoke_dataset, run_baseline_training


def test_parse_crop_and_disease() -> None:
    assert parse_crop_and_disease("Potato___Late_blight") == ("Potato", "Late blight")
    assert parse_crop_and_disease("Corn_(maize)___Northern_Leaf_Blight") == ("Corn (maize)", "Northern Leaf Blight")


def test_data_preprocessor_etl_dedup_corrupt_and_no_leakage(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    create_synthetic_smoke_dataset(raw_dir, samples_per_class=8, seed=7)

    # Inject an exact duplicate and a corrupted file
    sample_src = raw_dir / "Potato___Late_blight" / "sample_000.png"
    shutil.copy2(sample_src, raw_dir / "Potato___Late_blight" / "sample_000_dup.png")
    (raw_dir / "Tomato___healthy" / "corrupt.jpg").write_bytes(b"not-a-valid-image")

    prep = DataPreprocessor(image_size=(128, 128), random_state=42)
    raw_df = prep.load_data(raw_dir)
    assert len(raw_df) == 34

    clean_df, stats = prep.clean_data(raw_df)
    assert stats["corrupted_removed"] == 1
    assert stats["duplicates_removed"] == 1
    assert len(clean_df) == 32

    train_df, val_df, test_df = prep.split_data(clean_df, val_size=0.15, test_size=0.2)
    assert len(train_df) + len(val_df) + len(test_df) == 32
    assert set(train_df["filepath"]).isdisjoint(set(test_df["filepath"]))
    assert set(val_df["filepath"]).isdisjoint(set(test_df["filepath"]))

    # Verify resize + augmentation shape & normalization
    img = prep.load_rgb_image(sample_src)
    eval_arr = prep.preprocess_image(img, normalize=True)
    aug_arr = prep.augment_data(img, normalize=True)
    assert eval_arr.shape == (128, 128, 3)
    assert aug_arr.shape == (128, 128, 3)

    # Export splits & metadata
    summary = prep.export_splits(raw_dir, tmp_path / "processed", tmp_path / "meta", copy_files=False)
    assert summary.num_classes == 4
    mapping = json.loads((tmp_path / "meta" / "class_mapping.json").read_text(encoding="utf-8"))
    assert mapping["num_classes"] == 4


def test_baseline_ml_training_evaluation_and_persistence(tmp_path: Path) -> None:
    syn_dir = create_synthetic_smoke_dataset(tmp_path / "syn", samples_per_class=10, seed=11)
    out_dir = tmp_path / "out"
    report = run_baseline_training(syn_dir, out_dir, is_synthetic=True)

    assert report["is_synthetic_smoke_test"] is True
    assert (out_dir / "baseline_model.pkl").exists()
    assert (out_dir / "confusion_matrix_rf.png").exists()
    assert (out_dir / "evaluation_report.json").exists()
    assert "random_forest" in report["test_metrics"]
    assert 0.0 <= report["test_metrics"]["random_forest"]["macro_f1"] <= 1.0

    # Reload saved artifact and predict on single handcrafted vector
    loaded = BaselineModel.load(out_dir / "baseline_model.pkl")
    sample_img = np.asarray(Image.open(syn_dir / "Tomato___healthy" / "sample_000.png").convert("RGB"))
    feat = extract_handcrafted_features(sample_img)
    assert feat.shape == (71,)
    probs = loaded.predict_proba(feat.reshape(1, -1))
    assert np.isclose(probs.sum(), 1.0, atol=1e-4)


def test_predictor_inference_on_samples_and_unknown_rejection() -> None:
    predictor = CropDiseasePredictor()
    assert predictor.model_mode == "demo"

    expected = [
        ("data/samples/potato_late_blight.jpg", "Potato", "Potato___Late_blight"),
        ("data/samples/rice_leaf_blast.jpg", "Rice", "Rice___Leaf_Blast"),
        ("data/samples/tomato_early_blight.jpg", "Tomato", "Tomato___Early_blight"),
        ("data/samples/wheat_yellow_rust.jpg", "Wheat", "Wheat___Yellow_Rust"),
        ("data/samples/healthy_crop_leaf.jpg", "Tomato", "Tomato___healthy"),
    ]
    for path_str, crop, expected_key in expected:
        p = Path(path_str)
        if not p.exists():
            continue
        res = predictor.predict(p, crop_hint=crop)
        assert res["disease_key"] == expected_key
        assert res["is_demo_mode"] is True
        assert res["confidence"] <= 0.87
        assert "NOT a confirmed" in res["disclaimer_en"]
        assert len(res["top_predictions"]) == 3

    # Non-leaf blue card must be rejected as Unknown___Uncertain
    blue_card = np.full((224, 224, 3), [40, 80, 220], dtype=np.uint8)
    rejected = predictor.predict(blue_card)
    assert rejected["is_uncertain"] is True
    assert rejected["disease_key"] == "Unknown___Uncertain"
    assert rejected["requires_human_verification"] is True

    # Flat featureless green square (zero texture / extreme blur) must be rejected
    flat_green = np.full((224, 224, 3), [55, 130, 50], dtype=np.uint8)
    rejected_blur = predictor.predict(flat_green)
    assert rejected_blur["is_uncertain"] is True

    # Verify visual metrics helper keys
    vm = analyze_leaf_visuals(blue_card)
    assert vm["is_likely_plant"] is False


def test_airflow_dag_tasks_callable() -> None:
    # Ensure task functions execute cleanly even when raw PlantVillage isn't downloaded
    res = data_pipeline.extract_crop_data()
    assert res["status"] in {"ok", "missing"}
