"""
无监督学习模块：K-means 运营片区划分
1. 使用局部平面投影坐标转换（经纬度 -> 千米）消除经度纬度尺度差异
2. 使用 scikit-learn 的 KMeans(n_clusters=3) 对 30 个站点进行聚类
3. 计算轮廓系数 (Silhouette Score) 与 Davies-Bouldin 指标评估聚类效果
4. 统计各片区的站点数、中心坐标及历史总吞吐量（借车/还车）
5. 生成片区级小时需求表与带片区标签的行程记录，供后续模块使用
"""
import json
import math
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, davies_bouldin_score

try:
    from config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        N_CLUSTERS,
        KMEANS_RANDOM_STATE,
    )
except ImportError:
    from backend.config import (
        PROCESSED_DATA_DIR,
        MODELS_DIR,
        N_CLUSTERS,
        KMEANS_RANDOM_STATE,
    )

# 局部投影参考中心点（Jersey City / Hoboken 几何中心）
REF_LAT = 40.7300
REF_LNG = -74.0350
KM_PER_LAT = 111.0
KM_PER_LNG = 111.0 * math.cos(math.radians(REF_LAT))  # 约 84.14 km/度


def latlng_to_xy(lat: float, lng: float):
    """经纬度转换为相对千米坐标 (x: 东西向 km, y: 南北向 km)"""
    x = (lng - REF_LNG) * KM_PER_LNG
    y = (lat - REF_LAT) * KM_PER_LAT
    return x, y


def xy_to_latlng(x: float, y: float):
    """相对千米坐标反向转回经纬度"""
    lng = (x / KM_PER_LNG) + REF_LNG
    lat = (y / KM_PER_LAT) + REF_LAT
    return lat, lng


