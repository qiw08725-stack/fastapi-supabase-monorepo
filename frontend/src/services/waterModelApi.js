/**
 * 水体模型水位演进与污染扩散预测 API 服务层
 * =========================================================================
 * 【当前阶段】
 * 纯前端本地物理/数学简化模型（基于 DEM 高程矩阵 + 水文过程线 + 河道对流扩散核），
 * 用于离线实时 3D 演示与交互联动。
 *
 * 【后续接入 FastAPI 真实 ML/CFD 预测接口替换约定】
 * 1. 请求端点：POST /api/v1/water/predict
 * 2. 请求体 (JSON)：
 *    {
 *      "rainfall": number,      // 降雨强度，范围 0 ~ 100 (mm/h)
 *      "pollution": number,     // 排污量百分比，范围 0 ~ 100 (%)
 *      "time_step": number,     // 模拟时间步，范围 0 ~ 24 (h)
 *      "grid_size": 128         // 网格分辨率，默认 128
 *    }
 * 3. 响应体 (JSON)：
 *    {
 *      "grid_size": 128,
 *      "water_level_matrix": number[] | string,   // 长度 128*128 的 Float32 数组（或 Base64 编码）
 *      "concentration_matrix": number[] | string, // 长度 128*128 的归一化浓度数组 [0, 1]
 *      "stats": {
 *        "maxDepth": number,           // 当前最大水深 (m)
 *        "avgWaterLevel": number,      // 淹没区平均水位高程 (m)
 *        "submergedRatio": number,     // 淹没面积占比 (0 ~ 100 %)
 *        "maxConcentration": number,   // 最高污染物浓度 (mg/L)
 *        "pollutedAreaRatio": number,  // 超标污染面积占比 (0 ~ 100 %)
 *        "riskLevel": "normal" | "warning" | "critical"
 *      },
 *      "timeSeries": Array<{
 *        "hour": number,
 *        "avgWaterLevel": number,
 *        "peakDepth": number,
 *        "maxConcentration": number
 *      }>,
 *      "radarData": {
 *        "indicators": Array<{ "name": string, "max": number, "unit": string, "raw": number, "score": number }>,
 *        "values": number[]
 *      },
 *      "alerts": Array<{
 *        "id": string,
 *        "level": "critical" | "warning" | "info",
 *        "metric": string,
 *        "value": string,
 *        "threshold": string,
 *        "location": string,
 *        "time": string,
 *        "message": string
 *      }>
 *    }
 *
 * 替换方式：仅需将 predictWaterField 内部实现改为 fetch('/api/v1/water/predict', ...)
 * 并将返回的数组转换为 Float32Array 即可，Three.js 渲染层与 ECharts 图表层无需改动。
 * =========================================================================
 */

export const GRID_SIZE = 128

export const TERRAIN_CONFIG = {
  worldSize: 80,
  minElevation: 0.0,
  maxElevation: 12.0,
  minWaterLevel: 0.0,
  maxWaterLevel: 12.0,
  /** 排污口归一化坐标（位于左上方河道岸边） */
  outletUV: { u: 0.24, v: 0.26 },
  /** 满负荷排污对应的最大理论浓度（mg/L） */
  maxConcentrationScaleMgL: 85.0
}

/** 默认初始模拟参数（启动即展示动态水波、淹没边界与污染扩散） */
export const DEFAULT_PARAMS = {
  rainfall: 45,
  pollution: 60,
  timeStep: 8
}

/** 顶部预设场景配置 */
export const PRESET_SCENARIOS = [
  {
    id: 'light-rain',
    name: '轻度降雨',
    description: '低降雨与轻度排污，河道平稳运行',
    params: { rainfall: 20, pollution: 16, timeStep: 5 }
  },
  {
    id: 'storm-discharge',
    name: '暴雨排污',
    description: '强降雨叠加高负荷排污，污染羽快速扩散',
    params: { rainfall: 68, pollution: 82, timeStep: 11 }
  },
  {
    id: 'extreme-flood',
    name: '极端洪峰',
    description: '极端暴雨引发洪峰过境，低洼岸坡大面积淹没',
    params: { rainfall: 95, pollution: 70, timeStep: 15 }
  }
]

