<template>
  <div ref="containerRef" class="scene-container">
    <!-- 左下角图例悬浮条（热力着色开启时展示，随面板折叠自适应贴边） -->
      <transition name="fade">
        <div
          v-if="showHeatmap"
          class="heatmap-legend glass-panel"
          :class="{
            'legend-left-collapsed': leftCollapsed,
            'legend-bottom-collapsed': bottomCollapsed
          }"
        >
          <span class="legend-title">溶解氧 DO (μmol/L)</span>
          <div class="legend-bar"></div>
          <div class="legend-ticks">
            <span>{{ legendDoMin.toFixed(1) }}</span>
            <span>{{ legendDoMax.toFixed(1) }}</span>
          </div>
          <span class="legend-note">当前网格空间范围 · 低 ←→ 高</span>
        </div>
      </transition>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import {
  GRID_SIZE,
  TERRAIN_CONFIG,
  sampleTerrainElevation
} from '@/services/waterModelApi'
import {
  WATER_WAVE_CONFIG,
  waterFragmentShader,
  waterVertexShader
} from '@/three/waterShaders'

const props = defineProps({
  concentrationMatrix: {
    type: Object, // Float32Array
    required: true
  },
  gridDoMin: {
    type: Number,
    default: 0
  },
  gridDoMax: {
    type: Number,
    default: 0
  },
  showHeatmap: {
    type: Boolean,
    default: true
  },
  leftCollapsed: {
    type: Boolean,
    default: false
  },
  bottomCollapsed: {
    type: Boolean,
    default: false
  }
})

const legendDoMin = computed(() => props.gridDoMin || 0)
const legendDoMax = computed(() => props.gridDoMax || 0)

const containerRef = ref(null)

// Three.js 核心对象引用（非响应式，避免 Vue Proxy 代理开销）
let renderer = null
let scene = null
let camera = null
let controls = null
let animationFrameId = null
let clock = null

let concentrationTex = null
let concentrationBuffer = null
let waterUniforms = null

// 相机默认视角与平滑重置状态（基于真实 delta 秒数插值）
const DEFAULT_CAMERA_POS = new THREE.Vector3(0, 46, 56)
const DEFAULT_CAMERA_TARGET = new THREE.Vector3(0, 2.5, 2)
const CAMERA_RESET_DURATION = 0.65
let cameraResetAnim = null
let elapsedTime = 0

function cancelCameraReset() {
  cameraResetAnim = null
}

/**
 * 创建上层动态水面网格（128 × 128 PlaneGeometry + 自定义 ShaderMaterial + DataTexture）
 * 纯热力平面：不再创建底层地形 Mesh，海面直接作为 DO 热力展示层。
 */
function createWaterLayer() {
  const { worldSize } = TERRAIN_CONFIG
  const waterGeo = new THREE.PlaneGeometry(worldSize, worldSize, GRID_SIZE, GRID_SIZE)
  waterGeo.rotateX(-Math.PI / 2)

  // 初始化 128×128 RGBA DataTexture（DO 热力矩阵）
  concentrationBuffer = new Uint8Array(GRID_SIZE * GRID_SIZE * 4)

  concentrationTex = new THREE.DataTexture(
    concentrationBuffer,
    GRID_SIZE,
    GRID_SIZE,
    THREE.RGBAFormat,
    THREE.UnsignedByteType
  )
  concentrationTex.minFilter = THREE.LinearFilter
  concentrationTex.magFilter = THREE.LinearFilter
  concentrationTex.wrapS = THREE.ClampToEdgeWrapping
  concentrationTex.wrapT = THREE.ClampToEdgeWrapping
  concentrationTex.flipY = false

  waterUniforms = {
    uTime: { value: 0 },
    uConcentrationTex: { value: concentrationTex },
    uHeatmapOpacity: { value: WATER_WAVE_CONFIG.heatmapOpacity },
    uShowHeatmap: { value: props.showHeatmap ? 1.0 : 0.0 },
    uLightDir: { value: new THREE.Vector3(0.45, 0.78, 0.42).normalize() }
  }

  // 关闭 toneMapped 以直出精确 sRGB 热力色阶
  const waterMaterial = new THREE.ShaderMaterial({
    vertexShader: waterVertexShader,
    fragmentShader: waterFragmentShader,
    uniforms: waterUniforms,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
    side: THREE.DoubleSide
  })

  const waterMesh = new THREE.Mesh(waterGeo, waterMaterial)
  waterMesh.renderOrder = 2
  scene.add(waterMesh)

  syncTextures(props.concentrationMatrix)
}

/**
 * 将最新的 DO Float32 矩阵写入 DataTexture 并触发 GPU 更新
 */
function syncTextures(concMat) {
  if (!concentrationTex || !concMat) return

  const len = GRID_SIZE * GRID_SIZE

  for (let i = 0; i < len; i++) {
    const normConc = THREE.MathUtils.clamp(concMat[i], 0, 1)
    const byteC = Math.round(normConc * 255)
    const p = i * 4
    concentrationBuffer[p] = byteC
    concentrationBuffer[p + 1] = byteC
    concentrationBuffer[p + 2] = byteC
    concentrationBuffer[p + 3] = 255
  }

  concentrationTex.needsUpdate = true
}

/**
 * 平滑重置相机视角（暴露给父组件按钮调用）
 */
function resetCamera() {
  if (!camera || !controls) return
  cameraResetAnim = {
    startPos: camera.position.clone(),
    startTarget: controls.target.clone(),
    elapsed: 0,
    duration: CAMERA_RESET_DURATION
  }
}

