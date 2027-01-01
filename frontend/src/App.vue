<template>
  <main class="dashboard-root">
    <!-- 底层 100vw × 100vh Three.js 3D 水体溶解氧反演画布 -->
    <WaterScene3D
      ref="sceneRef"
      :water-level-matrix="simulation.waterLevelMatrix"
      :concentration-matrix="simulation.concentrationMatrix"
      :show-heatmap="showHeatmap"
      :show-wireframe="showWireframe"
      :left-collapsed="leftCollapsed"
      :bottom-collapsed="bottomCollapsed"
    />

    <!-- 顶部悬浮标题栏与状态指示 -->
    <TopHeader
      :is-playing="isPlaying"
      :risk-level="simulation.stats.riskLevel"
      @reset-camera="handleResetCamera"
    />

    <!-- 左侧悬浮毛玻璃面板：水位过程线 + 水质雷达图（支持折叠） -->
    <LeftAnalyticsPanel
      :time-series="chartState.timeSeries"
      :time-step="chartState.timeStep"
      :radar-data="chartState.radarData"
      :collapsed="leftCollapsed"
      @toggle-collapse="leftCollapsed = !leftCollapsed"
    />

    <!-- 右侧悬浮毛玻璃面板：核心指标卡片 + 超标预警滚动列表（支持折叠） -->
    <RightMonitorPanel
      :stats="simulation.stats"
      :alerts="simulation.alerts"
      :collapsed="rightCollapsed"
      @toggle-collapse="rightCollapsed = !rightCollapsed"
    />

    <!-- 东海 DO 历史观测数据面板（可折叠） -->
    <OceanDoPanel
      :collapsed="oceanDoCollapsed"
      :infer-month="currentInferMonth"
      :do-mgL="doOverrideMgL"
      @toggle-collapse="oceanDoCollapsed = !oceanDoCollapsed"
    />

    <!-- 底部悬浮控制条：参数滑块 + 时间轴播放 + 图层开关（支持折叠为紧凑条） -->
    <BottomControlBar
      :rainfall="rainfall"
      :pollution="pollution"
      :time-step="timeStep"
      :is-playing="isPlaying"
      :show-heatmap="showHeatmap"
      :show-wireframe="showWireframe"
      :collapsed="bottomCollapsed"
      @update:rainfall="onRainfallChange"
      @update:pollution="onPollutionChange"
      @update:time-step="onTimeStepChange"
      @update:show-heatmap="showHeatmap = $event"
      @update:show-wireframe="showWireframe = $event"
      @toggle-play="togglePlay"
      @reset-params="handleResetParams"
      @toggle-collapse="bottomCollapsed = !bottomCollapsed"
    />
  </main>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import WaterScene3D from '@/components/WaterScene3D.vue'
import TopHeader from '@/components/TopHeader.vue'
import LeftAnalyticsPanel from '@/components/LeftAnalyticsPanel.vue'
import RightMonitorPanel from '@/components/RightMonitorPanel.vue'
import OceanDoPanel from '@/components/OceanDoPanel.vue'
import BottomControlBar from '@/components/BottomControlBar.vue'
import {
  DEFAULT_PARAMS,
  GRID_SIZE,
  predictWaterField
} from '@/services/waterModelApi'
import { fetchDoInference, fetchDoGrid } from '@/services/oceanDoApi'
import { debounce, throttle } from '@/utils/debounce'

/* ================== 可调交互与响应式常量 ================== */
/** 自动播放推进速度（小时/秒），建议 0.6 ~ 0.8 */
const PLAYBACK_HOURS_PER_SEC = 0.7
/** 3D 水体 DataTexture 与核心统计更新节流间隔（ms），保证拖动跟手 */
const WATER_FIELD_THROTTLE_MS = 40
/** 手动拖动滑块时 ECharts 图表重绘防抖间隔（ms） */
const CHART_DEBOUNCE_MS = 135
/** 自动播放时 ECharts 高亮游标与雷达图节流间隔（ms） */
const PLAYBACK_CHART_THROTTLE_MS = 120
/** 小屏自动折叠断点（宽度 / 高度） */
const COMPACT_WIDTH_BREAKPOINT = 1024
const COMPACT_HEIGHT_BREAKPOINT = 680

