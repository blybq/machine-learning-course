# BikeFlow: 基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统

> 本项目为研究生课程《机器学习基础与实践》结课项目。  
> 围绕城市共享单车（Citi Bike）真实运营场景，完整规划并实现了**数据预处理 → K-means 空间聚类 → 随机森林需求预测 → DQN 强化学习调度 → FastAPI + Vue 3 可视化平台**的端到端系统。

---

## ⚡ 快速开始（Clone 后 3 步跑通）

> **环境要求**：Linux / WSL2（或 macOS）、Conda（Miniconda / Anaconda）、Node.js ≥ 18。  
> 仓库已忽略原始数据、训练产物及依赖目录（见 `.gitignore`），拉取代码后按以下 3 步即可完整复现：

```bash
# Linux / macOS / WSL2
./scripts/setup_env.sh      # 1. 配置环境与打包前端
./scripts/run_pipeline.sh   # 2. 下载数据、训练模型与评估（约 1 分钟）
./scripts/start_backend.sh  # 3. 启动系统（访问 http://localhost:8000）
```

> **Windows 原生用户**：支持在 **Anaconda PowerShell Prompt** 中运行 `.\scripts\setup_env.ps1`、`.\scripts\run_pipeline.ps1`、`.\scripts\start_backend.ps1`；或在 **Anaconda Prompt (CMD)** 中运行 `scripts\setup_env.bat`、`scripts\run_pipeline.bat`、`scripts\start_backend.bat`。

> 上述脚本均按脚本自身位置定位项目根目录，因此也可以先执行 `cd scripts`，再直接运行 `./setup_env.sh`、`./run_pipeline.sh`、`./start_backend.sh` 或对应的 PowerShell / BAT 文件。

- 如需**前后端热重载开发**：终端 1 运行 `./scripts/start_backend.sh`，终端 2 运行 `./scripts/start_frontend.sh`，浏览器访问 `http://localhost:5173`。
- 如需**在 VS Code 中一键启动**：选择 `bikeflow` Python 解释器后，按 `Ctrl+Shift+D` 打开运行与调试，选择 **`全栈启动: 后端 + 前端`**（或单独启动后端/前端/各离线脚本）。
- 如需**代码逐行精读与原理讲解**：见 `docs/` 目录（推荐从 [00_核心需求与核心逻辑全景理顺.md](docs/00_%E6%A0%B8%E5%BF%83%E9%9C%80%E6%B1%82%E4%B8%8E%E6%A0%B8%E5%BF%83%E9%80%BB%E8%BE%91%E5%85%A8%E6%99%AF%E7%90%86%E9%A1%BA.md) 开始）。

---

## 目录

