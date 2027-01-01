"""DO inversion inference router.

Loads the trained XGBoost model and provides a POST endpoint for
predicting dissolved oxygen concentration from spatial/temporal features.

Mounted at: /api/v1/ocean-do/infer
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from fastapi import APIRouter, HTTPException

from .. import schemas

router = APIRouter(prefix="/v1/ocean-do", tags=["do-inference"])

# ---------------------------------------------------------------------------
# Lazy-load model + metadata
# ---------------------------------------------------------------------------
MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "models"
MODEL_PATH = MODELS_DIR / "do_xgboost.json"
META_PATH = MODELS_DIR / "do_metadata.json"

_model = None
_metadata = None


def _load_model():
    """Load XGBoost model + metadata on first request."""
    global _model, _metadata
    if _model is not None:
        return

    if not MODEL_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Model file not found at {MODEL_PATH}. Run scripts/train_do_model.py first.",
        )

    try:
        import xgboost as xgb

        _model = xgb.XGBRegressor()
        _model.load_model(str(MODEL_PATH))
    except Exception as exc:  # noqa: BLE001 - surface the root cause for debugging
        xgb_version = "unknown"
        try:
            import xgboost as _xgb

            xgb_version = _xgb.__version__
        except Exception:
            pass
        raise HTTPException(
            status_code=500,
            detail=(
                f"Failed to load XGBoost model: {type(exc).__name__}: {exc}. "
                f"xgboost version: {xgb_version}"
            ),
        ) from exc

    if META_PATH.exists():
        _metadata = json.loads(META_PATH.read_text())
    else:
        _metadata = {"metrics": {}, "feature_columns": []}


# ---------------------------------------------------------------------------
# Feature engineering (mirrors training script)
# ---------------------------------------------------------------------------
FEATURE_COLUMNS = [
    "longitude",
    "latitude",
    "depth",
    "year",
    "month_sin",
    "month_cos",
    "lon_lat_interaction",
    "depth_squared",
]


def build_feature_vector(req: schemas.DOInferRequest) -> np.ndarray:
    """Construct the feature vector matching training-time order."""
    month_rad = 2 * np.pi * req.month / 12.0
    features = np.array(
        [
            req.longitude,
            req.latitude,
            req.depth,
            req.year,
            np.sin(month_rad),
            np.cos(month_rad),
            req.longitude * req.latitude,
            req.depth ** 2,
        ],
        dtype=np.float32,
    )
    return features.reshape(1, -1)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/infer", response_model=schemas.DOInferResponse)
def infer_do(req: schemas.DOInferRequest):
    """Predict dissolved oxygen concentration using the trained XGBoost model.

    Input: longitude, latitude, depth, month, year
    Output: predicted DO (μmol/L) + model R² score + feature importance
    """
    _load_model()

    X = build_feature_vector(req)
    do_value = float(_model.predict(X)[0])

    # Clamp to reasonable range
    do_value = max(0.0, do_value)

    metrics = _metadata.get("metrics", {})
    return schemas.DOInferResponse(
        do_value=round(do_value, 2),
        model_type="xgboost_regressor",
        r2=metrics.get("r2", 0.0),
        feature_importance=metrics.get("feature_importance", {}),
    )


@router.get("/model-info")
def model_info():
    """Return model metadata (metrics, feature columns, training date)."""
    _load_model()
    return _metadata


@router.post("/infer-grid", response_model=schemas.DOGridInferResponse)
def infer_do_grid(req: schemas.DOGridInferRequest):
    """Batch XGBoost inference over a regular lon/lat grid.

    Produces a grid_size x grid_size DO matrix (row-major, latitude ascending)
    covering the requested bounding box at a fixed depth/month. This feeds the
    3D sea-surface heatmap with real model outputs instead of a synthetic field.
    """
    _load_model()

    n = max(4, min(64, int(req.grid_size)))  # clamp grid size for safety
    month_rad = 2 * np.pi * req.month / 12.0
    month_sin = float(np.sin(month_rad))
    month_cos = float(np.cos(month_rad))

    lons = np.linspace(req.lon_min, req.lon_max, n, dtype=np.float32)
    lats = np.linspace(req.lat_min, req.lat_max, n, dtype=np.float32)

    # Build the full batch feature matrix (n*n rows x 8 features) in one go.
    lon_grid, lat_grid = np.meshgrid(lons, lats)  # shape (n, n) each
    lon_flat = lon_grid.ravel()
    lat_flat = lat_grid.ravel()
    depth_col = np.full(lon_flat.shape, req.depth, dtype=np.float32)
    year_col = np.full(lon_flat.shape, req.year, dtype=np.float32)

    X = np.column_stack(
        [
            lon_flat,
            lat_flat,
            depth_col,
            year_col,
            np.full(lon_flat.shape, month_sin, dtype=np.float32),
            np.full(lon_flat.shape, month_cos, dtype=np.float32),
            lon_flat * lat_flat,
            depth_col ** 2,
        ]
    ).astype(np.float32)

    preds = _model.predict(X)
    preds = np.clip(preds, 0.0, None)

    return schemas.DOGridInferResponse(
        grid_size=n,
        lon_min=req.lon_min,
        lon_max=req.lon_max,
        lat_min=req.lat_min,
        lat_max=req.lat_max,
        depth=req.depth,
        month=req.month,
        do_matrix=[round(float(v), 2) for v in preds.tolist()],
        do_min=round(float(preds.min()), 2),
        do_max=round(float(preds.max()), 2),
    )