/**
 * 河道中心线函数：给定沿程进度 s ∈ [0, 1]，返回归一化平面坐标 (u, v)
 * 河道从左上方 (0.12, 0.14) 蜿蜒流经中央湖盆 (0.50, 0.52) 至右下方 (0.90, 0.88)
 */
export function getChannelCenter(s) {
  const u = 0.10 + 0.80 * s + 0.075 * Math.sin(s * Math.PI * 2.15)
  const v = 0.12 + 0.76 * s - 0.065 * Math.sin(s * Math.PI * 1.9 + 0.4)
  return { u, v }
}

/**
 * 连续 DEM 高程采样函数
 * 通过叠加“四周高中间低的盆地基底 + 蜿蜒河道下切 + 中央湖盆凹陷 + 高斯山丘 + 正弦微地形”
 * 生成真实感数字高程模型（单位：米，范围约 0.3m ~ 11.8m）
 *
 * @param {number} u - 横向归一化坐标 [0, 1]（对应 X 轴：左 -> 右）
 * @param {number} v - 纵向归一化坐标 [0, 1]（对应 Z 轴：上/北 -> 下/南）
 * @returns {number} 高程值 (m)
 */
export function sampleTerrainElevation(u, v) {
  const dx = u - 0.5
  const dy = v - 0.5
  const r2 = dx * dx + dy * dy

  // 1. 四周高、中间低的流域碗状基底
  let h = 3.2 + 16.5 * r2 + 4.5 * Math.pow(Math.max(Math.abs(dx), Math.abs(dy)), 2.4)

  // 2. 中央湖盆深槽（高斯下切）
  const lakeDist2 = Math.pow((u - 0.52) / 0.24, 2) + Math.pow((v - 0.52) / 0.21, 2)
  h -= 3.15 * Math.exp(-lakeDist2)

  // 3. 蜿蜒主河道下切（沿对角线方向 S 型弯曲）
  const s = Math.max(0, Math.min(1, 0.5 * (u + v)))
  const center = getChannelCenter(s)
  const channelDist2 = Math.pow(u - center.u, 2) + Math.pow(v - center.v, 2)
  const channelWidth = 0.095 + 0.045 * Math.sin(s * Math.PI)
  h -= 2.85 * Math.exp(-channelDist2 / (2 * channelWidth * channelWidth))

  // 4. 东北与西南两侧岸坡山脊（高斯隆起）
  const ridge1 = Math.exp(-(Math.pow((u - 0.80) / 0.22, 2) + Math.pow((v - 0.20) / 0.20, 2)))
  const ridge2 = Math.exp(-(Math.pow((u - 0.18) / 0.20, 2) + Math.pow((v - 0.82) / 0.22, 2)))
  const ridge3 = Math.exp(-(Math.pow((u - 0.50) / 0.18, 2) + Math.pow((v - 0.08) / 0.14, 2)))
  const ridge4 = Math.exp(-(Math.pow((u - 0.08) / 0.15, 2) + Math.pow((v - 0.48) / 0.18, 2)))
  h += 3.6 * ridge1 + 3.4 * ridge2 + 2.1 * ridge3 + 1.8 * ridge4

  // 5. 多频正弦波模拟自然山体褶皱与浅滩起伏
  h +=
    0.42 * Math.sin(u * Math.PI * 5.0 + 0.6) * Math.cos(v * Math.PI * 4.5) +
    0.22 * Math.sin((u * 9.0 - v * 7.0) * Math.PI) +
    0.12 * Math.cos((u * 13.0 + v * 11.0) * Math.PI)

  return Math.max(TERRAIN_CONFIG.minElevation + 0.15, Math.min(TERRAIN_CONFIG.maxElevation - 0.1, h))
}

