"""
EDA 探索性数据分析图 —— 东海溶解氧数据集
=========================================================================
读取本地缓存 _sampled_data.csv（由 plot_shap.py 首次运行时生成），
生成 3 张论文 EDA 配图：
  1. models/eda_spatial.png    DO 空间分布热力图（经纬度网格）
  2. models/eda_temporal.png   DO 年际变化折线图（1973-2021）
  3. models/eda_depth.png      DO 深度剖面图（DO 随深度变化箱线图）

复用缓存数据，秒级完成，不重复查库。
=========================================================================
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
CACHE_PATH = MODELS_DIR / "_sampled_data.csv"


def load_data() -> pd.DataFrame:
    if not CACHE_PATH.exists():
        raise FileNotFoundError(
            f"缓存不存在: {CACHE_PATH}，请先运行 plot_shap.py 生成缓存"
        )
    print(f"读取缓存: {CACHE_PATH.name}")
    return pd.read_csv(CACHE_PATH)


# ---------------------------------------------------------------------------
# 图1：DO 空间分布热力图
# ---------------------------------------------------------------------------
def plot_spatial(df: pd.DataFrame):
    print("[1/3] 绘制空间分布热力图...")
    # 按经纬度分箱聚合平均 DO
    lon_bins = pd.cut(df["longitude"], bins=40)
    lat_bins = pd.cut(df["latitude"], bins=40)
    grid = df.groupby([lat_bins, lon_bins], observed=True)["do_value"].mean().unstack()

    fig, ax = plt.subplots(figsize=(9, 7), dpi=150)
    im = ax.imshow(
        grid.values,
        origin="lower",
        aspect="auto",
        cmap="RdYlBu",
        extent=[
            df["longitude"].min(), df["longitude"].max(),
            df["latitude"].min(), df["latitude"].max(),
        ],
    )
    ax.set_xlabel("经度 (°E)", fontsize=12)
    ax.set_ylabel("纬度 (°N)", fontsize=12)
    ax.set_title("东海溶解氧空间分布（采样均值）", fontsize=13, pad=12)
    plt.colorbar(im, ax=ax, label="DO (μmol/L)")
    fig.tight_layout()
    p = MODELS_DIR / "eda_spatial.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    print(f"    已保存: {p}")


# ---------------------------------------------------------------------------
# 图2：DO 年际变化折线图
# ---------------------------------------------------------------------------
def plot_temporal(df: pd.DataFrame):
    print("[2/3] 绘制年际变化折线图...")
    yearly = df.groupby("year")["do_value"].agg(["mean", "std", "count"])

    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    ax.plot(
        yearly.index, yearly["mean"],
        "-o", color="#2E86C1", linewidth=2, markersize=4, label="年均 DO"
    )
    ax.fill_between(
        yearly.index,
        yearly["mean"] - yearly["std"],
        yearly["mean"] + yearly["std"],
        alpha=0.2, color="#2E86C1", label="±1 标准差"
    )
    ax.set_xlabel("年份", fontsize=12)
    ax.set_ylabel("DO (μmol/L)", fontsize=12)
    ax.set_title("东海溶解氧年际变化趋势（1973-2021）", fontsize=13, pad=12)
    ax.legend(fontsize=11)
    ax.grid(linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    p = MODELS_DIR / "eda_temporal.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    print(f"    已保存: {p}")


# ---------------------------------------------------------------------------
# 图3：DO 深度剖面图（分箱箱线图）
# ---------------------------------------------------------------------------
def plot_depth_profile(df: pd.DataFrame):
    print("[3/3] 绘制深度剖面图...")
    # 按深度分箱（对数尺度，因为深度范围很大）
    depth_bins = pd.cut(
        df["depth"],
        bins=[0, 10, 25, 50, 100, 200, 500, 1000, 6000],
        labels=["0-10", "10-25", "25-50", "50-100", "100-200", "200-500", "500-1000", ">1000"],
    )
    groups = [df[depth_bins == b]["do_value"].values for b in depth_bins.cat.categories]

    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    bp = ax.boxplot(
        groups,
        tick_labels=depth_bins.cat.categories,
        patch_artist=True,
        showfliers=False,
        medianprops=dict(color="#C0392B", linewidth=2),
    )
    for patch in bp["boxes"]:
        patch.set_facecolor("#85C1E9")
        patch.set_alpha(0.7)

    ax.set_xlabel("深度区间 (m)", fontsize=12)
    ax.set_ylabel("DO (μmol/L)", fontsize=12)
    ax.set_title("东海溶解氧深度剖面（箱线图）", fontsize=13, pad=12)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    p = MODELS_DIR / "eda_depth.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    print(f"    已保存: {p}")


def main():
    df = load_data()
    print(f"数据量: {len(df):,} 行")
    plot_spatial(df)
    plot_temporal(df)
    plot_depth_profile(df)
    print("\n✅ EDA 图表全部生成完成")


if __name__ == "__main__":
    main()
