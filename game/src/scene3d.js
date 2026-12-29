import { railInlay, bladeRings } from './river-detail.js';
import { sierraWater } from './sierra-water.js';
import { paddleRipples } from './ripples.js';
import { loadFireworks } from './fireworks.js';
import { VRMSpringBoneManager, VRMSpringBoneJoint, VRMSpringBoneCollider, VRMSpringBoneColliderShapeSphere } from '../vendor/springbone/three-vrm-springbone.module.min.js';
// 金明池 3D 场景：模型在 Blender 里做（blender/*.py → models/*.glb），这里用 three.js 摆放、驱动、渲染。
// 世界坐标（米）：x 沿赛道（船身原点 0 → 92，龙头到 x=100 夺标），y 向上，z 朝观众；赤龙在 z=-5（远），青龙在 z=+5（近）。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { Water } from 'three/addons/objects/Water.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js';
import { ScenePass, AOPass, Bloom, BloomOutputPass } from './post.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { Market } from './market.js';
import { Audience } from './audience.js';
import { TEAMS, CFG, beatAt } from './rules.js';
import { strike } from './drumplan.js';
import { faceTime, addFace, faceFrame, faceUniforms, eyeWhiteByPalette, seedAt, loadFaceGrid } from './faces.js';
import { Lanterns, winMat } from './lanterns.js';
import { willowMat, willowDepth, LEAF } from './willow.js';

// 光照着色器里两处白算的跳过（画面一个像素都不变；候场几个机位每帧省显卡 1～2 ms）：
// 背着月光的面不查月光阴影贴图（月光照不到这一面，查出来也是乘 0）；摊子那两盏暖光照不到的地方（9 m 开外、或者灯关着）不算这盏灯。
// 卡通材质、清漆层的背光面还有光，不跳。three 的这段着色器要是和预想的不一样，就不打这个补丁
(function fastLights() {
  const C = THREE.ShaderChunk, c0 = C.lights_fragment_begin;
  const rd = 'RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );';
  const dir = '( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ]';
  const pb = c0.indexOf('#if ( NUM_POINT_LIGHTS > 0 )'), pe = c0.indexOf('#if ( NUM_SPOT_LIGHTS > 0 )');
  if (pb < 0 || pe < pb || !c0.slice(pb, pe).includes(rd) || !c0.slice(pe).includes(dir)) { console.warn('three 的光照着色器和预想的不一样：不打省算的补丁'); return; }
  C.lights_fragment_begin = '#if ! defined( TOON ) && ! defined( USE_CLEARCOAT )\n#define JMC_FACING && dot( geometryNormal, directLight.direction ) > 0.0\n#else\n#define JMC_FACING\n#endif\n'
    + c0.slice(0, pb) + c0.slice(pb, pe).replace(rd, 'if ( directLight.visible ) ' + rd)
    + c0.slice(pe).replace(dir, '( directLight.visible && receiveShadow JMC_FACING ) ? getShadow( directionalShadowMap[ i ]');
})();

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const QOFF = new THREE.Quaternion(), EOFF = new THREE.Euler(); // 船身在物理姿态上再加的一点（开马达翘头、拐弯侧压）

// 贴着水面的薄雾：在原有雾上加一层「越低越浓、越远越浓」的雾（所有带 fog 的材质都生效）
THREE.ShaderChunk.fog_pars_vertex = '#ifdef USE_FOG\nvarying float vFogDepth;\nvarying float vFogY;\n#endif';
THREE.ShaderChunk.fog_vertex = `#ifdef USE_FOG
vFogDepth = - mvPosition.z;
vec4 fogW = vec4( position, 1.0 );
#ifdef USE_INSTANCING
fogW = instanceMatrix * fogW;
#endif
vFogY = ( modelMatrix * fogW ).y;
#endif`;
THREE.ShaderChunk.fog_pars_fragment = '#ifdef USE_FOG\nuniform vec3 fogColor;\nvarying float vFogDepth;\nvarying float vFogY;\n#ifdef FOG_EXP2\nuniform float fogDensity;\n#else\nuniform float fogNear;\nuniform float fogFar;\n#endif\n#endif';
THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
#ifdef FOG_EXP2
float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
#else
float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
#endif
float mist = ( 1.0 - exp( - vFogDepth * 0.011 ) ) * exp( - max( vFogY, 0.0 ) * 0.6 ) * 0.32;
gl_FragColor.rgb = mix( mix( gl_FragColor.rgb, fogColor * 1.35 + vec3( 0.0, 0.004, 0.01 ), mist ), fogColor, fogFactor );
#endif`;
// ?ao=n8：环境光遮蔽换成 N8AO（vendor/n8ao）试看。默认还是 GTAO：GTX 1650 上两个一样快（差在 1 ms 的抖动以内），样子也差不多，N8AO 接触阴影稍重一点
const N8AO = new URLSearchParams(location.search).get('ao') === 'n8' ? (await import('../vendor/n8ao/N8AO.js')).N8AOPass : null;
const NB = new URLSearchParams(location.search).get('boats') === '3' ? 3 : 2;   // 几条船：大屏网址加 ?boats=3 多一条金龙
// 赛道：船身原点从 X0 划到 X1（比分 CFG.LEN 对应这一段，加长到 138 米：每一拍走得也远一半）；龙头在 X1 时正好叼到终点标竿 POLE_X 上的锦标
const X0 = 0, X1 = 138, POLE_X = X1 + 8.2, HALL_X = 190;   // HALL_X：水心殿、仙桥（blender/env.py 的 HALL_X）
const LANE_Z = NB === 3 ? [-10, 10, 0] : [-5, 5];          // 泳道中线：两条船 ∓5；三条船赤、青在两边，金龙在中间
const BUOY_Z = NB === 3 ? [-15, -5, 5, 15] : [-10, 0, 10]; // 泳道浮灯：泳道之间和两边
// 人物三档精度（blender/figures.py 的 LODS）：按视角折算成 36° 时离镜头的距离，近于 7 m 原精度、近于 18 m 用 Mid、再远用 Lo；
// 投影子、画倒影那两遍一律用 Lo（影子约 1 cm 一个像素，倒影本来就是糊的）
const LOD_D = [7, 18], _lv = new THREE.Vector3();
const MOON = V(0.25, 0.19, -1).normalize();
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const sstep = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const damp = (k, dt) => 1 - Math.exp(-k * dt);
const ease = (t) => 1 - (1 - t) * (1 - t);
const easeIO = (t) => (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t));

// 鼓面的光：从落槌的地方亮起，一圈往外推到鼓边（同一面鼓最多同时 RIP_N 下）。
// uRip[i] = (落点 x, 落点 z（船身坐标，鼓面水平）, 过去了几秒, 力度)
const RIP_N = 4, STICK_LEN = 0.42; // STICK_LEN：鼓槌骨骼从握点到槌头球心（blender/figures.py stick）
function rippleMat(mat) {
  const U = { uRip: { value: Array.from({ length: RIP_N }, () => new THREE.Vector4(0, 0, 99, 0)) }, uRipC: { value: new THREE.Color('#ffb257') } };
  mat.emissive.set('#000000'); mat.emissiveIntensity = 0;
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vRipP;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRipP = transformed;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vRipP;\nuniform vec4 uRip[${RIP_N}];\nuniform vec3 uRipC;`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      {
        float glow = 0.0;
        for (int i = 0; i < ${RIP_N}; i++) {
          vec4 h = uRip[i]; float a = h.z;
          if (a < 0.0 || a > 1.4) continue;
          float r = length(vRipP.xz - h.xy);
          float front = a * 1.5;                                  // 波前：约 0.2 秒推到鼓边
          float w = 0.012 + a * 0.07;                             // 越往外越宽、越淡
          float ring = exp(-pow((r - front) / w, 2.0)) * exp(-a * 4.0) * 1.5;
          float core = exp(-pow(r / (0.018 + a * 0.22), 2.0)) * exp(-a * 10.0) * 2.4; // 槌头落下那一点最亮，随即化开
          float wake = (1.0 - smoothstep(front - 0.03, front + w, r)) * exp(-a * 6.0) * 0.3; // 波前扫过之后留一点余光
          glow += h.w * (ring + core + wake);
        }
        totalEmissiveRadiance += uRipC * glow;
      }`);
  };
  mat.customProgramCacheKey = () => 'drum-ripple';
  return U.uRip.value;
}
// 绕世界里的轴（过 pivot）转一根骨骼：位置绕 pivot 转，朝向在世界里左乘 qW
const _bq = new THREE.Quaternion(), _bq2 = new THREE.Quaternion(), _bv = new THREE.Vector3();
function turnBone(b, pivot, qW) {
  const P = b.parent;
  const w = b.getWorldPosition(_bv).sub(pivot).applyQuaternion(qW).add(pivot);
  b.position.copy(P.worldToLocal(w));
  P.getWorldQuaternion(_bq);
  b.quaternion.premultiply(_bq).premultiply(qW).premultiply(_bq2.copy(_bq).invert());
  b.updateMatrixWorld(true);
}

// 重名节点：Blender 加 .001（载入后成 001），GLTFLoader 再加 _1
const nameRe = (n) => new RegExp('^' + n + '(\\.?\\d{3})?(_\\d+)?$');
function find(root, name) { const r = nameRe(name); let out = null; root.traverse((o) => { if (!out && r.test(o.name)) out = o; }); return out; }

// 溅水、尾浪、烟花共用一个粒子池（叠加发光）；马达冒的烟另开一个普通混合的池（烟是挡光的，不发光）
class Particles {
  constructor(n, blending = THREE.AdditiveBlending) {
    this.n = n; this.i = 0;
    const f = (k) => new Float32Array(n * k);
    this.pos = f(3); this.vel = f(3); this.col = f(3); this.size = f(1); this.alpha = f(1); this.a0 = f(1); this.age = f(1); this.life = f(1); this.grav = f(1); this.drag = f(1); this.s0 = f(1); this.grow = f(1);
    const g = new THREE.BufferGeometry(), A = (arr, k) => new THREE.BufferAttribute(arr, k).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('position', A(this.pos, 3)); g.setAttribute('aColor', A(this.col, 3)); g.setAttribute('aSize', A(this.size, 1)); g.setAttribute('aAlpha', A(this.alpha, 1));
    this.mat = new THREE.ShaderMaterial({
      uniforms: { uScale: { value: 500 } }, transparent: true, depthWrite: false, blending,
      vertexShader: 'attribute float aSize;attribute float aAlpha;attribute vec3 aColor;uniform float uScale;varying float vA;varying vec3 vC;void main(){vec4 mv=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*mv;gl_PointSize=aSize*uScale/-mv.z;vA=aAlpha;vC=aColor;}',
      fragmentShader: 'varying float vA;varying vec3 vC;void main(){vec2 d=gl_PointCoord-.5;float r=dot(d,d)*4.;if(r>1.)discard;gl_FragColor=vec4(vC,vA*(1.-r)*(1.-r));}',
    });
    this.points = new THREE.Points(g, this.mat); this.points.frustumCulled = false; this.points.renderOrder = 5;
  }
  spawn(p, v, life, size, color, alpha = 1, grav = 1, drag = 0, grow = 0) {
    const i = this.i; this.i = (i + 1) % this.n; this.s0[i] = size; this.grow[i] = grow;
    this.pos.set([p.x, p.y, p.z], i * 3); this.vel.set([v.x, v.y, v.z], i * 3); this.col.set([color.r, color.g, color.b], i * 3);
    this.life[i] = life; this.age[i] = 0; this.size[i] = size; this.a0[i] = alpha; this.alpha[i] = alpha; this.grav[i] = grav; this.drag[i] = drag;
  }
  update(dt) {
    const { pos, vel } = this;
    for (let i = 0; i < this.n; i++) {
      if (this.alpha[i] <= 0) continue;
      const a = (this.age[i] += dt);
      if (a >= this.life[i]) { this.alpha[i] = 0; continue; }
      const k = i * 3, dr = Math.exp(-this.drag[i] * dt);
      vel[k + 1] -= 9.8 * this.grav[i] * dt; vel[k] *= dr; vel[k + 1] *= dr; vel[k + 2] *= dr;
      pos[k] += vel[k] * dt; pos[k + 1] += vel[k + 1] * dt; pos[k + 2] += vel[k + 2] * dt;
      if (pos[k + 1] < 0.02 && this.grav[i] > 0.5) { pos[k + 1] = 0.02; vel[k] *= 0.3; vel[k + 1] = 0; vel[k + 2] *= 0.3; }
      this.alpha[i] = this.a0[i] * (1 - a / this.life[i]) ** 1.4;
      if (this.grow[i]) this.size[i] = this.s0[i] * (1 + this.grow[i] * a);
    }
    const at = this.points.geometry.attributes;
    at.position.needsUpdate = at.aAlpha.needsUpdate = at.aColor.needsUpdate = at.aSize.needsUpdate = true;
  }
}

// 船舱里不能有水：水面是一整块平面，船身压在水下 0.1，平面会从舱里穿过去（看着像没有船底、舱里全是倒影）。
// 水面着色器里把落在船舷内壁以内的片元丢掉。船身截面和 blender/boat.py 一致（长 12，内壁厚 0.04）。坐标是船身的本地坐标（y 朝上）
const HULL_GLSL = `uniform mat4 uHull[${NB}];
bool inHull(vec3 wp){
  for(int i=0;i<${NB};i++){
    vec3 p=(uHull[i]*vec4(wp,1.)).xyz; float u=(p.x+6.)/12.;
    if(u<=0.||u>=1.) continue;
    float s=sin(3.14159265*u), hb=.66*pow(max(.03,s),.55), d=.08+.46*pow(max(0.,s),.4), zt=.34+.46*pow(abs(2.*u-1.),4.);
    float t=pow(clamp((zt-p.y)/(d-.04),0.,1.),1./.75), w=(hb-.04)*sqrt(max(0.,1.-t*t));
    if(abs(p.z)<w-.006&&p.y<zt) return true;
  }
  return false;
}
`;
function maskHull(mat, uHull) {
  if (mat.isShaderMaterial) { // three 的 Water：片元里有 worldPosition
    mat.uniforms.uHull = uHull;
    mat.fragmentShader = mat.fragmentShader.replace('void main() {', HULL_GLSL + 'void main() {\n if(inHull(worldPosition.xyz)) discard;');
    return mat;
  }
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uHull = uHull;
    sh.vertexShader = 'varying vec3 vWP;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvWP=(modelMatrix*vec4(transformed,1.)).xyz;');
    sh.fragmentShader = 'varying vec3 vWP;\n' + HULL_GLSL + sh.fragmentShader.replace('void main() {', 'void main() {\n if(inHull(vWP)) discard;');
  };
  mat.customProgramCacheKey = () => 'hull-mask';
  return mat;
}

// 人物动作是 Blender 里做好的片段（figures.py），这里只按状态混合、按节拍/划桨进度设时间
const STROKE = 0.8;      // 一桨（Rower.Row 整段）对应的秒数
const READY_S = 0.9;     // 一桨做完停在这个进度上，正好是 Rower.Ready 的姿势
const CATCH_T = 0.04, EXIT_S = 0.43; // 桨叶入水：一桨开始后约 0.04 秒（从预备姿势淡进来）；出水：Rower.Row 的 0.43 处（桨尖离水）
const BOAT_Y = -0.1;     // 船身吃水
// 比完回起点：舵手从脚前木箱里拿出舷外马达、夹在左舷、拉绳打着，开回去（blender/figures.py 的 Steersman.Motor / Steersman.Drive）
const MOTOR_PULLS = [3.0, 3.55, 4.1], MOTOR_YANK = 0.2; // 三下拉绳的起点、猛拉用时（与 figures.py 的 PULLS、YANK 一致）
const MOTOR_MOUNTED = 2.7;  // Steersman.Motor 里马达装好的时刻；收回时从这里倒着放回 0
const STOW_RATE = 1.3;      // 收回马达时倒放的速度
const TILLER_MAX = 0.45;    // Steersman.Drive 的 0..1 = 舵柄 -0.45..+0.45 rad
const TURN_R = 4.5;         // 掉头半径

