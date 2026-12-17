<template>
  <main class="dashboard-root">
    <!-- 底层 100vw × 100vh Three.js 3D 水体演进与污染扩散画布 -->
    <WaterScene3D
      ref="sceneRef"
      :water-level-matrix="simulation.waterLevelMatrix"
      :concentration-matrix="simulation.concentrationMatrix"
      :show-heatmap="showHeatmap"
      :show-wireframe="showWireframe"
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

    <!-- 左侧悬浮毛玻璃面板：水位过程线 + 水质雷达图 -->
    <LeftAnalyticsPanel
      :time-series="simulation.timeSeries"
      :time-step="timeStep"
      :radar-data="simulation.radarData"
    />

    <!-- 右侧悬浮毛玻璃面板：核心指标卡片 + 超标预警滚动列表 -->
    <RightMonitorPanel
      :stats="simulation.stats"
      :alerts="simulation.alerts"
    />

    <!-- 底部悬浮控制条：参数滑块 + 时间轴播放 + 图层开关 -->
    <BottomControlBar
      :rainfall="rainfall"
      :pollution="pollution"
      :time-step="timeStep"
      :is-playing="isPlaying"
      :show-heatmap="showHeatmap"
      :show-wireframe="showWireframe"
      @update:rainfall="onRainfallChange"
      @update:pollution="onPollutionChange"
      @update:time-step="onTimeStepChange"
      @update:show-heatmap="showHeatmap = $event"
      @update:show-wireframe="showWireframe = $event"
      @toggle-play="togglePlay"
      @reset-params="handleResetParams"
    />
  </main>
</template>

<script setup>
import { onBeforeUnmount, ref, shallowRef } from 'vue'
import WaterScene3D from '@/components/WaterScene3D.vue'
import TopHeader from '@/components/TopHeader.vue'
import LeftAnalyticsPanel from '@/components/LeftAnalyticsPanel.vue'
import RightMonitorPanel from '@/components/RightMonitorPanel.vue'
import BottomControlBar from '@/components/BottomControlBar.vue'
import {
  DEFAULT_PARAMS,
  PRESET_SCENARIOS,
  predictWaterField
} from '@/services/waterModelApi'
import { debounce } from '@/utils/debounce'

const sceneRef = ref(null)

// 模拟核心参数（启动默认：降雨 45 mm/h、排污 60%、时间步 8 h）
const rainfall = ref(DEFAULT_PARAMS.rainfall)
const pollution = ref(DEFAULT_PARAMS.pollution)
const timeStep = ref(DEFAULT_PARAMS.timeStep)

// 图层开关与播放状态
const showHeatmap = ref(true)
const showWireframe = ref(false)
const isPlaying = ref(false)
const activeScenarioId = ref('')

// 使用 shallowRef 保存包含大 Float32Array 矩阵的预测结果，避免深层响应式代理造成性能损耗
const simulation = shallowRef(
  predictWaterField({
    rainfall: rainfall.value,
    pollution: pollution.value,
    timeStep: timeStep.value
  })
)

function runPredictionImmediate() {
  simulation.value = predictWaterField({
    rainfall: rainfall.value,
    pollution: pollution.value,
    timeStep: timeStep.value
  })
}

// 150ms 防抖处理：滑块高频拖动时同步更新 DataTexture 与 ECharts 图表，避免卡顿
const runPredictionDebounced = debounce(runPredictionImmediate, 150)

function onRainfallChange(val) {
  rainfall.value = val
  activeScenarioId.value = ''
  runPredictionDebounced()
}

function onPollutionChange(val) {
  pollution.value = val
  activeScenarioId.value = ''
  runPredictionDebounced()
}

function onTimeStepChange(val) {
  timeStep.value = val
  activeScenarioId.value = ''
  runPredictionDebounced()
}

// 时间轴自动推演播放控制
let playTimer = null

function stopPlay() {
  isPlaying.value = false
  if (playTimer !== null) {
    clearInterval(playTimer)
    playTimer = null
  }
}

function togglePlay() {
  if (isPlaying.value) {
    stopPlay()
    return
  }

  // 如果已在终点 24h，自动从 0h 重新开始演示
  if (timeStep.value >= 24) {
    timeStep.value = 0
    runPredictionImmediate()
  }

  isPlaying.value = true
  runPredictionDebounced.cancel()

  playTimer = setInterval(() => {
    const next = Number((timeStep.value + 0.5).toFixed(1))
    if (next > 24) {
      timeStep.value = 0
    } else {
      timeStep.value = next
    }
    runPredictionImmediate()
  }, 320)
}

function handleSelectScenario(scenario) {
  stopPlay()
  runPredictionDebounced.cancel()
  activeScenarioId.value = scenario.id
  rainfall.value = scenario.params.rainfall
  pollution.value = scenario.params.pollution
  timeStep.value = scenario.params.timeStep
  runPredictionImmediate()
}

function handleResetParams() {
  stopPlay()
  runPredictionDebounced.cancel()
  activeScenarioId.value = ''
  rainfall.value = DEFAULT_PARAMS.rainfall
  pollution.value = DEFAULT_PARAMS.pollution
  timeStep.value = DEFAULT_PARAMS.timeStep
  showHeatmap.value = true
  showWireframe.value = false
  runPredictionImmediate()
}

function handleResetCamera() {
  sceneRef.value?.resetCamera()
}

onBeforeUnmount(() => {
  stopPlay()
  runPredictionDebounced.cancel()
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
