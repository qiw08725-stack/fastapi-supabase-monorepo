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
      <span>展开指标</span>
      <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
        <path d="M15 18l-6-6 6-6" />
      </svg>
    </button>

    <!-- 展开态：毛玻璃监测面板 -->
    <aside class="right-panel" :class="{ 'is-collapsed': collapsed }" :aria-hidden="collapsed">
      <!-- 核心关键指标数字卡片：东海 DO 反演统计 -->
      <section class="glass-panel kpi-panel">
        <div class="panel-header">
          <span class="panel-title">东海溶解氧反演统计</span>
          <div class="panel-header-actions">
            <span class="panel-badge">XGBoost 输出</span>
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
          <div class="kpi-card" :class="doMinTone">
            <div class="kpi-label">网格最低 DO</div>
            <div class="kpi-value-row">
              <span class="kpi-value">{{ gridStats.doMin.toFixed(2) }}</span>
              <span class="kpi-unit">μmol/L</span>
            </div>
            <div class="kpi-sub">约 {{ (gridStats.doMin / 31.25).toFixed(2) }} mg/L</div>
          </div>

          <div class="kpi-card" :class="doMaxTone">
            <div class="kpi-label">网格最高 DO</div>
            <div class="kpi-value-row">
              <span class="kpi-value">{{ gridStats.doMax.toFixed(2) }}</span>
              <span class="kpi-unit">μmol/L</span>
            </div>
            <div class="kpi-sub">约 {{ (gridStats.doMax / 31.25).toFixed(2) }} mg/L</div>
          </div>

          <div class="kpi-card full-row" :class="doRangeTone">
            <div class="kpi-row-split">
              <div>
                <div class="kpi-label">空间变幅（max - min）</div>
                <div class="kpi-value-row">
                  <span class="kpi-value">{{ (gridStats.doMax - gridStats.doMin).toFixed(2) }}</span>
                  <span class="kpi-unit">μmol/L</span>
                </div>
              </div>
              <div class="kpi-side-stat">
                <span class="side-label">网格分辨率</span>
                <span class="side-val">{{ gridStats.gridSize }} × {{ gridStats.gridSize }}</span>
              </div>
            </div>
            <div class="progress-track conc-track">
              <div
                class="progress-fill conc-fill"
                :style="{ width: `${Math.min(100, ((gridStats.doMax - gridStats.doMin) / 30) * 100)}%` }"
              ></div>
            </div>
          </div>
        </div>
      </section>
    </aside>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  gridStats: {
    type: Object,
    required: true
  },
  collapsed: {
    type: Boolean,
    default: false
  }
})

defineEmits(['toggle-collapse'])

const doMinTone = computed(() => {
  if (props.gridStats.doMin < 190) return 'tone-critical'
  if (props.gridStats.doMin < 200) return 'tone-warning'
  return 'tone-normal'
})

const doMaxTone = computed(() => {
  if (props.gridStats.doMax > 220) return 'tone-warning'
  return 'tone-normal'
})

const doRangeTone = computed(() => {
  const range = props.gridStats.doMax - props.gridStats.doMin
  if (range > 15) return 'tone-critical'
  if (range > 8) return 'tone-warning'
  return 'tone-normal'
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

.kpi-panel {
  pointer-events: auto;
  padding: 12px 14px;
}

.is-collapsed .kpi-panel {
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
