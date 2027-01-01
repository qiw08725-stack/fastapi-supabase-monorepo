<template>
  <div class="bottom-bar-wrapper">
    <transition name="bar-swap" mode="out-in">
      <!-- 折叠态：紧凑悬浮条，释放大片 3D 视野 -->
      <div
        v-if="collapsed"
        key="compact"
        class="bottom-compact-pill glass-panel"
        role="region"
        aria-label="紧凑控制条"
      >
        <button
          type="button"
          class="ctrl-btn primary compact-play"
          :class="{ playing: isPlaying }"
          title="空格键快速切换播放/暂停"
          @click="$emit('toggle-play')"
        >
          <svg v-if="!isPlaying" viewBox="0 0 24 24" width="15" height="15" fill="currentColor">
            <path d="M8 5v14l11-7z" />
          </svg>
          <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="currentColor">
            <path d="M6 5h4v14H6zm8 0h4v14h-4z" />
          </svg>
          <span>{{ isPlaying ? '暂停' : '播放' }}</span>
        </button>

        <span class="compact-time-badge">T = {{ formattedTimeStep }} h</span>

        <button
          type="button"
          class="ctrl-btn expand-btn"
          aria-label="展开底部控制栏"
          @click="$emit('toggle-collapse')"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
            <path d="M18 15l-6-6-6 6" />
          </svg>
          <span>展开控制</span>
        </button>
      </div>

      <!-- 展开态：三组清晰分隔的完整控制栏 -->
      <footer v-else key="expanded" class="bottom-control-bar glass-panel">
        <!-- 组 1：时间轴播放控制 -->
        <div class="bar-group timeline-actions">
          <button
            type="button"
            class="ctrl-btn primary play-main-btn"
            :class="{ playing: isPlaying }"
            title="点击或按空格键切换自动播放/暂停（到 24h 自动循环回 0h）"
            @click="$emit('toggle-play')"
          >
            <svg v-if="!isPlaying" viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
              <path d="M8 5v14l11-7z" />
            </svg>
            <svg v-else viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
              <path d="M6 5h4v14H6zm8 0h4v14h-4z" />
            </svg>
            <span>{{ isPlaying ? '暂停推演' : '自动播放' }}</span>
          </button>

          <button
            type="button"
            class="ctrl-btn secondary"
            title="恢复默认模拟参数"
            @click="$emit('reset-params')"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 12a9 9 0 1 1-2.64-6.36" />
              <path d="M21 3v6h-6" />
            </svg>
            <span>重置</span>
          </button>
        </div>

        <span class="group-divider" aria-hidden="true"></span>

        <!-- 组 2：三组核心参数滑块 -->
        <div class="bar-group sliders-group">
          <label class="slider-item">
            <div class="slider-meta">
              <span class="slider-label">降雨强度</span>
              <span class="slider-val">{{ rainfall }} <small>mm/h</small></span>
            </div>
            <input
              type="range"
              class="tech-slider"
              min="0"
              max="100"
              step="1"
              :value="rainfall"
              :style="{ '--slider-progress': `${rainfallProgress}%` }"
              @input="$emit('update:rainfall', Number($event.target.value))"
            />
          </label>

          <label class="slider-item">
            <div class="slider-meta">
              <span class="slider-label">低氧强度</span>
              <span class="slider-val">{{ pollution }} <small>%</small></span>
            </div>
            <input
              type="range"
              class="tech-slider"
              min="0"
              max="100"
              step="1"
              :value="pollution"
              :style="{ '--slider-progress': `${pollutionProgress}%` }"
              @input="$emit('update:pollution', Number($event.target.value))"
            />
          </label>

          <label class="slider-item">
            <div class="slider-meta">
              <span class="slider-label">模拟时间步</span>
              <span class="slider-val">{{ formattedTimeStep }} <small>h</small></span>
            </div>
            <input
              type="range"
              class="tech-slider"
              min="0"
              max="24"
              step="0.1"
              :value="timeStep"
              :style="{ '--slider-progress': `${timeStepProgress}%` }"
              @input="$emit('update:timeStep', Number($event.target.value))"
            />
          </label>
        </div>

        <span class="group-divider" aria-hidden="true"></span>

        <!-- 组 3：显示开关与收起按钮 -->
        <div class="bar-group toggles-group">
          <label class="toggle-item" :class="{ active: showHeatmap }">
            <input
              type="checkbox"
              :checked="showHeatmap"
              @change="$emit('update:showHeatmap', $event.target.checked)"
            />
            <span class="toggle-track" aria-hidden="true">
              <span class="toggle-thumb"></span>
            </span>
            <span class="toggle-label">溶解氧热力着色</span>
          </label>

          <label class="toggle-item" :class="{ active: showWireframe }">
            <input
              type="checkbox"
              :checked="showWireframe"
              @change="$emit('update:showWireframe', $event.target.checked)"
            />
            <span class="toggle-track" aria-hidden="true">
              <span class="toggle-thumb"></span>
            </span>
            <span class="toggle-label">地形线框</span>
          </label>

          <button
            type="button"
            class="ctrl-btn collapse-bar-btn"
            title="收起底部控制栏"
            aria-label="收起底部控制栏"
            @click="$emit('toggle-collapse')"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2">
              <path d="M6 9l6 6 6-6" />
            </svg>
            <span>收起</span>
          </button>
        </div>
      </footer>
    </transition>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rainfall: { type: Number, required: true },
  pollution: { type: Number, required: true },
  timeStep: { type: Number, required: true },
  isPlaying: { type: Boolean, default: false },
  showHeatmap: { type: Boolean, default: true },
  showWireframe: { type: Boolean, default: false },
  collapsed: { type: Boolean, default: false }
})

