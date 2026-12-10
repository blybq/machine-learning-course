"""
模型评估与调度轨迹生成模块：
1. 加载已训练的 DQN 智能体模型
2. 在未参与训练的测试集日期（2024年8月）上执行多天评测
3. 与无调度基线 (No-Dispatch Baseline) 进行客观对比（满足率、缺车数、调运成本、累计奖励）
4. 生成完整的典型测试日（2024-08-15）24小时小时级调度轨迹，保存供前端逐步回放
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from stable_baselines3 import DQN

try:
    from config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        RL_RANDOM_SEED,
    )
    from bike_env import BikeRebalancingEnv
except ImportError:
    from backend.config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        RL_RANDOM_SEED,
    )
    from backend.bike_env import BikeRebalancingEnv


def run_evaluation():
    print("=" * 60)
    print("开始执行 DQN 模型评估与调度轨迹生成...")
    print("=" * 60)

    # 1. 加载行程数据与预测需求
    trips_df = pd.read_parquet(PROCESSED_DATA_DIR / "trips_clustered.parquet")
    forecast_df = pd.read_parquet(PROCESSED_DATA_DIR / "forecast_all_dates.parquet")

    # 获取测试集日期列表
    forecast_json_path = PROCESSED_DATA_DIR / "forecast_results.json"
    with open(forecast_json_path, "r", encoding="utf-8") as f:
        fc_meta = json.load(f)
    test_dates = fc_meta.get("available_dates", [])
    print(f"[测试集配置] 评估涵盖 {len(test_dates)} 个未参与训练的运营日 ({test_dates[0]} 至 {test_dates[-1]})")

    # 2. 加载训练好的 DQN 模型
    model_path = MODELS_DIR / "dqn_bike_model.zip"
    if not model_path.exists():
        raise FileNotFoundError(f"未找到 DQN 模型文件: {model_path}")
    dqn_model = DQN.load(model_path, device="cpu")
    print(f"[模型加载] 成功加载 DQN 模型: {model_path.name}")

    # 3. 实例化测试环境
    eval_env = BikeRebalancingEnv(
        trips_clustered_df=trips_df,
        forecast_df=forecast_df,
        dates=test_dates,
        seed=RL_RANDOM_SEED,
    )

    # 4. 对比评测：DQN 策略 vs 无调度基线 (No-Dispatch)
    dqn_results = []
    baseline_results = []

    for d in test_dates:
        # 4.1 DQN 策略运行一天
        obs, _ = eval_env.reset(options={"date": d})
        done = False
        dqn_day_reward = 0.0
        dqn_day_cost = 0.0
        dqn_day_fulfilled = 0
        dqn_day_lost = 0

        while not done:
            # deterministic=True 采用确定性策略进行评估
            action, _ = dqn_model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, step_info = eval_env.step(int(action))
            dqn_day_reward += reward
            dqn_day_cost += step_info["dispatch_cost"]
            dqn_day_fulfilled += sum(step_info["fulfilled"])
            dqn_day_lost += sum(step_info["lost"])
            done = terminated or truncated

        dqn_results.append({
            "date": d,
            "fulfilled": dqn_day_fulfilled,
            "lost": dqn_day_lost,
            "rate": dqn_day_fulfilled / max(1, dqn_day_fulfilled + dqn_day_lost),
            "cost": dqn_day_cost,
            "reward": dqn_day_reward,
        })

        # 4.2 基线：无调度 (Action = 0)
        obs, _ = eval_env.reset(options={"date": d})
        done = False
        base_day_reward = 0.0
        base_day_fulfilled = 0
        base_day_lost = 0

        while not done:
            obs, reward, terminated, truncated, step_info = eval_env.step(0)
            base_day_reward += reward
            base_day_fulfilled += sum(step_info["fulfilled"])
            base_day_lost += sum(step_info["lost"])
            done = terminated or truncated

        baseline_results.append({
            "date": d,
            "fulfilled": base_day_fulfilled,
            "lost": base_day_lost,
            "rate": base_day_fulfilled / max(1, base_day_fulfilled + base_day_lost),
            "cost": 0.0,
            "reward": base_day_reward,
        })

    # 计算整体汇总统计
    df_dqn = pd.DataFrame(dqn_results)
    df_base = pd.DataFrame(baseline_results)

    dqn_total_fulfilled = int(df_dqn["fulfilled"].sum())
    dqn_total_lost = int(df_dqn["lost"].sum())
    dqn_avg_rate = float(df_dqn["rate"].mean())
    dqn_total_cost = float(df_dqn["cost"].sum())
    dqn_total_reward = float(df_dqn["reward"].sum())

    base_total_fulfilled = int(df_base["fulfilled"].sum())
    base_total_lost = int(df_base["lost"].sum())
    base_avg_rate = float(df_base["rate"].mean())
    base_total_reward = float(df_base["reward"].sum())

    print("\n" + "=" * 60)
    print("【测试集整体性能对比 (31 天)】")
    print(f"{'指标名称':<18s} | {'无调度基线 (Baseline)':<20s} | {'DQN 智能动态调度':<20s}")
    print("-" * 60)
    print(f"{'总满足骑行订单':<18s} | {base_total_fulfilled:>20d} | {dqn_total_fulfilled:>20d}")
    print(f"{'总未满足订单 (缺车)':<18s} | {base_total_lost:>20d} | {dqn_total_lost:>20d}")
    print(f"{'平均需求满足率':<18s} | {base_avg_rate * 100:>19.2f}% | {dqn_avg_rate * 100:>19.2f}%")
    print(f"{'总调运成本':<18s} | {0.0:>20.1f} | {dqn_total_cost:>20.1f}")
    print(f"{'累计净奖励':<18s} | {base_total_reward:>20.1f} | {dqn_total_reward:>20.1f}")
    print("=" * 60)

    # 5. 生成供前端回放的单日24小时轨迹（选取典型测试日 2024-08-15）
    replay_date = "2024-08-15"
    if replay_date not in test_dates:
        replay_date = test_dates[14]

    print(f"\n[生成轨迹] 正在生成前端回放轨迹 (测试日: {replay_date})...")
    obs, _ = eval_env.reset(options={"date": replay_date})
    trajectory = []
    cum_reward = 0.0
    cum_fulfilled = 0
    cum_lost = 0
    cum_cost = 0.0

    for h in range(24):
        # 记录执行动作前的状态与预测
        current_inv = eval_env.inventories.copy().tolist()
        pred_demands = [
            round(eval_env.forecast_lookup.get((replay_date, h, c), 0.0), 1)
            for c in range(3)
        ]

        # DQN 决策
        action, _ = dqn_model.predict(obs, deterministic=True)
        obs, reward, term, trunc, step_info = eval_env.step(int(action))

        cum_reward += reward
        step_ful = sum(step_info["fulfilled"])
        step_lst = sum(step_info["lost"])
        cum_fulfilled += step_ful
        cum_lost += step_lst
        cum_cost += step_info["dispatch_cost"]

        trajectory.append({
            "hour": h,
            "inventories": current_inv,
            "next_inventories": step_info["inventories"],
            "predicted_demands": pred_demands,
            "actual_demands": step_info["demands"],
            "action": int(action),
            "action_desc": step_info["action_desc"],
            "dispatched": step_info["dispatched"],
            "dispatch_cost": step_info["dispatch_cost"],
            "fulfilled": step_info["fulfilled"],
            "lost": step_info["lost"],
            "step_reward": step_info["step_reward"],
            "cumulative_reward": round(cum_reward, 2),
            "cumulative_fulfilled": cum_fulfilled,
            "cumulative_lost": cum_lost,
            "cumulative_cost": round(cum_cost, 2),
            "cumulative_fulfillment_rate": round(cum_fulfilled / max(1, cum_fulfilled + cum_lost) * 100, 2),
            "in_transit": step_info["in_transit"],
            "total_fleet": step_info["total_fleet"],
        })

    # 6. 保存轨迹与评测指标 JSON
    trajectory_output = {
        "date": replay_date,
        "available_replay_dates": test_dates[:10],
        "summary": {
            "total_fulfilled": cum_fulfilled,
            "total_lost": cum_lost,
            "fulfillment_rate": round(cum_fulfilled / max(1, cum_fulfilled + cum_lost) * 100, 2),
            "total_cost": round(cum_cost, 2),
            "total_reward": round(cum_reward, 2),
        },
        "steps": trajectory,
    }

    traj_path = PROCESSED_DATA_DIR / "dispatch_trajectory.json"
    with open(traj_path, "w", encoding="utf-8") as f:
        json.dump(trajectory_output, f, ensure_ascii=False, indent=2)
    print(f"[保存成功] 24小时调度回放轨迹已写入 {traj_path.name}")

    eval_metrics = {
        "test_period": f"{test_dates[0]} 至 {test_dates[-1]}",
        "num_days": len(test_dates),
        "dqn": {
            "total_fulfilled": dqn_total_fulfilled,
            "total_lost": dqn_total_lost,
            "avg_fulfillment_rate": round(dqn_avg_rate * 100, 2),
            "total_dispatch_cost": round(dqn_total_cost, 1),
            "total_reward": round(dqn_total_reward, 1),
        },
        "baseline": {
            "total_fulfilled": base_total_fulfilled,
            "total_lost": base_total_lost,
            "avg_fulfillment_rate": round(base_avg_rate * 100, 2),
            "total_dispatch_cost": 0.0,
            "total_reward": round(base_total_reward, 1),
        },
        "improvement": {
            "fulfillment_rate_gain": round((dqn_avg_rate - base_avg_rate) * 100, 2),
            "reduced_lost_orders": base_total_lost - dqn_total_lost,
            "reward_gain": round(dqn_total_reward - base_total_reward, 1),
        },
    }

    metrics_path = PROCESSED_DATA_DIR / "dqn_metrics.json"
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(eval_metrics, f, ensure_ascii=False, indent=2)
    print(f"[保存成功] DQN 综合评测指标已写入 {metrics_path.name}")


if __name__ == "__main__":
    run_evaluation()
