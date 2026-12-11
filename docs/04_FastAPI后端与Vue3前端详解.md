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

## 三、Vue 3 + ECharts 前端界面：[App.vue](file:///home/blybq/code-project/machine-learning-course/frontend/src/App.vue)

一个标准的 Vue 单文件组件（`.vue`）固定分成三块：
1. **`<template>`**：HTML 页面骨架和绑定语法（`{{ 变量 }}`、`v-if`、`v-for`、`v-show`、`@click`）。
2. **`<script setup>`**：Vue 3 组合式 API（Composition API）逻辑代码。
3. **`<style scoped>`**：仅对当前组件生效的 CSS 样式。

### 微观细节 1：为什么标签页切换用 `v-show` 而不是 `v-if`？
在 `<template>` 的三个页面 `<section v-show="currentTab === '...'">` 中，我们故意使用了 `v-show`：
- `v-if` 在切换标签页时会把 DOM 彻底销毁、切回来再重建，导致 ECharts 实例丢失、需要反复重新初始化。
- `v-show` 只是切换 CSS 的 `display: none`，DOM 和 ECharts 图表实例一直保留在内存里，切换极其流畅。
- 唯一要注意的是：隐藏状态下 ECharts 容器宽度为 0，所以需要用 `watch(currentTab, async () => { await nextTick(); handleWindowResize() })` 在标签切换完成、DOM 恢复可见后的下一帧（`nextTick`），通知所有图表 `.resize()` 重新自适应宽度。

### 微观细节 2：Vue 3 响应式核心 API 速览
- **`ref(...)`**：定义响应式状态变量。在 JS 里读写它必须加 `.value`（如 `currentTab.value = 'forecast'`），但在 `<template>` 里 Vue 会自动解包，直接写 `currentTab` 即可。
- **`computed(...)`**（第 421 行）：计算属性。`currentStepData` 依赖 `playbackHour`（当前滑动条所在小时 `0~23`），只要拖动滑块或定时器让 `playbackHour.value += 1`，`currentStepData` 就会自动重新算出对应那一小时的数据，页面上的库存进度条、DQN 动作文字和累计奖励会瞬间同步更新。
- **`onMounted(...)` / `onUnmounted(...)`**：组件生命周期钩子。页面一打开（`onMounted`）就并发/依次调用 `fetchOverview`、`fetchClusters`、`fetchForecast`、`fetchDispatch` 拿数据并画图；页面关闭（`onUnmounted`）时清理定时器 `clearInterval(playTimer)` 和销毁 ECharts 实例，防止内存泄漏。

### 微观细节 3：ECharts 绘图套路（以聚类散点图与预测折线图为例）
项目里所有 ECharts 图表都遵循同一个简洁的三步套路：
1. **在模板里留一个有明确高度的 `<div>`**：如 `<div ref="clusterChartRef" class="chart-box"></div>`（注意 `.chart-box` 必须有固定高度 `height: 380px`，否则画布高度为 0 看不到图）。
2. **初始化实例**：`clusterChartInstance = echarts.init(clusterChartRef.value)`。
3. **传入 `option` 配置对象**：`clusterChartInstance.setOption(option)`。
   - `tooltip`：鼠标悬停时的提示框（`renderClusterChart` 里自定义了 `formatter` 函数，显示站点名、历史骑行量和经纬度）。
   - `legend`：图例（如 `片区 0`、`片区 1`、`片区 2`、`聚类中心`）。
   - `xAxis` / `yAxis`：坐标轴类型（散点图用数值轴 `scale: true` 自适应经纬度范围；折线图用类目轴 `type: 'category'` 放 `00:00 ~ 23:00`）。
   - `series`：真正的数据系列（`type: 'scatter'` 散点、`type: 'line'` 折线、`type: 'bar'` 柱状图）。

### 微观细节 4：DQN 24 小时播放器是如何动起来的？（第 611~638 行）
播放器的核心其实非常简单，不需要 WebSocket，也不需要后端实时推流：
1. 后端在离线评估时已经把 `2024-08-15` 一整天 24 个小时的每步结果存在 `dispatch_trajectory.json` 里。
2. 点击“▶️ 连续播放”时，前端 `togglePlay()` 启动一个浏览器定时器 `setInterval(..., 1500)`，每隔 1.5 秒把 `playbackHour.value` 加 1（到 23 后回到 0）。
3. 拖动 `<input type="range" v-model.number="playbackHour">` 也会直接改写 `playbackHour`。
4. Vue 的响应式系统会自动驱动所有绑定了 `currentStepData` 的卡片刷新。

---

## 四、后续阅读与追问建议

如果你在精读某一段代码时发现还有卡壳的地方（例如某一行 pandas 链式写法、某个 ECharts 配置项、或者 DQN 某处状态转移细节），随时告诉我具体文件名和行号，我可以继续针对性补充到对应的 `docs/` 文档中。