def run_clustering():
    print("=" * 60)
    print("开始执行 K-means 运营片区聚类任务...")
    print("=" * 60)

    # 1. 读取站点信息
    stations_path = PROCESSED_DATA_DIR / "stations.json"
    with open(stations_path, "r", encoding="utf-8") as f:
        stations = json.load(f)

    # 2. 构建特征矩阵 X
    coords_xy = []
    for s in stations:
        x, y = latlng_to_xy(s["lat"], s["lng"])
        s["x_km"] = round(x, 4)
        s["y_km"] = round(y, 4)
        coords_xy.append([x, y])

    X = np.array(coords_xy)

    # 3. 拟合 KMeans
    kmeans = KMeans(
        n_clusters=N_CLUSTERS,
        random_state=KMEANS_RANDOM_STATE,
        n_init=10,
    )
    cluster_labels = kmeans.fit_predict(X)

    # 4. 计算聚类评价指标
    sil_score = float(silhouette_score(X, cluster_labels))
    db_score = float(davies_bouldin_score(X, cluster_labels))
    inertia = float(kmeans.inertia_)

    print(f"\n[聚类评价指标]")
    print(f"  - 轮廓系数 (Silhouette Score): {sil_score:.4f} (越接近1聚类效果越好)")
    print(f"  - 戴维斯-鲍尔丁指数 (Davies-Bouldin): {db_score:.4f} (越小越好)")
    print(f"  - 簇内平方和 (Inertia): {inertia:.4f}")

    # 5. 统计片区中心与各片区站点
    cluster_centers = []
    for cid in range(N_CLUSTERS):
        cx, cy = kmeans.cluster_centers_[cid]
        clat, clng = xy_to_latlng(cx, cy)
        cluster_centers.append({
            "cluster_id": cid,
            "center_lat": round(clat, 6),
            "center_lng": round(clng, 6),
            "center_x_km": round(float(cx), 4),
            "center_y_km": round(float(cy), 4),
        })

    # 为站点打上所属片区标签
    for i, s in enumerate(stations):
        s["cluster_id"] = int(cluster_labels[i])

    # 6. 读取小时借还数据，计算各片区的累计吞吐量
    hourly_df = pd.read_csv(PROCESSED_DATA_DIR / "hourly_station_demand.csv")
    station_cluster_map = {s["station_id"]: s["cluster_id"] for s in stations}
    hourly_df["cluster_id"] = hourly_df["station_id"].map(station_cluster_map)

    # 聚合到片区级
    cluster_hourly = (
        hourly_df.groupby(["timestamp", "cluster_id"])[["pickups", "returns"]]
        .sum()
        .reset_index()
    )
    cluster_hourly_path = PROCESSED_DATA_DIR / "hourly_cluster_demand.csv"
    cluster_hourly.to_csv(cluster_hourly_path, index=False)
    print(f"\n[保存成功] 片区级小时借还序列已写入 {cluster_hourly_path.name}")

    # 计算各片区综合统计
    cluster_stats = []
    # 业务语义化名称（按经纬度地理特征命名）
    cluster_names = [
        "片区 0 (霍博肯及北部沿河枢纽)",
        "片区 1 (市中心换乘商业区)",
        "片区 2 (南部金融与滨水居住区)",
    ]

    for cid in range(N_CLUSTERS):
        c_stations = [s for s in stations if s["cluster_id"] == cid]
        c_hourly = cluster_hourly[cluster_hourly["cluster_id"] == cid]
        total_pickups = int(c_hourly["pickups"].sum())
        total_returns = int(c_hourly["returns"].sum())

        cluster_stats.append({
            "cluster_id": cid,
            "name": cluster_names[cid] if cid < len(cluster_names) else f"片区 {cid}",
            "station_count": len(c_stations),
            "total_pickups": total_pickups,
            "total_returns": total_returns,
            "center_lat": cluster_centers[cid]["center_lat"],
            "center_lng": cluster_centers[cid]["center_lng"],
            "stations": [s["station_name"] for s in c_stations],
        })
        print(f"\n[{cluster_names[cid]} 统计]")
        print(f"  - 站点数量: {len(c_stations)}")
        print(f"  - 历史总借车量: {total_pickups:,}")
        print(f"  - 历史总还车量: {total_returns:,}")
        print(f"  - 中心坐标: ({cluster_centers[cid]['center_lat']}, {cluster_centers[cid]['center_lng']})")

    # 7. 为封闭行程数据关联片区信息
    trips_df = pd.read_parquet(PROCESSED_DATA_DIR / "trips_closed.parquet")
    trips_df["start_cluster"] = trips_df["start_station_id"].map(station_cluster_map)
    trips_df["end_cluster"] = trips_df["end_station_id"].map(station_cluster_map)
    trips_df = trips_df.dropna(subset=["start_cluster", "end_cluster"]).reset_index(drop=True)
    trips_df["start_cluster"] = trips_df["start_cluster"].astype(int)
    trips_df["end_cluster"] = trips_df["end_cluster"].astype(int)
    trips_clustered_path = PROCESSED_DATA_DIR / "trips_clustered.parquet"
    trips_df.to_parquet(trips_clustered_path, index=False)
    print(f"\n[保存成功] 带片区标签的行程记录已写入 {trips_clustered_path.name}")

    # 8. 保存聚类模型与产出 JSON
    model_output = {
        "kmeans": kmeans,
        "ref_lat": REF_LAT,
        "ref_lng": REF_LNG,
        "km_per_lat": KM_PER_LAT,
        "km_per_lng": KM_PER_LNG,
    }
    model_path = MODELS_DIR / "kmeans_model.joblib"
    joblib.dump(model_output, model_path)
    print(f"[保存成功] K-means 模型已持久化到 {model_path.name}")

    # 保存前端与接口直接使用的 JSON 汇总
    clusters_json_data = {
        "metrics": {
            "n_clusters": N_CLUSTERS,
            "silhouette_score": round(sil_score, 4),
            "davies_bouldin_score": round(db_score, 4),
            "inertia": round(inertia, 2),
        },
        "cluster_centers": cluster_centers,
        "cluster_stats": cluster_stats,
        "stations": stations,
    }
    output_json_path = PROCESSED_DATA_DIR / "station_clusters.json"
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(clusters_json_data, f, ensure_ascii=False, indent=2)
    print(f"[保存成功] 聚类展示数据已写入 {output_json_path.name}")


if __name__ == "__main__":
    run_clustering()
