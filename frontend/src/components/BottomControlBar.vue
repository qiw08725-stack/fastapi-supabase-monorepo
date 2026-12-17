<template>
  <footer class="bottom-control-bar glass-panel">
    <!-- 左侧：时间轴播放与重置按钮 -->
    <div class="timeline-actions">
      <button
        type="button"
        class="ctrl-btn primary"
        :class="{ playing: isPlaying }"
        @click="$emit('toggle-play')"
      >
        <svg v-if="!isPlaying" viewBox="0 0 24 24" width="15" height="15" fill="currentColor">
          <path d="M8 5v14l11-7z" />
        </svg>
        <svg v-else viewBox="0 0 24 24" width="15" height="15" fill="currentColor">
          <path d="M6 5h4v14H6zm8 0h4v14h-4z" />
        </svg>
        <span>{{ isPlaying ? '暂停推演' : '自动播放' }}</span>
      </button>

      <button type="button" class="ctrl-btn secondary" @click="$emit('reset-params')">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M21 12a9 9 0 1 1-2.64-6.36" />
          <path d="M21 3v6h-6" />
        </svg>
        <span>重置</span>
      </button>
    </div>

    <!-- 中间：三组核心参数滑块 -->
    <div class="sliders-group">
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
          @input="$emit('update:rainfall', Number($event.target.value))"
        />
      </label>

      <label class="slider-item">
        <div class="slider-meta">
          <span class="slider-label">排污量</span>
          <span class="slider-val">{{ pollution }} <small>%</small></span>
        </div>
        <input
          type="range"
          class="tech-slider"
          min="0"
          max="100"
          step="1"
          :value="pollution"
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
          step="0.5"
          :value="timeStep"
          @input="$emit('update:timeStep', Number($event.target.value))"
        />
      </label>
    </div>

    <!-- 右侧：显示图层开关 -->
    <div class="toggles-group">
      <label class="toggle-item">
        <input
          type="checkbox"
          :checked="showHeatmap"
          @change="$emit('update:showHeatmap', $event.target.checked)"
        />
        <span class="toggle-track">
          <span class="toggle-thumb"></span>
        </span>
        <span class="toggle-label">污染热力着色</span>
      </label>

      <label class="toggle-item">
        <input
          type="checkbox"
          :checked="showWireframe"
          @change="$emit('update:showWireframe', $event.target.checked)"
        />
        <span class="toggle-track">
          <span class="toggle-thumb"></span>
        </span>
        <span class="toggle-label">地形线框</span>
      </label>
    </div>
  </footer>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rainfall: { type: Number, required: true },
  pollution: { type: Number, required: true },
  timeStep: { type: Number, required: true },
  isPlaying: { type: Boolean, default: false },
  showHeatmap: { type: Boolean, default: true },
  showWireframe: { type: Boolean, default: false }
})

defineEmits([
  'update:rainfall',
  'update:pollution',
  'update:timeStep',
  'update:showHeatmap',
  'update:showWireframe',
  'toggle-play',
  'reset-params'
])

const formattedTimeStep = computed(() =>
  Number.isInteger(props.timeStep) ? `${props.timeStep}.0` : props.timeStep.toFixed(1)
)
</script>

<style scoped>
.bottom-control-bar {
  position: fixed;
  left: 16px;
  right: 16px;
  bottom: 14px;
  min-height: 78px;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 10px 18px;
  background: var(--glass-bg-strong);
}

.timeline-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.ctrl-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.ctrl-btn.primary {
  background: linear-gradient(90deg, #0284c7, #0d9488);
  border: 1px solid rgba(125, 211, 252, 0.55);
  color: #f8fafc;
  box-shadow: 0 0 14px rgba(14, 165, 233, 0.32);
}

.ctrl-btn.primary:hover {
  filter: brightness(1.12);
}

.ctrl-btn.primary.playing {
  background: linear-gradient(90deg, #d97706, #ea580c);
  border-color: rgba(253, 186, 116, 0.65);
  box-shadow: 0 0 14px rgba(249, 115, 22, 0.36);
}

.ctrl-btn.secondary {
  background: rgba(30, 41, 59, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.3);
  color: #cbd5e1;
}

.ctrl-btn.secondary:hover {
  border-color: rgba(56, 189, 248, 0.55);
  color: #f8fafc;
}

.sliders-group {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 18px;
  min-width: 0;
}

.slider-item {
  display: flex;
  flex-direction: column;
  gap: 7px;
  cursor: pointer;
}

.slider-meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}

.slider-label {
  font-size: 12px;
  color: #cbd5e1;
  font-weight: 500;
}

.slider-val {
  font-size: 14px;
  font-weight: 700;
  color: #38bdf8;
  font-variant-numeric: tabular-nums;
}

.slider-val small {
  font-size: 11px;
  color: #94a3b8;
  font-weight: 400;
}

.toggles-group {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-shrink: 0;
  padding-left: 12px;
  border-left: 1px solid rgba(56, 189, 248, 0.16);
}

.toggle-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.toggle-item input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-track {
  position: relative;
  width: 34px;
  height: 18px;
  border-radius: 999px;
  background: rgba(51, 65, 85, 0.9);
  border: 1px solid rgba(148, 163, 184, 0.3);
  transition: all 0.2s ease;
}

.toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #cbd5e1;
  transition: transform 0.2s ease, background-color 0.2s ease;
}

.toggle-item input:checked + .toggle-track {
  background: rgba(14, 165, 233, 0.38);
  border-color: #38bdf8;
  box-shadow: 0 0 8px rgba(56, 189, 248, 0.45);
}

.toggle-item input:checked + .toggle-track .toggle-thumb {
  transform: translateX(16px);
  background: #38bdf8;
}

.toggle-label {
  font-size: 12px;
  color: #e2e8f0;
  white-space: nowrap;
}

@media (max-width: 1120px) {
  .bottom-control-bar {
    flex-wrap: wrap;
    gap: 10px;
    padding: 10px 14px;
  }
  .sliders-group {
    order: 3;
    flex-basis: 100%;
  }
}
</style>
