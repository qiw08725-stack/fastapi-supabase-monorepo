"""SQLAlchemy engine / session setup, tuned for Supabase + free-tier hosting.

Key decisions:
- psycopg 3 driver via the ``postgresql+psycopg://`` dialect prefix.
- ``pool_pre_ping=True``: Render/Zeabur free containers sleep when idle.
  On wake-up, pooled connections may already be dead on the Supabase
  side; pre-ping tests each connection before use and transparently
  replaces dead ones instead of raising "server closed the connection".
- Small pool (5 + 2 overflow): Supabase free tier caps total
  connections, and every running instance holds its own pool. Keep this
  small; scale by adding instances only after checking your plan limits.
- Transaction Pooler (PgBouncer, port 6543) does not support
  server-side prepared statements, so ``prepare_threshold=None`` is
  passed automatically when port 6543 is detected.
"""

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Load backend/.env for local development. On Render/Zeabur the
# variables come from the platform Dashboard and no .env file exists,
# in which case load_dotenv is a harmless no-op.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _normalize_database_url(url: str) -> str:
    """Force the psycopg 3 dialect prefix.

    Supabase hands out ``postgresql://...`` (and some tools emit the
    legacy ``postgres://...``). SQLAlchemy would pick psycopg2 for a
    bare ``postgresql://`` URL, which is not installed, so rewrite the
    scheme explicitly.
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


_raw_database_url = os.getenv("DATABASE_URL", "").strip()
if not _raw_database_url:
    raise RuntimeError(
        "DATABASE_URL is not set. Copy backend/.env.example to "
        "backend/.env and fill in your Supabase connection string, "
        "or set DATABASE_URL in the Render/Zeabur Dashboard."
    )

DATABASE_URL = _normalize_database_url(_raw_database_url)

_connect_args: dict = {}
if urlsplit(DATABASE_URL).port == 6543:
    # Supabase Transaction Pooler (PgBouncer transaction mode):
    # disable psycopg's automatic prepared statements, otherwise
    # queries fail with "prepared statement already exists" errors
    # when connections are multiplexed between clients.
    _connect_args["prepare_threshold"] = None

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # survive free-container sleep/wake cycles
    pool_size=5,  # stay well under Supabase free-tier connection caps
    max_overflow=2,
    pool_recycle=1800,  # recycle connections older than 30 minutes
    pool_timeout=30,
    connect_args=_connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
