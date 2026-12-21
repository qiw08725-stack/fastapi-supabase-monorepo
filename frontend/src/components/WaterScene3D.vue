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
        <span class="legend-title">污染物浓度 (mg/L)</span>
        <div class="legend-bar"></div>
        <div class="legend-ticks">
          <span>0</span>
          <span>20</span>
          <span>45</span>
          <span>65</span>
          <span>85+</span>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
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
  waterLevelMatrix: {
    type: Object, // Float32Array
    required: true
  },
  concentrationMatrix: {
    type: Object, // Float32Array
    required: true
  },
  showHeatmap: {
    type: Boolean,
    default: true
  },
  showWireframe: {
    type: Boolean,
    default: false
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

const containerRef = ref(null)

// Three.js 核心对象引用（非响应式，避免 Vue Proxy 代理开销）
let renderer = null
let scene = null
let camera = null
let controls = null
let animationFrameId = null
let clock = null

let waterLevelTex = null
let concentrationTex = null
let waterLevelBuffer = null
let concentrationBuffer = null
let waterUniforms = null
let terrainWireframeMesh = null
let outletRingMesh = null
let outletBeamMesh = null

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
 * 根据高程生成自然地形渐变色：
 * 深谷灰褐 -> 坡地暗绿 -> 山脊浅灰
 */
function getTerrainColor(elevation) {
  const cValley = new THREE.Color('#423b34') // 深谷灰褐
  const cBank = new THREE.Color('#2c4b39')   // 湿润岸坡暗绿
  const cSlope = new THREE.Color('#3b5d47')  // 中坡森绿
  const cRock = new THREE.Color('#6f7e8a')   // 高坡岩灰
  const cRidge = new THREE.Color('#b6c4d1')  // 山脊浅灰

  const color = new THREE.Color()
  if (elevation < 2.6) {
    const t = THREE.MathUtils.clamp((elevation - 0.3) / 2.3, 0, 1)
    color.copy(cValley).lerp(cBank, t)
  } else if (elevation < 5.6) {
    const t = (elevation - 2.6) / 3.0
    color.copy(cBank).lerp(cSlope, t)
  } else if (elevation < 8.4) {
    const t = (elevation - 5.6) / 2.8
    color.copy(cSlope).lerp(cRock, t)
  } else {
    const t = THREE.MathUtils.clamp((elevation - 8.4) / 3.4, 0, 1)
    color.copy(cRock).lerp(cRidge, t)
  }

  return color
}

/**
 * 创建底层静态 DEM 地形网格（128 × 128 高细分 PlaneGeometry）
 */
function createTerrainLayer() {
  const { worldSize } = TERRAIN_CONFIG
  const geometry = new THREE.PlaneGeometry(worldSize, worldSize, GRID_SIZE, GRID_SIZE)
  geometry.rotateX(-Math.PI / 2)

  const posAttr = geometry.attributes.position
  const vertexCount = posAttr.count
  const colors = new Float32Array(vertexCount * 3)
  const terrainHeights = new Float32Array(vertexCount)

  for (let i = 0; i < vertexCount; i++) {
    const x = posAttr.getX(i)
    const z = posAttr.getZ(i)
    const u = (x + worldSize / 2) / worldSize
    const v = (z + worldSize / 2) / worldSize

    const h = sampleTerrainElevation(u, v)
    posAttr.setY(i, h)
    terrainHeights[i] = h

    const col = getTerrainColor(h)
    colors[i * 3] = col.r
    colors[i * 3 + 1] = col.g
    colors[i * 3 + 2] = col.b
  }

  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geometry.computeVertexNormals()

  const terrainMaterial = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.88,
    metalness: 0.06,
    flatShading: false
  })

  const terrainMesh = new THREE.Mesh(geometry, terrainMaterial)
  terrainMesh.receiveShadow = true
  scene.add(terrainMesh)

  // 可开关的科技感青色地形线框叠加层
  const wireframeMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    wireframe: true,
    transparent: true,
    opacity: 0.22,
    depthWrite: false
  })
  terrainWireframeMesh = new THREE.Mesh(geometry, wireframeMat)
  terrainWireframeMesh.position.y = 0.04
  terrainWireframeMesh.visible = props.showWireframe
  scene.add(terrainWireframeMesh)

  // 底部科技沙盘边框与微弱网格参考面
  const gridHelper = new THREE.GridHelper(worldSize + 24, 26, 0x1e3a5f, 0x0f223d)
  gridHelper.position.y = -0.2
  scene.add(gridHelper)

  const borderGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(worldSize, 0.4, worldSize))
  const borderMat = new THREE.LineBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.38
  })
  const borderLines = new THREE.LineSegments(borderGeo, borderMat)
  borderLines.position.y = 0.0
  scene.add(borderLines)

  return terrainHeights
}

