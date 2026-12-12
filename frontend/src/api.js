/**
 * API 调用封装
 * 统一使用相对路径 /api：开发模式由 Vite 代理到 8000 端口，生产打包后由 FastAPI 直接托管
 */

const BASE_URL = ''

/** 获取系统概览指标（站点总数、轮廓系数、预测 MAE/R2、DQN 满足率） */
export async function fetchOverview() {
  const res = await fetch(`${BASE_URL}/api/overview`)
  if (!res.ok) throw new Error(`获取概览数据失败: ${res.statusText}`)
  return res.json()
}

/** 获取 K-means 聚类结果：{ metrics, cluster_centers, cluster_stats, stations } */
export async function fetchClusters() {
  const res = await fetch(`${BASE_URL}/api/clusters`)
  if (!res.ok) throw new Error(`获取聚类数据失败: ${res.statusText}`)
  return res.json()
}

/**
 * 按测试日期和片区查询需求预测曲线
 * @param {string} date - 日期字符串（YYYY-MM-DD）
 * @param {number} clusterId - -1 表示全片区汇总，0/1/2 表示单个片区
 * @returns {Promise<{selected_date, available_dates, metrics, feature_importances, chart_data}>}
 */
export async function fetchForecast(date = '', clusterId = -1) {
  const params = new URLSearchParams()
  if (date) params.append('date', date)
  if (clusterId !== undefined) params.append('cluster_id', clusterId)

  const res = await fetch(`${BASE_URL}/api/forecast?${params.toString()}`)
  if (!res.ok) throw new Error(`获取预测数据失败: ${res.statusText}`)
  return res.json()
}

/** 获取 DQN 24 小时调度回放轨迹及 32 天对比指标：{ trajectory, metrics } */
export async function fetchDispatch() {
  const res = await fetch(`${BASE_URL}/api/dispatch`)
  if (!res.ok) throw new Error(`获取调度轨迹失败: ${res.statusText}`)
  return res.json()
}

/**
 * 调用后端随机森林模型进行在线单步需求推理
 * @param {Object} payload - 需包含后端 FEATURE_COLUMNS 的全部 11 个特征字段
 */
export async function predictDemandOnline(payload) {
  const res = await fetch(`${BASE_URL}/api/forecast/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`在线预测失败: ${res.statusText}`)
  return res.json()
}
