"""Pydantic request/response schemas (API contract, separate from ORM)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    is_done: bool = False


class ItemUpdate(BaseModel):
    """Full replacement payload for PUT."""

    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    is_done: bool = False


class ItemPatch(BaseModel):
    """Partial update payload for PATCH; omitted fields stay unchanged."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    is_done: bool | None = None


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    is_done: bool
    created_at: datetime
    updated_at: datetime


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=10000)


class NoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str | None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Ocean DO (East China Sea dissolved oxygen observations)
# ---------------------------------------------------------------------------


class OceanDORead(BaseModel):
    """A single DO observation row."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    longitude: float | None
    latitude: float | None
    depth: float | None
    year: int | None
    month: int | None
    day: int | None
    time_minute: float | None
    qc_flag: int | None
    data_source_id: int | None
    do_value: float | None


class OceanDOStats(BaseModel):
    """Aggregate statistics over the whole ocean_do table."""

    total_rows: int
    lon_min: float | None
    lon_max: float | None
    lat_min: float | None
    lat_max: float | None
    depth_min: float | None
    depth_max: float | None
    year_min: int | None
    year_max: int | None
    do_min: float | None
    do_max: float | None


class YearCount(BaseModel):
    year: int
    count: int


class SourceCount(BaseModel):
    data_source_id: int
    count: int


class HeatmapPoint(BaseModel):
    """One aggregated grid cell for spatial heatmap rendering."""

    longitude: float
    latitude: float
    avg_do: float
    count: int


# ---------------------------------------------------------------------------
# DO Inversion (XGBoost ML model inference)
# ---------------------------------------------------------------------------


class DOInferRequest(BaseModel):
    """Input for DO inversion inference.

    All spatial/temporal features needed by the trained XGBoost model.
    """

    longitude: float
    latitude: float
    depth: float
    month: int  # 1-12
    year: int = 2020


class DOInferResponse(BaseModel):
    """Predicted DO concentration + model metadata."""

    do_value: float  # μmol/L
    model_type: str
    r2: float
    feature_importance: dict[str, float]


class DOGridInferRequest(BaseModel):
    """Batch inference over a regular lon/lat grid for 3D heatmap rendering.

    The backend fills a gridSize x gridSize matrix of DO values covering the
    lon/lat bounding box at a fixed depth/month, so the frontend can color the
    3D sea surface with real XGBoost outputs instead of a synthetic field.
    """

    lon_min: float = 122.0
    lon_max: float = 128.0
    lat_min: float = 26.0
    lat_max: float = 32.0
    depth: float = 30.0
    month: int = 6  # 1-12
    year: int = 2020
    grid_size: int = 32  # grid_size x grid_size cells (keep small for speed)


class DOGridInferResponse(BaseModel):
    """Flattened DO matrix + grid geometry for the 3D heatmap."""

    grid_size: int
    lon_min: float
    lon_max: float
    lat_min: float
    lat_max: float
    depth: float
    month: int
    do_matrix: list[float]  # length = grid_size * grid_size, row-major (lat ascending)
    do_min: float
    do_max: float