function isCompactViewport() {
  if (typeof window === 'undefined') return false
  return (
    window.innerWidth <= COMPACT_WIDTH_BREAKPOINT ||
    window.innerHeight <= COMPACT_HEIGHT_BREAKPOINT
  )
}

const sceneRef = ref(null)

// 模拟核心参数（启动默认：降雨 45 mm/h、低氧输入 60%、时间步 8 h）
const rainfall = ref(DEFAULT_PARAMS.rainfall)
const pollution = ref(DEFAULT_PARAMS.pollution)
const timeStep = ref(DEFAULT_PARAMS.timeStep)

// 后端 XGBoost 反演的溶解氧预测 (mg/L)。null 时回退到本地经验公式。
// 固定取东海陆架中心点（125°E, 28°N, 水深 30m 代表陆架观测）做预测。
const doOverrideMgL = ref(null)
const DO_INFER_POINT = { longitude: 125.0, latitude: 28.0, depth: 30.0 }
// 当前用于预测的月份（由 timeStep 映射得到），供 OceanDoPanel 展示
const currentInferMonth = ref(new Date().getMonth() + 1)

/**
 * 把日内时间步（0~24h）映射到月份（1~12月）。
 * timeStep 是物理模型的日内演进时间，但模型训练时 month 是重要特征，
 * 因此把时间滑块映射到月份，让拖动 timeStep 能驱动 DO 预测随季节变化。
 */
function monthFromTimeStep(ts) {
  // 0~24h 等分映射到 1~12月
  return Math.min(12, Math.max(1, Math.floor(ts / 2) + 1))
}

// 图层开关与播放状态
const showHeatmap = ref(true)
const showWireframe = ref(false)
const isPlaying = ref(false)
// 面板折叠状态（小屏或矮窗口默认折叠，宽屏默认展开）
let lastCompactState = isCompactViewport()
const leftCollapsed = ref(lastCompactState)
const rightCollapsed = ref(lastCompactState)
const bottomCollapsed = ref(lastCompactState)
// 东海 DO 数据面板：宽屏默认展开，小屏自动折叠
const oceanDoCollapsed = ref(lastCompactState)

// 初始化预测结果
const initialResult = predictWaterField({
  rainfall: rainfall.value,
  pollution: pollution.value,
  timeStep: timeStep.value,
  doOverrideMgL: doOverrideMgL.value
})

// 3D 水场与右侧 KPI 数据（高频节流更新）
const simulation = shallowRef(initialResult)

// 左侧 ECharts 图表数据（与 3D 解耦，防抖/较低频率节流更新）
const chartState = shallowRef({
  timeSeries: initialResult.timeSeries,
  radarData: initialResult.radarData,
  timeStep: timeStep.value
})

function syncWaterField() {
  const result = predictWaterField({
    rainfall: rainfall.value,
    pollution: pollution.value,
    timeStep: timeStep.value,
    doOverrideMgL: doOverrideMgL.value
  })
  simulation.value = result
  return result
}

function syncChartsFromResult(result) {
  chartState.value = {
    timeSeries: result.timeSeries,
    radarData: result.radarData,
    timeStep: timeStep.value
  }
}

function runAllImmediate() {
  const result = syncWaterField()
  syncChartsFromResult(result)
}

/**
 * 异步调用后端 XGBoost 反演接口，用真实 ML 预测值覆盖本地经验公式的 DO 指标。
 * 模型输入：固定点位 + 传入的 month/timeStep。
 * 请求失败时静默回退到本地经验公式（doOverrideMgL 保持 null）。
 */