defineEmits([
  'update:rainfall',
  'update:pollution',
  'update:timeStep',
  'update:showHeatmap',
  'update:showWireframe',
  'toggle-play',
  'reset-params',
  'toggle-collapse'
])

const formattedTimeStep = computed(() => props.timeStep.toFixed(1))

const rainfallProgress = computed(() => Math.max(0, Math.min(100, props.rainfall)))
const pollutionProgress = computed(() => Math.max(0, Math.min(100, props.pollution)))
const timeStepProgress = computed(() => Math.max(0, Math.min(100, (props.timeStep / 24) * 100)))
</script>

<style scoped>
.bottom-bar-wrapper {
  position: fixed;
  left: 16px;
  right: 16px;
  bottom: 14px;
  z-index: 20;
  display: flex;
  justify-content: center;
  pointer-events: none;
}

/* 展开态控制条 */
.bottom-control-bar {
  pointer-events: auto;
  width: 100%;
  min-height: 80px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 18px;
  background: var(--glass-bg-strong);
}

.bar-group {
  display: flex;
  align-items: center;
}

.group-divider {
  width: 1px;
  height: 38px;
  background: rgba(56, 189, 248, 0.2);
  flex-shrink: 0;
}

.timeline-actions {
  gap: 10px;
  flex-shrink: 0;
}

.ctrl-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background var(--transition-ui), border-color var(--transition-ui),
    color var(--transition-ui), box-shadow var(--transition-ui),
    transform var(--transition-ui), filter var(--transition-ui);
}

.ctrl-btn:active {
  transform: scale(0.96);
}

.ctrl-btn.primary {
  background: linear-gradient(90deg, #0284c7, #0d9488);
  border: 1px solid rgba(125, 211, 252, 0.6);
  color: #f8fafc;
  box-shadow: 0 0 16px rgba(14, 165, 233, 0.36);
}

.ctrl-btn.primary:hover {
  filter: brightness(1.12);
  border-color: #bae6fd;
  box-shadow: 0 0 20px rgba(56, 189, 248, 0.55);
}

.ctrl-btn.primary.playing {
  background: linear-gradient(90deg, #d97706, #ea580c);
  border-color: rgba(253, 186, 116, 0.72);
  box-shadow: 0 0 16px rgba(249, 115, 22, 0.42);
}

.ctrl-btn.primary.playing:hover {
  box-shadow: 0 0 22px rgba(249, 115, 22, 0.62);
}

.play-main-btn {
  height: 40px;
  padding: 0 18px;
}

.ctrl-btn.secondary {
  height: 36px;
  padding: 0 14px;
  font-size: 12px;
  background: rgba(30, 41, 59, 0.82);
  border: 1px solid rgba(148, 163, 184, 0.34);
  color: #cbd5e1;
}

.ctrl-btn.secondary:hover {
  color: #ffffff;
  background: rgba(51, 65, 85, 0.9);
  border-color: rgba(56, 189, 248, 0.58);
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.22);
}

.collapse-bar-btn,
.expand-btn {
  height: 34px;
  padding: 0 11px;
  font-size: 12px;
  background: rgba(15, 23, 42, 0.75);
  border: 1px solid rgba(56, 189, 248, 0.34);
  color: #cbd5e1;
}

.collapse-bar-btn:hover,
.expand-btn:hover {
  color: #ffffff;
  background: rgba(56, 189, 248, 0.2);
  border-color: rgba(125, 211, 252, 0.7);
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.28);
}

