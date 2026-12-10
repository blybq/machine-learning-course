/**
 * API 调用封装
 * 通过 Vite 反向代理请求 FastAPI 后端 (/api)
 */

const BASE_URL = ''

export async function fetchOverview() {
  const res = await fetch(`${BASE_URL}/api/overview`)
  if (!res.ok) throw new Error(`获取概览数据失败: ${res.statusText}`)
  return res.json()
}

export async function fetchClusters() {
  const res = await fetch(`${BASE_URL}/api/clusters`)
  if (!res.ok) throw new Error(`获取聚类数据失败: ${res.statusText}`)
  return res.json()
}

export async function fetchForecast(date = '', clusterId = -1) {
  const params = new URLSearchParams()
  if (date) params.append('date', date)
  if (clusterId !== undefined) params.append('cluster_id', clusterId)

  const res = await fetch(`${BASE_URL}/api/forecast?${params.toString()}`)
  if (!res.ok) throw new Error(`获取预测数据失败: ${res.statusText}`)
  return res.json()
}

export async function fetchDispatch() {
  const res = await fetch(`${BASE_URL}/api/dispatch`)
  if (!res.ok) throw new Error(`获取调度轨迹失败: ${res.statusText}`)
  return res.json()
}

export async function predictDemandOnline(payload) {
  const res = await fetch(`${BASE_URL}/api/forecast/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`在线预测失败: ${res.statusText}`)
  return res.json()
}
