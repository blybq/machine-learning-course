# 01. 配置、数据预处理与 K-means 聚类详解

本篇覆盖三个文件：[config.py](file:///home/blybq/code-project/machine-learning-course/backend/config.py)、[prepare_data.py](file:///home/blybq/code-project/machine-learning-course/backend/prepare_data.py)、[clustering.py](file:///home/blybq/code-project/machine-learning-course/backend/clustering.py)。

---

## 一、全局配置：[config.py](file:///home/blybq/code-project/machine-learning-course/backend/config.py)

### 宏观作用
整个后端只有一个配置文件，不搞复杂的 YAML/环境变量框架。所有脚本需要用到的路径、随机种子、奖励权重都从这里导入，保证实验可复现且参数修改只改一处。

### 微观代码细节
1. **现代路径写法 `pathlib.Path`**（第 8~17 行）：
   - `Path(__file__).resolve().parent`：拿到 `config.py` 所在的绝对目录（即 `backend/`）。`Path` 对象支持用 `/` 直接拼接子路径（如 `DATA_DIR / "raw"`），比传统的 `os.path.join` 更直观。
   - `.mkdir(parents=True, exist_ok=True)`：自动创建目录。`parents=True` 表示父目录不存在时一并创建；`exist_ok=True` 表示目录已存在时不报错。
2. **核心超参数一览**：
   - `TOP_N_STATIONS = 30`：从数百个站点中只取最活跃的 30 个，构成封闭研究区。
   - `TRAIN_END_DATE = "2024-07-31 23:59:59"`：6 月和 7 月归为训练集，8 月归为测试集。
   - `DISPATCH_BIKES = 5`、`COST_PER_BIKE = 0.5`、`FULFILL_REWARD = 1.0`、`LOST_PENALTY = 2.0`、`INITIAL_INVENTORY_PER_CLUSTER = 40`：强化学习仿真环境的物理与奖励参数。

---

## 二、数据预处理：[prepare_data.py](file:///home/blybq/code-project/machine-learning-course/backend/prepare_data.py)

### 宏观逻辑：为什么要“两轮遍历”？
原始数据是 3 个月的 `.csv.zip` 文件（每个压缩包解开都有上十万行）。如果一次性用 `pd.read_csv()` 全读进内存再做交叉过滤，不仅占内存，代码也容易卡顿。因此这里设计成清晰的**两轮流式（分块）扫描**：
- **第 1 轮 (`select_top_stations`)**：只统计每个站点出现了多少次，找出 Top 30 站点集合；
- **第 2 轮 (`build_closed_trips_and_hourly`)**：只保留起点和终点**同时**在这 30 个站点内的记录，再按小时聚合成连续时间序列。

### 微观代码与 API 细节（含每一步的数据形态变化）

#### 1. 兼容两种导入方式的 `try ... except ImportError`（第 18~31 行）
```python
try:
    from config import ...
except ImportError:
    from backend.config import ...
```
- **为什么这么写**：如果你在 `backend/` 目录下运行 `python prepare_data.py`，Python 能直接找到 `config.py`；但如果你在项目根目录运行 `python -m backend.prepare_data`（或 `uvicorn backend.app:app`），Python 需要写成 `from backend.config import ...`。加这个兜底后，不管你在哪个目录启动都能正常运行。

#### 2. 下载缓存与解压 Zip（第 34~56 行）
- `urllib.request.urlretrieve(url, dest_path)`：把远程 3 个月的 `.csv.zip` 二进制压缩包下载到 `backend/data/raw/`，并用 `if not dest_path.exists():` 做到**一次下载、本地缓存**。
- `zipfile.ZipFile` 与跳过 `__MACOSX`：macOS 打包的 zip 经常附带 `__MACOSX/._xxx.csv` 这种二进制元数据文件，如果不跳过，用 `pandas` 按 UTF-8 去读就会报 `UnicodeDecodeError`。`not name.startswith("__MACOSX")` 就是专门避开这个坑。

#### 3. 第一轮扫描：`select_top_stations`（第 59~120 行）
- **这一步要处理的输入数据**：
  从 `.csv.zip` 二进制包里解压出来的**原始纯文本 CSV**（共 13 列，每行 1 笔骑行订单），只挑其中 8 列读入内存：
  ```text
  start_station_id, start_station_name, start_lat, start_lng, end_station_id, end_station_name, end_lat, end_lng
  HB102, Hoboken Terminal..., 40.73619, -74.02902, JC115, Grove St PATH, 40.71941, -74.04309
  ```
- **代码怎么处理**：
  ```python
  chunks = pd.read_csv(f, chunksize=50000, usecols=[...], dtype=str)
  ```
  - **`chunksize=50000`**：`pd.read_csv` 不一次性读入全表，而是返回一个迭代器，每次 `for chunk in chunks:` 只流式读取 5 万行 `DataFrame`。
  - **`dtype=str`**：站点编号既有 `"HB102"` 这种带字母的，也有纯数字的，统一按字符串读取防止类型推断警告。
  - **`Counter()`**：Python 内置计数器，对每行起点和终点站号计数，最后 `station_counts.most_common(30)` 取出前 30 名。
- **处理完的数据形态与输出文件**：
  - 内存里得到 `top_sids`（30 个站号集合 `set`）和 `stations`（列表）。
  - 落盘保存为 **`stations.json`**（纯文本 JSON 数组，长度 30），丢弃了其余 334 个站点。每个元素长这样：
    ```json
    {"station_id": "HB102", "station_name": "Hoboken Terminal - River St & Hudson Pl", "lat": 40.73619163, "lng": -74.029028058, "total_count": 32250}
    ```

#### 4. 第二轮清洗：`build_closed_trips_and_hourly` 前半段（第 123~171 行）
- **这一步要处理的输入数据**：
  再次流式读取 3 个 `.csv.zip` 里的原始 CSV，这次只读 5 列（`ride_id`, `started_at`, `ended_at`, `start_station_id`, `end_station_id`，全为字符串），配合上一步得到的 `top_station_ids` 集合。
- **代码怎么处理**：
  - `mask = chunk["start_station_id"].isin(top_station_ids) & chunk["end_station_id"].isin(top_station_ids)`：过滤出起终点**都在** Top 30 内的封闭行程，`&` 是 pandas 逐元素“逻辑与”。
  - `pd.concat(clean_trips, ignore_index=True)`：把所有分块筛出的子表上下拼成一张总表。
  - `pd.to_datetime(...)` 把时间字符串转成真实时间对象，再用 `.dt.total_seconds() / 60.0` 算出骑行分钟数，剔除 `< 1 分钟` 或 `> 1440 分钟` 的异常单。
- **处理完的数据形态与输出文件**：
  - 落盘为二进制文件 **`trips_closed.parquet`**（体积小、读写快，保留精确数据类型）。
  - 用 `pd.read_parquet()` **解码**后，内存里是一张 **121,974 行 × 6 列** 的 `DataFrame`：
    | `ride_id` (`object`) | `started_at` (`datetime64`) | `ended_at` (`datetime64`) | `start_station_id` (`object`) | `end_station_id` (`object`) | `duration_minutes` (`float64`) |
    | :--- | :--- | :--- | :---: | :---: | :---: |
    | `1AB4E466DCCC4147` | `2024-05-31 23:38:55.590` | `2024-06-01 05:20:10.320` | `HB102` | `JC105` | `341.245617` |

#### 5. 按小时聚合与补齐 0 需求时间步：`build_closed_trips_and_hourly` 后半段（第 173~210 行）
- **这一步要处理的输入数据**：
  上一步内存中的 `trips_df`（121,974 条逐笔订单）。
- **代码怎么处理（避开“0 需求小时丢失”的坑）**：
  - 如果直接 `trips_df.groupby(["start_hour", "start_station_id"]).size()`，得到的 `pickups` 表只有**发生过借车**的小时（比如凌晨 3 点没人借车，表里就根本没有这一行），后面做 `lag_1h` 时间会错位。
  - 因此先用 `pd.date_range(..., freq="1h")` 生成连续 2,210 个小时，再用 `pd.MultiIndex.from_product([all_hours, station_list]).to_frame()` 生成 `2210 × 30 = 66,300` 行的完整骨架表 `grid`。
  - 用 `grid.merge(pickups, on=["timestamp", "station_id"], how="left")` 做左连接（SQL `LEFT JOIN`），未匹配到的空小时填 `0`。
- **处理完的数据形态与输出文件**：
  - 落盘为纯文本 **`hourly_station_demand.csv`**（**66,300 行 × 4 列**），每小时每个站点都有且仅有一行：
    ```csv
    timestamp,station_id,pickups,returns
    2024-05-31 23:00:00,HB101,0,0
    2024-05-31 23:00:00,HB102,2,0
    ```

---

## 三、无监督聚类：[clustering.py](file:///home/blybq/code-project/machine-learning-course/backend/clustering.py)

### 宏观逻辑
这里的输入是上一阶段 `prepare_data.py` 筛选并保存好的 `stations.json`（**已经丢弃了其余 334 个长尾/边缘站点，只包含 Top 30 核心站点**）。`clustering.py` 只对这 30 个站点做 `KMeans(n_clusters=3)` 聚类，得到 3 个运营片区（Cluster 0 / 1 / 2），再把站点的片区编号映射回小时需求表和行程表，完成“30 个站点 → 3 个片区”的空间降维（使后续随机森林需求更平滑、DQN 动作空间从 871 降到 7）。

### 微观代码与 API 细节（含每一步的数据形态变化）

#### 1. 坐标投影与构建聚类输入矩阵（第 33~72 行）
- **输入**：读取 `stations.json`（30 个含 `lat`, `lng` 的字典列表）。
- **为什么要转成局部千米坐标？**
  在地球表面，纬度每差 1 度大约是 `111.0 km`；但经线向两极收敛，在北纬 `40.73°`（纽约/泽西市）附近，经度每差 1 度只有 `111.0 × cos(40.73°) ≈ 84.14 km`。直接拿 `(lat, lng)` 算欧氏距离会让东西方向被拉伸。因此 `latlng_to_xy` 以几何中心 `(40.7300, -74.0350)` 为原点，转换成平面相对千米坐标 `(x_km, y_km)`。
- **处理后形态**：得到 NumPy 矩阵 `X`，形状 **`(30, 2)`**（30 行站点 × 2 列 `[x_km, y_km]` 浮点数）。

#### 2. `scikit-learn` K-means 拟合与评估（第 74~90 行）
```python
kmeans = KMeans(
    n_clusters=N_CLUSTERS,
    random_state=KMEANS_RANDOM_STATE,
    n_init=10,
)
cluster_labels = kmeans.fit_predict(X)
```
- **`n_init=10`**：用不同随机初始中心跑 10 次，取簇内平方和（Inertia）最小的那一组。
- **`fit_predict(X)`**：拟合模型并输出 `cluster_labels`——长度为 `30` 的一维整数数组（如 `[0, 1, 0, 2, ...]`），对应每个站点归属哪个片区。
- **`kmeans.cluster_centers_`**：形状为 `(3, 2)` 的二维数组，存放 3 个聚类中心的 `(x_km, y_km)` 坐标（随后用 `xy_to_latlng` 反算回经纬度方便画图）。
- **评估指标（抽象定义 vs 本项目具体含义）**：
  1. **轮廓系数 (Silhouette Score = `0.4314`)**：
     - **抽象定义**：对每个样本 $i$ 计算 $s_i = \frac{b_i - a_i}{\max(a_i, b_i)}$ 后求全集平均，其中 $a_i$ 为样本 $i$ 到同簇其他样本的平均距离（簇内凝聚度），$b_i$ 为样本 $i$ 到最近邻簇所有样本的平均距离（簇间分离度），取值 $[-1, 1]$，越接近 $1$ 越好。
     - **本项目含义**：衡量 30 个站点在**局部平面千米空间**中的划分清晰度。$a_i$ 是某个站点到同片区其他站点的平均公里数，$b_i$ 是它到最近相邻片区所有站点的平均公里数。`0.4314` 说明三个片区内部比较紧凑、片区边界也较清晰。
  2. **戴维斯-鲍尔丁指数 (Davies-Bouldin Index = `0.7406`)**：
     - **抽象定义**：$\text{DBI} = \frac{1}{K}\sum_{i=1}^K \max_{j \neq i} \frac{s_i + s_j}{d(\mu_i, \mu_j)}$，即任意两簇“类内半径之和”与“中心距”比值的最大值的平均，越接近 $0$ 越好。
     - **本项目含义**：各片区内部站点散布半径（公里）与片区几何中心之间距离的比值。`0.7406` 说明片区自身半径明显小于片区中心间距，三个片区没有大面积重叠混杂。
  3. **簇内误差平方和 (Inertia = `16.75`)**：
     - **抽象定义**：$\mathcal{J} = \sum_{k=1}^K \sum_{x \in C_k} \|x - \mu_k\|^2$，即 K-means 优化的目标函数。
     - **本项目含义**：30 个站点到各自所属片区中心的欧氏距离（单位：千米）的平方总和（单位：$\text{km}^2$），平均每个站点离片区中心不到 0.75 km。

#### 3. `.map()` 映射与片区级聚合（第 109~164 行）
这一步把**站点级数据**全部升级为**片区级数据**，包含两张表的转换：
- **表 A：小时需求聚合**
  - **输入**：`hourly_station_demand.csv`（66,300 行 × 4 列：`timestamp, station_id, pickups, returns`）。
  - **处理**：用 `hourly_df["station_id"].map(station_cluster_map)` 批量把站号替换成片区号 `0/1/2`，再用 `groupby(["timestamp", "cluster_id"])[["pickups", "returns"]].sum()` 把同片区站点相加。
  - **输出形态**：落盘为 **`hourly_cluster_demand.csv`**（**6,630 行 × 4 列**，即 `2,210 小时 × 3 片区`，列为 `timestamp, cluster_id, pickups, returns`）。
- **表 B：行程表打片区标签**
  - **输入**：`trips_closed.parquet`（二进制，解码后 121,974 行 × 6 列）。
  - **处理**：对 `start_station_id` 和 `end_station_id` 分别 `.map()` 得到 `start_cluster` 与 `end_cluster`。
  - **输出形态**：落盘为二进制 **`trips_clustered.parquet`**。用 `pd.read_parquet()` 解码后是 **121,974 行 × 8 列**（在原 6 列基础上新增 `start_cluster (int64)` 和 `end_cluster (int64)`）。

#### 4. 模型与展示 JSON 持久化（第 166~194 行）
- **`kmeans_model.joblib`**（二进制文件）：用 `joblib.load()` **解码**后是一个 Python 字典，键为 `['kmeans', 'ref_lat', 'ref_lng', 'km_per_lat', 'km_per_lng']`（把模型与投影参数打包在一起，保证后续推理尺度一致）。
- **`station_clusters.json`**（纯文本 JSON）：包含 `metrics`、`cluster_centers`、`cluster_stats` 与带 `cluster_id` 的 30 个站点详情，供 FastAPI `/api/clusters` 直接返回给前端。
