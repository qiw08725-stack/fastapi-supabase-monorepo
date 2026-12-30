"""
训练东海溶解氧（DO）反演模型 —— XGBoost 回归
=========================================================================
从 Supabase ocean_do 表读取历史观测数据，构造特征工程，训练 XGBoost
回归模型反演溶解氧浓度（μmol/L），输出：
  - models/do_xgboost.json     : 训练好的模型文件
  - models/do_metadata.json    : 特征列、评估指标、训练参数

用法（在 backend/ 目录下）：
    python -m scripts.train_do_model
=========================================================================
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import xgboost as xgb

# 项目路径
BACKEND_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BACKEND_DIR / "models"
MODELS_DIR.mkdir(exist_ok=True)

# 数据库连接（从 .env 读取）
def get_db_url() -> str:
    env_file = BACKEND_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("DATABASE_URL not found in backend/.env")


# ---------------------------------------------------------------------------
# 1. 读取数据
# ---------------------------------------------------------------------------
def load_data(limit: int | None = None) -> pd.DataFrame:
    """从 ocean_do 表读取观测数据，过滤无效值。

    431 万行全量训练太慢，默认采样 20 万行用于训练。
    """
    db_url = get_db_url()
    print(f"[1/5] 连接数据库，读取 ocean_do 表 (limit={limit})...")

    sql = """
        SELECT longitude, latitude, depth, year, month, do_value
        FROM ocean_do
        WHERE longitude IS NOT NULL
          AND latitude IS NOT NULL
          AND depth IS NOT NULL
          AND year IS NOT NULL
          AND month IS NOT NULL
          AND do_value IS NOT NULL
          AND do_value > 0
          AND do_value < 500          -- 过滤异常值（合理 DO 范围）
          AND id % 80 = 0             -- 按 id 取模采样（避免 ORDER BY RANDOM 临时空间）
    """

    t0 = time.time()
    with psycopg.connect(db_url, connect_timeout=30) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            cols = [desc.name for desc in cur.description]
    df = pd.DataFrame(rows, columns=cols)
    print(f"    读取到 {len(df):,} 行数据，耗时 {time.time() - t0:.1f}s")
    return df


# ---------------------------------------------------------------------------
# 2. 特征工程
# ---------------------------------------------------------------------------
FEATURE_COLUMNS = [
    "longitude",
    "latitude",
    "depth",
    "year",
    "month_sin",
    "month_cos",
    "lon_lat_interaction",   # 经纬度交互项
    "depth_squared",         # 深度平方（DO 通常随深度非线性变化）
]


def build_features(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """构造 ML 特征矩阵 X 和目标向量 y。"""
    print("[2/5] 特征工程...")
    X = pd.DataFrame()

    X["longitude"] = df["longitude"].astype(float)
    X["latitude"] = df["latitude"].astype(float)
    X["depth"] = df["depth"].astype(float)
    X["year"] = df["year"].astype(int)

    # 月份 sin/cos 编码（处理季节性周期）
    month_rad = 2 * np.pi * df["month"].astype(float) / 12.0
    X["month_sin"] = np.sin(month_rad)
    X["month_cos"] = np.cos(month_rad)

    # 交互特征
    X["lon_lat_interaction"] = X["longitude"] * X["latitude"]
    X["depth_squared"] = X["depth"] ** 2

    y = df["do_value"].astype(float)
    print(f"    特征矩阵: {X.shape}, 特征列: {list(X.columns)}")
    return X[FEATURE_COLUMNS], y


# ---------------------------------------------------------------------------
# 3. 训练 XGBoost
# ---------------------------------------------------------------------------
def train_model(X: pd.DataFrame, y: pd.Series) -> tuple[xgb.XGBRegressor, dict]:
    """训练 XGBoost 回归模型，返回模型和评估指标。"""
    print("[3/5] 划分训练/测试集 + 训练 XGBoost...")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"    训练集: {len(X_train):,} 行, 测试集: {len(X_test):,} 行")

    model = xgb.XGBRegressor(
        n_estimators=300,
        max_depth=8,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        min_child_weight=3,
        reg_lambda=1.0,
        random_state=42,
        n_jobs=-1,
        tree_method="hist",
    )

    t0 = time.time()
    model.fit(
        X_train, y_train,
        eval_set=[(X_test, y_test)],
        verbose=False,
    )
    train_time = time.time() - t0
    print(f"    训练耗时: {train_time:.1f}s")

    # 评估
    print("[4/5] 评估模型...")
    y_pred = model.predict(X_test)

    r2 = r2_score(y_test, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    mae = mean_absolute_error(y_test, y_pred)

    # 特征重要性
    importance = model.feature_importances_
    feat_imp = dict(zip(FEATURE_COLUMNS, importance.round(4).tolist()))

    metrics = {
        "r2": round(r2, 4),
        "rmse": round(rmse, 2),
        "mae": round(float(mae), 2),
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "train_time_sec": round(train_time, 1),
        "feature_importance": feat_imp,
    }

    print(f"    R²   = {r2:.4f}")
    print(f"    RMSE = {rmse:.2f} μmol/L")
    print(f"    MAE  = {mae:.2f} μmol/L")
    print(f"    特征重要性: {feat_imp}")

    return model, metrics


# ---------------------------------------------------------------------------
# 4. 保存模型 + 元数据
# ---------------------------------------------------------------------------
def save_model(model: xgb.XGBRegressor, metrics: dict):
    """保存模型文件和元数据。"""
    print("[5/5] 保存模型文件...")

    model_path = MODELS_DIR / "do_xgboost.json"
    model.save_model(str(model_path))
    print(f"    模型已保存: {model_path}")

    metadata = {
        "model_type": "xgboost_regressor",
        "target": "do_value",
        "target_unit": "umol/L",
        "feature_columns": FEATURE_COLUMNS,
        "metrics": metrics,
        "training_date": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    meta_path = MODELS_DIR / "do_metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False))
    print(f"    元数据已保存: {meta_path}")

    return metadata


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    # 采样 5 万行（Supabase 免费版临时空间有限，避免磁盘满）
    SAMPLE_SIZE = 50_000

    df = load_data(limit=SAMPLE_SIZE)
    X, y = build_features(df)
    model, metrics = train_model(X, y)
    metadata = save_model(model, metrics)

    print("\n" + "=" * 60)
    print("✅ 训练完成！")
    print(f"   R²   = {metrics['r2']}")
    print(f"   RMSE = {metrics['rmse']} μmol/L")
    print(f"   MAE  = {metrics['mae']} μmol/L")
    print("=" * 60)


if __name__ == "__main__":
    main()
