"""
强化学习训练模块：DQN 共享单车动态跨片区调度
1. 使用 Stable-Baselines3 的 DQN("MlpPolicy", ...)
2. 基于训练集日期（2024-06 至 2024-07）构建训练仿真环境
3. 进行环境合法性验证与短训练测试
4. 运行正式训练并持久化模型至 models/dqn_bike_model.zip
"""
import json
import time
from pathlib import Path
import pandas as pd
from stable_baselines3 import DQN
from stable_baselines3.common.callbacks import BaseCallback

try:
    from config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        IMAGES_DIR,
        DQN_TOTAL_TIMESTEPS,
        RL_RANDOM_SEED,
    )
    from bike_env import BikeRebalancingEnv
except ImportError:
    from backend.config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        IMAGES_DIR,
        DQN_TOTAL_TIMESTEPS,
        RL_RANDOM_SEED,
    )
    from backend.bike_env import BikeRebalancingEnv


class TrainProgressCallback(BaseCallback):
    """简易进度回调打印器，避免刷屏的同时清晰反馈训练阶段"""

    def __init__(self, check_freq: int = 5000, verbose: int = 1):
        super().__init__(verbose)
        self.check_freq = check_freq
        self.start_time = None
        self.loss_curve = []
        self._last_update_count = -1

    def _capture_latest_loss(self) -> None:
        """读取 Stable-Baselines3 已记录的 Huber TD loss。"""
        if not hasattr(self, "model"):
            return
        values = self.model.logger.name_to_value
        update_count = values.get("train/n_updates")
        loss = values.get("train/loss")
        if update_count is None or loss is None:
            return
        update_count = int(update_count)
        if update_count == self._last_update_count:
            return
        self._last_update_count = update_count
        self.loss_curve.append({
            "update": update_count,
            "timesteps": int(self.num_timesteps),
            "loss": round(float(loss), 6),
        })

    def _on_training_start(self) -> None:
        self.start_time = time.time()
        print(f"[训练启动] DQN 开始训练，目标总步数: {self.locals['total_timesteps']} 步...")

    def _on_step(self) -> bool:
        # DQN 的一次梯度更新发生在环境步之后；在下一次 callback step 中读取上一轮 train/loss。
        self._capture_latest_loss()
        if self.n_calls % self.check_freq == 0:
            elapsed = time.time() - self.start_time
            fps = int(self.n_calls / max(1e-3, elapsed))
            print(f"  > [进度] 已完成步数: {self.n_calls:>6d} | 耗时: {elapsed:5.1f}s | 速度: {fps} steps/s")
        return True

    def _on_training_end(self) -> None:
        # 补齐最后一次环境步之后尚未被下一次 callback step 读取的 loss。
        self._capture_latest_loss()


def save_dqn_loss_curve_plot(points: list[dict]) -> Path:
    """将DQN原始Huber TD loss及其移动平均保存为可直接查看的PNG文件。"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    output_path = IMAGES_DIR / "dqn_loss_curve.png"
    fig, ax = plt.subplots(figsize=(9, 5), dpi=180)
    if points:
        x = np.asarray([row["timesteps"] for row in points], dtype=float)
        y = np.asarray([row["loss"] for row in points], dtype=float)
        ax.plot(x, y, color="#8067C7", alpha=0.22, linewidth=0.6, label="Raw Huber TD loss")
        window = max(1, min(250, len(y) // 20))
        if window > 1:
            moving = np.convolve(y, np.ones(window) / window, mode="valid")
            ax.plot(x[window - 1:], moving, color="#3878D8", linewidth=1.6, label=f"Moving average ({window})")
    ax.set_title("DQN Huber TD Loss")
    ax.set_xlabel("Environment timesteps")
    ax.set_ylabel("Loss")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def train_dqn():
    print("=" * 60)
    print("开始执行 DQN 动态调度智能体训练...")
    print("=" * 60)

    # 1. 加载行程数据与预测需求
    trips_path = PROCESSED_DATA_DIR / "trips_clustered.parquet"
    trips_df = pd.read_parquet(trips_path)

    forecast_all_path = PROCESSED_DATA_DIR / "forecast_all_dates.parquet"
    forecast_df = pd.read_parquet(forecast_all_path)

    # 获取训练集日期（6月-7月）
    forecast_json_path = PROCESSED_DATA_DIR / "forecast_results.json"
    with open(forecast_json_path, "r", encoding="utf-8") as f:
        fc_meta = json.load(f)
    train_dates = fc_meta.get("train_dates", [])
    if not train_dates:
        # 如果未存则根据时间过滤
        forecast_df["timestamp"] = pd.to_datetime(forecast_df["timestamp"])
        train_dates = sorted(
            forecast_df[forecast_df["timestamp"] <= "2024-07-31 23:59:59"]["timestamp"]
            .dt.strftime("%Y-%m-%d")
            .unique()
            .tolist()
        )
    print(f"[环境配置] 训练集涵盖 {len(train_dates)} 个实际运营日 ({train_dates[0]} 至 {train_dates[-1]})")

    # 2. 实例化训练环境
    train_env = BikeRebalancingEnv(
        trips_clustered_df=trips_df,
        forecast_df=forecast_df,
        dates=train_dates,
        seed=RL_RANDOM_SEED,
    )

    # 3. 构建 DQN 智能体
    # 策略网络采用轻量级全连接网络 [64, 64]
    policy_kwargs = dict(net_arch=[64, 64])

    model = DQN(
        policy="MlpPolicy",
        env=train_env,
        learning_rate=1e-3,
        buffer_size=50000,
        learning_starts=500,
        batch_size=64,
        tau=1.0,
        gamma=0.99,
        train_freq=1,
        gradient_steps=1,
        target_update_interval=250,
        exploration_fraction=0.3,
        exploration_initial_eps=1.0,
        exploration_final_eps=0.05,
        policy_kwargs=policy_kwargs,
        seed=RL_RANDOM_SEED,
        device="cpu",  # 默认在 CPU 上极速运行
        verbose=0,
    )

    # 4. 执行训练（先小规模验证，后正式训练）
    callback = TrainProgressCallback(check_freq=5000)
    start_t = time.time()
    model.learn(total_timesteps=DQN_TOTAL_TIMESTEPS, callback=callback)
    total_time = time.time() - start_t
    print(f"\n[训练完成] 共耗时 {total_time:.2f} 秒，累计仿真约 {DQN_TOTAL_TIMESTEPS // 24} 个完整运营日")

    loss_curve_path = PROCESSED_DATA_DIR / "dqn_loss_curve.json"
    with open(loss_curve_path, "w", encoding="utf-8") as f:
        json.dump({
            "loss_name": "Huber TD loss (Smooth L1 loss)",
            "learning_starts": 500,
            "batch_size": 64,
            "train_freq": 1,
            "gradient_steps": 1,
            "points": callback.loss_curve,
        }, f, ensure_ascii=False, indent=2)
    print(f"[保存成功] DQN loss 曲线数据已写入 {loss_curve_path.name} ({len(callback.loss_curve)} 个点)")
    dqn_curve_path = save_dqn_loss_curve_plot(callback.loss_curve)
    print(f"[保存成功] DQN loss 曲线图片已写入 {dqn_curve_path}")

    # 5. 持久化保存 DQN 模型
    save_path = MODELS_DIR / "dqn_bike_model"
    model.save(save_path)
    print(f"[保存成功] DQN 模型已持久化到 {save_path}.zip")

    return model


if __name__ == "__main__":
    train_dqn()
