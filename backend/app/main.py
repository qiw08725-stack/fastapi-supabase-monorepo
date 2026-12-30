"""FastAPI application entry point.

Local run (from backend/):
    uvicorn app.main:app --reload --port 8000

Production (Render/Zeabur start command):
    alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
"""

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .database import engine
from .routers import items, notes, ocean_do, do_infer

app = FastAPI(title="FastAPI + Supabase Monorepo API", version="0.1.0")

# ALLOWED_ORIGINS is a comma-separated allow-list, e.g.
# "http://localhost:5173,https://your-frontend.vercel.app".
# Never use "*" together with credentials in production.
_allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(items.router, prefix="/api")
app.include_router(notes.router, prefix="/api")
app.include_router(ocean_do.router, prefix="/api")
app.include_router(do_infer.router, prefix="/api")


@app.get("/")
def root():
    return {"service": "fastapi-supabase-api", "docs": "/docs"}


@app.get("/health")
def health():
    """Liveness probe for Render/Zeabur.

    Deliberately does NOT touch the database: the platform uses this
    to decide whether the container is up, and a transient database
    hiccup should not get the whole service killed/restarted.
    """
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    """Readiness check that verifies the Supabase connection works."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - report, don't crash
        raise HTTPException(
            status_code=503, detail=f"database unreachable: {exc}"
        ) from exc
    return {"status": "ok", "database": "connected"}
