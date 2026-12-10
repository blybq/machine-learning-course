<template>
  <div class="app-container">
    <!-- 顶部导航栏 -->
    <header class="header">
      <div class="header-left">
        <span class="logo-icon">🚲</span>
        <div>
          <h1 class="title">BikeFlow 共享单车供需预测与动态调度系统</h1>
          <p class="subtitle">机器学习实践结课项目 | K-means 聚类 ➔ 随机森林需求预测 ➔ DQN 强化学习调度</p>
        </div>
      </div>
      <div class="header-right">
        <span class="status-badge">● 系统在线 (FastAPI)</span>
        <span class="dataset-badge">真实数据: Citi Bike 2024</span>
      </div>
    </header>

    <!-- 顶部概览指标栏 -->
    <section class="overview-bar" v-if="overview">
      <div class="stat-card">
        <div class="stat-label">运营核心站点</div>
        <div class="stat-value">{{ overview.summary.total_stations }} <span class="unit">个</span></div>
        <div class="stat-sub">Top 30 封闭路网</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">聚类轮廓系数 (K=3)</div>
        <div class="stat-value highlight">{{ overview.summary.silhouette_score }}</div>
        <div class="stat-sub">K-means 无监督分区</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">需求预测 MAE</div>
        <div class="stat-value">{{ overview.summary.forecast_mae }} <span class="unit">辆/时</span></div>
        <div class="stat-sub">R² 拟合优度: {{ overview.summary.forecast_r2 }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">DQN 需求满足率</div>
        <div class="stat-value success">{{ overview.summary.dqn_fulfillment_rate }}%</div>
        <div class="stat-sub">基线: {{ overview.summary.baseline_fulfillment_rate }}% (+{{ (overview.summary.dqn_fulfillment_rate - overview.summary.baseline_fulfillment_rate).toFixed(2) }}%)</div>
      </div>
    </section>

    <!-- 导航标签切换 -->
    <nav class="tab-nav">
      <button
        :class="['tab-btn', { active: currentTab === 'clusters' }]"
        @click="currentTab = 'clusters'"
      >
        🏢 运营片区划分 (K-means)
      </button>
      <button
        :class="['tab-btn', { active: currentTab === 'forecast' }]"
        @click="currentTab = 'forecast'"
      >
        📈 借车需求预测 (Random Forest)
      </button>
      <button
        :class="['tab-btn', { active: currentTab === 'dispatch' }]"
        @click="currentTab = 'dispatch'"
      >
        🤖 DQN 智能动态调度 (Deep Q-Network)
      </button>
    </nav>

    <!-- 主展示区域 -->
    <main class="content-body">
      <!-- 页面一：运营片区划分 (K-means) -->
      <section v-show="currentTab === 'clusters'" class="tab-pane">
        <div class="panel-header">
          <h2>运营片区聚类分析与空间拓扑</h2>
          <span class="info-tag">算法: Scikit-learn KMeans (K=3) | 经纬度局部平面千米投影</span>
        </div>

        <div class="grid-2col">
          <!-- 站点分布图表 -->
          <div class="card chart-card">
            <div class="card-title">站点经纬度空间分布与聚类划分</div>
            <div ref="clusterChartRef" class="chart-box"></div>
            <div class="chart-caption">
              注：实心圆点为选定的 Top 30 核心站点，五角星为各片区聚类几何中心。坐标经局部千米投影消除纬度经度形变。
            </div>
          </div>

          <!-- 片区详细统计 -->
          <div class="card-column">
            <div
              v-for="c in clusterStats"
              :key="c.cluster_id"
              :class="['cluster-card', `cluster-theme-${c.cluster_id}`]"
            >
              <div class="cluster-card-header">
                <span class="cluster-title">{{ c.name }}</span>
                <span class="cluster-badge">片区 {{ c.cluster_id }}</span>
              </div>
              <div class="cluster-metrics-grid">
                <div>
                  <span class="metric-num">{{ c.station_count }}</span>
                  <span class="metric-desc">覆盖站点数</span>
                </div>
                <div>
                  <span class="metric-num">{{ c.total_pickups.toLocaleString() }}</span>
                  <span class="metric-desc">历史总借车量</span>
                </div>
                <div>
                  <span class="metric-num">{{ c.total_returns.toLocaleString() }}</span>
                  <span class="metric-desc">历史总还车量</span>
                </div>
              </div>
              <div class="station-tags">
                <span v-for="s in c.stations" :key="s" class="station-tag">{{ s }}</span>
              </div>
            </div>

            <div class="card eval-card">
              <div class="card-title">聚类质量评价指标</div>
              <ul class="eval-list" v-if="clusterMetrics">
                <li>
                  <span class="eval-name">轮廓系数 (Silhouette Score):</span>
                  <strong class="eval-val">{{ clusterMetrics.silhouette_score }}</strong>
                  <span class="eval-hint">（衡量簇内紧密度与簇间分离度，越接近 1 越优）</span>
                </li>
                <li>
                  <span class="eval-name">戴维斯-鲍尔丁指数 (DBI):</span>
                  <strong class="eval-val">{{ clusterMetrics.davies_bouldin_score }}</strong>
                  <span class="eval-hint">（衡量簇间距离与簇内直径之比，越小越优）</span>
                </li>
                <li>
                  <span class="eval-name">簇内误差平方和 (Inertia):</span>
                  <strong class="eval-val">{{ clusterMetrics.inertia }}</strong>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <!-- 页面二：借车需求预测 (Random Forest) -->
      <section v-show="currentTab === 'forecast'" class="tab-pane">
        <div class="panel-header">
          <h2>片区借车需求预测 (下一小时)</h2>
          <span class="info-tag">算法: RandomForestRegressor (100 Trees, Depth 12) | 严格时序切分</span>
        </div>

        <!-- 筛选与控制栏 -->
        <div class="filter-bar">
          <div class="filter-item">
            <label>测试日期选择：</label>
            <select v-model="selectedDate" @change="onForecastFilterChange">
              <option v-for="d in availableDates" :key="d" :value="d">{{ d }}</option>
            </select>
          </div>
          <div class="filter-item">
            <label>目标片区：</label>
            <select v-model.number="selectedCluster" @change="onForecastFilterChange">
              <option :value="-1">全片区汇总 (0+1+2)</option>
              <option :value="0">片区 0 (霍博肯及北部沿河枢纽)</option>
              <option :value="1">片区 1 (市中心换乘商业区)</option>
              <option :value="2">片区 2 (南部金融与滨水居住区)</option>
            </select>
          </div>
          <div class="filter-stats" v-if="forecastMetrics">
            <span class="pill">整体测试 MAE: {{ forecastMetrics.overall?.mae }} 辆</span>
            <span class="pill">整体测试 RMSE: {{ forecastMetrics.overall?.rmse }} 辆</span>
            <span class="pill">决定系数 R²: {{ forecastMetrics.overall?.r2 }}</span>
          </div>
        </div>

        <div class="grid-2col">
          <!-- 预测对比折线图 -->
          <div class="card chart-card">
            <div class="card-title">
              {{ selectedDate }} 实际借车量 vs 随机森林预测需求曲线 (24小时)
            </div>
            <div ref="forecastChartRef" class="chart-box"></div>
          </div>

          <!-- 特征重要性柱状图 -->
          <div class="card chart-card">
            <div class="card-title">随机森林特征重要性 (Feature Importance)</div>
            <div ref="importanceChartRef" class="chart-box"></div>
          </div>
        </div>

        <!-- 在线单步预测交互卡片 -->
        <div class="card interactive-card">
          <div class="card-title">🔬 在线单步需求预测交互器</div>
          <p class="card-desc">输入特征参数，直接调用后端随机森林模型实时推理下一小时借车需求：</p>
          <div class="form-grid">
            <div class="form-field">
              <label>片区编号 (0/1/2)</label>
              <select v-model.number="predictForm.cluster_id">
                <option :value="0">0 (北部片区)</option>
                <option :value="1">1 (市中心片区)</option>
                <option :value="2">2 (南部片区)</option>
              </select>
            </div>
            <div class="form-field">
              <label>当前小时 (0-23)</label>
              <input type="number" min="0" max="23" v-model.number="predictForm.hour" />
            </div>
            <div class="form-field">
              <label>前 1 小时借车量</label>
              <input type="number" min="0" v-model.number="predictForm.lag_1h" />
            </div>
            <div class="form-field">
              <label>前 24 小时借车量</label>
              <input type="number" min="0" v-model.number="predictForm.lag_24h" />
            </div>
            <div class="form-field">
              <label>前 168 小时 (上周同刻)</label>
              <input type="number" min="0" v-model.number="predictForm.lag_168h" />
            </div>
            <div class="form-field btn-field">
              <button class="action-btn" @click="handleOnlinePredict" :disabled="predictLoading">
                {{ predictLoading ? '推理中...' : '实时模型推理' }}
              </button>
            </div>
          </div>
          <div class="predict-result-box" v-if="onlinePredictResult !== null">
            🎯 模型预测下一小时预计借车需求: <strong>{{ onlinePredictResult }}</strong> 辆
          </div>
        </div>
      </section>

      <!-- 页面三：DQN 智能调度 (Deep Q-Network) -->
      <section v-show="currentTab === 'dispatch'" class="tab-pane">
        <div class="panel-header">
          <h2>DQN 强化学习跨片区动态单车调度仿真</h2>
          <span class="info-tag">算法: Stable-Baselines3 DQN (MlpPolicy) | Gymnasium 封闭路网环境</span>
        </div>

        <!-- 调度播放器控制台 -->
        <div class="playback-console card">
          <div class="playback-left">
            <button class="ctrl-btn" @click="togglePlay">
              {{ isPlaying ? '⏸️ 暂停播放' : '▶️ 连续播放' }}
            </button>
            <button class="ctrl-btn secondary" @click="prevHour" :disabled="playbackHour <= 0">
              ⏮️ 上一小时
            </button>
            <button class="ctrl-btn secondary" @click="nextHour" :disabled="playbackHour >= 23">
              下一小时 ⏭️
            </button>
            <button class="ctrl-btn secondary" @click="resetPlayback">
              🔄 重置 (00:00)
            </button>
          </div>

          <div class="playback-center">
            <div class="current-time-badge">
              仿真时刻: <strong>{{ String(playbackHour).padStart(2, '0') }}:00</strong>
            </div>
            <input
              type="range"
              min="0"
              max="23"
              step="1"
              v-model.number="playbackHour"
              class="time-slider"
              @input="onSliderInput"
            />
          </div>

          <div class="playback-right">
            <span class="fleet-badge">🛡️ 总车队规模: 120 辆 (严格守恒)</span>
            <span class="transit-badge">🚲 在途车辆: {{ currentStepData?.in_transit || 0 }} 辆</span>
          </div>
        </div>

        <!-- 当前小时 DQN 动作与库存面板 -->
        <div class="grid-3col">
          <!-- 当前小时 DQN 动作卡片 -->
          <div class="card action-card">
            <div class="card-title">⚡ DQN 智能体决策动作</div>
            <div class="action-display">
              <div class="action-icon">{{ currentStepData?.action === 0 ? '⏸️' : '🚚' }}</div>
              <div class="action-desc-text">
                {{ currentStepData?.action_desc || '加载中...' }}
              </div>
            </div>
            <div class="action-meta">
              <div>调运车辆数: <strong>{{ currentStepData?.dispatched || 0 }} 辆</strong></div>
              <div>本次调运成本: <strong>{{ currentStepData?.dispatch_cost || 0 }}</strong></div>
              <div>单步即时奖励: <strong :class="currentStepData?.step_reward >= 0 ? 'text-success' : 'text-danger'">{{ currentStepData?.step_reward || 0 }}</strong></div>
            </div>
          </div>

          <!-- 各片区当前库存状态 -->
          <div class="card inventory-card">
            <div class="card-title">各片区车辆可用库存 (当前时刻)</div>
            <div class="inv-bars">
              <div v-for="cid in [0, 1, 2]" :key="cid" class="inv-bar-item">
                <div class="inv-header">
                  <span>片区 {{ cid }}</span>
                  <strong>{{ currentStepData?.inventories?.[cid] ?? 0 }} 辆</strong>
                </div>
                <div class="bar-track">
                  <div
                    :class="['bar-fill', `fill-${cid}`]"
                    :style="{ width: `${Math.min(100, ((currentStepData?.inventories?.[cid] ?? 0) / 60) * 100)}%` }"
                  ></div>
                </div>
              </div>
            </div>
            <div class="demand-fulfill-info" v-if="currentStepData">
              <div class="info-row">
                <span>本小时需求量:</span>
                <strong>{{ currentStepData.actual_demands?.reduce((a, b) => a + b, 0) }} 辆</strong>
              </div>
              <div class="info-row">
                <span>成功借出:</span>
                <strong class="text-success">{{ currentStepData.fulfilled?.reduce((a, b) => a + b, 0) }} 辆</strong>
              </div>
              <div class="info-row">
                <span>缺车损失:</span>
                <strong :class="currentStepData.lost?.reduce((a, b) => a + b, 0) > 0 ? 'text-danger' : ''">
                  {{ currentStepData.lost?.reduce((a, b) => a + b, 0) }} 辆
                </strong>
              </div>
            </div>
          </div>

          <!-- 累计运行成效指标 -->
          <div class="card score-card">
            <div class="card-title">24 小时累计调度成效</div>
            <div class="score-grid">
              <div class="score-item">
                <span class="score-label">累计满足骑行</span>
                <span class="score-value success">{{ currentStepData?.cumulative_fulfilled || 0 }}</span>
              </div>
              <div class="score-item">
                <span class="score-label">累计缺车订单</span>
                <span class="score-value danger">{{ currentStepData?.cumulative_lost || 0 }}</span>
              </div>
              <div class="score-item">
                <span class="score-label">需求满足率</span>
                <span class="score-value highlight">{{ currentStepData?.cumulative_fulfillment_rate || 0 }}%</span>
              </div>
              <div class="score-item">
                <span class="score-label">累计净奖励</span>
                <span class="score-value">{{ currentStepData?.cumulative_reward || 0 }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 24小时各片区库存演变轨迹折线图 -->
        <div class="card chart-card trajectory-card">
          <div class="card-title">各片区车辆库存 24 小时动态演化曲线</div>
          <div ref="trajectoryChartRef" class="chart-box"></div>
        </div>

        <!-- DQN vs 基线测试集对比总结表 -->
        <div class="card eval-table-card" v-if="dispatchMetrics">
          <div class="card-title">📊 31天未参与训练测试集：DQN 智能调度 vs 无调度基线对比</div>
          <table class="styled-table">
            <thead>
              <tr>
                <th>调度策略方案</th>
                <th>总满足骑行订单</th>
                <th>总缺车订单 (未满足)</th>
                <th>平均需求满足率</th>
                <th>总调运成本</th>
                <th>累计系统净奖励</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>无调度基线 (Baseline)</strong></td>
                <td>{{ dispatchMetrics.baseline.total_fulfilled.toLocaleString() }}</td>
                <td class="text-danger">{{ dispatchMetrics.baseline.total_lost.toLocaleString() }}</td>
                <td>{{ dispatchMetrics.baseline.avg_fulfillment_rate }}%</td>
                <td>0.0</td>
                <td>{{ dispatchMetrics.baseline.total_reward.toLocaleString() }}</td>
              </tr>
              <tr class="highlight-row">
                <td><strong>DQN 智能动态调度</strong></td>
                <td class="text-success">{{ dispatchMetrics.dqn.total_fulfilled.toLocaleString() }}</td>
                <td>{{ dispatchMetrics.dqn.total_lost.toLocaleString() }}</td>
                <td class="text-success"><strong>{{ dispatchMetrics.dqn.avg_fulfillment_rate }}%</strong></td>
                <td>{{ dispatchMetrics.dqn.total_dispatch_cost.toLocaleString() }}</td>
                <td>{{ dispatchMetrics.dqn.total_reward.toLocaleString() }}</td>
              </tr>
              <tr class="diff-row">
                <td><strong>调度成效提升</strong></td>
                <td class="text-success">+{{ dispatchMetrics.improvement.reduced_lost_orders }} 笔订单</td>
                <td class="text-success">-{{ dispatchMetrics.improvement.reduced_lost_orders }} 笔缺车</td>
                <td class="text-success">+{{ dispatchMetrics.improvement.fulfillment_rate_gain }}%</td>
                <td>成本受控</td>
                <td>主动平衡供需缺口</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <!-- 底部说明 -->
    <footer class="footer">
      <span>《机器学习基础与实践》课程结课项目 | 基于 Citi Bike 真实运营数据与深度强化学习构建</span>
    </footer>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, computed, watch } from 'vue'
import * as echarts from 'echarts'
import {
  fetchOverview,
  fetchClusters,
  fetchForecast,
  fetchDispatch,
  predictDemandOnline,
} from './api'

// 当前激活的标签页
const currentTab = ref('clusters')

// 全局概览与元数据
const overview = ref(null)

// 模块一：聚类数据
const clusterMetrics = ref(null)
const clusterCenters = ref([])
const clusterStats = ref([])
const stationsData = ref([])
const clusterChartRef = ref(null)
let clusterChartInstance = null

// 模块二：需求预测数据
const forecastMetrics = ref(null)
const availableDates = ref([])
const selectedDate = ref('2024-08-15')
const selectedCluster = ref(-1)
const forecastChartData = ref([])
const featureImportances = ref([])
const forecastChartRef = ref(null)
const importanceChartRef = ref(null)
let forecastChartInstance = null
let importanceChartInstance = null

// 在线预测表单状态
const predictForm = ref({
  cluster_id: 0,
  hour: 8,
  dayofweek: 2,
  is_weekend: 0,
  month: 8,
  lag_1h: 20,
  lag_2h: 18,
  lag_3h: 15,
  lag_24h: 22,
  lag_168h: 25,
  rolling_mean_3h: 18,
})
const predictLoading = ref(false)
const onlinePredictResult = ref(null)

// 模块三：DQN 调度数据
const dispatchTrajectory = ref(null)
const dispatchMetrics = ref(null)
const playbackHour = ref(0)
const isPlaying = ref(false)
let playTimer = null
const trajectoryChartRef = ref(null)
let trajectoryChartInstance = null

const currentStepData = computed(() => {
  if (!dispatchTrajectory.value?.steps) return null
  return dispatchTrajectory.value.steps[playbackHour.value] || null
})

// 配色方案
const CLUSTER_COLORS = ['#3b82f6', '#10b981', '#f59e0b']

// 加载初始数据
onMounted(async () => {
  try {
    const ov = await fetchOverview()
    overview.value = ov

    // 加载聚类数据
    const clData = await fetchClusters()
    clusterMetrics.value = clData.metrics
    clusterCenters.value = clData.cluster_centers
    clusterStats.value = clData.cluster_stats
    stationsData.value = clData.stations

    // 加载预测数据
    const fcData = await fetchForecast('2024-08-15', -1)
    availableDates.value = fcData.available_dates
    forecastMetrics.value = fcData.metrics
    featureImportances.value = fcData.feature_importances
    forecastChartData.value = fcData.chart_data

    // 加载调度数据
    const dpData = await fetchDispatch()
    dispatchTrajectory.value = dpData.trajectory
    dispatchMetrics.value = dpData.metrics

    // 渲染各图表
    await nextTick()
    renderClusterChart()
    renderForecastChart()
    renderImportanceChart()
    renderTrajectoryChart()

    window.addEventListener('resize', handleWindowResize)
  } catch (err) {
    console.error('加载系统数据失败:', err)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleWindowResize)
  if (playTimer) clearInterval(playTimer)
  clusterChartInstance?.dispose()
  forecastChartInstance?.dispose()
  importanceChartInstance?.dispose()
  trajectoryChartInstance?.dispose()
})

const handleWindowResize = () => {
  clusterChartInstance?.resize()
  forecastChartInstance?.resize()
  importanceChartInstance?.resize()
  trajectoryChartInstance?.resize()
}

// 标签页切换时刷新图表尺寸
watch(currentTab, async () => {
  await nextTick()
  handleWindowResize()
})

// ======================== 模块一：聚类图表 ========================
function renderClusterChart() {
  if (!clusterChartRef.value) return
  if (!clusterChartInstance) {
    clusterChartInstance = echarts.init(clusterChartRef.value)
  }

  // 按片区分组站点坐标 (经度, 纬度)
  const series = [0, 1, 2].map((cid) => {
    const cStations = stationsData.value.filter((s) => s.cluster_id === cid)
    return {
      name: `片区 ${cid}`,
      type: 'scatter',
      data: cStations.map((s) => [s.lng, s.lat, s.station_name, s.total_count]),
      symbolSize: (data) => Math.max(12, Math.min(26, Math.sqrt(data[3]) / 8)),
      itemStyle: {
        color: CLUSTER_COLORS[cid],
        opacity: 0.85,
        borderColor: '#ffffff',
        borderWidth: 1.5,
      },
    }
  })

  // 聚类中心点（五角星标）
  const centerSeries = {
    name: '聚类中心',
    type: 'scatter',
    data: clusterCenters.value.map((c) => [c.center_lng, c.center_lat, `片区 ${c.cluster_id} 中心`]),
    symbol: 'pin',
    symbolSize: 34,
    itemStyle: {
      color: '#ef4444',
      borderColor: '#ffffff',
      borderWidth: 2,
    },
    label: {
      show: true,
      formatter: (param) => `C${param.dataIndex}`,
      position: 'inside',
      color: '#ffffff',
      fontWeight: 'bold',
      fontSize: 10,
    },
  }
  series.push(centerSeries)

  const option = {
    tooltip: {
      formatter: (params) => {
        const d = params.data
        if (params.seriesName === '聚类中心') {
          return `<strong>${d[2]}</strong><br/>经度: ${d[0].toFixed(4)}<br/>纬度: ${d[1].toFixed(4)}`
        }
        return `<strong>${d[2]}</strong><br/>片区: ${params.seriesName}<br/>历史骑行量: ${d[3].toLocaleString()} 次<br/>经度: ${d[0].toFixed(4)}<br/>纬度: ${d[1].toFixed(4)}`
      },
    },
    legend: {
      top: 5,
      right: 10,
      data: ['片区 0', '片区 1', '片区 2', '聚类中心'],
    },
    grid: {
      top: 40,
      bottom: 45,
      left: 55,
      right: 25,
    },
    xAxis: {
      name: '经度',
      scale: true,
      axisLabel: { formatter: (val) => val.toFixed(3) },
      splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } },
    },
    yAxis: {
      name: '纬度',
      scale: true,
      axisLabel: { formatter: (val) => val.toFixed(3) },
      splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } },
    },
    series,
  }

  clusterChartInstance.setOption(option)
}

