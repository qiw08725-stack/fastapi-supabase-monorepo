<template>
  <div class="ocean-do-wrapper">
    <!-- 折叠态：边缘展开按钮 -->
    <button
      v-if="collapsed"
      type="button"
      class="panel-expand-pill ocean-expand-pill"
      aria-label="展开东海 DO 数据面板"
      @click="$emit('toggle-collapse')"
    >
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
        <path d="M9 18l6-6-6-6" />
      </svg>
      <span>DO 数据</span>
    </button>

    <!-- 展开态：毛玻璃面板 -->
    <aside class="ocean-panel" :class="{ 'is-collapsed': collapsed }" :aria-hidden="collapsed">
      <section class="glass-panel chart-card">
        <div class="panel-header">
          <span class="panel-title">东海溶解氧观测数据集</span>
          <div class="panel-header-actions">
            <span class="panel-badge">{{ stats ? `${formatNum(stats.total_rows)} 条` : '加载中' }}</span>
            <button
              type="button"
              class="panel-collapse-btn"
              title="收起面板"
              aria-label="收起面板"
              @click="$emit('toggle-collapse')"
            >
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2">
                <path d="M15 18l-6-6 6-6" />
              </svg>
              <span>收起</span>
            </button>
          </div>
        </div>

        <!-- 实时 ML 预测卡片（由 App.vue 随 timeStep 驱动） -->
        <div class="infer-card" v-if="!loading && !error">
          <div class="infer-header">
            <span class="infer-title">XGBoost 实时反演</span>
            <span class="infer-month">{{ inferMonth }} 月</span>
          </div>
          <div class="infer-value" :class="{ 'is-fallback': doMgL === null }">
            {{ doMgL === null ? '回退本地公式' : doMgL.toFixed(2) }}
            <span class="infer-unit">mg/L</span>
          </div>
          <div class="infer-hint">
            {{ doMgL === null ? '后端不可达' : '125°E, 28°N, 30m' }}
          </div>
        </div>

        <!-- 统计卡片 -->
        <div v-if="loading" class="state-msg">正在加载数据…</div>
        <div v-else-if="error" class="state-msg state-error">加载失败：{{ error }}</div>

        <template v-else-if="stats">
          <div class="stat-grid">
            <div class="stat-cell">
              <div class="stat-label">时间跨度</div>
              <div class="stat-value">{{ stats.year_min }} ~ {{ stats.year_max }}</div>
            </div>
            <div class="stat-cell">
              <div class="stat-label">DO 范围</div>
              <div class="stat-value">{{ formatNum(stats.do_min) }} ~ {{ formatNum(stats.do_max) }}</div>
              <div class="stat-unit">μmol/L</div>
            </div>
            <div class="stat-cell">
              <div class="stat-label">空间范围</div>
              <div class="stat-value">{{ formatNum(stats.lon_min) }}~{{ formatNum(stats.lon_max) }}°E</div>
              <div class="stat-unit">{{ formatNum(stats.lat_min) }}~{{ formatNum(stats.lat_max) }}°N</div>
            </div>
            <div class="stat-cell">
              <div class="stat-label">深度范围</div>
              <div class="stat-value">{{ formatNum(stats.depth_min) }} ~ {{ formatNum(stats.depth_max) }}</div>
              <div class="stat-unit">m</div>
            </div>
          </div>
        </template>

        <!-- 年份分布柱状图 -->
        <div ref="yearChartRef" class="chart-box year-chart-box"></div>
      </section>
    </aside>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import {
  fetchOceanDoStats,
  fetchOceanDoYears
} from '@/services/oceanDoApi'

const props = defineProps({
  collapsed: {
    type: Boolean,
    default: false
  },
  /** 当前用于 ML 预测的月份（由 timeStep 映射） */
  inferMonth: {
    type: Number,
    default: 1
  },
  /** 当前 ML 预测的 DO 值 (mg/L)，null 表示回退本地公式 */
  doMgL: {
    type: Number,
    default: null
  }
})

defineEmits(['toggle-collapse'])

const stats = ref(null)
const years = ref([])
const loading = ref(true)
const error = ref('')

const yearChartRef = ref(null)
let yearChart = null
let resizeTimer = null

function formatNum(v) {
  if (v === null || v === undefined) return '-'
  if (Math.abs(v) >= 10000) return v.toLocaleString()
  if (Math.abs(v) >= 100) return v.toFixed(0)
  if (Math.abs(v) >= 1) return v.toFixed(2)
  return v.toFixed(4)
}

async function loadData() {
  loading.value = true
  error.value = ''
  try {
    const [s, y] = await Promise.all([
      fetchOceanDoStats(),
      fetchOceanDoYears()
    ])
    stats.value = s
    years.value = y
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    loading.value = false
  }
}