// 无人机镜头（_director）：每种场合轮流的机位 [名字, 秒数, 哪条船（不写就轮流）]，和飞进这个机位时弹簧的快慢（越大越快）
const SEQ = {
  race: [['wide', 5], ['drum', 6], ['chase', 5], ['crowd', 5], ['crew', 6], ['top', 5], ['head', 5], ['press', 5], ['orbit', 6.5], ['drum', 6], ['flyover', 5.5], ['crew', 6]],
  harbor: [['harbor', 14], ['pass', 9]],
  tour: [['reveal', 9], ['shore', 10], ['market', 13], ['stalls', 11], ['poles', 9], ['palace', 11], ['city', 8], ['lanes', 10], ['drum', 7, 0], ['head', 7, 1]],
};
const SHOT_W = { start: 1.5, finish: 1.1, win: 1.1, retPrep: 1.4, retFollow: 1.8, wide: 1.3, drum: 1.3, crew: 1.3, head: 1.5, chase: 1.3, top: 1.0, orbit: 1.3, flyover: 1.3, crowd: 1.2, press: 1.1,
  harbor: 0.9, pass: 1.0, reveal: 0.9, shore: 0.75, market: 0.6, stalls: 0.7, poles: 0.8, palace: 0.75, city: 0.7, lanes: 0.75 };
const LOTUS_X1 = 215;       // 莲花灯漂到这儿再从 x=-40 漂回来
const FINISH_CAM = X1 - 27;  // 领先的船身过了这里，镜头去标竿旁等夺标（离冲线还有十来拍，和赛道加长前一样长）
const _dv = new THREE.Vector3(), _dg = new THREE.Vector3();
// 临界阻尼弹簧 + 目标速度前馈：x'' = w²(T − x) + 2w(tv − x')，按 20 ms 小步积分
function spring(x, v, T, tv, w, dt) {
  const n = Math.ceil(dt / 0.02), h = dt / n, w2 = w * w;
  for (let i = 0; i < n; i++) {
    v.x += (w2 * (T.x - x.x) + 2 * w * (tv.x - v.x)) * h; v.y += (w2 * (T.y - x.y) + 2 * w * (tv.y - v.y)) * h; v.z += (w2 * (T.z - x.z) + 2 * w * (tv.z - v.z)) * h;
    x.addScaledVector(v, h);
  }
}

// 收尾：自适应锐化（CAS 思路）、暗角、轻微颗粒、暖冷分离（在色调映射和抗锯齿之后）
const FinishShader = {
  uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uTexel: { value: new THREE.Vector2(1 / 1920, 1 / 1080) }, uSharp: { value: 0.55 } },
  vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `uniform sampler2D tDiffuse;uniform float uTime;uniform vec2 uTexel;uniform float uSharp;varying vec2 vUv;
    float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
    void main(){vec4 c=texture2D(tDiffuse,vUv);
      vec3 n=texture2D(tDiffuse,vUv+vec2(0.,uTexel.y)).rgb,s=texture2D(tDiffuse,vUv-vec2(0.,uTexel.y)).rgb,e=texture2D(tDiffuse,vUv+vec2(uTexel.x,0.)).rgb,w=texture2D(tDiffuse,vUv-vec2(uTexel.x,0.)).rgb;
      vec3 mn=min(c.rgb,min(min(n,s),min(e,w))),mx=max(c.rgb,max(max(n,s),max(e,w)));
      vec3 amp=sqrt(clamp(min(mn,1.-mx)/max(mx,1e-4),0.,1.));float k=-uSharp*.2;vec3 wt=amp*k;
      c.rgb=clamp((c.rgb+(n+s+e+w)*wt)/(1.+4.*wt),0.,1.);
      vec2 d=vUv-.5;float v=1.-dot(d,d)*1.15;c.rgb*=smoothstep(0.,1.,v);
      float l=dot(c.rgb,vec3(.299,.587,.114));c.rgb=mix(c.rgb,c.rgb*vec3(.95,.99,1.04),(1.-l)*.5);c.rgb=mix(c.rgb,c.rgb*vec3(1.05,1.,.94),l*.6);
      c.rgb+=(h(vUv*1000.+uTime)-.5)*.012;gl_FragColor=c;}`,
};

// 漆鳞反射夜空与水面。沿用模型法线，保留原来的月光、灯笼和阴影。
function lacquerScales(mat) {
  mat.roughness = 0.29;
  mat.envMapIntensity = 1.6;
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = 'varying vec3 vLacquer; varying float waterY;\n' + shader.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\n vLacquer = position; waterY = (modelMatrix * vec4(position,1.)).y;');
    shader.fragmentShader = 'varying vec3 vLacquer; varying float waterY;\n' + shader.fragmentShader
      .replace('#include <roughnessmap_fragment>', `
        #include <roughnessmap_fragment>
        float grain = sin(dot(vLacquer,vec3(87.,164.,59.)) + 1.9*sin(vLacquer.x*24.));
        float wet = 1.-smoothstep(.04,.19, waterY + .018*grain);
        roughnessFactor = clamp(roughnessFactor + .038*grain - wet*.14,.12,.55);
        diffuseColor.rgb *= (1.-.26*wet)*(1.+.045*grain);
      `)
      .replace('#include <opaque_fragment>', `
      vec3 scaleView = normalize(vViewPosition);
      vec3 scaleReflection = inverseTransformDirection(reflect(-scaleView, normal), viewMatrix);
      float sky = smoothstep(-0.25, 0.65, scaleReflection.y);
      float grazing = 1.0 - clamp(dot(normal, scaleView), 0.0, 1.0);
      float rim = grazing * grazing;
      outgoingLight *= mix(0.60, 1.12, sky);
      outgoingLight += sky * (diffuseColor.rgb * 0.24 + vec3(0.10, 0.14, 0.21) * (0.35 + rim));
      outgoingLight += vec3(0.85, 0.69, 0.42) * rim * rim * (0.18 + 0.42 * sky);
      #include <opaque_fragment>
    `);
  };
  mat.customProgramCacheKey = () => 'dragon-lacquer';
}