// ======================== 模块二：预测图表 ========================
async function onForecastFilterChange() {
  try {
    const data = await fetchForecast(selectedDate.value, selectedCluster.value)
    forecastChartData.value = data.chart_data
    renderForecastChart()
  } catch (err) {
    console.error('切换预测过滤失败:', err)
  }
}

function renderForecastChart() {
  if (!forecastChartRef.value) return
  if (!forecastChartInstance) {
    forecastChartInstance = echarts.init(forecastChartRef.value)
  }

  const hours = forecastChartData.value.map((d) => `${String(d.hour).padStart(2, '0')}:00`)
  const actuals = forecastChartData.value.map((d) => d.actual)
  const predicts = forecastChartData.value.map((d) => d.predicted)

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'line' },
    },
    legend: {
      top: 5,
      data: ['实际借车需求 (Actual)', '随机森林预测 (Predicted)'],
    },
    grid: {
      top: 40,
      bottom: 40,
      left: 50,
      right: 20,
    },
    xAxis: {
      type: 'category',
      data: hours,
      boundaryGap: false,
    },
    yAxis: {
      type: 'value',
      name: '借车量 (辆/小时)',
      splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } },
    },
    series: [
      {
        name: '实际借车需求 (Actual)',
        type: 'line',
        data: actuals,
        smooth: true,
        itemStyle: { color: '#2563eb' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(37,99,235,0.25)' },
            { offset: 1, color: 'rgba(37,99,235,0.01)' },
          ]),
        },
      },
      {
        name: '随机森林预测 (Predicted)',
        type: 'line',
        data: predicts,
        smooth: true,
        lineStyle: { type: 'dashed', width: 2.5 },
        itemStyle: { color: '#ea580c' },
      },
    ],
  }

  forecastChartInstance.setOption(option)
}

