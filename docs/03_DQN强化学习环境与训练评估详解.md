# 03. DQN 强化学习环境、训练与评估详解

> **前置建议**：如果对 MDP、折扣回报、贝尔曼方程、TD 误差和 Q-Learning 印象已经模糊，请先花 5 分钟阅读 **[03-0_强化学习基础与DQN演进详解.md](file:///home/blybq/code-project/machine-learning-course/docs/03-0_%E5%BC%BA%E5%8C%96%E5%AD%A6%E4%B9%A0%E5%9F%BA%E7%A1%80%E4%B8%8EDQN%E6%BC%94%E8%BF%9B%E8%AF%A6%E8%A7%A3.md)**，再看本篇代码对接。

本篇对应三个文件：[bike_env.py](file:///home/blybq/code-project/machine-learning-course/backend/bike_env.py)、[train_dqn.py](file:///home/blybq/code-project/machine-learning-course/backend/train_dqn.py)、[evaluate.py](file:///home/blybq/code-project/machine-learning-course/backend/evaluate.py)。

你已经了解 DQN 的理论（$Q$ 网络、目标网络、经验回放、Bellman 目标）和 PyTorch 基础，下面我们先用 3 分钟快速回顾一遍 **DQN 的完整算法思想与执行细节**，再把每个概念和 `Gymnasium / Stable-Baselines3` 的具体代码一一对应起来。

---

## 零、DQN 算法思想与完整训练流程回顾

### 1. 为什么从 Q-Learning 演进到 DQN？
- **动作价值函数 $Q(s, a)$ 的物理含义**：在状态 $s$ 下执行动作 $a$ 后，假设之后每一步都按最优策略走，未来一共能拿到的**累计折扣奖励期望**：
  $$Q^*(s, a) = \mathbb{E}\left[ r_t + \gamma r_{t+1} + \gamma^2 r_{t+2} + \dots \mid s_t=s, a_t=a \right]$$
  其中 $\gamma \in [0, 1)$ 是折扣因子（本项目 `gamma=0.99`，表示既看重眼前这小时的订单，也看重未来 24 小时的连锁影响）。
- **为什么不能用 Q-Table（表格）？**：传统 Q-Learning 建一张“行=状态、列=动作”的二维表。但本项目的状态是连续数值 `[库存0, 库存1, 库存2, 预测0, 预测1, 预测2, 小时]`，组合数无穷无尽，表格根本存不下。
- **DQN 的核心思路**：用一个 PyTorch 神经网络 $Q_\theta(s, a)$ 替代查表——输入 7 维状态向量 $s$，一次前向传播直接输出 7 个动作各自对应的 $Q$ 值估计 `[Q(s,0), Q(s,1), ..., Q(s,6)]`。

### 2. 强化学习没有“人工标准答案”，Loss 怎么算？（Bellman 目标）
监督学习有真实标签 $y$，DQN 的“标签（Target）”来自 **Bellman 最优性方程**的“一步自举（Bootstrapping）”：
- 智能体在状态 $s_t$ 选了动作 $a_t$，环境吐出真实即时奖励 $r_t$、下一状态 $s_{t+1}$ 和是否结束标志 `done`。
- 如果下一状态已经结束（`done=1`），这步之后没有未来奖励，目标值就是 $y_t = r_t$；
- 如果还没结束（`done=0`），目标值等于**“刚拿到手的真实奖励 $r_t$” + “下一状态最大未来收益的折扣估值”**：
  $$y_t = r_t + \gamma \max_{a'} Q_{\theta^-}(s_{t+1}, a')$$
- 然后把它当成普通回归问题，最小化预测值与目标值的均方误差（MSE Loss）：
  $$\mathcal{L}(\theta) = \left( y_t - Q_\theta(s_t, a_t) \right)^2$$
  对 $\theta$ 求梯度并做反向传播更新。

### 3. 直接用神经网络拟合 Q 值会发散，DQN 靠哪两个“稳定器”解决？
1. **经验回放池 (Experience Replay Buffer, $\mathcal{D}$)**：
   - **痛点**：智能体在仿真里连续走出的样本 $(s_t, a_t, r_t, s_{t+1})$ 高度相关（8 点的数据和 9 点高度相似），直接按顺序喂给神经网络训练会导致梯度剧烈抖动、甚至忘记以前学过的场景。
   - **做法**：把每一步经验 $(s_t, a_t, r_t, s_{t+1}, \text{done}_t)$ 塞进一个容量 `50000` 的环形队列；每次更新参数时，从池子里**均匀随机抽取 `64` 条**历史样本组成一个 Mini-batch 做 SGD，彻底打破时间相关性。
2. **目标网络 (Target Network, $\theta^-$)**：
   - **痛点**：计算目标值 $y_t$ 时也要用到 $Q(s_{t+1}, a')$。如果用正在被更新的同一套权重 $\theta$ 来算 $y_t$，就相当于“一边追着靶子跑，一边自己把靶子往远处踢”，极易震荡发散。
   - **做法**：单独维护一份“冻结的旧版网络” $\theta^-$ 专门用来算 $y_t$，每训练 `250` 步才把主网络 $\theta$ 的权重原封不动复制给 $\theta^-$ 一次（`target_update_interval=250`）。

### 4. 单步完整训练循环（`model.learn` 内部到底在跑什么）
```text
初始化主网络 θ、目标网络 θ⁻ = θ、空经验池 D
For step = 1 to 25000:
  1. 【探索/利用】以概率 ε 随机选动作 0~6，以概率 1-ε 选 argmax_a Q_θ(s_t, a)
     (ε 在前 30% 步数内从 1.0 线性衰减到 0.05)
  2. 【环境交互】调用 env.step(a_t)，拿到 (s_{t+1}, r_t, terminated, truncated, info)
  3. 【存入经验】把 (s_t, a_t, r_t, s_{t+1}, done) 放进经验池 D
  4. 【采样更新】(当 step > 500 时启动)
     - 从 D 中随机采样 64 条样本
     - 用目标网络 θ⁻ 算出每条样本的 Bellman 目标 y_j
     - 算 MSE Loss = mean((y_j - Q_θ(s_j, a_j))^2)，反向传播更新主网络 θ
  5. 【同步目标网络】每过 250 步，令 θ⁻ ← θ
  6. 【轮次切换】如果 done 为 True（跑完 24 小时），调用 env.reset() 开启新的一天
```

---

## 一、仿真环境：[bike_env.py](file:///home/blybq/code-project/machine-learning-course/backend/bike_env.py)

在强化学习工程中，最核心的工作不是手写反向传播（SB3 已经封装好了），而是**把业务问题严格写成符合 Gymnasium 标准的 `Env` 类**。

### 1. Gymnasium 环境类的“四大标准件”
任何继承 `gym.Env` 的类都必须实现这四个要素：
1. `self.observation_space`：告诉算法“状态长什么样、每个维度上下界是多少”。
2. `self.action_space`：告诉算法“有多少个合法动作可以选”。
3. `reset(self, *, seed=None, options=None)`：开始一轮新 episode（本项目是新的一天 00:00），返回 `(obs, info)`。
4. `step(self, action)`：执行一个动作，推进 1 小时，返回 `(next_obs, reward, terminated, truncated, info)`。

### 2. 状态空间与动作空间定义（第 73~84 行）
```python
self.observation_space = spaces.Box(
    low=0.0,
    high=1000.0,
    shape=(7,),
    dtype=np.float32,
)
self.action_space = spaces.Discrete(7)
```
- **`spaces.Box`**：表示一个连续多维数组空间。`shape=(7,)` 说明状态是一个 7 维 `float32` 向量：
  `[片区0库存, 片区1库存, 片区2库存, 片区0预测需求, 片区1预测需求, 片区2预测需求, 当前小时(0~23)]`。
  Stable-Baselines3 的 `MlpPolicy` 会自动读取这个 `shape=(7,)`，把 PyTorch 全连接网络第一层的 `in_features` 设为 `7`。
- **`spaces.Discrete(7)`**：表示离散整数集合 `{0, 1, 2, 3, 4, 5, 6}`。`MlpPolicy` 会自动把输出层设为 `out_features = 7`，分别输出这 7 个动作的 $Q(s, a)$ 估计值。

### 3. 性能优化：`_prepare_trip_data`（第 102~132 行）

#### 【输入数据与内存索引格式】
- **输入 1（`trips_clustered.parquet`）**：二进制 Parquet，解码后是 **121,974 行 × 8 列**的 `DataFrame`（含 `started_at`, `duration_minutes`, `start_cluster`, `end_cluster` 等）。
- **输入 2（`forecast_all_dates.parquet`）**：二进制 Parquet，解码后是 **6,126 行 × 5 列**的 `DataFrame`（含 `timestamp`, `cluster_id`, `pred_pickups`）。

DQN 训练要跑 25,000 步（超过 1,000 天）。如果每走一步 `step()` 都去 `trips_df` 里做一次 `DataFrame` 过滤，训练会慢几十倍。
因此初始化环境时，我们先用 `groupby(["date_str", "hour", "start_cluster"])` 把 12 万条行程一次性预处理成两个 Python 内存字典：
- **`self.trip_lookup`**（`dict`）：键为 `(日期字符串, 小时, 起点片区)`，值为列表 `[(终点片区, 预计归还偏移小时数), ...]`。例如 `("2024-08-15", 8, 0)` 对应 `[(1, 1), (0, 1), (2, 1), ...]`，列表长度就是该小时真实借车需求数。
- **`self.forecast_lookup`**（`dict`）：键为 `(日期字符串, 小时, 片区)`，值为预测需求浮点数 `float`（如 `21.45`）。
这样 `step()` 里查某小时需求只需要 $O(1)$ 的字典查找，每秒可以仿真近 500 步。

### 4. `reset()` 细节（第 154~189 行）
- `super().reset(seed=seed)`：调用父类 `gym.Env.reset`，它会帮我们初始化好 Gymnasium 内置的随机数生成器 `self.np_random`。
- `options={"date": "2024-08-15"}`：训练时我们不传 `options`，让 `reset()` 随机抽取一个训练日；但到 `evaluate.py` 评估或生成回放轨迹时，传入 `options={"date": ...}` 就能**指定跑某一天**，实现“同一套环境代码既能随机采样训练，又能定点复现评测”。
- 每次重置把 3 个片区初始库存设为 `[40, 40, 40]`，总车队 `120` 辆，清空在途归还队列 `self.pending_returns.clear()`。

### 5. `step()` 内部状态转移与“车辆守恒”机制（第 191~314 行）
这是整个环境最精妙的地方，按顺序分 6 步走：

1. **执行跨片区调运**（第 207~216 行）：
   - 若 `action != 0`，查 `ACTION_MAP` 得到 `(from_c, to_c)`。
   - `actual_move = min(int(self.inventories[from_c]), DISPATCH_BIKES)`：最多搬 5 辆，如果来源片区不够 5 辆就搬走剩下的全部，**绝对不允许把库存扣成负数**。
   - 调运成本 `dispatch_cost = actual_move * 0.5`。
2. **接收本小时到站归还车辆**（第 219~222 行）：
   - 查看 `self.pending_returns` 队列里是否有预定在 `self.current_hour` 归还的车，有则加回对应片区库存并从队列删除。
3. **模拟当前小时借车需求**（第 229~250 行）：
   - 从 `self.trip_lookup` 取出本小时真实发生的行程列表 `trips`。
   - 如果 `available >= demand`：需求全部满足，扣减库存，所有行程都成功借出 (`borrowed_trips = trips`)。
   - 如果 `available < demand`：有多少借多少 (`fulfilled = available`)，库存清零，剩下的记为缺车损失 (`lost = demand - available`)，**只截取前 `fulfilled` 条行程** (`borrowed_trips = trips[:fulfilled]`)。
4. **安排未来归还（核心守恒逻辑）**（第 256~258 行）：
   ```python
   for end_c, offset in borrowed_trips:
       return_hour = self.current_hour + offset
       self.pending_returns[return_hour][end_c] += 1
   ```
   - 只有真正借出去的车，才会按它真实的骑行终点 `end_c` 和时长偏移 `offset`（至少 1 小时）放进未来的归还队列。
   - 这样一来，任意时刻都严格满足：**`sum(inventories) + sum(pending_returns) == 120`**，绝不会出现无中生有的车。
5. **计算奖励**：
   $$\text{step\_reward} = 1.0 \times \text{total\_fulfilled} - 2.0 \times \text{total\_lost} - \text{dispatch\_cost}$$
6. **推进时间与终止标志**：
   - `self.current_hour += 1`
   - `terminated = self.current_hour >= 24`（正常跑完 24 小时结束本轮）。
   - `truncated = False`（Gymnasium 区分 `terminated` 自然结束和 `truncated` 超时强制截断，本环境一天固定 24 步，所以 `truncated` 恒为 `False`）。

### 6. 代码答疑：几个容易混淆的关键问题

#### Q1：`total_fleet` 是什么？

`reset()` 返回的 `info["total_fleet"]` 是初始各片区库存之和，当前配置下为 `40 + 40 + 40 = 120`。它属于日志和展示信息，不是 DQN 的观测输入；`step()` 中还会把在途车辆一起计入，用来检查车辆总数是否仍为 120。

#### Q2：reward 是“真实标签”吗？

不是。reward 是环境根据动作和真实需求即时计算出的反馈：

$$r_t = 1.0 \times \text{fulfilled}_t - 2.0 \times \text{lost}_t - \text{dispatch\_cost}_t$$

其中满足订单得到奖励，缺车订单受到惩罚，调度车辆产生成本。代码在 `step()` 中计算 `step_reward`，再通过返回值交给 DQN；reward 不区分订单使用的是原有车辆还是刚调来的车辆。

#### Q3：动作是否决定调多少辆车？DQN 是否逐辆车决策？

当前动作只决定调度方向，共 7 种动作：不调度，以及 6 种片区间有向调度。调度数量由环境固定为 `DISPATCH_BIKES = 5`，实际数量是 `min(来源库存, 5)`。因此 DQN 每小时针对整个车队选择一次方向，不是为每一辆车单独决策。

#### Q4：`step_info` 做什么，会保存到哪里？

`step_info` 是环境返回的调试和业务明细，如动作、调度量、库存、真实需求、满足量、缺车量、reward 和车辆总数。训练时它不会被写入模型，也不是回放池的核心训练数据；评估时 `evaluate.py` 会读取其中部分字段，写入 `dispatch_trajectory.json` 和 `dqn_metrics.json`。

#### Q5：训练是 SGD、BGD 还是小批量梯度下降？

当前配置是 `batch_size=64`、`train_freq=1`、`gradient_steps=1`：环境每走一步，DQN 就从经验池随机抽 64 条经验，做 1 次网络更新。因此它是小批量梯度下降，不是单样本更新，也不是使用全部数据的全批量更新。

#### Q6：经验回放会不会让 `current_hour` 倒退？

不会。环境仍按 0 点、1 点、2 点的顺序运行；经验回放只随机抽取已经保存的 `(obs, action, reward, next_obs, done)` 数值训练网络，不会调用 `env.step()` 重跑过去，也不会修改 `self.current_hour`。环境数据采集是顺序的，网络更新可以是随机的。

#### Q7：为什么不用 `hourly_cluster_demand.csv` 的 `returns`？

因为聚合的 `returns` 是历史上实际发生的还车量，而模拟中只有真正成功借出的车辆才应该产生未来归还。库存不足时，代码只把 `trips[:fulfilled]` 视为成功借出的行程，并根据它们的终点片区和时长写入 `pending_returns`；未满足的需求不会产生归还。环境不需要车辆唯一编号，但需要保留“成功借出后何时、归还到哪里”的关系。

#### Q8：`trip_lookup` 和 `pending_returns` 分别做什么？

`trip_lookup` 是由历史 `trips_df` 预先构造的查询字典，告诉环境“当前小时有哪些真实需求，以及每笔行程的终点和归还时间偏移”。`pending_returns` 是环境运行过程中动态生成的归还日程表，键为未来小时，值为归还到三个片区的车辆数量；到对应小时后，车辆从 `pending_returns` 加回 `inventories`。

#### Q9：真实 `demand` 和 `forecast_demand` 如何分工？

真实 `demand` 来自 `trip_lookup` 中当前小时行程列表的长度，决定实际库存扣减、`fulfilled/lost`、未来归还和 reward。`forecast_demand` 来自 `forecast_lookup`，只进入 7 维观测，帮助 DQN 在动作前判断需求压力；它不会直接修改库存、`pending_returns` 或 reward。

因此每小时的核心流程是：

```text
DQN 看到 forecast_demand 并选择动作
        ↓
环境用真实 demand 模拟订单
        ↓
更新 inventories 和 pending_returns
        ↓
计算 reward，返回下一状态
```

当前源码按 `(date, hour, cluster)` 读取 `pred_pickups`，因此实现上使用的是当前键对应的预测值；注释中的“下一小时预测”需要结合具体特征生成逻辑谨慎理解。

---

## 二、DQN 训练：[train_dqn.py](file:///home/blybq/code-project/machine-learning-course/backend/train_dqn.py)

### 1. 自定义回调 `TrainProgressCallback`（第 33~50 行）
Stable-Baselines3 允许传入继承自 `BaseCallback` 的对象，在训练的各个节点自动触发钩子函数：
- `_on_training_start()`：训练刚开始时触发一次，记录起始时间。
- `_on_step()`：每跑 1 个环境步触发一次。`self.n_calls` 是累计步数，我们设定每 5,000 步打印一次速度和耗时。返回 `True` 表示继续训练（若返回 `False` 会提前中止训练）。

### 2. `DQN(...)` 核心超参数对照（第 91~112 行）
如果你熟悉 PyTorch 手写 DQN，下面的对应关系一目了然：
- `policy="MlpPolicy"`：使用适合向量状态的多层感知机作为 $Q(s,a)$ 拟合网络。它会读取环境的 `observation_space` 和 `action_space`：本项目的 `Box(shape=(7,))` 自动确定输入维度为 7，`Discrete(7)` 自动确定输出维度为 7；默认网络使用全连接层和 ReLU 激活。
- `policy_kwargs=dict(net_arch=[64, 64])`：传给 `MlpPolicy` 的网络配置，表示两个隐藏层、每层 64 个神经元。由于输入输出维度已经由环境空间自动推断，这里只需要指定隐藏层结构。
- `buffer_size=50000`：经验回放池最多保存 50,000 条 `(s, a, r, s', done)` 转移样本；超出容量后按循环方式覆盖旧经验。
- `learning_starts=500`：前 500 个环境步只收集经验，不进行网络更新。
- `batch_size=64`：每次网络更新从经验池随机抽取 64 条样本。
- `tau=1.0`：目标网络同步时的参数混合系数。配合 `target_update_interval=250` 时表示硬更新，即每 250 个环境步将在线网络参数完整复制给目标网络；若小于 1，则表示按比例进行软更新。
- `gamma=0.99`：Bellman 更新中的折扣因子，用于折扣未来奖励。
- `train_freq=1`：每与环境交互 1 个步长触发一次训练过程。
- `gradient_steps=1`：每次触发训练时执行 1 次梯度更新。
- `target_update_interval=250`：每隔 250 个环境步同步一次目标网络参数。
- `exploration_fraction=0.3`、`exploration_initial_eps=1.0`、`exploration_final_eps=0.05`：在前 30% 的总训练步数内，将 $\epsilon$-greedy 探索率从 `1.0` 线性降低到 `0.05`，之后保持 `0.05`。
- `model.learn(total_timesteps=25000, callback=callback)`：正式启动训练循环。

在当前配置下，超过 `learning_starts=500` 步后，每执行一次 `env.step()` 就会触发一次训练：先把新经验加入回放池，再随机抽取 `batch_size=64` 条经验，计算这一批样本的平均损失并进行 1 次梯度更新（因为 `gradient_steps=1`）。这不是 64 条经验分别更新 64 次，而是一个 batch 更新一次网络；目标网络则按照 `target_update_interval=250` 的间隔单独同步。

- `model.save(save_path)`：保存为二进制压缩包 **`dqn_bike_model.zip`**。用 Zip 工具或 `DQN.load()` **解码**后，里面包含 6 个文件：
  - `policy.pth`：PyTorch 模型权重字典（在线 Q 网络 + 目标网络的 `Linear` 层权重）；
  - `policy.optimizer.pth`：Adam 优化器动量状态；
  - `data`（JSON 文本）：环境空间定义（`Box(7,)` / `Discrete(7)`）与训练超参数；
  - `pytorch_variables.pth`、`_stable_baselines3_version`、`system_info.txt`。

---

## 三、模型评估与轨迹导出：[evaluate.py](file:///home/blybq/code-project/machine-learning-course/backend/evaluate.py)

### 1. 怎么加载模型并做无探索推理？
```python
dqn_model = DQN.load(model_path, device="cpu")
action, _ = dqn_model.predict(obs, deterministic=True)
```
- **`deterministic=True` 非常关键**：训练时有 5% 概率随机乱选动作（$\epsilon$-greedy），评估和测试时必须设为 `deterministic=True`，让模型严格输出 $\arg\max_a Q(s, a)$ 的确定性最优动作。`predict()` 返回 `(action, _states)`，第二个返回值用于 RNN 策略，MLP 策略直接忽略即可。

### 2. 测试集对比逻辑与评测指标（第 61~140 行）
代码只用 **8 月份未参与训练的日期**（`2024-08-01` 至 `2024-09-01` 共 32 个运营日），对每一天分别跑两遍：
- **DQN 策略**：每小时调用 `dqn_model.predict(obs, deterministic=True)`。
- **无调度基线 (Baseline)**：每小时固定传 `eval_env.step(0)`（全程不调度）。
最后把评测结果汇总写入 `dqn_metrics.json`。

- **DQN 评测指标（抽象定义 vs 本项目具体含义）**：
  1. **总满足骑行订单 (`total_fulfilled`: DQN `35,739` vs 基线 `35,372`)**：
     - **抽象定义**：测试期内所有回合成功响应的资源请求总数。
     - **本项目含义**：整个 8 月测试期中，用户到片区借车时“现场有车可用且成功借走”的真实骑行订单总数（DQN 多满足了 **367 笔**）。
  2. **总未满足订单 (`total_lost`: DQN `3,210` vs 基线 `3,577`)**：
     - **抽象定义**：因资源库存耗尽而被拒绝/流失的需求总数。
     - **本项目含义**：用户到站想借车但该片区库存已经为 `0` 导致的缺车流失次数（DQN 减少了 **367 次**缺车停摆）。
  3. **平均需求满足率 (`avg_fulfillment_rate`: DQN `89.21%` vs 基线 `88.36%`)**：
     - **抽象定义**：$\frac{1}{D}\sum_{d=1}^D \frac{\text{Fulfilled}_d}{\text{Fulfilled}_d + \text{Lost}_d}$，即各测试回合服务满足率的算术平均。
     - **本项目含义**：32 个测试日每天借车需求被满足比例的平均值，DQN 相比不调度提升了 **+0.85%**。
  4. **总调运成本 (`total_dispatch_cost`: DQN `1,469.5` vs 基线 `0.0`)**：
     - **抽象定义**：智能体执行重平衡动作所消耗的累计操作代价。
     - **本项目含义**：每跨片区搬运 1 辆车计 `0.5` 成本，即 $\sum (0.5 \times \text{实际搬运辆数})$，反映货车调度开销。
  5. **累计净奖励 (`total_reward`: DQN `27,849.5` vs 基线 `28,218.0`)**：
     - **抽象定义**：测试期内所有时间步即时奖励 $r_t$ 的总和 $\sum r_t$。
     - **本项目含义**：综合服务收益与调度代价的得分 $\sum (1.0 \times \text{Fulfilled} - 2.0 \times \text{Lost} - 0.5 \times \text{Dispatched})$。注意在本组权重设定下，DQN 虽然多满足了 367 单（服务收益 `+367×(1+2)=+1101`），但付出了 `1469.5` 的搬运成本，因此净奖励略低于 `0` 成本基线——这也直观体现了课程实验中“**调运成本权重与服务满足率之间的权衡（Trade-off）**”。

### 3. 生成前端回放轨迹（第 143~213 行）
选取代表性工作日 `2024-08-15`，从 `00:00` 到 `23:00` 逐步记录每一小时的库存变化、DQN 动作描述、实际需求、满足量、缺车数、在途车辆数和累计奖励，存成 `dispatch_trajectory.json`。前端页面三只需要读这个 JSON 就能做出流畅的“按小时播放器”。
