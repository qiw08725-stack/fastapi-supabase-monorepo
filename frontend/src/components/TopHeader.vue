<template>
  <header class="top-header glass-panel">
    <div class="brand-group">
      <div class="brand-icon" aria-hidden="true">
        <span class="pulse-ring"></span>
        <span class="core-dot"></span>
      </div>
      <div class="brand-text">
        <h1 class="system-title">水体模型水位演进与污染扩散 3D 演示系统</h1>
        <p class="system-subtitle">ML-DRIVEN HYDROLOGICAL EVOLUTION &amp; POLLUTION DISPERSION TWIN</p>
      </div>
    </div>

    <div class="header-actions">
      <!-- 预设场景切换 -->
      <div class="scenario-switcher" role="group" aria-label="预设场景切换">
        <span class="switcher-label">预设场景</span>
        <button
          v-for="item in scenarios"
          :key="item.id"
          type="button"
          class="scenario-btn"
          :class="{ active: activeScenarioId === item.id }"
          :title="item.description"
          @click="$emit('select-scenario', item)"
        >
          {{ item.name }}
        </button>
      </div>

      <!-- 重置视角按钮 -->
      <button
        type="button"
        class="reset-view-btn"
        title="平滑恢复默认 3D 视角"
        @click="$emit('reset-camera')"
      >
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
          <path d="M3 3v5h5" />
        </svg>
        <span>重置视角</span>
      </button>

      <!-- 当前模拟状态指示灯 -->
      <div class="status-pill" :class="statusClass">
        <span class="status-dot"></span>
        <span class="status-text">{{ statusText }}</span>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  scenarios: {
    type: Array,
    required: true
  },
  activeScenarioId: {
    type: String,
    default: ''
  },
  isPlaying: {
    type: Boolean,
    default: false
  },
  riskLevel: {
    type: String,
    default: 'normal'
  }
})

defineEmits(['select-scenario', 'reset-camera'])

const statusClass = computed(() => {
  if (props.riskLevel === 'critical') return 'status-critical'
  if (props.riskLevel === 'warning') return 'status-warning'
  return props.isPlaying ? 'status-running' : 'status-ready'
})

const statusText = computed(() => {
  if (props.isPlaying) {
    return props.riskLevel === 'critical' ? '推演中 · 严重预警' : '动态推演中'
  }
  if (props.riskLevel === 'critical') return '模拟就绪 · 严重超标'
  if (props.riskLevel === 'warning') return '模拟就绪 · 局部预警'
  return '模拟就绪 · 水情平稳'
})
</script>

<style scoped>
.top-header {
  position: fixed;
  top: 14px;
  left: 16px;
  right: 16px;
  min-height: 60px;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 6px 18px;
  background: linear-gradient(90deg, rgba(6, 16, 34, 0.88), rgba(8, 22, 46, 0.78), rgba(6, 16, 34, 0.88));
}