function renderImportanceChart() {
  if (!importanceChartRef.value) return
  if (!importanceChartInstance) {
    importanceChartInstance = echarts.init(importanceChartRef.value)
  }

  const items = [...featureImportances.value].reverse()
  const names = items.map((i) => i.feature)
  const values = items.map((i) => (i.importance * 100).toFixed(2))

  const option = {
    tooltip: {
      formatter: '{b}: {c}%',
    },
    grid: {
      top: 20,
      bottom: 25,
      left: 110,
      right: 40,
    },
    xAxis: {
      type: 'value',
      name: '重要性 (%)',
      max: 60,
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLabel: { fontWeight: 'bold' },
    },
    series: [
      {
        type: 'bar',
        data: values,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(1, 0, 0, 0, [
            { offset: 0, color: '#3b82f6' },
            { offset: 1, color: '#93c5fd' },
          ]),
          borderRadius: [0, 4, 4, 0],
        },
        label: {
          show: true,
          position: 'right',
          formatter: '{c}%',
        },
      },
    ],
  }

  importanceChartInstance.setOption(option)
}

async function handleOnlinePredict() {
  predictLoading.value = true
  try {
    const res = await predictDemandOnline(predictForm.value)
    onlinePredictResult.value = res.predicted_demand
  } catch (err) {
    alert('预测失败: ' + err.message)
  } finally {
    predictLoading.value = false
  }
}