- [一、项目背景与业务逻辑](#一项目背景与业务逻辑)
- [二、项目目录结构](#二项目目录结构)
- [三、环境配置与依赖](#三环境配置与依赖)
- [四、数据来源与预处理流程](#四数据来源与预处理流程)
- [五、无监督学习：K-means 运营片区划分](#五无监督学习k-means-运营片区划分)
- [六、监督学习：随机森林借车需求预测](#六监督学习随机森林借车需求预测)
- [七、强化学习：DQN 跨片区动态单车调度](#七强化学习dqn-跨片区动态单车调度)
- [八、模型训练与全流程复现命令](#八模型训练与全流程复现命令)
- [九、前后端启动与演示步骤](#九前后端启动与演示步骤)
- [十、仿真简化假设与系统局限性](#十仿真简化假设与系统局限性)

---

## 一、项目背景与业务逻辑

在城市共享单车运营中，潮汐流现象（如早高峰从居民区大量骑往办公区、晚高峰反向流动）极易导致局部站点车辆被“借空”或“堆满”，造成严重的未满足需求与服务停摆。

本项目将该场景抽象为三个逻辑强关联的机器学习阶段：

```
       [Citi Bike 真实历史行程数据 (121,974条)]
                        │
                        ▼
    ┌────────────────────────────────────────┐
    │  1. 无监督学习：K-means 站点空间聚类   │
    │  - 筛选活跃 Top 30 核心站点            │
    │  - 平面投影距离计算，划定 3 个运营片区 │
    └───────────────────┬────────────────────┘
                        │ 确定宏观运营区域与OD映射
                        ▼
    ┌────────────────────────────────────────┐
    │  2. 监督学习：随机森林下一小时需求预测 │
    │  - 严格时序特征工程 (lag-1h/24h/168h)  │
    │  - 预测未来一小时各片区借车需求        │
    └───────────────────┬────────────────────┘
                        │ 提供前瞻性需求输入 (Prediction State)
                        ▼
    ┌────────────────────────────────────────┐
    │  3. 深度强化学习：DQN 智能动态调度     │
    │  - Gymnasium 封闭路网仿真环境          │
    │  - 依据当前库存与预测需求选择调度动作  │
    │  - 严格遵循车辆守恒定律 (Total=120)    │
    └───────────────────┬────────────────────┘
                        │
                        ▼
    ┌────────────────────────────────────────┐
    │  4. FastAPI + Vue 3 交互式可视化平台   │
    │  - 空间拓扑 / 预测对照 / 24小时逐时回放│
    └────────────────────────────────────────┘
```

---

## 二、项目目录结构

项目采用清晰扁平的文件组织结构，遵循单一职责原则：

```
bikeflow/ (工作区根目录)
├── backend/                        # 后端算法与服务代码
│   ├── config.py                   # 集中参数配置（路径、超参数、时间切分）
│   ├── prepare_data.py             # 真实数据下载、筛选与小时级序列聚合
│   ├── clustering.py               # K-means 聚类模型拟合、评价与空间标签
│   ├── forecasting.py              # 随机森林需求预测回归、评估与重要性导出
│   ├── bike_env.py                 # Gymnasium 共享单车动态调度仿真环境
│   ├── train_dqn.py                # Stable-Baselines3 DQN 模型训练脚本
│   ├── evaluate.py                 # 测试集评测与 24 小时调度轨迹导出
│   ├── app.py                      # FastAPI 接口服务 (支持静态前端直出)
│   ├── requirements.txt            # Python 依赖清单
│   ├── data/
│   │   ├── raw/                    # Citi Bike 原始 CSV.ZIP 归档
│   │   └── processed/              # 清洗后 Parquet 行程与小时序列缓存
│   └── models/                     # 训练保存的模型文件 (.joblib / .zip)
├── frontend/                       # 前端交互界面
│   ├── src/
│   │   ├── components/             # 按 3 个业务标签页拆分的独立视图组件
│   │   │   ├── ClusterPanel.vue    # 页面一：K-means 运营片区划分
│   │   │   ├── ForecastPanel.vue   # 页面二：随机森林需求预测与在线推理
│   │   │   └── DispatchPanel.vue   # 页面三：DQN 智能调度 24 小时回放
│   │   ├── App.vue                 # 顶层外壳（Header、概览条、Tab 切换）
│   │   ├── style.css               # 公共布局与卡片样式
│   │   ├── api.js                  # 后端 API 接口封装
│   │   └── main.js                 # Vue 3 入口
│   ├── index.html                  # HTML 模板
│   ├── vite.config.js              # Vite 配置与后端反向代理
│   └── package.json                # 前端依赖配置
├── images/                         # 答辩图表与 PPT 图片资源
│   ├── dqn_loss_curve.png          # DQN 训练 loss 曲线，纳入仓库
│   └── README.md                   # 生成图片的提交规则
├── docs/                           # 技术文档、答辩材料与 PPT
│   ├── *.md                        # 模块详解、答辩备忘与讲稿
│   └── 第11组-基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统.pptx  # 课程汇报 PPT
├── scripts/                        # 环境配置、训练、启动与 PPT 生成脚本
│   ├── setup_env.*                 # 环境配置
│   ├── run_pipeline.*              # 离线训练与评估
│   ├── start_backend.*             # FastAPI 启动
│   ├── start_frontend.*            # Vite 启动
│   └── make_bikeflow_ppt*.py       # PPT 生成
└── README.md                       # 项目主文档
```

---

## 三、环境配置与依赖

### 前置要求
- **操作系统**：Linux / macOS / Windows（推荐使用 WSL2 或 Git Bash 运行 `.sh` 脚本）
- **Python 环境管理**：Miniconda 或 Anaconda（项目配置使用 Python 3.12）
- **前端运行环境**：Node.js ≥ 18 与 npm

### 方式一：一键脚本配置（推荐）
- **Linux / macOS / WSL2**：运行 `./scripts/setup_env.sh`
- **Windows (Anaconda PowerShell Prompt)**：运行 `.\scripts\setup_env.ps1`
- **Windows (Anaconda Prompt / CMD)**：运行 `scripts\setup_env.bat`

脚本会自动完成：
1. 根据 [environment.yml](environment.yml) 创建（或更新）名为 `bikeflow` 的 Conda 虚拟环境并安装全部后端依赖；
2. 进入 `frontend/` 安装 npm 依赖并执行 `npm run build` 生成静态页面。

### 方式二：手动配置（适用于任意系统，含 Windows 原生终端）
```bash
# 1. 创建并激活 Python 虚拟环境（或使用 venv + pip install -r backend/requirements.txt）
conda env create -f environment.yml
conda activate bikeflow

# 2. 安装前端依赖并构建静态资源
cd frontend
npm install
npm run build
cd ..
```

### 国内网络加速配置（通过环境变量，无需修改仓库文件）
> **切勿直接修改 `environment.yml` 或 `scripts/setup_env.*` 来写死镜像地址**，否则后续 `git pull` 拉取仓库更新时容易产生冲突。只需在运行配置脚本前，在当前终端临时设置环境变量即可（`pip` 和 `npm` 会自动读取它们）：

- **Linux / macOS / WSL2 (Bash)**：
  ```bash
  export PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
  export npm_config_registry=https://registry.npmmirror.com
  ./scripts/setup_env.sh
  ```
- **Windows (Anaconda PowerShell Prompt)**：
  ```powershell
  $env:PIP_INDEX_URL="https://pypi.tuna.tsinghua.edu.cn/simple"
  $env:npm_config_registry="https://registry.npmmirror.com"
  .\scripts\setup_env.ps1
  ```
- **Windows (Anaconda Prompt / CMD)**：
  ```bat
  set PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
  set npm_config_registry=https://registry.npmmirror.com
  scripts\setup_env.bat
  ```
*(若 Conda 本体下载较慢，可通过 `conda config` 修改用户主目录下的全局 `.condarc`，同样不会影响仓库文件。)*

### Python 核心依赖清单 (`backend/requirements.txt`)
- `scikit-learn>=1.4.0` (KMeans, RandomForestRegressor)
- `gymnasium>=0.29.0` (强化学习仿真环境接口)
- `stable-baselines3>=2.2.0` (DQN 算法实现)
- `torch>=2.0.0` (PyTorch CPU 训练与张量运算)
- `fastapi>=0.110.0` / `uvicorn>=0.28.0` (高性能 Web 服务)
- `pandas>=2.0.0` / `pyarrow>=15.0.0` / `numpy>=1.24.0` (数据处理与 Parquet 读写)
- `matplotlib>=3.7.0` (保存 DQN Loss 曲线 PNG)
- `python-pptx>=0.6.23` (重新生成课程汇报 PPT)

---

## 四、数据来源与预处理流程

1. **真实数据源**：
   - 官方源：[Citi Bike System Data](https://citibikenyc.com/system-data)
   - 采集范围：Jersey City / Hudson Waterfront 区域 2024 年 6 月、7 月、8 月连续 3 个月夏季运营数据（`JC-202406`、`JC-202407`、`JC-202408`）。
2. **封闭运营路网构建**：
   - 第一轮扫描：分块读取（`chunksize=50000`），统计全部 364 个站点的借还总频次，选出活跃度最高的 **Top 30 核心站点**。
   - 第二轮清洗：仅保留起点与终点**均在 Top 30 站点内部**的骑行记录，过滤误操作（时长 < 1 分钟）与未归还异常（时长 > 24 小时），构建起严格自洽的封闭运营子系统。
   - 最终清洗保留有效行程：**121,974 条**真实骑行记录。
3. **小时级序列聚合**：
   - 生成 2024-06-01 至 2024-08-31 完整的连续 2,208 小时笛卡尔积时间步，统计各站点及后续各片区每小时的实际借车量（Pickups）与归还量（Returns），无缝消除时间断点。

---

## 五、无监督学习：K-means 运营片区划分

### 1. 输入与特征处理
- 输入：选定 30 个站点的经纬度坐标 $(\text{lat}, \text{lng})$。
- **局部平面投影转换**：为避免直接计算经纬度欧氏距离带来的纬度形变，以区域几何中心 $(40.73^\circ \text{N}, -74.035^\circ \text{W})$ 为参考点，转化为局部相对千米直角坐标：
  $$x = (\text{lng} - \text{lng}_0) \times 111.0 \times \cos(\text{lat}_0) \approx (\text{lng} - \text{lng}_0) \times 84.14 \text{ km}$$
  $$y = (\text{lat} - \text{lat}_0) \times 111.0 \text{ km}$$
- 超参数：`n_clusters = 3`, `random_state = 42`。

### 2. 聚类结果与评价指标
- **轮廓系数 (Silhouette Score)**：`0.4314`（表明 3 个片区具备良好的空间聚集度与清晰边界）。
- **戴维斯-鲍尔丁指数 (Davies-Bouldin Index)**：`0.7406`（簇间分离充分）。
- **簇内平方和 (Inertia)**：`16.75`。

### 3. 片区业务特征划分
- **片区 0 (霍博肯及北部沿河枢纽)**：9 个站点，历史借车 44,009 次，还车 44,334 次；
- **片区 1 (市中心换乘商业区)**：13 个站点，历史借车 47,276 次，还车 46,786 次；
- **片区 2 (南部金融与滨水居住区)**：8 个站点，历史借车 30,689 次，还车 30,854 次。

---

## 六、监督学习：随机森林借车需求预测

### 1. 任务与时序切分
- 目标：预测各片区下一小时的借车需求量（$y \ge 0$）。
- **杜绝数据泄露的时序切分**：
  - 训练集：2024-06-07 至 2024-07-31（3,891 个片区小时样本）；
  - 测试集：2024-08-01 至 2024-08-31（2,235 个片区小时样本，严格保留在训练过程之后）。

### 2. 特征工程 (11 维特征)
- 时间特征：`cluster_id`（片区）、`hour`（0-23 小时）、`dayofweek`（0-6 星期）、`is_weekend`（是否周末）、`month`。
- 多尺度历史滞后特征：
  - `lag_1h`：前 1 小时借车量（捕捉短期骤增趋势）；
  - `lag_2h`、`lag_3h`：前 2、3 小时借车量；
  - `lag_24h`：前 24 小时同刻借车量（捕捉日周期性）；
  - `lag_168h`：前 168 小时同刻借车量（捕捉周周期性）；
  - `rolling_mean_3h`：前 3 小时滚动平滑借车均值。

### 3. 测试集评估指标
- **平均绝对误差 (MAE)**：`4.817` 辆/小时
- **均方根误差 (RMSE)**：`7.042` 辆/小时
- **决定系数 ($R^2$ Score)**：`0.7855`
- 分片区表现：
  - 片区 0：MAE `5.173` | RMSE `7.634` | $R^2$ `0.7793`
  - 片区 1：MAE `5.202` | RMSE `7.615` | $R^2$ `0.7960`
  - 片区 2：MAE `4.521` | RMSE `6.505` | $R^2$ `0.6351`
- **主要特征重要性 Top 3**：
  1. `lag_168h` (上周同刻规律)：**28.25%**
  2. `lag_1h` (最近短期趋势)：**20.27%**
  3. `lag_24h` (前日同刻规律)：**19.09%**

---

## 七、强化学习：DQN 跨片区动态单车调度

### 1. 马尔可夫决策过程 (MDP) 设定
- **智能体 (Agent)**：调度指挥系统。
- **环境 (Environment)**：基于 Gymnasium 标准接口构建的 `BikeRebalancingEnv`。
- **时间步与周期**：1 step = 1 小时，1 episode = 24 小时（1个自然日）。
- **状态空间 $\mathcal{S}$ (`Box(7)`)**：
  $$\mathbf{s}_t = [\text{inv}_0, \text{inv}_1, \text{inv}_2, \hat{d}_0, \hat{d}_1, \hat{d}_2, \text{hour}]$$
  包含 3 个片区的当前可用库存、随机森林对下一小时 3 个片区需求的预测值、当前小时序号。
- **动作空间 $\mathcal{A}$ (`Discrete(7)`)**：
  - `0`：不调度 (No-op)
  - `1`：片区 0 $\to$ 片区 1
  - `2`：片区 0 $\to$ 片区 2
  - `3`：片区 1 $\to$ 片区 0
  - `4`：片区 1 $\to$ 片区 2
  - `5`：片区 2 $\to$ 片区 0
  - `6`：片区 2 $\to$ 片区 1
  每次调运基准量为 $B = 5$ 辆；实际搬运量为 $\min(\text{inv}_{\text{src}}, 5)$，避免负库存。
- **严格车辆守恒**：
  $$\sum_{c=0}^2 \text{inv}_c(t) + \sum \text{in\_transit}(t) \equiv 120 \text{ 辆}$$
  只有真实成功借出的单车，才根据其实际目的地片区和骑行时间加入未来归还队列，严禁车辆凭空生成或消失。
- **奖励函数**：
  $$R_t = 1.0 \times \text{Fulfilled}_t - 2.0 \times \text{Lost}_t - 0.5 \times \text{Dispatched}_t$$
  满足一次骑行奖励 $+1.0$，发生缺车一次重罚 $-2.0$，每搬移一辆车消耗调运成本 $0.5$。

### 2. 训练配置
- 算法：Stable-Baselines3 `DQN("MlpPolicy", ...)`，网络结构 `[64, 64]`。
- 训练集：2024-06 至 2024-07 历史日期构建 episode；
- 训练步数：25,000 steps（在 CPU 上 51 秒完成，模拟约 1,041 个运营日）。

### 3. 测试集（8月份 31 天）客观对比评测

| 运营评测指标 | 无调度基线 (Baseline) | DQN 智能动态调度 | 调度成效对比 |
| :--- | :---: | :---: | :---: |
| **总满足骑行订单** | 35,372 笔 | **36,358 笔** | **多满足 986 次骑行** |
| **总缺车订单 (未满足)** | 3,577 笔 | **2,591 笔** | **减少 986 次缺车停摆** |
| **平均需求满足率** | 88.36% | **90.83%** | **提升 +2.47%** |
| **总调运成本** | 0.0 | 1,469.5 | 成本适度可控 |
| **累计系统净奖励** | 28,218.0 | **29,510.5** | 调度收益覆盖成本 |

---

## 八、模型训练与全流程复现命令

因为仓库默认忽略原始数据与训练产物，首次克隆项目后需要执行一次离线流水线，以下载真实数据、训练模型并生成评估轨迹（全程约 1 分钟，默认 CPU 运行即可）。

> **网络提示**：`prepare_data.py` 默认从 Citi Bike 官方 AWS S3 (`s3.amazonaws.com`) 下载 3 个压缩包（共约 11.5 MB）。如果部分网络环境无法直连 S3，可向仓库维护者获取 `JC-202406-citibike-tripdata.csv.zip`、`JC-202407-citibike-tripdata.csv.zip`、`JC-202408-citibike-tripdata.csv.zip` 这 3 个文件，直接放入 `backend/data/raw/` 目录，脚本会自动命中本地缓存并继续后续流程。

### 一键执行
- **Linux / macOS / WSL2**：`./scripts/run_pipeline.sh`
- **Windows (Anaconda PowerShell Prompt)**：`.\scripts\run_pipeline.ps1`
- **Windows (Anaconda Prompt / CMD)**：`scripts\run_pipeline.bat`

### 分步手动执行（任意终端）
```bash
conda activate bikeflow
cd backend

# 1. 下载并预处理 Citi Bike 真实数据 (约 10-15 秒)
python prepare_data.py

# 2. 运行 K-means 聚类并生成片区划分 (约 2 秒)
python clustering.py

# 3. 训练随机森林需求预测回归器 (约 5 秒)
python forecasting.py

# 4. 训练 DQN 调度智能体模型 (约 50 秒)
python train_dqn.py

# 5. 执行测试集评估并导出前端回放轨迹 (约 3 秒)
python evaluate.py
```

---

## 九、前后端启动与演示步骤

### 方式一：使用项目启动脚本（推荐）

- **单服务一键启动（FastAPI 直接托管 `frontend/dist/` 静态页面）**：
  - Linux / macOS / WSL2：`./scripts/start_backend.sh`
  - Windows (Anaconda PowerShell Prompt)：`.\scripts\start_backend.ps1`
  - Windows (Anaconda Prompt / CMD)：`scripts\start_backend.bat`
  - 浏览器访问：http://localhost:8000 （API 文档：http://localhost:8000/docs）

- **开发模式双终端启动（支持热重载）**：
  - 终端 1 启动后端（同上 `start_backend.*`）
  - 终端 2 启动前端：`./scripts/start_frontend.sh`（或 `.\scripts\start_frontend.ps1` / `scripts\start_frontend.bat`）
  - 浏览器访问：http://localhost:5173（Vite 已配置自动将 `/api` 代理至 `8000` 端口）

### 方式二：在 VS Code 中启动与调试

1. 用 VS Code 打开项目根目录。
2. 按 `Ctrl+Shift+P` → `Python: Select Interpreter`，选择前面创建的 **`bikeflow`** 环境。
3. 打开左侧“运行与调试 (`Ctrl+Shift+D`)”，在顶部下拉菜单中直接选择：
   - **`全栈启动: 后端 + 前端`**：一键同时启动 FastAPI 后端与 Vite 前端开发服务器；
   - 或单独启动 **`后端: 启动 FastAPI 服务 (uvicorn)`**、**`前端: 启动 Vite 开发服务器 (npm run dev)`** 以及 5 个离线训练脚本。

### 方式三：手动命令启动（通用）

```bash
# 终端 1：启动后端 FastAPI
conda activate bikeflow
cd backend
uvicorn app:app --host 0.0.0.0 --port 8000 --reload

# 终端 2（可选，若需前端热重载开发）：启动 Vite
cd frontend
npm run dev
```

### 演示操作指南
1. **页面一【运营片区划分】**：
   - 查看散点图中 30 个核心站点的空间坐标分布；
   - 观察 3 个聚类中心坐标与各片区历史总吞吐量对比。
2. **页面二【借车需求预测】**：
   - 切换测试集日期（如 `2024-08-15`）与片区；
   - 观察实际借车曲线与随机森林预测曲线的拟合度；
   - 体验底部“在线单步需求预测交互器”，输入小时与滞后特征，获取实时推理。
3. **页面三【DQN 智能动态调度】**：
   - 点击“▶️ 连续播放”或拖动滑动条，观察 00:00 至 23:00 仿真进程；
   - 查看 DQN 在不同时刻做出的调运决策与库存柱状条动态消长；
   - 查看“车队总数 120 辆严格守恒”指示与测试集对比统计表格。

---

## 十、仿真简化假设与系统局限性

为了在课程实验与可解释性之间取得平衡，系统作出了以下合理简化假设：

1. **封闭路网假设**：
   - 仅纳入 Top 30 核心站点之间的封闭骑行，未考虑骑往区域外部的单车流失。
2. **离散时间步假设**：
   - 仿真以 1 小时为离散决策步长，实际运营中调度货车可在分钟级执行连续搬运。
3. **固定搬移批量假设**：
   - 每次调运基准批量设定为固定 5 辆，未考虑调度车实际载车容量变化（如 10 辆/20 辆大货车）。
4. **实时归还时间近似**：
   - 骑行归还小时数按持续时间离散取整向上计算（$\ge 1$ 小时），借出单车在下一时间步及其之后到达目的片区。
5. **模型简化**：
   - 需求预测未引入天气、突发降水等外部气象数据，主要依赖时间周期性与历史自相关特征。