.sliders-group {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
  min-width: 0;
}

.slider-item {
  display: flex;
  flex-direction: column;
  gap: 9px;
  cursor: pointer;
}

.slider-meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.slider-label {
  font-size: 12px;
  color: #cbd5e1;
  font-weight: 500;
  white-space: nowrap;
}

.slider-val {
  font-size: 14px;
  font-weight: 700;
  color: #38bdf8;
  font-variant-numeric: tabular-nums;
  min-width: 66px;
  text-align: right;
  white-space: nowrap;
}

.slider-val small {
  font-size: 11px;
  color: #94a3b8;
  font-weight: 400;
}

.toggles-group {
  gap: 12px;
  flex-shrink: 0;
}

.toggle-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 11px;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: rgba(15, 23, 42, 0.56);
  cursor: pointer;
  transition: background var(--transition-ui), border-color var(--transition-ui),
    box-shadow var(--transition-ui), transform var(--transition-ui);
}

.toggle-item:hover {
  background: rgba(30, 41, 59, 0.78);
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 10px rgba(56, 189, 248, 0.18);
}

.toggle-item:active {
  transform: scale(0.96);
}

.toggle-item.active {
  background: rgba(14, 116, 144, 0.24);
  border-color: rgba(56, 189, 248, 0.48);
}

.toggle-item input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-track {
  position: relative;
  width: 42px;
  height: 22px;
  border-radius: 999px;
  background: rgba(51, 65, 85, 0.95);
  border: 1px solid rgba(148, 163, 184, 0.4);
  flex-shrink: 0;
  transition: background var(--transition-ui), border-color var(--transition-ui),
    box-shadow var(--transition-ui);
}

.toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #cbd5e1;
  box-shadow: 0 1px 4px rgba(2, 6, 23, 0.55);
  transition: transform 180ms ease-out, background-color 180ms ease-out;
}

.toggle-item input:checked + .toggle-track {
  background: linear-gradient(90deg, rgba(2, 132, 199, 0.7), rgba(13, 148, 136, 0.7));
  border-color: #38bdf8;
  box-shadow: 0 0 10px rgba(56, 189, 248, 0.5);
}

.toggle-item input:checked + .toggle-track .toggle-thumb {
  transform: translateX(20px);
  background: #f0f9ff;
}

.toggle-item input:focus-visible + .toggle-track {
  outline: 2px solid rgba(56, 189, 248, 0.95);
  outline-offset: 2px;
}

.toggle-label {
  font-size: 12px;
  color: #e2e8f0;
  white-space: nowrap;
}

/* 折叠态紧凑悬浮条 */
.bottom-compact-pill {
  pointer-events: auto;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--glass-bg-strong);
  border-color: rgba(56, 189, 248, 0.36);
}

.compact-play {
  height: 36px;
  padding: 0 14px;
  border-radius: 999px;
  font-size: 12px;
}

.compact-time-badge {
  font-size: 13px;
  font-weight: 700;
  color: #38bdf8;
  padding: 0 8px;
  min-width: 78px;
  text-align: center;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.expand-btn {
  height: 36px;
  padding: 0 13px;
  border-radius: 999px;
}

/* 展开/折叠平滑过渡 */
.bar-swap-enter-active,
.bar-swap-leave-active {
  transition: transform 220ms ease-out, opacity 200ms ease-out;
}

.bar-swap-enter-from,
.bar-swap-leave-to {
  opacity: 0;
  transform: translateY(16px);
}

@media (max-width: 1180px) {
  .bottom-control-bar {
    flex-wrap: wrap;
    gap: 12px;
    padding: 12px 14px;
  }
  .group-divider {
    display: none;
  }
  .sliders-group {
    order: 3;
    flex-basis: 100%;
    gap: 14px;
  }
}

@media (max-width: 720px) {
  .sliders-group {
    grid-template-columns: 1fr;
    gap: 10px;
  }
  .toggles-group {
    flex-wrap: wrap;
    gap: 8px;
  }
  .toggle-item {
    height: 34px;
    padding: 0 9px;
  }
}
</style>