// ======================== 模块三：DQN 调度回放 ========================
function togglePlay() {
  if (isPlaying.value) {
    clearInterval(playTimer)
    isPlaying.value = false
  } else {
    isPlaying.value = true
    playTimer = setInterval(() => {
      if (playbackHour.value >= 23) {
        playbackHour.value = 0
      } else {
        playbackHour.value += 1
      }
    }, 1500)
  }
}

function prevHour() {
  if (playbackHour.value > 0) playbackHour.value -= 1
}

function nextHour() {
  if (playbackHour.value < 23) playbackHour.value += 1
}

function resetPlayback() {
  if (isPlaying.value) togglePlay()
  playbackHour.value = 0
}

function onSliderInput() {
  // 保持响应式
}

function renderTrajectoryChart() {
  if (!trajectoryChartRef.value || !dispatchTrajectory.value?.steps) return
  if (!trajectoryChartInstance) {
    trajectoryChartInstance = echarts.init(trajectoryChartRef.value)
  }

  const steps = dispatchTrajectory.value.steps
  const hours = steps.map((s) => `${String(s.hour).padStart(2, '0')}:00`)

  const series = [0, 1, 2].map((cid) => ({
    name: `片区 ${cid} 库存`,
    type: 'line',
    data: steps.map((s) => s.inventories[cid]),
    smooth: true,
    itemStyle: { color: CLUSTER_COLORS[cid] },
    lineStyle: { width: 2.5 },
  }))

  const option = {
    tooltip: { trigger: 'axis' },
    legend: {
      top: 5,
      data: ['片区 0 库存', '片区 1 库存', '片区 2 库存'],
    },
    grid: {
      top: 40,
      bottom: 40,
      left: 50,
      right: 25,
    },
    xAxis: {
      type: 'category',
      data: hours,
      boundaryGap: false,
    },
    yAxis: {
      type: 'value',
      name: '库存车辆 (辆)',
      splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } },
    },
    series,
  }

  trajectoryChartInstance.setOption(option)
}
</script>

