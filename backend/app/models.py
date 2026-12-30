"""ORM models. Add new tables here, then generate a migration:

    alembic revision --autogenerate -m "describe the change"
    alembic upgrade head

Alembic discovers tables through ``Base.metadata`` (see alembic/env.py),
so every model module must be imported there / via this module.
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    func,
)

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


class OceanDO(Base):
    """East China Sea dissolved-oxygen (DO) observation dataset.

    Ingested from ``D:\\RODCCS_DO2.nc`` (Regional Ocean Database of East
    China Sea, ~4.3M rows) on 2026-12-30. The table was created via a
    one-off SQL script (not through Alembic), so this model only needs to
    mirror the existing schema for ORM access.

    Fields map 1:1 to the NetCDF variables:
    - longitude / latitude: degrees_east / degrees_north
    - depth: meters
    - year / month / day: sampling date
    - time_minute: minute-of-day (0-1440)
    - qc_flag: 6-digit quality control (hundred-thousands place = location)
    - data_source_id: 1=Argo, 2=CCHDO, 3=NESSDC, 4=CoastDOM, 5=GLODAPv2, 6=R2R
    - do_value: dissolved oxygen concentration, umol/L
    """

    __tablename__ = "ocean_do"
    __table_args__ = (
        Index("idx_ocean_do_location", "longitude", "latitude", "depth"),
        Index("idx_ocean_do_year", "year"),
        Index("idx_ocean_do_do_value", "do_value"),
    )

    id = Column(BigInteger, primary_key=True)
    longitude = Column(Float)
    latitude = Column(Float)
    depth = Column(Float)
    year = Column(Integer)
    month = Column(Integer)
    day = Column(Integer)
    time_minute = Column(Float)
    qc_flag = Column(Integer)
    data_source_id = Column(Integer)
    do_value = Column(Float)
