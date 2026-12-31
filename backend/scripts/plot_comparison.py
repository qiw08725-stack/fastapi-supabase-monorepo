"""
绘制多算法对比柱状图 —— 溶解氧反演模型
=========================================================================
读取 models/algorithm_comparison.json（由 compare_algorithms.py 生成），
绘制一张论文风格的对比图，输出：
  - models/algorithm_comparison.png   (位图，论文/PPT 用)
  - models/algorithm_comparison.svg  (矢量图，论文排版用)

布局：2 行 2 列子图，分别展示 R² / RMSE / MAE / 训练耗时。
最优算法（XGBoost）用高亮色，其余用灰色。
=========================================================================
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# 中文字体兼容（Windows）；上标 ² 需要 DejaVu Sans 兜底
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
DATA_PATH = MODELS_DIR / "algorithm_comparison.json"

# 唯一字号源（避免逐处硬编码）
BASE = 11
TICK = BASE * 0.9
LABEL = BASE
TITLE = BASE * 1.2

# 配色：最优算法高亮蓝，其余灰
COLOR_BEST = "#2E86C1"
COLOR_OTHER = "#AEB6BF"


def load_results() -> list[dict]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return data["results"]


def draw_metric(ax, results, metric: str, title: str, higher_better: bool, ylabel: str):
    """在单个子图上绘制某指标的柱状图。"""
    names = [r["algorithm"] for r in results]
    vals = [r[metric] for r in results]

    # 找出最优值对应的算法（决定高亮）
    if higher_better:
        best_idx = int(np.argmax(vals))
    else:
        best_idx = int(np.argmin(vals))

    colors = [COLOR_BEST if i == best_idx else COLOR_OTHER for i in range(len(names))]

    bars = ax.bar(names, vals, color=colors, edgecolor="white", linewidth=0.8, zorder=3)

    # 柱顶数值标注
    for bar, v in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{v:.3f}" if metric == "r2" else f"{v:.2f}",
            ha="center",
            va="bottom",
            fontsize=TICK,
            fontweight="bold" if bar is bars[best_idx] else "normal",
        )

    ax.set_title(title, fontsize=TITLE, pad=10)
    ax.set_ylabel(ylabel, fontsize=LABEL)
    ax.tick_params(axis="x", labelsize=TICK, rotation=15)
    ax.tick_params(axis="y", labelsize=TICK)
    ax.grid(axis="y", linestyle="--", alpha=0.4, zorder=0)
    ax.set_axisbelow(True)
    # 去掉上右边框
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    results = load_results()
    # 按 R² 降序，保持与表格一致
    results.sort(key=lambda r: r["r2"], reverse=True)

    # 固定画布 + 固定边距（避免 bbox_inches='tight' 导致缩放不稳定）
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), dpi=150)
    fig.suptitle(
        "溶解氧反演模型多算法对比（测试集 10,786 行）",
        fontsize=TITLE + 2,
        fontweight="bold",
    )

    draw_metric(axes[0][0], results, "r2", r"决定系数 $R^2$（越高越好）", True, r"$R^2$")
    draw_metric(axes[0][1], results, "rmse", "均方根误差 RMSE（越低越好）", False, "RMSE (μmol/L)")
    draw_metric(axes[1][0], results, "mae", "平均绝对误差 MAE（越低越好）", False, "MAE (μmol/L)")
    draw_metric(axes[1][1], results, "train_time_sec", "训练耗时（越低越好）", False, "秒")

    # 固定子图间距与边距
    fig.subplots_adjust(hspace=0.45, wspace=0.3, left=0.08, right=0.97, top=0.90, bottom=0.10)

    png_path = MODELS_DIR / "algorithm_comparison.png"
    svg_path = MODELS_DIR / "algorithm_comparison.svg"
    fig.savefig(png_path, dpi=150)
    fig.savefig(svg_path)
    plt.close(fig)

    print(f"已保存: {png_path}")
    print(f"已保存: {svg_path}")


if __name__ == "__main__":
    main()