/** 预缓存 128×128 DEM 高程矩阵，避免每次滑块拖动重复计算地形 */
let cachedTerrainMatrix = null

export function getTerrainMatrix() {
  if (cachedTerrainMatrix) return cachedTerrainMatrix

  const matrix = new Float32Array(GRID_SIZE * GRID_SIZE)
  for (let row = 0; row < GRID_SIZE; row++) {
    const v = row / (GRID_SIZE - 1)
    for (let col = 0; col < GRID_SIZE; col++) {
      const u = col / (GRID_SIZE - 1)
      matrix[row * GRID_SIZE + col] = sampleTerrainElevation(u, v)
    }
  }
  cachedTerrainMatrix = matrix
  return matrix
}

/**
 * 计算指定降雨强度与时间步的基准水位（水文过程线模型）
 * 降雨越大、洪峰来得越快且峰值越高
 */
function computeBaseWaterLevel(rainfall, timeStep) {
  const rainNorm = Math.max(0, Math.min(1, rainfall / 100))
  const t = Math.max(0, Math.min(24, timeStep))

  // 枯水基准水位 2.55m
  const baseLevel = 2.55

  // 洪峰到达时间：降雨越大洪峰略提前（13h ~ 16h）
  const tPeak = 15.5 - 2.5 * rainNorm
  const ratio = t / Math.max(0.5, tPeak)
  // Gamma 分布形态水文过程线，在 t = tPeak 处达到 1.0
  const hydrograph = t <= 0.01 ? 0 : Math.pow(ratio * Math.exp(1 - ratio), 1.65)

  // 前期蓄水累积项，避免退水过快
  const retention = 0.22 * (1 - Math.exp(-t / 7.0))

  // 最大降雨增幅约 5.25m（极端洪峰可达 ~7.8m，明显淹没周边低洼岸坡）
  const surge = (0.35 + 4.95 * Math.pow(rainNorm, 0.92)) * (0.78 * hydrograph + retention)

  return baseLevel + surge
}

/**
 * 预计算 0~24h 全过程时间序列，用于左侧折线图展示与当前时间步动态高亮
 */
function buildTimeSeries(rainfall, pollution, terrainMatrix) {
  const rainNorm = rainfall / 100
  const polNorm = pollution / 100

  // 求地形最低点用于快速估算各时刻峰值水深
  let minTerrain = Infinity
  for (let i = 0; i < terrainMatrix.length; i++) {
    if (terrainMatrix[i] < minTerrain) minTerrain = terrainMatrix[i]
  }

  const series = []
  for (let hour = 0; hour <= 24; hour++) {
    const avgWaterLevel = computeBaseWaterLevel(rainfall, hour)
    const peakDepth = Math.max(0, avgWaterLevel + 0.18 - minTerrain)

    // 污染物浓度随排污量、时间积累及高降雨稀释效应演化
    const buildUp = 1 - Math.exp(-hour / 4.2)
    const dilution = 1 / (1 + 0.38 * rainNorm * (hour / 24))
    const maxConc =
      polNorm * TERRAIN_CONFIG.maxConcentrationScaleMgL * (0.28 + 0.72 * buildUp) * dilution

    series.push({
      hour,
      avgWaterLevel: Number(avgWaterLevel.toFixed(2)),
      peakDepth: Number(peakDepth.toFixed(2)),
      maxConcentration: Number(maxConc.toFixed(1))
    })
  }
  return series
}

/**
 * 计算当前水域 5 项水质雷达指标（pH、溶解氧、氨氮、COD、总磷）
 *
 * 溶解氧优先采用后端 XGBoost 反演模型预测值（doOverrideMgL，单位 mg/L）；
 * 当 ML 预测不可用（离线/请求失败）时，回退到本地经验公式估算。
 *
 * @param {number} rainfall
 * @param {number} pollution
 * @param {number} timeStep
 * @param {Object} stats
 * @param {number|null} [doOverrideMgL=null] - ML 模型预测的溶解氧（mg/L）
 */
