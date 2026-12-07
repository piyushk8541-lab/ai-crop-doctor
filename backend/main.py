"""
backend/main.py — FastAPI Backend for AI Crop Doctor.

Required APIs implemented:
  - POST /api/v1/detect-disease       (Crop photo upload -> CV screening + RAG citations + DB persistence)
  - POST /api/v1/ask-advisory         (Hindi/English RAG agricultural assistant + optional LLM)
  - POST /api/v1/monitor-field        (Full 5-agent LangGraph monitoring workflow + trace + alert escalation)
  - GET  /api/v1/detection-history    (Paginated, filterable detection records + detail/verify/delete)
  - GET  /api/v1/alerts               (Weather & crop disease alerts + mark-read)
  - GET  /api/v1/health               (Live diagnostics for DB, CV model mode, FAISS RAG, LangGraph)

Supporting APIs:
  - Auth: /api/v1/auth/register, /api/v1/auth/login, /api/v1/auth/me
  - Dashboard & Bihar Catalog: /api/v1/dashboard/summary, /api/v1/meta/bihar, /api/v1/weather/{district}
  - Samples & Uploads: /api/v1/samples, /api/v1/samples/{filename}, /api/v1/uploads/{filename}
  - Fields & Chat History: /api/v1/fields, /api/v1/advisory-history
  - Admin Console (JWT admin/agronomist gated): /api/v1/admin/overview, /api/v1/admin/knowledge
"""

from __future__ import annotations

import json
import logging
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import desc, func, or_, select, text
from sqlalchemy.orm import Session

from agents.crop_monitoring_system import CropMonitoringSystem
from agents.farmer_advisory_agent import FarmerAdvisoryAgent
from agents.weather_service import WeatherService, normalize_district
from backend import db as db_module
from backend.config import get_settings
from backend.db import get_db
from backend.models_db import (
    Advisory,
    Alert,
    Crop,
    DiseaseDetection,
    Farmer,
    Field,
    KnowledgeDocument,
)
from backend.schemas import (
    AdvisoryResponse,
    AlertItem,
    AlertsListResponse,
    AuthResponse,
    DetectionHistoryResponse,
    DetectionRecordResponse,
    FarmerQueryRequest,
    FieldCreateRequest,
    FieldItem,
    KnowledgeDocCreateRequest,
    KnowledgeDocItem,
    LoginRequest,
    MonitorFieldResponse,
    RegisterRequest,
    UserProfile,
    VerifyDetectionRequest,
)
from backend.security import (
    SlidingWindowRateLimiter,
    coarsen_coord,
    create_access_token,
    get_client_ip,
    get_optional_user,
    hash_password,
    mask_phone,
    require_admin,
    require_user,
    validate_and_save_upload,
    validate_safe_filename,
    verify_password,
)
from backend.seed import seed_database
from models.cnn_model import CropDiseasePredictor
from models.disease_catalog import (
    BIHAR_DISTRICTS,
    CROP_OPTIONS,
    DEMO_MODE_NOTICE_EN,
    DEMO_MODE_NOTICE_HI,
    DISCLAIMER_EN,
    DISCLAIMER_HI,
    SAMPLE_IMAGES,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ai_crop_doctor")


class ServiceContainer:
    """Holds singleton AI/ML components initialized cleanly at startup."""

    def __init__(self) -> None:
        self.predictor: Optional[CropDiseasePredictor] = None
        self.advisory_agent: Optional[FarmerAdvisoryAgent] = None
        self.weather_service: Optional[WeatherService] = None
        self.monitoring_system: Optional[CropMonitoringSystem] = None
        self.rate_limiter: SlidingWindowRateLimiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)

    def initialize(self) -> None:
        settings = get_settings()
        self.rate_limiter = SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_requests_per_minute,
            window_seconds=60,
        )
        self.predictor = CropDiseasePredictor(
            checkpoint_path=settings.model_checkpoint_path,
            class_mapping_path=settings.class_mapping_path,
            backbone=settings.model_backbone,
            confidence_threshold=settings.confidence_threshold,
            entropy_threshold=settings.unknown_entropy_threshold,
        )
        self.advisory_agent = FarmerAdvisoryAgent(
            knowledge_base_path=settings.knowledge_base_path,
            use_hf_embeddings=settings.use_hf_embeddings,
            embedding_model_name=settings.embedding_model,
        )
        self.weather_service = WeatherService(
            timeout_seconds=settings.weather_timeout_seconds,
            allow_network=not settings.weather_offline_only,
        )
        self.monitoring_system = CropMonitoringSystem(
            predictor=self.predictor,
            advisory_agent=self.advisory_agent,
            weather_service=self.weather_service,
        )

    def sync_rag_from_db(self, session: Session) -> int:
        if self.advisory_agent is None:
            return 0
        docs = session.scalars(select(KnowledgeDocument).where(KnowledgeDocument.is_verified.is_(True))).all()
        if not docs:
            return 0
        payload = [
            {
                "doc_id": d.doc_key,
                "crop": d.crop,
                "crop_hi": d.crop_hi or d.crop,
                "disease_key": d.disease_key or "",
                "title": d.title_en,
                "title_hi": d.title_hi or d.title_en,
                "source": d.source,
                "source_url": d.source_url or "",
                "source_type": d.source_type,
                "region": d.region or "Bihar",
                "keywords": _safe_json_loads(d.keywords_json, []),
                "content_en": d.content_en,
                "content_hi": d.content_hi,
                "verified": d.is_verified,
            }
            for d in docs
        ]
        return self.advisory_agent.ingest_documents(payload)


services = ServiceContainer()


def _safe_json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def _to_user_profile(farmer: Farmer) -> UserProfile:
    return UserProfile(
        id=farmer.id,
        name=farmer.name,
        email=farmer.email,
        phone_masked=mask_phone(farmer.phone),
        role=farmer.role,
        district=farmer.district,
        state=farmer.state,
        coarse_lat=coarsen_coord(float(farmer.location_lat)) if farmer.location_lat is not None else None,
        coarse_lng=coarsen_coord(float(farmer.location_lng)) if farmer.location_lng is not None else None,
        language=farmer.language,
        created_at=farmer.created_at,
    )


