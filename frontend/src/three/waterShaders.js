/**
 * 东海 DO 反演热力平面 GLSL 着色器
 * =========================================================================
 * 纯热力展示层：把 32×32 归一化 [0,1] DO 矩阵（经双线性上采样到 128×128）
 * 直接映射为深蓝→青→绿→黄→橙的 DO 色阶。
 *
 * 已移除（与纯热力平面无关）：
 *   - 波浪顶点位移 / 焦散 / 菲涅尔 / 泡沫 / 淹没裁剪
 *   - 地形起伏相关 uniforms（uWaveAmplitude / uCausticsStrength 等）
 * =========================================================================
 */

export const WATER_WAVE_CONFIG = {
  /** 热力着色不透明度 */
  heatmapOpacity: 0.96
}

export const waterVertexShader = /* glsl */ `
  uniform float uTime;

  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  void main() {
    // PlaneGeometry 旋转 -90° 到 XZ 平面后，uv.x 对应 X，1.0 - uv.y 对应 Z
    vDataUv = vec2(uv.x, 1.0 - uv.y);

    // 纯热力平面：顶点位置不做任何波浪位移，仅保留极轻微呼吸感避免完全死平
    vec3 displaced = position;
    displaced.y += sin(position.x * 0.35 + uTime * 0.8) * 0.04
                 + cos(position.z * 0.32 - uTime * 0.6) * 0.04;

    vec4 worldPosition = modelMatrix * vec4(displaced, 1.0);
    vWorldPos = worldPosition.xyz;
    vNormal = normalize(mat3(modelMatrix) * vec3(0.0, 1.0, 0.0));

    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`

export const waterFragmentShader = /* glsl */ `
  uniform sampler2D uConcentrationTex;
  uniform float uTime;
  uniform float uHeatmapOpacity;
  uniform float uShowHeatmap;
  uniform vec3 uLightDir;

  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  /**
   * 溶解氧热力色带映射（与左下角图例色条 1:1 对应）：
   * 0.00 深靛蓝 → 0.22 湖蓝 → 0.46 青 → 0.66 健康绿 → 0.82 明黄 → 1.00 暖橙
   */
  vec3 concentrationRamp(float t) {
    vec3 cDeepBlue = vec3(0.118, 0.227, 0.541);  // #1e3a8a
    vec3 cBlue     = vec3(0.145, 0.380, 0.922);  // #2563eb
    vec3 cCyan     = vec3(0.024, 0.714, 0.831);  // #06b6d4
    vec3 cGreen    = vec3(0.133, 0.773, 0.369);  // #22c55e
    vec3 cYellow   = vec3(0.980, 0.800, 0.082);  // #facc15
    vec3 cOrange   = vec3(0.976, 0.451, 0.086);  // #f97316

    if (t < 0.22) {
      return mix(cDeepBlue, cBlue, smoothstep(0.0, 0.22, t));
    } else if (t < 0.46) {
      return mix(cBlue, cCyan, smoothstep(0.22, 0.46, t));
    } else if (t < 0.66) {
      return mix(cCyan, cGreen, smoothstep(0.46, 0.66, t));
    } else if (t < 0.82) {
      return mix(cGreen, cYellow, smoothstep(0.66, 0.82, t));
    } else {
      return mix(cYellow, cOrange, smoothstep(0.82, 1.0, t));
    }
  }

  void main() {
    // 采样归一化 DO 浓度 [0, 1]
    float conc = texture2D(uConcentrationTex, vDataUv).r;

    // 热力模式直接使用 DO 色阶；非热力模式退化为深蓝水面底色
    float heatActive = step(0.5, uShowHeatmap);
    vec3 heatColor = concentrationRamp(conc);
    vec3 cleanColor = vec3(0.09, 0.32, 0.55);

    vec3 baseColor = mix(cleanColor, heatColor, heatActive);

    // 简单漫反射光照（让平面有轻微立体感）
    vec3 N = normalize(vNormal);
    vec3 L = normalize(uLightDir);
    float ndl = max(dot(N, L), 0.0);
    float diffuse = mix(0.65, 0.92, heatActive) + 0.18 * ndl;

    vec3 litColor = baseColor * diffuse;

    // 不透明度：热力模式较高，非热力模式半透明
    float alpha = mix(0.55, uHeatmapOpacity, heatActive);

    gl_FragColor = vec4(clamp(litColor, 0.0, 1.0), alpha);
  }
`
