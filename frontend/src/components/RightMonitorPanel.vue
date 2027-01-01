<template>
  <div class="right-panel-wrapper">
    <!-- 折叠态：边缘展开按钮 -->
    <button
      v-if="collapsed"
      type="button"
      class="panel-expand-pill right-expand-pill"
      aria-label="展开右侧监测面板"
      @click="$emit('toggle-collapse')"
    >
      <span
        v-if="warningCount > 0"
        class="expand-alert-dot"
        :class="hasCritical ? 'dot-critical' : 'dot-warning'"
        aria-hidden="true"
      ></span>
      <span>展开监测</span>
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
        <path d="M15 18l-6-6 6-6" />
      </svg>
    </button>

    <!-- 展开态：毛玻璃监测面板 -->
    <aside class="right-panel" :class="{ 'is-collapsed': collapsed }" :aria-hidden="collapsed">
      <!-- 核心关键指标数字卡片 -->
      <section class="glass-panel kpi-panel">
        <div class="panel-header">
          <span class="panel-title">核心水文与溶解氧指标</span>
          <div class="panel-header-actions">
            <span class="panel-badge">实时统计</span>
            <button
              type="button"
              class="panel-collapse-btn"
              title="收起右侧面板"
              aria-label="收起右侧面板"
              @click="$emit('toggle-collapse')"
            >
              <span>收起</span>
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2">
                <path d="M9 18l6-6-6-6" />
              </svg>
            </button>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card" :class="depthTone">
            <div class="kpi-label">当前最大水深</div>
            <div class="kpi-value-row">
              <span class="kpi-value">{{ stats.maxDepth.toFixed(2) }}</span>
              <span class="kpi-unit">m</span>
            </div>
            <div class="kpi-sub">平均水位高程 {{ stats.avgWaterLevel.toFixed(2) }} m</div>
          </div>

          <div class="kpi-card" :class="submergedTone">
            <div class="kpi-label">淹没面积占比</div>
            <div class="kpi-value-row">
              <span class="kpi-value">{{ stats.submergedRatio.toFixed(1) }}</span>
              <span class="kpi-unit">%</span>
            </div>
            <div class="progress-track">
              <div
                class="progress-fill"
                :style="{ width: `${Math.min(100, stats.submergedRatio)}%` }"
              ></div>
            </div>
          </div>

          <div class="kpi-card full-row" :class="concTone">
            <div class="kpi-row-split">
              <div>
                <div class="kpi-label">最低溶解氧浓度</div>
                <div class="kpi-value-row">
                  <span class="kpi-value">{{ stats.maxConcentration.toFixed(1) }}</span>
                  <span class="kpi-unit">mg/L</span>
                </div>
              </div>
              <div class="kpi-side-stat">
                <span class="side-label">低氧海域覆盖</span>
                <span class="side-val">{{ stats.pollutedAreaRatio.toFixed(1) }}%</span>
              </div>
            </div>
            <div class="progress-track conc-track">
              <div
                class="progress-fill conc-fill"
                :style="{ width: `${Math.min(100, (stats.maxConcentration / 85) * 100)}%` }"
              ></div>
            </div>
          </div>
        </div>
      </section>

      <!-- 超标预警滚动列表 -->
      <section class="glass-panel alerts-panel">
        <div class="panel-header">
          <span class="panel-title">超标预警监测动态</span>
          <span class="panel-badge" :class="alertBadgeClass">
            {{ warningCount > 0 ? `${warningCount} 项预警` : '状态正常' }}
          </span>
        </div>

        <div class="alerts-scroll">
          <article
            v-for="alert in alerts"
            :key="alert.id"
            class="alert-item"
            :class="`level-${alert.level}`"
          >
            <div class="alert-top">
              <span class="alert-tag">
                {{ alert.level === 'critical' ? '严重超标' : alert.level === 'warning' ? '超标预警' : '运行正常' }}
              </span>
              <span class="alert-metric">{{ alert.metric }}</span>
              <span class="alert-time">{{ alert.time }}</span>
            </div>
            <div class="alert-values">
              <span>监测值：<strong>{{ alert.value }}</strong></span>
              <span>阈值：{{ alert.threshold }}</span>
            </div>
            <p class="alert-msg">{{ alert.message }}</p>
            <div class="alert-loc">位置：{{ alert.location }}</div>
          </article>
        </div>
      </section>
    </aside>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  stats: {
    type: Object,
    required: true
  },
  alerts: {
    type: Array,
    required: true
  },
  collapsed: {
    type: Boolean,
    default: false
  }
})

defineEmits(['toggle-collapse'])

const depthTone = computed(() => {
  if (props.stats.maxDepth >= 5.2) return 'tone-critical'
  if (props.stats.maxDepth >= 3.8) return 'tone-warning'
  return 'tone-normal'
})

const submergedTone = computed(() => {
  if (props.stats.submergedRatio >= 55) return 'tone-critical'
  if (props.stats.submergedRatio >= 38) return 'tone-warning'
  return 'tone-normal'
})

const concTone = computed(() => {
  if (props.stats.maxConcentration >= 48) return 'tone-critical'
  if (props.stats.maxConcentration >= 26) return 'tone-warning'
  return 'tone-normal'
})

const warningCount = computed(
  () => props.alerts.filter((a) => a.level === 'critical' || a.level === 'warning').length
)

const hasCritical = computed(() => props.alerts.some((a) => a.level === 'critical'))

const alertBadgeClass = computed(() => {
  if (hasCritical.value) return 'badge-critical'
  if (warningCount.value > 0) return 'badge-warning'
  return ''
})
</script>

