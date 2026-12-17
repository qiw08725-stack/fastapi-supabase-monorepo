/**
 * 动态水面自定义 GLSL 着色器
 * - 顶点着色器：采样水位 DataTexture，叠加多层 sin/cos 动态水波起伏并计算动态法线
 * - 片元着色器：比较水面高度与地形高程执行淹没裁剪 (discard)，
 *   结合污染物浓度 DataTexture 实现 蓝 -> 青 -> 黄 -> 红 热力着色，
 *   叠加浅水岸线泡沫、半透明深度衰减、方向光高光与菲涅尔反射
 */

export const waterVertexShader = /* glsl */ `
  uniform sampler2D uWaterLevelTex;
  uniform float uTime;
  uniform float uMinWaterLevel;
  uniform float uMaxWaterLevel;

  attribute float aTerrainHeight;

  varying float vWaterHeight;
  varying float vTerrainHeight;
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

    // 仅在有水区域施加完整波幅，岸边浅水区波幅柔和衰减
    float rawDepth = max(0.0, baseWaterH - aTerrainHeight);
    float waveMask = smoothstep(0.0, 0.85, rawDepth);

    // 多层 sin/cos 复合水波（模拟风生涟漪与河道流向涌浪）
    float px = position.x;
    float pz = position.z;

    float w1 = sin(px * 0.42 + pz * 0.28 + uTime * 1.9) * 0.075;
    float w2 = cos(px * 0.31 - pz * 0.52 + uTime * 2.4) * 0.055;
    float w3 = sin((px * 0.85 + pz * 0.72) - uTime * 3.1) * 0.028;
    float w4 = cos((px * 1.25 - pz * 1.05) + uTime * 3.7) * 0.016;
    float wave = (w1 + w2 + w3 + w4) * waveMask;

    // 解析求导构造动态扰动法线，增强高光与菲涅尔反射立体感
    float dwdx = (
      cos(px * 0.42 + pz * 0.28 + uTime * 1.9) * 0.075 * 0.42 -
      sin(px * 0.31 - pz * 0.52 + uTime * 2.4) * 0.055 * 0.31 +
      cos((px * 0.85 + pz * 0.72) - uTime * 3.1) * 0.028 * 0.85 -
      sin((px * 1.25 - pz * 1.05) + uTime * 3.7) * 0.016 * 1.25
    ) * waveMask;

    float dwdz = (
      cos(px * 0.42 + pz * 0.28 + uTime * 1.9) * 0.075 * 0.28 +
      sin(px * 0.31 - pz * 0.52 + uTime * 2.4) * 0.055 * 0.52 +
      cos((px * 0.85 + pz * 0.72) - uTime * 3.1) * 0.028 * 0.72 +
      sin((px * 1.25 - pz * 1.05) + uTime * 3.7) * 0.016 * 1.05
    ) * waveMask;

    vec3 displaced = vec3(px, baseWaterH + wave, pz);
    vWaterHeight = displaced.y;

    vec4 worldPosition = modelMatrix * vec4(displaced, 1.0);
    vWorldPos = worldPosition.xyz;
    vNormal = normalize(mat3(modelMatrix) * normalize(vec3(-dwdx * 2.4, 1.0, -dwdz * 2.4)));

    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`

export const waterFragmentShader = /* glsl */ `
  uniform sampler2D uConcentrationTex;
  uniform float uTime;
  uniform float uShowHeatmap;
  uniform vec3 uLightDir;

  varying float vWaterHeight;
  varying float vTerrainHeight;
  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  /**
   * 污染物热力色带映射：
   * 0.00 蓝（清澈） -> 0.28 青 -> 0.56 黄 -> 0.82 红（重度污染） -> 1.00 深红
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

    // 2. 采样归一化污染物浓度 [0, 1]
    float conc = texture2D(uConcentrationTex, vDataUv).r;

    // 3. 基底颜色计算（热力着色 vs 纯净水体着色）
    float depthFactor = clamp(depth / 5.5, 0.0, 1.0);
    vec3 shallowWater = vec3(0.10, 0.60, 0.74);
    vec3 deepWater    = vec3(0.03, 0.22, 0.46);
    vec3 cleanColor   = mix(shallowWater, deepWater, depthFactor);

    vec3 baseColor = cleanColor;
    if (uShowHeatmap > 0.5) {
      vec3 heatColor = concentrationRamp(conc);
      // 低浓度区域保留深浅水层次感，高浓度区域呈现醒目热力过渡
      float heatBlend = smoothstep(0.03, 0.20, conc);
      baseColor = mix(cleanColor, heatColor, 0.25 + 0.75 * heatBlend);
    }

    // 4. 光照 + 菲涅尔高光
    vec3 N = normalize(vNormal);
    vec3 V = normalize(cameraPosition - vWorldPos);
    vec3 L = normalize(uLightDir);
    vec3 H = normalize(L + V);

    float diffuse = max(dot(N, L), 0.0) * 0.55 + 0.45;
    float spec = pow(max(dot(N, H), 0.0), 72.0) * 0.65;
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.2);

    vec3 skyTint = vec3(0.45, 0.82, 1.0);
    vec3 litColor = baseColor * diffuse + skyTint * fresnel * 0.48 + vec3(0.92, 0.97, 1.0) * spec;

    // 5. 岸线淹没边界微光/浅水泡沫，直观凸显水位上涨吞没岸坡的轮廓
    float shorelineFoam = (1.0 - smoothstep(0.02, 0.26, depth));
    float foamPulse = 0.78 + 0.22 * sin(vWorldPos.x * 0.8 + vWorldPos.z * 0.8 - uTime * 2.5);
    vec3 foamColor = mix(vec3(0.62, 0.92, 1.0), vec3(1.0, 0.90, 0.70), conc * uShowHeatmap);
    litColor = mix(litColor, foamColor, shorelineFoam * 0.42 * foamPulse);

    // 6. 半透明控制（浅水偏透、深水与重污染区更凝实）
    float alpha = mix(0.64, 0.88, depthFactor);
    if (uShowHeatmap > 0.5) {
      alpha = mix(alpha, 0.93, smoothstep(0.45, 0.9, conc));
    }
    alpha = clamp(alpha + fresnel * 0.12, 0.58, 0.95);

    gl_FragColor = vec4(litColor, alpha);
  }
`