function buildRadarData(rainfall, pollution, timeStep, stats, doOverrideMgL = null) {
  const polNorm = pollution / 100
  const rainNorm = rainfall / 100
  const tFactor = 0.35 + 0.65 * Math.min(1, timeStep / 12)
  const concFactor = Math.min(1, stats.maxConcentration / 65)

  // pH：正常约 7.4，高排污略偏酸/偏碱波动
  const pH = Number((7.45 - 1.15 * polNorm * tFactor + 0.25 * rainNorm).toFixed(2))
  // 溶解氧 (mg/L)：优先使用 XGBoost 反演模型预测值；
  // 离线回退时用经验公式：排污消耗溶解氧，降雨复氧略有提升。
  let dissolvedOxygen
  if (doOverrideMgL !== null && Number.isFinite(doOverrideMgL)) {
    dissolvedOxygen = Number(Math.max(1.8, Math.min(14.0, doOverrideMgL)).toFixed(2))
  } else {
    dissolvedOxygen = Number(
      Math.max(1.8, Math.min(10.5, 8.6 - 4.8 * concFactor + 1.1 * rainNorm)).toFixed(2)
    )
  }
  // 氨氮 (mg/L)：地表水 III 类限值 1.0 mg/L，V 类 2.0 mg/L
  const ammoniaNitrogen = Number((0.28 + 3.4 * polNorm * tFactor * (1 - 0.15 * rainNorm)).toFixed(2))
  // COD (mg/L)：地表水 III 类限值 20 mg/L，V 类 40 mg/L
  const cod = Number((11.5 + 48.0 * polNorm * tFactor * (1 - 0.12 * rainNorm)).toFixed(1))
  // 总磷 (mg/L)：地表水 III 类限值 0.2 mg/L，V 类 0.4 mg/L
  const totalPhosphorus = Number((0.06 + 0.56 * polNorm * tFactor * (1 - 0.1 * rainNorm)).toFixed(2))

  // 将 5 项指标映射为 0~100 的污染压力/风险指数（用于雷达图统一量纲展示）
  const phScore = Math.min(100, Math.round(Math.abs(pH - 7.2) * 55 + 20))
  const doScore = Math.min(100, Math.round((dissolvedOxygen / 10) * 100))
  const nh3Score = Math.min(100, Math.round((ammoniaNitrogen / 4.0) * 100))
  const codScore = Math.min(100, Math.round((cod / 65.0) * 100))
  const tpScore = Math.min(100, Math.round((totalPhosphorus / 0.65) * 100))

  const indicators = [
    { name: 'pH 偏离度', max: 100, unit: '', raw: pH, score: phScore },
    { name: '溶解氧', max: 100, unit: 'mg/L', raw: dissolvedOxygen, score: doScore },
    { name: '氨氮', max: 100, unit: 'mg/L', raw: ammoniaNitrogen, score: nh3Score },
    { name: 'COD', max: 100, unit: 'mg/L', raw: cod, score: codScore },
    { name: '总磷', max: 100, unit: 'mg/L', raw: totalPhosphorus, score: tpScore }
  ]

  return {
    indicators,
    values: indicators.map((item) => item.score),
    raw: { pH, dissolvedOxygen, ammoniaNitrogen, cod, totalPhosphorus }
  }
}

/**
 * 根据当前水深、淹没占比、污染物浓度与水质指标生成超标预警列表
 */