function renderYearChart() {
  if (!yearChart || !years.value.length) return

  const data = years.value
    .slice()
    .sort((a, b) => a.year - b.year)
    .map((d) => [d.year, d.count])

  yearChart.setOption(
    {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(8, 19, 38, 0.92)',
        borderColor: 'rgba(56, 189, 248, 0.45)',
        textStyle: { color: '#e2e8f0', fontSize: 12 },
        formatter: (params) => {
          if (!params?.length) return ''
          const d = params[0]
          return `<div style="font-weight:600;color:#cbd5e1">${d.value[0]} 年</div>
                  <div style="color:#38bdf8">${Number(d.value[1]).toLocaleString()} 条观测</div>`
        }
      },
      grid: { top: 16, left: 42, right: 12, bottom: 24 },
      xAxis: {
        type: 'value',
        name: '年份',
        nameTextStyle: { color: '#64748b', fontSize: 10 },
        axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.25)' } },
        splitLine: { show: false },
        axisLabel: { color: '#94a3b8', fontSize: 10 }
      },
      yAxis: {
        type: 'value',
        name: '条数',
        nameTextStyle: { color: '#64748b', fontSize: 10 },
        splitLine: { lineStyle: { color: 'rgba(56, 189, 248, 0.1)', type: 'dashed' } },
        axisLabel: {
          color: '#94a3b8',
          fontSize: 10,
          formatter: (v) => (v >= 1000 ? `${(v / 1000).toFixed(0)}k` : v)
        }
      },
      series: [
        {
          type: 'bar',
          data: data,
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#38bdf8' },
              { offset: 1, color: '#2dd4bf' }
            ]),
            borderRadius: [3, 3, 0, 0]
          },
          barCategoryGap: '30%'
        }
      ]
    },
    true
  )
}

function handleResize() {
  yearChart?.resize()
}

onMounted(async () => {
  await loadData()
  if (yearChartRef.value) {
    yearChart = echarts.init(yearChartRef.value)
  }
  renderYearChart()
  window.addEventListener('resize', handleResize)
})

watch(
  () => [stats.value, years.value, loading.value],
  () => {
    if (!loading.value) renderYearChart()
  }
)

watch(
  () => props.collapsed,
  (isCollapsed) => {
    if (!isCollapsed) {
      if (resizeTimer) clearTimeout(resizeTimer)
      resizeTimer = setTimeout(() => {
        handleResize()
        renderYearChart()
      }, 260)
    }
  }
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (resizeTimer) clearTimeout(resizeTimer)
  yearChart?.dispose()
})
</script>

<style scoped>
.ocean-do-wrapper {
  position: fixed;
  top: 84px;
  right: 360px;
  bottom: 106px;
  z-index: 14;
  pointer-events: none;
  width: 320px;
}

.ocean-expand-pill {
  position: absolute;
  top: 0;
  right: 0;
}

.ocean-panel {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 12px;
  pointer-events: none;
  transition: transform 240ms ease-out, opacity 220ms ease-out;
}

.ocean-panel.is-collapsed {
  transform: translateX(115%);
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

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #e2e8f0;
}

.panel-badge {
  font-size: 11px;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
  padding: 2px 8px;
  border-radius: 10px;
}

.panel-collapse-btn {
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.state-msg {
  font-size: 12px;
  color: #94a3b8;
  padding: 8px 0;
}

.state-error {
  color: #f87171;
}

.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
  margin-bottom: 8px;
}

.stat-cell {
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(56, 189, 248, 0.12);
  border-radius: 7px;
  padding: 6px 8px;
}

.stat-label {
  font-size: 10px;
  color: #64748b;
  margin-bottom: 2px;
}

.stat-value {
  font-size: 12px;
  font-weight: 600;
  color: #e0f2fe;
  font-variant-numeric: tabular-nums;
}

.stat-unit {
  font-size: 9px;
  color: #64748b;
}

.infer-card {
  background: linear-gradient(135deg, rgba(56, 189, 248, 0.18), rgba(45, 212, 191, 0.12));
  border: 1px solid rgba(56, 189, 248, 0.3);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 8px;
}

.infer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.infer-title {
  font-size: 11px;
  font-weight: 600;
  color: #38bdf8;
}

.infer-month {
  font-size: 10px;
  color: #94a3b8;
}

.infer-value {
  font-size: 22px;
  font-weight: 700;
  color: #e0f2fe;
  font-variant-numeric: tabular-nums;
}

.infer-value.is-fallback {
  font-size: 13px;
  color: #f87171;
}

.infer-unit {
  font-size: 11px;
  font-weight: 400;
  color: #94a3b8;
  margin-left: 4px;
}

.infer-hint {
  font-size: 9px;
  color: #64748b;
  margin-top: 2px;
}

.chart-box {
  width: 100%;
  flex: 1;
  min-height: 140px;
}

.year-chart-box {
  margin-top: 4px;
}

@media (max-width: 1100px) {
  .ocean-do-wrapper {
    right: 320px;
    width: 280px;
  }
}

@media (max-width: 768px) {
  .ocean-do-wrapper {
    display: none;
  }
}
</style>