def _to_detection_response(row: DiseaseDetection) -> DetectionRecordResponse:
    is_demo = row.model_mode == "demo"
    return DetectionRecordResponse(
        id=row.id,
        crop_name=row.crop_name,
        district=row.district,
        disease_key=row.disease_key,
        disease_name=row.disease_name,
        disease_name_hi=row.disease_name_hi or row.disease_name,
        confidence=round(float(row.confidence), 4),
        severity=row.severity,
        is_uncertain=bool(row.is_uncertain),
        model_mode=row.model_mode,
        model_version=row.model_version,
        is_demo_mode=is_demo,
        image_filename=row.image_filename,
        image_url=row.image_url,
        symptoms_en=row.symptoms_en,
        symptoms_hi=row.symptoms_hi,
        treatment_en=row.treatment_en,
        treatment_hi=row.treatment_hi,
        prevention_en=row.prevention_en,
        prevention_hi=row.prevention_hi,
        top_predictions=_safe_json_loads(row.top_predictions_json, []),
        visual_metrics=_safe_json_loads(row.visual_metrics_json, {}),
        citations=_safe_json_loads(row.citations_json, []),
        weather_context=_safe_json_loads(row.weather_context_json, None),
        agent_trace=_safe_json_loads(row.agent_trace_json, []),
        requires_human_verification=bool(row.requires_human_verification),
        verification_status=row.verification_status,
        verification_notes=row.verification_notes,
        verified_at=row.verified_at,
        detected_at=row.detected_at,
        disclaimer_en=DISCLAIMER_EN,
        disclaimer_hi=DISCLAIMER_HI,
        demo_notice_en=DEMO_MODE_NOTICE_EN if is_demo else None,
        demo_notice_hi=DEMO_MODE_NOTICE_HI if is_demo else None,
    )


def _to_alert_item(row: Alert) -> AlertItem:
    return AlertItem(
        id=row.id,
        district=row.district,
        crop_name=row.crop_name,
        alert_type=row.alert_type,
        title_en=row.title_en,
        title_hi=row.title_hi or row.title_en,
        message_en=row.message_en,
        message_hi=row.message_hi or row.message_en,
        severity=row.severity,
        channel=row.channel,
        requires_human_verification=bool(row.requires_human_verification),
        is_read=bool(row.is_read),
        detection_id=row.detection_id,
        sent_at=row.sent_at,
    )


def _to_kb_item(row: KnowledgeDocument) -> KnowledgeDocItem:
    return KnowledgeDocItem(
        id=row.id,
        doc_key=row.doc_key,
        crop=row.crop,
        crop_hi=row.crop_hi,
        disease_key=row.disease_key,
        title_en=row.title_en,
        title_hi=row.title_hi,
        source=row.source,
        source_url=row.source_url,
        source_type=row.source_type,
        region=row.region,
        keywords=_safe_json_loads(row.keywords_json, []),
        content_en=row.content_en,
        content_hi=row.content_hi,
        is_verified=bool(row.is_verified),
        created_at=row.created_at,
    )


