"""
FastAPI 后端接口服务
职责明确、扁平简洁：
1. GET /api/overview: 项目概览与各模块核心指标
2. GET /api/clusters: 站点分布、聚类划分与评价指标
3. GET /api/forecast: 随机森林需求预测对比、特征重要性与日期筛选
4. GET /api/dispatch: DQN 24小时逐小时动态调度轨迹与评测数据
5. POST /api/forecast/predict: 在线单点需求预测推理接口
"""
import json
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from config import BACKEND_DIR, PROCESSED_DATA_DIR, MODELS_DIR
    from forecasting import predict_demand, FEATURE_COLUMNS
except ImportError:
    from backend.config import BACKEND_DIR, PROCESSED_DATA_DIR, MODELS_DIR
    from backend.forecasting import predict_demand, FEATURE_COLUMNS

app = FastAPI(
    title="BikeFlow - 共享单车供需预测与动态调度系统",
    description="基于聚类、随机森林与深度强化学习的共享单车运营支撑系统",
    version="1.0.0",
)

# 允许跨域请求（支持 Vue 前端跨域访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_dist = BACKEND_DIR.parent / "frontend" / "dist"
if (frontend_dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")


def load_json_file(filename: str) -> dict:
    """辅助函数：读取 processed 目录下的 JSON 缓存文件"""
    filepath = PROCESSED_DATA_DIR / filename
    if not filepath.exists():
        raise HTTPException(
            status_code=500,
            detail=f"数据文件 {filename} 不存在，请先执行离线数据预处理与模型训练",
        )
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/")
def root():
    index_file = frontend_dist / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {
        "status": "online",
        "project": "基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统",
        "docs_url": "/docs",
    }


@app.get("/api/overview")
def get_overview():
    """系统概览接口：汇总三大模块的核心业务与模型表现"""
    clusters_data = load_json_file("station_clusters.json")
    forecast_data = load_json_file("forecast_results.json")
    dqn_metrics = load_json_file("dqn_metrics.json")

    return {
        "project_name": "基于聚类、随机森林与深度强化学习的共享单车供需预测及动态调度系统",
        "pipeline": [
            {"step": 1, "name": "无监督学习", "model": "K-means (K=3)", "task": "运营片区划分与站点聚合"},
            {"step": 2, "name": "监督学习", "model": "随机森林回归 (Random Forest)", "task": "片区小时借车需求预测"},
            {"step": 3, "name": "强化学习", "model": "深度 Q 网络 (DQN)", "task": "跨片区多车队动态再平衡调度"},
        ],
        "summary": {
            "total_stations": len(clusters_data.get("stations", [])),
            "n_clusters": clusters_data.get("metrics", {}).get("n_clusters", 3),
            "silhouette_score": clusters_data.get("metrics", {}).get("silhouette_score", 0),
            "forecast_mae": forecast_data.get("metrics", {}).get("overall", {}).get("mae", 0),
            "forecast_r2": forecast_data.get("metrics", {}).get("overall", {}).get("r2", 0),
            "dqn_fulfillment_rate": dqn_metrics.get("dqn", {}).get("avg_fulfillment_rate", 0),
            "baseline_fulfillment_rate": dqn_metrics.get("baseline", {}).get("avg_fulfillment_rate", 0),
            "total_test_trips_fulfilled": dqn_metrics.get("dqn", {}).get("total_fulfilled", 0),
        },
    }


@app.get("/api/clusters")
def get_clusters():
    """模块一接口：获取站点位置、所属片区、聚类中心与评价指标"""
    return load_json_file("station_clusters.json")


@app.get("/api/forecast")
def get_forecast(
    date: Optional[str] = Query(None, description="查询日期，格式 YYYY-MM-DD"),
    cluster_id: int = Query(-1, description="片区编号：-1表示全片区汇总，0/1/2表示具体片区"),
):
    """
    模块二接口：获取需求预测结果
    包含：测试集真实值与预测值对比曲线、模型指标、特征重要性
    """
    data = load_json_file("forecast_results.json")
    available_dates = data.get("available_dates", [])

    # 默认选取 2024-08-15 或第一个可用测试日期
    target_date = date if (date and date in available_dates) else ("2024-08-15" if "2024-08-15" in available_dates else available_dates[0])

    series = data.get("hourly_series", [])
    # 筛选指定日期的记录
    filtered = [s for s in series if s["date"] == target_date]

    if cluster_id >= 0:
        filtered = [s for s in filtered if s["cluster_id"] == cluster_id]
        # 按小时排序
        filtered = sorted(filtered, key=lambda x: x["hour"])
        chart_data = filtered
    else:
        # 全片区汇总：按小时把3个片区相加
        hour_map = {}
        for s in filtered:
            h = s["hour"]
            if h not in hour_map:
                hour_map[h] = {"hour": h, "actual": 0, "predicted": 0.0}
            hour_map[h]["actual"] += s["actual"]
            hour_map[h]["predicted"] = round(hour_map[h]["predicted"] + s["predicted"], 1)
        chart_data = [hour_map[h] for h in sorted(hour_map.keys())]

    return {
        "selected_date": target_date,
        "selected_cluster_id": cluster_id,
        "available_dates": available_dates,
        "metrics": data.get("metrics", {}),
        "feature_importances": data.get("feature_importances", []),
        "chart_data": chart_data,
    }


@app.get("/api/dispatch")
def get_dispatch():
    """模块三接口：获取 DQN 24小时动态调度回放轨迹及综合评估指标"""
    trajectory = load_json_file("dispatch_trajectory.json")
    metrics = load_json_file("dqn_metrics.json")
    return {
        "trajectory": trajectory,
        "metrics": metrics,
    }


class PredictRequest(BaseModel):
    cluster_id: int = Field(0, description="片区编号 (0, 1, 2)")
    hour: int = Field(8, description="小时 (0-23)")
    dayofweek: int = Field(2, description="星期几 (0:周一, 6:周日)")
    is_weekend: int = Field(0, description="是否周末 (0/1)")
    month: int = Field(8, description="月份 (6, 7, 8)")
    lag_1h: float = Field(25.0, description="前1小时借车量")
    lag_2h: float = Field(20.0, description="前2小时借车量")
    lag_3h: float = Field(15.0, description="前3小时借车量")
    lag_24h: float = Field(28.0, description="前24小时同刻借车量")
    lag_168h: float = Field(26.0, description="前168小时同刻借车量")
    rolling_mean_3h: float = Field(20.0, description="前3小时平均借车量")


@app.post("/api/forecast/predict")
def predict_single(req: PredictRequest):
    """在线推理接口：输入特征，返回模型预测借车需求量"""
    try:
        val = predict_demand(req.model_dump())
        return {
            "cluster_id": req.cluster_id,
            "hour": req.hour,
            "predicted_demand": round(val, 2),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