async function refreshDoInference(month) {
  try {
    const { doValueMgL } = await fetchDoInference({
      longitude: DO_INFER_POINT.longitude,
      latitude: DO_INFER_POINT.latitude,
      depth: DO_INFER_POINT.depth,
      month: month,
      year: new Date().getFullYear()
    })
    doOverrideMgL.value = doValueMgL
    currentInferMonth.value = month

    // 先刷新水场与图表（生成基础矩阵）
    const result = syncWaterField()
    syncChartsFromResult(result)

    // 拉取真实 DO 网格矩阵，覆盖 3D 海面着色（不再用前端假公式）
    try {
      const grid = await fetchDoGrid({
        lon_min: 122.0, lon_max: 128.0,
        lat_min: 26.0, lat_max: 32.0,
        depth: DO_INFER_POINT.depth,
        month: month,
        year: new Date().getFullYear(),
        grid_size: 32
      })
      applyDoGridToSimulation(grid)
      // 覆盖完矩阵内容后，复制一份新 Float32Array，强制 shallowRef + prop watcher 重渲染
      simulation.value = {
        ...simulation.value,
        concentrationMatrix: simulation.value.concentrationMatrix.slice()
      }
    } catch (gridErr) {
      console.warn('[DO grid] fallback to synthetic field:', gridErr)
    }
  } catch (err) {
    // 后端不可达：保留本地经验公式，不打断演示
    console.warn('[DO inference] fallback to local formula:', err)
  }
}

/**
 * 把后端返回的 32×32 DO 网格矩阵，归一化+双线性重采样到 128×128，
 * 直接覆盖 simulation.concentrationMatrix，让 3D 海面颜色来自真实 XGBoost 输出。
 */
function applyDoGridToSimulation(grid) {
  if (!grid?.do_matrix?.length) return
  const srcN = grid.grid_size
  const dstN = GRID_SIZE
  const src = grid.do_matrix
  const doMin = grid.do_min
  const doMax = grid.do_max
  const range = Math.max(1e-6, doMax - doMin)

  // 取当前 simulation 的 concentrationMatrix（Float32Array, 128×128）
  const dst = simulation.value.concentrationMatrix
  if (!dst) return

  for (let row = 0; row < dstN; row++) {
    const v = row / (dstN - 1)
    // 映射到源网格的连续坐标
    const sf = v * (srcN - 1)
    const r0 = Math.floor(sf)
    const r1 = Math.min(srcN - 1, r0 + 1)
    const fy = sf - r0
    for (let col = 0; col < dstN; col++) {
      const u = col / (dstN - 1)
      const sx = u * (srcN - 1)
      const c0 = Math.floor(sx)
      const c1 = Math.min(srcN - 1, c0 + 1)
      const fx = sx - c0
      // 双线性插值
      const top = src[r0 * srcN + c0] * (1 - fx) + src[r0 * srcN + c1] * fx
      const bot = src[r1 * srcN + c0] * (1 - fx) + src[r1 * srcN + c1] * fx
      const doVal = top * (1 - fy) + bot * fy
      // 归一化到 [0,1]：DO 越高 → 数值越大（着色器里对应蓝绿青）
      dst[row * dstN + col] = (doVal - doMin) / range
    }
  }
}

/**
 * timeStep 变化时防抖触发 DO 重预测。
 * 拖动滑块时不会高频打后端，停止拖动 600ms 后才调用 /infer。
 */
const refreshDoInferenceDebounced = debounce(() => {
  refreshDoInference(monthFromTimeStep(timeStep.value))
}, 600)

const updateWaterFieldThrottled = throttle(() => {
  syncWaterField()
}, WATER_FIELD_THROTTLE_MS)

const updateChartsDebounced = debounce(() => {
  syncChartsFromResult(simulation.value)
}, CHART_DEBOUNCE_MS)

const updatePlaybackChartsThrottled = throttle(() => {
  syncChartsFromResult(simulation.value)
}, PLAYBACK_CHART_THROTTLE_MS)

function cancelPendingUpdates() {
  updateWaterFieldThrottled.cancel()
  updateChartsDebounced.cancel()
  updatePlaybackChartsThrottled.cancel()
}