defineExpose({ resetCamera })

function handleResize() {
  if (!containerRef.value || !renderer || !camera) return
  const width = containerRef.value.clientWidth
  const height = containerRef.value.clientHeight
  camera.aspect = width / height
  camera.updateProjectionMatrix()
  renderer.setSize(width, height)
}

function initScene() {
  const container = containerRef.value
  if (!container) return

  scene = new THREE.Scene()
  scene.background = new THREE.Color('#040914')
  scene.fog = new THREE.FogExp2('#040914', 0.0052)

  camera = new THREE.PerspectiveCamera(44, container.clientWidth / container.clientHeight, 0.5, 360)
  camera.position.copy(DEFAULT_CAMERA_POS)

  renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance'
  })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.setSize(container.clientWidth, container.clientHeight)
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.08
  container.appendChild(renderer.domElement)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.target.copy(DEFAULT_CAMERA_TARGET)
  controls.enableDamping = true
  controls.dampingFactor = 0.06
  controls.maxPolarAngle = Math.PI * 0.46
  controls.minDistance = 24
  controls.maxDistance = 135
  controls.addEventListener('start', cancelCameraReset)
  controls.update()

  // 环境光 + 半球光 + 方向光增强地形与水面立体层次
  const ambientLight = new THREE.AmbientLight(0x8bb8e8, 0.65)
  scene.add(ambientLight)

  const hemiLight = new THREE.HemisphereLight(0x93c5fd, 0x1e293b, 0.55)
  scene.add(hemiLight)

  const dirLight = new THREE.DirectionalLight(0xf8fafc, 1.35)
  dirLight.position.set(36, 62, 34)
  scene.add(dirLight)

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.45)
  rimLight.position.set(-40, 26, -32)
  scene.add(rimLight)

  createWaterLayer()

  clock = new THREE.Clock()
  elapsedTime = 0

  const animate = () => {
    animationFrameId = requestAnimationFrame(animate)
    // 始终按真实 delta 递增
    const delta = Math.min(clock.getDelta(), 0.05)
    elapsedTime += delta

    if (waterUniforms) {
      waterUniforms.uTime.value = elapsedTime
    }

    // 平滑相机复位动画（0.65s 三次缓出，拖拽可随时打断）
    if (cameraResetAnim) {
      cameraResetAnim.elapsed += delta
      const progress = Math.min(1, cameraResetAnim.elapsed / cameraResetAnim.duration)
      const ease = 1 - Math.pow(1 - progress, 3)
      camera.position.lerpVectors(cameraResetAnim.startPos, DEFAULT_CAMERA_POS, ease)
      controls.target.lerpVectors(cameraResetAnim.startTarget, DEFAULT_CAMERA_TARGET, ease)
      if (progress >= 1) {
        cameraResetAnim = null
      }
    }

    controls.update()
    renderer.render(scene, camera)
  }

  animate()
  window.addEventListener('resize', handleResize)
}

watch(
  () => props.concentrationMatrix,
  (concMat) => {
    syncTextures(concMat)
  }
)

watch(
  () => props.showHeatmap,
  (val) => {
    if (waterUniforms) {
      waterUniforms.uShowHeatmap.value = val ? 1.0 : 0.0
    }
  }
)

onMounted(() => {
  initScene()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (animationFrameId !== null) {
    cancelAnimationFrame(animationFrameId)
  }
  if (controls) {
    controls.removeEventListener('start', cancelCameraReset)
    controls.dispose()
  }
  if (concentrationTex) concentrationTex.dispose()
  if (renderer) {
    renderer.dispose()
    renderer.domElement?.remove()
  }
})
</script>

<style scoped>
.scene-container {
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100vh;
  z-index: 0;
  overflow: hidden;
  cursor: grab;
}

.scene-container:active {
  cursor: grabbing;
}

.heatmap-legend {
  position: fixed;
  left: 360px;
  bottom: 108px;
  z-index: 12;
  padding: 8px 12px;
  width: 210px;
  pointer-events: none;
  transition: left 240ms ease-out, bottom 240ms ease-out, opacity 220ms ease-out;
}

.heatmap-legend.legend-left-collapsed {
  left: 16px;
}

.heatmap-legend.legend-bottom-collapsed {
  bottom: 72px;
}

.legend-title {
  display: block;
  font-size: 11px;
  color: #cbd5e1;
  margin-bottom: 6px;
  letter-spacing: 0.4px;
}

.legend-bar {
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(
    90deg,
    #1e3a8a 0%,
    #2563eb 22%,
    #06b6d4 46%,
    #22c55e 66%,
    #facc15 82%,
    #f97316 100%
  );
  box-shadow: 0 0 10px rgba(56, 189, 248, 0.25);
}

.legend-ticks {
  display: flex;
  justify-content: space-between;
  margin-top: 4px;
  font-size: 10px;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
}

.legend-note {
  display: block;
  margin-top: 4px;
  font-size: 9px;
  color: #64748b;
  letter-spacing: 0.3px;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

@media (max-width: 1100px) {
  .heatmap-legend {
    left: 308px;
    bottom: 108px;
  }
  .heatmap-legend.legend-left-collapsed {
    left: 16px;
  }
  .heatmap-legend.legend-bottom-collapsed {
    bottom: 72px;
  }
}

@media (max-width: 1024px), (max-height: 680px) {
  .heatmap-legend {
    left: 16px;
    bottom: 72px;
    width: 186px;
    padding: 7px 10px;
  }
}
</style>
