/**
 * 动态水面自定义 GLSL 着色器
 * - 集中可调参数：WATER_WAVE_CONFIG（直接对应 ShaderMaterial uniforms）
 * - 顶点着色器：采样水位 DataTexture，叠加 5 组非正交、长波长、无理数频率比例的平衡波浪，
 *   保持柔和连续的原地起伏（无单一漂移方向、无细碎格子感）
 * - 片元着色器：淹没裁剪 (discard)、与图例 1:1 对应的 sRGB 饱和热力色阶、
 *   热力模式下大幅压低高光/菲涅尔/焦散权重以防泛白冲淡、轻度域名扭曲弱焦散（可设为 0 关闭）、
 *   浓度自适应不透明度与柔和浅水呼吸泡沫边缘
 */

export const WATER_WAVE_CONFIG = {
  /** 焦散/干涉亮纹强度 (uCausticsStrength)，默认极低；设为 0 可完全关闭 */
  causticsStrength: 0.04,
  /** 镜面高光基础强度 (uSpecularStrength)，开启热力着色时会在高浓度区进一步衰减 */
  specularStrength: 0.28,
  /** 菲涅尔反射基础强度 (uFresnelStrength)，开启热力着色时会在高浓度区进一步衰减 */
  fresnelStrength: 0.26,
  /** 全局波幅倍率 (uWaveAmplitude)，保留默认视角下清晰柔和的原地起伏 */
  waveAmplitude: 0.34,
  /** 全局波速倍率 (uWaveSpeed)，控制起伏与岸边拍水快慢 */
  waveSpeed: 1.15,
  /** 全局空间波频倍率 (uWaveFrequency)，适当拉长波长消除细碎格子感 */
  waveFrequency: 0.72,
  /** 动态法线扰动强度 (uNormalStrength)，柔和过渡 */
  normalStrength: 1.65,
  /** 热力着色中高浓度区目标不透明度 (uHeatmapOpacity)，减少灰暗地形底色稀释 */
  heatmapOpacity: 0.94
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

    // 5 组非正交（五边形错角 ~14° / 86° / 158° / 232° / 304°）、长波长、非整数倍频率平衡波
    // 正负相位交替，避免单一方向平推，呈现柔和连续的原地起伏荡漾
    vec2 d1 = vec2(0.970, 0.242);
    float k1 = 0.26 * freqScale;
    float a1 = 0.38;
    float ph1 = dot(p, d1) * k1 + t * 1.65;
    float w1 = sin(ph1) * a1;
    float dw1 = cos(ph1) * a1 * k1;

    vec2 d2 = vec2(0.070, 0.998);
    float k2 = 0.31 * freqScale;
    float a2 = 0.32;
    float ph2 = dot(p, d2) * k2 - t * 1.95;
    float w2 = cos(ph2) * a2;
    float dw2 = -sin(ph2) * a2 * k2;

    vec2 d3 = vec2(-0.927, 0.375);
    float k3 = 0.39 * freqScale;
    float a3 = 0.24;
    float ph3 = dot(p, d3) * k3 + t * 2.25;
    float w3 = sin(ph3) * a3;
    float dw3 = cos(ph3) * a3 * k3;

    vec2 d4 = vec2(-0.616, -0.788);
    float k4 = 0.48 * freqScale;
    float a4 = 0.16;
    float ph4 = dot(p, d4) * k4 - t * 2.55;
    float w4 = cos(ph4) * a4;
    float dw4 = -sin(ph4) * a4 * k4;

    vec2 d5 = vec2(0.559, -0.829);
    float k5 = 0.62 * freqScale;
    float a5 = 0.09;
    float ph5 = dot(p, d5) * k5 + t * 2.95;
    float w5 = sin(ph5) * a5;
    float dw5 = cos(ph5) * a5 * k5;

    float wave = (w1 + w2 + w3 + w4 + w5) * ampScale;

    // 精确解析偏导数实时计算柔和扰动法线
    float dwdx = (
      dw1 * d1.x + dw2 * d2.x + dw3 * d3.x + dw4 * d4.x + dw5 * d5.x
    ) * ampScale;

    float dwdz = (
      dw1 * d1.y + dw2 * d2.y + dw3 * d3.y + dw4 * d4.y + dw5 * d5.y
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
  uniform float uCausticsStrength;
  uniform float uSpecularStrength;
  uniform float uFresnelStrength;
  uniform float uHeatmapOpacity;
  uniform float uShowHeatmap;
  uniform vec3 uLightDir;

  varying float vWaterHeight;
  varying float vTerrainHeight;
  varying float vWaveOffset;
  varying vec2 vDataUv;
  varying vec3 vWorldPos;
  varying vec3 vNormal;

  /**
   * 溶解氧热力色带映射（sRGB 直出，与左下角图例 2 / 4 / 6 / 8 / 10+ mg/L 1:1 对应）：
   * 语义：低氧(差/危险) -> 健康区间(绿) -> 过饱和(异常暖色)
   * 0.00 深靛蓝 (#1e3a8a 低氧危险) -> 0.22 湖蓝 (#2563eb 偏低)
   * -> 0.46 青 (#06b6d4 趋中) -> 0.66 健康绿 (#22c55e 溶解氧适宜)
   * -> 0.82 明黄 (#facc15 偏高) -> 1.00 暖橙 (#f97316 过饱和异常)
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
    // 1. 淹没裁剪逻辑：水面绝对高程低于地形高程的像素直接丢弃
    float depth = vWaterHeight - vTerrainHeight;
    if (depth < 0.02) {
      discard;
    }

    float t = uTime * uWaveSpeed;
    float f = uWaveFrequency;
    vec2 wp = vWorldPos.xz;

    // 2. 采样归一化溶解氧浓度 [0, 1]，使用非正交角度做轻量原地边缘微动
    float wA = dot(wp, vec2(0.934, 0.358));  // ~21°
    float wB = dot(wp, vec2(-0.731, 0.682)); // ~137°
    vec2 concWobble = vec2(
      sin(wA * 0.43 * f + t * 1.35) + cos(wB * 0.37 * f - t * 1.15),
      cos(wB * 0.41 * f + t * 1.25) - sin(wA * 0.35 * f - t * 1.45)
    ) * 0.0028;
    float conc = texture2D(uConcentrationTex, clamp(vDataUv + concWobble, 0.0, 1.0)).r;
    float edgeOsc = sin(wA * 0.57 * f + t * 1.4) * 0.5 + cos(wB * 0.49 * f - t * 1.25) * 0.5;
    float edgeBand = smoothstep(0.05, 0.28, conc) * (1.0 - smoothstep(0.76, 0.98, conc));
    conc = clamp(conc + edgeOsc * 0.022 * edgeBand, 0.0, 1.0);

    // 3. 基底颜色计算（热力色阶优先清晰饱满）
    float depthFactor = clamp(depth / 5.5, 0.0, 1.0);
    float heatActive = step(0.5, uShowHeatmap);
    float highConc = smoothstep(0.22, 0.72, conc);

    vec3 shallowWater = vec3(0.09, 0.56, 0.72);
    vec3 deepWater    = vec3(0.03, 0.21, 0.44);
    vec3 cleanColor   = mix(shallowWater, deepWater, depthFactor);

    vec3 baseColor = cleanColor;
    if (heatActive > 0.5) {
      vec3 heatColor = concentrationRamp(conc);
      // 低浓度保留轻微水深蓝青感，中高浓度完全忠实呈现图例色阶
      float heatBlend = smoothstep(0.015, 0.14, conc);
      baseColor = mix(cleanColor, heatColor, 0.38 + 0.62 * heatBlend);
    }

    // 4. 光照计算：直接使用平滑的顶点动态法线，移除导致圆点阵列的轴对齐片元扰动
    vec3 N = normalize(vNormal);
    vec3 V = normalize(cameraPosition - vWorldPos);
    vec3 L = normalize(uLightDir);
    vec3 H = normalize(L + V);

    float ndl = max(dot(N, L), 0.0);
    float cleanDiffuse = 0.50 + 0.50 * ndl;
    float heatDiffuse  = 0.84 + 0.18 * ndl;
    float diffuse = mix(cleanDiffuse, heatDiffuse, heatActive);

    float crestMod = mix(
      clamp(vWaveOffset * 0.20, -0.07, 0.09),
      clamp(vWaveOffset * 0.11, -0.04, 0.05),
      heatActive
    );
    vec3 litColor = baseColor * diffuse * (1.0 + crestMod);

    // 5. 热力模式下显著衰减高光与菲涅尔（尤其黄→橙→红区间），并用 mix 混合避免泛白冲淡
    float specWeight = uSpecularStrength * mix(1.0, mix(0.42, 0.06, highConc), heatActive);
    float fresnelWeight = uFresnelStrength * mix(1.0, mix(0.42, 0.08, highConc), heatActive);
    float causticsWeight = uCausticsStrength * mix(1.0, mix(0.50, 0.05, highConc), heatActive);

    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.0);
    vec3 cleanSkyTint = vec3(0.46, 0.84, 1.0);
    vec3 fresnelColor = mix(cleanSkyTint, baseColor * 1.12 + vec3(0.12), heatActive * highConc * 0.8);
    litColor = mix(litColor, fresnelColor, clamp(fresnel * fresnelWeight, 0.0, 0.45));

    float spec = pow(max(dot(N, H), 0.0), 56.0);
    vec3 specColor = mix(vec3(0.92, 0.97, 1.0), mix(baseColor, vec3(1.0), 0.55), heatActive * highConc);
    litColor = mix(litColor, specColor, clamp(spec * specWeight, 0.0, 0.52));

    // 6. 极弱、非正交、带轻度域名扭曲的有机焦散亮纹（uCausticsStrength = 0 可完全关闭）
    if (causticsWeight > 0.001) {
      vec2 warp = vec2(
        sin(dot(wp, vec2(0.87, 0.49)) * 0.23 * f + t * 0.85),
        cos(dot(wp, vec2(-0.53, 0.85)) * 0.31 * f - t * 0.72)
      ) * 1.65;
      vec2 q = wp + warp;
      float q1 = sin(dot(q, vec2(0.956, 0.292)) * 0.47 * f + t * 1.15);   // ~17°
      float q2 = sin(dot(q, vec2(-0.656, 0.755)) * 0.63 * f - t * 1.38);  // ~131°
      float q3 = sin(dot(q, vec2(-0.375, -0.927)) * 0.81 * f + t * 1.52); // ~248°
      float caustic = smoothstep(0.42, 0.96, (q1 + q2 + q3) * 0.3333 + 0.5);
      float causticMask = smoothstep(0.18, 2.2, depth);
      vec3 causticTint = mix(vec3(0.68, 0.94, 1.0), vec3(1.0, 0.92, 0.72), heatActive * conc * 0.5);
      litColor = mix(litColor, causticTint, clamp(caustic * causticsWeight * causticMask, 0.0, 0.16));
    }

    // 7. 浅水岸线有机呼吸泡沫带（非正交波相，消除规律边界）
    float breathWave =
      sin(dot(wp, vec2(0.891, 0.454)) * 0.38 * f + t * 1.65) * 0.55 +
      cos(dot(wp, vec2(-0.629, 0.777)) * 0.47 * f - t * 1.42) * 0.45;
    float foamWidth = 0.30 + 0.12 * breathWave;
    float shorelineFoam = 1.0 - smoothstep(0.02, foamWidth, depth);
    float lappingRipple =
      smoothstep(0.25, 0.33 + 0.05 * breathWave, depth) *
      (1.0 - smoothstep(0.39 + 0.05 * breathWave, 0.50, depth)) *
      (0.5 + 0.5 * breathWave);
    vec3 foamColor = mix(vec3(0.76, 0.94, 1.0), vec3(1.0, 0.90, 0.74), conc * heatActive * 0.55);
    float foamFade = mix(1.0, 0.72, highConc * heatActive);
    float foamStrength = clamp((shorelineFoam * 0.56 + lappingRipple * 0.22) * foamFade, 0.0, 0.68);
    litColor = mix(litColor, foamColor, foamStrength);

    // 8. 浓度自适应不透明度（低浓度半透明见水底，中高浓度提高不透明度避免灰暗地形稀释色阶）
    float alpha = mix(0.60, 0.86, depthFactor);
    if (heatActive > 0.5) {
      float lowAlpha = mix(0.62, 0.80, depthFactor);
      alpha = mix(lowAlpha, uHeatmapOpacity, smoothstep(0.10, 0.62, conc));
    }
    alpha = clamp(alpha + fresnel * fresnelWeight * 0.18 + shorelineFoam * 0.12, 0.58, 0.98);

    gl_FragColor = vec4(clamp(litColor, 0.0, 1.0), alpha);
  }
`