function onRainfallChange(val) {
  rainfall.value = val
  updateWaterFieldThrottled()
  updateChartsDebounced()
}

function onPollutionChange(val) {
  pollution.value = val
  updateWaterFieldThrottled()
  updateChartsDebounced()
}

function onTimeStepChange(val) {
  timeStep.value = val
  updateWaterFieldThrottled()
  updateChartsDebounced()
  // 时间步变化 → 防抖触发 DO 重预测（月份随之变化）
  refreshDoInferenceDebounced()
}

// 连续浮点时间轴自动循环播放（requestAnimationFrame）
let playRafId = null
let lastFrameTime = 0

function playbackLoop(now) {
  if (!isPlaying.value) return

  const dt = Math.min(Math.max(0, (now - lastFrameTime) / 1000), 0.1)
  lastFrameTime = now

  const next = timeStep.value + dt * PLAYBACK_HOURS_PER_SEC
  if (next >= 24) {
    // 到达 24h 自动干净切回 0h，保持播放态持续循环
    timeStep.value = 0
    cancelPendingUpdates()
    runAllImmediate()
  } else {
    timeStep.value = next
    updateWaterFieldThrottled()
    updatePlaybackChartsThrottled()
  }

  playRafId = requestAnimationFrame(playbackLoop)
}

function stopPlay() {
  isPlaying.value = false
  if (playRafId !== null) {
    cancelAnimationFrame(playRafId)
    playRafId = null
  }
  updateWaterFieldThrottled.flush()
  updatePlaybackChartsThrottled.cancel()
  syncChartsFromResult(simulation.value)
}

function togglePlay() {
  if (isPlaying.value) {
    stopPlay()
    return
  }

  // 若恰好停在 24h 终点，点击播放立即从 0h 重新开始
  if (timeStep.value >= 24) {
    timeStep.value = 0
    cancelPendingUpdates()
    runAllImmediate()
  }

  isPlaying.value = true
  updateChartsDebounced.cancel()
  lastFrameTime = performance.now()
  playRafId = requestAnimationFrame(playbackLoop)
}

function handleResetParams() {
  stopPlay()
  cancelPendingUpdates()
  rainfall.value = DEFAULT_PARAMS.rainfall
  pollution.value = DEFAULT_PARAMS.pollution
  timeStep.value = DEFAULT_PARAMS.timeStep
  showHeatmap.value = true
  showWireframe.value = false
  runAllImmediate()
}

function handleResetCamera() {
  sceneRef.value?.resetCamera()
}

function handleWindowResize() {
  const compact = isCompactViewport()
  if (compact !== lastCompactState) {
    lastCompactState = compact
    leftCollapsed.value = compact
    rightCollapsed.value = compact
    bottomCollapsed.value = compact
    oceanDoCollapsed.value = compact
  }
}

function handleKeyDown(event) {
  if (event.code !== 'Space' || event.repeat || event.ctrlKey || event.metaKey || event.altKey) {
    return
  }

  const active = document.activeElement
  if (active) {
    const tag = active.tagName
    if (
      tag === 'INPUT' ||
      tag === 'TEXTAREA' ||
      tag === 'SELECT' ||
      tag === 'BUTTON' ||
      tag === 'A' ||
      active.isContentEditable
    ) {
      return
    }
  }

  event.preventDefault()
  togglePlay()
}

onMounted(() => {
  window.addEventListener('resize', handleWindowResize)
  window.addEventListener('keydown', handleKeyDown)
  // 挂载后异步拉取 XGBoost DO 反演预测值，替换本地经验公式
  // 初始月份由 timeStep 映射，而非固定取当前月
  refreshDoInference(monthFromTimeStep(timeStep.value))
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleWindowResize)
  window.removeEventListener('keydown', handleKeyDown)
  if (playRafId !== null) {
    cancelAnimationFrame(playRafId)
    playRafId = null
  }
  cancelPendingUpdates()
})
</script>

<style scoped>
.dashboard-root {
  position: relative;
  width: 100vw;
  height: 100vh;
  overflow: hidden;
}
</style>
