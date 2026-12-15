"""Multi-seed ablation: fixed dispatch quantity versus quantity in the action.

This experiment deliberately leaves the production environment untouched. It
uses the same network and DQN hyperparameters as the project, trains both
action spaces with several random seeds, and evaluates on all 32 August test
dates at fixed checkpoints.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from gymnasium import spaces
from stable_baselines3 import DQN
from stable_baselines3.common.callbacks import BaseCallback

from backend import bike_env as bike_env_module
from backend.bike_env import BikeRebalancingEnv
from backend.config import PROCESSED_DATA_DIR


ROOT = Path(__file__).resolve().parents[1]
OUT = PROCESSED_DATA_DIR / "dqn_quantity_ablation.json"
QUANTITIES = (5, 10, 15, 20)
SEEDS = (42,)
TOTAL_TIMESTEPS = 25000
CHECKPOINTS = (5000, 10000, 15000, 20000, 25000)


class QuantityEnv(BikeRebalancingEnv):
    """Flat action encoding: no-op plus direction x quantity."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.action_space = spaces.Discrete(1 + 6 * len(QUANTITIES))

    def step(self, action):
        action = int(action)
        if action == 0:
            return super().step(0)
        direction = 1 + (action - 1) // len(QUANTITIES)
        quantity = QUANTITIES[(action - 1) % len(QUANTITIES)]
        original = bike_env_module.DISPATCH_BIKES
        bike_env_module.DISPATCH_BIKES = quantity
        try:
            return super().step(direction)
        finally:
            bike_env_module.DISPATCH_BIKES = original


def load_data():
    trips = pd.read_parquet(PROCESSED_DATA_DIR / "trips_clustered.parquet")
    forecast = pd.read_parquet(PROCESSED_DATA_DIR / "forecast_all_dates.parquet")
    meta = json.loads((PROCESSED_DATA_DIR / "forecast_results.json").read_text(encoding="utf-8"))
    train_dates = meta["train_dates"]
    test_dates = [date for date in meta["available_dates"] if date > "2024-07-31"]
    return trips, forecast, train_dates, test_dates


def make_model(env, seed):
    return DQN(
        "MlpPolicy",
        env,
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
        policy_kwargs=dict(net_arch=[64, 64]),
        seed=seed,
        device="cpu",
        verbose=0,
    )


def evaluate(model, env, dates):
    fulfillment, lost, rewards = [], [], []
    for date in dates:
        obs, _ = env.reset(options={"date": date})
        total_reward = 0.0
        while True:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(int(action))
            total_reward += float(reward)
            if terminated or truncated:
                summary = info.get("episode_summary", {})
                fulfillment.append(float(summary.get("fulfillment_rate", 0.0)) * 100.0)
                lost.append(float(summary.get("total_lost", 0.0)))
                rewards.append(total_reward)
                break
    return {
        "fulfillment_rate": float(np.mean(fulfillment)),
        "lost_orders": float(np.mean(lost)),
        "reward": float(np.mean(rewards)),
    }


class CheckpointCallback(BaseCallback):
    def __init__(self, eval_env, test_dates):
        super().__init__(verbose=0)
        self.eval_env = eval_env
        self.test_dates = test_dates
        self.results = []

    def _on_step(self):
        if self.num_timesteps in CHECKPOINTS:
            metrics = evaluate(self.model, self.eval_env, self.test_dates)
            self.results.append({"timesteps": self.num_timesteps, **metrics})
        return True


def run_condition(env_cls, trips, forecast, train_dates, test_dates, seed, label):
    train_env = env_cls(trips_clustered_df=trips, forecast_df=forecast, dates=train_dates, seed=seed)
    eval_env = env_cls(trips_clustered_df=trips, forecast_df=forecast, dates=test_dates, seed=seed + 1000)
    model = make_model(train_env, seed)
    callback = CheckpointCallback(eval_env, test_dates)
    model.learn(total_timesteps=TOTAL_TIMESTEPS, callback=callback)
    return {"label": label, "seed": seed, "checkpoints": callback.results}


def main():
    trips, forecast, train_dates, test_dates = load_data()
    results = []
    for seed in SEEDS:
        print(f"[实验] seed={seed}, fixed quantity")
        results.append(run_condition(BikeRebalancingEnv, trips, forecast, train_dates, test_dates, seed, "7 actions: fixed 5"))
        print(f"[实验] seed={seed}, quantity action")
        results.append(run_condition(QuantityEnv, trips, forecast, train_dates, test_dates, seed, "25 actions: 5/10/15/20"))
    payload = {
        "seeds": list(SEEDS),
        "total_timesteps": TOTAL_TIMESTEPS,
        "checkpoints": list(CHECKPOINTS),
        "test_dates": test_dates,
        "conditions": results,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[保存] {OUT}")


if __name__ == "__main__":
    main()
