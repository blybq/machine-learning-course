"""绘制不同 K 下的 K-means 聚类质量对比图。"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from sklearn.cluster import KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score


ROOT = Path(__file__).resolve().parents[1]
STATIONS_PATH = ROOT / "backend" / "data" / "processed" / "stations.json"
OUTPUT_PATH = ROOT / "images" / "kmeans_k_selection.png"
REF_LAT, REF_LNG = 40.7300, -74.0350
K_VALUES = range(2, 7)


def load_coordinates() -> np.ndarray:
    stations = json.loads(STATIONS_PATH.read_text(encoding="utf-8"))
    return np.array(
        [
            [
                (s["lng"] - REF_LNG) * 111.0 * math.cos(math.radians(REF_LAT)),
                (s["lat"] - REF_LAT) * 111.0,
            ]
            for s in stations
        ],
        dtype=float,
    )


def run_experiment(X: np.ndarray) -> list[dict]:
    results = []
    for k in K_VALUES:
        model = KMeans(n_clusters=k, n_init=10, random_state=42, algorithm="lloyd")
        labels = model.fit_predict(X)
        results.append(
            {
                "k": k,
                "silhouette": float(silhouette_score(X, labels)),
                "davies_bouldin": float(davies_bouldin_score(X, labels)),
                "inertia": float(model.inertia_),
                "sizes": sorted(np.bincount(labels).tolist(), reverse=True),
            }
        )
    return results


def plot_results(results: list[dict]) -> None:
    cjk_font = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    if Path(cjk_font).exists():
        font_manager.fontManager.addfont(cjk_font)
        cjk_name = font_manager.FontProperties(fname=cjk_font).get_name()
    else:
        cjk_name = "DejaVu Sans"
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [cjk_name, "Microsoft YaHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
        }
    )
    colors = {"navy": "#0B1F33", "blue": "#3878D8", "teal": "#18B7A0", "purple": "#8067C7", "yellow": "#F4B942", "muted": "#64748B", "grid": "#D9E2EC", "paper": "#F6F9FC"}
    k = [r["k"] for r in results]
    metrics = [
        ([r["silhouette"] for r in results], "轮廓系数 ↑", "越大越好", colors["blue"]),
        ([r["davies_bouldin"] for r in results], "戴维斯–鲍丁指数 ↓", "越小越好", colors["teal"]),
        ([r["inertia"] for r in results], "簇内平方和 ↓", "观察肘部与边际收益", colors["purple"]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 6.2), dpi=220, facecolor=colors["paper"])
    fig.subplots_adjust(left=0.06, right=0.98, top=0.78, bottom=0.27, wspace=0.28)
    fig.suptitle("K-means 不同 K 的聚类质量对比", fontsize=21, fontweight="bold", color=colors["navy"])
    fig.text(0.5, 0.87, "30 个站点空间坐标 · n_init=10 · random_state=42 · K=3 为当前业务设定", ha="center", fontsize=11, color=colors["muted"])

    for ax, (values, title, subtitle, color) in zip(axes, metrics):
        ax.set_facecolor("#FFFFFF")
        ax.axvspan(2.7, 3.3, color=colors["yellow"], alpha=0.18, zorder=0)
        ax.plot(k, values, marker="o", linewidth=2.4, markersize=6.5, color=color, zorder=3)
        i3 = k.index(3)
        ax.scatter([3], [values[i3]], s=105, color=colors["yellow"], edgecolor=colors["navy"], linewidth=1.2, zorder=4)
        ax.set_title(title, color=colors["navy"], pad=10, fontweight="bold")
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes, ha="center", va="bottom", fontsize=9, color=colors["muted"])
        ax.set_xlabel("簇数 K", color=colors["navy"])
        ax.set_xticks(k)
        ax.grid(axis="y", color=colors["grid"], linewidth=0.8, alpha=0.85)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(colors["grid"])
        ax.spines["bottom"].set_color(colors["grid"])
        ax.tick_params(colors=colors["muted"])

    axes[0].annotate("K=2 指标最高", xy=(2, metrics[0][0][0]), xytext=(2.18, metrics[0][0][0] + 0.035), color=colors["blue"], fontsize=9, arrowprops={"arrowstyle": "-", "color": colors["blue"]})
    axes[1].annotate("K=2 指标最低", xy=(2, metrics[1][0][0]), xytext=(2.18, metrics[1][0][0] + 0.045), color=colors["teal"], fontsize=9, arrowprops={"arrowstyle": "-", "color": colors["teal"]})
    axes[2].annotate("K=3 后边际收益下降", xy=(3, metrics[2][0][1]), xytext=(3.12, metrics[2][0][1] + 3.0), color=colors["purple"], fontsize=9, arrowprops={"arrowstyle": "-", "color": colors["purple"]})

    k3_sizes = next(r["sizes"] for r in results if r["k"] == 3)
    k4_sizes = next(r["sizes"] for r in results if r["k"] == 4)
    fig.text(
        0.5,
        0.105,
        f"解读：轮廓系数/戴维斯–鲍丁指数都偏向 K=2；簇内平方和在 K=3~4 附近进入折中区间。\nK=3 的站点规模为 {k3_sizes}，而 K=4 出现 {k4_sizes[-1]} 个站点的小簇，因此 K=3 是业务粒度、规模均衡与复杂度之间的折中。",
        ha="center",
        va="center",
        fontsize=10.5,
        color=colors["navy"],
        bbox={"boxstyle": "round,pad=0.65", "facecolor": "#FFF7DE", "edgecolor": "#F4B942", "linewidth": 1.0},
    )
    fig.savefig(OUTPUT_PATH, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)


if __name__ == "__main__":
    plot_results(run_experiment(load_coordinates()))
    print(f"saved {OUTPUT_PATH}")