/**
 * 创建排污口 3D 脉冲信标（左上方岸边）
 */
function createOutletBeacon() {
  const { worldSize, outletUV } = TERRAIN_CONFIG
  const x = (outletUV.u - 0.5) * worldSize
  const z = (outletUV.v - 0.5) * worldSize
  const y = sampleTerrainElevation(outletUV.u, outletUV.v)

  // 脉冲扩散环
  const ringGeo = new THREE.RingGeometry(0.85, 1.35, 32)
  ringGeo.rotateX(-Math.PI / 2)
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0xf97316,
    side: THREE.DoubleSide,
    transparent: true,
    opacity: 0.85,
    depthWrite: false
  })
  outletRingMesh = new THREE.Mesh(ringGeo, ringMat)
  outletRingMesh.position.set(x, y + 1.1, z)
  scene.add(outletRingMesh)

  // 垂直光柱指示器
  const beamGeo = new THREE.CylinderGeometry(0.18, 0.35, 4.2, 16, 1, true)
  const beamMat = new THREE.MeshBasicMaterial({
    color: 0xef4444,
    transparent: true,
    opacity: 0.45,
    side: THREE.DoubleSide,
    depthWrite: false
  })
  outletBeamMesh = new THREE.Mesh(beamGeo, beamMat)
  outletBeamMesh.position.set(x, y + 2.8, z)
  scene.add(outletBeamMesh)
}

/**
 * 创建上层动态水面网格（128 × 128 PlaneGeometry + 自定义 ShaderMaterial + DataTexture）
 */
function createWaterLayer(terrainHeights) {
  const { worldSize, minWaterLevel, maxWaterLevel } = TERRAIN_CONFIG
  const waterGeo = new THREE.PlaneGeometry(worldSize, worldSize, GRID_SIZE, GRID_SIZE)
  waterGeo.rotateX(-Math.PI / 2)

  // 将精确地形高程挂载为顶点属性，供片元着色器做无锯齿淹没裁剪
  waterGeo.setAttribute('aTerrainHeight', new THREE.BufferAttribute(terrainHeights, 1))

  // 初始化两张 128×128 RGBA DataTexture（兼容所有 WebGL 环境并支持平滑双线性过滤）
  waterLevelBuffer = new Uint8Array(GRID_SIZE * GRID_SIZE * 4)
  concentrationBuffer = new Uint8Array(GRID_SIZE * GRID_SIZE * 4)

  waterLevelTex = new THREE.DataTexture(
    waterLevelBuffer,
    GRID_SIZE,
    GRID_SIZE,
    THREE.RGBAFormat,
    THREE.UnsignedByteType
  )
  waterLevelTex.minFilter = THREE.LinearFilter
  waterLevelTex.magFilter = THREE.LinearFilter
  waterLevelTex.wrapS = THREE.ClampToEdgeWrapping
  waterLevelTex.wrapT = THREE.ClampToEdgeWrapping
  waterLevelTex.flipY = false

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
    uWaterLevelTex: { value: waterLevelTex },
    uConcentrationTex: { value: concentrationTex },
    uMinWaterLevel: { value: minWaterLevel },
    uMaxWaterLevel: { value: maxWaterLevel },
    uWaveAmplitude: { value: WATER_WAVE_CONFIG.waveAmplitude },
    uWaveSpeed: { value: WATER_WAVE_CONFIG.waveSpeed },
    uWaveFrequency: { value: WATER_WAVE_CONFIG.waveFrequency },
    uNormalStrength: { value: WATER_WAVE_CONFIG.normalStrength },
    uCausticsStrength: { value: WATER_WAVE_CONFIG.causticsStrength },
    uSpecularStrength: { value: WATER_WAVE_CONFIG.specularStrength },
    uFresnelStrength: { value: WATER_WAVE_CONFIG.fresnelStrength },
    uHeatmapOpacity: { value: WATER_WAVE_CONFIG.heatmapOpacity },
    uShowHeatmap: { value: props.showHeatmap ? 1.0 : 0.0 },
    uLightDir: { value: new THREE.Vector3(0.45, 0.78, 0.42).normalize() }
  }

  // 关闭 toneMapped 以直出精确 sRGB 热力色阶，避免 ACES Filmic 高光去饱和把红橙色冲淡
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

  syncTextures(props.waterLevelMatrix, props.concentrationMatrix)
}

