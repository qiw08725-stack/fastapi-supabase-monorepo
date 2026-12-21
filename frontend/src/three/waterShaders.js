/**
 * 动态水面自定义 GLSL 着色器
 * - 集中可调波浪参数：WATER_WAVE_CONFIG
 * - 顶点着色器：采样水位 DataTexture，叠加 6 组多角度正反向交叉波浪（原地干涉荡漾，无单一漂移方向），
 *   解析偏导数实时计算扰动法线
 * - 片元着色器：淹没裁剪 (discard)、浓度热力色带 + 原地微动边界、微细法线闪烁高光、
 *   菲涅尔反射、原地干涉焦散亮纹与浅水呼吸泡沫边缘
 */

export const WATER_WAVE_CONFIG = {
  /** 全局波幅倍率（uWaveAmplitude），默认视角下清晰可见原地起伏 */
  waveAmplitude: 0.36,
  /** 全局波速倍率（uWaveSpeed），控制荡漾与高光闪烁快慢 */
  waveSpeed: 1.35,
  /** 全局空间波频倍率（uWaveFrequency），越大波纹越密集 */
  waveFrequency: 1.0,
  /** 动态法线扰动强度（uNormalStrength），增强波峰波谷明暗与高光移动 */
  normalStrength: 3.2
}

export const waterVertexShader = /* glsl */ `
  uniform sampler2D uWaterLevelTex;
  uniform float uTime;
  uniform float uMinWaterLevel;
  uniform float uMaxWaterLevel;
  uniform float uWaveAmplitude;
  uniform float uWaveSpeed;
  uniform float uWaveFrequency;
  uniform float uNormalStrength;

  attribute float aTerrainHeight;

  varying float vWaterHeight;
  varying float vTerrainHeight;
  varying float vWaveOffset;
  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  void main() {
    // PlaneGeometry 旋转 -90° 到 XZ 平面后，uv.x 对应 X (0..1)，1.0 - uv.y 对应 Z (0..1)
    vec2 dataUv = vec2(uv.x, 1.0 - uv.y);
    vDataUv = dataUv;
    vTerrainHeight = aTerrainHeight;

    // 从 DataTexture 解码当前网格点水位绝对高程
    float normLevel = texture2D(uWaterLevelTex, dataUv).r;
    float baseWaterH = mix(uMinWaterLevel, uMaxWaterLevel, normLevel);

    // 保留岸边浅水 20% 起伏，避免水位边界完全静止
    float rawDepth = max(0.0, baseWaterH - aTerrainHeight);
    float waveMask = mix(0.20, 1.0, smoothstep(0.0, 0.65, rawDepth));
    float ampScale = uWaveAmplitude * waveMask;

    float t = uTime * uWaveSpeed;
    float freqScale = uWaveFrequency;
    vec2 p = position.xz;

    // 6 组交叉/对向平衡波（合成动量趋近于 0，呈现自然原地起伏干涉）
    vec2 d1 = normalize(vec2(1.0, 0.28));
    float k1 = 0.36 * freqScale;
    float a1 = 0.34;
    float ph1 = dot(p, d1) * k1 + t * 2.1;
    float w1 = sin(ph1) * a1;
    float dw1 = cos(ph1) * a1 * k1;

    vec2 d2 = normalize(vec2(-0.92, 0.38));
    float k2 = 0.41 * freqScale;
    float a2 = 0.30;
    float ph2 = dot(p, d2) * k2 + t * 2.45;
    float w2 = cos(ph2) * a2;
    float dw2 = -sin(ph2) * a2 * k2;

    vec2 d3 = normalize(vec2(0.25, 1.0));
    float k3 = 0.52 * freqScale;
    float a3 = 0.24;
    float ph3 = dot(p, d3) * k3 - t * 2.85;
    float w3 = sin(ph3) * a3;
    float dw3 = cos(ph3) * a3 * k3;

    vec2 d4 = normalize(vec2(-0.34, -0.94));
    float k4 = 0.58 * freqScale;
    float a4 = 0.20;
    float ph4 = dot(p, d4) * k4 - t * 3.15;
    float w4 = cos(ph4) * a4;
    float dw4 = -sin(ph4) * a4 * k4;

    vec2 d5 = normalize(vec2(0.76, -0.65));
    float k5 = 0.88 * freqScale;
    float a5 = 0.14;
    float ph5 = dot(p, d5) * k5 + t * 3.60;
    float w5 = sin(ph5) * a5;
    float dw5 = cos(ph5) * a5 * k5;

    vec2 d6 = normalize(vec2(-0.68, -0.73));
    float k6 = 1.15 * freqScale;
    float a6 = 0.10;
    float ph6 = dot(p, d6) * k6 - t * 4.10;
    float w6 = cos(ph6) * a6;
    float dw6 = -sin(ph6) * a6 * k6;

    float wave = (w1 + w2 + w3 + w4 + w5 + w6) * ampScale;

    // 精确解析偏导数实时计算扰动法线
    float dwdx = (
      dw1 * d1.x + dw2 * d2.x + dw3 * d3.x +
      dw4 * d4.x + dw5 * d5.x + dw6 * d6.x
    ) * ampScale;

    float dwdz = (
      dw1 * d1.y + dw2 * d2.y + dw3 * d3.y +
      dw4 * d4.y + dw5 * d5.y + dw6 * d6.y
    ) * ampScale;

    vWaveOffset = wave;
    vec3 displaced = vec3(p.x, baseWaterH + wave, p.y);
    vWaterHeight = displaced.y;

    vec4 worldPosition = modelMatrix * vec4(displaced, 1.0);
    vWorldPos = worldPosition.xyz;
    vNormal = normalize(
      mat3(modelMatrix) * normalize(vec3(-dwdx * uNormalStrength, 1.0, -dwdz * uNormalStrength))
    );

    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`

