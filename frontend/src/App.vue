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
        <div class="stat-sub">
          基线: {{ overview.summary.baseline_fulfillment_rate }}%
          (+{{ (overview.summary.dqn_fulfillment_rate - overview.summary.baseline_fulfillment_rate).toFixed(2) }}%)
        </div>
      </div>
    </section>

    <!-- 导航标签切换 -->
    <nav class="tab-nav">
      <button
        v-for="tab in TABS"
        :key="tab.key"
        :class="['tab-btn', { active: currentTab === tab.key }]"
        @click="currentTab = tab.key"
      >
        {{ tab.label }}
      </button>
    </nav>

    <!-- 三个业务模块页面（用 v-show 保留组件和图表实例状态） -->
    <main class="content-body">
      <ClusterPanel v-show="currentTab === 'clusters'" :active="currentTab === 'clusters'" />
      <ForecastPanel v-show="currentTab === 'forecast'" :active="currentTab === 'forecast'" />
      <DispatchPanel v-show="currentTab === 'dispatch'" :active="currentTab === 'dispatch'" />
    </main>

    <!-- 底部说明 -->
    <footer class="footer">
      <span>《机器学习基础与实践》课程结课项目 | 基于 Citi Bike 真实运营数据与深度强化学习构建</span>
    </footer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { fetchOverview } from './api'
import ClusterPanel from './components/ClusterPanel.vue'
import ForecastPanel from './components/ForecastPanel.vue'
import DispatchPanel from './components/DispatchPanel.vue'

const TABS = [
  { key: 'clusters', label: '🏢 运营片区划分 (K-means)' },
  { key: 'forecast', label: '📈 借车需求预测 (Random Forest)' },
  { key: 'dispatch', label: '🤖 DQN 智能动态调度 (Deep Q-Network)' },
]

// 当前激活的功能标签页（'clusters' | 'forecast' | 'dispatch'）
const currentTab = ref('clusters')

// 顶部四项总览指标对象：{ project_name, pipeline: [...], summary: { total_stations, silhouette_score, forecast_mae, ... } }
const overview = ref(null)

onMounted(async () => {
  try {
    overview.value = await fetchOverview()
  } catch (err) {
    console.error('加载系统概览失败:', err)
  }
})
</script>

<style scoped>
.app-container {
  max-width: 1360px;
  margin: 0 auto;
  padding: 16px 24px 40px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  color: #1e293b;
  min-height: 100vh;
}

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

.footer {
  text-align: center;
  padding: 24px 0 0;
  font-size: 12px;
  color: #94a3b8;
}
</style>
