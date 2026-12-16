"""Alembic environment.

- Reads the database URL from the DATABASE_URL environment variable
  (backend/.env locally, platform Dashboard on Render/Zeabur), so no
  credential is ever committed in alembic.ini.
- Imports app.models so every table is registered on Base.metadata;
  target_metadata below is what --autogenerate diffs against.
"""

import os
import sys
from logging.config import fileConfig
from pathlib import Path
from urllib.parse import urlsplit

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

# Make the backend/ directory importable no matter where the alembic
# command is invoked from.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

from app import models  # noqa: E402,F401  (import registers all tables)
from app.database import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy backend/.env.example to "
            "backend/.env and fill in your Supabase connection string, "
            "or set DATABASE_URL in the Render/Zeabur Dashboard."
        )
    # Same psycopg 3 scheme normalization as app/database.py.
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


DATABASE_URL = _database_url()
# configparser treats % as interpolation syntax; escape it so
# URL-encoded passwords (e.g. %40 for @) survive intact.
config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of connecting (alembic upgrade --sql)."""
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to Supabase and apply migrations for real."""
    connect_args = {}
    if urlsplit(DATABASE_URL).port == 6543:
        # Transaction Pooler: prepared statements are not supported.
        connect_args["prepare_threshold"] = None

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
