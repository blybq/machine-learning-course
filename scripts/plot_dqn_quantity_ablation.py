"""Plot the measured ablation for adding dispatch quantity.

The plot is deliberately worded as a short-budget comparison: it supports
"less stable learning under the same budget", not the stronger claim that the
25-action DQN can never converge.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties


ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "images"
DATA = ROOT / "backend" / "data" / "processed" / "dqn_quantity_ablation.json"
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"


def main():
    font = FontProperties(fname=FONT_PATH) if Path(FONT_PATH).exists() else None
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    data = payload["conditions"]
    colors = {"navy": "#102A43", "blue": "#3878D8", "purple": "#8067C7", "muted": "#60758F", "yellow": "#F2B134"}

    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.8), dpi=180)
    fig.patch.set_facecolor("#F6F8FB")
    for ax in axes:
        ax.set_facecolor("#FFFFFF")
        ax.grid(axis="y", color="#D9E2EC", linewidth=0.8)
        ax.spines[["top", "right"]].set_visible(False)

    for i, group in enumerate(data):
        points = group["checkpoints"]
        x = np.array([p["timesteps"] for p in points])
        label = "7动作：固定5辆" if i == 0 else "25动作：5/10/15/20辆"
        color = colors["blue"] if i == 0 else colors["purple"]
        axes[0].plot(x, [p["fulfillment_rate"] for p in points], marker="o", linewidth=2.4, color=color, label=label)
        axes[1].plot(x, [p["lost_orders"] for p in points], marker="o", linewidth=2.4, color=color, label=label)
        axes[2].plot(x, [p["reward"] for p in points], marker="o", linewidth=2.4, color=color, label=label)

    axes[0].set_title("评估满足率：最终略低且中途波动", color=colors["navy"], fontweight="bold", fontproperties=font)
    axes[0].set_xlabel("训练步数", fontproperties=font)
    axes[0].set_ylabel("平均满足率（%）", fontproperties=font)
    axes[0].set_ylim(76, 96)
    axes[0].legend(prop=font, loc="lower right", frameon=False)

    axes[1].set_title("缺车订单：扩展动作波动更大", color=colors["navy"], fontweight="bold", fontproperties=font)
    axes[1].set_xlabel("训练步数", fontproperties=font)
    axes[1].set_ylabel("平均缺车订单数", fontproperties=font)
    axes[1].legend(prop=font, loc="upper right", frameon=False)

    axes[2].set_title("累计奖励：最终仍略低", color=colors["navy"], fontweight="bold", fontproperties=font)
    axes[2].set_xlabel("训练步数", fontproperties=font)
    axes[2].set_ylabel("平均 24 小时累计奖励", fontproperties=font)
    axes[2].legend(prop=font, loc="lower right", frameon=False)

    fig.suptitle("DQN 动作空间消融：是否加入“单次调度数量”？", fontsize=20, fontweight="bold", color=colors["navy"], fontproperties=font)
    fig.text(0.5, 0.91, "同一网络与训练配置；seed=42；固定数量=7 个动作，数量可选=25 个动作；25,000 步训练、32 个测试日", ha="center", fontsize=10.5, color=colors["muted"], fontproperties=font)
    fig.text(0.5, 0.03, "答辩表述：扩展数量维度并非理论上无法收敛，但在本项目训练预算下，学习曲线波动更大、样本效率不足，最终指标仍略低，因此采用固定 5 辆的动作设计。", ha="center", fontsize=10.2, color=colors["navy"], fontproperties=font, bbox={"boxstyle": "round,pad=0.5", "facecolor": "#FFF8E1", "edgecolor": colors["yellow"]})
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.18, top=0.78, wspace=0.23)
    out = IMAGES / "dqn_quantity_action_ablation.png"
    fig.savefig(out, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)
    print(out)


if __name__ == "__main__":
    main()
