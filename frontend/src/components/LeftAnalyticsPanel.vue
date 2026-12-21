<template>
  <div class="left-panel-wrapper">
    <!-- 折叠态：边缘展开按钮 -->
    <button
      v-if="collapsed"
      type="button"
      class="panel-expand-pill left-expand-pill"
      aria-label="展开左侧分析图表"
      @click="$emit('toggle-collapse')"
    >
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
        <path d="M9 18l6-6-6-6" />
      </svg>
      <span>展开图表</span>
    </button>

    <!-- 展开态：毛玻璃分析面板 -->
    <aside class="left-panel" :class="{ 'is-collapsed': collapsed }" :aria-hidden="collapsed">
      <!-- 图表一：实时平均水位与峰值水深变化折线图 -->
      <section class="glass-panel chart-card">
        <div class="panel-header">
          <span class="panel-title">水位与峰值水深过程线</span>
          <div class="panel-header-actions">
            <span class="panel-badge">T = {{ currentHourLabel }}</span>
            <button
              type="button"
              class="panel-collapse-btn"
              title="收起左侧图表"
              aria-label="收起左侧图表"
              @click="$emit('toggle-collapse')"
            >
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2">
                <path d="M15 18l-6-6 6-6" />
              </svg>
              <span>收起</span>
            </button>
          </div>
        </div>
        <div ref="lineChartRef" class="chart-box line-chart-box"></div>
      </section>

      <!-- 图表二：当前水域各项指标雷达图 -->
      <section class="glass-panel chart-card">
        <div class="panel-header">
          <span class="panel-title">当前水域水质综合雷达</span>
          <span class="panel-badge">5 项关键指标</span>
        </div>
        <div ref="radarChartRef" class="chart-box radar-chart-box"></div>

        <div class="radar-metrics-strip">
          <div
            v-for="ind in radarData.indicators"
            :key="ind.name"
            class="metric-chip"
          >
            <span class="chip-name">{{ ind.name.replace(' 偏离度', '') }}</span>
            <span class="chip-val">
              {{ ind.raw }}<small v-if="ind.unit"> {{ ind.unit }}</small>
            </span>
          </div>
        </div>
      </section>
    </aside>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  timeSeries: {
    type: Array,
    required: true
  },
  timeStep: {
    type: Number,
    required: true
  },
  radarData: {
    type: Object,
    required: true
  },
  collapsed: {
    type: Boolean,
    default: false
  }
})

defineEmits(['toggle-collapse'])

const lineChartRef = ref(null)
const radarChartRef = ref(null)

let lineChart = null
let radarChart = null
let resizeTimer = null

const currentHourLabel = computed(() => `${props.timeStep.toFixed(1)}h`)

function interpolateAt(timeStep, field) {
  const series = props.timeSeries
  if (!series?.length) return 0
  const maxIdx = series.length - 1
  const t = Math.max(0, Math.min(maxIdx, timeStep))
  const i0 = Math.floor(t)
  const i1 = Math.min(maxIdx, Math.ceil(t))
  const f = t - i0
  const v0 = series[i0][field]
  const v1 = series[i1][field]
  return Number((v0 + (v1 - v0) * f).toFixed(2))
}

