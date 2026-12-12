# 04. FastAPI 后端与 Vue 3 前端详解

本篇覆盖：[app.py](file:///home/blybq/code-project/machine-learning-course/backend/app.py)、[vite.config.js](file:///home/blybq/code-project/machine-learning-course/frontend/vite.config.js)、[api.js](file:///home/blybq/code-project/machine-learning-course/frontend/src/api.js)、[App.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/App.vue)。

---

## 一、FastAPI 后端：[app.py](file:///home/blybq/code-project/machine-learning-course/backend/app.py)

### 宏观设计原则
没有用 Controller / Service / Repository 分层，也没有接数据库。整个 `app.py` 只有不到 190 行，核心就是：**定义路由 → 读取离线生成好的 JSON 缓存（或调用 `predict_demand` 做单点推理）→ 直接返回 Python 字典（FastAPI 自动转成 JSON）**。

### 微观代码与 API 细节

#### 1. 跨域中间件 `CORSMiddleware`（第 33~39 行）
浏览器有一个安全限制（同源策略）：如果前端跑在 `localhost:5173`，直接向 `localhost:8000` 发请求会被浏览器拦截。加上 `CORSMiddleware` 并设置 `allow_origins=["*"]` 后，后端会在响应头里带上允许跨域的标记，开发调试就不会报错。

#### 2. 静态文件托管（第 41~43 行 & 第 58~67 行）
```python
frontend_dist = BACKEND_DIR.parent / "frontend" / "dist"
if (frontend_dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")
```
- **作用**：当我们在前端执行完 `npm run build` 后，Vue 会被打包成纯静态文件放在 `frontend/dist/`。
- FastAPI 通过 `app.mount("/assets", StaticFiles(...))` 把 JS/CSS 静态资源挂出来，并在 `@app.get("/")` 返回 `FileResponse(index_file)`。
- 这样在演示时，**只启动 uvicorn 一个进程**，访问 `http://localhost:8000` 就能同时看到前端页面和调用后端接口，非常省心。

#### 3. GET 查询参数 `Query(...)`：`/api/forecast`（第 103~145 行）
```python
@app.get("/api/forecast")
def get_forecast(
    date: Optional[str] = Query(None, description="查询日期，格式 YYYY-MM-DD"),
    cluster_id: int = Query(-1, description="片区编号：-1表示全片区汇总，0/1/2表示具体片区"),
):
```
- 当浏览器请求 `/api/forecast?date=2024-08-15&cluster_id=0` 时，FastAPI 会自动把 URL 问号后面的参数提取出来，校验类型（`cluster_id` 自动转成 `int`），填进函数形参 `date` 和 `cluster_id`。
- 内部逻辑：如果 `cluster_id >= 0`，就过滤出单个片区那 24 个小时；如果 `cluster_id == -1`（全片区汇总），就用一个 `hour_map` 字典把 3 个片区同一小时的 `actual` 和 `predicted` 累加起来。

#### 4. POST 请求体校验 `BaseModel`：`/api/forecast/predict`（第 159~184 行）
```python
class PredictRequest(BaseModel):
    cluster_id: int = Field(0, description="片区编号 (0, 1, 2)")
    hour: int = Field(8, description="小时 (0-23)")
    ...
```
- `BaseModel` 来自 `pydantic` 库，是 FastAPI 用来定义 POST JSON 请求体结构的标准方式。
- 前端发来 JSON 时，FastAPI 自动检查字段是否齐全、类型是否正确（比如把字符串 `"8"` 转成 `int` 8），错误则自动返回 422 提示。
- `req.model_dump()` 把 Pydantic 对象转成普通 Python 字典，直接传给 [forecasting.py](file:///home/blybq/code-project/machine-learning-course/backend/forecasting.py) 里的 `predict_demand()`，保证线上推理和离线训练使用完全相同的特征顺序。

这里的 `PredictRequest` 是**请求数据模型**，不是随机森林、DQN 那种通过数据训练出来的机器学习模型。`BaseModel` 根据类型注解和 `Field` 声明字段、默认值与校验规则；FastAPI 收到请求后创建一个 `PredictRequest` 实例，随后再把它转换成字典交给真正的随机森林模型推理。

---

## 二、前后端通信桥梁：[vite.config.js](file:///home/blybq/code-project/machine-learning-course/frontend/vite.config.js) 与 [api.js](file:///home/blybq/code-project/machine-learning-course/frontend/src/api.js)

### 1. Vite 开发代理（`vite.config.js` 第 9~14 行）
```javascript
proxy: {
  '/api': {
    target: 'http://127.0.0.1:8000',
    changeOrigin: true,
  },
}
```
- 开发模式下运行 `npm run dev`，前端跑在 `5173` 端口。只要请求路径以 `/api` 开头，Vite 开发服务器会自动帮我们转发给 `8000` 端口的 FastAPI。
- 正因为有这个代理，[api.js](file:///home/blybq/code-project/machine-learning-course/frontend/src/api.js) 里的 `BASE_URL` 才可以设为空字符串 `''`，写成 `fetch('/api/overview')`——这样**无论是开发模式（5173）还是打包后由 FastAPI 托管（8000），同一份前端代码都无需修改 URL**。

### 2. 原生 `fetch` 封装（[api.js](file:///home/blybq/code-project/machine-learning-course/frontend/src/api.js)）
没有引入 `axios` 等额外库，直接用浏览器内置的 `fetch`：
- `GET` 请求使用 `new URLSearchParams()` 安全拼接查询参数（如 `?date=2024-08-15&cluster_id=-1`）。
- `POST` 请求通过 `headers: { 'Content-Type': 'application/json' }` 和 `JSON.stringify(payload)` 发送 JSON 给 `/api/forecast/predict`。

---

## 三、Vue 3 + ECharts 前端界面结构

为了避免把 1,300 多行代码全塞在 `App.vue` 里，前端采用**“壳组件 + 三个独立业务面板组件 + 公共样式”**的极简模块化结构：
- [style.css](file:///home/blybq/code-project/machine-learning-course/frontend/src/style.css)：全局公共卡片、栅格（`.grid-2col` / `.grid-3col`）与图表容器（`.chart-box`）样式。
- [App.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/App.vue)（~226 行）：只负责顶部 Header、四项总览卡片、Tab 切换按钮，以及用 `v-show` 挂载下面三个子组件。
- [ClusterPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/ClusterPanel.vue)：页面一（K-means 站点散点图 + 3 个片区统计 + 聚类指标），自己请求 `fetchClusters()` 并管理 `clusterChartInstance`。
- [ForecastPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/ForecastPanel.vue)：页面二（日期/片区筛选 + 预测折线图 + 特征重要性柱状图 + 在线推理表单）。
- [DispatchPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/DispatchPanel.vue)：页面三（24 小时逐时播放器 + 实时库存进度条 + 演化折线图 + 对比评测表）。

一个标准的 Vue 单文件组件（`.vue`）固定分成三块：
1. **`<template>`**：HTML 页面骨架和绑定语法（`{{ 变量 }}`、`v-if`、`v-for`、`v-show`、`@click`）。
2. **`<script setup>`**：Vue 3 组合式 API（Composition API）逻辑代码。
3. **`<style scoped>`**：仅对当前组件生效的 CSS 样式。

### 微观细节 1：为什么标签页切换用 `v-show`，子组件还要监听 `props.active`？
在 `App.vue` 里挂载三个子组件时，我们使用了 `v-show="currentTab === '...'"` 而不是 `v-if`：
- `v-if` 在切换标签页时会把子组件彻底销毁、切回来再重建，导致重新发请求、重新初始化 ECharts 实例，甚至丢失播放进度。
- `v-show` 只是切换 CSS 的 `display: none`，三个面板组件和 ECharts 实例一直保留在内存里，切换极其流畅。
- **配合 `defineProps` + `watch` 自适应尺寸**：隐藏状态下 ECharts 容器宽度为 `0`。因此每个子组件接收 `active` 属性（`const props = defineProps({ active: Boolean })`），一旦监听到 `props.active` 变为 `true`，就在 DOM 恢复可见后的下一帧（`await nextTick()`）调用 `chartInstance?.resize()` 重新撑满容器宽度。

### 微观细节 2：Vue 3 响应式核心 API 速览
- **`ref(...)`**：定义响应式状态变量。在 JS 里读写它必须加 `.value`（如 `currentTab.value = 'forecast'`），但在 `<template>` 里 Vue 会自动解包，直接写 `currentTab` 即可。
- **`computed(...)`**（`DispatchPanel.vue` 中）：计算属性。`currentStepData` 依赖 `playbackHour`（当前滑动条所在小时 `0~23`），只要拖动滑块或定时器让 `playbackHour.value += 1`，`currentStepData` 就会自动重新算出对应那一小时的数据，页面上的库存进度条、DQN 动作文字和累计奖励会瞬间同步更新。
- **`onMounted(...)` / `onUnmounted(...)`**：组件生命周期钩子。每个面板组件在各自 `onMounted` 时请求自己需要的接口数据并画图；组件卸载（`onUnmounted`）时清理定时器 `clearInterval(playTimer)`、移除 `resize` 监听并 `.dispose()` 销毁 ECharts 实例，防止内存泄漏。

### 微观细节 3：ECharts 图表绑定机制与四张图绘制主线

1. **`clusterChartRef` 和 `clusterChartInstance` 是如何关联的？（空画框 vs 画家）**
   - 模板里的 `<div ref="clusterChartRef" class="chart-box"></div>` 在挂载后会被 Vue 绑定到 `clusterChartRef.value`，它只是一个**空的 DOM 画框**（在 `style.css` 中固定了 `height: 380px`）。
   - 执行 `clusterChartInstance = echarts.init(clusterChartRef.value)` 时，ECharts 会在该 `<div>` 内部自动插入 `<canvas>` 并把控制权交给 `clusterChartInstance`（**画家对象**）。
   - 因此模板无需显式出现 `clusterChartInstance`；后续所有 `setOption()`、`resize()`、`dispose()` 都是直接操作这块 `<canvas>`。

2. **聚类散点图鼠标悬停（`tooltip`）是如何关联到具体站点的？（`ClusterPanel.vue`）**
   - 构建 `series` 时，每个站点被打包成 **4 元组** `[lng, lat, station_name, total_count]`：ECharts 用前两项画点，同时把整个数组存作该点的随身数据（`symbolSize` 也直接取 `data[3]` 计算热度圆点大小）。
   - 鼠标移到某个点上时，ECharts 自动命中该点并回调 `tooltip.formatter(params)`，传入 `params.seriesName`（所属片区 / `'聚类中心'`）和 `params.data`（当初塞进去的那组数组），拼接 HTML 字符串显示站名、骑行量与经纬度，无需手写 `onmouseover`。

3. **三个子面板 4 张图的绘制流程速览**

   | 所属面板 | 图表函数 | ① 数据来源 | ② 前端加工 | ③ ECharts 核心配置 |
   | :--- | :--- | :--- | :--- | :--- |
   | `ClusterPanel` | `renderClusterChart` | `GET /api/clusters` (`stationsData`, `clusterCenters`) | 按片区拆 3 组，转 `[lng, lat, name, count]` | X/Y 数值轴 (`scale: true`)；3 条站点 `scatter` + 1 条红色大头针中心 `scatter` |
   | `ForecastPanel` | `renderForecastChart` | `GET /api/forecast` (`forecastChartData`)；改筛选会重请求 | `.map()` 拆出 `hours`、`actuals`、`predicts` | X 轴 24 小时类目轴；2 条 `line`（蓝实线面积 + 橙虚线） |
   | `ForecastPanel` | `renderImportanceChart` | `GET /api/forecast` (`featureImportances`) | `[...arr].reverse()` 反转后转百分比 | X 轴数值轴、Y 轴特征名类目轴（横向）；1 条 `bar` |
   | `DispatchPanel` | `renderTrajectoryChart` | `GET /api/dispatch` (`dispatchTrajectory.steps`) | 抽取 24 小时标签与 3 条 `inventories[cid]` | X 轴 24 小时类目轴；3 条 `line`（蓝/绿/橙对应 3 个片区） |

### 微观细节 4：DQN 24 小时播放器与库存进度条联动（`DispatchPanel.vue`）
播放器的核心其实非常简单，不需要 WebSocket，也不需要后端实时推流：
1. 后端在离线评估时已经把 `2024-08-15` 一整天 24 个小时的每步结果存在 `dispatch_trajectory.json` 里。
2. 点击“▶️ 连续播放”时，`togglePlay()` 启动一个浏览器定时器 `setInterval(..., 1500)`，每隔 1.5 秒把 `playbackHour.value` 加 1（到 23 后回到 0）。
3. 拖动 `<input type="range" v-model.number="playbackHour">` 也会直接改写 `playbackHour`。
4. Vue 的响应式系统会自动驱动所有绑定了 `currentStepData` 的卡片刷新。
5. **库存进度条动态宽度绑定 `:style`**：
   ```html
   :style="{ width: `${Math.min(100, ((currentStepData?.inventories?.[cid] ?? 0) / 60) * 100)}%` }"
   ```
   将当前片区库存除以参考上限 `60` 换算成百分比并用 `Math.min(100, ...)` 封顶防溢出；配合 CSS 的 `transition: width 0.3s ease`，切换小时时进度条会平滑伸缩。

---

## 四、前端核心业务数据结构与图表映射全览

不熟悉前端时，最容易迷糊的是：**“后端返回的一大坨 JSON，在前端变量里存成什么样？最后又是怎么喂进 ECharts 画成图、写进卡片里的？”**  
下面按组件逐一拆解前端核心业务变量的数据结构（附真实样本值）：

### 1. 顶层概览：[App.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/App.vue)
- **`overview`**（来自 `GET /api/overview`）：用于渲染页面最上方的 4 个总览指标卡。
  ```json
  {
    "summary": {
      "total_stations": 30,
      "n_clusters": 3,
      "silhouette_score": 0.4314,
      "forecast_mae": 4.965,
      "forecast_r2": 0.7714,
      "dqn_fulfillment_rate": 89.21,
      "baseline_fulfillment_rate": 88.36,
      "total_test_trips_fulfilled": 35739
    }
  }
  ```

### 2. 页面一（K-means 聚类）：[ClusterPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/ClusterPanel.vue)
页面加载时通过 `fetchClusters()` 拿到 `station_clusters.json`，拆分存进 4 个响应式变量：

1. **`clusterMetrics`**（右下方聚类评价卡片）：
   ```json
   { "n_clusters": 3, "silhouette_score": 0.4314, "davies_bouldin_score": 0.7406, "inertia": 16.75 }
   ```
2. **`clusterStats`**（右侧 3 张片区统计卡片，长度 3 的数组）：
   ```json
   [
     {
       "cluster_id": 0,
       "name": "片区 0 (霍博肯及北部沿河枢纽)",
       "station_count": 9,
       "total_pickups": 44009,
       "total_returns": 44334,
       "stations": ["Hoboken Terminal - River St & Hudson Pl", "..."]
     }
   ]
   ```
3. **`stationsData`**（长度 30 的站点数组）与 **`clusterCenters`**（长度 3 的中心数组）：
   - 每个站点元素结构：`{ "station_id": "HB102", "station_name": "...", "lat": 40.73619, "lng": -74.02902, "total_count": 32250, "cluster_id": 0 }`。
   - **怎么映射成 ECharts 散点图（`renderClusterChart`）？**  
     ECharts 散点图默认只用前两个数当 $(x, y)$ 坐标，但我们在悬停提示框（`tooltip`）和圆点大小（`symbolSize`）里还需要站点名和总骑行量，因此把每个站点打包成 **4 元组**：
     `[s.lng, s.lat, s.station_name, s.total_count]`
     - `data[0]` / `data[1]`：经度 / 纬度（画点的位置）；
     - `data[2]`：站名（鼠标悬停时在 `tooltip.formatter` 里读取显示）；
     - `data[3]`：历史骑行总次数（用来按 $\sqrt{\text{count}}/8$ 动态计算圆点半径）。
   - 3 个聚类中心点同理打包成 `[c.center_lng, c.center_lat, "片区 0 中心"]`，作为第 4 条 `symbol: 'pin'`（红色大头针）系列叠在图上。

### 3. 页面二（随机森林预测）：[ForecastPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/ForecastPanel.vue)
通过 `fetchForecast(selectedDate, selectedCluster)` 请求后端筛选后的数据：

1. **`forecastChartData`**（长度 24 的数组，驱动左侧 24 小时折线图）：
   ```json
   [
     { "hour": 0, "actual": 1, "predicted": 1.9 },
     { "hour": 8, "actual": 24, "predicted": 32.3 }
   ]
   ```
   - **怎么映射成 ECharts 折线图（`renderForecastChart`）？**  
     用 `.map()` 拆出 3 条等长数组：X 轴类目 `hours = ["00:00", ..., "23:00"]`，蓝线 `actuals`（带半透明面积填充），橙色虚线 `predicts`。
2. **`featureImportances`**（长度 11 的降序数组，驱动右侧横向柱状图）：
   ```json
   [
     { "feature": "lag_168h", "importance": 0.5261 },
     { "feature": "lag_1h", "importance": 0.2892 }
   ]
   ```
   - **怎么映射成 ECharts 横向柱状图（`renderImportanceChart`）？**  
     因为 ECharts 的 `yAxis` 类目轴是从下往上排的，代码里先做 `[...featureImportances.value].reverse()` 反转数组，再把 `importance * 100` 转成百分比数值，这样贡献最高的 `lag_168h (52.61%)` 就会稳稳排在柱状图最顶端。
3. **`predictForm`**（在线单步推理表单对象）：
   - 必须完整包含后端随机森林所需的全部 11 个特征键（`cluster_id`, `hour`, `dayofweek`, `is_weekend`, `month`, `lag_1h`, `lag_2h`, `lag_3h`, `lag_24h`, `lag_168h`, `rolling_mean_3h`）。界面上重点展示最直观的 5 个输入框，其余字段保留典型默认值一起提交给 `POST /api/forecast/predict`。

### 4. 页面三（DQN 动态调度）：[DispatchPanel.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/components/DispatchPanel.vue)
页面加载时通过 `fetchDispatch()` 一次性拿到两个核心对象：

1. **`dispatchTrajectory`**（`dispatch_trajectory.json` 完整回放轨迹）：
   - `steps` 是长度为 `24`（`hour: 0 ~ 23`）的数组。其中每一个元素就是**某一小时的完整仿真快照**：
     ```json
     {
       "hour": 8,
       "inventories": [34, 39, 36],
       "predicted_demands": [32.3, 18.5, 11.2],
       "actual_demands": [24, 15, 9],
       "action": 1,
       "action_desc": "片区 0 ➔ 片区 1 (5 辆)",
       "dispatched": 5,
       "dispatch_cost": 2.5,
       "fulfilled": [24, 15, 9],
       "lost": [0, 0, 0],
       "step_reward": 45.5,
       "cumulative_reward": 210.5,
       "cumulative_fulfilled": 250,
       "cumulative_lost": 12,
       "cumulative_fulfillment_rate": 95.42,
       "in_transit": 11,
       "total_fleet": 120
     }
     ```
   - **`currentStepData`**（计算属性 `computed`）：它本质上就是 `dispatchTrajectory.steps[playbackHour]`！只要播放滑块改变 `playbackHour`，这张当前小时快照里的 `action_desc`、`inventories` 进度条、`in_transit` 在途车辆和右侧 4 个累计指标就会同时联动刷新。
   - **怎么映射成 24 小时库存演化折线图（`renderTrajectoryChart`）？**  
     分别提取 `steps.map(s => s.inventories[0])`、`steps.map(s => s.inventories[1])`、`steps.map(s => s.inventories[2])` 构成蓝/绿/橙三条库存曲线。
2. **`dispatchMetrics`**（底部 32 天测试集对比表格）：
   - 包含 `baseline`（无调度基线）、`dqn`（DQN 调度）和 `improvement`（差值提升，如 `reduced_lost_orders: 367`、`fulfillment_rate_gain: 0.85`）。

---

## 五、后续阅读与追问建议

如果你在精读某一段代码时发现还有卡壳的地方（例如某一行 pandas 链式写法、某个 ECharts 配置项、或者 DQN 某处状态转移细节），随时告诉我具体文件名和行号，我可以继续针对性补充到对应的 `docs/` 文档中。
