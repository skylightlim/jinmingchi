// 后期通道（高画质）。和以前同样的效果、同样的参数，只是少做白工：
//   - 场景单独画进一张 4× MSAA 的目标（带深度贴图），只解析一次；后面的通道都写普通的目标。
//     以前合成器两张目标都是 4× MSAA：遮蔽的拷贝、遮蔽的混合、泛光叠加、色调映射、SMAA 每一遍都写进 MSAA 再解析一次颜色和深度。
//   - 环境光遮蔽（GTAO）：先用半分辨率画一张法线贴图（每个像素由深度推一次法线），GTAO 和去噪都读它；深度照旧读整分辨率的深度贴图。
//     以前去噪每个采样点都从深度重推一次法线（16 个点 × 9 次取深度）。
//     深度不能换成半分辨率的：月亮（850 m 外的一片圆）在整分辨率深度上算出来遮蔽很重，只剩一圈边去泛光，看起来是清楚的圆月带一圈光晕；
//     换成半分辨率的，月亮整个泛光成一团糊。
//     最后一遍直接输出「场景 × 遮蔽」，不再先整屏拷贝一遍再乘上去。
//   - 泛光：模糊、合成照旧，最后那一遍整屏叠加省掉，挪到色调映射那一遍里一起加（加法和原来的叠加混合一样：rgb += 泛光.rgb × 泛光.a）。
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { GTAOShader, generateMagicSquareNoise } from 'three/addons/shaders/GTAOShader.js';
import { PoissonDenoiseShader, generatePdSamplePointInitializer } from 'three/addons/shaders/PoissonDenoiseShader.js';
import { SimplexNoise } from 'three/addons/math/SimplexNoise.js';

const QUAD_VS = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}';

// 场景：target 给了就画进它（高画质的 MSAA 目标），不给就照 RenderPass 画进 readBuffer
export class ScenePass extends RenderPass {
  constructor(scene, camera, target = null) { super(scene, camera); this.target = target; }
  render(renderer, writeBuffer, readBuffer, dt, mask) { super.render(renderer, writeBuffer, this.target || readBuffer, dt, mask); }
  setSize(w, h) { this.target?.setSize(w, h); }
}

// 半分辨率的法线：rgb 是视空间法线（打包到 0..1，天空是 0）。推法线的算法和 GTAOShader 的 computeNormalFromDepth 一样
const ND_FS = /* glsl */`
uniform highp sampler2D tDepth;
uniform mat4 cameraProjectionMatrixInverse;
varying vec2 vUv;
vec3 viewPos(vec2 uv, float d) { vec4 v = cameraProjectionMatrixInverse * vec4(vec3(uv, d) * 2.0 - 1.0, 1.0); return v.xyz / v.w; }
float fd(ivec2 p) { return texelFetch(tDepth, p, 0).x; }
void main() {
  float d = textureLod(tDepth, vUv, 0.0).x;
  if (d >= 1.0) { gl_FragColor = vec4(0.5, 0.5, 0.5, 1.0); return; }
  vec2 size = vec2(textureSize(tDepth, 0));
  ivec2 p = ivec2(vUv * size);
  float c0 = fd(p), l2 = fd(p - ivec2(2, 0)), l1 = fd(p - ivec2(1, 0)), r1 = fd(p + ivec2(1, 0)), r2 = fd(p + ivec2(2, 0));
  float b2 = fd(p - ivec2(0, 2)), b1 = fd(p - ivec2(0, 1)), t1 = fd(p + ivec2(0, 1)), t2 = fd(p + ivec2(0, 2));
  float dl = abs((2.0 * l1 - l2) - c0), dr = abs((2.0 * r1 - r2) - c0), db = abs((2.0 * b1 - b2) - c0), dt = abs((2.0 * t1 - t2) - c0);
  vec3 ce = viewPos(vUv, c0);
  vec3 dpdx = (dl < dr) ? ce - viewPos(vUv - vec2(1.0 / size.x, 0.0), l1) : -ce + viewPos(vUv + vec2(1.0 / size.x, 0.0), r1);
  vec3 dpdy = (db < dt) ? ce - viewPos(vUv - vec2(0.0, 1.0 / size.y), b1) : -ce + viewPos(vUv + vec2(0.0, 1.0 / size.y), t1);
  gl_FragColor = vec4(normalize(cross(dpdx, dpdy)) * 0.5 + 0.5, 1.0);
}`;
const COMP_FS = 'uniform sampler2D tScene;uniform sampler2D tAO;uniform float intensity;varying vec2 vUv;void main(){vec4 c=texture2D(tScene,vUv);c.rgb*=mix(1.0,texture2D(tAO,vUv).r,intensity);gl_FragColor=c;}';