function renderLineChart() {
  if (!lineChart || !props.timeSeries?.length) return

  const avgPoints = props.timeSeries.map((d) => [d.hour, d.avgWaterLevel])
  const peakPoints = props.timeSeries.map((d) => [d.hour, d.peakDepth])

  const clampedT = Math.max(0, Math.min(24, props.timeStep))
  const curAvg = interpolateAt(clampedT, 'avgWaterLevel')
  const curPeak = interpolateAt(clampedT, 'peakDepth')

  lineChart.setOption(
    {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(8, 19, 38, 0.92)',
        borderColor: 'rgba(56, 189, 248, 0.45)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
        axisPointer: {
          type: 'line',
          lineStyle: { color: '#38bdf8', type: 'dashed' }
        },
        formatter: (params) => {
          if (!params?.length) return ''
          const hour = Number(params[0].value[0]).toFixed(0)
          const rows = params
            .map(
              (p) =>
                `<div style="display:flex;justify-content:space-between;gap:14px;">
                  <span style="color:${p.color}">● ${p.seriesName}</span>
                  <strong style="color:#f8fafc">${Number(p.value[1]).toFixed(2)} m</strong>
                </div>`
            )
            .join('')
          return `<div style="font-weight:600;margin-bottom:4px;color:#cbd5e1">T = ${hour}h</div>${rows}`
        }
      },
      legend: {
        top: 0,
        right: 4,
        itemWidth: 12,
        itemHeight: 8,
        textStyle: { color: '#94a3b8', fontSize: 11 }
      },
      grid: {
        top: 32,
        left: 36,
        right: 16,
        bottom: 24
      },
      xAxis: {
        type: 'value',
        min: 0,
        max: 24,
        interval: 4,
        axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.25)' } },
        splitLine: { show: false },
        axisLabel: { color: '#94a3b8', fontSize: 10, formatter: '{value}h' }
      },
      yAxis: {
        type: 'value',
        name: 'm',
        nameTextStyle: { color: '#64748b', fontSize: 10, padding: [0, 22, 0, 0] },
        splitLine: { lineStyle: { color: 'rgba(56, 189, 248, 0.1)', type: 'dashed' } },
        axisLabel: { color: '#94a3b8', fontSize: 10 }
      },
      series: [
        {
          name: '平均水位',
          type: 'line',
          smooth: true,
          showSymbol: false,
          animation: false,
          data: avgPoints,
          lineStyle: { width: 2.2, color: '#38bdf8' },
          itemStyle: { color: '#38bdf8' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(56, 189, 248, 0.34)' },
              { offset: 1, color: 'rgba(56, 189, 248, 0.02)' }
            ])
          },
          markLine: {
            silent: true,
            symbol: ['none', 'none'],
            animation: false,
            lineStyle: {
              color: '#fbbf24',
              width: 1.5,
              type: 'dashed'
            },
            label: {
              show: true,
              formatter: `当前 ${clampedT.toFixed(1)}h`,
              color: '#fde68a',
              fontSize: 10,
              backgroundColor: 'rgba(15, 23, 42, 0.88)',
              padding: [2, 5],
              borderRadius: 4
            },
            data: [{ xAxis: clampedT }]
          },
          markPoint: {
            animation: false,
            symbol: 'circle',
            symbolSize: 9,
            itemStyle: {
              color: '#38bdf8',
              borderColor: '#ffffff',
              borderWidth: 2,
              shadowBlur: 10,
              shadowColor: '#38bdf8'
            },
            label: { show: false },
            data: [{ coord: [clampedT, curAvg] }]
          }
        },
        {
          name: '峰值水深',
          type: 'line',
          smooth: true,
          showSymbol: false,
          animation: false,
          data: peakPoints,
          lineStyle: { width: 2.2, color: '#2dd4bf' },
          itemStyle: { color: '#2dd4bf' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(45, 212, 191, 0.28)' },
              { offset: 1, color: 'rgba(45, 212, 191, 0.02)' }
            ])
          },
          markPoint: {
            animation: false,
            symbol: 'circle',
            symbolSize: 9,
            itemStyle: {
              color: '#2dd4bf',
              borderColor: '#ffffff',
              borderWidth: 2,
              shadowBlur: 10,
              shadowColor: '#2dd4bf'
            },
            label: { show: false },
            data: [{ coord: [clampedT, curPeak] }]
          }
        }
      ]
    },
    true
  )
}

