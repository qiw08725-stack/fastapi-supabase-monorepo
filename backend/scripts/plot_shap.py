"""
SHAP 特征可解释性分析 —— XGBoost 溶解氧反演模型
=========================================================================
训练 XGBoost 模型后，用 TreeExplainer 计算 SHAP 值，生成：
  1. models/shap_summary.png   蜂群图（每个特征对预测的正负影响方向）
  2. models/shap_bar.png       条形图（每个特征的平均绝对重要性）

为控制计算量，仅对测试集抽样 1000 条做 SHAP 解释（经验：小样本足够稳定）。
SHAP 解释阶段不改变已训练模型，仅用于可解释性分析。
=========================================================================
"""
from __future__ import annotations

import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.model_selection import train_test_split

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

from scripts.compare_algorithms import load_data_batch
from scripts.train_do_model import build_features, FEATURE_COLUMNS

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
CACHE_PATH = MODELS_DIR / "_sampled_data.csv"


def get_cached_data():
    """优先读本地缓存 CSV，避免每次重复查库（分批加载需 ~200s）。"""
    if CACHE_PATH.exists():
        print(f"[1/5] 读取本地缓存: {CACHE_PATH.name}")
        import pandas as pd

        return pd.read_csv(CACHE_PATH)
    df = load_data_batch()
    import pandas as pd

    # 缓存采样数据，供后续绘图脚本复用
    df.to_csv(CACHE_PATH, index=False)
    print(f"    已缓存到: {CACHE_PATH}")
    return df

# 中文特征名映射（论文配图用）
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


def main():
    print("[1/5] 加载数据...")
    df = get_cached_data()
    X, y = build_features(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    print("[2/5] 训练 XGBoost...")
    import xgboost as xgb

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
    model.fit(X_train, y_train, verbose=False)

    # 抽样 1000 条做 SHAP 解释（控制计算量）
    SAMPLE_N = min(1000, len(X_test))
    X_explain = X_test.sample(n=SAMPLE_N, random_state=42)
    print(f"[3/5] 抽样 {SAMPLE_N} 条计算 SHAP 值...")

    import shap

    t0 = time.time()
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_explain)
    print(f"    SHAP 计算耗时 {time.time() - t0:.1f}s")

    # 用中文特征名替换
    X_explain_cn = X_explain.copy()
    X_explain_cn.columns = [FEATURE_CN.get(c, c) for c in X_explain_cn.columns]

    print("[4/5] 绘制 SHAP 蜂群图...")
    plt.figure(figsize=(9, 6), dpi=150)
    shap.summary_plot(
        shap_values, X_explain_cn,
        plot_type="dot",
        show=False,
        max_display=len(FEATURE_COLUMNS),
    )
    plt.title("SHAP 特征影响蜂群图（XGBoost 溶解氧反演）", fontsize=12, pad=12)
    plt.tight_layout()
    png1 = MODELS_DIR / "shap_summary.png"
    plt.savefig(png1, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"    已保存: {png1}")

    print("[5/5] 绘制 SHAP 条形图...")
    plt.figure(figsize=(8, 5), dpi=150)
    shap.summary_plot(
        shap_values, X_explain_cn,
        plot_type="bar",
        show=False,
        max_display=len(FEATURE_COLUMNS),
    )
    plt.title("SHAP 平均绝对特征重要性", fontsize=12, pad=12)
    plt.tight_layout()
    png2 = MODELS_DIR / "shap_bar.png"
    plt.savefig(png2, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"    已保存: {png2}")

    # 输出特征重要性排序文本（供论文引用）
    mean_abs = np.abs(shap_values).mean(axis=0)
    order = np.argsort(mean_abs)[::-1]
    print("\n特征重要性排序（|SHAP| 均值）:")
    for i in order:
        print(f"  {FEATURE_CN[FEATURE_COLUMNS[i]]:<12} {mean_abs[i]:.3f}")


if __name__ == "__main__":
    main()
