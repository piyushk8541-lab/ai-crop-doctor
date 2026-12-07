"""Pytest fixtures configuring isolated temporary SQLite DB and uploads folder."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_crop_doctor.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("WEATHER_OFFLINE_ONLY", "true")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "200")
    monkeypatch.setenv("SEED_DEMO_DATA", "true")
    monkeypatch.setenv("SECRET_KEY", "pytest-super-secret-signing-key-32-chars-min")

    from backend import config, db, main

    config.reset_settings_cache()
    db.configure_database(f"sqlite:///{db_file}")

    app = main.create_app()
    with TestClient(app) as test_client:
        yield test_client

    config.reset_settings_cache()
