/**
 * 东海溶解氧（DO）历史观测数据 API 服务层
 * =========================================================================
 * 调用后端 FastAPI 接口（/api/ocean-do/*），读取 RODCCS_DO2.nc 导入的
 * 431 万条东海 DO 观测数据。
 *
 * 后端地址通过 VITE_API_BASE_URL 环境变量配置：
 *   - 本地开发：http://127.0.0.1:8000
 *   - 线上部署：https://fastapi-backend-p0bu.onrender.com
 * =========================================================================
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

async function getJson(path) {
  const url = `${API_BASE}${path}`
  const resp = await fetch(url, { headers: { Accept: 'application/json' } })
  if (!resp.ok) {
    const detail = await resp.text().catch(() => '')
    throw new Error(`GET ${path} failed: ${resp.status} ${detail}`)
  }
  return resp.json()
}

/** 全局统计：总行数 + 各维度 min/max */
export function fetchOceanDoStats() {
  return getJson('/api/ocean-do/stats')
}

/** 按年份分组计数（用于柱状图） */
export function fetchOceanDoYears() {
  return getJson('/api/ocean-do/years')
}

/** 按数据源分组计数 */
export function fetchOceanDoSources() {
  return getJson('/api/ocean-do/sources')
}

/**
 * 调用 XGBoost 反演模型预测指定点位的溶解氧浓度。
 * 后端返回单位为 μmol/L，这里按 1 mg/L ≈ 31.25 μmol/L 换算回 mg/L，
 * 以便与水质雷达图（mg/L 量纲、超标告警阈值）保持一致。
 *
 * @param {{longitude:number, latitude:number, depth:number,
 *          month:number, year:number}} params
 * @returns {Promise<{doValueMmol:number, doValueMgL:number, r2:number,
 *          featureImportance:Object}>}
 */
export async function fetchDoInference({ longitude, latitude, depth, month, year }) {
  const url = `${API_BASE}/api/v1/ocean-do/infer`
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ longitude, latitude, depth, month, year })
  })
  if (!resp.ok) {
    const detail = await resp.text().catch(() => '')
    throw new Error(`POST /api/v1/ocean-do/infer failed: ${resp.status} ${detail}`)
  }
  const data = await resp.json()
  const doValueMmol = Number(data.do_value)
  // 溶解氧换算系数：1 mg/L = 1000 μmol/L ÷ 32 g/mol (O2 摩尔质量) = 31.25 μmol/L
  const doValueMgL = Number((doValueMmol / 31.25).toFixed(2))
  return {
    doValueMmol,
    doValueMgL,
    r2: Number(data.r2) || 0,
    featureImportance: data.feature_importance || {}
  }
}

/** 模型元数据（评估指标、特征列、训练日期） */
export function fetchDoModelInfo() {
  return getJson('/api/v1/ocean-do/model-info')
}

/**
 * 批量调用 XGBoost 反演模型，获取东海范围内的 DO 网格矩阵。
 * 用于 3D 海面热力着色，让 3D 颜色来自真实模型输出而非前端假公式。
 *
 * @param {{lon_min?:number, lon_max?:number, lat_min?:number, lat_max?:number,
 *          depth?:number, month?:number, year?:number, grid_size?:number}} params
 * @returns {Promise<{grid_size:number, do_matrix:number[], do_min:number,
 *          do_max:number}>}
 */
export async function fetchDoGrid({
  lon_min = 122.0,
  lon_max = 128.0,
  lat_min = 26.0,
  lat_max = 32.0,
  depth = 30.0,
  month = 6,
  year = 2020,
  grid_size = 32
} = {}) {
  const url = `${API_BASE}/api/v1/ocean-do/infer-grid`
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ lon_min, lon_max, lat_min, lat_max, depth, month, year, grid_size })
  })
  if (!resp.ok) {
    const detail = await resp.text().catch(() => '')
    throw new Error(`POST /api/v1/ocean-do/infer-grid failed: ${resp.status} ${detail}`)
  }
  return resp.json()
}

/**
 * 条件查询观测记录（分页）
 * @param {{year?:number,min_depth?:number,max_depth?:number,
 *          min_lon?:number,max_lon?:number,min_lat?:number,max_lat?:number,
 *          limit?:number,offset?:number}} params
 */
export function queryOceanObservations(params = {}) {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null) qs.set(k, String(v))
  }
  const suffix = qs.toString()
  return getJson(`/api/ocean-do/query${suffix ? `?${suffix}` : ''}`)
}

/**
 * 空间网格聚合（用于热力图渲染）
 * @param {{year?:number,grid_size?:number,min_depth?:number,max_depth?:number,limit?:number}} params
 */
export function fetchOceanDoHeatmap(params = {}) {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null) qs.set(k, String(v))
  }
  const suffix = qs.toString()
  return getJson(`/api/ocean-do/heatmap${suffix ? `?${suffix}` : ''}`)
}

/** 数据源 ID → 名称映射（与 NetCDF 全局属性一致） */
export const DATA_SOURCE_NAMES = {
  1: 'Argo',
  2: 'CCHDO',
  3: 'NESSDC',
  4: 'CoastDOM',
  5: 'GLODAPv2',
  6: 'R2R'
}
