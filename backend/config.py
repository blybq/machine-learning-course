"""
配置模块：包含路径定义与模型/环境超参数。
保持配置集中、简洁、透明。
"""
from pathlib import Path

# 路径配置
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = BACKEND_DIR / "models"
IMAGES_DIR = PROJECT_ROOT / "images"

# 确保目录存在
RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

# 真实数据来源（Citi Bike Jersey City 2024年6月-8月，连续3个月夏季高频数据）
DATA_URLS = [
    "https://s3.amazonaws.com/tripdata/JC-202406-citibike-tripdata.csv.zip",
    "https://s3.amazonaws.com/tripdata/JC-202407-citibike-tripdata.csv.zip",
    "https://s3.amazonaws.com/tripdata/JC-202408-citibike-tripdata.csv.zip",
]

# 站点筛选与封闭区域设定
TOP_N_STATIONS = 30  # 选取活跃度前30的站点构建封闭运营网络

# K-Means 聚类配置
N_CLUSTERS = 3
KMEANS_RANDOM_STATE = 42

# 随机森林需求预测配置
RF_N_ESTIMATORS = 100
RF_MAX_DEPTH = 12
RF_MAX_FEATURES = "sqrt"  # 每个节点从 sqrt(p) 个候选特征中寻找最佳切分
RF_RANDOM_STATE = 42
TRAIN_END_DATE = "2024-07-31 23:59:59"  # 2024-06-01 至 2024-07-31 训练集；2024-08 测试集

# DQN 动态调度环境配置
NUM_CLUSTERS = 3
EPISODE_HOURS = 24
DISPATCH_BIKES = 5               # 每次调度动作搬移自行车数量
COST_PER_BIKE = 0.5              # 单车搬移调运成本
FULFILL_REWARD = 1.0             # 每成功满足一次骑行需求的奖励
LOST_PENALTY = 2.0               # 每发生一次缺车（未满足需求）的惩罚
INITIAL_INVENTORY_PER_CLUSTER = 40  # 每个片区初始分配车辆数，总车队规模 120 辆
DQN_TOTAL_TIMESTEPS = 25000      # 适度训练步数，满足课程实验规模，快速收敛
RL_RANDOM_SEED = 42
