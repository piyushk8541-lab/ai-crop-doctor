"""
backend/schemas.py — Pydantic v2 Request & Response Schemas with strict validation.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Auth & User Schemas
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=24)
    district: str = Field(default="Patna", max_length=80)
    language: str = Field(default="hi", pattern="^(hi|en|hindi|english)$")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please provide a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserProfile(BaseModel):
    id: int
    name: str
    email: str
    phone_masked: Optional[str] = None
    role: str
    district: str
    state: str = "Bihar"
    coarse_lat: Optional[float] = None
    coarse_lng: Optional[float] = None
    language: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile


# ---------------------------------------------------------------------------
# Detection & Multi-Agent Monitoring Schemas
# ---------------------------------------------------------------------------
class TopPredictionItem(BaseModel):
    disease_key: str
    disease_name: str
    disease_name_hi: Optional[str] = None
    crop: str
    confidence: float


class CitationItem(BaseModel):
    doc_id: str
    title: str
    source: str
    source_url: Optional[str] = ""
    relevance: float = 1.0


class AgentTraceItem(BaseModel):
    agent_id: str
    agent_name_en: str
    agent_name_hi: str
    status: str
    duration_ms: float
    summary_en: str
    summary_hi: str
    route_taken: Optional[str] = None


class DetectionRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    crop_name: str
    district: str
    disease_key: str
    disease_name: str
    disease_name_hi: Optional[str] = None
    confidence: float
    severity: str
    is_uncertain: bool
    model_mode: str
    model_version: str
    is_demo_mode: bool = True
    image_filename: str
    image_url: str
    symptoms_en: Optional[str] = None
    symptoms_hi: Optional[str] = None
    treatment_en: Optional[str] = None
    treatment_hi: Optional[str] = None
    prevention_en: Optional[str] = None
    prevention_hi: Optional[str] = None
    top_predictions: List[TopPredictionItem] = Field(default_factory=list)
    visual_metrics: Dict[str, Any] = Field(default_factory=dict)
    citations: List[CitationItem] = Field(default_factory=list)
    weather_context: Optional[Dict[str, Any]] = None
    agent_trace: List[AgentTraceItem] = Field(default_factory=list)
    requires_human_verification: bool = False
    verification_status: str = "auto"
    verification_notes: Optional[str] = None
    verified_at: Optional[datetime] = None
    detected_at: datetime
    disclaimer_en: str
    disclaimer_hi: str
    demo_notice_en: Optional[str] = None
    demo_notice_hi: Optional[str] = None


class DetectionHistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[DetectionRecordResponse]


class MonitorFieldResponse(BaseModel):
    detection: DetectionRecordResponse
    advisory_text: str
    weather: Dict[str, Any]
    notification: Dict[str, Any]
    alert_created_id: Optional[int] = None
    requires_human_verification: bool
    agent_trace: List[AgentTraceItem]
    errors: List[str] = Field(default_factory=list)


class VerifyDetectionRequest(BaseModel):
    verification_status: str = Field(..., pattern="^(verified|flagged|overridden|pending)$")
    verification_notes: Optional[str] = Field(default=None, max_length=1000)
    override_disease_name: Optional[str] = Field(default=None, max_length=160)
    override_disease_name_hi: Optional[str] = Field(default=None, max_length=160)
    override_severity: Optional[str] = Field(default=None, pattern="^(healthy|low|moderate|high|critical|unknown)$")


# ---------------------------------------------------------------------------
# Advisory (RAG Chat) Schemas
# ---------------------------------------------------------------------------
class FarmerQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1200)
    language: Optional[str] = Field(default=None, pattern="^(hi|en|hindi|english|auto)$")
    crop_hint: Optional[str] = Field(default=None, max_length=80)
    district: Optional[str] = Field(default=None, max_length=80)
    detection_id: Optional[int] = None


class AdvisoryResponse(BaseModel):
    id: Optional[int] = None
    question: str
    answer: str
    language: str
    sources: List[CitationItem] = Field(default_factory=list)
    confidence: float
    needs_clarification: bool = False
    dosage_safety_triggered: bool = False
    llm_mode: str = "verified_local_rag"
    follow_up_questions: List[str] = Field(default_factory=list)
    created_at: datetime


# ---------------------------------------------------------------------------
# Alerts & Fields & Knowledge Schemas
# ---------------------------------------------------------------------------
class AlertItem(BaseModel):
    id: int
    district: str
    crop_name: Optional[str] = None
    alert_type: str
    title_en: str
    title_hi: Optional[str] = None
    message_en: str
    message_hi: Optional[str] = None
    severity: str
    channel: str
    requires_human_verification: bool
    is_read: bool
    detection_id: Optional[int] = None
    sent_at: datetime


class AlertsListResponse(BaseModel):
    total: int
    unread_count: int
    items: List[AlertItem]


class FieldCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    crop_type: str = Field(..., min_length=2, max_length=60)
    area_hectares: Optional[float] = Field(default=None, gt=0, le=10000)
    district: str = Field(default="Patna", max_length=80)
    sowing_date: Optional[date] = None


class FieldItem(BaseModel):
    id: int
    name: str
    crop_type: str
    area_hectares: Optional[float] = None
    district: str
    sowing_date: Optional[date] = None
    created_at: datetime


class KnowledgeDocCreateRequest(BaseModel):
    doc_key: Optional[str] = Field(default=None, max_length=120)
    crop: str = Field(..., min_length=2, max_length=80)
    crop_hi: Optional[str] = Field(default=None, max_length=80)
    disease_key: Optional[str] = Field(default=None, max_length=120)
    title_en: str = Field(..., min_length=4, max_length=220)
    title_hi: Optional[str] = Field(default=None, max_length=220)
    source: str = Field(..., min_length=3, max_length=200)
    source_url: Optional[str] = Field(default="", max_length=500)
    source_type: str = Field(default="ICAR / Agricultural University", max_length=80)
    region: str = Field(default="Bihar", max_length=160)
    keywords: List[str] = Field(default_factory=list)
    content_en: str = Field(..., min_length=20, max_length=8000)
    content_hi: str = Field(..., min_length=10, max_length=8000)


class KnowledgeDocItem(BaseModel):
    id: int
    doc_key: str
    crop: str
    crop_hi: Optional[str] = None
    disease_key: Optional[str] = None
    title_en: str
    title_hi: Optional[str] = None
    source: str
    source_url: Optional[str] = None
    source_type: str
    region: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    content_en: str
    content_hi: str
    is_verified: bool
    created_at: datetime
