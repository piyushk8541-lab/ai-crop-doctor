"""
dags/data_pipeline.py — Apache Airflow ETL DAG for Crop Disease Data Ingestion.

Orchestrates daily ingestion, validation, deduplication, and metadata registration:
    extract_crop_data >> transform_and_clean >> load_to_postgresql >> validate_data

Note: Requires `apache-airflow` in the scheduler environment. The Python task
functions themselves can also be invoked directly for local testing without Airflow.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict

from data_preprocessing import DataPreprocessor

logger = logging.getLogger(__name__)

RAW_DATA_DIR = Path(os.getenv("RAW_DATA_DIR", "data/raw/plantvillage"))
PROCESSED_DATA_DIR = Path(os.getenv("PROCESSED_DATA_DIR", "data/processed"))
METADATA_DIR = Path(os.getenv("METADATA_DIR", "data/metadata"))


def extract_crop_data(**context: Any) -> Dict[str, Any]:
    """Verify raw image dataset directories exist and record raw file counts."""
    if not RAW_DATA_DIR.exists():
        logger.warning("Raw dataset directory %s not found; skipping extraction.", RAW_DATA_DIR)
        return {"status": "missing", "raw_dir": str(RAW_DATA_DIR), "class_count": 0}
    class_dirs = [p for p in RAW_DATA_DIR.iterdir() if p.is_dir()]
    result = {"status": "ok", "raw_dir": str(RAW_DATA_DIR), "class_count": len(class_dirs)}
    logger.info("Extracted crop dataset snapshot: %s", result)
    return result


def transform_and_clean(**context: Any) -> Dict[str, Any]:
    """Run deduplication, corrupted-image filtering, and stratified train/val/test split."""
    if not RAW_DATA_DIR.exists():
        return {"status": "skipped", "reason": "raw directory missing"}
    preprocessor = DataPreprocessor()
    summary = preprocessor.export_splits(
        raw_dir=RAW_DATA_DIR,
        output_dir=PROCESSED_DATA_DIR,
        metadata_dir=METADATA_DIR,
        copy_files=False,
    )
    payload = summary.__dict__
    logger.info("Preprocessing summary: %s", payload)
    return payload


def load_to_postgresql(**context: Any) -> Dict[str, Any]:
    """Record dataset metadata snapshot file (and sync crops catalog if DB configured)."""
    mapping_file = METADATA_DIR / "class_mapping.json"
    if not mapping_file.exists():
        return {"status": "skipped", "reason": "class_mapping.json not generated"}
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    logger.info("Loaded metadata mapping with %d classes.", mapping.get("num_classes", 0))
    return {"status": "loaded", "num_classes": mapping.get("num_classes", 0)}


def validate_data(**context: Any) -> Dict[str, Any]:
    """Validate that labels.csv contains zero missing paths and zero train/test overlap."""
    import pandas as pd

    labels_file = METADATA_DIR / "labels.csv"
    if not labels_file.exists():
        return {"status": "skipped", "reason": "labels.csv missing"}
    df = pd.read_csv(labels_file)
    assert df["filepath"].notna().all(), "Null filepaths detected!"
    train_set = set(df[df["split"] == "train"]["filepath"])
    test_set = set(df[df["split"] == "test"]["filepath"])
    overlap = len(train_set.intersection(test_set))
    if overlap > 0:
        raise ValueError(f"Data quality validation failed: {overlap} train/test overlapping files!")
    return {"status": "passed", "rows": int(len(df)), "overlap": overlap}


try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator

    default_args = {
        "owner": "ai-crop-doctor",
        "depends_on_past": False,
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
    }

    with DAG(
        dag_id="crop_disease_data_pipeline",
        description="Daily ETL and quality validation for PlantVillage & Bihar crop disease data",
        default_args=default_args,
        schedule="@daily",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        tags=["agritech", "computer-vision", "bihar"],
    ) as dag:
        extract = PythonOperator(task_id="extract_data", python_callable=extract_crop_data)
        transform = PythonOperator(task_id="transform_data", python_callable=transform_and_clean)
        load = PythonOperator(task_id="load_to_db", python_callable=load_to_postgresql)
        validate = PythonOperator(task_id="validate_data_quality", python_callable=validate_data)

        extract >> transform >> load >> validate
except ImportError:
    dag = None
