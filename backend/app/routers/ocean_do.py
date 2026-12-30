"""API router for East China Sea dissolved-oxygen (DO) observations.

Mounted in app/main.py under the /api prefix: /api/ocean-do

Endpoints:
- GET /api/ocean-do/stats        -- global min/max ranges + total row count
- GET /api/ocean-do/years        -- row count per year (for timeline charts)
- GET /api/ocean-do/sources      -- row count per data source
- GET /api/ocean-do/query        -- filter by lon/lat/year/depth, paginated
- GET /api/ocean-do/heatmap      -- aggregated lon/lat grid for spatial rendering
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/ocean-do", tags=["ocean-do"])


@router.get("/stats", response_model=schemas.OceanDOStats)
def get_stats(db: Session = Depends(get_db)):
    """Global statistics: total rows + min/max for each dimension."""
    row = db.query(
        func.count(models.OceanDO.id),
        func.min(models.OceanDO.longitude),
        func.max(models.OceanDO.longitude),
        func.min(models.OceanDO.latitude),
        func.max(models.OceanDO.latitude),
        func.min(models.OceanDO.depth),
        func.max(models.OceanDO.depth),
        func.min(models.OceanDO.year),
        func.max(models.OceanDO.year),
        func.min(models.OceanDO.do_value),
        func.max(models.OceanDO.do_value),
    ).one()
    (
        total,
        lon_min, lon_max,
        lat_min, lat_max,
        depth_min, depth_max,
        year_min, year_max,
        do_min, do_max,
    ) = row
    return schemas.OceanDOStats(
        total_rows=total,
        lon_min=lon_min, lon_max=lon_max,
        lat_min=lat_min, lat_max=lat_max,
        depth_min=depth_min, depth_max=depth_max,
        year_min=year_min, year_max=year_max,
        do_min=do_min, do_max=do_max,
    )


@router.get("/years", response_model=list[schemas.YearCount])
def get_years(db: Session = Depends(get_db)):
    """Row count grouped by year (for a timeline/bar chart)."""
    rows = (
        db.query(models.OceanDO.year, func.count(models.OceanDO.id))
        .filter(models.OceanDO.year.isnot(None))
        .group_by(models.OceanDO.year)
        .order_by(models.OceanDO.year)
        .all()
    )
    return [schemas.YearCount(year=int(y), count=c) for y, c in rows]


@router.get("/sources", response_model=list[schemas.SourceCount])
def get_sources(db: Session = Depends(get_db)):
    """Row count grouped by data source ID."""
    rows = (
        db.query(models.OceanDO.data_source_id, func.count(models.OceanDO.id))
        .filter(models.OceanDO.data_source_id.isnot(None))
        .group_by(models.OceanDO.data_source_id)
        .order_by(models.OceanDO.data_source_id)
        .all()
    )
    return [schemas.SourceCount(data_source_id=int(s), count=c) for s, c in rows]


@router.get("/query", response_model=list[schemas.OceanDORead])
def query_observations(
    db: Session = Depends(get_db),
    year: int | None = Query(default=None, description="Filter by sampling year"),
    min_depth: float | None = Query(default=None, description="Minimum depth (m)"),
    max_depth: float | None = Query(default=None, description="Maximum depth (m)"),
    min_lon: float | None = Query(default=None, description="Minimum longitude"),
    max_lon: float | None = Query(default=None, description="Maximum longitude"),
    min_lat: float | None = Query(default=None, description="Minimum latitude"),
    max_lat: float | None = Query(default=None, description="Maximum latitude"),
    limit: int = Query(default=100, ge=1, le=1000, description="Max rows to return"),
    offset: int = Query(default=0, ge=0, description="Rows to skip"),
):
    """Filter DO observations by optional spatial / temporal window, paginated."""
    q = db.query(models.OceanDO)
    if year is not None:
        q = q.filter(models.OceanDO.year == year)
    if min_depth is not None:
        q = q.filter(models.OceanDO.depth >= min_depth)
    if max_depth is not None:
        q = q.filter(models.OceanDO.depth <= max_depth)
    if min_lon is not None:
        q = q.filter(models.OceanDO.longitude >= min_lon)
    if max_lon is not None:
        q = q.filter(models.OceanDO.longitude <= max_lon)
    if min_lat is not None:
        q = q.filter(models.OceanDO.latitude >= min_lat)
    if max_lat is not None:
        q = q.filter(models.OceanDO.latitude <= max_lat)

    rows = q.order_by(models.OceanDO.id).offset(offset).limit(limit).all()
    return rows


@router.get("/heatmap", response_model=list[schemas.HeatmapPoint])
def get_heatmap(
    db: Session = Depends(get_db),
    year: int | None = Query(default=None, description="Filter by sampling year"),
    grid_size: float = Query(
        default=0.5,
        ge=0.1,
        le=5.0,
        description="Grid cell size in degrees (0.1 ~ 5.0)",
    ),
    min_depth: float | None = Query(default=None, description="Minimum depth (m)"),
    max_depth: float | None = Query(default=None, description="Maximum depth (m)"),
    limit: int = Query(default=2000, ge=1, le=10000, description="Max grid cells"),
):
    """Aggregate DO observations into a lon/lat grid for spatial heatmap rendering.

    Uses PostgreSQL ``width_bucket`` + ``floor`` to snap each observation to a
    ``grid_size``-degree cell, then returns the average DO and count per cell.
    """
    # Build the floor expressions that group rows into grid cells.
    lon_cell = func.floor(models.OceanDO.longitude / grid_size) * grid_size
    lat_cell = func.floor(models.OceanDO.latitude / grid_size) * grid_size

    q = db.query(
        lon_cell.label("longitude"),
        lat_cell.label("latitude"),
        func.avg(models.OceanDO.do_value).label("avg_do"),
        func.count(models.OceanDO.id).label("count"),
    ).filter(
        models.OceanDO.longitude.isnot(None),
        models.OceanDO.latitude.isnot(None),
        models.OceanDO.do_value.isnot(None),
    )

    if year is not None:
        q = q.filter(models.OceanDO.year == year)
    if min_depth is not None:
        q = q.filter(models.OceanDO.depth >= min_depth)
    if max_depth is not None:
        q = q.filter(models.OceanDO.depth <= max_depth)

    rows = (
        q.group_by(lon_cell, lat_cell)
        .order_by(func.count(models.OceanDO.id).desc())
        .limit(limit)
        .all()
    )

    if not rows:
        raise HTTPException(status_code=404, detail="No observations match the query")

    return [
        schemas.HeatmapPoint(
            longitude=float(r.longitude),
            latitude=float(r.latitude),
            avg_do=float(r.avg_do),
            count=int(r.count),
        )
        for r in rows
    ]
