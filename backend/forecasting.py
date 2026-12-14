"""
监督学习模块：随机森林需求预测
1. 提取时间特征（小时、星期、周末标识）与多尺度历史滞后特征（t-1, t-2, t-3, t-24, t-168, 滚动均值）
2. 按严格时间先后划分训练集（6月-7月）与测试集（8月），杜绝未来数据泄露
3. 使用 RandomForestRegressor 进行训练与评估（MAE, RMSE, R2）
4. 导出特征重要性与测试集预测对照曲线，保存模型供在线推理与仿真调用
"""
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

try:
    from config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        RF_N_ESTIMATORS,
        RF_MAX_DEPTH,
        RF_MAX_FEATURES,
        RF_RANDOM_STATE,
        TRAIN_END_DATE,
    )
except ImportError:
    from backend.config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        RF_N_ESTIMATORS,
        RF_MAX_DEPTH,
        RF_MAX_FEATURES,
        RF_RANDOM_STATE,
        TRAIN_END_DATE,
    )

FEATURE_COLUMNS = [
    "cluster_id",
    "hour",
    "dayofweek",
    "is_weekend",
    "month",
    "lag_1h",
    "lag_2h",
    "lag_3h",
    "lag_24h",
    "lag_168h",
    "rolling_mean_3h",
]


def build_forecasting_features(cluster_hourly_df: pd.DataFrame) -> pd.DataFrame:
    """构建多片区小时级特征数据集"""
    df = cluster_hourly_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["cluster_id", "timestamp"]).reset_index(drop=True)

    # 时间特征
    df["hour"] = df["timestamp"].dt.hour
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["is_weekend"] = df["dayofweek"].isin([5, 6]).astype(int)
    df["month"] = df["timestamp"].dt.month

    # 滞后特征（按各片区分组后 shift，避免片区边界处把上一个片区末尾数据串到下一个片区开头）
    for lag in [1, 2, 3, 24, 168]:
        df[f"lag_{lag}h"] = df.groupby("cluster_id")["pickups"].shift(lag)

    # 过去3小时滚动借车均值：必须先 shift(1) 再 rolling，只用 t-1, t-2, t-3 计算均值，防止包含当前时刻 t 造成数据泄露
    df["rolling_mean_3h"] = (
        df.groupby("cluster_id")["pickups"]
        .shift(1)
        .rolling(window=3, min_periods=1)
        .mean()
    )

    # 剔除由于滞后 168 小时（1周）产生的初期空值
    df = df.dropna().reset_index(drop=True)
    return df


