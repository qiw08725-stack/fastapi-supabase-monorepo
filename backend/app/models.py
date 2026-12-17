"""ORM models. Add new tables here, then generate a migration:

    alembic revision --autogenerate -m "describe the change"
    alembic upgrade head

Alembic discovers tables through ``Base.metadata`` (see alembic/env.py),
so every model module must be imported there / via this module.
"""

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, func

from .database import Base


class Item(Base):
    """Example table demonstrating a full CRUD resource."""

    __tablename__ = "items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, index=True)
    description = Column(Text, nullable=True)
    is_done = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Note(Base):
    """Demo table added 2026-12-17 to show how to add a table.

    Fields: id / title / content / created_at / updated_at.
    Migration: alembic/versions/0002_create_notes.py
    API: /api/notes (see app/routers/notes.py)
    """

    __tablename__ = "notes"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    content = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
