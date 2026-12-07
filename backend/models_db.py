"""
backend/models_db.py — SQLAlchemy 2.0 ORM Models mirroring `database/schema.sql`.

Tables:
1. farmers
2. crops
3. fields
4. disease_detections
5. advisories
6. alerts
7. knowledge_documents
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Farmer(Base):
    __tablename__ = "farmers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="farmer", index=True)
    district: Mapped[str] = mapped_column(String(80), nullable=False, default="Patna", index=True)
    state: Mapped[str] = mapped_column(String(80), nullable=False, default="Bihar")
    # Privacy: store rounded coarse district-level coordinates (2 decimal places ~1.1km)
    location_lat: Mapped[Optional[float]] = mapped_column(Numeric(6, 2), nullable=True)
    location_lng: Mapped[Optional[float]] = mapped_column(Numeric(7, 2), nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="hi")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    fields: Mapped[list["Field"]] = relationship("Field", back_populates="farmer", cascade="all, delete-orphan")


class Crop(Base):
    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), nullable=False)
    name_hi: Mapped[str] = mapped_column(String(80), nullable=False)
    scientific_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    season: Mapped[str] = mapped_column(String(40), nullable=False, default="Kharif/Rabi")
    major_districts: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Field(Base):
    __tablename__ = "fields"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    area_hectares: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    crop_type: Mapped[str] = mapped_column(String(60), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False, default="Patna")
    boundary_geojson: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sowing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    farmer: Mapped["Farmer"] = relationship("Farmer", back_populates="fields")


class DiseaseDetection(Base):
    __tablename__ = "disease_detections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    field_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True, index=True
    )
    crop_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="SET NULL"), nullable=True
    )
    crop_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Unknown")
    district: Mapped[str] = mapped_column(String(80), nullable=False, default="Patna")
    disease_key: Mapped[str] = mapped_column(String(120), nullable=False)
    disease_name: Mapped[str] = mapped_column(String(160), nullable=False)
    disease_name_hi: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown", index=True)
    is_uncertain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, default="v1.0-demo")
    image_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    symptoms_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    symptoms_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    treatment_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    treatment_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    prevention_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    prevention_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    top_predictions_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visual_metrics_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    citations_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weather_context_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    agent_trace_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_human_verification: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="auto", index=True)
    verified_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True
    )
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class Advisory(Base):
    __tablename__ = "advisories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    detection_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("disease_detections.id", ondelete="SET NULL"), nullable=True
    )
    crop_context: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    district: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="hi")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    needs_clarification: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    llm_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="verified_local_rag")
    sources_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("idx_alerts_unread_sent", "is_read", "sent_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    detection_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("disease_detections.id", ondelete="SET NULL"), nullable=True
    )
    district: Mapped[str] = mapped_column(String(80), nullable=False, default="Patna", index=True)
    crop_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title_en: Mapped[str] = mapped_column(String(180), nullable=False)
    title_hi: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    message_en: Mapped[str] = mapped_column(Text, nullable=False)
    message_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="moderate")
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="in_app")
    requires_human_verification: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    doc_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    crop: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    crop_hi: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    disease_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    title_en: Mapped[str] = mapped_column(String(220), nullable=False)
    title_hi: Mapped[Optional[str]] = mapped_column(String(220), nullable=True)
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(80), nullable=False, default="ICAR / Government")
    region: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, default="Bihar")
    keywords_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content_en: Mapped[str] = mapped_column(Text, nullable=False)
    content_hi: Mapped[str] = mapped_column(Text, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
