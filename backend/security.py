"""
backend/security.py — Authentication, Password Hashing, Rate Limiting,
Secure Image Upload Validation (with EXIF GPS stripping), and PII Masking.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import os
import re
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db import get_db
from backend.models_db import Farmer

ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_-]{8,128}\.(jpg|jpeg|png|webp)$")
PBKDF2_ITERATIONS = 200_000

bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Salted PBKDF2-SHA256 Password Hashing (zero native bcrypt dependency issues)
# ---------------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_s, salt, hex_digest = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), hex_digest)
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# JWT Tokens & Auth Dependencies
# ---------------------------------------------------------------------------
def create_access_token(farmer: Farmer, expires_minutes: Optional[int] = None) -> str:
    settings = get_settings()
    ttl = expires_minutes if expires_minutes is not None else settings.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(farmer.id),
        "email": farmer.email,
        "role": farmer.role,
        "district": farmer.district,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> Dict[str, object]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.") from exc


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[Farmer]:
    if credentials is None or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    user_id = int(str(payload.get("sub", "0")))
    farmer = db.get(Farmer, user_id)
    if farmer is None or not farmer.is_active:
        return None
    return farmer


def require_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Farmer:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    payload = decode_access_token(credentials.credentials)
    user_id = int(str(payload.get("sub", "0")))
    farmer = db.get(Farmer, user_id)
    if farmer is None or not farmer.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found or disabled.")
    return farmer


def require_admin(user: Farmer = Depends(require_user)) -> Farmer:
    if user.role not in {"admin", "agronomist"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or verified agronomist role required.",
        )
    return user


# ---------------------------------------------------------------------------
# Privacy Helpers (Mask Phone & Coarse Location)
# ---------------------------------------------------------------------------
def mask_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "****"
    return f"******{digits[-4:]}"


def coarsen_coord(value: Optional[float]) -> Optional[float]:
    """Round GPS coordinates to 2 decimal places (~1.1 km) to protect farmer home privacy."""
    if value is None:
        return None
    return round(float(value), 2)


# ---------------------------------------------------------------------------
# Secure Image Upload Validation & EXIF/GPS Stripping
# ---------------------------------------------------------------------------
async def validate_and_save_upload(
    file: UploadFile,
    upload_dir: Path,
    max_bytes: int,
    max_edge_px: int = 1600,
) -> Tuple[str, Path, int]:
    """
    Validate uploaded crop photo safely:
    1. Check MIME type allowlist (JPEG, PNG, WEBP)
    2. Enforce strict byte size limit (streamed read up to max_bytes + 1)
    3. Verify actual image bytes via Pillow (prevents polyglot/spoofed extensions)
    4. Strip ALL EXIF metadata (including farmer GPS location!) by re-encoding clean RGB JPEG
    5. Save under a non-guessable UUID filename inside `upload_dir`
    """
    content_type = (file.content_type or "").lower().strip()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Please upload a JPEG, PNG, or WEBP crop photo.",
        )

    raw = await file.read(max_bytes + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw) > max_bytes:
        limit_mb = round(max_bytes / (1024 * 1024), 1)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {limit_mb} MB.",
        )

    try:
        with Image.open(io.BytesIO(raw)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in ALLOWED_PIL_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid image binary. Only JPEG, PNG, and WEBP images are permitted.",
                )
            probe.verify()

        with Image.open(io.BytesIO(raw)) as img:
            # Apply EXIF orientation visually BEFORE stripping all EXIF metadata (including GPS!)
            img = ImageOps.exif_transpose(img)
            w, h = img.size
            if w < 32 or h < 32:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image dimensions too small (minimum 32x32 pixels).",
                )
            rgb = img.convert("RGB")
            if max(w, h) > max_edge_px:
                rgb.thumbnail((max_edge_px, max_edge_px), Image.Resampling.LANCZOS)

            clean_filename = f"scan_{uuid.uuid4().hex}.jpg"
            upload_dir.mkdir(parents=True, exist_ok=True)
            dest = (upload_dir / clean_filename).resolve()
            # Path traversal guard
            if upload_dir.resolve() not in dest.parents:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload target path.")

            # Save freshly constructed pixel data without exif/icc/gps metadata
            clean_img = Image.new("RGB", rgb.size)
            clean_img.paste(rgb)
            clean_img.save(dest, format="JPEG", quality=88, optimize=True)
            saved_size = dest.stat().st_size
            return clean_filename, dest, saved_size
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not verify image file. Please upload a valid JPEG, PNG, or WEBP photograph.",
        ) from exc


def validate_safe_filename(filename: str) -> str:
    """Ensure requested upload/sample filename contains zero traversal segments."""
    base = os.path.basename(filename)
    if base != filename or not SAFE_FILENAME_RE.match(base):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename.")
    return base


# ---------------------------------------------------------------------------
# Sliding-Window In-Memory Rate Limiter
# ---------------------------------------------------------------------------
class SlidingWindowRateLimiter:
    """Lightweight per-IP sliding-window rate limiter (60-second window)."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> Tuple[bool, int, int]:
        """Returns `(allowed, remaining, reset_seconds)`."""
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return False, 0, retry_after

        bucket.append(now)
        remaining = max(0, self.max_requests - len(bucket))
        return True, remaining, self.window_seconds

    def reset(self) -> None:
        self._hits.clear()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"
