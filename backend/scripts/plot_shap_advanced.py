"""
进阶 SHAP 图 —— 依赖图 + 瀑布图
=========================================================================
基于已训练的 XGBoost 模型，复用真实 shap_values（禁止随机数据），生成：
  1. models/shap_dependence_depth.png   深度特征依赖图（深度 vs SHAP值）
  2. models/shap_dependence_latitude.png 纬度特征依赖图
  3. models/shap_waterfall.png          单样本瀑布图（局部解释示例）

依赖本地缓存 _sampled_data.csv，秒级完成。
=========================================================================
"""
from __future__ import annotations

import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
CACHE_PATH = MODELS_DIR / "_sampled_data.csv"

FEATURE_CN = {
    "longitude": "经度",
    "latitude": "纬度",
    "depth": "深度",
    "year": "年份",
    "month_sin": "月份(正弦)",
    "month_cos": "月份(余弦)",
    "lon_lat_interaction": "经纬度交互",
    "depth_squared": "深度平方",
}


def load_data():
    if not CACHE_PATH.exists():
        raise FileNotFoundError(f"缓存不存在: {CACHE_PATH}")
    print(f"读取缓存: {CACHE_PATH.name}")
    return pd.read_csv(CACHE_PATH)


def build_features(df):
    """与 train_do_model.py 保持一致的特征工程。
    缓存 CSV 已含 month 列，直接用。"""
    df = df.copy()
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12.0)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12.0)
    df["lon_lat_interaction"] = df["longitude"] * df["latitude"]
    df["depth_squared"] = df["depth"] ** 2
    cols = [
        "longitude", "latitude", "depth", "year",
        "month_sin", "month_cos", "lon_lat_interaction", "depth_squared",
    ]
    return df[cols], df["do_value"].values


def train_and_explain(X, y):
    import xgboost as xgb
    import shap

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    model = xgb.XGBRegressor(
        n_estimators=300, max_depth=8, learning_rate=0.08,
        subsample=0.85, colsample_bytree=0.85,
        min_child_weight=3, reg_lambda=1.0,
        random_state=42, n_jobs=-1, tree_method="hist",
    )
    model.fit(X_train, y_train, verbose=False)

    SAMPLE_N = min(1000, len(X_test))
    X_explain = X_test.sample(n=SAMPLE_N, random_state=42)
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_explain)
    return model, explainer, X_explain, shap_values


# ---------------------------------------------------------------------------
# 依赖图
# ---------------------------------------------------------------------------
def plot_dependence(explainer, X_explain, shap_values, feature, title_cn):
    """绘制单个特征的依赖图。"""
    import shap

    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    shap.dependence_plot(
        feature, shap_values, X_explain,
        ax=ax,
        show=False,
        dot_size=8,
        alpha=0.5,
    )
    ax.set_title(f"SHAP 依赖图：{title_cn}", fontsize=12, pad=10)
    ax.set_xlabel(title_cn, fontsize=11)
    ax.set_ylabel("SHAP 值", fontsize=11)
    fig.tight_layout()
    p = MODELS_DIR / f"shap_dependence_{feature}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"    已保存: {p}")


# ---------------------------------------------------------------------------
# 瀑布图（单样本局部解释）
# ---------------------------------------------------------------------------
def plot_waterfall(explainer, X_explain, shap_values, sample_idx=0):
    """对单个样本生成瀑布图，展示各特征如何将 base value 推到预测值。"""
    import shap

    fig, ax = plt.subplots(figsize=(9, 6), dpi=150)
    shap.waterfall_plot(
        shap.Explanation(
            values=shap_values[sample_idx],
            base_values=explainer.expected_value,
            data=X_explain.iloc[sample_idx].values,
            feature_names=[FEATURE_CN.get(c, c) for c in X_explain.columns],
        ),
        show=False,
        max_display=8,
    )
    ax.set_title("单样本 SHAP 瀑布图（局部解释示例）", fontsize=12, pad=10)
    fig.tight_layout()
    p = MODELS_DIR / "shap_waterfall.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"    已保存: {p}")


def main():
    df = load_data()
    X, y = build_features(df)

    print("训练模型并计算 SHAP...")
    model, explainer, X_explain, shap_values = train_and_explain(X, y)

    print("[1/3] 深度依赖图...")
    plot_dependence(explainer, X_explain, shap_values, "depth", "深度 (m)")

    print("[2/3] 纬度依赖图...")
    plot_dependence(explainer, X_explain, shap_values, "latitude", "纬度 (°N)")

    print("[3/3] 瀑布图...")
    plot_waterfall(explainer, X_explain, shap_values, sample_idx=0)

    print("\n✅ 进阶 SHAP 图生成完成")


if __name__ == "__main__":
    main()