export const waterFragmentShader = /* glsl */ `
  uniform sampler2D uConcentrationTex;
  uniform float uTime;
  uniform float uWaveSpeed;
  uniform float uWaveFrequency;
  uniform float uShowHeatmap;
  uniform vec3 uLightDir;

  varying float vWaterHeight;
  varying float vTerrainHeight;
  varying float vWaveOffset;
  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  /**
   * 污染物热力色带映射：
   * 0.00 蓝（清澈） -> 0.25 青 -> 0.55 黄 -> 0.80 橙 -> 1.00 红（重度污染）
   */
  vec3 concentrationRamp(float t) {
    vec3 cBlue   = vec3(0.05, 0.35, 0.68);
    vec3 cCyan   = vec3(0.04, 0.78, 0.86);
    vec3 cYellow = vec3(0.98, 0.84, 0.14);
    vec3 cOrange = vec3(0.98, 0.45, 0.12);
    vec3 cRed    = vec3(0.90, 0.12, 0.18);

    if (t < 0.25) {
      return mix(cBlue, cCyan, smoothstep(0.0, 0.25, t));
    } else if (t < 0.55) {
      return mix(cCyan, cYellow, smoothstep(0.25, 0.55, t));
    } else if (t < 0.80) {
      return mix(cYellow, cOrange, smoothstep(0.55, 0.80, t));
    } else {
      return mix(cOrange, cRed, smoothstep(0.80, 1.0, t));
    }
  }

  void main() {
    // 1. 淹没裁剪逻辑：水面绝对高程低于地形高程的像素直接丢弃
    float depth = vWaterHeight - vTerrainHeight;
    if (depth < 0.02) {
      discard;
    }

    float t = uTime * uWaveSpeed;
    float f = uWaveFrequency;

    // 2. 采样归一化污染物浓度 [0, 1]，叠加零均值原地驻波扰动让热力边界微微晃动
    vec2 concWobble = vec2(
      sin(vWorldPos.z * 0.55 * f + t * 1.6) * cos(vWorldPos.x * 0.45 * f - t * 1.25),
      cos(vWorldPos.x * 0.52 * f + t * 1.45) * sin(vWorldPos.z * 0.48 * f - t * 1.55)
    ) * 0.0045;
    float conc = texture2D(uConcentrationTex, clamp(vDataUv + concWobble, 0.0, 1.0)).r;
    float edgeOsc = sin(vWorldPos.x * 0.72 * f + t * 1.8) * cos(vWorldPos.z * 0.68 * f - t * 1.5);
    float edgeBand = smoothstep(0.05, 0.30, conc) * (1.0 - smoothstep(0.75, 0.98, conc));
    conc = clamp(conc + edgeOsc * 0.028 * edgeBand, 0.0, 1.0);

    // 3. 基底颜色计算（热力着色 vs 纯净水体着色）+ 波峰轻微提亮增强立体起伏感
    float depthFactor = clamp(depth / 5.5, 0.0, 1.0);
    vec3 shallowWater = vec3(0.10, 0.60, 0.74);
    vec3 deepWater    = vec3(0.03, 0.22, 0.46);
    vec3 cleanColor   = mix(shallowWater, deepWater, depthFactor);

    vec3 baseColor = cleanColor;
    if (uShowHeatmap > 0.5) {
      vec3 heatColor = concentrationRamp(conc);
      float heatBlend = smoothstep(0.03, 0.20, conc);
      baseColor = mix(cleanColor, heatColor, 0.25 + 0.75 * heatBlend);
    }
    baseColor *= (1.0 + clamp(vWaveOffset * 0.22, -0.08, 0.12));

    // 4. 片元级微细交叉涟漪法线扰动（原地闪烁，无单一平移方向）
    float mx1 = cos(vWorldPos.x * 1.65 * f + t * 2.6) * sin(vWorldPos.z * 1.55 * f - t * 2.2);
    float mz1 = sin(vWorldPos.x * 1.55 * f - t * 2.1) * cos(vWorldPos.z * 1.65 * f + t * 2.5);
    float mx2 = sin((vWorldPos.x + vWorldPos.z) * 1.65 * f - t * 3.1) - sin((vWorldPos.x - vWorldPos.z) * 1.72 * f + t * 2.9);
    float mz2 = cos((vWorldPos.z - vWorldPos.x) * 1.65 * f + t * 3.0) - cos((vWorldPos.x + vWorldPos.z) * 1.72 * f - t * 2.8);
    vec3 microPerturb = vec3(mx1 * 0.65 + mx2 * 0.35, 0.0, mz1 * 0.65 + mz2 * 0.35) * 0.14;

    // 5. 光照 + 双层镜面高光闪烁 + 菲涅尔反射
    vec3 N = normalize(vNormal + microPerturb);
    vec3 V = normalize(cameraPosition - vWorldPos);
    vec3 L = normalize(uLightDir);
    vec3 H = normalize(L + V);

    float diffuse = max(dot(N, L), 0.0) * 0.62 + 0.38;
    float ndh = max(dot(N, H), 0.0);
    float specBroad = pow(ndh, 42.0) * 0.85;
    float specGlint = pow(ndh, 150.0) * 0.75;
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 2.8);

    vec3 skyTint = vec3(0.46, 0.84, 1.0);
    vec3 litColor =
      baseColor * diffuse +
      skyTint * fresnel * 0.55 +
      vec3(0.92, 0.98, 1.0) * (specBroad + specGlint);

    // 6. 原地干涉焦散/亮纹（多组交错驻波叠加，不做单向 UV 平移）
    vec2 cp1 = vec2(vWorldPos.x * 0.82 + vWorldPos.z * 0.57, -vWorldPos.x * 0.57 + vWorldPos.z * 0.82) * f;
    vec2 cp2 = vec2(vWorldPos.x * 0.61 - vWorldPos.z * 0.79, vWorldPos.x * 0.79 + vWorldPos.z * 0.61) * f;
    float cA = sin(cp1.x * 1.15 + t * 1.7) * cos(cp1.y * 1.12 - t * 1.5);
    float cB = sin(cp2.x * 1.38 - t * 2.0) * cos(cp2.y * 1.32 + t * 1.8);
    float caustic = pow(clamp(0.5 + 0.5 * (cA + cB) * 0.68, 0.0, 1.0), 3.0);
    float causticMask = smoothstep(0.15, 2.5, depth);
    litColor += mix(vec3(0.55, 0.92, 1.0), vec3(1.0, 0.95, 0.78), conc * uShowHeatmap * 0.5) * caustic * 0.14 * causticMask;

    // 7. 浅水岸线呼吸泡沫带（随 uTime 原地进退拍打）
    float breathWave = sin(vWorldPos.x * 0.58 * f + t * 2.1) * cos(vWorldPos.z * 0.54 * f - t * 1.75);
    float foamWidth = 0.34 + 0.14 * breathWave;
    float shorelineFoam = 1.0 - smoothstep(0.02, foamWidth, depth);
    float lappingRipple =
      smoothstep(0.28, 0.36 + 0.06 * breathWave, depth) *
      (1.0 - smoothstep(0.42 + 0.06 * breathWave, 0.56, depth)) *
      (0.5 + 0.5 * breathWave);
    vec3 foamColor = mix(vec3(0.76, 0.95, 1.0), vec3(1.0, 0.93, 0.78), conc * uShowHeatmap * 0.6);
    float foamStrength = clamp(shorelineFoam * 0.62 + lappingRipple * 0.28, 0.0, 0.78);
    litColor = mix(litColor, foamColor, foamStrength);

    // 8. 半透明控制（浅水偏透、深水与重污染区更凝实）
    float alpha = mix(0.64, 0.88, depthFactor);
    if (uShowHeatmap > 0.5) {
      alpha = mix(alpha, 0.93, smoothstep(0.45, 0.9, conc));
    }
    alpha = clamp(alpha + fresnel * 0.12 + shorelineFoam * 0.14, 0.60, 0.96);

    gl_FragColor = vec4(litColor, alpha);
  }
`
