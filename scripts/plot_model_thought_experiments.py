"""生成答辩用的四个快速模型思考可视化。

1. 随机森林 max_features 与测试误差
2. 随机森林 max_depth 与训练/测试误差
3. DQN loss、learning_starts 与训练更新阶段
4. DQN 24 小时库存、需求和动作轨迹

该脚本只读取现有训练数据和评估产物，不修改 PPT，也不重新训练 DQN。
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from backend.forecasting import FEATURE_COLUMNS, build_forecasting_features


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "backend" / "data" / "processed"
IMAGES = ROOT / "images"


def configure_style() -> dict[str, str]:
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
            "axes.titlesize": 15,
            "axes.labelsize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
        }
    )
    return {
        "navy": "#0B1F33",
        "blue": "#3878D8",
        "teal": "#18B7A0",
        "purple": "#8067C7",
        "yellow": "#F4B942",
        "red": "#E56B6F",
        "muted": "#64748B",
        "grid": "#D9E2EC",
        "paper": "#F6F9FC",
    }


def metric_values(model, X_train, y_train, X_test, y_test) -> dict[str, float]:
    train_pred = np.maximum(model.predict(X_train), 0)
    test_pred = np.maximum(model.predict(X_test), 0)
    return {
        "train_mae": mean_absolute_error(y_train, train_pred),
        "test_mae": mean_absolute_error(y_test, test_pred),
        "train_rmse": np.sqrt(mean_squared_error(y_train, train_pred)),
        "test_rmse": np.sqrt(mean_squared_error(y_test, test_pred)),
        "train_r2": r2_score(y_train, train_pred),
        "test_r2": r2_score(y_test, test_pred),
    }


def load_rf_data():
    hourly = pd.read_csv(PROCESSED / "hourly_cluster_demand.csv")
    data = build_forecasting_features(hourly)
    train = data[data["timestamp"] <= "2024-07-31 23:59:59"]
    test = data[data["timestamp"] > "2024-07-31 23:59:59"]
    return train[FEATURE_COLUMNS], train["pickups"], test[FEATURE_COLUMNS], test["pickups"]


def plot_rf_max_features(colors: dict[str, str]) -> None:
    X_train, y_train, X_test, y_test = load_rf_data()
    candidate_values = [1, 2, 3, 5, 8, 11]
    rows = []
    for value in candidate_values:
        model = RandomForestRegressor(n_estimators=100, max_depth=12, max_features=value, random_state=42, n_jobs=-1)
        model.fit(X_train, y_train)
        metrics = metric_values(model, X_train, y_train, X_test, y_test)
        rows.append((value, metrics))

    x = [r[0] for r in rows]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), dpi=220, facecolor=colors["paper"])
    fig.subplots_adjust(left=0.07, right=0.98, top=0.78, bottom=0.19, wspace=0.26)
    fig.suptitle("随机森林候选特征数与泛化效果", fontsize=20, fontweight="bold", color=colors["navy"])
    fig.text(0.5, 0.87, "固定 100 棵树、max_depth=12、时间切分测试；p=11，sqrt(p)≈3", ha="center", fontsize=10.5, color=colors["muted"])

    axes[0].plot(x, [r[1]["test_mae"] for r in rows], marker="o", linewidth=2.3, color=colors["teal"], label="测试 MAE")
    axes[0].plot(x, [r[1]["test_rmse"] for r in rows], marker="o", linewidth=2.3, color=colors["blue"], label="测试 RMSE")
    axes[0].axvline(3, linestyle="--", color=colors["yellow"], linewidth=1.5, label="sqrt(p)≈3")
    axes[0].set_ylabel("误差（辆/小时）")
    axes[0].set_title("测试误差 ↓", color=colors["navy"], fontweight="bold")
    axes[0].legend(frameon=False)

    axes[1].plot(x, [r[1]["test_r2"] for r in rows], marker="o", linewidth=2.3, color=colors["purple"], label="测试 R²")
    axes[1].axvline(3, linestyle="--", color=colors["yellow"], linewidth=1.5, label="sqrt(p)≈3")
    axes[1].set_ylabel("R²")
    axes[1].set_title("测试解释度 ↑", color=colors["navy"], fontweight="bold")
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.set_xlabel("每个节点的候选特征数")
        ax.set_xticks(x)
        ax.grid(axis="y", color=colors["grid"], linewidth=0.8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.text(0.5, 0.065, "答辩解读：候选特征过少会削弱单棵树表达能力；增大到全量特征后，树之间相关性提高，泛化收益未必继续增加。", ha="center", fontsize=10.5, color=colors["navy"], bbox={"boxstyle": "round,pad=0.55", "facecolor": "#E9F2FF", "edgecolor": colors["blue"]})
    fig.savefig(IMAGES / "rf_max_features_metrics.png", facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)


def plot_rf_max_depth(colors: dict[str, str]) -> None:
    X_train, y_train, X_test, y_test = load_rf_data()
    depth_values = [4, 8, 12, 16, None]
    rows = []
    for depth in depth_values:
        model = RandomForestRegressor(n_estimators=100, max_depth=depth, max_features="sqrt", random_state=42, n_jobs=-1)
        model.fit(X_train, y_train)
        rows.append(("None" if depth is None else str(depth), metric_values(model, X_train, y_train, X_test, y_test)))

    labels = [r[0] for r in rows]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), dpi=220, facecolor=colors["paper"])
    fig.subplots_adjust(left=0.07, right=0.98, top=0.78, bottom=0.19, wspace=0.26)
    fig.suptitle("随机森林树深度与过拟合关系", fontsize=20, fontweight="bold", color=colors["navy"])
    fig.text(0.5, 0.87, "固定 100 棵树、max_features=sqrt(p)、时间切分测试", ha="center", fontsize=10.5, color=colors["muted"])

    for ax, metric, title, ylabel in [(axes[0], "rmse", "RMSE：训练集 vs 测试集", "RMSE（辆/小时）"), (axes[1], "r2", "R²：训练集 vs 测试集", "R²")]:
        train_key, test_key = (f"train_{metric}", f"test_{metric}")
        ax.plot(labels, [r[1][train_key] for r in rows], marker="o", linewidth=2.2, color=colors["blue"], label="训练集")
        ax.plot(labels, [r[1][test_key] for r in rows], marker="o", linewidth=2.2, color=colors["red"], label="测试集")
        ax.axvline(labels.index("12"), linestyle="--", color=colors["yellow"], linewidth=1.5, label="当前 max_depth=12")
        ax.set_title(title, color=colors["navy"], fontweight="bold")
        ax.set_xlabel("max_depth")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", color=colors["grid"], linewidth=0.8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False)
    fig.text(0.5, 0.065, "答辩解读：深度增加会继续降低训练误差，但测试误差不一定同步下降；max_depth=12 是控制单棵树复杂度的预剪枝点。", ha="center", fontsize=10.5, color=colors["navy"], bbox={"boxstyle": "round,pad=0.55", "facecolor": "#FFF7DE", "edgecolor": colors["yellow"]})
    fig.savefig(IMAGES / "rf_max_depth_overfit.png", facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)


def plot_dqn_loss(colors: dict[str, str]) -> None:
    data = json.loads((PROCESSED / "dqn_loss_curve.json").read_text(encoding="utf-8"))
    points = data["points"]
    steps = np.array([p["timesteps"] for p in points])
    losses = np.array([p["loss"] for p in points])
    window = max(1, min(500, len(losses) // 20))
    moving = np.convolve(losses, np.ones(window) / window, mode="valid")

    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=220, facecolor=colors["paper"])
    fig.subplots_adjust(left=0.09, right=0.98, top=0.79, bottom=0.22)
    fig.suptitle("DQN 训练诊断：经验池填充与 Huber TD Loss", fontsize=20, fontweight="bold", color=colors["navy"])
    fig.text(0.5, 0.87, "前 500 步只积累经验；之后每个环境步执行 1 次 batch=64 的梯度更新", ha="center", fontsize=10.5, color=colors["muted"])
    ax.plot(steps, losses, color=colors["purple"], alpha=0.18, linewidth=0.6, label="原始 loss")
    ax.plot(steps[window - 1 :], moving, color=colors["blue"], linewidth=2.0, label=f"移动平均（窗口 {window}）")
    ax.axvline(data["learning_starts"], linestyle="--", color=colors["yellow"], linewidth=1.8, label="learning_starts=500")
    ax.text(data["learning_starts"] + 350, np.nanmax(losses) * 0.92, "开始梯度更新", color=colors["navy"], fontsize=10)
    ax.set_xlabel("环境步数")
    ax.set_ylabel("Huber TD Loss")
    ax.grid(axis="y", color=colors["grid"], linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False)
    fig.text(0.5, 0.075, "答辩解读：在线 RL 的 loss 不要求单调下降；应结合移动平均、最终满足率和缺车量判断策略是否变好。", ha="center", fontsize=10.5, color=colors["navy"], bbox={"boxstyle": "round,pad=0.55", "facecolor": "#E9F2FF", "edgecolor": colors["blue"]})
    fig.savefig(IMAGES / "dqn_training_diagnostic.png", facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)


def plot_dqn_behavior(colors: dict[str, str]) -> None:
    data = json.loads((PROCESSED / "dispatch_trajectory.json").read_text(encoding="utf-8"))
    steps = data["steps"]
    hours = np.array([s["hour"] for s in steps])
    inventories = np.array([s["inventories"] for s in steps])
    predicted = np.array([s["predicted_demands"] for s in steps])
    actual = np.array([s["actual_demands"] for s in steps])
    fulfilled = np.array([sum(s["fulfilled"]) for s in steps])
    lost = np.array([sum(s["lost"]) for s in steps])
    actions = np.array([s["action"] for s in steps])
    action_names = ["不调度", "0→1", "0→2", "1→0", "1→2", "2→0", "2→1"]

    fig, axes = plt.subplots(3, 1, figsize=(12.5, 8.2), dpi=220, sharex=True, facecolor=colors["paper"])
    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.1, hspace=0.27)
    fig.suptitle("DQN 24 小时调度轨迹：状态、需求与动作", fontsize=20, fontweight="bold", color=colors["navy"])
    fig.text(0.5, 0.895, "同一条轨迹中同时观察库存状态、预测需求、实际需求和调度动作", ha="center", fontsize=10.5, color=colors["muted"])

    for i, color in enumerate([colors["blue"], colors["teal"], colors["purple"]]):
        axes[0].plot(hours, inventories[:, i], marker="o", linewidth=1.8, color=color, label=f"片区 {i} 库存")
    axes[0].plot(hours, inventories.sum(axis=1), linestyle="--", color=colors["navy"], linewidth=1.2, label="可用库存合计")
    axes[0].set_ylabel("库存（辆）")
    axes[0].set_title("状态：库存随调度变化", loc="left", color=colors["navy"], fontweight="bold")
    axes[0].legend(ncol=4, frameon=False, fontsize=9)

    axes[1].plot(hours, actual.sum(axis=1), marker="o", linewidth=1.8, color=colors["red"], label="实际需求")
    axes[1].plot(hours, predicted.sum(axis=1), marker="o", linewidth=1.8, color=colors["blue"], label="预测需求")
    axes[1].bar(hours, lost, width=0.55, color=colors["yellow"], alpha=0.8, label="缺车订单")
    axes[1].set_ylabel("订单数")
    axes[1].set_title("需求：预测输入与环境结果", loc="left", color=colors["navy"], fontweight="bold")
    axes[1].legend(ncol=3, frameon=False, fontsize=9)

    axes[2].step(hours, actions, where="mid", color=colors["purple"], linewidth=2.2)
    axes[2].scatter(hours, actions, color=colors["purple"], s=28, zorder=3)
    axes[2].set_yticks(range(7), action_names)
    axes[2].set_xlabel("小时")
    axes[2].set_ylabel("动作")
    axes[2].set_title("策略：每小时选择的调度方向", loc="left", color=colors["navy"], fontweight="bold")
    axes[2].set_xticks(range(0, 24, 2))

    for ax in axes:
        ax.grid(axis="y", color=colors["grid"], linewidth=0.8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    fig.text(0.5, 0.035, f"轨迹摘要：满足率 {data['summary'].get('fulfillment_rate', 0):.2f}% · 缺车 {data['summary'].get('total_lost', 0)} 单 · 调度成本 {data['summary'].get('total_cost', 0):.1f}", ha="center", fontsize=10.5, color=colors["navy"], bbox={"boxstyle": "round,pad=0.5", "facecolor": "#E8FAF6", "edgecolor": colors["teal"]})
    fig.savefig(IMAGES / "dqn_dispatch_behavior.png", facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    palette = configure_style()
    plot_rf_max_features(palette)
    plot_rf_max_depth(palette)
    plot_dqn_loss(palette)
    plot_dqn_behavior(palette)
    print("saved four model thought visualizations to images/")
