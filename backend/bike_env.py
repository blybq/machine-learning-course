"""
强化学习环境模块：Gymnasium 共享单车动态跨片区调度仿真环境
核心设计：
1. 状态空间 (Box(7)): 3个片区当前库存 + 3个片区下一小时预测需求 + 当前小时
2. 动作空间 (Discrete(7)): 0为不调度，1~6为3个片区之间的6种单向调运
3. 调运执行: 每次搬运固定数量（如5辆），来源库存不足则搬运实际可用量
4. 严格守恒: 总车辆数（各片区库存 + 骑行在途中车辆）恒定守恒，杜绝负库存与凭空产生
5. 真实归还驱动: 仅成功借出的骑行根据其真实行程目的地与骑行时长进入待归还队列
6. 奖励函数: 成功借车奖励 - 未满足需求惩罚 - 跨区搬运调运成本
"""
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pandas as pd

try:
    from config import (
        NUM_CLUSTERS,
        EPISODE_HOURS,
        DISPATCH_BIKES,
        COST_PER_BIKE,
        FULFILL_REWARD,
        LOST_PENALTY,
        INITIAL_INVENTORY_PER_CLUSTER,
    )
except ImportError:
    from backend.config import (
        NUM_CLUSTERS,
        EPISODE_HOURS,
        DISPATCH_BIKES,
        COST_PER_BIKE,
        FULFILL_REWARD,
        LOST_PENALTY,
        INITIAL_INVENTORY_PER_CLUSTER,
    )

# 动作空间映射：0为不调度，1~6为 (from_cluster, to_cluster)
ACTION_MAP = {
    0: None,
    1: (0, 1),
    2: (0, 2),
    3: (1, 0),
    4: (1, 2),
    5: (2, 0),
    6: (2, 1),
}


