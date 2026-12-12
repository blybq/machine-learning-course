<template>
  <section class="tab-pane">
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
          <div>
            单步即时奖励:
            <strong :class="currentStepData?.step_reward >= 0 ? 'text-success' : 'text-danger'">
              {{ currentStepData?.step_reward || 0 }}
            </strong>
          </div>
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
            <strong>{{ sumList(currentStepData.actual_demands) }} 辆</strong>
          </div>
          <div class="info-row">
            <span>成功借出:</span>
            <strong class="text-success">{{ sumList(currentStepData.fulfilled) }} 辆</strong>
          </div>
          <div class="info-row">
            <span>缺车损失:</span>
            <strong :class="sumList(currentStepData.lost) > 0 ? 'text-danger' : ''">
              {{ sumList(currentStepData.lost) }} 辆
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
      <div class="card-title">📊 测试集 (32天)：DQN 智能调度 vs 无调度基线对比</div>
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
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { fetchDispatch } from '../api'

const props = defineProps({
  active: { type: Boolean, default: false },
})

const CLUSTER_COLORS = ['#3b82f6', '#10b981', '#f59e0b']

// 典型测试日（2024-08-15）24 小时完整调度轨迹：{ date, summary, steps: [24个每小时快照] }
const dispatchTrajectory = ref(null)
// 32 天测试集上 DQN vs 无调度基线的对比指标：{ test_period, num_days, dqn: {...}, baseline: {...}, improvement: {...} }
const dispatchMetrics = ref(null)
// 播放器当前所在小时（0~23），拖动滑块或定时器递增会驱动 currentStepData 自动更新
const playbackHour = ref(0)
const isPlaying = ref(false)
let playTimer = null

const trajectoryChartRef = ref(null)
let trajectoryChartInstance = null

// 当前播放小时对应的单步状态快照：{ hour, inventories, actual_demands, action, action_desc, dispatched, fulfilled, lost, step_reward, cumulative_reward, in_transit, ... }
const currentStepData = computed(() => {
  if (!dispatchTrajectory.value?.steps) return null
  return dispatchTrajectory.value.steps[playbackHour.value] || null
})

/** 求片区三元数组（如各片区需求/借出/缺车）的总和 */
const sumList = (arr) => (arr ? arr.reduce((a, b) => a + b, 0) : 0)

const handleResize = () => trajectoryChartInstance?.resize()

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
    const dpData = await fetchDispatch()
    dispatchTrajectory.value = dpData.trajectory
    dispatchMetrics.value = dpData.metrics

    await nextTick()
    renderTrajectoryChart()
    window.addEventListener('resize', handleResize)
  } catch (err) {
    console.error('加载调度数据失败:', err)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (playTimer) clearInterval(playTimer)
  trajectoryChartInstance?.dispose()
})

/** 切换 24 小时轨迹的自动连续播放/暂停（每 1.5 秒推进 1 小时） */
function togglePlay() {
  if (isPlaying.value) {
    clearInterval(playTimer)
    isPlaying.value = false
  } else {
    isPlaying.value = true
    playTimer = setInterval(() => {
      playbackHour.value = playbackHour.value >= 23 ? 0 : playbackHour.value + 1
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

/** 提取轨迹 steps 中 3 个片区 24 小时的库存变化序列并绘制折线图 */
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

  trajectoryChartInstance.setOption({
    tooltip: { trigger: 'axis' },
    legend: {
      top: 5,
      data: ['片区 0 库存', '片区 1 库存', '片区 2 库存'],
    },
    grid: { top: 40, bottom: 40, left: 50, right: 25 },
    xAxis: { type: 'category', data: hours, boundaryGap: false },
    yAxis: {
      type: 'value',
      name: '库存车辆 (辆)',
      splitLine: { lineStyle: { type: 'dashed', color: '#e2e8f0' } },
    },
    series,
  })
}
</script>

<style scoped>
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
.eval-table-card {
  margin-top: 16px;
}
.styled-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  margin-top: 10px;
}
.styled-table th,
.styled-table td {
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
</style>
