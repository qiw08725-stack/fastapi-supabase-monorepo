<template>
  <aside class="left-panel">
    <!-- 图表一：实时平均水位与峰值水深变化折线图 -->
    <section class="glass-panel chart-card">
      <div class="panel-header">
        <span class="panel-title">水位与峰值水深过程线</span>
        <span class="panel-badge">T = {{ currentHourLabel }}</span>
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
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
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
  }
})

const lineChartRef = ref(null)
const radarChartRef = ref(null)

let lineChart = null
let radarChart = null

const currentHourLabel = computed(() => `${props.timeStep.toFixed(props.timeStep % 1 === 0 ? 0 : 1)}h`)

function renderLineChart() {
  if (!lineChart || !props.timeSeries?.length) return

  const hours = props.timeSeries.map((d) => `${d.hour}h`)
  const avgLevels = props.timeSeries.map((d) => d.avgWaterLevel)
  const peakDepths = props.timeSeries.map((d) => d.peakDepth)

  const currentIdx = Math.max(0, Math.min(props.timeSeries.length - 1, Math.round(props.timeStep)))
  const currentPoint = props.timeSeries[currentIdx]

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
        right: 14,
        bottom: 24
      },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: hours,
        axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.25)' } },
        axisLabel: { color: '#94a3b8', fontSize: 10, interval: 3 }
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
          data: avgLevels,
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
              formatter: `当前 ${currentIdx}h`,
              color: '#fde68a',
              fontSize: 10,
              backgroundColor: 'rgba(15, 23, 42, 0.85)',
              padding: [2, 5],
              borderRadius: 4
            },
            data: [{ xAxis: currentIdx }]
          },
          markPoint: {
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
            data: [{ coord: [currentIdx, currentPoint.avgWaterLevel] }]
          }
        },
        {
          name: '峰值水深',
          type: 'line',
          smooth: true,
          showSymbol: false,
          data: peakDepths,
          lineStyle: { width: 2.2, color: '#2dd4bf' },
          itemStyle: { color: '#2dd4bf' },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(45, 212, 191, 0.28)' },
              { offset: 1, color: 'rgba(45, 212, 191, 0.02)' }
            ])
          },
          markPoint: {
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
            data: [{ coord: [currentIdx, currentPoint.peakDepth] }]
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

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  lineChart?.dispose()
  radarChart?.dispose()
})
</script>

<style scoped>
.left-panel {
  position: fixed;
  top: 84px;
  left: 16px;
  bottom: 106px;
  width: 332px;
  z-index: 15;
  display: flex;
  flex-direction: column;
  gap: 12px;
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

.chart-box {
  width: 100%;
  flex: 1;
  min-height: 155px;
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
    width: 280px;
  }
}
</style>