function renderRadarChart() {
  if (!radarChart || !props.radarData?.indicators?.length) return

  const indicators = props.radarData.indicators.map((item) => ({
    name: item.name.replace(' 偏离度', ''),
    max: item.max
  }))

  radarChart.setOption(
    {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(8, 19, 38, 0.94)',
        borderColor: 'rgba(56, 189, 248, 0.45)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
        formatter: () => {
          const rows = props.radarData.indicators
            .map(
              (ind) =>
                `<div style="display:flex;justify-content:space-between;gap:14px;">
                  <span style="color:#94a3b8">${ind.name}</span>
                  <strong style="color:#38bdf8">${ind.raw} ${ind.unit}</strong>
                </div>`
            )
            .join('')
          return `<div style="font-weight:600;margin-bottom:4px;color:#f8fafc">当前水域监测指标</div>${rows}`
        }
      },
      radar: {
        radius: '64%',
        center: ['50%', '52%'],
        splitNumber: 4,
        axisName: {
          color: '#cbd5e1',
          fontSize: 11
        },
        splitLine: {
          lineStyle: { color: 'rgba(56, 189, 248, 0.18)' }
        },
        splitArea: {
          areaStyle: {
            color: ['rgba(15, 23, 42, 0.35)', 'rgba(30, 58, 138, 0.14)']
          }
        },
        axisLine: {
          lineStyle: { color: 'rgba(56, 189, 248, 0.24)' }
        },
        indicator: indicators
      },
      series: [
        {
          type: 'radar',
          animationDurationUpdate: 220,
          symbol: 'circle',
          symbolSize: 6,
          data: [
            {
              value: props.radarData.values,
              name: '当前水质指数',
              lineStyle: { color: '#38bdf8', width: 2 },
              itemStyle: { color: '#2dd4bf', borderColor: '#fff', borderWidth: 1.5 },
              areaStyle: {
                color: new echarts.graphic.RadialGradient(0.5, 0.5, 0.9, [
                  { offset: 0, color: 'rgba(45, 212, 191, 0.15)' },
                  { offset: 1, color: 'rgba(56, 189, 248, 0.48)' }
                ])
              }
            }
          ]
        }
      ]
    },
    true
  )
}

function handleResize() {
  lineChart?.resize()
  radarChart?.resize()
}

onMounted(() => {
  if (lineChartRef.value) {
    lineChart = echarts.init(lineChartRef.value)
  }
  if (radarChartRef.value) {
    radarChart = echarts.init(radarChartRef.value)
  }
  renderLineChart()
  renderRadarChart()
  window.addEventListener('resize', handleResize)
})

watch(
  () => [props.timeSeries, props.timeStep],
  () => {
    renderLineChart()
  },
  { deep: false }
)

watch(
  () => props.radarData,
  () => {
    renderRadarChart()
  },
  { deep: false }
)

watch(
  () => props.collapsed,
  (isCollapsed) => {
    if (!isCollapsed) {
      nextTick(() => {
        if (resizeTimer) clearTimeout(resizeTimer)
        resizeTimer = setTimeout(() => {
          handleResize()
          renderLineChart()
          renderRadarChart()
        }, 260)
      })
    }
  }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (resizeTimer) clearTimeout(resizeTimer)
  lineChart?.dispose()
  radarChart?.dispose()
})
</script>

<style scoped>
.left-panel-wrapper {
  position: fixed;
  top: 84px;
  left: 16px;
  bottom: 106px;
  z-index: 15;
  pointer-events: none;
}

.left-expand-pill {
  position: absolute;
  top: 0;
  left: 0;
}

.left-panel {
  width: 332px;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 12px;
  pointer-events: none;
  transform: translateX(0);
  opacity: 1;
  transition: transform 240ms ease-out, opacity 220ms ease-out;
}

.left-panel.is-collapsed {
  transform: translateX(-115%);
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
}

.chart-card {
  pointer-events: auto;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

.is-collapsed .chart-card {
  pointer-events: none;
}

.chart-box {
  width: 100%;
  flex: 1;
  min-height: 145px;
}

.radar-metrics-strip {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 5px;
  margin-top: 6px;
  padding-top: 8px;
  border-top: 1px solid rgba(56, 189, 248, 0.12);
}

.metric-chip {
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(56, 189, 248, 0.15);
  border-radius: 7px;
  padding: 4px 2px;
  text-align: center;
}

.chip-name {
  display: block;
  font-size: 10px;
  color: #94a3b8;
  line-height: 1.2;
}

.chip-val {
  display: block;
  font-size: 11px;
  font-weight: 600;
  color: #e0f2fe;
  margin-top: 2px;
  font-variant-numeric: tabular-nums;
}

.chip-val small {
  font-size: 9px;
  color: #64748b;
  font-weight: 400;
}

@media (max-width: 1100px) {
  .left-panel {
    width: 284px;
  }
}

@media (max-width: 768px) {
  .left-panel-wrapper {
    top: 78px;
    bottom: 72px;
  }
  .left-panel {
    width: min(300px, calc(100vw - 32px));
  }
}
</style>
