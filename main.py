"""
main.py — Root ASGI entrypoint re-exporting the FastAPI app from `backend.main`.

Enables zero-config FastAPI discovery on Vercel (`main:app`), Railway/Railpack,
Render, and `uvicorn main:app` / `fastapi run main.py`.
"""

from backend.main import app

__all__ = ["app"]


if __name__ == "__main__":
    import uvicorn

    from backend.config import get_settings

    cfg = get_settings()
    uvicorn.run("backend.main:app", host=cfg.app_host, port=cfg.app_port, reload=cfg.app_debug)