def train_forecasting_model():
    print("=" * 60)
    print("开始执行随机森林借车需求预测任务...")
    print("=" * 60)

    # 1. 加载片区级借还小时数据
    hourly_path = PROCESSED_DATA_DIR / "hourly_cluster_demand.csv"
    cluster_hourly = pd.read_csv(hourly_path)

    # 2. 构建特征
    featured_df = build_forecasting_features(cluster_hourly)
    print(f"[特征构建] 构造完成，有效样本量: {len(featured_df)}，特征数: {len(FEATURE_COLUMNS)}")

    # 3. 按严格时间先后切分训练集与测试集
    train_mask = featured_df["timestamp"] <= TRAIN_END_DATE
    test_mask = featured_df["timestamp"] > TRAIN_END_DATE

    train_data = featured_df[train_mask]
    test_data = featured_df[test_mask]

    print(f"[数据切分] 训练集时间跨度: {train_data['timestamp'].min()} 至 {train_data['timestamp'].max()} ({len(train_data)} 样本)")
    print(f"[数据切分] 测试集时间跨度: {test_data['timestamp'].min()} 至 {test_data['timestamp'].max()} ({len(test_data)} 样本)")

    X_train = train_data[FEATURE_COLUMNS]
    y_train = train_data["pickups"]
    X_test = test_data[FEATURE_COLUMNS]
    y_test = test_data["pickups"]

    # 4. 训练随机森林回归器
    rf = RandomForestRegressor(
        n_estimators=RF_N_ESTIMATORS,
        max_depth=RF_MAX_DEPTH,
        max_features=RF_MAX_FEATURES,
        random_state=RF_RANDOM_STATE,
        n_jobs=-1,
    )
    print("\n[模型训练] 正在拟合随机森林回归模型...")
    rf.fit(X_train, y_train)

    # 5. 测试集预测与评估
    y_pred = rf.predict(X_test)
    # 预测值向下截断为非负数（借车需求不可能为负）
    y_pred = np.maximum(y_pred, 0)

    overall_mae = float(mean_absolute_error(y_test, y_pred))
    overall_rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    overall_r2 = float(r2_score(y_test, y_pred))

    print(f"\n[整体测试集评价指标]")
    print(f"  - 平均绝对误差 (MAE):  {overall_mae:.3f} 辆/小时")
    print(f"  - 均方根误差 (RMSE):  {overall_rmse:.3f} 辆/小时")
    print(f"  - 决定系数 (R2 Score): {overall_r2:.4f}")

    # 分片区评估指标
    cluster_metrics = {}
    test_data = test_data.copy()
    test_data["pred_pickups"] = y_pred

    for cid in sorted(test_data["cluster_id"].unique()):
        c_sub = test_data[test_data["cluster_id"] == cid]
        c_mae = float(mean_absolute_error(c_sub["pickups"], c_sub["pred_pickups"]))
        c_rmse = float(np.sqrt(mean_squared_error(c_sub["pickups"], c_sub["pred_pickups"])))
        c_r2 = float(r2_score(c_sub["pickups"], c_sub["pred_pickups"]))
        cluster_metrics[int(cid)] = {
            "mae": round(c_mae, 3),
            "rmse": round(c_rmse, 3),
            "r2": round(c_r2, 4),
            "avg_demand": round(float(c_sub["pickups"].mean()), 2),
        }
        print(f"  * 片区 {cid} -> MAE: {c_mae:.3f}, RMSE: {c_rmse:.3f}, R2: {c_r2:.4f}, 平均借车量: {c_sub['pickups'].mean():.2f}")

    # 6. 特征重要性
    importances = rf.feature_importances_
    feature_imp_list = []
    for col, imp in sorted(zip(FEATURE_COLUMNS, importances), key=lambda x: x[1], reverse=True):
        feature_imp_list.append({
            "feature": col,
            "importance": round(float(imp), 4),
        })
    print("\n[特征重要性 Top 5]")
    for item in feature_imp_list[:5]:
        print(f"  - {item['feature']:15s}: {item['importance']:.4f}")

    # 7. 保存持久化模型
    model_path = MODELS_DIR / "rf_model.joblib"
    joblib.dump(rf, model_path)
    print(f"\n[保存成功] 随机森林模型已持久化到 {model_path.name}")

    # 保存全体样本预测供强化学习仿真调用
    featured_df["pred_pickups"] = np.maximum(rf.predict(featured_df[FEATURE_COLUMNS]), 0)
    all_dates_path = PROCESSED_DATA_DIR / "forecast_all_dates.parquet"
    featured_df[["timestamp", "cluster_id", "hour", "pickups", "pred_pickups"]].to_parquet(all_dates_path, index=False)
    print(f"[保存成功] 全量预测数据已写入 {all_dates_path.name}")

    # 8. 保存测试集预测结果明细供前端回显与可视化
    train_dates = sorted(train_data["timestamp"].dt.strftime("%Y-%m-%d").unique().tolist())
    test_data["date_str"] = test_data["timestamp"].dt.strftime("%Y-%m-%d")
    available_dates = sorted(test_data["date_str"].unique().tolist())

    hourly_series = []
    for _, row in test_data.iterrows():
        hourly_series.append({
            "timestamp": str(row["timestamp"]),
            "date": row["date_str"],
            "hour": int(row["hour"]),
            "cluster_id": int(row["cluster_id"]),
            "actual": int(row["pickups"]),
            "predicted": round(float(row["pred_pickups"]), 1),
        })

    forecast_json = {
        "metrics": {
            "overall": {
                "mae": round(overall_mae, 3),
                "rmse": round(overall_rmse, 3),
                "r2": round(overall_r2, 4),
            },
            "by_cluster": cluster_metrics,
        },
        "feature_importances": feature_imp_list,
        "train_dates": train_dates,
        "available_dates": available_dates,
        "hourly_series": hourly_series,
    }

    result_path = PROCESSED_DATA_DIR / "forecast_results.json"
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(forecast_json, f, ensure_ascii=False)
    print(f"[保存成功] 预测对比与特征重要性已写入 {result_path.name}")

    return rf, forecast_json


def load_rf_model():
    """加载已训练的随机森林模型"""
    model_path = MODELS_DIR / "rf_model.joblib"
    if not model_path.exists():
        raise FileNotFoundError("未找到训练好的随机森林模型，请先运行 train_forecasting_model()")
    return joblib.load(model_path)


def predict_demand(features: dict) -> float:
    """
    单样本需求推理函数，确保推理时特征处理与训练完全一致
    features 应包含 FEATURE_COLUMNS 中的全部键
    """
    rf = load_rf_model()
    # 一个 features 字典对应 DataFrame 中的一行样本，外层列表用于构造单行 DataFrame
    row_df = pd.DataFrame([features])[FEATURE_COLUMNS]
    pred = rf.predict(row_df)[0]
    return max(0.0, float(pred))


if __name__ == "__main__":
    train_forecasting_model()
