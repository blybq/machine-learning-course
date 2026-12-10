"""
数据预处理模块：
1. 下载 Citi Bike 官方历史骑行数据（Jersey City 2024年6-8月）
2. 分块读取数据，统计站点活跃度并筛选 Top 30 核心站点
3. 构建封闭区域骑行数据集（起点与终点均在选定站点内）
4. 聚合生成小时级借车需求与归还记录
"""
import io
import json
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
import pandas as pd
import numpy as np
import requests

try:
    from config import (
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        DATA_URLS,
        TOP_N_STATIONS,
    )
except ImportError:
    from backend.config import (
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        DATA_URLS,
        TOP_N_STATIONS,
    )


def download_raw_data():
    """下载缺失的原始骑行数据压缩包"""
    downloaded_files = []
    for url in DATA_URLS:
        filename = url.split("/")[-1]
        dest_path = RAW_DATA_DIR / filename
        if not dest_path.exists():
            print(f"[下载数据] 正在下载 {url} -> {dest_path.name}...")
            try:
                with requests.get(url, stream=True, timeout=30) as resp:
                    resp.raise_for_status()
                    with open(dest_path, "wb") as f:
                        for chunk in resp.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                f.write(chunk)
                print(f"[下载完成] {dest_path.name} ({dest_path.stat().st_size / 1024 / 1024:.2f} MB)")
            except requests.RequestException as e:
                if dest_path.exists():
                    dest_path.unlink()
                raise RuntimeError(
                    f"下载 {filename} 失败（{e}）。\n"
                    f"若因国内网络无法直连 s3.amazonaws.com，请手动获取以下 3 个文件并放入 {RAW_DATA_DIR} 目录后重试：\n"
                    f"  - JC-202406-citibike-tripdata.csv.zip\n"
                    f"  - JC-202407-citibike-tripdata.csv.zip\n"
                    f"  - JC-202408-citibike-tripdata.csv.zip"
                ) from e
        else:
            print(f"[缓存命中] 已存在 {dest_path.name}")
        downloaded_files.append(dest_path)
    return downloaded_files


def get_csv_filename_from_zip(zip_path: Path) -> str:
    """获取 zip 包中真实 CSV 文件名（跳过 macOS 隐藏文件）"""
    with zipfile.ZipFile(zip_path, "r") as z:
        for name in z.namelist():
            if name.endswith(".csv") and not name.startswith("__MACOSX"):
                return name
    raise FileNotFoundError(f"未在 {zip_path.name} 中找到有效的 CSV 文件")


def select_top_stations(zip_files):
    """
    第一轮遍历：分块统计所有站点的使用频次与地理坐标，
    选出使用频率最高的前 TOP_N_STATIONS 个站点。
    """
    print("\n[统计站点] 正在扫描历史数据以筛选核心站点...")
    station_counts = Counter()
    station_names = {}
    station_lats = {}
    station_lngs = {}

    for zpath in zip_files:
        csv_name = get_csv_filename_from_zip(zpath)
        with zipfile.ZipFile(zpath, "r") as z:
            with z.open(csv_name) as f:
                # 分块读取，降低内存占用：chunksize 使 read_csv 返回可迭代对象而非一次性读入全表；
                # dtype=str 统一按字符串读取，防止站点编号因含字母/纯数字混杂触发类型推断警告
                chunks = pd.read_csv(
                    f,
                    chunksize=50000,
                    usecols=[
                        "start_station_id", "start_station_name", "start_lat", "start_lng",
                        "end_station_id", "end_station_name", "end_lat", "end_lng",
                    ],
                    dtype=str,
                )
                for chunk in chunks:
                    chunk = chunk.dropna()
                    for _, row in chunk.iterrows():
                        sid = str(row["start_station_id"]).strip()
                        eid = str(row["end_station_id"]).strip()
                        if sid:
                            station_counts[sid] += 1
                            if sid not in station_names:
                                station_names[sid] = row["start_station_name"]
                                station_lats[sid] = float(row["start_lat"])
                                station_lngs[sid] = float(row["start_lng"])
                        if eid:
                            station_counts[eid] += 1
                            if eid not in station_names:
                                station_names[eid] = row["end_station_name"]
                                station_lats[eid] = float(row["end_lat"])
                                station_lngs[eid] = float(row["end_lng"])

    top_sids = [sid for sid, _ in station_counts.most_common(TOP_N_STATIONS)]
    print(f"[站点筛选] 从 {len(station_counts)} 个站点中选出 Top {len(top_sids)} 活跃站点")

    stations = []
    for sid in top_sids:
        stations.append({
            "station_id": sid,
            "station_name": station_names.get(sid, sid),
            "lat": station_lats[sid],
            "lng": station_lngs[sid],
            "total_count": station_counts[sid],
        })

    # 保存站点信息供聚类与可视化使用
    stations_path = PROCESSED_DATA_DIR / "stations.json"
    with open(stations_path, "w", encoding="utf-8") as f:
        json.dump(stations, f, ensure_ascii=False, indent=2)
    print(f"[保存成功] 站点元数据已写入 {stations_path.name}")
    return set(top_sids), stations


