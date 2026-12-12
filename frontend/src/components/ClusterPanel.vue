<template>
  <section class="tab-pane">
    <div class="panel-header">
      <h2>运营片区聚类分析与空间拓扑</h2>
      <span class="info-tag">算法: Scikit-learn KMeans (K=3) | 经纬度局部平面千米投影</span>
    </div>

    <div class="grid-2col">
      <!-- 站点分布散点图 -->
      <div class="card chart-card">
        <div class="card-title">站点经纬度空间分布与聚类划分</div>
        <div ref="clusterChartRef" class="chart-box"></div>
        <div class="chart-caption">
          注：实心圆点为选定的 Top 30 核心站点，大头针标记为各片区聚类几何中心。坐标经局部千米投影消除纬度经度形变。
        </div>
      </div>

      <!-- 片区详细统计与聚类质量指标 -->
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
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { fetchClusters } from '../api'

const props = defineProps({
  active: { type: Boolean, default: true },
})

// 三个片区对应的统一视觉配色（片区0: 蓝, 片区1: 绿, 片区2: 橙）
const CLUSTER_COLORS = ['#3b82f6', '#10b981', '#f59e0b']

// 聚类质量指标：{ n_clusters, silhouette_score, davies_bouldin_score, inertia }
const clusterMetrics = ref(null)
// 3 个片区的聚类中心数组：[{ cluster_id, center_lat, center_lng, center_x_km, center_y_km }, ...]
const clusterCenters = ref([])
// 各片区业务汇总数组：[{ cluster_id, name, station_count, total_pickups, total_returns, stations: [...] }, ...]
const clusterStats = ref([])
// Top 30 核心站点明细数组：[{ station_id, station_name, lat, lng, total_count, x_km, y_km, cluster_id }, ...]
const stationsData = ref([])

const clusterChartRef = ref(null)
let clusterChartInstance = null

const handleResize = () => clusterChartInstance?.resize()

// 标签切换回来时容器从 display:none 恢复可见，需重新计算画布尺寸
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
    const clData = await fetchClusters()
    clusterMetrics.value = clData.metrics
    clusterCenters.value = clData.cluster_centers
    clusterStats.value = clData.cluster_stats
    stationsData.value = clData.stations

    await nextTick()
    renderClusterChart()
    window.addEventListener('resize', handleResize)
  } catch (err) {
    console.error('加载聚类数据失败:', err)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  clusterChartInstance?.dispose()
})

/** 将站点列表与聚类中心组装为 ECharts 散点图系列并渲染 */
function renderClusterChart() {
  if (!clusterChartRef.value) return
  if (!clusterChartInstance) {
    clusterChartInstance = echarts.init(clusterChartRef.value)
  }

  // 每个片区拆成一条独立 scatter series，每个点打包为 4 元组：[经度, 纬度, 站名, 历史骑行总次数]
  // 这样 symbolSize 和 tooltip formatter 可直接通过 data[2]/data[3] 取出站名与热度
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

  // 叠加 3 个片区的几何中心点（大头针标记），数据元组为 [经度, 纬度, 标签名]
  series.push({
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
  })

  clusterChartInstance.setOption({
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
    grid: { top: 40, bottom: 45, left: 55, right: 25 },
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
  })
}
</script>

<style scoped>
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
</style>
