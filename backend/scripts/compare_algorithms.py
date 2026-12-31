"""
多算法对比实验 —— 溶解氧反演模型
=========================================================================
在与 train_do_model.py 完全相同的数据采样、特征工程、训练/测试划分下，
横向对比 5 种回归算法的性能（R² / RMSE / MAE / 训练耗时），输出对比表：

  1. LinearRegression      (线性基线)
  2. RandomForest          (随机森林)
  3. GradientBoosting     (sklearn GBDT)
  4. XGBoost              (XGBRegressor)
  5. LightGBM             (LGBMRegressor，可选，未安装则自动跳过)

输出：
  - 控制台对比表（可直接截图放论文）
  - models/algorithm_comparison.json  结构化结果（供后续绘图）

用法（在 backend/ 目录下，需先设置 PYTHONPATH 指向 pylibs）：
    $env:PYTHONPATH = "pylibs;."
    python -m scripts.compare_algorithms
=========================================================================
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

# 复用训练脚本的特征工程，保证对比公平；数据加载改为分批（Supabase 免费版
# 一次性 fetch 5 万行容易触发 SSL 中断，按 memory 教训改为断点分批读取）
from scripts.train_do_model import FEATURE_COLUMNS, build_features, get_db_url

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
MODELS_DIR.mkdir(exist_ok=True)


def load_data_batch() -> pd.DataFrame:
    """分批从 ocean_do 表读取采样数据，避免一次性 fetch 导致 SSL 中断。

    Supabase 免费版大批量读取易断连，这里用服务端游标（ named cursor ）
    分块拉取，每块 5000 行。
    """
    db_url = get_db_url()
    print("[1/5] 连接数据库，分批读取 ocean_do 采样数据...")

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
          AND do_value < 500
          AND id % 80 = 0
    """

    t0 = time.time()
    rows: list[tuple] = []
    cols: list[str] = []
    with psycopg.connect(db_url, connect_timeout=30) as conn:
        # named cursor 服务端分批，避免一次性把结果集拉进内存
        with conn.cursor(name="do_fetch") as cur:
            cur.itersize = 5000
            cur.execute(sql)
            cols = [desc.name for desc in cur.description]
            while True:
                batch = cur.fetchmany(5000)
                if not batch:
                    break
                rows.extend(batch)
                print(f"    已读取 {len(rows):,} 行...")

    df = pd.DataFrame(rows, columns=cols)
    print(f"    读取完成 {len(df):,} 行，耗时 {time.time() - t0:.1f}s")
    return df

# 可选依赖：LightGBM 未安装时跳过，不中断实验
try:
    import lightgbm as lgb

    HAS_LIGHTGBM = True
except ImportError:
    HAS_LIGHTGBM = False

try:
    import xgboost as xgb

    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False


# ---------------------------------------------------------------------------
# 各算法配置（统一随机种子，保证公平对比）
# ---------------------------------------------------------------------------
def build_algorithms() -> dict:
    """构造待对比的算法集合。"""
    algs: dict[str, object] = {
        "LinearRegression": LinearRegression(),
        "RandomForest": RandomForestRegressor(
            n_estimators=200,
            max_depth=16,
            min_samples_leaf=5,
            n_jobs=-1,
            random_state=42,
        ),
        "GradientBoosting": GradientBoostingRegressor(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.85,
            random_state=42,
        ),
    }

    if HAS_XGBOOST:
        algs["XGBoost"] = xgb.XGBRegressor(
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

    if HAS_LIGHTGBM:
        algs["LightGBM"] = lgb.LGBMRegressor(
            n_estimators=300,
            max_depth=8,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_samples=5,
            reg_lambda=1.0,
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )

    return algs


# ---------------------------------------------------------------------------
# 单次评估
# ---------------------------------------------------------------------------
def evaluate_one(name: str, model, X_train, X_test, y_train, y_test) -> dict:
    """训练单个模型并返回指标。"""
    t0 = time.time()
    model.fit(X_train, y_train)
    train_time = time.time() - t0

    y_pred = model.predict(X_test)
    r2 = r2_score(y_test, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    mae = mean_absolute_error(y_test, y_pred)

    return {
        "algorithm": name,
        "r2": round(r2, 4),
        "rmse": round(rmse, 2),
        "mae": round(float(mae), 2),
        "train_time_sec": round(train_time, 2),
    }


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main() -> None:
    print("=" * 64)
    print("多算法对比实验：溶解氧反演（DO inversion）")
    print("=" * 64)
    print(f"XGBoost 可用: {HAS_XGBOOST} | LightGBM 可用: {HAS_LIGHTGBM}")

    # 1. 加载与训练脚本相同的采样数据（分批读取，避免 SSL 中断）
    df = load_data_batch()
    X, y = build_features(df)

    # 2. 相同的训练/测试划分（random_state=42, 8:2）
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"\n数据划分: 训练 {len(X_train):,} 行 / 测试 {len(X_test):,} 行")
    print(f"特征列: {FEATURE_COLUMNS}\n")

    # 3. 逐个训练评估
    algorithms = build_algorithms()
    results: list[dict] = []
    for name, model in algorithms.items():
        print(f"  训练 {name} ...", end=" ", flush=True)
        res = evaluate_one(name, model, X_train, X_test, y_train, y_test)
        results.append(res)
        print(f"R²={res['r2']:.4f}  RMSE={res['rmse']}  耗时={res['train_time_sec']}s")

    # 4. 按 R² 排序输出对比表
    results.sort(key=lambda r: r["r2"], reverse=True)

    print("\n" + "=" * 64)
    print(f"{'算法':<18}{'R²':>10}{'RMSE':>12}{'MAE':>10}{'耗时(s)':>10}")
    print("-" * 64)
    for r in results:
        print(
            f"{r['algorithm']:<18}"
            f"{r['r2']:>10.4f}"
            f"{r['rmse']:>12.2f}"
            f"{r['mae']:>10.2f}"
            f"{r['train_time_sec']:>10.2f}"
        )
    print("=" * 64)

    best = results[0]
    print(f"\n🏆 最优算法: {best['algorithm']}  (R²={best['r2']:.4f})")

    # 5. 保存结构化结果（供论文绘图）
    out = {
        "feature_columns": FEATURE_COLUMNS,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "results": results,
        "best": best["algorithm"],
    }
    out_path = MODELS_DIR / "algorithm_comparison.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\n结果已保存: {out_path}")


if __name__ == "__main__":
    sys.exit(main())