<style scoped>
.right-panel-wrapper {
  position: fixed;
  top: 84px;
  right: 16px;
  bottom: 106px;
  z-index: 15;
  pointer-events: none;
}

.right-expand-pill {
  position: absolute;
  top: 0;
  right: 0;
}

.expand-alert-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot-warning {
  background: #fbbf24;
  box-shadow: 0 0 8px #fbbf24;
}

.dot-critical {
  background: #ef4444;
  box-shadow: 0 0 10px #ef4444;
}

.right-panel {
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

.right-panel.is-collapsed {
  transform: translateX(115%);
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
}

.kpi-panel,
.alerts-panel {
  pointer-events: auto;
  padding: 12px 14px;
}

.is-collapsed .kpi-panel,
.is-collapsed .alerts-panel {
  pointer-events: none;
}

.kpi-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
}

.kpi-card {
  background: rgba(15, 23, 42, 0.68);
  border: 1px solid rgba(56, 189, 248, 0.2);
  border-radius: 10px;
  padding: 10px 11px;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
}

.kpi-card.full-row {
  grid-column: span 2;
}

.kpi-card.tone-warning {
  border-color: rgba(251, 191, 36, 0.45);
  box-shadow: inset 0 0 18px rgba(251, 191, 36, 0.08);
}

.kpi-card.tone-critical {
  border-color: rgba(248, 113, 113, 0.58);
  box-shadow: inset 0 0 20px rgba(239, 68, 68, 0.14);
}

.kpi-label {
  font-size: 11px;
  color: #94a3b8;
  margin-bottom: 4px;
}

.kpi-value-row {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.kpi-value {
  font-size: 24px;
  font-weight: 700;
  letter-spacing: 0.4px;
  font-variant-numeric: tabular-nums;
  color: #f8fafc;
}

.tone-normal .kpi-value {
  color: #38bdf8;
}

.tone-warning .kpi-value {
  color: #fbbf24;
}

.tone-critical .kpi-value {
  color: #f87171;
}

.kpi-unit {
  font-size: 12px;
  color: #94a3b8;
}

.kpi-sub {
  margin-top: 5px;
  font-size: 10px;
  color: #64748b;
  font-variant-numeric: tabular-nums;
}

.kpi-row-split {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
}

.kpi-side-stat {
  text-align: right;
}

.side-label {
  display: block;
  font-size: 10px;
  color: #94a3b8;
}

.side-val {
  font-size: 14px;
  font-weight: 600;
  color: #e2e8f0;
  font-variant-numeric: tabular-nums;
}

.progress-track {
  margin-top: 8px;
  height: 5px;
  border-radius: 999px;
  background: rgba(51, 65, 85, 0.75);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
  transition: width 160ms ease-out;
}

.conc-fill {
  background: linear-gradient(90deg, #06b6d4 0%, #facc15 55%, #ef4444 100%);
}

/* 预警列表 */
.alerts-panel {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.alerts-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-right: 3px;
}

.alert-item {
  border-radius: 10px;
  padding: 9px 11px;
  border: 1px solid rgba(56, 189, 248, 0.22);
  background: rgba(15, 23, 42, 0.72);
  transition: transform 0.18s ease;
}

.alert-item.level-critical {
  border-color: rgba(248, 113, 113, 0.55);
  background: linear-gradient(135deg, rgba(127, 29, 29, 0.34), rgba(15, 23, 42, 0.78));
}

.alert-item.level-warning {
  border-color: rgba(251, 146, 60, 0.5);
  background: linear-gradient(135deg, rgba(124, 45, 18, 0.28), rgba(15, 23, 42, 0.78));
}

.alert-top {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 5px;
}

.alert-tag {
  font-size: 10px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 4px;
  flex-shrink: 0;
}

.level-critical .alert-tag {
  background: rgba(239, 68, 68, 0.24);
  color: #fca5a5;
  border: 1px solid rgba(248, 113, 113, 0.55);
}

.level-warning .alert-tag {
  background: rgba(249, 115, 22, 0.22);
  color: #fdba74;
  border: 1px solid rgba(251, 146, 60, 0.5);
}

.level-info .alert-tag {
  background: rgba(45, 212, 191, 0.18);
  color: #5eead4;
  border: 1px solid rgba(45, 212, 191, 0.4);
}

.alert-metric {
  font-size: 12px;
  font-weight: 600;
  color: #f1f5f9;
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.alert-time {
  font-size: 10px;
  color: #64748b;
  font-variant-numeric: tabular-nums;
}

.alert-values {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #94a3b8;
  margin-bottom: 4px;
  font-variant-numeric: tabular-nums;
}

.alert-values strong {
  color: #f8fafc;
}

.alert-msg {
  font-size: 11px;
  line-height: 1.45;
  color: #cbd5e1;
}

.alert-loc {
  margin-top: 4px;
  font-size: 10px;
  color: #64748b;
}

.badge-warning {
  color: #fde68a;
  background: rgba(245, 158, 11, 0.16);
  border-color: rgba(251, 191, 36, 0.45);
}

.badge-critical {
  color: #fecaca;
  background: rgba(239, 68, 68, 0.2);
  border-color: rgba(248, 113, 113, 0.55);
}

@media (max-width: 1100px) {
  .right-panel {
    width: 284px;
  }
}

@media (max-width: 768px) {
  .right-panel-wrapper {
    top: 78px;
    bottom: 72px;
  }
  .right-panel {
    width: min(300px, calc(100vw - 32px));
  }
}
</style>
