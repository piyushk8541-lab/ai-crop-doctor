"""
backend/config.py — Environment-driven configuration using Pydantic Settings.
Never hardcodes real API keys; safe defaults are provided for local MVP development.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_upload_dir() -> str:
    return "/tmp/crop_doctor_uploads" if os.getenv("VERCEL") else "data/uploads"


def _default_database_url() -> str:
    return "sqlite:////tmp/crop_doctor.db" if os.getenv("VERCEL") else "sqlite:///./data/crop_doctor.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Crop Doctor API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    app_debug: bool = False
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    # Security
    secret_key: str = "dev-only-insecure-secret-change-in-production-32chars"
    access_token_expire_minutes: int = 720
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 120

    # Uploads
    max_upload_size_mb: int = 10
    upload_dir: str = Field(default_factory=_default_upload_dir)
    sample_dir: str = "data/samples"

    # Database (PostgreSQL in prod/Docker; SQLite fallback — uses /tmp on read-only Vercel FS)
    database_url: str = Field(default_factory=_default_database_url)

    # ML Model
    model_backbone: str = "resnet50"
    model_checkpoint_path: str = "models/checkpoints/best_model.pth"
    class_mapping_path: str = "data/metadata/class_mapping.json"
    confidence_threshold: float = 0.55
    unknown_entropy_threshold: float = 2.1

    # RAG / LLM
    knowledge_base_path: str = "data/knowledge_base/bihar_icar_knowledge.json"
    use_hf_embeddings: bool = False
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Weather
    weather_offline_only: bool = False
    weather_timeout_seconds: float = 2.0

    # Demo Seeding (disable in production with SEED_DEMO_DATA=false)
    seed_demo_data: bool = True
    demo_admin_email: str = "admin@cropdoctor.in"
    demo_admin_password: str = "AdminCrop@2026"
    demo_farmer_email: str = "ramesh.bihar@cropdoctor.in"
    demo_farmer_password: str = "Kisan@2026"

    @property
    def cors_origins_list(self) -> List[str]:
        raw = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return raw if raw else ["http://localhost:3000"]

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_size_mb) * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def sample_path(self) -> Path:
        return Path(self.sample_dir)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