def _ensure_runtime_ready() -> None:
    """Initialize DB, services, seed data, and FAISS RAG index once (idempotent for serverless)."""
    if (
        services.predictor is not None
        and services.advisory_agent is not None
        and services.weather_service is not None
        and services.monitoring_system is not None
    ):
        return
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    db_module.init_db()
    services.initialize()

    with db_module.SessionLocal() as session:
        seed_database(session, Path(settings.knowledge_base_path), settings.sample_path)
        chunk_count = services.sync_rag_from_db(session)
        logger.info("AI Crop Doctor ready — model_mode=%s, rag_chunks=%d", services.predictor.model_mode, chunk_count)  # type: ignore[union-attr]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    db_module.init_db()
    services.initialize()

    with db_module.SessionLocal() as session:
        seed_database(session, Path(settings.knowledge_base_path), settings.sample_path)
        chunk_count = services.sync_rag_from_db(session)
        logger.info("AI Crop Doctor ready — model_mode=%s, rag_chunks=%d", services.predictor.model_mode, chunk_count)  # type: ignore[union-attr]

    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="AI Crop Doctor API",
        description=(
            "Intelligent Crop Disease Detection & Bilingual Farmer Advisory Platform (Bihar, India). "
            "Combines Computer Vision (ResNet50 / MobileNetV3 / OpenCV visual screening), "
            "FAISS-backed RAG grounded in ICAR/RPCAU/BAU publications, and a 5-agent LangGraph monitoring workflow."
        ),
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=r"https://.*\.(e2b|vercel)\.app",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    )

    @application.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        _ensure_runtime_ready()
        cfg = get_settings()
        path = request.url.path

        # Apply sliding-window rate limit to API routes (skip static docs/health/sample images)
        rate_headers: Dict[str, str] = {}
        if (
            cfg.rate_limit_enabled
            and path.startswith("/api/v1/")
            and not path.startswith("/api/v1/samples/")
            and not path.startswith("/api/v1/uploads/")
            and path != "/api/v1/health"
        ):
            client_ip = get_client_ip(request)
            allowed, remaining, reset_s = services.rate_limiter.check(client_ip)
            rate_headers = {
                "X-RateLimit-Limit": str(services.rate_limiter.max_requests),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(reset_s),
            }
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": "Rate limit exceeded. Please wait briefly before retrying.",
                        "retry_after_seconds": reset_s,
                    },
                    headers={**rate_headers, "Retry-After": str(reset_s)},
                )

        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(self), camera=(self)"
        for k, v in rate_headers.items():
            response.headers[k] = v
        return response

    # ------------------------------------------------------------------
    # Root & Health Check
    # ------------------------------------------------------------------
    @application.get("/", tags=["System"])
    async def root() -> Dict[str, Any]:
        return {
            "service": "AI Crop Doctor API",
            "version": settings.app_version,
            "region_focus": "Bihar, India",
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    @application.get("/api/v1/health", tags=["System"])
    async def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
        db_ok = True
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:  # pragma: no cover
            db_ok = False
            logger.error("DB health check failed: %s", exc)

        model_status = services.predictor.get_status() if services.predictor else {}
        rag_status = services.advisory_agent.get_status() if services.advisory_agent else {}
        dialect = db.bind.dialect.name if db.bind is not None else "unknown"

        return {
            "status": "healthy" if db_ok else "degraded",
            "database": {"connected": db_ok, "dialect": dialect},
            "model": model_status,
            "model_loaded": bool(model_status.get("trained_checkpoint_loaded", False)),
            "model_mode": model_status.get("model_mode", "demo"),
            "rag": rag_status,
            "agents": {
                "framework": "langgraph",
                "workflow_nodes": [
                    "image_analysis",
                    "disease_classification",
                    "weather_monitoring",
                    "agricultural_advisory",
                    "uncertain_advisory",
                    "farmer_notification",
                ],
                "ready": services.monitoring_system is not None,
            },
            "rate_limit_rpm": services.rate_limiter.max_requests,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Metadata: Bihar Districts, Crops & Sample Images
    # ------------------------------------------------------------------
    @application.get("/api/v1/meta/bihar", tags=["Catalog"])
    async def get_bihar_metadata(db: Session = Depends(get_db)) -> Dict[str, Any]:
        crops = db.scalars(select(Crop).order_by(Crop.id)).all()
        return {
            "state": "Bihar",
            "state_hi": "बिहार",
            "helpline": "1800-180-1551",
            "districts": list(BIHAR_DISTRICTS.values()),
            "crop_options": CROP_OPTIONS,
            "crops_catalog": [
                {
                    "id": c.id,
                    "code": c.code,
                    "name_en": c.name_en,
                    "name_hi": c.name_hi,
                    "scientific_name": c.scientific_name,
                    "season": c.season,
                    "major_districts": c.major_districts,
                }
                for c in crops
            ],
            "disclaimer_en": DISCLAIMER_EN,
            "disclaimer_hi": DISCLAIMER_HI,
        }

    @application.get("/api/v1/samples", tags=["Catalog"])
    async def list_sample_images() -> Dict[str, Any]:
        cfg = get_settings()
        available = []
        for s in SAMPLE_IMAGES:
            if (cfg.sample_path / s["filename"]).exists():
                available.append({**s, "image_url": f"/api/v1/samples/{s['filename']}"})
        return {"items": available}

    @application.get("/api/v1/samples/{filename}", tags=["Catalog"])
    async def serve_sample_image(filename: str) -> FileResponse:
        safe = validate_safe_filename(filename)
        cfg = get_settings()
        target = (cfg.sample_path / safe).resolve()
        if cfg.sample_path.resolve() not in target.parents or not target.exists():
            raise HTTPException(status_code=404, detail="Sample image not found.")
        return FileResponse(target, media_type="image/jpeg")

    @application.get("/api/v1/uploads/{filename}", tags=["Catalog"])
    async def serve_uploaded_image(filename: str) -> FileResponse:
        safe = validate_safe_filename(filename)
        cfg = get_settings()
        target = (cfg.upload_path / safe).resolve()
        if cfg.upload_path.resolve() not in target.parents or not target.exists():
            raise HTTPException(status_code=404, detail="Uploaded image not found.")
        return FileResponse(target, media_type="image/jpeg")

    # ------------------------------------------------------------------
    # Authentication Endpoints
    # ------------------------------------------------------------------
    @application.post("/api/v1/auth/register", response_model=AuthResponse, status_code=201, tags=["Auth"])
    async def register_farmer(body: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
        existing = db.scalar(select(Farmer).where(Farmer.email == body.email))
        if existing:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")

        district = normalize_district(body.district)
        dmeta = BIHAR_DISTRICTS[district]
        lang = "hi" if body.language.startswith("h") else "en"
        farmer = Farmer(
            name=body.name.strip(),
            email=body.email,
            phone=body.phone.strip() if body.phone else None,
            password_hash=hash_password(body.password),
            role="farmer",
            district=district,
            state="Bihar",
            location_lat=coarsen_coord(dmeta["lat"]),
            location_lng=coarsen_coord(dmeta["lng"]),
            language=lang,
        )
        db.add(farmer)
        db.commit()
        db.refresh(farmer)
        token = create_access_token(farmer)
        return AuthResponse(access_token=token, user=_to_user_profile(farmer))

    @application.post("/api/v1/auth/login", response_model=AuthResponse, tags=["Auth"])
    async def login(body: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
        farmer = db.scalar(select(Farmer).where(Farmer.email == body.email.strip().lower()))
        if not farmer or not verify_password(body.password, farmer.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        if not farmer.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled.")
        token = create_access_token(farmer)
        return AuthResponse(access_token=token, user=_to_user_profile(farmer))

    @application.get("/api/v1/auth/me", response_model=UserProfile, tags=["Auth"])
    async def get_me(user: Farmer = Depends(require_user)) -> UserProfile:
        return _to_user_profile(user)

    # ------------------------------------------------------------------
    # Helper to resolve either an uploaded photo OR a sample_id
    # ------------------------------------------------------------------
    async def _resolve_image_input(
        file: Optional[UploadFile],
        sample_id: Optional[str],
    ) -> tuple[str, Path, str]:
        cfg = get_settings()
        if file is not None and (file.filename or ""):
            fname, path, _ = await validate_and_save_upload(file, cfg.upload_path, cfg.max_upload_bytes)
            return fname, path, f"/api/v1/uploads/{fname}"
        if sample_id:
            sample = next((s for s in SAMPLE_IMAGES if s["id"] == sample_id), None)
            if not sample:
                raise HTTPException(status_code=400, detail="Unknown sample_id.")
            src = cfg.sample_path / sample["filename"]
            if not src.exists():
                raise HTTPException(status_code=404, detail="Sample file missing on server.")
            fname = f"sample_{sample_id}_{uuid.uuid4().hex[:8]}.jpg"
            dest = cfg.upload_path / fname
            shutil.copy2(src, dest)
            return fname, dest, f"/api/v1/uploads/{fname}"
        raise HTTPException(status_code=400, detail="Please upload a crop image file (JPEG, PNG, or WEBP).")

    def _find_crop_id(db: Session, crop_name: str) -> Optional[int]:
        low = crop_name.strip().lower()
        code_map = {"rice (paddy)": "rice", "rice": "rice", "wheat": "wheat", "potato": "potato", "tomato": "tomato", "maize": "maize", "maize (corn)": "maize", "corn": "maize", "litchi": "litchi"}
        code = code_map.get(low, low)
        crop = db.scalar(select(Crop).where(Crop.code == code))
        return crop.id if crop else None

    # ------------------------------------------------------------------
    # REQUIRED API 1: POST /api/v1/detect-disease
    # ------------------------------------------------------------------
    @application.post("/api/v1/detect-disease", response_model=DetectionRecordResponse, tags=["Disease Detection"])
    async def detect_disease(
        file: Optional[UploadFile] = File(default=None),
        sample_id: Optional[str] = Form(default=None),
        crop_hint: Optional[str] = Form(default="auto"),
        district: str = Form(default="Patna"),
        language: str = Form(default="hi"),
        field_id: Optional[int] = Form(default=None),
        current_user: Optional[Farmer] = Depends(get_optional_user),
        db: Session = Depends(get_db),
    ) -> DetectionRecordResponse:
        """
        Upload a crop leaf image (JPEG/PNG/WEBP, max 10 MB) for preliminary AI disease screening.
        EXIF/GPS metadata is stripped before storage. Returns bilingual symptoms, safe ICAR-sourced
        guidance, confidence score, unknown-disease rejection flag, and demo/trained model indicator.
        """
        assert services.predictor is not None and services.advisory_agent is not None and services.weather_service is not None
        canon_district = normalize_district(district or (current_user.district if current_user else "Patna"))
        lang = "hi" if language.lower().startswith("h") else "en"

        filename, saved_path, image_url = await _resolve_image_input(file, sample_id)
        pred = services.predictor.predict(saved_path, crop_hint=crop_hint)

        # Retrieve verified RAG source citations matching the predicted condition
        rag_hits = services.advisory_agent.retrieve(
            question=f"{pred['crop_name']} {pred['disease_name']}",
            top_k=3,
            crop_hint=pred["crop_name"],
            disease_key=None if pred["is_uncertain"] else pred["disease_key"],
        )
        citations = [
            {
                "doc_id": chunk.doc_id,
                "title": chunk.title_hi if lang == "hi" else chunk.title_en,
                "source": chunk.source,
                "source_url": chunk.source_url,
                "relevance": round(float(min(0.99, max(0.0, score))), 3),
            }
            for chunk, score in rag_hits
        ]
        if not citations:
            citations = [
                {
                    "doc_id": "catalog-primary",
                    "title": pred["disease_name_hi"] if lang == "hi" else pred["disease_name"],
                    "source": pred["source"],
                    "source_url": pred["source_url"],
                    "relevance": 0.85,
                }
            ]

        weather = services.weather_service.get_district_weather(canon_district)
        req_human = bool(pred["requires_human_verification"])
        valid_field_id = field_id if (field_id and db.get(Field, field_id) is not None) else None

        record = DiseaseDetection(
            farmer_id=current_user.id if current_user else None,
            field_id=valid_field_id,
            crop_id=_find_crop_id(db, pred["crop_name"]),
            crop_name=pred["crop_name"],
            district=canon_district,
            disease_key=pred["disease_key"],
            disease_name=pred["disease_name"],
            disease_name_hi=pred["disease_name_hi"],
            confidence=pred["confidence"],
            severity=pred["severity"],
            is_uncertain=pred["is_uncertain"],
            model_mode=pred["model_mode"],
            model_version=pred["model_version"],
            image_filename=filename,
            image_url=image_url,
            symptoms_en=pred["symptoms_en"],
            symptoms_hi=pred["symptoms_hi"],
            treatment_en=pred["treatment_en"],
            treatment_hi=pred["treatment_hi"],
            prevention_en=pred["prevention_en"],
            prevention_hi=pred["prevention_hi"],
            top_predictions_json=json.dumps(pred["top_predictions"], ensure_ascii=False),
            visual_metrics_json=json.dumps(pred["visual_metrics"], ensure_ascii=False),
            citations_json=json.dumps(citations, ensure_ascii=False),
            weather_context_json=json.dumps(
                {
                    "district": weather["district"],
                    "district_hi": weather["district_hi"],
                    "temperature_c": weather["temperature_c"],
                    "humidity_pct": weather["humidity_pct"],
                    "rainfall_mm": weather["rainfall_mm"],
                    "overall_risk": weather["overall_risk"],
                    "kvk_center": weather["kvk_center"],
                    "is_live": weather["is_live"],
                },
                ensure_ascii=False,
            ),
            agent_trace_json=json.dumps([], ensure_ascii=False),
            requires_human_verification=req_human,
            verification_status="pending" if req_human else "auto",
        )
        db.add(record)
        db.flush()

        # Automatically log an in-app alert for high/critical detections
        if pred["severity"] in {"high", "critical"} and not pred["is_uncertain"]:
            db.add(
                Alert(
                    farmer_id=current_user.id if current_user else None,
                    detection_id=record.id,
                    district=canon_district,
                    crop_name=pred["crop_name"],
                    alert_type="disease_detection_alert",
                    title_en=f"Possible {pred['disease_name']} detected ({canon_district})",
                    title_hi=f"संभावित {pred['disease_name_hi']} ({weather['district_hi']})",
                    message_en=f"Screening confidence {round(pred['confidence']*100)}%, severity {pred['severity']}. Flagged for KVK verification ({weather['kvk_center']}).",
                    message_hi=f"जाँच विश्वास {round(pred['confidence']*100)}%, गंभीरता {pred['severity']}। {weather['kvk_center']} पुष्टि हेतु चिन्हित।",
                    severity=pred["severity"],
                    channel="in_app_and_kvk_queue",
                    requires_human_verification=True,
                )
            )

        db.commit()
        db.refresh(record)
        return _to_detection_response(record)

    # ------------------------------------------------------------------
    # REQUIRED API 2: POST /api/v1/ask-advisory
    # ------------------------------------------------------------------
    @application.post("/api/v1/ask-advisory", response_model=AdvisoryResponse, tags=["Advisory AI"])
    async def ask_advisory(
        query: FarmerQueryRequest,
        current_user: Optional[Farmer] = Depends(get_optional_user),
        db: Session = Depends(get_db),
    ) -> AdvisoryResponse:
        """
        Ask agricultural questions in Hindi or English. Uses FAISS vector RAG over
        verified ICAR, RPCAU Pusa, BAU Sabour & DPPQS publications (plus optional OpenAI LLM).
        Refuses to fabricate chemical dosages and asks clarifying questions when vague.
        """
        assert services.advisory_agent is not None
        preferred_lang = None if (not query.language or query.language == "auto") else query.language
        district = normalize_district(query.district) if query.district else (current_user.district if current_user else None)

        disease_key_ctx: Optional[str] = None
        crop_ctx = query.crop_hint
        if query.detection_id:
            det = db.get(DiseaseDetection, query.detection_id)
            if det:
                if not crop_ctx:
                    crop_ctx = det.crop_name
                if not det.is_uncertain:
                    disease_key_ctx = det.disease_key

        res = services.advisory_agent.query(
            question=query.question,
            language=preferred_lang,
            crop_hint=crop_ctx,
            district=district,
            disease_key=disease_key_ctx,
            top_k=3,
        )

        row = Advisory(
            farmer_id=current_user.id if current_user else None,
            detection_id=query.detection_id if (query.detection_id and db.get(DiseaseDetection, query.detection_id)) else None,
            crop_context=crop_ctx,
            district=district,
            question=query.question.strip(),
            answer=res["answer"],
            language=res["language"],
            confidence=res["confidence"],
            needs_clarification=res["needs_clarification"],
            llm_mode=res["llm_mode"],
            sources_json=json.dumps(res["sources"], ensure_ascii=False),
        )
        db.add(row)
        db.commit()
        db.refresh(row)

        return AdvisoryResponse(
            id=row.id,
            question=row.question,
            answer=row.answer,
            language=row.language,
            sources=res["sources"],
            confidence=row.confidence,
            needs_clarification=row.needs_clarification,
            dosage_safety_triggered=res["dosage_safety_triggered"],
            llm_mode=row.llm_mode,
            follow_up_questions=res["follow_up_questions"],
            created_at=row.created_at,
        )

    @application.get("/api/v1/advisory-history", tags=["Advisory AI"])
    async def get_advisory_history(
        limit: int = Query(default=20, ge=1, le=100),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        rows = db.scalars(select(Advisory).order_by(desc(Advisory.created_at)).limit(limit)).all()
        items = [
            {
                "id": r.id,
                "question": r.question,
                "answer": r.answer,
                "language": r.language,
                "crop_context": r.crop_context,
                "district": r.district,
                "confidence": r.confidence,
                "needs_clarification": r.needs_clarification,
                "llm_mode": r.llm_mode,
                "sources": _safe_json_loads(r.sources_json, []),
                "created_at": r.created_at.isoformat(),
            }
            for r in reversed(rows)
        ]
        return {"total": len(items), "items": items}

    # ------------------------------------------------------------------
    # REQUIRED API 3: POST /api/v1/monitor-field (5-Agent LangGraph Workflow)
    # ------------------------------------------------------------------
    @application.post("/api/v1/monitor-field", response_model=MonitorFieldResponse, tags=["Multi-Agent Monitoring"])
    async def monitor_field(
        image: Optional[UploadFile] = File(default=None),
        file: Optional[UploadFile] = File(default=None),
        sample_id: Optional[str] = Form(default=None),
        crop_hint: Optional[str] = Form(default="auto"),
        district: str = Form(default="Patna"),
        language: str = Form(default="hi"),
        field_id: Optional[int] = Form(default=None),
        current_user: Optional[Farmer] = Depends(get_optional_user),
        db: Session = Depends(get_db),
    ) -> MonitorFieldResponse:
        """
        Execute the full 5-agent LangGraph monitoring workflow:
        Image Analysis -> Disease Classification -> Weather Monitoring ->
        Agricultural Advisory (with conditional uncertain route) -> Farmer Notification.
        """
        assert services.monitoring_system is not None
        upload = image if (image is not None and (image.filename or "")) else file
        canon_district = normalize_district(district or (current_user.district if current_user else "Patna"))
        lang = "hi" if language.lower().startswith("h") else "en"

        filename, saved_path, image_url = await _resolve_image_input(upload, sample_id)
        state = services.monitoring_system.run(
            image_path=saved_path,
            crop_hint=crop_hint,
            district=canon_district,
            language=lang,
            farmer_phone=current_user.phone if current_user else None,
        )

        pred = state.get("disease_prediction")
        if not pred:
            raise HTTPException(status_code=400, detail=state.get("image_error") or "Image analysis failed.")

        weather = state.get("weather_data", {})
        citations = state.get("citations", [])
        trace = state.get("agent_trace", [])
        notification = state.get("notification", {})
        req_human = bool(state.get("requires_human_verification", False))
        valid_field_id = field_id if (field_id and db.get(Field, field_id) is not None) else None

        record = DiseaseDetection(
            farmer_id=current_user.id if current_user else None,
            field_id=valid_field_id,
            crop_id=_find_crop_id(db, pred["crop_name"]),
            crop_name=pred["crop_name"],
            district=canon_district,
            disease_key=pred["disease_key"],
            disease_name=pred["disease_name"],
            disease_name_hi=pred["disease_name_hi"],
            confidence=pred["confidence"],
            severity=pred["severity"],
            is_uncertain=pred["is_uncertain"],
            model_mode=pred["model_mode"],
            model_version=pred["model_version"],
            image_filename=filename,
            image_url=image_url,
            symptoms_en=pred["symptoms_en"],
            symptoms_hi=pred["symptoms_hi"],
            treatment_en=pred["treatment_en"],
            treatment_hi=pred["treatment_hi"],
            prevention_en=pred["prevention_en"],
            prevention_hi=pred["prevention_hi"],
            top_predictions_json=json.dumps(pred["top_predictions"], ensure_ascii=False),
            visual_metrics_json=json.dumps(pred["visual_metrics"], ensure_ascii=False),
            citations_json=json.dumps(citations, ensure_ascii=False),
            weather_context_json=json.dumps(
                {
                    "district": weather.get("district", canon_district),
                    "district_hi": weather.get("district_hi", canon_district),
                    "temperature_c": weather.get("temperature_c"),
                    "humidity_pct": weather.get("humidity_pct"),
                    "rainfall_mm": weather.get("rainfall_mm"),
                    "overall_risk": weather.get("overall_risk"),
                    "kvk_center": weather.get("kvk_center"),
                    "is_live": weather.get("is_live", False),
                    "advisory_en": weather.get("advisory_en"),
                    "advisory_hi": weather.get("advisory_hi"),
                },
                ensure_ascii=False,
            ),
            agent_trace_json=json.dumps(trace, ensure_ascii=False),
            requires_human_verification=req_human,
            verification_status="pending" if req_human else "auto",
        )
        db.add(record)
        db.flush()

        alert_created_id: Optional[int] = None
        if notification.get("should_create_alert"):
            alert = Alert(
                farmer_id=current_user.id if current_user else None,
                detection_id=record.id,
                district=canon_district,
                crop_name=pred["crop_name"],
                alert_type=notification.get("alert_type", "field_monitoring_alert"),
                title_en=notification.get("title_en", "Field Monitoring Alert"),
                title_hi=notification.get("title_hi"),
                message_en=notification.get("message_en", ""),
                message_hi=notification.get("message_hi"),
                severity=notification.get("alert_level", "moderate"),
                channel=notification.get("channel", "in_app"),
                requires_human_verification=req_human,
            )
            db.add(alert)
            db.flush()
            alert_created_id = alert.id

        db.commit()
        db.refresh(record)

        return MonitorFieldResponse(
            detection=_to_detection_response(record),
            advisory_text=state.get("advisory_text", ""),
            weather=weather,
            notification=notification,
            alert_created_id=alert_created_id,
            requires_human_verification=req_human,
            agent_trace=trace,
            errors=state.get("errors", []),
        )

    # ------------------------------------------------------------------
    # REQUIRED API 4: GET /api/v1/detection-history (+ detail, verify, delete)
    # ------------------------------------------------------------------
    @application.get("/api/v1/detection-history", response_model=DetectionHistoryResponse, tags=["Disease Detection"])
    async def get_detection_history(
        crop: Optional[str] = Query(default=None),
        severity: Optional[str] = Query(default=None),
        verification_status: Optional[str] = Query(default=None),
        district: Optional[str] = Query(default=None),
        search: Optional[str] = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_db),
    ) -> DetectionHistoryResponse:
        stmt = select(DiseaseDetection)
        count_stmt = select(func.count(DiseaseDetection.id))

        filters = []
        if crop and crop.lower() not in {"all", "auto"}:
            filters.append(func.lower(DiseaseDetection.crop_name).contains(crop.strip().lower()))
        if severity and severity.lower() != "all":
            filters.append(DiseaseDetection.severity == severity.strip().lower())
        if verification_status and verification_status.lower() != "all":
            filters.append(DiseaseDetection.verification_status == verification_status.strip().lower())
        if district and district.lower() != "all":
            filters.append(func.lower(DiseaseDetection.district) == district.strip().lower())
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(DiseaseDetection.disease_name).like(term),
                    func.lower(DiseaseDetection.disease_name_hi).like(term),
                    func.lower(DiseaseDetection.crop_name).like(term),
                    func.lower(DiseaseDetection.district).like(term),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)
        rows = db.scalars(stmt.order_by(desc(DiseaseDetection.detected_at)).offset(offset).limit(limit)).all()
        return DetectionHistoryResponse(
            total=total,
            limit=limit,
            offset=offset,
            items=[_to_detection_response(r) for r in rows],
        )

    @application.get("/api/v1/detection-history/{detection_id}", response_model=DetectionRecordResponse, tags=["Disease Detection"])
    async def get_detection_detail(detection_id: int, db: Session = Depends(get_db)) -> DetectionRecordResponse:
        row = db.get(DiseaseDetection, detection_id)
        if not row:
            raise HTTPException(status_code=404, detail="Detection record not found.")
        return _to_detection_response(row)

    @application.patch("/api/v1/detection-history/{detection_id}/verify", response_model=DetectionRecordResponse, tags=["Admin"])
    async def verify_detection(
        detection_id: int,
        body: VerifyDetectionRequest,
        admin: Farmer = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> DetectionRecordResponse:
        """Human-in-the-loop agronomist/KVK verification for high-impact or uncertain screenings."""
        row = db.get(DiseaseDetection, detection_id)
        if not row:
            raise HTTPException(status_code=404, detail="Detection record not found.")

        row.verification_status = body.verification_status
        row.verification_notes = body.verification_notes
        row.verified_by = admin.id
        row.verified_at = datetime.now(timezone.utc)
        if body.verification_status == "overridden":
            if body.override_disease_name:
                row.disease_name = body.override_disease_name.strip()
            if body.override_disease_name_hi:
                row.disease_name_hi = body.override_disease_name_hi.strip()
            if body.override_severity:
                row.severity = body.override_severity
            row.is_uncertain = False
        if body.verification_status == "verified":
            row.requires_human_verification = False

        db.commit()
        db.refresh(row)
        return _to_detection_response(row)

    @application.delete("/api/v1/detection-history/{detection_id}", tags=["Disease Detection"])
    async def delete_detection(
        detection_id: int,
        current_user: Optional[Farmer] = Depends(get_optional_user),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        row = db.get(DiseaseDetection, detection_id)
        if not row:
            raise HTTPException(status_code=404, detail="Detection record not found.")
        # Prevent deleting another authenticated farmer's record unless admin
        if row.farmer_id is not None and current_user is not None:
            if row.farmer_id != current_user.id and current_user.role not in {"admin", "agronomist"}:
                raise HTTPException(status_code=403, detail="Not permitted to delete this record.")
        db.delete(row)
        db.commit()
        return {"deleted": True, "id": detection_id}

    # ------------------------------------------------------------------
    # REQUIRED API 5: GET /api/v1/alerts & Weather Endpoint
    # ------------------------------------------------------------------
    @application.get("/api/v1/alerts", response_model=AlertsListResponse, tags=["Weather & Alerts"])
    async def list_alerts(
        district: Optional[str] = Query(default=None),
        severity: Optional[str] = Query(default=None),
        unread_only: bool = Query(default=False),
        limit: int = Query(default=30, ge=1, le=100),
        db: Session = Depends(get_db),
    ) -> AlertsListResponse:
        stmt = select(Alert)
        filters = []
        if district and district.lower() != "all":
            filters.append(func.lower(Alert.district) == district.strip().lower())
        if severity and severity.lower() != "all":
            filters.append(Alert.severity == severity.strip().lower())
        if unread_only:
            filters.append(Alert.is_read.is_(False))
        if filters:
            stmt = stmt.where(*filters)

        rows = db.scalars(stmt.order_by(desc(Alert.sent_at)).limit(limit)).all()
        unread_count = int(db.scalar(select(func.count(Alert.id)).where(Alert.is_read.is_(False))) or 0)
        return AlertsListResponse(
            total=len(rows),
            unread_count=unread_count,
            items=[_to_alert_item(r) for r in rows],
        )

    @application.patch("/api/v1/alerts/{alert_id}/read", response_model=AlertItem, tags=["Weather & Alerts"])
    async def mark_alert_read(alert_id: int, db: Session = Depends(get_db)) -> AlertItem:
        row = db.get(Alert, alert_id)
        if not row:
            raise HTTPException(status_code=404, detail="Alert not found.")
        row.is_read = True
        db.commit()
        db.refresh(row)
        return _to_alert_item(row)

    @application.get("/api/v1/weather/{district}", tags=["Weather & Alerts"])
    async def get_district_weather(district: str) -> Dict[str, Any]:
        assert services.weather_service is not None
        return services.weather_service.get_district_weather(district)

    # ------------------------------------------------------------------
    # Dashboard Summary & Fields
    # ------------------------------------------------------------------
    @application.get("/api/v1/dashboard/summary", tags=["Dashboard"])
    async def get_dashboard_summary(
        district: str = Query(default="Patna"),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        assert services.weather_service is not None and services.predictor is not None
        canon_district = normalize_district(district)
        total_scans = int(db.scalar(select(func.count(DiseaseDetection.id))) or 0)
        high_risk_scans = int(
            db.scalar(
                select(func.count(DiseaseDetection.id)).where(DiseaseDetection.severity.in_(["high", "critical"]))
            )
            or 0
        )
        pending_reviews = int(
            db.scalar(
                select(func.count(DiseaseDetection.id)).where(DiseaseDetection.verification_status == "pending")
            )
            or 0
        )
        healthy_scans = int(
            db.scalar(select(func.count(DiseaseDetection.id)).where(DiseaseDetection.severity == "healthy")) or 0
        )
        unread_alerts = int(db.scalar(select(func.count(Alert.id)).where(Alert.is_read.is_(False))) or 0)
        total_advisories = int(db.scalar(select(func.count(Advisory.id))) or 0)
        total_fields = int(db.scalar(select(func.count(Field.id))) or 0)
        total_kb = int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0)

        severity_rows = db.execute(
            select(DiseaseDetection.severity, func.count(DiseaseDetection.id)).group_by(DiseaseDetection.severity)
        ).all()
        severity_breakdown = {str(s): int(c) for s, c in severity_rows}

        crop_rows = db.execute(
            select(DiseaseDetection.crop_name, func.count(DiseaseDetection.id))
            .group_by(DiseaseDetection.crop_name)
            .order_by(desc(func.count(DiseaseDetection.id)))
        ).all()
        crop_breakdown = [{"crop": str(c), "count": int(cnt)} for c, cnt in crop_rows]

        recent_detections = db.scalars(
            select(DiseaseDetection).order_by(desc(DiseaseDetection.detected_at)).limit(5)
        ).all()
        recent_alerts = db.scalars(select(Alert).order_by(desc(Alert.sent_at)).limit(4)).all()
        weather = services.weather_service.get_district_weather(canon_district)

        return {
            "kpis": {
                "total_scans": total_scans,
                "healthy_scans": healthy_scans,
                "high_risk_scans": high_risk_scans,
                "pending_reviews": pending_reviews,
                "unread_alerts": unread_alerts,
                "total_advisories": total_advisories,
                "total_fields": total_fields,
                "knowledge_docs": total_kb,
            },
            "model_mode": services.predictor.model_mode,
            "severity_breakdown": severity_breakdown,
            "crop_breakdown": crop_breakdown,
            "weather": weather,
            "recent_detections": [_to_detection_response(r).model_dump(mode="json") for r in recent_detections],
            "recent_alerts": [_to_alert_item(a).model_dump(mode="json") for a in recent_alerts],
        }

    @application.get("/api/v1/fields", response_model=List[FieldItem], tags=["Fields"])
    async def list_fields(
        current_user: Optional[Farmer] = Depends(get_optional_user),
        db: Session = Depends(get_db),
    ) -> List[FieldItem]:
        stmt = select(Field).order_by(desc(Field.created_at))
        if current_user and current_user.role == "farmer":
            stmt = stmt.where(Field.farmer_id == current_user.id)
        rows = db.scalars(stmt.limit(50)).all()
        return [
            FieldItem(
                id=r.id,
                name=r.name,
                crop_type=r.crop_type,
                area_hectares=float(r.area_hectares) if r.area_hectares is not None else None,
                district=r.district,
                sowing_date=r.sowing_date,
                created_at=r.created_at,
            )
            for r in rows
        ]

    @application.post("/api/v1/fields", response_model=FieldItem, status_code=201, tags=["Fields"])
    async def create_field(
        body: FieldCreateRequest,
        user: Farmer = Depends(require_user),
        db: Session = Depends(get_db),
    ) -> FieldItem:
        row = Field(
            farmer_id=user.id,
            crop_id=_find_crop_id(db, body.crop_type),
            name=body.name.strip(),
            crop_type=body.crop_type.strip(),
            area_hectares=body.area_hectares,
            district=normalize_district(body.district),
            sowing_date=body.sowing_date,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return FieldItem(
            id=row.id,
            name=row.name,
            crop_type=row.crop_type,
            area_hectares=float(row.area_hectares) if row.area_hectares is not None else None,
            district=row.district,
            sowing_date=row.sowing_date,
            created_at=row.created_at,
        )

    # ------------------------------------------------------------------
    # Admin & KVK Agronomist Dashboard APIs (Protected by JWT Role)
    # ------------------------------------------------------------------
    @application.get("/api/v1/admin/overview", tags=["Admin"])
    async def admin_overview(
        _admin: Farmer = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        assert services.predictor is not None and services.advisory_agent is not None
        total_farmers = int(db.scalar(select(func.count(Farmer.id))) or 0)
        total_scans = int(db.scalar(select(func.count(DiseaseDetection.id))) or 0)
        pending_count = int(
            db.scalar(
                select(func.count(DiseaseDetection.id)).where(DiseaseDetection.verification_status == "pending")
            )
            or 0
        )
        verified_count = int(
            db.scalar(
                select(func.count(DiseaseDetection.id)).where(DiseaseDetection.verification_status == "verified")
            )
            or 0
        )
        total_alerts = int(db.scalar(select(func.count(Alert.id))) or 0)
        total_advisories = int(db.scalar(select(func.count(Advisory.id))) or 0)
        total_kb = int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0)

        pending_queue = db.scalars(
            select(DiseaseDetection)
            .where(DiseaseDetection.verification_status.in_(["pending", "flagged"]))
            .order_by(desc(DiseaseDetection.detected_at))
            .limit(25)
        ).all()

        district_rows = db.execute(
            select(DiseaseDetection.district, func.count(DiseaseDetection.id))
            .group_by(DiseaseDetection.district)
            .order_by(desc(func.count(DiseaseDetection.id)))
        ).all()

        return {
            "stats": {
                "total_users": total_farmers,
                "total_scans": total_scans,
                "pending_verifications": pending_count,
                "verified_scans": verified_count,
                "total_alerts": total_alerts,
                "total_advisories": total_advisories,
                "knowledge_documents": total_kb,
            },
            "district_distribution": [{"district": str(d), "count": int(c)} for d, c in district_rows],
            "model_status": services.predictor.get_status(),
            "rag_status": services.advisory_agent.get_status(),
            "pending_queue": [_to_detection_response(r).model_dump(mode="json") for r in pending_queue],
        }

    @application.get("/api/v1/admin/knowledge", response_model=List[KnowledgeDocItem], tags=["Admin"])
    async def list_knowledge_docs(
        _admin: Farmer = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> List[KnowledgeDocItem]:
        rows = db.scalars(select(KnowledgeDocument).order_by(desc(KnowledgeDocument.created_at))).all()
        return [_to_kb_item(r) for r in rows]

    @application.post("/api/v1/admin/knowledge", response_model=KnowledgeDocItem, status_code=201, tags=["Admin"])
    async def add_knowledge_doc(
        body: KnowledgeDocCreateRequest,
        admin: Farmer = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> KnowledgeDocItem:
        """Ingest a new verified agricultural publication into DB and immediately re-index FAISS vector store."""
        raw_key = body.doc_key or f"custom-{body.crop.lower()}-{uuid.uuid4().hex[:8]}"
        doc_key = "".join(ch if (ch.isalnum() or ch in "-_") else "-" for ch in raw_key.lower()).strip("-")
        if db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == doc_key)):
            raise HTTPException(status_code=409, detail=f"Document key '{doc_key}' already exists.")

        doc = KnowledgeDocument(
            doc_key=doc_key,
            crop=body.crop.strip(),
            crop_hi=(body.crop_hi or body.crop).strip(),
            disease_key=body.disease_key.strip() if body.disease_key else None,
            title_en=body.title_en.strip(),
            title_hi=(body.title_hi or body.title_en).strip(),
            source=body.source.strip(),
            source_url=(body.source_url or "").strip(),
            source_type=body.source_type.strip(),
            region=body.region.strip(),
            keywords_json=json.dumps(body.keywords, ensure_ascii=False),
            content_en=body.content_en.strip(),
            content_hi=body.content_hi.strip(),
            is_verified=True,
            created_by=admin.id,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        services.sync_rag_from_db(db)
        return _to_kb_item(doc)

    @application.delete("/api/v1/admin/knowledge/{doc_id}", tags=["Admin"])
    async def delete_knowledge_doc(
        doc_id: int,
        _admin: Farmer = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> Dict[str, Any]:
        doc = db.get(KnowledgeDocument, doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Knowledge document not found.")
        db.delete(doc)
        db.commit()
        chunks = services.sync_rag_from_db(db)
        return {"deleted": True, "id": doc_id, "chunks_indexed": chunks}

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run("backend.main:app", host=cfg.app_host, port=cfg.app_port, reload=cfg.app_debug)
