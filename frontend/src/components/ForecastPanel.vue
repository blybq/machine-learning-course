<template>
  <section class="tab-pane">
    <div class="panel-header">
      <h2>片区借车需求预测 (下一小时)</h2>
      <span class="info-tag">算法: RandomForestRegressor (100 Trees, Depth 12) | 严格时序切分</span>
    </div>

    <!-- 日期与片区筛选控制栏 -->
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
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { fetchForecast, predictDemandOnline } from '../api'

const props = defineProps({
  active: { type: Boolean, default: false },
})

// 回归评价指标：{ overall: { mae, rmse, r2 }, by_cluster: { "0": {...}, "1": {...}, "2": {...} } }
const forecastMetrics = ref(null)
// 测试集可用日期列表（2024-08-01 ~ 2024-09-01）
const availableDates = ref([])
const selectedDate = ref('2024-08-15')
const selectedCluster = ref(-1) // -1 表示全片区汇总，0/1/2 表示对应片区
// 选中日期的 24 小时预测对照数组：[{ hour, actual, predicted, ... }, ...]
const forecastChartData = ref([])
// 特征重要性降序数组（共 11 项）：[{ feature: "lag_168h", importance: 0.5261 }, ...]
const featureImportances = ref([])

// 在线推理请求表单：需齐备后端随机森林所需的全部 11 个特征（页面暴露 5 个常用特征，其余保留典型默认值）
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

const forecastChartRef = ref(null)
const importanceChartRef = ref(null)
let forecastChartInstance = null
let importanceChartInstance = null

const handleResize = () => {
  forecastChartInstance?.resize()
  importanceChartInstance?.resize()
}

watch(
  () => props.active,
  async (isActive) => {
    if (isActive) {
      await nextTick()
      handleResize()
    }
  }
)

onMounted(async () => {
  try {
    const fcData = await fetchForecast('2024-08-15', -1)
    availableDates.value = fcData.available_dates
    forecastMetrics.value = fcData.metrics
    featureImportances.value = fcData.feature_importances
    forecastChartData.value = fcData.chart_data

    await nextTick()
    renderForecastChart()
    renderImportanceChart()
    window.addEventListener('resize', handleResize)
  } catch (err) {
    console.error('加载预测数据失败:', err)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  forecastChartInstance?.dispose()
  importanceChartInstance?.dispose()
})

/** 切换测试日期或目标片区后，重新请求后端过滤后的 24 小时曲线并重绘折线图 */
async function onForecastFilterChange() {
  try {
    const data = await fetchForecast(selectedDate.value, selectedCluster.value)
    forecastChartData.value = data.chart_data
    renderForecastChart()
  } catch (err) {
    console.error('切换预测过滤失败:', err)
  }
}

/** 提交表单特征调用 POST /api/forecast/predict 获取实时预测结果 */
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

/** 渲染真实值 vs 随机森林预测值 24 小时对比折线图 */
function renderForecastChart() {
  if (!forecastChartRef.value) return
  if (!forecastChartInstance) {
    forecastChartInstance = echarts.init(forecastChartRef.value)
  }

  const hours = forecastChartData.value.map((d) => `${String(d.hour).padStart(2, '0')}:00`)
  const actuals = forecastChartData.value.map((d) => d.actual)
  const predicts = forecastChartData.value.map((d) => d.predicted)

  forecastChartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'line' },
    },
    legend: {
      top: 5,
      data: ['实际借车需求 (Actual)', '随机森林预测 (Predicted)'],
    },
    grid: { top: 40, bottom: 40, left: 50, right: 20 },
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
  })
}

/** 渲染随机森林特征重要性横向柱状图（倒序排列使最高分展示在最上方） */
function renderImportanceChart() {
  if (!importanceChartRef.value) return
  if (!importanceChartInstance) {
    importanceChartInstance = echarts.init(importanceChartRef.value)
  }

  const items = [...featureImportances.value].reverse()
  const names = items.map((i) => i.feature)
  const values = items.map((i) => (i.importance * 100).toFixed(2))

  importanceChartInstance.setOption({
    tooltip: { formatter: '{b}: {c}%' },
    grid: { top: 20, bottom: 25, left: 110, right: 40 },
    xAxis: { type: 'value', name: '重要性 (%)', max: 60 },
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
        label: { show: true, position: 'right', formatter: '{c}%' },
      },
    ],
  })
}
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  background: #ffffff;
  padding: 14px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}
.filter-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}
.filter-item select,
.filter-item input {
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
.form-field input,
.form-field select {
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
.action-btn:hover {
  background: #1d4ed8;
}
.predict-result-box {
  margin-top: 14px;
  padding: 12px 16px;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 6px;
  font-size: 14px;
  color: #15803d;
}
</style>
