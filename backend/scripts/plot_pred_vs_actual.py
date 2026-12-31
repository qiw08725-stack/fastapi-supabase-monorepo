"""
绘制 XGBoost 预测值 vs 真实值散点图
=========================================================================
加载 ocean_do 采样数据，训练 XGBoost 模型，在测试集上画出
"真实 DO (x 轴) vs 预测 DO (y 轴)" 散点图，附 y=x 理想参考线。
散点越贴近对角线，拟合越好。

输出：
  - models/pred_vs_actual.png   (位图)
  - models/pred_vs_actual.svg   (矢量图)
=========================================================================
"""
from __future__ import annotations

import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# 复用对比实验脚本里的分批加载 + 特征工程，保证口径一致
from scripts.compare_algorithms import load_data_batch
from scripts.train_do_model import build_features

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def main():
    print("[1/4] 加载数据...")
    df = load_data_batch()
    X, y = build_features(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"    测试集: {len(X_test):,} 行")

    print("[2/4] 训练 XGBoost...")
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
    t0 = time.time()
    model.fit(X_train, y_train, verbose=False)
    print(f"    训练耗时 {time.time() - t0:.1f}s")

    print("[3/4] 预测并计算指标...")
    y_pred = model.predict(X_test)
    r2 = r2_score(y_test, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    mae = mean_absolute_error(y_test, y_pred)
    print(f"    R²={r2:.4f}  RMSE={rmse:.2f}  MAE={mae:.2f}")

    print("[4/4] 绘制散点图...")
    fig, ax = plt.subplots(figsize=(8, 7), dpi=150)

    # 散点：alpha 让密集区更深，体现数据分布密度
    ax.scatter(
        y_test, y_pred,
        s=8, alpha=0.35, color="#2E86C1", edgecolors="none", zorder=3
    )

    # y=x 理想参考线
    lo = min(y_test.min(), y_pred.min())
    hi = max(y_test.max(), y_pred.max())
    ax.plot([lo, hi], [lo, hi], "--", color="#C0392B", linewidth=1.5, label="理想 $y=x$", zorder=4)

    ax.set_xlabel("真实值 DO (μmol/L)", fontsize=12)
    ax.set_ylabel("预测值 DO (μmol/L)", fontsize=12)
    ax.set_title("XGBoost 溶解氧反演：预测值 vs 真实值（测试集）", fontsize=13, pad=12)

    # 指标文本框
    ax.text(
        0.05, 0.92,
        f"$R^2$ = {r2:.4f}\nRMSE = {rmse:.2f} μmol/L\nMAE = {mae:.2f} μmol/L",
        transform=ax.transAxes,
        fontsize=11,
        verticalalignment="top",
        bbox=dict(boxstyle="round", facecolor="white", edgecolor="#BDC3C7", alpha=0.9),
    )

    ax.legend(loc="lower right", fontsize=11)
    ax.grid(linestyle="--", alpha=0.4, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # 固定坐标轴等比例，保证对角线斜率为 1
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal", adjustable="box")

    fig.subplots_adjust(left=0.12, right=0.97, top=0.92, bottom=0.10)

    png_path = MODELS_DIR / "pred_vs_actual.png"
    svg_path = MODELS_DIR / "pred_vs_actual.svg"
    fig.savefig(png_path, dpi=150)
    fig.savefig(svg_path)
    plt.close(fig)

    print(f"    已保存: {png_path}")
    print(f"    已保存: {svg_path}")


if __name__ == "__main__":
    main()