function buildAlerts(stats, radarRaw, timeStep) {
  const alerts = []
  const totalMins = Math.round(Math.max(0, Math.min(24, timeStep)) * 60)
  const hh = Math.floor(totalMins / 60)
  const mm = totalMins % 60
  const timeLabel = `T+${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`

  if (stats.maxDepth >= 5.2) {
    alerts.push({
      id: 'depth-critical',
      level: 'critical',
      metric: '峰值水深严重超警',
      value: `${stats.maxDepth.toFixed(2)} m`,
      threshold: '5.20 m',
      location: '中央湖盆深槽区',
      time: timeLabel,
      message: '洪峰水位突破防洪保证水位，请立即启动泄洪调度'
    })
  } else if (stats.maxDepth >= 3.8) {
    alerts.push({
      id: 'depth-warning',
      level: 'warning',
      metric: '峰值水深超警戒线',
      value: `${stats.maxDepth.toFixed(2)} m`,
      threshold: '3.80 m',
      location: '中央主河道断面',
      time: timeLabel,
      message: '河道水位持续上涨，低洼滩地出现漫溢风险'
    })
  }

  if (stats.submergedRatio >= 55) {
    alerts.push({
      id: 'submerged-critical',
      level: 'critical',
      metric: '淹没面积占比超限',
      value: `${stats.submergedRatio.toFixed(1)} %`,
      threshold: '55.0 %',
      location: '南北两侧低洼岸坡',
      time: timeLabel,
      message: '水域淹没边界大幅外扩，沿岸监测点存在进水风险'
    })
  } else if (stats.submergedRatio >= 38) {
    alerts.push({
      id: 'submerged-warning',
      level: 'warning',
      metric: '淹没范围显著扩大',
      value: `${stats.submergedRatio.toFixed(1)} %`,
      threshold: '38.0 %',
      location: '河道弯道浅滩带',
      time: timeLabel,
      message: '水面覆盖率偏高，需密切关注下游行洪能力'
    })
  }

  if (stats.maxConcentration >= 48) {
    alerts.push({
      id: 'conc-critical',
      level: 'critical',
      metric: '污染物浓度重度超标',
      value: `${stats.maxConcentration.toFixed(1)} mg/L`,
      threshold: '48.0 mg/L',
      location: '西北排污口及下游羽流区',
      time: timeLabel,
      message: '高浓度污染团沿主河道快速扩散，建议紧急截污控源'
    })
  } else if (stats.maxConcentration >= 26) {
    alerts.push({
      id: 'conc-warning',
      level: 'warning',
      metric: '污染物浓度中度预警',
      value: `${stats.maxConcentration.toFixed(1)} mg/L`,
      threshold: '26.0 mg/L',
      location: '左上岸边排污口附近',
      time: timeLabel,
      message: '排污口周边水体呈黄/橙色热力异常，扩散带逐步拉长'
    })
  }

  if (radarRaw.cod >= 40) {
    alerts.push({
      id: 'cod-critical',
      level: 'critical',
      metric: 'COD 劣 V 类超标',
      value: `${radarRaw.cod} mg/L`,
      threshold: '40.0 mg/L',
      location: '中游水质监测浮标 #02',
      time: timeLabel,
      message: '化学需氧量显著高于地表水 V 类标准限值'
    })
  } else if (radarRaw.cod >= 28) {
    alerts.push({
      id: 'cod-warning',
      level: 'warning',
      metric: 'COD 指标偏高',
      value: `${radarRaw.cod} mg/L`,
      threshold: '28.0 mg/L',
      location: '中游水质监测浮标 #02',
      time: timeLabel,
      message: '有机污染负荷上升，建议加密采样频次'
    })
  }

  if (radarRaw.ammoniaNitrogen >= 2.0) {
    alerts.push({
      id: 'nh3-critical',
      level: 'critical',
      metric: '氨氮浓度重度超标',
      value: `${radarRaw.ammoniaNitrogen} mg/L`,
      threshold: '2.00 mg/L',
      location: '排污口下游 800m 断面',
      time: timeLabel,
      message: '氨氮超标易诱发水体黑臭及生态毒理风险'
    })
  } else if (radarRaw.ammoniaNitrogen >= 1.2) {
    alerts.push({
      id: 'nh3-warning',
      level: 'warning',
      metric: '氨氮浓度预警',
      value: `${radarRaw.ammoniaNitrogen} mg/L`,
      threshold: '1.20 mg/L',
      location: '排污口下游 800m 断面',
      time: timeLabel,
      message: '氨氮指标超过 III 类水体警戒值'
    })
  }

  if (radarRaw.dissolvedOxygen <= 4.5) {
    alerts.push({
      id: 'do-warning',
      level: 'warning',
      metric: '溶解氧偏低预警',
      value: `${radarRaw.dissolvedOxygen} mg/L`,
      threshold: '4.50 mg/L',
      location: '湖心深水观测站',
      time: timeLabel,
      message: '污染物耗氧导致局部溶解氧下降，需关注水生态安全'
    })
  }

  if (alerts.length === 0) {
    alerts.push({
      id: 'system-normal',
      level: 'info',
      metric: '流域水情水质正常',
      value: '达标',
      threshold: 'III 类标准',
      location: '全流域网格',
      time: timeLabel,
      message: '当前水位与污染物扩散均处于安全可控阈值内'
    })
  }

  return alerts
}

