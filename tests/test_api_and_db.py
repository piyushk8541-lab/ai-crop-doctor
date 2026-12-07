"""End-to-end API, database, security, EXIF-stripping, auth & rate-limiting tests."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image


def _make_jpeg_with_exif_gps() -> bytes:
    """Create a realistic JPEG carrying embedded EXIF tags to verify metadata stripping."""
    src = Path("data/samples/healthy_crop_leaf.jpg")
    with Image.open(src) as im:
        exif = im.getexif()
        exif[271] = "FarmerPhoneMake"
        exif[305] = "SecretGPSCameraApp"
        buf = io.BytesIO()
        im.save(buf, format="JPEG", exif=exif.tobytes())
        return buf.getvalue()


def test_health_and_bihar_metadata_and_samples(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["database"]["connected"] is True
    assert body["rag"]["documents_indexed"] >= 10
    assert body["agents"]["framework"] == "langgraph"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"

    meta = client.get("/api/v1/meta/bihar")
    assert meta.status_code == 200
    assert len(meta.json()["districts"]) >= 10
    assert len(meta.json()["crops_catalog"]) >= 6

    samples = client.get("/api/v1/samples")
    assert samples.status_code == 200
    assert len(samples.json()["items"]) == 5


def test_detect_disease_upload_exif_strip_and_validation(client: TestClient) -> None:
    # 1. Reject invalid file type
    bad = client.post(
        "/api/v1/detect-disease",
        files={"file": ("malware.txt", b"hello world", "text/plain")},
    )
    assert bad.status_code == 400

    # 2. Reject spoofed image extension with garbage bytes
    spoof = client.post(
        "/api/v1/detect-disease",
        files={"file": ("fake.jpg", b"not real jpeg bytes", "image/jpeg")},
    )
    assert spoof.status_code == 400

    # 3. Valid JPEG with EXIF metadata -> succeeds and strips EXIF from saved upload
    jpeg_bytes = _make_jpeg_with_exif_gps()
    ok = client.post(
        "/api/v1/detect-disease",
        files={"file": ("leaf.jpg", jpeg_bytes, "image/jpeg")},
        data={"crop_hint": "Tomato", "district": "Patna", "language": "hi"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["disease_key"] == "Tomato___healthy"
    assert data["is_demo_mode"] is True
    assert data["image_url"].startswith("/api/v1/uploads/")
    assert len(data["citations"]) >= 1

    # Confirm fetched saved image contains zero EXIF tags
    img_resp = client.get(data["image_url"])
    assert img_resp.status_code == 200
    with Image.open(io.BytesIO(img_resp.content)) as saved_img:
        assert len(saved_img.getexif()) == 0

    # Confirm path traversal blocked on upload serving
    trav = client.get("/api/v1/uploads/..%2Fschema.sql")
    assert trav.status_code in {400, 404}


def test_monitor_field_5_agent_endpoint_and_history_and_alerts(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/monitor-field",
        data={
            "sample_id": "potato_late_blight",
            "crop_hint": "Potato",
            "district": "Nalanda",
            "language": "hi",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["detection"]["disease_key"] == "Potato___Late_blight"
    assert len(body["agent_trace"]) == 5
    assert body["requires_human_verification"] is True
    assert body["alert_created_id"] is not None

    det_id = body["detection"]["id"]
    detail = client.get(f"/api/v1/detection-history/{det_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == det_id

    hist = client.get("/api/v1/detection-history", params={"crop": "Potato", "severity": "high"})
    assert hist.status_code == 200
    assert hist.json()["total"] >= 1

    # Alerts & mark as read
    alerts = client.get("/api/v1/alerts")
    assert alerts.status_code == 200
    alert_id = body["alert_created_id"]
    mark = client.patch(f"/api/v1/alerts/{alert_id}/read")
    assert mark.status_code == 200
    assert mark.json()["is_read"] is True


def test_ask_advisory_endpoint_and_history(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/ask-advisory",
        json={
            "question": "धान में झोंका रोग की रोकथाम कैसे करें?",
            "language": "hi",
            "crop_hint": "Rice",
            "district": "Rohtas",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["language"] == "hi"
    assert len(body["sources"]) >= 1
    assert body["id"] is not None

    hist = client.get("/api/v1/advisory-history")
    assert hist.status_code == 200
    assert hist.json()["total"] >= 1


def test_auth_pii_masking_and_admin_rbac_and_knowledge_crud(client: TestClient) -> None:
    # Register new farmer
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Sita Devi",
            "email": "sita.devi@example.in",
            "password": "StrongPassword@1",
            "phone": "+91-9835099876",
            "district": "Muzaffarpur",
            "language": "hi",
        },
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["user"]["phone_masked"] == "******9876"
    assert "9835099876" not in str(reg_body["user"])
    farmer_headers = {"Authorization": f"Bearer {reg_body['access_token']}"}

    # Farmer cannot access admin routes
    assert client.get("/api/v1/admin/overview", headers=farmer_headers).status_code == 403
    assert client.get("/api/v1/admin/overview").status_code == 401

    # Farmer can create their own field
    fld = client.post(
        "/api/v1/fields",
        headers=farmer_headers,
        json={"name": "East Litchi Orchard", "crop_type": "Litchi", "area_hectares": 1.5, "district": "Muzaffarpur"},
    )
    assert fld.status_code == 201

    # Admin login with seeded demo admin account
    adm_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cropdoctor.in", "password": "AdminCrop@2026"},
    )
    assert adm_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

    overview = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    pending = overview.json()["pending_queue"]
    assert len(pending) >= 1

    # Verify a pending detection
    target_id = pending[0]["id"]
    ver = client.patch(
        f"/api/v1/detection-history/{target_id}/verify",
        headers=admin_headers,
        json={"verification_status": "verified", "verification_notes": "Confirmed via KVK review."},
    )
    assert ver.status_code == 200
    assert ver.json()["verification_status"] == "verified"

    # Admin adds a new verified knowledge doc -> dynamically indexed into FAISS
    add_doc = client.post(
        "/api/v1/admin/knowledge",
        headers=admin_headers,
        json={
            "crop": "Lentil",
            "crop_hi": "मसूर",
            "title_en": "Bihar Lentil (Masoor) Wilt Prevention",
            "title_hi": "बिहार मसूर उकठा रोग से बचाव",
            "source": "ICAR-IIPR Kanpur & BAU Sabour",
            "keywords": ["lentil", "masoor", "मसूर", "wilt", "उकठा"],
            "content_en": "Use wilt-tolerant lentil varieties in Mokama Tal region of Bihar and practice crop rotation.",
            "content_hi": "बिहार के मोकामा टाल क्षेत्र में उकठा-रोधी मसूर किस्में बोएँ व फसल चक्र अपनाएं।",
        },
    )
    assert add_doc.status_code == 201
    doc_id = add_doc.json()["id"]

    # Immediately retrievable via RAG endpoint
    q = client.post("/api/v1/ask-advisory", json={"question": "masoor lentil wilt in Mokama Tal Bihar", "language": "en"})
    assert q.status_code == 200
    assert any("Lentil" in s["title"] for s in q.json()["sources"])

    # Delete custom doc
    assert client.delete(f"/api/v1/admin/knowledge/{doc_id}", headers=admin_headers).status_code == 200


def test_rate_limiter_enforces_429(client: TestClient) -> None:
    from backend.main import services

    original = services.rate_limiter.max_requests
    services.rate_limiter.max_requests = 3
    services.rate_limiter.reset()
    try:
        assert client.get("/api/v1/alerts").status_code == 200
        assert client.get("/api/v1/alerts").status_code == 200
        assert client.get("/api/v1/alerts").status_code == 200
        fourth = client.get("/api/v1/alerts")
        assert fourth.status_code == 429
        assert "Retry-After" in fourth.headers
    finally:
        services.rate_limiter.max_requests = original
        services.rate_limiter.reset()