export class Scene3D {
  constructor(canvas, tags) {
    this.cv = canvas; this.tags = tags; this.ready = false; this.time = 0; this.phase = null;
    const Q = new URLSearchParams(location.search);
    this.quality = ['high', 'low', 'min'].includes(Q.get('q')) ? Q.get('q') : 'high'; this.autoQ = !Q.has('q');
    if (Q.get('cam')) this.debugCam = Q.get('cam').split(',').map(Number); // 调试：?cam=x,y,z,看向x,y,z[,1=跟着青龙船]
    if (Q.get('shot')) this.forceShot = Q.get('shot').split(','); // 调试：?shot=drum,1 一直停在某个机位（名字见 SEQ）
    this.usePhys = Q.get('phys') !== '0'; // ?phys=0：不用 Rapier，船按旧办法直接跟着比分走（对比用）
    const r = this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.15;
    const sm = r.shadowMap, smRender = sm.render.bind(sm);
    sm.render = (...a) => { this._lodSwap(true); try { smRender(...a); } finally { this._lodSwap(false); } };
    const gl = r.getContext(), dbg = gl.getExtension('WEBGL_debug_renderer_info');
    this.gpu = (dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)).replace(/^ANGLE \((.*)\)$/, '$1');
    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(new THREE.Color().setRGB(0.03, 0.045, 0.1), 0.0055);
    this.camera = new THREE.PerspectiveCamera(36, 16 / 9, 0.3, 2500);
    this.cam = { pos: V(26, 3.6, 16), look: V(4, 1.3, 0) };
    this.parts = new Particles(3000); this.scene.add(this.parts.points);
    this.smoke = new Particles(600, THREE.NormalBlending); this.scene.add(this.smoke.points);
    this.pops = []; this.frames = []; this.fireT = 0;
    this.lan = new Lanterns();   // 几百盏灯笼照亮周围（src/lanterns.js）
    this._lights();
    this.resize(); addEventListener('resize', () => this.resize());
  }

  // ---------- 载入 ----------
  async load(onProgress) {
    const draco = new DRACOLoader().setDecoderPath(new URL('../vendor/jsm/libs/draco/', import.meta.url).href);
    const loader = new GLTFLoader().setDRACOLoader(draco), base = new URL('../models/', import.meta.url).href;
    let done = 0; const tick = (g) => { onProgress?.(++done / 4); return g; };
    const get = (n) => loader.loadAsync(base + n + '.glb').then(tick);
    // 船的物理（Rapier，和模型一起加载）；加载不上就退回旧的跟随
    const physP = !this.usePhys ? Promise.resolve(null) : import('./physics.js').then((m) => m.BoatPhysics.create(LANE_Z.map((z) => ({ x: X0, y: BOAT_Y, z }))))
      .catch((e) => { console.warn('[jmc] 船的物理（Rapier）没加载上，船直接跟着比分走', e); return null; });
    const [env, boat, figs, sky] = await Promise.all([get('env'), get('boat'), get('figures'), new RGBELoader().loadAsync(base + 'night_sky.hdr').then(tick),
      loadFaceGrid(base + 'faces.bin').catch((e) => console.warn('[jmc] 脸形主成分网格没载入，只用手调的脸形', e))]);
    const aniso = this.renderer.capabilities.getMaxAnisotropy();
    for (const g of [env, boat, figs]) g.scene.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) for (const k of ['map', 'normalMap', 'roughnessMap', 'emissiveMap', 'alphaMap']) if (m[k]) m[k].anisotropy = aniso; });
    this._env(env.scene); this._hdri(sky); this._water();
    const tpl = this._templates(boat.scene, figs.scene, figs.animations);
    this.inlay = railInlay(); this.rings = bladeRings(this.scene);
    this.boats = LANE_Z.map((z, team) => this._boat(team, tpl));
    this.lan.build(); this.lan.patchScene(this.scene);   // 灯笼光：灯位齐了（城里的、浮灯、标竿），所有受光材质编着色器之前加上
    this._tags();
    this.setQuality(this.quality);
    this._warmup();
    this.phys = await physP;
    // 莲花灯进物理世界：船开过去把灯拨开（灯的半径＝荷叶 0.32 m × 放大 1.6；两岸水边 z = -25、+30，见 blender/env.py 的 FAR、NEAR）
    this.phys?.addFloaters(this.lotus.items, 0.5, [-25, 30]);
    this.ready = true;
    loadFireworks(this.scene).then((fw) => { this.fw = fw; }).catch((e) => console.warn('[jmc] 烟花（three.quarks）没载入，用圆点火花：', e));   // 后台载，不拖慢开场
    this._loadMarket(loader, base);
  }

  // 载入完先整场画一遍（不剔除、人物各级精度都显示）：城的各格、各级精度的人都在这时传上显卡、编好着色器（影子、倒影那两遍的也一起）；
  // 不然比赛中镜头转到新的格、人物换精度时才上传、编译，会卡一下。
  // lights：候场的写实人群（小吃摊带两盏暖光）载入以后，候场（true，两盏灯在）、比赛（false，不在）各画一遍——灯的盏数不同，着色器就不是同一个
  _warmup(lights = [null]) {
    const R = this.renderer, saved = [], M = this.market, A = this.audience, mv = M?.root.visible;
    this.scene.traverse((o) => { if (o.isMesh || o.isPoints) { saved.push([o, o.visible, o.frustumCulled]); o.frustumCulled = false; } });
    const rt = new THREE.WebGLRenderTarget(64, 36, { type: THREE.HalfFloatType });
    for (const lobby of lights) {
      // 影子、倒影那两遍画完会把人物精度、看客换回去，所以每画一遍前都重新全显示
      for (const f of this.figs) for (const L of f.lods) for (const o of L) o.visible = true;
      if (M && lobby !== null) { M.root.visible = lobby; M.showAll(true); }
      A?.showAll(true);
      R.setRenderTarget(rt); R.render(this.scene, this.camera);
    }
    R.setRenderTarget(null); rt.dispose();
    for (const [o, v, fc] of saved) { o.visible = v; o.frustumCulled = fc; }
    if (M) { M.showAll(false); M.root.visible = mv; }
    A?.showAll(false);
    for (const f of this.figs) this._showLod(f, f.lod);
  }
  // 后台编着色器（显卡驱动多线程编，不卡画面），编画进半浮点目标的那一版（场景都是画进这种目标再做后期，倒影也是）。
  // 影子那一遍的编不到，后面 _warmup 再补。M：候场的写实人群（lights 里 true/false 是它那两盏灯在不在）
  async _compile(lights, M) {
    const R = this.renderer, rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType }), mv = M?.root.visible;
    for (const lobby of lights) {
      if (M && lobby !== null) M.root.visible = lobby;
      const prev = R.getRenderTarget(); R.setRenderTarget(rt);
      const job = R.compileAsync(this.scene, this.camera).catch(() => {});   // 灯和渲染目标在这一句里就读完了，下面马上可以换回去
      R.setRenderTarget(prev); if (M) M.root.visible = mv;
      await job;
    }
    rt.dispose();
  }

  // 候场时远岸的写实人群和小吃摊：主场景好了以后再慢慢载（不拖开场），只在候场显示（?market=0 不载）
  async _loadMarket(loader, base) {
    if (new URLSearchParams(location.search).get('market') === '0') return;
    this.extraLoading = true;
    try { await this._loadCrowd(loader, base); } finally { this.extraLoading = false; }
  }
  async _loadCrowd(loader, base) {
    let g;
    try { g = await loader.loadAsync(base + 'crowd.glb'); } catch (e) { console.warn('crowd.glb 没载入：', e); return; }
    const aniso = this.renderer.capabilities.getMaxAnisotropy();
    g.scene.traverse((o) => { if (o.isMesh) for (const m of [].concat(o.material)) for (const k of ['map', 'normalMap']) if (m[k]) m[k].anisotropy = aniso; });
    // 先建好、藏着，着色器编完、整场画过一遍再交给 update 显示（不然头几帧画到它们时现编，卡一下）
    let M = null, A = null;
    try { M = new Market(g, { scene: this.scene, smoke: this.smoke }); M.root.visible = false; }
    catch (e) { console.warn('候场人群没建起来：', e); if (M) this.scene.remove(M.root); M = null; }
    // 水边看客换成会动的写实人（骨骼动画烘成贴图、GPU 蒙皮），原来的简易看客藏起来（?audience=0 不换）
    if (new URLSearchParams(location.search).get('audience') !== '0') {
      try { A = new Audience(g, { scene: this.scene }); A.root.visible = false; await A.build(this.crowdPlaces || [], M); }
      catch (e) { console.warn('看客没建起来：', e); if (A) this.scene.remove(A.root); A = null; }
    }
    const lights = M ? [true, false] : [null];
    this.lan.patchScene(this.scene);   // 人群的材质也受灯笼光
    await this._compile(lights, M);
    this.market = M; this.audience = A; if (A) { A.root.visible = true; if (window.__jmc) window.__jmc.audience = A; } // 倒影那一遍只画前排（见 _water）
    this._warmup(lights);
  }

  // 夜空、星星、月亮：Blender 里建好（blender/sky.py，随 env.glb 来；天穹的渐变和月晕烘在贴图里）。这里只设渲染属性，每帧跟着相机走（见 update）
  _sky(root) {
    const sky = (this.sky = find(root, 'SkyDome')), stars = (this.stars = find(root, 'Stars')), moon = (this.moon = find(root, 'Moon'));
    for (const o of [sky, stars, moon]) { this.scene.attach(o); o.frustumCulled = false; o.castShadow = o.receiveShadow = false; }
    Object.assign(sky.material, { fog: false, depthWrite: false }); sky.renderOrder = -10;
    Object.assign(stars.material, { size: 1.6, sizeAttenuation: false, transparent: true, opacity: 0.75, fog: false, depthWrite: false });
    const mm = moon.material; moon.material = new THREE.MeshBasicMaterial({ color: mm.emissive.clone().multiplyScalar(mm.emissiveIntensity), fog: false }); // 不受光的 HDR 亮色（给辉光）
  }

  _lights() {
    const s = this.scene;
    s.add(new THREE.HemisphereLight(0x7d8fc8, 0x241a12, 1.1));
    const moon = this.moonLight = new THREE.DirectionalLight(0xb8c6ff, 1.8); moon.position.copy(MOON).multiplyScalar(60); s.add(moon); s.add(moon.target);
    moon.castShadow = true; moon.shadow.mapSize.set(2048, 2048); moon.shadow.bias = -0.0004; moon.shadow.normalBias = 0.03; // 44×28 m 的框，2048 每格 2 cm：和 4096 并排比看不出差别，阴影那一遍省 1～3 ms（填充量少四倍）
    Object.assign(moon.shadow.camera, { left: -22, right: 22, top: 14, bottom: -14, near: 1, far: 140 }); moon.shadow.camera.updateProjectionMatrix();
    const warm = new THREE.DirectionalLight(0xffb070, 0.35); warm.position.set(20, 30, 80); s.add(warm);   // 暖色的补光（岸上的暖光现在由几百盏灯笼自己照：src/lanterns.js），只留一点让船身、人脸在水中间也不全是冷色
    // 环境反射用星空 HDRI（载入后 _hdri 设）
  }

  // 真实星空 HDRI（Poly Haven kloppenheim_02_puresky，CC0）：默认只做反射（画的夜空更有节日气氛），?sky=hdri 时也做背景
  _hdri(tex) {
    tex.mapping = THREE.EquirectangularReflectionMapping;
    if (new URLSearchParams(location.search).get('sky') !== 'hdri') { const pm = new THREE.PMREMGenerator(this.renderer); this.scene.environment = pm.fromEquirectangular(tex).texture; this.scene.environmentIntensity = 0.35; this.scene.environmentRotation.set(0, 1.95, 0); return; }
    const s = this.scene, pm = new THREE.PMREMGenerator(this.renderer);
    s.background = tex; s.backgroundIntensity = 0.22; s.backgroundRotation.set(0, 1.95, 0);
    s.environment = pm.fromEquirectangular(tex).texture; s.environmentIntensity = 0.35; s.environmentRotation.set(0, 1.95, 0);
    this.sky.visible = false; this.stars.material.opacity = 0.25;
  }

  _env(root) {
    this.env = root; this.scene.add(root);
    this._sky(root); this.waterSrc = find(root, 'WaterPlane'); this.waterSrc.removeFromParent();
    // 静态的城、岸、树在 Blender 里按 40 m 分了格（Tile*）：每格自己做视锥剔除，主画面、倒影、月光阴影都只画看得见的格
    root.traverse((o) => { if (o.isMesh) { o.matrixAutoUpdate = false; o.receiveShadow = true; o.castShadow = true; } });
    // 柳丝、叶簇是带透明的贴图片：风吹、透光、远处不秃（src/willow.js）
    const leaf = new Map();
    root.traverse((o) => {
      if (!o.isMesh || o.material.name !== 'WillowLeaf') return;
      if (!leaf.has(o.material)) leaf.set(o.material, willowDepth(willowMat(o.material)));
      o.customDepthMaterial = leaf.get(o.material);
    });
    root.traverse((o) => { if (o.isMesh && o.material.name === 'WinPaper') winMat(o.material); });   // 窗纸：顶点色只乘自发光（src/lanterns.js）
    this.lan.fromEnv(root);   // 灯位点云（env.glb 的 LampBig 等）
    this._batchTiles(root);
    this._course(root);
    this._places(root);
    // 莲花灯：一个模型实例化成很多盏，沿岸漂
    const lotus = find(root, 'Lotus'); lotus.visible = false;
    let seed = 5; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    this.lotus = { items: [], meshes: [] };
    for (let i = 0; i < 70; i++) {
      const near = rnd() < 0.55, w = NB === 3 ? 18 : 12, z = near ? lerp(w, 27, rnd()) : -lerp(w, 23, rnd());   // 泳道外面那一片（三条船时泳道宽，往岸边挪）
      // zlo..zhi：这盏灯那片水，被船推出去了慢慢漂回来
      this.lotus.items.push({ x: lerp(-40, LOTUS_X1, rnd()), z, ph: rnd() * 6.28, rot: rnd() * 6.28, sp: lerp(0.08, 0.25, rnd()), spin: lerp(-0.12, 0.12, rnd()), zlo: near ? w : -23, zhi: near ? 27 : -w });
    }
    lotus.traverse((o) => { if (o.isMesh) { const im = new THREE.InstancedMesh(o.geometry, o.material, this.lotus.items.length); im.instanceMatrix.setUsage(THREE.DynamicDrawUsage); im.frustumCulled = false; this.scene.add(im); this.lotus.meshes.push(im); } });
  }

  // 格子（Tile*）里同一种材质的几十块合成一个 BatchedMesh：每遍每种材质只画一次（原来一格一种材质画一次，每帧三百来次）。
  // 每块照旧自己做视锥剔除（主画面、倒影、阴影各按各的镜头）。格子的几何体本来就是世界坐标（节点在原点，不转不缩），
  // 矩阵是单位阵，画出来和一块块画一样；先后也和原来一样（同一种材质原来按物体先后画：照这个先后放进去，不再排序）。
  // 哪种材质合不了（属性对不上、透明的、只有一块）就照旧一块块画
  _batchTiles(root) {
    const groups = new Map();
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || o.isBatchedMesh || Array.isArray(o.material) || o.renderOrder !== 0) return;
      let tile = false; for (let n = o; n && n !== root; n = n.parent) if (/^Tile[A-Z]/.test(n.name)) { tile = true; break; }
      const g = o.geometry, m = o.material;
      if (!tile || m.transparent || Object.keys(g.morphAttributes).length || g.groups.length > 1) return;
      const sig = Object.entries(g.attributes).map(([k, a]) => `${k}:${a.itemSize}:${a.normalized}:${a.isInterleavedBufferAttribute ? 'i' : a.array.constructor.name}`).sort().join(',');
      const key = m.uuid + '|' + sig + (g.index ? '|idx' : '');
      if (!groups.has(key)) groups.set(key, { m, list: [] });
      groups.get(key).list.push(o);
    });
    for (const { m, list } of groups.values()) {
      if (list.length < 2) continue;
      list.sort((a, b) => a.id - b.id);
      try {
        let nv = 0, ni = 0;
        for (const o of list) { nv += o.geometry.attributes.position.count; ni += o.geometry.index ? o.geometry.index.count : 0; }
        const bm = new THREE.BatchedMesh(list.length + 1, nv, Math.max(ni, 1), m);
        if (list[0].customDepthMaterial) bm.customDepthMaterial = list[0].customDepthMaterial;
        bm.name = 'Tiles_' + m.name; bm.sortObjects = false; bm.castShadow = bm.receiveShadow = true;
        const ids = list.map((o) => bm.addGeometry(o.geometry));
        list.forEach((o, i) => bm.setMatrixAt(bm.addInstance(ids[i]), o.matrixWorld));
        bm.matrixAutoUpdate = false; bm.updateMatrixWorld(true);
        root.parent.add(bm);
        for (const o of list) { o.parent.remove(o); o.geometry.dispose(); }
      } catch (e) { console.warn('格子合不成一批，照旧一块块画：', m.name, e.message); }
    }
  }

  // 看客站位：远岸步道上几排（前排夹些小孩），桥上、水心殿台上，还有临水店铺楼上的平座（CrowdSpot 空物体）。
  // 人是 audience.js 用 crowd.glb 的写实人实例化的。随机数的抽法和以前（简易看客还在时每人另抽 10 次配色、选人形）一样，站位不变
  // 终点标竿、锦标、泳道浮灯：Blender 里各建一个（env.glb 的 FinishPole / Banner / Buoy，blender/env.py finish_kit），这里按几条船摆：
  // 每条泳道一根标竿（竿子立在泳道外侧，中间那条立在 -z 侧）、一面锦标挂在泳道正上方；浮灯在泳道之间和两边每 8 米一盏（实例化）
  _course(root) {
    const poleT = find(root, 'FinishPole'), banT = find(root, 'Banner'), buoyT = find(root, 'Buoy');
    for (const o of [poleT, banT, buoyT]) o.removeFromParent();
    this.banners = LANE_Z.map((z) => {
      const pole = poleT.clone(); pole.position.set(POLE_X, 0, z); pole.rotation.y = z > 0 ? Math.PI : 0;
      pole.updateMatrix(); pole.matrixAutoUpdate = false; this.scene.add(pole);
      const b = banT.clone(); b.position.set(POLE_X, banT.position.y, z); this.scene.add(b);
      const silk = find(b, 'Silk'); silk.geometry = silk.geometry.clone();
      return { root: b, parent: this.scene, pos: b.position.clone(), quat: b.quaternion.clone(), scale: b.scale.clone(), silk, base: silk.geometry.attributes.position.array.slice() };
    });
    const at = []; for (const z of BUOY_Z) for (let x = 4; x < POLE_X - 5; x += 8) at.push([x, z]);
    const m4 = new THREE.Matrix4(); buoyT.updateMatrixWorld(true);
    buoyT.traverse((o) => {
      if (!o.isMesh) return;
      const im = new THREE.InstancedMesh(o.geometry, o.material, at.length); im.name = 'Buoys';
      at.forEach(([x, z], i) => im.setMatrixAt(i, m4.makeTranslation(x, 0, z).multiply(o.matrixWorld)));
      im.castShadow = im.receiveShadow = true; im.computeBoundingSphere(); this.scene.add(im);
    });
    // 浮灯（灯在浮子上 0.85 m）、标竿上那两盏也照亮周围：船从旁边划过，船身、桨手一明一暗
    for (const [x, z] of at) this.lan.add(x, 0.85, z, 'Buoy');
    for (const z of LANE_Z) for (const dx of [-0.6, 0.6]) this.lan.add(POLE_X + dx, 5.6, z + (z > 0 ? 1.7 : -1.7), 'Pole');   // 标竿的灯在竿子那侧 1.7 m（竿子转了 180° 的那根在 +z 侧）
  }

  _places(root) {
    let seed = 21; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const P = (this.crowdPlaces = []);
    const add = (x, y, z, face, kid = false, q = {}) => { P.push({ x, y, z, face, kid, ...q }); for (let i = 0; i < 10; i++) rnd(); };
    // 远岸只站临水两排：前排 0.9～1.5 m 一个，第二排只留三成，后面不再站人（以前三排、0.8～1.35 m 一个，六百来人，太挤太深）
    // 柳树干（env.glb 的点云 TrunkPts：每点一棵，y 是树干半径）：站位让开，人不长在树里
    const tp = find(root, 'TrunkPts'), trunks = [];
    if (tp) { const a = tp.geometry.attributes.position; for (let i = 0; i < a.count; i++) trunks.push([a.getX(i), a.getZ(i), a.getY(i)]); tp.removeFromParent(); tp.geometry.dispose(); }
    this.trunks = trunks;
    const inTree = (x, z) => trunks.some(([tx, tz, r]) => Math.hypot(x - tx, z - tz) < r + 0.32);
    for (const row of [27.0, 27.9]) for (let x = -40; x < 200; x += lerp(0.9, 1.5, rnd())) {
      if (x > HALL_X - 4 && x < HALL_X + 4) continue;   // 仙桥落脚处
      if (row > 27.5 && rnd() < 0.7) continue;
      const kid = row < 27.5 && rnd() < 0.16; // 前排的小孩
      const px = x + (rnd() - 0.5) * 0.3, pz = -(row + (rnd() - 0.5) * 0.4);
      if (inTree(px, pz) || P.some((q) => q.bank && Math.abs(q.x - px) < 0.5 && Math.hypot(q.x - px, q.z - pz) < 0.5)) { for (let i = 0; i < 10; i++) rnd(); continue; }   // 让开树干；两人中心至少隔 0.5 m
      add(px, 0.972, pz, -Math.PI / 2, kid, { bank: true, front: row < 27.5 });
    }
    // 朝向 face：人在模型里面朝 +x，绕 y 转 face 后面朝 (cos face, 0, -sin face)；指向 (dx, dz) 的 face = atan2(-dz, dx)
    // 仙桥：赛道在桥的 -x 那边。两排都朝赛道看（略偏向泳道）：一排靠 -x 栏杆，一排站在他们身后
    // （以前 +x 那排贴着另一边栏杆、面朝 +x，背对赛道）
    for (let s = 0.08; s < 0.95; s += 0.035) for (const side of [-1.3, -0.5]) {
      const y = 8 + 17 * s, z = 1.6 - 0.65 * s + 2.8 * Math.sin(Math.PI * s);
      if (rnd() < 0.75) { const x = HALL_X + side + (rnd() - 0.5) * 0.3; add(x, z, -y, Math.atan2(-y, POLE_X - 20 - x)); }
    }
    // 水心殿台：面朝台外（以前 x 方向反了：靠赛道那边的人脸冲着殿墙），再往赛道那边（-x）侧过去，最多 1 弧度：
    // 殿前的人正对赛道，两侧的人斜看赛道，殿后的人侧过身（殿挡着，转不过来）
    for (let i = 0; i < 46; i++) {
      const a = (i / 46) * Math.PI * 2, x = HALL_X + Math.cos(a) * 8.2, y = Math.sin(a) * 7.2;
      if (Math.abs(Math.sin(a)) > 0.95 && Math.sin(a) > 0) continue;
      const out = Math.atan2(y, x - HALL_X);
      add(x, 1.6, -y, out + (out < 0 ? -1 : 1) * Math.min(Math.PI - Math.abs(out), 1.0));
    }
    root.updateMatrixWorld(true);
    root.traverse((o) => { if (o.name.startsWith('CrowdSpot')) { const p = o.getWorldPosition(V()); add(p.x, p.y, p.z, -Math.PI / 2); } }); // 楼上平座
  }

  _water() {
    // 水面网格和法线贴图在 Blender 里做（blender/sky.py 的 WaterPlane）：网格是 three 的 XY 面、法线 +Z（Water 着色器这么要求），节点转 -90° 放平
    const src = this.waterSrc, normals = src.material.normalMap; normals.anisotropy = 1;
    this.water = new Water(src.geometry, { textureWidth: 1024, textureHeight: 1024, samples: 4, waterNormals: normals, sunDirection: MOON.clone(), sunColor: 0xffe2b0, waterColor: 0x041020, distortionScale: 1.4, fog: true });
    const m = this.water.material;
    this.hullU = { value: LANE_Z.map(() => new THREE.Matrix4().makeTranslation(0, -999, 0)) };
    maskHull(m, this.hullU);
    this.plainWater = maskHull(new THREE.MeshStandardMaterial({ color: 0x06142a, roughness: 0.18, metalness: 0.6 }), this.hullU);
    this.ripples = paddleRipples(this.renderer);
    this.updateWater = sierraWater(this.renderer, this.gpu, m, this.plainWater, NB, this.ripples);
    this.water.quaternion.copy(src.quaternion); this.water.position.copy(src.position); m.uniforms.size.value = 4.0;
    // 倒影是把整个场景从水下的镜像相机再画一遍：人物换成 Lo，看客只画前排、用最省的蒙皮；最低画质不画
    const W = this.water, reflect = W.onBeforeRender;
    W.onBeforeRender = (...args) => {
      if (this.quality === 'min') return;
      this._lodSwap(true); this.audience?.reflectPass(true);
      try { reflect.apply(W, args); } finally { this.audience?.reflectPass(false); this._lodSwap(false); }
    };
    this.scene.add(this.water);
  }

  _templates(boatScene, figScene, anims) {
    const boat = boatScene.children.find((o) => /^Boat/.test(o.name)) || boatScene; // 零件在 Blender 里已并成 BoatBody（boat.py）
    const pick = (n) => {
      const obj = figScene.children.find((c) => nameRe(n + 'Rig').test(c.name)); obj.position.set(0, 0, 0);
      const clips = {}; for (const a of anims) if (a.name.startsWith(n + '.')) clips[a.name.slice(n.length + 1)] = a;
      for (const c of Object.values(clips)) c.tracks = c.tracks.filter((t) => !/^(band|sash)\d[ab](_\d+)?\./.test(t.name));   // 飘带、垂头归弹簧骨管，片段里那几条不动的轨道不要
      return { obj, clips, kind: n };
    };
    return { boat, rower: pick('Rower'), drummer: pick('Drummer'), steer: pick('Steersman'), cord: find(figScene, 'StarterCord') };
  }

  _teamMats(team) {
    const T = TEAMS[team], m = {}, src = new Map();
    m.make = (mat) => {
      if (!/^(TeamHull|TeamScale|TeamMain|TeamDark|DrumSkin)$/.test(mat.name)) return mat;
      if (src.has(mat.name)) return src.get(mat.name);
      const c = mat.clone();
      if (mat.name === 'TeamHull' || mat.name === 'TeamScale') {
        c.color.set(T.color);
        lacquerScales(c);
      }
      if (mat.name === 'TeamMain') c.color.set(T.color);
      if (mat.name === 'TeamDark') c.color.set(T.color).lerp(new THREE.Color('#ffffff'), 0.55); // 船舱木板带一点队色
      if (mat.name === 'DrumSkin') { m.rip = rippleMat(c); m.drum = c; }
      src.set(mat.name, c); return c;
    };
    return m;
  }

  _figure(tpl, mats) {
    if (!tpl.lodReady) { // 模板上设一次包围球：静止姿势的包围盒外扩 0.6 m（动作、桨）；克隆时跟着复制
      const box = new THREE.Box3(); tpl.obj.updateMatrixWorld(true); const inv = tpl.obj.matrixWorld.clone().invert(), m = new THREE.Matrix4();
      tpl.obj.traverse((o) => { if (o.isMesh) { o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox.clone().applyMatrix4(m.multiplyMatrices(inv, o.matrixWorld))); } });
      const sph = box.getBoundingSphere(new THREE.Sphere()); sph.radius += 0.6;
      tpl.obj.traverse((o) => { if (o.isSkinnedMesh) o.boundingSphere = sph.clone().applyMatrix4(m.multiplyMatrices(inv, o.matrixWorld).invert()); });
      tpl.lodReady = true;
    }
    // 每人一张脸（faces.js）：这种人两眼在哪（色板里眼白那格的顶点）只量一次；每人一份色板材质（皮肤、头发、眼睛都在色板上），带自己的种子
    if (tpl.face === undefined) { const fr = faceFrame(tpl.obj, tpl.kind, eyeWhiteByPalette); tpl.face = fr ? faceUniforms(tpl.kind, fr) : null; if (!fr) console.warn('[jmc] 量不出眼睛的位置，这种人不换脸', tpl.kind); }
    this._faceN = (this._faceN || 0) + 1;
    const f = cloneSkinned(tpl.obj), lods = [[], [], []], joy = { value: 0 }, seed = seedAt(this._faceN * 2.31 + 0.7, 5.13);
    let skel = null, faceMat = null;
    f.traverse((o) => {
      if (!o.isMesh) return;
      o.material = mats.make(o.material); o.castShadow = o.receiveShadow = true; o.frustumCulled = true;
      // 同一队色在船上是漆，在人身上是抹额、腰带和衣缘。
      if (o.material.name === 'TeamMain') o.material = mats.sash ??= Object.assign(o.material.clone(), { name: 'CrewSash' });
      if (tpl.face && o.material.name === 'Palette') o.material = faceMat ??= addFace(o.material.clone(), { U: { ...tpl.face, uFaceSeed: { value: seed }, uFaceJoy: joy }, tex: true });
      const n = o.userData.name || o.parent.userData.name || '';
      lods[/Lo$/.test(n) ? 2 : /Mid$/.test(n) ? 1 : 0].push(o);
      if (!o.isSkinnedMesh) return;
      if (!skel) skel = o.skeleton; // 三档、各材质的网格共用一副骨架：每一遍只算一次骨骼矩阵、只传一张骨骼贴图
      else if (o.skeleton.bones.length === skel.bones.length && o.skeleton.bones.every((b, i) => b === skel.bones[i])) o.bind(skel, o.bindMatrix);
    });
    const mixer = new THREE.AnimationMixer(f), acts = {};
    const add = (name, clip) => { const a = mixer.clipAction(clip); a.play(); a.setEffectiveWeight(0); a.timeScale = 0; acts[name] = { a, w: 0, dur: clip.duration }; };
    for (const [n, c] of Object.entries(tpl.clips)) add(n, c);
    if (tpl.clips.Row) add('Row2', tpl.clips.Row.clone()); // 两层轮流用：新的一桨淡入，上一桨淡出
    const F = { root: f, mixer, acts, joy, head: find(f, 'head'), vis: 0, show: false, t0: -9, mirror: 1, row: 'Row', rowT0: { Row: -9, Row2: -9 }, next: null, lods, lod: 2 };
    this._showLod(F, 2); (this.figs ??= []).push(F);
    this._springs(f);
    return F;
  }

  // 抹额后面两条飘带、腰带前面两个垂头（figures.py 的 swing：每条两节骨头 band0a→band0b……）用弹簧骨甩：
  // three-vrm-springbone 在世界坐标里算，划桨的前俯后仰、船一桨一窜都会带着它们晃；头、颈、两条大腿是碰撞球，不让飘带穿进头里、垂头穿进腿里
  _springs(f) {
    const by = {}; f.traverse((o) => { const m = o.isBone && /^((?:band|sash)\d[ab])(?:_\d+)?$/.exec(o.name); if (m) by[m[1]] = o; });   // 三种人同名骨头，GLTFLoader 给后两种加了 _1、_2
    const bones = Object.entries(by);
    if (!bones.length) return;
    const M = (this.springs ??= new VRMSpringBoneManager());
    const ball = (name, r, y) => { const b = find(f, name); if (!b) return null; const c = new VRMSpringBoneCollider(new VRMSpringBoneColliderShapeSphere({ offset: V(0, y, 0), radius: r })); b.add(c); return c; };
    const head = { colliders: [ball('head', 0.1, 0.09), ball('neck', 0.06, 0.04)].filter(Boolean) };
    const lap = { colliders: ['thigh.L', 'thigh.R'].flatMap((n) => [ball(n, 0.08, 0.1), ball(n, 0.075, 0.26)]).filter(Boolean) };
    f.updateMatrixWorld(true);
    for (const [n, a] of bones) {
      if (!n.endsWith('a')) continue;
      const b = by[n.slice(0, -1) + 'b'], band = n.startsWith('band'), grp = [band ? head : lap];
      const set = { hitRadius: 0.012, stiffness: band ? 0.3 : 0.45, gravityPower: band ? 0.8 : 1.1, dragForce: 0.32 };
      for (const j of [new VRMSpringBoneJoint(a, b ?? null, set, grp), ...(b ? [new VRMSpringBoneJoint(b, null, set, grp)] : [])]) { j.setInitState(); M.addJoint(j); }
    }
  }

  _showLod(f, l) { f.lods.forEach((L, i) => { for (const o of L) o.visible = i === l; }); }
  // 人物按离镜头远近换精度，两档之间留 0.4 m 回差免得来回跳
  _figLods() {
    const cp = this.camera.position, k = Math.tan((this.camera.fov * Math.PI) / 360) / Math.tan((18 * Math.PI) / 180);
    for (const f of this.figs || []) {
      if (!f.root.visible) continue;
      const d = f.root.getWorldPosition(_lv).distanceTo(cp) * k;
      let l = f.lod;
      while (l > 0 && d < LOD_D[l - 1] - 0.4) l--;
      while (l < 2 && d > LOD_D[l] + 0.4) l++;
      if (l !== f.lod) { f.lod = l; this._showLod(f, l); }
    }
  }
  // 阴影、倒影那一遍：人物都换成 Lo，画完换回来（倒影里会再套一层阴影的调用，只认最外层）
  _lodSwap(on) {
    this.lodDepth = (this.lodDepth || 0) + (on ? 1 : -1);
    if (this.lodDepth !== (on ? 1 : 0)) return;
    for (const f of this.figs || []) if (f.lod !== 2) this._showLod(f, on ? 2 : f.lod);
    this.market?.lodSwap(on);
  }

  // 按目标权重平滑混合动作片段，times 给每段的时间（秒）
  _mix(f, target, times, k, dt) {
    let sum = 0;
    for (const [n, A] of Object.entries(f.acts)) { A.w += ((target[n] || 0) - A.w) * damp(k, dt); sum += A.w; }
    for (const [n, A] of Object.entries(f.acts)) { A.a.setEffectiveWeight(sum > 0 ? A.w / sum : 0); A.a.time = times[n] ?? 0; }
    f.joy.value = f.acts.Win?.a.getEffectiveWeight() ?? 0;
    f.mixer.update(0);
  }

  // 模型里尾旗下半截和翘起的龙尾叠在一起（龙尾穿过旗面）：载入后把旗抬高，旗杆顶、杆顶的球和穗子跟着抬（旗杆只有两头有顶点，抬上头就是加长）
  _raiseFlag(root, flag) {
    const UP = 0.55, v = V();
    flag.position.y += UP;
    root.updateMatrixWorld(true);
    const inv = root.matrixWorld.clone().invert();
    root.traverse((o) => {
      if (!o.isMesh || /^Flag\d$/.test(o.name) || o.geometry.userData.flagRaised) return; // 几条船共用同一份几何，只改一次
      o.geometry.userData.flagRaised = true;
      const m = inv.clone().multiply(o.matrixWorld), mi = m.clone().invert(), a = o.geometry.attributes.position;
      let hit = false;
      for (let i = 0; i < a.count; i++) {
        v.fromBufferAttribute(a, i).applyMatrix4(m);
        if (v.x < -5.39 || v.x > -5.15 || Math.abs(v.z) > 0.1 || v.y < 2.75 || v.y > 3.45) continue;
        v.y += UP; v.applyMatrix4(mi); a.setXYZ(i, v.x, v.y, v.z); hit = true;
      }
      if (hit) { a.needsUpdate = true; o.geometry.computeBoundingBox(); o.geometry.computeBoundingSphere(); }
    });
  }

  _boat(team, tpl) {
    const mats = this._teamMats(team), root = tpl.boat.clone(true);
    root.traverse((o) => { if (o.isMesh) { o.material = mats.make(o.material); o.castShadow = o.receiveShadow = true; } });
    root.add(this.inlay.clone());
    root.position.set(X0, BOAT_Y, LANE_Z[team]); this.scene.add(root);
    for (let k = 0; k < 3; k++) if (k !== team) find(root, 'Flag' + k)?.removeFromParent(); // 三面旗都在 boat.glb 里（旗面字是 Blender 画的），只留自己队的
    const flag = find(root, 'Flag' + team); flag.geometry = flag.geometry.clone();
    this._raiseFlag(root, flag);
    const B = { team, mats, root, x: X0, v: 0, surge: 0, flag, flagBase: flag.geometry.attributes.position.array.slice(), headTip: find(root, 'HeadTip'), rowers: [] };
    for (let i = 0; i < CFG.SEATS; i++) {
      const fig = this._figure(tpl.rower, mats), seat = find(root, 'Seat' + i);
      seat.add(fig.root); fig.mirror = i % 2 ? -1 : 1; fig.root.scale.set(0.001, 0.001, 0.001);
      root.updateMatrixWorld(true); const sp = root.worldToLocal(seat.getWorldPosition(V()));
      fig.bladeP = { x: sp.x + 0.45, y: -0.05, z: fig.mirror * 0.82 }; // 桨叶在水里吃力的地方（船身坐标）：座位前面一点、船舷外 0.8 米、水下
      Object.assign(fig, { blade: find(fig.root, 'BladeTip'), splashAt: -1, exitAt: -1, big: false, voice: this._voice(team, i), power: 1, mess: 0.2 });
      B.rowers.push(fig);
    }
    const d = this._figure(tpl.drummer, mats); find(root, 'DrummerSeat').add(d.root);
    const s = this._figure(tpl.steer, mats); find(root, 'SteerSpot').add(s.root);
    B.drummer = d; B.steer = s; d.contact = this._probeDrummer(d);
    Object.assign(B, { z: LANE_Z[team], yaw: 0, spd: 0, lift: 0, pitch: 0, roll: 0, ret: null, eng: null }); root.rotation.order = 'YXZ';
    Object.assign(s, { motor: find(s.root, 'motor'), prop: find(s.root, 'prop'), anchor: find(s.root, 'CordAnchor'), handle: find(s.root, 'CordHandle'), exhaust: find(s.root, 'Exhaust'), propA: 0, tiller: 0 });
    s.propBase = s.prop.quaternion.clone();
    B.rope = tpl.cord.clone(); B.rope.visible = false; this.scene.add(B.rope); // 1 m 长、沿 +y（figures.py 的 StarterCord），每帧拉到把手
    root.traverse((o) => { if (o.isMesh && o.material === mats.drum) B.drumMesh = o; }); // 鼓面（已和船身合并，坐标就是船身坐标）
    const bb = B.drumMesh.geometry.boundingBox || (B.drumMesh.geometry.computeBoundingBox(), B.drumMesh.geometry.boundingBox);
    B.drumC = bb.getCenter(V()); B.drumC.y = bb.max.y; B.drumR = (bb.max.x - bb.min.x) / 2;
    B.ripAt = new Array(RIP_N).fill(-1e9); B.ripN = 0;
    const light = new THREE.PointLight(0xffa860, 9, 14, 2); light.position.copy(find(root, 'BowLight').position); root.add(light);
    return B;
  }

  _tags() {
    this.seatTags = LANE_Z.map(() => [...Array(CFG.SEATS)].map(() => { const e = document.createElement('div'); e.className = 'seatTag'; this.tags.appendChild(e); return e; }));
  }

  // ---------- 画质 ----------
  // 三档都按屏幕原生像素渲染（高分屏不放大、不糊），都有抗锯齿
  // high：MSAA×4 + SMAA + 环境光遮蔽 + 泛光；low：SMAA，去掉遮蔽和泛光；min：1 倍像素、水面不算倒影
  setQuality(q) {
    this.quality = q;
    const dpr = Math.min(devicePixelRatio || 1, 2), r = this.renderer, pr = q === 'min' ? Math.min(dpr, 1) : dpr;
    if (this.water) {
      this.waterMat ??= this.water.material;
      this.water.material = q === 'min' ? this.plainWater : this.waterMat;
    }
    r.setPixelRatio(pr);
    const w = innerWidth, h = innerHeight;
    if (this.composer) { for (const p of this.composer.passes) p.dispose?.(); this.composer.dispose(); this.sceneRT?.dispose(); } // 换画质时旧的后期通道也释放（不然每按一次 Q 漏一份显存）
    const hi = q === 'high'; LEAF.uA2C.value = hi ? 1 : 0;   // 柳叶：只有高画质画进 MSAA 目标，透明边才能用覆盖率
    // 高画质：场景画进自己那张 MSAA×4 目标（带深度贴图，环境光遮蔽直接用，不用再把整个场景画一遍法线和深度），后面的通道都写普通目标（不用深度）。
    // 低画质：场景直接画进合成器的目标，所以那张要带深度
    const rt = new THREE.WebGLRenderTarget(w * pr, h * pr, { type: THREE.HalfFloatType, depthBuffer: !hi });
    this.composer = new EffectComposer(r, rt);
    this.sceneRT = hi ? new THREE.WebGLRenderTarget(w * pr, h * pr, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(w * pr, h * pr) }) : null;
    this.composer.addPass(hi ? new ScenePass(this.scene, this.camera, this.sceneRT) : new RenderPass(this.scene, this.camera));
    this.bloom = null;
    if (hi) {
      if (N8AO) {   // 直接读场景那张 MSAA 目标（颜色 + 深度），不自己再画一遍场景
        const ao = new N8AO(this.scene, this.camera, w * pr, h * pr); ao.beautyRenderTarget.dispose(); ao.beautyRenderTarget = this.sceneRT;
        Object.assign(ao.configuration, { autoRenderBeauty: false, gammaCorrection: false, transparencyAware: false, halfRes: true, aoRadius: 1.2, distanceFalloff: 1, intensity: 2.5 });
        ao.setQualityMode('Medium'); this.composer.addPass(ao);
      } else this.composer.addPass(new AOPass(this.camera, this.sceneRT, { radius: 0.6, distanceExponent: 1.5, thickness: 1, scale: 1.2, intensity: 0.85 }));
      this.bloom = new Bloom(new THREE.Vector2(w / 2, h / 2), 0.6, 0.5, 0.9); this.composer.addPass(this.bloom);
      // 泛光的输入先清掉坏值：镜头贴得很近时偶尔有一个像素算成 NaN/无穷大，模糊会把它摊成一大块黑
      const hp = this.bloom.materialHighPassFilter;
      hp.fragmentShader = hp.fragmentShader.replace('vec4 texel = texture2D( tDiffuse, vUv );', 'vec4 texel = texture2D( tDiffuse, vUv );\n\t\t\tif ( any( isnan( texel ) ) || any( isinf( texel ) ) ) texel = vec4( 0.0 );\n\t\t\ttexel = min( texel, vec4( 64.0 ) );');
      hp.needsUpdate = true;
    }
    this.composer.addPass(hi ? new BloomOutputPass(this.bloom) : new OutputPass());
    this.composer.addPass(new SMAAPass(w * pr, h * pr)); // 补 MSAA 管不到的：环境光遮蔽的边、柳叶、高光闪点
    this.finish = q === 'min' ? null : new ShaderPass(FinishShader); if (this.finish) this.composer.addPass(this.finish);
    r.shadowMap.enabled = q !== 'min'; r.shadowMap.type = THREE.PCFSoftShadowMap; r.shadowMap.needsUpdate = true;
    this.resize();
  }
  toggleQuality() { this.autoQ = false; this.setQuality({ high: 'low', low: 'min', min: 'high' }[this.quality]); return this.quality; }
  resize() {
    const w = innerWidth, h = innerHeight;
    this.renderer.setSize(w, h, false); this.composer?.setPixelRatio(this.renderer.getPixelRatio()); this.composer?.setSize(w, h);
    this.finish?.uniforms.uTexel.value.set(1 / (w * this.renderer.getPixelRatio()), 1 / (h * this.renderer.getPixelRatio()));
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.parts.mat.uniforms.uScale.value = (h * this.renderer.getPixelRatio()) / (2 * Math.tan((this.camera.fov * Math.PI) / 360));
    this.W = w; this.H = h;
  }

  // ---------- 外部事件 ----------
  stroke(team, seat, grade, delay = 0) {
    if (!this.ready) return;
    const fig = this.boats[team].rowers[seat]; if (!fig) return;
    fig.next = this.time + Math.max(0, delay); fig.big = grade === 'perfect';
    // 这一桨的力度、乱不乱：准的干净有力，没踩上拍的水花大、声音脏
    const [pw, ms] = grade === 'perfect' ? [1, 0.12] : grade === 'good' ? [0.86, 0.32] : [0.66, 0.85], v = fig.voice;
    fig.nextPow = pw * (0.92 + 0.16 * Math.random()); fig.nextMess = Math.min(1, ms + 0.15 * Math.random());
    if (this.onPaddle && fig.show) {
      const sp = this.paddleSpace(fig), base = { ...sp, size: v.size, depth: v.depth, bright: v.bright, power: fig.nextPow, mess: fig.nextMess };
      base.gain *= v.level;
      this.onPaddle({ ...base, kind: 'catch', t: fig.next + CATCH_T + v.catchJ });
      this.onPaddle({ ...base, kind: 'exit', t: fig.next + STROKE * EXIT_S + v.exitJ });
    }
    this.boats[team].surge = Math.min(1.5, this.boats[team].surge + (grade === 'off' ? 0.15 : 0.45));
    if (grade === 'perfect') this.pop(() => this._seatPos(team, seat, 1.25), '准', TEAMS[team].light, 4.2);
    else if (grade === 'off') this.pop(() => this._seatPos(team, seat, 1.25), '乱', 'rgba(234,217,191,.65)', 3.4);
  }
  sync(team) { if (this.ready) this.pop(() => V(this.boats[team].x + 0.5, 3.4, LANE_Z[team]), '齐！', '#ffd27a', 7.5); }
  // 飘字（准、乱、齐！）：用过的留着下次再用，同样的字、颜色、字号才拿来用（不用重画字）。
  // 以前每个新建、1.1 秒后删掉：每个都是一个合成层，建、删层在显卡进程里很贵（删一个 7～15 ms），一桨好几个人同时出字就掉帧
  pop(anchor, text, color, size) {
    const key = text + '|' + color + '|' + size, free = (this.popFree ??= {})[key] ??= [];
    let el = free.pop();
    if (!el) { el = document.createElement('div'); el.className = 'pop cal'; el.textContent = text; el.style.color = color; el.style.fontSize = size + 'rem'; el.style.opacity = 0; this.tags.appendChild(el); }
    this.pops.push({ el, key, anchor, t0: this.time });
  }
  _seatPos(team, seat, up) { const f = this.boats[team].rowers[seat]; return f.head.getWorldPosition(V()).add(V(0, up - 0.75, 0)); }
  // 名单贴在船尾上方（屏幕百分比）
  // on：船尾在画面里（镜头飞走、船出了画面就先不挂名牌）
  anchor(team) {
    if (!this.ready) return { x: 38, y: team ? 62 : 46, on: false };
    const p = V(this.boats[team].x - 7.2, 1.2, LANE_Z[team]).project(this.camera), x = (p.x * 0.5 + 0.5) * 100, y = (-p.y * 0.5 + 0.5) * 100;
    return { x: clamp(x, 18, 70), y: clamp(y, 8, 88), on: p.z < 1 && x > 4 && x < 78 && y > 4 && y < 96 };
  }
  _project(v, out) { const p = v.clone().project(this.camera); out.x = (p.x * 0.5 + 0.5) * this.W; out.y = (-p.y * 0.5 + 0.5) * this.H; out.behind = p.z > 1; return out; }

  // ---------- 每帧 ----------
  update(st, t, dt) {
    if (!this.ready) return;
    this.time = t; faceTime.value = t; LEAF.uTime.value = t; this.lan.U.uLanT.value = t;
    if (st.phase !== this.phase) this._onPhase(st, this.phase);
    const rel = st.rel;
    // 画面要过一帧左右才真正亮到屏幕上，鼓手和鼓面按「那时」的时间画，才和准点从喇叭出来的鼓声对齐
    const lead = clamp(1 / (this.fpsS || 60) + 0.008, 0.016, 0.06);
    this.lead = this.lead === undefined ? lead : this.lead + (lead - this.lead) * 0.05;
    const rv = rel + this.lead; // 只往前走：帧率估计变化不能让鼓手的时间倒退（否则同一下会被算两次）
    this.relV = this.relV !== undefined && rv < this.relV && this.relV - rv < 0.05 ? this.relV : rv;
    this._beats(st.phase, this.relV);
    if (this.phys) this._physics(st, t, dt);
    this.rings.tick(t); this.ripples?.update(t, this.boats.reduce((a, b) => a + b.x, 0) / Math.max(1, this.boats.length));
    this.boats.forEach((B, team) => this._updBoat(B, team, st, t, dt));
    this.boats.forEach((B, i) => { B.root.updateMatrixWorld(); this.hullU.value[i].copy(B.root.matrixWorld).invert(); });
    if (this.springs && this.boats.some((B) => B.root.visible)) this.springs.update(Math.min(dt, 1 / 30));   // 动作摆好、船挪好之后再甩飘带
    this._updBanners(t, dt);
    this._updLotus(t, dt);
    this.cheer = lerp(this.cheer ?? 0.2, st.phase === 'race' ? 0.6 : st.phase === 'result' ? 1 : st.phase === 'count' ? 0.35 : this.busy() ? 0.5 : 0.15, damp(2, dt));
    if (st.phase === 'result' && st.winner >= 0 && t - this.phaseAt < 7 && t > this.fireT) { this.fireT = t + 0.45 + Math.random() * 0.3; this._firework(st.winner); }
    this.parts.update(dt); this.smoke.update(dt); this.fw?.update(dt);
    this.updateWater(dt, this.boats);
    this._director(st, t, dt);
    this.audience?.update(t, dt, st, Math.max(...this.boats.map((B) => B.x)), this.camera, st.phase === 'lobby' && !!this.market); // 在定好机位之后：看客按这一帧的视野剔除
    this.market?.update(t, dt, st.phase === 'lobby', this.shadeAt, this.camera);
    const sc = this.shadeAt ?? V(this.boats.reduce((a, B) => a + B.x, 0) / this.boats.length + 3, 0, 0), ml = this.moonLight;
    ml.target.position.copy(sc); ml.position.copy(sc).addScaledVector(MOON, 60);
    if (this.finish) this.finish.uniforms.uTime.value = t % 10;
    this.sky.position.copy(this.camera.position); this.stars.position.copy(this.camera.position);
    this.moon.position.copy(this.camera.position).addScaledVector(MOON, 850); this.moon.lookAt(this.camera.position);
    this._figLods();
    this.composer.render(dt);
    this._updDom(st, t);
    const fd = t - (this.lastT ?? t); if (fd > 0) { this.fpsS = (this.fpsS ?? 60) * 0.95 + 0.05 / fd; this.fps = Math.round(this.fpsS); }
    this._autoQuality(t - (this.lastT ?? t)); this.lastT = t; // 用真实间隔（传进来的 dt 有上限）
  }

  _onPhase(st, prev) {
    this.phase = st.phase; this.phaseAt = this.time;
    if (st.phase === 'lobby') {
      this.banners.forEach((b) => { b.parent.add(b.root); b.root.position.copy(b.pos); b.root.quaternion.copy(b.quat); b.root.scale.copy(b.scale); });
      this.capture = null;
      if (prev) this.boats.forEach((B, team) => { if (!B.ret && (Math.abs(B.x - X0) > 1.5 || Math.abs(B.z - LANE_Z[team]) > 0.5)) this._startReturn(B, team, st); });
    }
    if (st.phase !== 'lobby') this.skipReturn();
    if (st.phase === 'result' && st.winner >= 0) {
      const b = this.banners[st.winner], B = this.boats[st.winner];
      B.headTip.attach(b.root); this.capture = { b, t0: this.time, from: b.root.position.clone(), fromS: b.root.scale.clone(), fromQ: b.root.quaternion.clone() };
      const p = B.headTip.getWorldPosition(V()), c = new THREE.Color(0.9, 0.95, 1);
      for (let i = 0; i < 60; i++) this.parts.spawn(V(p.x, 0.1, p.z), V((Math.random() - 0.3) * 4, 2 + Math.random() * 4, (Math.random() - 0.5) * 4), 1.2, 0.2, c, 0.8);
      this.fireT = this.time + 0.3;
    }
  }

  // 照 drumplan 每一下的横向落点，把手腕连同鼓槌绕竖直轴转一点（槌头始终贴着鼓面高度）；
  // 槌落鼓的那一拍，在鼓面记下槌头的实际位置，从那里点亮
  _drumHits(B, team, x, rel) {
    const d = B.drummer;
    d.hand ??= { L: find(d.root, 'handL'), R: find(d.root, 'handR') };
    d.stick ??= { L: find(d.root, 'stickL'), R: find(d.root, 'stickR') };
    if (x === null) { d.hitK = null; return; }
    d.base ??= [d.hand.L, d.stick.L, d.hand.R, d.stick.R].map((b) => [b, V(), new THREE.Quaternion()]);
    for (const [bone, p, q] of d.base) { p.copy(bone.position); q.copy(bone.quaternion); } // 动画给的原样，下一帧先还原
    d.root.updateMatrixWorld(true);
    const up = V(0, 1, 0).applyQuaternion(B.root.quaternion), qW = new THREE.Quaternion();
    for (const [s, par] of [['L', 0], ['R', 1]]) {
      const kl = Math.floor((x - par) / 2) * 2 + par, q = x - kl; // 这只槌上一下在第 kl 拍，已过 q 拍（0..2）
      const lat = lerp(strike(team, kl).lat, strike(team, kl + 2).lat, sstep(1.2, 1.75, q)); // 抬槌的时候换到下一下的落点（平时槌头停在鼓面上方不动）
      const wrist = d.hand[s].getWorldPosition(V());
      qW.setFromAxisAngle(up, lat / d.contact[s].reach);
      turnBone(d.hand[s], wrist, qW); turnBone(d.stick[s], wrist, qW);
    }
    const kNow = Math.floor(x);
    if (d.hitK === null || kNow < d.hitK - 1 || kNow - d.hitK > 2) d.hitK = kNow; // 刚开始打或跳了时间：不补以前的
    while (d.hitK < kNow) {
      // 落点按「落鼓那一刻的姿势」算（这一帧槌已弹起）：槌头绕手腕转过这一下的角度
      const k = ++d.hitK, h = strike(team, k), c = d.contact[h.stick];
      const tip = d.root.localToWorld(c.tip.clone().sub(c.wrist).applyAxisAngle(V(0, 1, 0), h.lat / c.reach).add(c.wrist));
      const p = B.drumMesh.worldToLocal(tip), C = B.drumC, R = B.drumR * 0.9;
      let dx = p.x - C.x, dz = p.z - C.z; const r = Math.hypot(dx, dz); if (r > R) { dx *= R / r; dz *= R / r; }
      const i = B.ripN++ % RIP_N;
      B.mats.rip[i].set(C.x + dx, C.z + dz, 99, h.vel * (h.accent ? 1.2 : 1));
      B.ripAt[i] = k < 0 ? k : beatAt(k);
      if (this.debugHits) this.debugHits.push({ team, k, stick: h.stick, lat: h.lat, x: dx, z: dz, y: p.y - C.y, at: rel - B.ripAt[i] });
    }
  }
  // 落槌那一刻（Drum 片段的 0 与一半处）槌头、手腕在鼓手自身坐标里的位置
  _probeDrummer(d) {
    const A = d.acts, out = {};
    for (const [s, time] of [['L', 0], ['R', A.Drum.dur / 2]]) {
      for (const [n, a] of Object.entries(A)) { a.a.setEffectiveWeight(n === 'Drum' ? 1 : 0); a.a.time = n === 'Drum' ? time : 0; }
      d.mixer.update(0); d.root.updateMatrixWorld(true);
      const stick = find(d.root, 'stick' + s), hand = find(d.root, 'hand' + s);
      const tip = d.root.worldToLocal(stick.localToWorld(V(0, STICK_LEN, 0))), wrist = d.root.worldToLocal(hand.getWorldPosition(V()));
      out[s] = { tip, wrist, reach: Math.hypot(tip.x - wrist.x, tip.z - wrist.z) }; // 手腕到槌头的水平距离：横移 lat 要转 lat/reach
    }
    for (const a of Object.values(A)) a.a.setEffectiveWeight(0);
    return out;
  }
  // 鼓声的声像：鼓在画面里偏左还是偏右，离镜头远近
  // 桨手的嗓子（水声、水花）：桨叶大小、入水深浅、水花多少、音量，入水/出水时刻的个人习惯。按船和座位定下来，每次开场都一样
  _voice(team, seat) {
    let x = 7919 * (team * 8 + seat + 1); const r = () => ((x = (x * 16807) % 2147483647) / 2147483647);
    return { size: 0.8 + 0.45 * r(), depth: 0.7 + 0.6 * r(), bright: 0.75 + 0.55 * r(), level: 0.85 + 0.25 * r(), catchJ: (r() - 0.5) * 0.02, exitJ: (r() - 0.5) * 0.05 };
  }
  // 桨叶在画面里的左右（声像）、离镜头远近（音量、远处高频弱）
  paddleSpace(f) {
    if (!this.camera || !f.blade) return { pan: 0, gain: 0.5, lp: 12000 };
    const p = f.blade.getWorldPosition(V()), d = p.distanceTo(this.camera.position), q = p.clone().project(this.camera);
    return { pan: q.z > 1 ? 0 : clamp(q.x, -1, 1) * 0.7, gain: clamp(6 / Math.max(d, 1), 0.1, 1), lp: clamp(18000 / (1 + d / 18), 1800, 18000) };
  }
  drumSpace(team) {
    if (!this.ready || !this.camera) return { pan: 0, gain: 1 };
    const pos = this.boats.map((B) => V(B.x + 3.45, 0.7, LANE_Z[B.team])), dist = pos.map((p) => p.distanceTo(this.camera.position));
    const p = pos[team].clone().project(this.camera), pan = p.z > 1 ? 0 : clamp(p.x, -1, 1) * 0.5;
    return { pan, gain: clamp(Math.sqrt(Math.min(...dist) / dist[team]), 0.6, 1) };
  }

  _beats(phase, rel) {
    // 当前前后两拍（相对开划的秒数），倒数时是 -3、-2、-1
    let prev = null, next = null, k = 0;
    const on = phase === 'count' || phase === 'race'; // 画面时间比赛场时钟早一点，倒数阶段的最后一帧可能已过 0：按比赛的拍算
    if (on && rel < 0) { const f = Math.floor(rel); prev = f >= -CFG.COUNT ? f : null; next = f + 1 < 0 ? f + 1 : 0; k = f; }
    else if (on) { this.bk ??= 0; if (beatAt(this.bk) > rel) this.bk = 0; while (beatAt(this.bk + 1) <= rel) this.bk++; prev = beatAt(this.bk); next = beatAt(this.bk + 1); k = this.bk; }
    else this.bk = 0;
    this.beat = { prev, next, k };
  }

  // 船的物理（Rapier，见 physics.js）：先定这一帧每条船怎么走——比赛（桨推）、滑行、拴在起点、开马达顺着回程路线——
  // 走完把位置、朝向、速度读回来
  _physics(st, t, dt) {
    const ctl = this.boats.map((B, team) => {
      const c = { lane: LANE_Z[team], x0: X0 };
      if (B.ret) { B.spd = B.v; this._ret(B, team, st, t, dt); } // 回程路线从船此刻的位置、速度起算
      const R = B.ret;
      if (R?.st === 'drive') {
        const P = R.path, q = P.at(R.s), q2 = P.at(Math.min(P.len, R.s + 0.05)), w = Math.atan2(Math.sin(q2.yaw - q.yaw), Math.cos(q2.yaw - q.yaw)) / 0.05;
        c.mode = 'path'; c.path = { x: q.x, z: q.z, yaw: q.yaw, vx: Math.cos(q.yaw) * R.v, vz: -Math.sin(q.yaw) * R.v, wy: w * R.v };
      } else if (R?.st === 'stow' || (!R && (st.phase === 'lobby' || st.phase === 'count'))) c.mode = 'moor';
      else if (!R && st.phase === 'race') { c.mode = 'race'; c.xs = X0 + (X1 - X0) * clamp(st.boats[team].dist / CFG.LEN); }
      else { c.mode = 'free'; c.hold = st.phase === 'result' && st.winner >= 0 && st.winner !== team; } // 比完了：赢的滑过终点，输的压桨停船
      return c;
    });
    this.phys.step(t, dt, ctl);
    this.boats.forEach((B, team) => { const s = this.phys.read(team); B.vPrev = B.v; Object.assign(B, { x: s.x, z: s.z, yaw: s.yaw, v: s.vf, py: s.y, pq: s.q }); });
  }

  _updBoat(B, team, st, t, dt) {
    const ox = B.x, oz = B.z, ov = this.phys ? B.vPrev : B.v;
    if (this.phys) { /* 位置、朝向、速度：_physics 刚从刚体读回来 */ }
    else if (B.ret) this._ret(B, team, st, t, dt);
    else {
      let tx = X0 + (X1 - X0) * clamp(st.boats[team].dist / CFG.LEN);
      if (st.phase === 'result' && st.winner === team && st.boats[team].dist >= CFG.LEN) tx += 6 * ease(clamp((t - this.phaseAt) / 4));
      B.x += (tx - B.x) * damp(st.phase === 'lobby' ? 2 : st.phase === 'result' ? 3 : 6, dt); B.z = LANE_Z[team]; B.yaw = 0;
    }
    const hx = Math.cos(B.yaw), hz = -Math.sin(B.yaw); // 船头朝向（水平）
    if (!this.phys) B.v += (((B.x - ox) * hx + (B.z - oz) * hz) / Math.max(dt, 1e-3) - B.v) * damp(3, dt);
    B.surge *= Math.exp(-dt * 2.5);
    // 开着马达飞快时船头翘起、船身抬高（像快艇），拐弯时往里侧压（有物理时只在开马达时加：划桨时的浮沉、俯仰都是物理算的）
    const motor = !this.phys || !!B.ret, fast = motor ? clamp(Math.abs(B.v) / 14) : 0, acc = motor ? (B.v - ov) / Math.max(dt, 1e-3) : 0;
    B.pitch += (0.05 * fast + clamp(acc * 0.006, -0.01, 0.025) - B.pitch) * damp(2.5, dt); B.lift += (0.06 * fast - B.lift) * damp(2, dt);
    B.roll += ((B.ret?.kap ?? 0) * Math.abs(B.v) * 0.012 - B.roll) * damp(3, dt);
    const r = B.root;
    if (this.phys) { r.position.set(B.x, B.py + B.lift, B.z); r.quaternion.copy(B.pq).multiply(QOFF.setFromEuler(EOFF.set(B.roll, 0, B.pitch, 'YXZ'))); }
    else {
      r.position.set(B.x, BOAT_Y + B.lift + Math.sin(t * 1.6 + team * 2) * 0.025 - B.surge * 0.015, B.z);
      r.rotation.set(Math.sin(t * 0.9 + team * 3) * 0.012 + B.roll, B.yaw, Math.sin(t * 1.2 + team) * 0.006 + B.surge * 0.012 + B.pitch);
    }

    const win = st.phase === 'result' && st.winner === team;
    B.rowers.forEach((f, i) => {
      const seat = st.boats[team].seats[i] || {};
      f.show = !!seat.filled; f.label = seat.label || '';
      f.vis += ((f.show ? 1 : 0) - f.vis) * damp(f.show ? 7 : 10, dt);
      const s = f.vis < 0.01 ? 0.001 : f.vis * (1 + 0.12 * Math.sin(Math.min(1, f.vis) * Math.PI));
      f.root.scale.set(s, s, s * f.mirror); f.root.visible = f.vis > 0.01;
      // 动作：划桨（两层轮流）/ 预备 / 欢呼 / 歇着
      if (f.next !== null && t >= f.next) {
        f.row = f.row === 'Row' ? 'Row2' : 'Row'; f.rowT0[f.row] = f.t0 = f.next; f.next = null;
        f.splashAt = f.t0 + CATCH_T + f.voice.catchJ; f.exitAt = f.t0 + STROKE * EXIT_S + f.voice.exitJ; f.power = f.nextPow ?? 1; f.mess = f.nextMess ?? 0.2;
        // 桨叶入水到出水这段在桨叶的位置推船（推多大由物理按比分定，这一桨占全队的一份，力度跟着准不准）
        if (this.phys && f.show && st.phase === 'race') this.phys.drive(team, f.splashAt, f.exitAt, f.bladeP, 1 / Math.max(1, B.rowers.filter((g) => g.show).length), f.power / 0.9);
      }
      const sc = (t - f.t0) / STROKE, tgt = {}, A = f.acts;
      if (st.phase === 'race' && sc >= 0 && sc < 1.4) tgt[f.row] = 1;
      else if (win) tgt.Win = 1;
      else if (st.phase === 'count' || st.phase === 'race' || (st.phase === 'lobby' && seat.ready && !B.ret)) tgt.Ready = 1; // 候场时点了准备的人举桨摆好前伸的架势（大屏不挂字，就靠这个看谁准备好了）
      else tgt.Idle = 1;
      const rowT = (n) => clamp((t - f.rowT0[n]) / STROKE, 0, READY_S) * A[n].dur;
      this._mix(f, tgt, { Row: rowT('Row'), Row2: rowT('Row2'), Ready: (t * 0.5 + i * 0.3) % A.Ready.dur, Idle: (t + i * 4.37 + team * 6.1) % A.Idle.dur, Win: (t * 1.4 + i * 0.27) % A.Win.dur },
        st.phase === 'race' ? 16 : 5, dt);
      if (f.splashAt > 0 && t >= f.splashAt) { f.splashAt = -1; if (f.root.visible) this._splash(f, 1); }
      if (f.exitAt > 0 && t >= f.exitAt) { f.exitAt = -1; if (f.root.visible) this._splash(f, 0.35); }
    });
    // 鼓手：Drummer.Drum 两拍一循环，偶数拍左槌（片段 0 处）、奇数拍右槌（一半处）落鼓。x = 连续的拍位置
    const d = B.drummer, bt = this.beat, rel = this.relV, D = d.acts;
    let x = null; const dt2 = {};
    if (bt.prev !== null && bt.next !== null) { x = bt.k + clamp((rel - bt.prev) / (bt.next - bt.prev)); dt2.Drum = 1; }
    else if (bt.next !== null) { x = bt.next - 1 + clamp(1 - (bt.next - rel)); dt2.Drum = 1; } // 第一拍之前：那只槌已在往下落
    else if (win) dt2.Win = 1; else dt2.Idle = 1;
    const dp = x === null ? 0 : (((x % 2) + 2) % 2) / 2;
    // 先把上一帧手腕/鼓槌的额外转动撤掉：AnimationMixer 只在动画值变了时才写骨骼，不撤会一帧帧累积
    if (d.base) for (const [bone, p, q] of d.base) { bone.position.copy(p); bone.quaternion.copy(q); }
    this._mix(d, dt2, { Drum: dp * D.Drum.dur, Idle: (t + team) % D.Idle.dur, Win: (t * 1.3) % D.Win.dur }, 12, dt);
    this._drumHits(B, team, x, rel);
    // 舵手：平时掌舵；回起点时拿马达、开船、收马达
    this._steerman(B, team, t, dt);
    // 鼓面的光：每一下从各自落点起算
    for (let i = 0; i < RIP_N; i++) B.mats.rip[i].z = rel - B.ripAt[i];
    // 尾旗
    const g = B.flag.geometry.attributes.position, a = g.array, b0 = B.flagBase, sp = 1 + Math.min(2, Math.abs(B.v)) * 0.6;
    for (let i = 0; i < a.length; i += 3) { const x = b0[i], f = Math.min(1, -x / 1.05); a[i + 2] = b0[i + 2] + f * 0.1 * Math.sin(x * 6 + t * 7 * sp + b0[i + 1] * 2); }
    g.needsUpdate = true;
    // 尾浪：船头两舷（按船头朝向）
    const n = (Math.abs(B.v) * 30 + 4) * dt, c = new THREE.Color(0.32, 0.4, 0.5), sx = -hz, sz = hx; // sx,sz：船的左右
    for (let i = 0; i < n; i++) {
      if (Math.random() > n - i) break;
      const side = Math.random() < 0.5 ? -1 : 1, f = 4.8 + Math.random() * 0.6, out = 0.4 + Math.abs(B.v) * 0.25, back = -0.4 - B.v * 0.3;
      this.parts.spawn(V(B.x + hx * f + sx * side * 0.62, 0.04, B.z + hz * f + sz * side * 0.62), V(hx * back + sx * side * out, 0.25 + Math.random() * 0.3, hz * back + sz * side * out), 1.4, 0.22, c, 0.5, 0.2, 0.8);
    }
  }

  // ---------- 回起点（舷外马达）----------
  // 船还没停回起跑线：在开马达回去，或者刚回候场、马达还没开始的那一刻（这时候开赛，船会在倒数里倒着滑回去）
  busy() { return this.boats?.some((B, team) => B.ret || Math.abs(B.x - X0) > 1.5 || Math.abs(B.z - LANE_Z[team]) > 0.5) ?? false; }
  skipReturn() { // 直接回到起点（下一局要开始了）
    this.boats?.forEach((B, team) => {
      if (!B.ret) return;
      B.eng?.stop(); B.eng = null; B.ret = null; B.x = X0; B.z = LANE_Z[team]; B.yaw = 0; B.spd = 0; B.rope.visible = false;
      this.phys?.place(team, X0, LANE_Z[team]);
    });
  }
  _startReturn(B, team, st) {
    const n = st.winner === team || (st.winner < 0 && team === 0) ? 2 : 3; // 赢的一船拉两下就着，输的那船要拉三下
    const ev = [{ t: 2.62, f: 'dunk' }];
    for (let k = 0; k < n; k++) ev.push({ t: MOTOR_PULLS[k], f: 'pull' }, { t: MOTOR_PULLS[k] + 0.16, f: k < n - 1 ? 'cough' : 'start' });
    ev.sort((a, b) => a.t - b.t);
    B.ret = { st: 'prep', t0: this.time + 0.4 + team * 0.45, n, ev, v: 0, s: 0, kap: 0 };
  }
  _space(p) { // 某个世界坐标的声像：左右按画面位置，远了变小
    if (!this.camera) return { pan: 0, gain: 0.5 };
    const q = p.clone().project(this.camera), d = p.distanceTo(this.camera.position);
    return { pan: clamp(q.x * 0.7, -0.9, 0.9), gain: clamp(16 / Math.max(d, 1), 0.15, 1) };
  }
  _retPath(B, team) {
    // 往外侧掉头，先开过标竿再拐。三条船时中间那条（金龙）两边都有船：它多开 14 米再用大弯（半径 12 m）拐到最外边（z = 24，青龙回程道再外面）回来，
    // 到起点前也用大弯拐回中间——小弯的话船身 11 米、泳道才隔 10 米，拐弯时会扫到旁边停着的船
    const mid = LANE_Z[team] === 0, zl = LANE_Z[team], o = Math.sign(zl) || 1, R = mid ? 12 : TURN_R, xs = X0 - 4;
    const xc = mid ? Math.min(Math.max(B.x, POLE_X + 7.3) + 14, HALL_X - 9.5 - R - 1.5) : Math.max(B.x, POLE_X + 7.3);
    const dx = xc - B.x, dz = zl - B.z, l0 = Math.max(0.01, Math.hypot(dx, dz));
    const segs = [
      { L: [B.x, B.z, dx / l0 || 1, dz / l0], len: l0, cap: 5 },
      { A: [xc, zl + o * R, -o * Math.PI / 2, o], len: Math.PI * R, cap: 7.5 },
      { L: [xc, zl + 2 * o * R, -1, 0], len: xc - xs, cap: 17.5 },
      { A: [xs, zl + o * R, o * Math.PI / 2, o], len: Math.PI * R, cap: 7.5 },
      { L: [xs, zl, 1, 0], len: X0 - xs, cap: 4 },
    ];
    let acc = 0; for (const g of segs) { g.s0 = acc; acc += g.len; }
    const at = (s) => {
      const g = segs.find((q) => s <= q.s0 + q.len) || segs[segs.length - 1], u = clamp(s - g.s0, 0, g.len);
      if (g.L) { const [x, z, ux, uz] = g.L; return { x: x + ux * u, z: z + uz * u, yaw: Math.atan2(-uz, ux), k: 0 }; }
      const [cx, cz, f0, sg] = g.A, f = f0 + sg * u / R;
      return { x: cx + R * Math.cos(f), z: cz + R * Math.sin(f), yaw: Math.atan2(-sg * Math.cos(f), -sg * Math.sin(f)), k: -sg / R };
    };
    return { segs, len: acc, at };
  }
  _ret(B, team, st, t, dt) {
    const R = B.ret, u = t - R.t0, S = B.steer;
    if (R.st === 'prep') {
      if (!this.phys) { B.spd *= Math.exp(-dt * 0.9); B.x += Math.cos(B.yaw) * B.spd * dt; B.z -= Math.sin(B.yaw) * B.spd * dt; } // 有物理时船自己滑
      while (R.ev.length && u >= R.ev[0].t) this._motorEvent(B, R.ev.shift().f);
      if (B.eng && u >= MOTOR_PULLS[R.n - 1] + MOTOR_YANK + 0.5) { R.st = 'drive'; R.path = this._retPath(B, team); R.s = 0; R.v = B.spd; }
    } else if (R.st === 'drive') {
      const P = R.path, A = 3.5;
      let vt = Infinity; // 到下一段弯道前、到终点前都要能刹得住
      for (const g of P.segs) { const d = g.s0 - R.s; if (d + g.len < 0) continue; vt = Math.min(vt, d <= 0 ? g.cap : Math.sqrt(g.cap * g.cap + 2 * A * d)); }
      vt = Math.min(vt, Math.sqrt(2 * 1.4 * Math.max(0, P.len - R.s)) + 0.15);
      R.v += clamp(vt - R.v, -A * dt, 4.2 * dt); R.s = Math.min(P.len, R.s + R.v * dt);
      const q = P.at(R.s); B.x = q.x; B.z = q.z; B.yaw = q.yaw; R.kap = q.k; B.spd = R.v; R.thr = clamp((vt - R.v) / 3 + R.v / 15);
      if (R.s >= P.len - 0.02) { R.st = 'stow'; R.t1 = t; B.eng?.stop(); B.eng = null; R.kap = 0; B.spd = 0; this._motorEvent(B, 'off'); }
    } else if (R.st === 'stow' && t - R.t1 > MOTOR_MOUNTED / STOW_RATE + 0.5) { B.ret = null; B.rope.visible = false; }
  }
  _motorEvent(B, f) {
    const S = B.steer, ex = S.exhaust.getWorldPosition(V()), sp = this._space(ex);
    const puff = (n, size, a) => { for (let i = 0; i < n; i++) this.smoke.spawn(ex.clone().add(V((Math.random() - 0.5) * 0.1, 0, (Math.random() - 0.5) * 0.1)), V((Math.random() - 0.5) * 0.5, 0.5 + Math.random() * 0.5, (Math.random() - 0.5) * 0.5), 1.6 + Math.random(), size, new THREE.Color(0.32, 0.32, 0.34), a, -0.03, 1.2, 2.2); };
    if (f === 'pull') this.audio?.pull(sp);
    else if (f === 'cough') { this.audio?.sputter(sp); puff(6, 0.16, 0.35); }
    else if (f === 'start') { B.eng = this.audio ? this.audio.engine(sp) : null; B.eng ??= { set() {}, stop() {} }; puff(16, 0.22, 0.5); }
    else if (f === 'off') puff(5, 0.14, 0.25);
    else if (f === 'dunk') { const h = S.prop.getWorldPosition(V()); h.y = 0.05; const c = new THREE.Color(0.7, 0.8, 0.95); for (let i = 0; i < 24; i++) this.parts.spawn(h, V((Math.random() - 0.5) * 1.6, 0.8 + Math.random() * 1.6, (Math.random() - 0.5) * 1.6), 0.6, 0.05, c, 0.7); }
  }
  _steerman(B, team, t, dt) {
    const S = B.steer, R = B.ret, A = S.acts, tgt = {}, tm = { Steer: ((t * 0.24 + team * 0.4) % 1) * A.Steer.dur };
    if (S.base) for (const [bone, p, q] of S.base) { bone.position.copy(p); bone.quaternion.copy(q); }
    if (R && R.st === 'prep') { tgt.Motor = 1; tm.Motor = clamp(t - R.t0, 0, A.Motor.dur - 0.01); }
    else if (R && R.st === 'drive') {
      S.tiller += (clamp(-R.kap * TURN_R * 0.85, -1, 1) * TILLER_MAX + Math.sin(t * 1.7 + team) * 0.04 - S.tiller) * damp(4, dt);
      tgt.Drive = 1; tm.Drive = clamp(S.tiller / TILLER_MAX * 0.5 + 0.5, 0, 0.999) * A.Drive.dur;
    } else if (R && R.st === 'stow') { tgt.Motor = 1; tm.Motor = clamp(MOTOR_MOUNTED - (t - R.t1) * STOW_RATE, 0, MOTOR_MOUNTED); }
    else tgt.Steer = 1;
    this._mix(S, tgt, tm, R ? 7 : 5, dt);
    S.base = [S.motor, S.prop].map((b) => [b, b.position.clone(), b.quaternion.clone()]);
    // 马达在转：桨叶转、机身抖、排气冒烟、桨后翻白浪
    const on = !!B.eng, rpm = on ? 1150 + 4300 * clamp(Math.abs(B.spd) / 15) + 900 * (R?.thr ?? 0) : 0;
    if (on) {
      B.eng.set(rpm, 0.25 + 0.6 * (R?.thr ?? 0), 0.55 * this._space(S.motor.getWorldPosition(V())).gain, this._space(S.motor.getWorldPosition(V())).pan);
      S.propA += dt * rpm / 60 * 2 * Math.PI * 0.45;
      S.motor.position.x += (Math.random() - 0.5) * 0.004; S.motor.position.y += (Math.random() - 0.5) * 0.004;
      const ex = S.exhaust.getWorldPosition(V()), back = V(-Math.cos(B.yaw), 0, Math.sin(B.yaw));
      if (Math.random() < dt * (4 + rpm / 400)) this.smoke.spawn(ex, back.clone().multiplyScalar(0.3 + B.spd * 0.2).add(V(0, 0.35, 0)), 1.4, 0.09, new THREE.Color(0.36, 0.36, 0.38), 0.22, -0.03, 1.0, 2.5);
      const h = S.prop.getWorldPosition(V()); h.y = 0.03; const c = new THREE.Color(0.75, 0.85, 1.0), sp = Math.abs(B.spd);
      const n = dt * (25 + sp * 14);
      for (let i = 0; i < n; i++) { if (Math.random() > n - i) break; this.parts.spawn(h.clone().add(V((Math.random() - 0.5) * 0.2, 0, (Math.random() - 0.5) * 0.2)), back.clone().multiplyScalar(1 + sp * 0.35 + Math.random()).add(V((Math.random() - 0.5) * 0.8, 0.3 + sp * 0.18 + Math.random() * 0.6, (Math.random() - 0.5) * 0.8)), 0.5 + sp * 0.05, 0.05 + sp * 0.006, c, 0.6, 1); }
    }
    S.prop.quaternion.copy(S.propBase).multiply(new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), S.propA));
    // 启动绳：从机头拉到把手
    const a = S.anchor.getWorldPosition(V()), b = S.handle.getWorldPosition(V()), L = a.distanceTo(b);
    B.rope.visible = !!R && L > 0.03;
    if (B.rope.visible) { B.rope.position.copy(a); B.rope.scale.set(1, L, 1); B.rope.quaternion.setFromUnitVectors(V(0, 1, 0), b.sub(a).normalize()); }
  }

  _splash(f, amt = 1) {
    const tip = f.blade.getWorldPosition(V()); tip.y = 0.05;
    amt *= (f.power ?? 1) * (0.7 + 0.6 * (f.mess ?? 0.2)) * (f.voice?.bright ?? 1);
    this.rings.add(tip, amt); this.ripples?.add(tip.x, tip.z, amt);
    const n = Math.round((f.big ? 56 : 32) * amt), c = new THREE.Color(0.7, 0.8, 0.95);
    for (let i = 0; i < n; i++) { const up = Math.random(); this.parts.spawn(V(tip.x + (Math.random() - 0.5) * 0.25, tip.y, tip.z + (Math.random() - 0.5) * 0.25), V(-0.6 - Math.random() * 2.4, 0.8 + up * 3.2, (Math.random() - 0.5) * 1.4), 0.5 + Math.random() * 0.5, 0.035 + Math.random() * 0.06, c, 0.75); }
    for (let i = 0; i < 4 * amt; i++) this.parts.spawn(tip, V(-0.4 + Math.random() * 0.3, 0.6, (Math.random() - 0.5) * 0.4), 0.35, 0.28, c, 0.25, 0.3, 2);
    for (let i = 0; i < 12 * amt; i++) { const a = Math.random() * 6.28; this.parts.spawn(tip, V(Math.cos(a) * 0.8 - 0.5, 0, Math.sin(a) * 0.8), 1.2, 0.16, c, 0.3, 0, 1.5); }
  }

  _firework(team) {
    const B = this.boats[team], p = V(B.x + 2 + Math.random() * 16, 9 + Math.random() * 5, LANE_Z[team] - 8 - Math.random() * 12);
    const pal = [new THREE.Color(TEAMS[team].light), new THREE.Color('#ffd27a'), new THREE.Color('#fff4dc')], c0 = pal[(Math.random() * 3) | 0];
    if (this.fw) { this.fw.launch(p, c0, (q) => this._fwSound(q)); return; }   // three.quarks：升空、拖尾、末梢白星
    const c = c0.clone().multiplyScalar(4);
    for (let i = 0; i < 110; i++) {
      const v = V(Math.random() * 2 - 1, Math.random() * 2 - 1, Math.random() * 2 - 1); if (v.lengthSq() > 1) { i--; continue; }
      v.normalize().multiplyScalar(6 + Math.random() * 3);
      this.parts.spawn(p, v, 1.6 + Math.random() * 0.6, 0.45, c, 1, 0.25, 1.2);
    }
    this._fwSound(p);
  }
  _fwSound(p) {   // 响声：按画面左右放、按远近定大小，声音晚到 距离/343 秒
    if (!this.audio) return;
    const d = p.distanceTo(this.camera.position), s = p.clone().project(this.camera);
    this.audio.firework({ pan: clamp(s.x, -1, 1) * 0.8, gain: clamp(18 / Math.max(d, 18), 0.15, 1), delay: d / 343 });
  }

  _updBanners(t, dt) {
    for (const b of this.banners) {
      const g = b.silk.geometry.attributes.position, a = g.array, o = b.base;
      for (let i = 0; i < a.length; i += 3) { const y = o[i + 1], f = clamp((-1.15 - y) / 2); a[i + 2] = o[i + 2] + f * 0.14 * Math.sin(y * 2.5 - t * 2.6 + o[i] * 2); a[i] = o[i] + f * 0.04 * Math.sin(t * 1.7 + y); }
      g.needsUpdate = true;
    }
    const c = this.capture;
    if (c) {
      // 先抬高、往前越过龙嘴，再落下来（直线飞过去的话，龙头已经过了标竿时锦标会穿过龙头）；落点在龙嘴前面，横杆不碰鼻子
      const p = clamp((t - c.t0) / 0.8), ux = easeIO(clamp(p / 0.4)), u = easeIO(clamp((p - 0.3) / 0.7)), r = c.b.root;
      r.position.set(lerp(c.from.x, 0.4, ux), lerp(c.from.y, 0.95, u) + 0.8 * Math.sin(Math.PI * clamp(p / 0.6)), lerp(c.from.z, 0, u));
      r.scale.lerpVectors(c.fromS, V(0.55, 0.55, 0.55), u); r.quaternion.slerpQuaternions(c.fromQ, new THREE.Quaternion(), u);
    }
  }

  _updLotus(t, dt) {
    const L = this.lotus, m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = V(1.6, 1.6, 1.6), P = this.phys;
    P?.wrapFloaters(-40, LOTUS_X1);
    L.items.forEach((it, i) => {
      if (P) { const f = P.readFloater(i); it.x = f.x; it.z = f.z; it.rot = f.yaw; }   // 有物理：漂流、被船拨开、彼此挤开都是 Rapier 算的
      else { it.x += it.sp * dt; if (it.x > LOTUS_X1) it.x -= LOTUS_X1 + 40; it.rot += dt * 0.1; }
      e.set(Math.sin(t + it.ph) * 0.05, it.rot, Math.cos(t * 0.8 + it.ph) * 0.05); q.setFromEuler(e);
      m4.compose(V(it.x, 0.02 + Math.sin(t * 1.3 + it.ph) * 0.02, it.z), q, s);
      for (const im of L.meshes) im.setMatrixAt(i, m4);
    });
    for (const im of L.meshes) im.instanceMatrix.needsUpdate = true;
  }

  // ---------- 镜头：无人机 ----------
  // 镜头像一架无人机，不停在一个角度：按「机位」飞来飞去，每个机位几秒（SEQ）。换机位不硬切，从当前位置直接飞过去（_fly）。
  // 比赛：两船全景、鼓手特写、桨手正面、龙头低角度、船后追拍、头顶俯拍、绕船、横穿两条船飞向看客；龙头快到标竿时停在标竿旁等夺标。
  // 候场：没人时绕金明池飞（看客、锦标、水心殿、城墙铁塔，再贴着水面飞回起点看鼓手和龙头）；有人上船时在两条船周围慢慢转，两条船一直在画面里（点了准备的桨手举桨摆好架势）。
  // 回起点：凑近看拉绳，再跟着拉三下才打着的那条船（输的那条，更好笑）；另一条的马达声在画外先响。
  _director(st, t, dt) {
    const D = this.drone ??= { p: this.cam.pos.clone(), v: V(), l: this.cam.look.clone(), lv: V(), tvp: V(), tvl: V(), pT: V(), lT: V(), hasT: false,
      vPrev: V(), acc: V(), roll: 0, fov: this.camera.fov, vo: { x: 0.5, y: 0.5 }, key: '', at: t, mode: '', i: -1, n: 0, next: 0, alt: 0, cut: true };
    const P = this._plan(st, t, D);
    if (P.key !== D.key) { D.key = P.key; D.at = t; D.w = P.w; D.hasT = false; }
    const S = { pos: V(), look: V(), fov: 38, vo: { x: 0.5, y: 0.5 }, shade: false };
    this._shot(P, t - D.at, S, st);
    if (this.debugCam) { S.pos.fromArray(this.debugCam, 0); S.look.fromArray(this.debugCam, 3); if (this.debugCam[6]) { S.pos.x += this.boats[1].x; S.look.x += this.boats[1].x; } S.vo.x = S.vo.y = 0.5; D.cut = true; }
    this._fly(D, S, t, dt);
    this.shadeAt = S.shade ? V(D.l.x, 0, D.l.z) : null; // 绕场飞时影子跟着镜头看的地方，平时跟着船
  }

  _plan(st, t, D) {
    const ph = st.phase, crew = st.crew || LANE_Z.map(() => 0), lead = Math.max(...this.boats.map((B) => B.x));
    const back = this.boats.filter((B) => B.ret), F = back.find((B) => B.ret.n === 3) ?? back[0];
    const nearHome = F && (F.ret.st === 'stow' || (F.ret.st === 'drive' && F.ret.path.len - F.ret.s < 14));
    let mode;
    if (this.forceShot) mode = 'force';
    else if (ph === 'count') mode = 'start';
    else if (ph === 'race') mode = lead > FINISH_CAM ? 'finish' : 'race';
    else if (ph === 'result') mode = 'win';
    else if (F && !nearHome) mode = F.ret.st === 'prep' ? 'retPrep' : 'retFollow';
    else mode = crew.some((n) => n > 0) ? 'harbor' : 'tour';
    if (mode !== D.mode) { D.mode = mode; D.i = -1; D.next = 0; }
    if (mode === 'force') { const [name, team] = this.forceShot; return { key: 'force' + name + team, name, team: +team || 0, dur: 8, w: 2 }; }
    const seq = SEQ[mode];
    if (!seq) return { key: mode + (F ? F.team : ''), name: mode, B: F, w: SHOT_W[mode] ?? 1.3 };
    if (t >= D.next) {
      D.i = (D.i + 1) % seq.length; D.n++;
      const [name, dur, team] = seq[D.i];
      D.next = t + dur; D.cur = { name, dur, team: team ?? this._pickTeam(crew, D), w: SHOT_W[name] ?? 1.3 };
    }
    return { key: mode + D.n, ...D.cur };
  }
  // 单条船的特写给哪条：只有一队有真人时多给那队（自己的船），两队都有或都没有就轮流
  _pickTeam(crew, D) {
    const have = crew.map((n, i) => (n > 0 ? i : -1)).filter((i) => i >= 0);
    D.alt++;
    if (have.length === 1) { const mine = have[0]; return D.alt % 3 ? mine : (mine + 1 + ((D.alt / 3) | 0) % (NB - 1)) % NB; } // 三次里两次给自己的船
    return D.alt % NB;
  }
  // 船身坐标（不跟着起伏）→ 世界：f 沿船头方向，s 往右舷（船朝 +x 时就是观众这侧 +z），y 是离水面的高度
  _bp(B, f, y, s, out = V()) { const hx = Math.cos(B.yaw), hz = -Math.sin(B.yaw); return out.set(B.x + hx * f - hz * s, y, B.z + hz * f + hx * s); }

  // 机位：u = 进这个机位后过了几秒。写进 S：pos 位置、look 看向、fov 焦距、vo 主体放在画面哪儿、shade 影子跟着镜头
  _shot(P, u, S, st) {
    const xs = this.boats.map((q) => q.x), B = P.B ?? this.boats[P.team] ?? this.boats[0], k = clamp(u / (P.dur || 1));
    const mx = Math.min(...xs), Mx = Math.max(...xs), c = xs.reduce((a, x) => a + x, 0) / xs.length + 4, g = Mx - mx;
    const W3 = NB === 3; // 三条船：泳道宽了一倍，全景镜头拉远些
    const lobby = () => { S.vo.x = 0.42; S.vo.y = 0.55; S.shade = true; }; // 候场：右边是二维码，主体放偏左
    switch (P.name) {
      // —— 比赛 ——
      case 'start': // 倒数：贴着水面停在两条龙头正前方，开划后龙头朝镜头冲过来
        if (W3) { S.pos.set(31 - u * 0.6, 2.4, 2); S.look.set(4, 1.3, 0); } else { S.pos.set(19 - u * 0.6, 1.7, 1.2); S.look.set(4, 1.3, 0); } break;
      case 'wide': // 两船全景（观众这侧），慢慢横移
        S.pos.set(c - 11 + 3 * Math.sin(u * 0.3), 5.6 + g * 0.1 + Math.sin(u * 0.45) + (W3 ? 3.5 : 0), 18.5 + g * 0.5 + (W3 ? 9 : 0)); S.look.set(c + 6, 1.1, -1.5); S.fov = 36; break;
      case 'drum': { // 鼓手特写：在桨手头顶那一侧绕着鼓转，看得到鼓手的脸、落槌和鼓面亮起
        const f = lerp(0.5, 0.78, k) * Math.PI, R = 2.5;
        this._bp(B, 3.45 + R * Math.cos(f), 1.7 + 0.25 * k, R * Math.sin(f), S.pos); this._bp(B, 3.85, 0.8, 0, S.look); S.fov = 44; break;
      }
      case 'crew': // 桨手正面：在船头侧前方往回看一排桨手
        this._bp(B, 5 - u * 0.15, 1.9, 3.3, S.pos); this._bp(B, -1, 0.85, 0, S.look); S.fov = 40; break;
      case 'head': // 龙头低角度：在船前贴着水面，龙头一点点逼近
        this._bp(B, 15 - u * 0.3, 0.9, 2.2, S.pos); this._bp(B, 6, 1.5, 0, S.look); S.fov = 34; break;
      case 'chase': // 船后追拍：两条船往标竿和水心殿冲
        S.pos.set(mx - (W3 ? 22 : 13), W3 ? 7 : 4.2, 1.5 + 2 * Math.sin(u * 0.35)); S.look.set(Mx + 18, 0.8, 0); break;
      case 'top': { // 高处斜着往下看两条船，慢慢转：两条船整个在画面中间（船身中点在船根前 0.4 m），前后拉开了就飞远一点
        const an = 0.2 + u * 0.05, k = (1 + g * 0.035) * (W3 ? 1.4 : 1), tx = c - 2.8, tz = 0.75;
        S.pos.set(tx + Math.sin(an) * 16 * k, 21 * k, tz + Math.cos(an) * 16 * k); S.look.set(tx, 0, tz); S.fov = 40; break;
      }
      case 'orbit': { // 在这条船外侧（不隔着另一条船）从船尾绕到船头
        const so = Math.sign(LANE_Z[B.team]) || 1, f = lerp(-0.85, 0.95, k), R = 8.5;
        this._bp(B, 0.5 + R * Math.sin(f), 2.6 + 0.6 * Math.sin(u * 0.5), so * R * Math.cos(f), S.pos); this._bp(B, 1, 0.9, 0, S.look); break;
      }
      case 'flyover': { // 从观众这侧升起，越过两条船，飞向远岸的看客
        const e = easeIO(k);
        S.pos.set(c - 1 + u * 0.6, 8, lerp(15, -9, e)); S.look.set(c + 3 + u * 0.6, 0.5, lerp(1, -22, e)); break;
      }
      case 'crowd': // 远岸看客：贴着岸边水面、跟着船往前飞，回头看前排的脸（船划到的那一段正叫好）
        S.pos.set(Mx + 2 + u * 0.9, 2.0 + 0.1 * Math.sin(u * 0.6), -21.3); S.look.set(Mx - 3 + u * 0.9, 1.45, -27.2); S.fov = 40; break;
      case 'press': // 终点旁记者区：摄影师一排长焦对着来船，出镜记者对着摄像机说话；镜头低低地横移过去
        S.pos.set(POLE_X - 6.7 + u * 0.5, 1.95, -22.4); S.look.set(POLE_X + 2.3 + u * 0.3, 1.5, -26.3); S.fov = 38; break;
      case 'finish': // 标竿旁等着看夺标
        S.pos.set(POLE_X + 10.8 + 1.5 * Math.sin(u * 0.3), 3.3 + (W3 ? 1.5 : 0), 15.5 + (W3 ? 7 : 0)); S.look.set(POLE_X - 4.2, 2.2, -1); S.fov = 36; break;
      case 'win': { // 结果面板在下方：从前侧方看叼着锦标的龙头，边转边升高，烟花在后面
        const w = st.winner, W = this.boats[w], cx = W ? W.x + 6.5 : c + 2.5, cz = W ? LANE_Z[w] : 0, th = 1.25 - u * 0.1, r = (W ? 9 : 16) + u * 0.6;
        S.pos.set(cx + Math.sin(th) * r, 2.6 + u * 0.45, cz + 2 + Math.cos(th) * r); S.look.set(cx - 2.5, 2.2 + u * 0.1, cz); S.vo.y = 0.33; break;
      }
      // —— 回起点 ——
      case 'retPrep': { // 凑近看舵手拿马达、拉绳：在右舷外（马达那侧、也是观众这侧），另一条船不会挡
        const s = this._bp(B, -4.4, 1.0, 0);
        S.pos.set(s.x - 3.2, 2.5, s.z + 6.2); S.look.set(s.x + 0.4, 0.95, s.z); S.vo.x = 0.33; S.vo.y = 0.64; S.fov = 36; break;
      }
      case 'retFollow': { // 跟拍：在船后、偏观众这一侧；船掉头时跟着绕过去
        const hx = Math.cos(B.yaw), hz = -Math.sin(B.yaw);
        S.pos.set(B.x - hx * 10, 3.6, B.z - hz * 10 + 6.5); S.look.set(B.x + hx * 4, 0.6, B.z + hz * 4); S.vo.x = 0.4; S.vo.y = 0.62; S.fov = 36; break;
      }
      // —— 候场，有人上船：船放在左下（左上是标题、右边是二维码），在两船周围慢慢转、贴近走一趟 ——
      case 'harbor': {
        const an = Math.sin(this.time * 0.07) * 0.35, cc = V(1.2, 0.9, 0.5), off = V(6.5, 12.5 + Math.sin(u * 0.15) * 1.5, 23.5).applyAxisAngle(V(0, 1, 0), an);
        S.pos.copy(cc).add(off); S.look.copy(cc); S.vo.x = 0.4; S.vo.y = 0.62; S.fov = 36; break;
      }
      case 'pass':
        S.pos.set(-6 + u * 1.6, 3, 13.5); S.look.set(S.pos.x + 3, 0.9, -1.5); S.vo.x = 0.42; S.vo.y = 0.58; break;
      // —— 候场，没人：绕金明池飞一圈 ——
      case 'reveal': { // 从龙头旁边贴着水面升起，往后拉出整个池子
        const e = easeIO(k);
        S.pos.lerpVectors(V(11, 1.5, 9.5), V(-16, 17, 31), e); S.look.lerpVectors(V(3, 1, 0), V(45, 2, -14), e); S.fov = 40; lobby(); break;
      }
      case 'shore': // 沿远岸低飞，看客、彩棚、楼上的人
        S.pos.set(14 + u * 3.6, 3.6, -16.5); S.look.set(22 + u * 3.6, 2.2, -29); lobby(); break;
      case 'market': // 贴着水边、看客前排的头顶高度慢慢往回飘（两棵柳树中间的空当，不钻进柳丝里）：看客的脸，后面步道上逛的、拍照的，再后面一排小吃摊
        S.pos.set(44 - u * 0.45, 2.4 + 0.12 * Math.sin(u * 0.4), -23.2); S.look.set(41 - u * 0.45, 1.5, -32); S.fov = 42; lobby(); break;
      case 'stalls': { // 升到看客头顶上，往下看步道和小吃摊：牵着手逛的一家人、追着跑的小孩、冒热气的蒸笼
        const e = easeIO(k);
        S.pos.set(lerp(38.8, 41.5, e), lerp(4.0, 4.8, e), lerp(-26.8, -26.3, e)); S.look.set(lerp(39.5, 42.5, e), 1.2, -33.2); S.fov = 44; lobby(); break;
      }
      case 'poles': { // 绕着标竿和锦标
        const f = lerp(0.35, 1.45, k), R = 12;
        S.pos.set(POLE_X - R * Math.cos(f), 4.2 + u * 0.25, R * Math.sin(f)); S.look.set(POLE_X, 5, 0); S.fov = 40; lobby(); break;
      }
      case 'palace': { // 水心殿和仙桥
        const f = lerp(-0.55, 0.45, k), R = 27;
        S.pos.set(HALL_X - R * Math.cos(f), 7.5, R * Math.sin(f) - 2); S.look.set(HALL_X, 4.5, -4); S.fov = 40; lobby(); break;
      }
      case 'city': // 高处看过去：店铺、城墙、铁塔
        S.pos.set(96 + u * 1.4, 21 + u * 0.4, 36); S.look.set(150, 9, -100); S.fov = 40; lobby(); break;
      case 'lanes': { // 贴着两条泳道中间飞回起点，两条船越来越近
        const x = Math.max(17, 64 - u * 4.6);
        S.pos.set(x, 2.3, 0); S.look.set(x - 22, 1, 0); S.fov = 40; lobby(); break;
      }
    }
    if (st.phase === 'lobby' && (P.name === 'drum' || P.name === 'head')) { S.vo.x = 0.42; S.vo.y = 0.55; }
  }

  // 无人机的飞法：位置、看向点各是一个临界阻尼的弹簧，加上目标速度的前馈（跟拍运动的船不落后；换机位那一帧目标跳了，不算速度）。
  // 路远就先爬高，越近越落回目标高度（飞过船上的人、桥和柳树）。飞的时候按横向加速度略微侧倾，慢下来时有一点点悬停的漂。
  _fly(D, S, t, dt) {
    const inv = 1 / Math.max(dt, 1e-3), kf = damp(5, dt);
    if (D.hasT) { D.tvp.lerp(_dv.subVectors(S.pos, D.pT).multiplyScalar(inv), kf); D.tvl.lerp(_dv.subVectors(S.look, D.lT).multiplyScalar(inv), kf); }
    D.pT.copy(S.pos); D.lT.copy(S.look); D.hasT = true;
    if (D.cut) {
      D.p.copy(S.pos); D.l.copy(S.look); D.v.set(0, 0, 0); D.lv.set(0, 0, 0); D.tvp.set(0, 0, 0); D.tvl.set(0, 0, 0); D.vPrev.set(0, 0, 0); D.acc.set(0, 0, 0);
      D.fov = S.fov; D.vo.x = S.vo.x; D.vo.y = S.vo.y; D.roll = 0; D.cut = false;
    } else {
      const goal = _dg.copy(S.pos); goal.y += clamp((D.p.distanceTo(S.pos) - 4) * 0.22, 0, 7);
      spring(D.p, D.v, goal, D.tvp, D.w, dt); spring(D.l, D.lv, S.look, D.tvl, D.w * 1.4, dt);
      if (D.p.y < 0.45) { D.p.y = 0.45; D.v.y = Math.max(0, D.v.y); }
      D.fov += (S.fov - D.fov) * damp(1.5, dt); D.vo.x += (S.vo.x - D.vo.x) * damp(1.5, dt); D.vo.y += (S.vo.y - D.vo.y) * damp(1.5, dt);
    }
    if (D.l.distanceToSquared(D.p) < 0.25) D.l.add(_dv.set(0, -0.2, 0.6)); // 看向点不能跟镜头重合
    D.acc.lerp(_dv.subVectors(D.v, D.vPrev).multiplyScalar(inv), damp(4, dt)); D.vPrev.copy(D.v);
    const hover = clamp(1 - D.v.length() / 4), cam = this.camera;
    cam.position.copy(D.p).add(_dv.set(Math.sin(t * 0.43) * 0.07, Math.sin(t * 0.61 + 1.3) * 0.05, Math.sin(t * 0.37 + 2.1) * 0.07).multiplyScalar(hover));
    cam.lookAt(D.l);
    const right = _dv.set(1, 0, 0).applyQuaternion(cam.quaternion);
    D.roll += (clamp(-D.acc.dot(right) * 0.012, -0.06, 0.06) - D.roll) * damp(2.5, dt);
    cam.rotateZ(D.roll);
    if (Math.abs(cam.fov - D.fov) > 1e-3) { cam.fov = D.fov; this.parts.mat.uniforms.uScale.value = (this.H * this.renderer.getPixelRatio()) / (2 * Math.tan((D.fov * Math.PI) / 360)); }
    cam.setViewOffset(this.W, this.H, (0.5 - D.vo.x) * this.W, (0.5 - D.vo.y) * this.H, this.W, this.H);
  }
  // 表演赛被打断（有人扫码上船）：船直接回起点，镜头直接切过去（这一下画面是黑的）
  home() {
    this.skipReturn();
    this.boats?.forEach((B, team) => { B.x = X0; B.z = LANE_Z[team]; B.yaw = 0; B.spd = 0; B.v = 0; B.surge = 0; this.phys?.place(team, X0, LANE_Z[team]); });
    if (this.drone) this.drone.cut = true;
  }

  // ---------- DOM 标签 ----------
  _updDom(st, t) {
    const o = {};
    this.boats.forEach((B, team) => B.rowers.forEach((f, i) => {
      const el = this.seatTags[team][i];
      let show = st.phase === 'lobby' && !this.boats[team].ret && f.label && f.vis > 0.5;
      if (show) show = !this._project(f.head.getWorldPosition(V()).add(V(0, 0.45, 0)), o).behind; // 镜头飞到船前后时人可能在镜头背后
      if (show) {
        el.style.transform = `translate(${o.x}px,${o.y}px) translate(-50%,-100%)`;
        if (el.textContent !== f.label) el.textContent = f.label;
        el.classList.toggle('rdy', f.label.includes('备'));
      }
      el.classList.toggle('on', !!show);
    }));
    this.pops = this.pops.filter((p) => {
      const age = t - p.t0;
      if (age > 1.1) { p.el.style.opacity = 0; this.popFree[p.key].push(p.el); return false; }
      this._project(p.anchor(), o);
      const rise = ease(clamp(age / 1.1)) * 40, sc = age < 0.12 ? 0.6 + age / 0.12 * 0.5 : 1.1 - Math.min(0.1, (age - 0.12)), op = age < 0.8 ? 1 : 1 - (age - 0.8) / 0.3;
      p.el.style.transform = `translate(${o.x}px,${o.y - rise}px) translate(-50%,-100%) scale(${sc})`; p.el.style.opacity = o.behind ? 0 : op;
      return true;
    });
  }

  // 每 3 秒看一次平均帧率，太低就降一档（只降不升；Q 键手动切）
  _autoQuality(dt) {
    if (!this.autoQ || this.quality !== 'high') return;
    if (this.extraLoading) { this.qStart = this.time; this.frames = []; return; }   // 候场人群、看客在后台载入、烘贴图、编译着色器时会卡几下，不算
    this.qStart ??= this.time; if (this.time - this.qStart < 6) return; // 刚载入时编译着色器会卡几帧，不算
    this.frames.push(dt); const sum = this.frames.reduce((s, x) => s + x, 0);
    if (sum < 3) return;
    const fps = this.frames.length / sum; this.frames = [];
    if (fps < 26) { const q = 'low'; this.setQuality(q); console.info(`[jmc] 帧率 ${fps.toFixed(0)}，自动切到 ${q} 画质`); }
  }
}