function noiseTex(size = 64) {   // 去噪用的旋转噪声（和 GTAOPass.generateNoise 一样）
  const simplex = new SimplexNoise(), data = new Uint8Array(size * size * 4);
  for (let i = 0; i < size; i++) for (let j = 0; j < size; j++) {
    const o = (i * size + j) * 4;
    data[o] = (simplex.noise(i, j) * 0.5 + 0.5) * 255; data[o + 1] = (simplex.noise(i + size, j) * 0.5 + 0.5) * 255;
    data[o + 2] = (simplex.noise(i, j + size) * 0.5 + 0.5) * 255; data[o + 3] = (simplex.noise(i + size, j + size) * 0.5 + 0.5) * 255;
  }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; return t;
}

// 环境光遮蔽：读 sceneRT（颜色 + 深度），把「场景 × 遮蔽」写进 writeBuffer。参数和以前 GTAOPass 的一样（16 个采样、去噪 16 点）
export class AOPass extends Pass {
  constructor(camera, sceneRT, { radius = 0.6, distanceExponent = 1.5, thickness = 1, scale = 1.2, samples = 16, pdSamples = 16, intensity = 0.85 } = {}) {
    super();
    this.camera = camera; this.sceneRT = sceneRT; this.intensity = intensity; this.needsSwap = true;
    this.ndRT = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false });
    this.aoRT = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
    this.pdRT = this.aoRT.clone();
    const mat = (o) => new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, blending: THREE.NoBlending, ...o });
    this.ndMat = mat({ uniforms: { tDepth: { value: null }, cameraProjectionMatrixInverse: { value: new THREE.Matrix4() } }, vertexShader: QUAD_VS, fragmentShader: ND_FS });
    const nd = this.ndRT.texture, depth = sceneRT.depthTexture;
    this.gtaoMat = mat({ defines: { ...GTAOShader.defines, PERSPECTIVE_CAMERA: 1, SAMPLES: samples, NORMAL_VECTOR_TYPE: 1, DEPTH_SWIZZLING: 'x' },
      uniforms: THREE.UniformsUtils.clone(GTAOShader.uniforms), vertexShader: GTAOShader.vertexShader, fragmentShader: GTAOShader.fragmentShader });
    const gu = this.gtaoMat.uniforms;
    gu.tNormal.value = nd; gu.tDepth.value = depth; gu.tNoise.value = this.gtaoNoise = generateMagicSquareNoise();
    gu.radius.value = radius; gu.distanceExponent.value = distanceExponent; gu.thickness.value = thickness; gu.scale.value = scale;
    this.pdMat = mat({ defines: { ...PoissonDenoiseShader.defines, NORMAL_VECTOR_TYPE: 1, DEPTH_VALUE_SOURCE: 0, SAMPLES: pdSamples, SAMPLE_VECTORS: generatePdSamplePointInitializer(pdSamples, 2, 1) },   // 采样分布和 GTAOPass 默认的一样（16 点、2 圈、半径指数 1）
      uniforms: THREE.UniformsUtils.clone(PoissonDenoiseShader.uniforms), vertexShader: PoissonDenoiseShader.vertexShader, fragmentShader: PoissonDenoiseShader.fragmentShader });
    const pu = this.pdMat.uniforms;
    pu.tDiffuse.value = this.aoRT.texture; pu.tNormal.value = nd; pu.tDepth.value = depth; pu.tNoise.value = this.pdNoise = noiseTex();
    pu.lumaPhi.value = 10; pu.depthPhi.value = 2; pu.normalPhi.value = 3; pu.radius.value = 8;   // 和 GTAOPass 的默认一样
    this.compMat = mat({ uniforms: { tScene: { value: null }, tAO: { value: this.pdRT.texture }, intensity: { value: intensity } }, vertexShader: QUAD_VS, fragmentShader: COMP_FS });
    this.fsQuad = new FullScreenQuad(null);
    this._cc = new THREE.Color();
  }
  setSize(w, h) {   // 遮蔽是低频的，半分辨率算
    const hw = Math.max(1, Math.round(w / 2)), hh = Math.max(1, Math.round(h / 2));
    for (const rt of [this.ndRT, this.aoRT, this.pdRT]) rt.setSize(hw, hh);
    this.gtaoMat.uniforms.resolution.value.set(hw, hh); this.pdMat.uniforms.resolution.value.set(hw, hh);
  }
  _draw(renderer, material, target, clear) {
    renderer.setRenderTarget(target);
    if (clear) {   // 天空（深度 1）的像素被丢掉，留白 = 不遮蔽
      renderer.getClearColor(this._cc); const a = renderer.getClearAlpha(), ac = renderer.autoClear;
      renderer.autoClear = false; renderer.setClearColor(0xffffff, 1); renderer.clear();
      this.fsQuad.material = material; this.fsQuad.render(renderer);
      renderer.setClearColor(this._cc, a); renderer.autoClear = ac; return;
    }
    this.fsQuad.material = material; this.fsQuad.render(renderer);
  }
  render(renderer, writeBuffer) {
    const cam = this.camera, gu = this.gtaoMat.uniforms;
    this.ndMat.uniforms.tDepth.value = this.sceneRT.depthTexture; this.ndMat.uniforms.cameraProjectionMatrixInverse.value.copy(cam.projectionMatrixInverse);
    this._draw(renderer, this.ndMat, this.ndRT, false);
    gu.cameraNear.value = cam.near; gu.cameraFar.value = cam.far;
    gu.cameraProjectionMatrix.value.copy(cam.projectionMatrix); gu.cameraProjectionMatrixInverse.value.copy(cam.projectionMatrixInverse); gu.cameraWorldMatrix.value.copy(cam.matrixWorld);
    this._draw(renderer, this.gtaoMat, this.aoRT, true);
    this.pdMat.uniforms.cameraProjectionMatrixInverse.value.copy(cam.projectionMatrixInverse);
    this._draw(renderer, this.pdMat, this.pdRT, true);
    this.compMat.uniforms.tScene.value = this.sceneRT.texture; this.compMat.uniforms.intensity.value = this.intensity;
    this._draw(renderer, this.compMat, this.renderToScreen ? null : writeBuffer, false);
  }
  dispose() {
    for (const rt of [this.ndRT, this.aoRT, this.pdRT]) rt.dispose();
    for (const m of [this.ndMat, this.gtaoMat, this.pdMat, this.compMat]) m.dispose();
    this.gtaoNoise.dispose(); this.pdNoise.dispose(); this.fsQuad.dispose();
  }
}