class BikeRebalancingEnv(gym.Env):
    """
    共享单车动态调度仿真环境（兼容 Gymnasium 标准接口）
    """
    metadata = {"render_modes": ["human"]}

    def __init__(
        self,
        trips_clustered_df: pd.DataFrame,
        forecast_df: pd.DataFrame,
        dates: List[str],
        seed: Optional[int] = None,
    ):
        super().__init__()
        self.dates = sorted(dates)
        self.total_days = len(self.dates)
        if self.total_days == 0:
            raise ValueError("dates 列表不能为空")

        # 预先整理好每小时的行程数据，提升仿真运行速度
        self._prepare_trip_data(trips_clustered_df, forecast_df)

        # 观测空间：[inv_0, inv_1, inv_2, pred_0, pred_1, pred_2, hour]
        # Box 表示连续多维张量空间，shape=(7,) 即 7 维 float32 向量，是 SB3 MlpPolicy 的标准输入格式
        self.observation_space = spaces.Box(
            low=0.0,
            high=1000.0,
            shape=(7,),
            dtype=np.float32,
        )

        # 动作空间：Discrete(7) 表示 {0, 1, 2, 3, 4, 5, 6} 共 7 个离散整数动作
        self.action_space = spaces.Discrete(7)

        # 环境内部运行状态
        self.current_date_idx = 0
        self.current_date = self.dates[0]
        self.current_hour = 0
        self.inventories = np.array([INITIAL_INVENTORY_PER_CLUSTER] * NUM_CLUSTERS, dtype=int)
        # 在途待归还车辆队列: pending_returns[return_hour][dest_cluster] = bike_count
        self.pending_returns = defaultdict(lambda: np.zeros(NUM_CLUSTERS, dtype=int))

        # 统计指标跟踪
        self.episode_fulfilled = 0
        self.episode_lost = 0
        self.episode_dispatch_cost = 0.0
        self.episode_reward = 0.0

        if seed is not None:
            self.reset(seed=seed)

    def _prepare_trip_data(self, trips_df: pd.DataFrame, forecast_df: pd.DataFrame):
        """预处理行程与预测需求索引字典以实现毫秒级快速仿真"""
        trips_df = trips_df.copy()
        trips_df["started_at"] = pd.to_datetime(trips_df["started_at"])
        trips_df["date_str"] = trips_df["started_at"].dt.strftime("%Y-%m-%d")
        trips_df["hour"] = trips_df["started_at"].dt.hour

        # 计算归还偏移小时数 (大部分骑行在 1 小时内结束)
        trips_df["dur_hours"] = np.ceil(trips_df["duration_minutes"] / 60.0).astype(int)
        trips_df["return_offset"] = np.maximum(trips_df["dur_hours"], 1)

        # 按 (date_str, hour, start_cluster) 组织行程
        self.trip_lookup = {}
        for (d, h, sc), group in trips_df.groupby(["date_str", "hour", "start_cluster"]):
            # 每条行程记录为 (end_cluster, return_offset)
            records = list(zip(group["end_cluster"].values, group["return_offset"].values))
            self.trip_lookup[(d, int(h), int(sc))] = records

        # 整理各 (date_str, hour, cluster) 的预测需求
        self.forecast_lookup = {}
        forecast_df = forecast_df.copy()
        forecast_df["timestamp"] = pd.to_datetime(forecast_df["timestamp"])
        forecast_df["date_str"] = forecast_df["timestamp"].dt.strftime("%Y-%m-%d")
        forecast_df["hour"] = forecast_df["timestamp"].dt.hour

        for _, row in forecast_df.iterrows():
            d = row["date_str"]
            h = int(row["hour"])
            c = int(row["cluster_id"])
            pred = float(row["pred_pickups"]) if "pred_pickups" in row else float(row.get("predicted", 0.0))
            self.forecast_lookup[(d, h, c)] = max(0.0, pred)

    def _get_obs(self) -> np.ndarray:
        """获取当前环境观测向量"""
        pred_demands = [
            self.forecast_lookup.get((self.current_date, self.current_hour, c), 0.0)
            for c in range(NUM_CLUSTERS)
        ]
        obs = np.array(
            [
                float(self.inventories[0]),
                float(self.inventories[1]),
                float(self.inventories[2]),
                float(pred_demands[0]),
                float(pred_demands[1]),
                float(pred_demands[2]),
                float(self.current_hour),
            ],
            dtype=np.float32,
        )
        return obs

    def reset(
        self,
        *,
        seed: Optional[int] = None,
        options: Optional[dict] = None,
    ) -> Tuple[np.ndarray, dict]:
        """重置环境至指定日期或随机日期的 0 点"""
        # 调用父类 reset 会根据传入的 seed 初始化环境自带的随机数生成器 self.np_random
        super().reset(seed=seed)

        # 支持指定评估日期
        if options and "date" in options and options["date"] in self.dates:
            self.current_date = options["date"]
            self.current_date_idx = self.dates.index(self.current_date)
        elif self.np_random is not None:
            self.current_date_idx = int(self.np_random.integers(0, self.total_days))
            self.current_date = self.dates[self.current_date_idx]
        else:
            self.current_date = self.dates[0]

        self.current_hour = 0
        # 重置各片区库存（初始均衡分布）
        self.inventories = np.array([INITIAL_INVENTORY_PER_CLUSTER] * NUM_CLUSTERS, dtype=int)
        self.pending_returns.clear()

        self.episode_fulfilled = 0
        self.episode_lost = 0
        self.episode_dispatch_cost = 0.0
        self.episode_reward = 0.0

        obs = self._get_obs()
        info = {
            "date": self.current_date,
            "hour": self.current_hour,
            "total_fleet": int(self.inventories.sum()),
        }
        return obs, info

    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, dict]:
        """
        执行一个小时的仿真状态转移：
        1. 执行跨片区调运动作并扣除调度成本
        2. 到达此时刻应归还的骑行车辆
        3. 模拟当前小时各片区的借车借出（库存充足则满足，不足则记为需求损失）
        4. 成功借出的单车根据其实际行程安排未来归还时间与目的地
        5. 计算当前步即时奖励，推进时间至下一小时
        """
        assert self.action_space.contains(action), f"非法动作: {action}"

        # 1. 执行调运动作
        action_desc = "不调度"
        dispatched_count = 0
        dispatch_cost = 0.0

        if action != 0:
            from_c, to_c = ACTION_MAP[action]
            # 搬移量为期望量与来源片区实际可用库存的较小值，杜绝负库存
            actual_move = min(int(self.inventories[from_c]), DISPATCH_BIKES)
            if actual_move > 0:
                self.inventories[from_c] -= actual_move
                self.inventories[to_c] += actual_move
                dispatched_count = actual_move
                dispatch_cost = actual_move * COST_PER_BIKE
                action_desc = f"片区 {from_c} ➔ 片区 {to_c} ({actual_move} 辆)"

        # 2. 处理当前小时到达的归还车辆
        if self.current_hour in self.pending_returns:
            returns_now = self.pending_returns[self.current_hour]
            self.inventories += returns_now
            del self.pending_returns[self.current_hour]

        # 3. 模拟各片区借车需求与满足情况
        step_fulfilled = np.zeros(NUM_CLUSTERS, dtype=int)
        step_lost = np.zeros(NUM_CLUSTERS, dtype=int)
        step_demands = np.zeros(NUM_CLUSTERS, dtype=int)

        for c in range(NUM_CLUSTERS):
            trips = self.trip_lookup.get((self.current_date, self.current_hour, c), [])
            demand = len(trips)
            step_demands[c] = demand

            if demand == 0:
                continue

            available = int(self.inventories[c])
            if available >= demand:
                # 全部满足
                fulfilled = demand
                lost = 0
                self.inventories[c] -= fulfilled
                borrowed_trips = trips
            else:
                # 部分满足，库存告急
                fulfilled = available
                lost = demand - available
                self.inventories[c] = 0
                # 仅将实际成功借出的单车安排进入归还流程（按实际行程顺序截取）
                borrowed_trips = trips[:fulfilled]

            step_fulfilled[c] = fulfilled
            step_lost[c] = lost

            # 4. 安排成功借出车辆的未来归还（严格保证车辆不凭空消失或冒出）
            for end_c, offset in borrowed_trips:
                return_hour = self.current_hour + offset
                self.pending_returns[return_hour][end_c] += 1

        # 5. 计算当前步奖励
        # 奖励 = 成功满足骑行订单 * 1.0 - 缺车惩罚 * 2.0 - 调度成本
        total_fulfilled = int(step_fulfilled.sum())
        total_lost = int(step_lost.sum())
        step_reward = (
            (FULFILL_REWARD * total_fulfilled) -
            (LOST_PENALTY * total_lost) -
            dispatch_cost
        )

        # 累计统计
        self.episode_fulfilled += total_fulfilled
        self.episode_lost += total_lost
        self.episode_dispatch_cost += dispatch_cost
        self.episode_reward += step_reward

        # 车辆守恒验证（各片区库存 + 所有在途车辆 = 初始总车队）
        in_transit = sum(arr.sum() for arr in self.pending_returns.values())
        current_total_fleet = int(self.inventories.sum()) + int(in_transit)

        # 6. 推进至下一小时
        step_info = {
            "date": self.current_date,
            "hour": self.current_hour,
            "action": action,
            "action_desc": action_desc,
            "dispatched": dispatched_count,
            "dispatch_cost": round(dispatch_cost, 2),
            "inventories": self.inventories.copy().tolist(),
            "demands": step_demands.tolist(),
            "fulfilled": step_fulfilled.tolist(),
            "lost": step_lost.tolist(),
            "step_reward": round(step_reward, 2),
            "in_transit": int(in_transit),
            "total_fleet": current_total_fleet,
        }

        self.current_hour += 1
        terminated = self.current_hour >= EPISODE_HOURS
        truncated = False

        if terminated:
            step_info["episode_summary"] = {
                "date": self.current_date,
                "total_fulfilled": self.episode_fulfilled,
                "total_lost": self.episode_lost,
                "fulfillment_rate": round(
                    self.episode_fulfilled / max(1, self.episode_fulfilled + self.episode_lost), 4
                ),
                "total_dispatch_cost": round(self.episode_dispatch_cost, 2),
                "total_reward": round(self.episode_reward, 2),
            }

        next_obs = self._get_obs()
        return next_obs, step_reward, terminated, truncated, step_info