.brand-group {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.brand-icon {
  position: relative;
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.pulse-ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 1.5px solid rgba(56, 189, 248, 0.75);
  animation: ringPulse 2.4s ease-out infinite;
}

.core-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: linear-gradient(135deg, #38bdf8, #2dd4bf);
  box-shadow: 0 0 12px #38bdf8;
}

.brand-text {
  min-width: 0;
}

.system-title {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 1px;
  background: linear-gradient(90deg, #f8fafc 0%, #7dd3fc 55%, #5eead4 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.system-subtitle {
  font-size: 10px;
  letter-spacing: 1.4px;
  color: #64748b;
  margin-top: 1px;
  white-space: nowrap;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.scenario-switcher {
  display: flex;
  align-items: center;
  gap: 6px;
  background: rgba(15, 23, 42, 0.68);
  border: 1px solid rgba(56, 189, 248, 0.22);
  border-radius: 11px;
  padding: 4px 6px 4px 10px;
}

.switcher-label {
  font-size: 11px;
  color: #94a3b8;
  margin-right: 2px;
  white-space: nowrap;
}

.scenario-btn {
  height: 34px;
  padding: 0 13px;
  border: 1px solid transparent;
  background: transparent;
  color: #cbd5e1;
  font-size: 12px;
  font-weight: 500;
  border-radius: 8px;
  white-space: nowrap;
  cursor: pointer;
  transition: background var(--transition-ui), border-color var(--transition-ui),
    color var(--transition-ui), box-shadow var(--transition-ui), transform var(--transition-ui);
}

.scenario-btn:hover {
  color: #ffffff;
  background: rgba(56, 189, 248, 0.16);
  border-color: rgba(56, 189, 248, 0.42);
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.22);
}

.scenario-btn:active {
  transform: scale(0.96);
}

.scenario-btn.active {
  color: #020617;
  font-weight: 700;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
  border-color: rgba(224, 242, 254, 0.5);
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.5);
}

.reset-view-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 14px;
  font-size: 12px;
  font-weight: 600;
  color: #e0f2fe;
  background: rgba(14, 116, 144, 0.32);
  border: 1px solid rgba(56, 189, 248, 0.42);
  border-radius: 10px;
  white-space: nowrap;
  cursor: pointer;
  transition: background var(--transition-ui), border-color var(--transition-ui),
    color var(--transition-ui), box-shadow var(--transition-ui), transform var(--transition-ui);
}

.reset-view-btn:hover {
  color: #ffffff;
  background: rgba(56, 189, 248, 0.28);
  border-color: #7dd3fc;
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.38);
}

.reset-view-btn:active {
  transform: scale(0.96);
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  border: 1px solid transparent;
  white-space: nowrap;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  animation: dotBlink 1.6s ease-in-out infinite;
}

.status-ready {
  background: rgba(45, 212, 191, 0.12);
  border-color: rgba(45, 212, 191, 0.38);
  color: #5eead4;
}
.status-ready .status-dot {
  background: #2dd4bf;
  box-shadow: 0 0 8px #2dd4bf;
}

.status-running {
  background: rgba(56, 189, 248, 0.15);
  border-color: rgba(56, 189, 248, 0.45);
  color: #7dd3fc;
}
.status-running .status-dot {
  background: #38bdf8;
  box-shadow: 0 0 8px #38bdf8;
}

.status-warning {
  background: rgba(251, 191, 36, 0.14);
  border-color: rgba(251, 191, 36, 0.45);
  color: #fde68a;
}
.status-warning .status-dot {
  background: #fbbf24;
  box-shadow: 0 0 8px #fbbf24;
}

.status-critical {
  background: rgba(239, 68, 68, 0.18);
  border-color: rgba(248, 113, 113, 0.55);
  color: #fecaca;
}
.status-critical .status-dot {
  background: #ef4444;
  box-shadow: 0 0 10px #ef4444;
}

@keyframes ringPulse {
  0% {
    transform: scale(0.75);
    opacity: 0.9;
  }
  100% {
    transform: scale(1.45);
    opacity: 0;
  }
}

@keyframes dotBlink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.4;
  }
}

@media (max-width: 1200px) {
  .system-subtitle,
  .switcher-label {
    display: none;
  }
  .system-title {
    font-size: 15px;
  }
}

@media (max-width: 1024px) {
  .top-header {
    padding: 6px 12px;
    gap: 8px;
  }
  .scenario-btn {
    height: 32px;
    padding: 0 10px;
    font-size: 11px;
  }
  .reset-view-btn {
    height: 34px;
    padding: 0 10px;
    font-size: 11px;
  }
  .status-pill {
    height: 32px;
    padding: 0 10px;
    font-size: 11px;
  }
}

@media (max-width: 768px) {
  .top-header {
    flex-wrap: wrap;
    padding: 8px 12px;
  }
  .brand-group {
    flex: 1 1 100%;
  }
  .system-title {
    font-size: 14px;
  }
  .header-actions {
    width: 100%;
    overflow-x: auto;
    padding-bottom: 2px;
  }
}
</style>