/**
 * 预测水体水位场、污染物浓度场及统计分析结果
 *
 * @param {Object} params
 * @param {number} params.rainfall  - 降雨强度 (0 ~ 100 mm/h)
 * @param {number} params.pollution - 排污量 (0 ~ 100 %)
 * @param {number} params.timeStep  - 时间步 (0 ~ 24 h)
 * @param {number|null} [params.doOverrideMgL] - 后端 XGBoost 反演的溶解氧预测 (mg/L)，
 *   传入则替换雷达图 DO 指标；缺省/离线时回退到本地经验公式
 * @returns {{
 *   gridSize: number,
 *   waterLevelMatrix: Float32Array,
 *   concentrationMatrix: Float32Array,
 *   stats: Object,
 *   timeSeries: Array,
 *   radarData: Object,
 *   alerts: Array
 * }}
 */
export function predictWaterField({ rainfall = 45, pollution = 60, timeStep = 8, doOverrideMgL = null } = {}) {
  const safeRain = Math.max(0, Math.min(100, Number(rainfall) || 0))
  const safePol = Math.max(0, Math.min(100, Number(pollution) || 0))
  const safeTime = Math.max(0, Math.min(24, Number(timeStep) || 0))

  const terrainMatrix = getTerrainMatrix()
  const totalCells = GRID_SIZE * GRID_SIZE
  const waterLevelMatrix = new Float32Array(totalCells)
  const concentrationMatrix = new Float32Array(totalCells)

  const baseWaterLevel = computeBaseWaterLevel(safeRain, safeTime)
  const rainNorm = safeRain / 100
  const polNorm = safePol / 100

  // 构造沿河道下游迁移的多团高斯对流-扩散核（模拟连续排污羽流）
  const outletS = 0.22
  const flowSpeed = 0.015 + 0.018 * rainNorm // 每小时沿程推进距离
  const maxTravel = Math.min(0.72, flowSpeed * (safeTime + 0.8))
  const puffCount = 7
  const puffs = []

  if (polNorm > 0.005) {
    for (let k = 0; k < puffCount; k++) {
      const frac = k / (puffCount - 1)
      const s = outletS + maxTravel * frac
      const pos = getChannelCenter(Math.min(0.98, s))
      // 越往下游扩散半径越大、中心浓度略衰减
      const age = frac * Math.max(0.8, safeTime)
      const sigma = 0.048 + 0.014 * Math.sqrt(age + 0.4) + 0.085 * frac + 0.025 * rainNorm
      const dilution = 1 / (1 + 0.32 * rainNorm * frac)
      const weight = polNorm * Math.exp(-0.55 * frac) * dilution * (0.52 + 0.48 * Math.min(1, safeTime / 6))
      puffs.push({
        u: pos.u,
        v: pos.v,
        invTwoSigma2: 1 / (2 * sigma * sigma),
        weight
      })
    }
  }

  let submergedCount = 0
  let pollutedCount = 0
  let maxDepth = 0
  let waterLevelSum = 0
  let maxConcNorm = 0

  for (let row = 0; row < GRID_SIZE; row++) {
    const v = row / (GRID_SIZE - 1)
    for (let col = 0; col < GRID_SIZE; col++) {
      const u = col / (GRID_SIZE - 1)
      const idx = row * GRID_SIZE + col
      const terrainH = terrainMatrix[idx]

      // 沿河道自左上向右下存在轻微水面比降（上游略高于下游）
      const hydraulicSlope = (0.5 - 0.5 * (u + v)) * (0.28 + 0.35 * rainNorm)
      const localWaveOffset =
        0.06 * Math.sin(u * 6.0 + safeTime * 0.4) * Math.cos(v * 5.0 - safeTime * 0.3)
      const waterH = Math.max(
        TERRAIN_CONFIG.minWaterLevel,
        Math.min(TERRAIN_CONFIG.maxWaterLevel, baseWaterLevel + hydraulicSlope + localWaveOffset)
      )

      waterLevelMatrix[idx] = waterH

      const depth = waterH - terrainH
      const isWet = depth > 0.02

      // 计算污染物浓度（在湿润区及岸线外扩小缓冲带内计算，保证着色器双线性采样平滑）
      let conc = 0
      if (puffs.length > 0 && depth > -0.35) {
        let sumVal = 0
        let maxVal = 0
        for (let k = 0; k < puffs.length; k++) {
          const p = puffs[k]
          const du = u - p.u
          const dv = v - p.v
          const val = p.weight * Math.exp(-(du * du + dv * dv) * p.invTwoSigma2)
          sumVal += val
          if (val > maxVal) maxVal = val
        }
        // 结合主羽峰与沿程叠加，避免低排污量下多团重叠导致过度饱和
        const rawPlume = 0.65 * maxVal + 0.14 * sumVal
        conc = 1 - Math.exp(-1.45 * rawPlume)
        // 极浅岸边轻微衰减
        if (depth < 0.2) {
          conc *= Math.max(0.25, (depth + 0.35) / 0.55)
        }
      }

      concentrationMatrix[idx] = conc

      if (isWet) {
        submergedCount++
        waterLevelSum += waterH
        if (depth > maxDepth) maxDepth = depth
        if (conc > maxConcNorm) maxConcNorm = conc
        if (conc >= 0.42) pollutedCount++
      }
    }
  }

  const submergedRatio = (submergedCount / totalCells) * 100
  const pollutedAreaRatio = submergedCount > 0 ? (pollutedCount / submergedCount) * 100 : 0
  const avgWaterLevel = submergedCount > 0 ? waterLevelSum / submergedCount : baseWaterLevel
  const maxConcentration = maxConcNorm * TERRAIN_CONFIG.maxConcentrationScaleMgL

  let riskLevel = 'normal'
  if (maxDepth >= 5.2 || submergedRatio >= 55 || maxConcentration >= 48) {
    riskLevel = 'critical'
  } else if (maxDepth >= 3.8 || submergedRatio >= 38 || maxConcentration >= 26) {
    riskLevel = 'warning'
  }

  const stats = {
    maxDepth: Number(maxDepth.toFixed(2)),
    avgWaterLevel: Number(avgWaterLevel.toFixed(2)),
    submergedRatio: Number(submergedRatio.toFixed(1)),
    maxConcentration: Number(maxConcentration.toFixed(1)),
    pollutedAreaRatio: Number(pollutedAreaRatio.toFixed(1)),
    riskLevel
  }

  const timeSeries = buildTimeSeries(safeRain, safePol, terrainMatrix)
  const radarData = buildRadarData(safeRain, safePol, safeTime, stats, doOverrideMgL)
  const alerts = buildAlerts(stats, radarData.raw, safeTime)

  return {
    gridSize: GRID_SIZE,
    waterLevelMatrix,
    concentrationMatrix,
    stats,
    timeSeries,
    radarData,
    alerts
  }
}