<style scoped>
/* 全局基础与容器 */
.app-container {
  max-width: 1360px;
  margin: 0 auto;
  padding: 16px 24px 40px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  color: #1e293b;
  background-color: #f8fafc;
  min-height: 100vh;
}

/* 顶部 Header */
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 24px;
  background: #ffffff;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
  margin-bottom: 16px;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}
.logo-icon {
  font-size: 38px;
}
.title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: #0f172a;
}
.subtitle {
  margin: 4px 0 0;
  font-size: 13px;
  color: #64748b;
}
.header-right {
  display: flex;
  gap: 10px;
}
.status-badge {
  font-size: 12px;
  padding: 5px 12px;
  border-radius: 20px;
  background: #ecfdf5;
  color: #059669;
  font-weight: 600;
}
.dataset-badge {
  font-size: 12px;
  padding: 5px 12px;
  border-radius: 20px;
  background: #eff6ff;
  color: #2563eb;
  font-weight: 600;
}

/* 概览统计条 */
.overview-bar {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-bottom: 16px;
}
.stat-card {
  background: #ffffff;
  padding: 16px 20px;
  border-radius: 10px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
  border-left: 4px solid #3b82f6;
}
.stat-label {
  font-size: 13px;
  color: #64748b;
  font-weight: 500;
}
.stat-value {
  font-size: 24px;
  font-weight: 700;
  color: #0f172a;
  margin: 4px 0 2px;
}
.stat-value.highlight { color: #2563eb; }
.stat-value.success { color: #059669; }
.stat-value .unit {
  font-size: 13px;
  font-weight: normal;
  color: #94a3b8;
}
.stat-sub {
  font-size: 12px;
  color: #94a3b8;
}

/* 标签导航栏 */
.tab-nav {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}
.tab-btn {
  flex: 1;
  padding: 13px 18px;
  font-size: 14px;
  font-weight: 600;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #ffffff;
  color: #475569;
  cursor: pointer;
  transition: all 0.2s ease;
}
.tab-btn:hover {
  background: #f1f5f9;
  color: #1e293b;
}
.tab-btn.active {
  background: #2563eb;
  color: #ffffff;
  border-color: #2563eb;
  box-shadow: 0 2px 6px rgba(37, 99, 235, 0.25);
}

/* 主面板与通用卡片 */
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.panel-header h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}
.info-tag {
  font-size: 12px;
  background: #e2e8f0;
  padding: 4px 10px;
  border-radius: 6px;
  color: #475569;
}
.card {
  background: #ffffff;
  border-radius: 10px;
  padding: 18px 20px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
  border: 1px solid #f1f5f9;
}
.card-title {
  font-size: 15px;
  font-weight: 600;
  color: #1e293b;
  margin-bottom: 12px;
}

/* 布局栅格 */
.grid-2col {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 16px;
  margin-bottom: 16px;
}
.grid-3col {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}
.card-column {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.chart-box {
  width: 100%;
  height: 380px;
}
.chart-caption {
  margin-top: 8px;
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.5;
}

/* 模块一：片区卡片 */
.cluster-card {
  background: #ffffff;
  border-radius: 8px;
  padding: 14px 16px;
  border: 1px solid #e2e8f0;
}
.cluster-theme-0 { border-left: 4px solid #3b82f6; }
.cluster-theme-1 { border-left: 4px solid #10b981; }
.cluster-theme-2 { border-left: 4px solid #f59e0b; }

.cluster-card-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.cluster-title {
  font-size: 14px;
  font-weight: 700;
}
.cluster-badge {
  font-size: 11px;
  background: #f1f5f9;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 600;
}
.cluster-metrics-grid {
  display: flex;
  gap: 20px;
  margin-bottom: 10px;
}
.metric-num {
  font-size: 17px;
  font-weight: 700;
  display: block;
}
.metric-desc {
  font-size: 11px;
  color: #64748b;
}
.station-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.station-tag {
  font-size: 11px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  padding: 2px 6px;
  border-radius: 4px;
  color: #475569;
}
.eval-list {
  list-style: none;
  padding: 0;
  margin: 0;
  font-size: 13px;
}
.eval-list li {
  margin-bottom: 10px;
}
.eval-name { color: #475569; }
.eval-val { color: #2563eb; margin: 0 6px; }
.eval-hint { color: #94a3b8; font-size: 12px; }

/* 模块二：筛选条与预测 */
.filter-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  background: #ffffff;
  padding: 14px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: 0 1px 2px rgba(0,0,0,0.04);
}
.filter-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}
.filter-item select, .filter-item input {
  padding: 6px 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 13px;
}
.filter-stats {
  display: flex;
  gap: 10px;
  margin-left: auto;
}
.pill {
  font-size: 12px;
  background: #eff6ff;
  color: #1e40af;
  padding: 4px 10px;
  border-radius: 20px;
  font-weight: 600;
}
.interactive-card {
  margin-top: 16px;
}
.card-desc {
  font-size: 13px;
  color: #64748b;
  margin: -4px 0 14px;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 12px;
  align-items: end;
}
.form-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.form-field label {
  font-size: 12px;
  color: #475569;
  font-weight: 500;
}
.form-field input, .form-field select {
  padding: 8px 10px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  font-size: 13px;
}
.action-btn {
  padding: 9px 14px;
  background: #2563eb;
  color: #ffffff;
  border: none;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}
.action-btn:hover { background: #1d4ed8; }
.predict-result-box {
  margin-top: 14px;
  padding: 12px 16px;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 6px;
  font-size: 14px;
  color: #15803d;
}

/* 模块三：DQN 控制台 */
.playback-console {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding: 14px 20px;
}
.playback-left {
  display: flex;
  gap: 8px;
}
.ctrl-btn {
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  background: #2563eb;
  color: #ffffff;
  border: none;
  border-radius: 6px;
  cursor: pointer;
}
.ctrl-btn.secondary {
  background: #f1f5f9;
  color: #334155;
  border: 1px solid #cbd5e1;
}
.ctrl-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.playback-center {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: 0.5;
}
.current-time-badge {
  font-size: 14px;
  color: #0f172a;
}
.time-slider {
  flex: 1;
  cursor: pointer;
}
.playback-right {
  display: flex;
  gap: 10px;
}
.fleet-badge {
  font-size: 12px;
  background: #f0fdf4;
  color: #166534;
  padding: 5px 10px;
  border-radius: 6px;
  font-weight: 600;
}
.transit-badge {
  font-size: 12px;
  background: #fff7ed;
  color: #9a3412;
  padding: 5px 10px;
  border-radius: 6px;
  font-weight: 600;
}

/* 动作卡片与库存进度 */
.action-display {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  background: #f8fafc;
  border-radius: 8px;
  margin-bottom: 12px;
  border: 1px solid #e2e8f0;
}
.action-icon {
  font-size: 28px;
}
.action-desc-text {
  font-size: 16px;
  font-weight: 700;
  color: #1e293b;
}
.action-meta {
  font-size: 13px;
  color: #64748b;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.inv-bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}
.inv-header {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  margin-bottom: 4px;
}
.bar-track {
  width: 100%;
  height: 10px;
  background: #e2e8f0;
  border-radius: 5px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  transition: width 0.3s ease;
}
.fill-0 { background: #3b82f6; }
.fill-1 { background: #10b981; }
.fill-2 { background: #f59e0b; }

.demand-fulfill-info {
  display: flex;
  justify-content: space-between;
  padding-top: 10px;
  border-top: 1px solid #f1f5f9;
  font-size: 12px;
}
.score-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
}
.score-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px;
  background: #f8fafc;
  border-radius: 6px;
}
.score-label {
  font-size: 12px;
  color: #64748b;
}
.score-value {
  font-size: 20px;
  font-weight: 700;
  color: #0f172a;
}
.score-value.success { color: #059669; }
.score-value.danger { color: #dc2626; }
.score-value.highlight { color: #2563eb; }

.trajectory-card {
  margin-bottom: 16px;
}

/* 总结对比表格 */
.eval-table-card {
  margin-top: 16px;
}
.styled-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  margin-top: 10px;
}
.styled-table th, .styled-table td {
  padding: 10px 14px;
  text-align: left;
  border-bottom: 1px solid #e2e8f0;
}
.styled-table th {
  background: #f8fafc;
  color: #475569;
  font-weight: 600;
}
.highlight-row {
  background: #eff6ff;
}
.diff-row {
  background: #f0fdf4;
  font-weight: 600;
}
.text-success { color: #16a34a; font-weight: 600; }
.text-danger { color: #dc2626; font-weight: 600; }

/* 底部 */
.footer {
  text-align: center;
  padding: 24px 0 0;
  font-size: 12px;
  color: #94a3b8;
}
</style>
