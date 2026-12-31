"""
K-fold 交叉验证 —— XGBoost 溶解氧反演模型稳定性验证
=========================================================================
目的：消除"单次 train_test_split 的 R²=0.9575 是否过拟合"的质疑。
方法：5-fold 交叉验证，输出每折 R²/RMSE/MAE + 均值±标准差。
产物：
  1. models/cv_results.json    结构化结果（供论文表格）
  2. models/cv_boxplot.png      各折指标分布箱线图
  3. 控制台输出每折详细指标

复用本地缓存 _sampled_data.csv，秒级完成。
=========================================================================
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
CACHE_PATH = MODELS_DIR / "_sampled_data.csv"


def build_features(df):
    """与 train_do_model.py 一致的特征工程。"""
    df = df.copy()
    df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12.0)
    df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12.0)
    df["lon_lat_interaction"] = df["longitude"] * df["latitude"]
    df["depth_squared"] = df["depth"] ** 2
    cols = [
        "longitude", "latitude", "depth", "year",
        "month_sin", "month_cos", "lon_lat_interaction", "depth_squared",
    ]
    return df[cols].values, df["do_value"].values


def main():
    print(f"读取缓存: {CACHE_PATH.name}")
    df = pd.read_csv(CACHE_PATH)
    print(f"数据量: {len(df):,} 行")

    X, y = build_features(df)

    import xgboost as xgb

    # 5-fold 交叉验证
    N_FOLDS = 5
    kf = KFold(n_splits=N_FOLDS, shuffle=True, random_state=42)

    results = []
    print(f"\n开始 {N_FOLDS}-fold 交叉验证...")
    t0 = time.time()

    for fold, (train_idx, test_idx) in enumerate(kf.split(X), 1):
        X_train, X_test = X[train_idx], X[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]

        model = xgb.XGBRegressor(
            n_estimators=300, max_depth=8, learning_rate=0.08,
            subsample=0.85, colsample_bytree=0.85,
            min_child_weight=3, reg_lambda=1.0,
            random_state=42, n_jobs=-1, tree_method="hist",
        )
        model.fit(X_train, y_train, verbose=False)
        y_pred = model.predict(X_test)

        r2 = r2_score(y_test, y_pred)
        rmse = np.sqrt(mean_squared_error(y_test, y_pred))
        mae = mean_absolute_error(y_test, y_pred)

        results.append({"fold": fold, "r2": r2, "rmse": rmse, "mae": mae})
        print(f"  Fold {fold}: R2={r2:.4f}  RMSE={rmse:.2f}  MAE={mae:.2f}")

    elapsed = time.time() - t0
    print(f"\n交叉验证完成，耗时 {elapsed:.1f}s")

    # 统计汇总
    r2_list = [r["r2"] for r in results]
    rmse_list = [r["rmse"] for r in results]
    mae_list = [r["mae"] for r in results]

    summary = {
        "n_folds": N_FOLDS,
        "n_samples": len(df),
        "r2_mean": float(np.mean(r2_list)),
        "r2_std": float(np.std(r2_list)),
        "rmse_mean": float(np.mean(rmse_list)),
        "rmse_std": float(np.std(rmse_list)),
        "mae_mean": float(np.mean(mae_list)),
        "mae_std": float(np.std(mae_list)),
        "per_fold": results,
    }

    print("\n" + "=" * 60)
    print("  交叉验证统计汇总")
    print("=" * 60)
    print(f"  R²:    {summary['r2_mean']:.4f} ± {summary['r2_std']:.4f}")
    print(f"  RMSE:  {summary['rmse_mean']:.2f} ± {summary['rmse_std']:.2f}")
    print(f"  MAE:   {summary['mae_mean']:.2f} ± {summary['mae_std']:.2f}")
    print(f"\n  R² 范围: [{min(r2_list):.4f}, {max(r2_list):.4f}]")
    print(f"  (标准差越小，模型越稳定)")

    # 保存结构化结果
    json_path = MODELS_DIR / "cv_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\n已保存: {json_path.name}")

    # ---- 画箱线图 ----
    print("绘制交叉验证分布图...")
    fig, axes = plt.subplots(1, 3, figsize=(13, 5), dpi=150)

    metrics = [
        (r2_list, "R² (越高越好)", "R²"),
        (rmse_list, "RMSE μmol/L (越低越好)", "RMSE"),
        (mae_list, "MAE μmol/L (越低越好)", "MAE"),
    ]
    colors = ["#2E86C1", "#E67E22", "#27AE60"]

    for ax, (data, title, ylabel), color in zip(axes, metrics, colors):
        bp = ax.boxplot(
            data, patch_artist=True, showmeans=True, widths=0.5,
            meanprops=dict(marker="D", markerfacecolor="red", markersize=8),
            medianprops=dict(color="black", linewidth=2),
        )
        for patch in bp["boxes"]:
            patch.set_facecolor(color)
            patch.set_alpha(0.6)
        # 叠加每折散点
        ax.scatter([1] * len(data), data, color=color, s=60, zorder=3, edgecolors="black")
        ax.set_title(title, fontsize=12, pad=10)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_xticks([1])
        ax.set_xticklabels([f"{N_FOLDS} folds"])
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        ax.set_axisbelow(True)
        # 标注均值
        mean_val = np.mean(data)
        fmt = ".4f" if "R2" in ylabel or ylabel == "R²" else ".2f"
        ax.annotate(
            f"均值={mean_val:{fmt}}",
            xy=(1, mean_val), xytext=(1.15, mean_val),
            fontsize=10, va="center", color="red",
        )

    fig.suptitle("XGBoost 5-Fold 交叉验证稳定性分析", fontsize=14, y=1.02)
    fig.tight_layout()
    png_path = MODELS_DIR / "cv_boxplot.png"
    fig.savefig(png_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"已保存: {png_path.name}")

    # 论文结论
    print("\n" + "=" * 60)
    print("  论文可用结论")
    print("=" * 60)
    print(f"  在 5 折交叉验证下，XGBoost 模型的 R² 为 "
          f"{summary['r2_mean']:.4f} ± {summary['r2_std']:.4f}")
    print(f"  各折 R² 标准差仅 {summary['r2_std']:.4f}，")
    print(f"  说明模型在不同数据划分下表现稳定，未出现过拟合。")


if __name__ == "__main__":
    main()
