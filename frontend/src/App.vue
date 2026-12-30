<template>
  <main class="dashboard-root">
    <!-- 底层 100vw × 100vh Three.js 3D 水体演进与污染扩散画布 -->
    <WaterScene3D
      ref="sceneRef"
      :water-level-matrix="simulation.waterLevelMatrix"
      :concentration-matrix="simulation.concentrationMatrix"
      :show-heatmap="showHeatmap"
      :show-wireframe="showWireframe"
      :left-collapsed="leftCollapsed"
      :bottom-collapsed="bottomCollapsed"
    />

    <!-- 顶部悬浮标题栏、预设场景切换与状态指示 -->
    <TopHeader
      :scenarios="PRESET_SCENARIOS"
      :active-scenario-id="activeScenarioId"
      :is-playing="isPlaying"
      :risk-level="simulation.stats.riskLevel"
      @select-scenario="handleSelectScenario"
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
  PRESET_SCENARIOS,
  predictWaterField
} from '@/services/waterModelApi'
import { fetchDoInference } from '@/services/oceanDoApi'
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

// 模拟核心参数（启动默认：降雨 45 mm/h、排污 60%、时间步 8 h）
const rainfall = ref(DEFAULT_PARAMS.rainfall)
const pollution = ref(DEFAULT_PARAMS.pollution)
const timeStep = ref(DEFAULT_PARAMS.timeStep)

// 后端 XGBoost 反演的溶解氧预测 (mg/L)。null 时回退到本地经验公式。
// 固定取东海陆架中心点（125°E, 28°N, 水深 30m 代表陆架观测）做预测。
const doOverrideMgL = ref(null)
const DO_INFER_POINT = { longitude: 125.0, latitude: 28.0, depth: 30.0 }

// 图层开关与播放状态
const showHeatmap = ref(true)
const showWireframe = ref(false)
const isPlaying = ref(false)
const activeScenarioId = ref('')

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
 * 模型输入（经纬度/深度/月份/年份）不随滑块参数变化，故仅在挂载时拉取一次；
 * 请求失败时静默回退到本地经验公式（doOverrideMgL 保持 null）。
 */
async function refreshDoInference() {
  const now = new Date()
  try {
    const { doValueMgL } = await fetchDoInference({
      longitude: DO_INFER_POINT.longitude,
      latitude: DO_INFER_POINT.latitude,
      depth: DO_INFER_POINT.depth,
      month: now.getMonth() + 1,
      year: now.getFullYear()
    })
    doOverrideMgL.value = doValueMgL
    // 拿到真实预测后刷新雷达图与告警（低频，不阻塞高频水场）
    const result = syncWaterField()
    syncChartsFromResult(result)
  } catch (err) {
    // 后端不可达：保留本地经验公式，不打断演示
    console.warn('[DO inference] fallback to local formula:', err)
  }
}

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
  activeScenarioId.value = ''
  updateWaterFieldThrottled()
  updateChartsDebounced()
}

function onPollutionChange(val) {
  pollution.value = val
  activeScenarioId.value = ''
  updateWaterFieldThrottled()
  updateChartsDebounced()
}

function onTimeStepChange(val) {
  timeStep.value = val
  activeScenarioId.value = ''
  updateWaterFieldThrottled()
  updateChartsDebounced()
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

function handleSelectScenario(scenario) {
  stopPlay()
  cancelPendingUpdates()
  activeScenarioId.value = scenario.id
  rainfall.value = scenario.params.rainfall
  pollution.value = scenario.params.pollution
  timeStep.value = scenario.params.timeStep
  runAllImmediate()
}

function handleResetParams() {
  stopPlay()
  cancelPendingUpdates()
  activeScenarioId.value = ''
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
  refreshDoInference()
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