// 泛光：亮部提取、五级模糊、合成都照 UnrealBloomPass；最后不往画面上叠，结果在 texture 里给 BloomOutputPass 加
export class Bloom extends UnrealBloomPass {
  get texture() { return this.renderTargetsHorizontal[0].texture; }
  render(renderer, writeBuffer, readBuffer) {
    renderer.getClearColor(this._oldClearColor); this.oldClearAlpha = renderer.getClearAlpha();
    const oldAutoClear = renderer.autoClear; renderer.autoClear = false; renderer.setClearColor(this.clearColor, 0);
    this.highPassUniforms.tDiffuse.value = readBuffer.texture; this.highPassUniforms.luminosityThreshold.value = this.threshold;
    this.fsQuad.material = this.materialHighPassFilter;
    renderer.setRenderTarget(this.renderTargetBright); renderer.clear(); this.fsQuad.render(renderer);
    let input = this.renderTargetBright;
    for (let i = 0; i < this.nMips; i++) {
      const m = this.separableBlurMaterials[i]; this.fsQuad.material = m;
      m.uniforms.colorTexture.value = input.texture; m.uniforms.direction.value = UnrealBloomPass.BlurDirectionX;
      renderer.setRenderTarget(this.renderTargetsHorizontal[i]); renderer.clear(); this.fsQuad.render(renderer);
      m.uniforms.colorTexture.value = this.renderTargetsHorizontal[i].texture; m.uniforms.direction.value = UnrealBloomPass.BlurDirectionY;
      renderer.setRenderTarget(this.renderTargetsVertical[i]); renderer.clear(); this.fsQuad.render(renderer);
      input = this.renderTargetsVertical[i];
    }
    const c = this.compositeMaterial.uniforms; this.fsQuad.material = this.compositeMaterial;
    c.bloomStrength.value = this.strength; c.bloomRadius.value = this.radius; c.bloomTintColors.value = this.bloomTintColors;
    renderer.setRenderTarget(this.renderTargetsHorizontal[0]); renderer.clear(); this.fsQuad.render(renderer);
    renderer.setClearColor(this._oldClearColor, this.oldClearAlpha); renderer.autoClear = oldAutoClear;
  }
}

// 色调映射 + sRGB（OutputPass），先把泛光加上
export class BloomOutputPass extends OutputPass {
  constructor(bloom) {
    super();
    this.uniforms.tBloom = { value: bloom.texture };
    this.material.fragmentShader = this.material.fragmentShader
      .replace('uniform sampler2D tDiffuse;', 'uniform sampler2D tDiffuse;\n\t\tuniform sampler2D tBloom;')
      .replace('gl_FragColor = texture2D( tDiffuse, vUv );', 'gl_FragColor = texture2D( tDiffuse, vUv );\n\t\t\tvec4 bl = texture2D( tBloom, vUv );\n\t\t\tgl_FragColor.rgb += bl.rgb * bl.a;');
  }
}