/**
 * 将最新的水位与污染物 Float32 矩阵写入 DataTexture 并触发 GPU 更新
 */
function syncTextures(levelMat, concMat) {
  if (!waterLevelTex || !concentrationTex || !levelMat || !concMat) return

  const { minWaterLevel, maxWaterLevel } = TERRAIN_CONFIG
  const levelSpan = maxWaterLevel - minWaterLevel
  const len = GRID_SIZE * GRID_SIZE

  for (let i = 0; i < len; i++) {
    const normLevel = THREE.MathUtils.clamp((levelMat[i] - minWaterLevel) / levelSpan, 0, 1)
    const byteL = Math.round(normLevel * 255)
    const p = i * 4
    waterLevelBuffer[p] = byteL
    waterLevelBuffer[p + 1] = byteL
    waterLevelBuffer[p + 2] = byteL
    waterLevelBuffer[p + 3] = 255

    const normConc = THREE.MathUtils.clamp(concMat[i], 0, 1)
    const byteC = Math.round(normConc * 255)
    concentrationBuffer[p] = byteC
    concentrationBuffer[p + 1] = byteC
    concentrationBuffer[p + 2] = byteC
    concentrationBuffer[p + 3] = 255
  }

  waterLevelTex.needsUpdate = true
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

  const terrainHeights = createTerrainLayer()
  createWaterLayer(terrainHeights)
  createOutletBeacon()

  clock = new THREE.Clock()
  elapsedTime = 0

  const animate = () => {
    animationFrameId = requestAnimationFrame(animate)
    // 始终按真实 delta 递增，与时间轴播放/暂停完全解耦
    const delta = Math.min(clock.getDelta(), 0.05)
    elapsedTime += delta

    if (waterUniforms) {
      waterUniforms.uTime.value = elapsedTime
    }

    // 排污口信标脉冲呼吸动效
    if (outletRingMesh) {
      const pulse = 1 + 0.35 * Math.sin(elapsedTime * 3.2)
      outletRingMesh.scale.set(pulse, pulse, 1)
      outletRingMesh.material.opacity = 0.45 + 0.4 * (0.5 + 0.5 * Math.cos(elapsedTime * 3.2))
    }
    if (outletBeamMesh) {
      outletBeamMesh.material.opacity = 0.32 + 0.18 * Math.sin(elapsedTime * 2.4)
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
  () => [props.waterLevelMatrix, props.concentrationMatrix],
  ([levelMat, concMat]) => {
    syncTextures(levelMat, concMat)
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

watch(
  () => props.showWireframe,
  (val) => {
    if (terrainWireframeMesh) {
      terrainWireframeMesh.visible = val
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
  if (waterLevelTex) waterLevelTex.dispose()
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
    #0b4f9c 0%,
    #08b8d4 22%,
    #facc15 46%,
    #f97316 66%,
    #e11d2e 82%,
    #991b1b 100%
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