def build_closed_trips_and_hourly(zip_files, top_station_ids):
    """
    第二轮遍历：过滤出起终点均属于选定站点的骑行记录，
    构建封闭网络行程数据集，并按小时聚合成借还车序列。
    """
    print("\n[数据清洗] 正在提取封闭网络骑行记录并按小时聚合...")
    clean_trips = []

    for zpath in zip_files:
        csv_name = get_csv_filename_from_zip(zpath)
        with zipfile.ZipFile(zpath, "r") as z:
            with z.open(csv_name) as f:
                chunks = pd.read_csv(
                    f,
                    chunksize=50000,
                    usecols=[
                        "ride_id", "started_at", "ended_at",
                        "start_station_id", "end_station_id",
                    ],
                    dtype=str,
                )
                for chunk in chunks:
                    chunk = chunk.dropna()
                    # 封闭区域过滤：起终点均在所选站点内
                    mask = (
                        chunk["start_station_id"].isin(top_station_ids) &
                        chunk["end_station_id"].isin(top_station_ids)
                    )
                    selected = chunk[mask].copy()
                    if len(selected) > 0:
                        clean_trips.append(selected)

    trips_df = pd.concat(clean_trips, ignore_index=True)
    print(f"[清洗完成] 封闭区域总骑行记录条数: {len(trips_df)}")

    # 时间格式转换与合法性检查
    trips_df["started_at"] = pd.to_datetime(trips_df["started_at"])
    trips_df["ended_at"] = pd.to_datetime(trips_df["ended_at"])
    trips_df["duration_minutes"] = (trips_df["ended_at"] - trips_df["started_at"]).dt.total_seconds() / 60.0

    # 剔除无效时长（< 1分钟视为误操作，> 24小时视为未归还异常）
    valid_mask = (trips_df["duration_minutes"] >= 1) & (trips_df["duration_minutes"] <= 1440)
    trips_df = trips_df[valid_mask].sort_values("started_at").reset_index(drop=True)
    print(f"[有效行程] 剔除异常时长后保留记录: {len(trips_df)} 条")

    # 保存清洗后的完整行程
    trips_path = PROCESSED_DATA_DIR / "trips_closed.parquet"
    trips_df.to_parquet(trips_path, index=False)
    print(f"[保存成功] 封闭骑行数据已写入 {trips_path.name}")

    # 生成连续小时时间序列（2024-06-01 至 2024-08-31）
    start_hour = trips_df["started_at"].min().floor("h")
    end_hour = trips_df["ended_at"].max().ceil("h")
    all_hours = pd.date_range(start=start_hour, end=end_hour, freq="1h")

    # 按小时与起点统计借车量 (pickups)
    trips_df["start_hour"] = trips_df["started_at"].dt.floor("h")
    pickups = (
        trips_df.groupby(["start_hour", "start_station_id"])
        .size()
        .reset_index(name="pickups")
        .rename(columns={"start_hour": "timestamp", "start_station_id": "station_id"})
    )

    # 按小时与终点统计归还量 (returns)
    trips_df["end_hour"] = trips_df["ended_at"].dt.floor("h")
    returns = (
        trips_df.groupby(["end_hour", "end_station_id"])
        .size()
        .reset_index(name="returns")
        .rename(columns={"end_hour": "timestamp", "end_station_id": "station_id"})
    )

    # 构建完整的 (timestamp, station_id) 笛卡尔积（类似两表交叉连接），
    # 保证即使某小时某站点借还量为 0，也会保留一行记录并填充 0，从而形成连续时间序列
    station_list = sorted(list(top_station_ids))
    grid = pd.MultiIndex.from_product(
        [all_hours, station_list],
        names=["timestamp", "station_id"]
    ).to_frame().reset_index(drop=True)

    # 左连接 (LEFT JOIN) 合并借车与还车统计，未匹配到的空小时填 0
    grid = grid.merge(pickups, on=["timestamp", "station_id"], how="left")
    grid = grid.merge(returns, on=["timestamp", "station_id"], how="left")
    grid["pickups"] = grid["pickups"].fillna(0).astype(int)
    grid["returns"] = grid["returns"].fillna(0).astype(int)

    hourly_path = PROCESSED_DATA_DIR / "hourly_station_demand.csv"
    grid.to_csv(hourly_path, index=False)
    print(f"[保存成功] 小时级借还数据已写入 {hourly_path.name} (共 {len(grid)} 行)")

    return trips_df, grid


def main():
    print("=" * 60)
    print("开始执行 Citi Bike 历史骑行数据准备流程...")
    print("=" * 60)
    zip_files = download_raw_data()
    top_station_ids, stations = select_top_stations(zip_files)
    build_closed_trips_and_hourly(zip_files, top_station_ids)
    print("\n[数据准备全部完成]")


if __name__ == "__main__":
    main()
