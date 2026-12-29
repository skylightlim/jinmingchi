import { CrowdPose } from './crowd-pose.js';
import { songColors } from './wardrobe.js';
// 水边的看客（models/crowd.glb 里的写实人，Blender blender/crowd.py 生成）。
//   实例化 + GPU 蒙皮：每种人把要用的动作片段逐帧烘成一张骨骼矩阵贴图（一行一帧，每根骨头 3 个像素），
//   每个人带「片段 A + 相位 + 速度」和「片段 B + 开始淡入的时刻」，着色器自己按时间取帧。换动作的短时间内，CPU 在骨骼局部坐标系插值。
//   身子跟着船转也在着色器里算（按船的位置，每人跟的多少、往前看多远不一样）。
//   按距离换完整、Mid、Lo、Far 四档。脚留在原地，腰、胸、颈和头逐段转向船。
//   每人按场面（候场 / 倒数 / 开划 / 夺标）和船离自己多远挑动作，过一阵换一个：
//     看、两手交握、背着手、叉腰、聊天、扇扇子、吃糖葫芦、举手机拍、自拍、指给旁边的人看、鼓掌、挥手、举小旗、握拳喊、举双手叫好……
//   船划到面前那一段的人更来劲（叫好、挥手、握拳的多）；拍照的人偶尔闪一下闪光灯。沿岸前排隔一段有个拿长焦跟拍的摄影师。
//   终点旁记者区：几个摄影师跟着船拍，扛摄像机的对着出镜记者，记者拿着话筒说话（这些人用完整精度、骨架动画），前面拉一道隔离绳。
// 坐标：three（x 沿赛道，y 向上，z 朝观众这侧），人在模型里面朝 +x。
import * as THREE from 'three';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ZONE, ROWS, TRUNKS, GROUND, COPING } from './market.js';
import { soleLift, turnPose, advancePose } from './stance.js';
import { addFace, faceFrame, faceUniforms, eyeWhiteByColor, seedAt } from './faces.js';

const FPS = 24, FADE = 0.86;
// 精度档：[名字, 省到哪一档, 离镜头多远以内用它（最后一档不限）]。省：0 照常；1 省一点的蒙皮（CROWD_FAR）；2 再不推脸形（CROWD_FLATFACE）。
// vfar（60 m 外，每人约 350 个三角形）是 crowd.py 新加的一档，旧的 crowd.glb 里没有就跳过，far 一直用到最远
const LEVELS = [['full', 0, 5], ['mid', 0, 9], ['lo', 1, 35], ['far', 2, 60], ['vfar', 2, Infinity]];
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const _pv = new THREE.Vector3(), _fm = new THREE.Matrix4();
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const nameRe = (n) => new RegExp('^' + n + '(\\.?\\d{3})?(_\\d+)?$');
function find(root, name) { const r = nameRe(name); let out = null; root.traverse((o) => { if (!out && r.test(o.name)) out = o; }); return out; }

export const KINDS = ['Scholar', 'Worker', 'Lady', 'Boy', 'Girl', 'Press', 'Anchor'];
const KID = { Boy: 1, Girl: 1 };
// 片段 → 手里拿的道具（crowd.glb 里 <人>Prop<道具>）
export const PROP = { Photo: 'Phone', Selfie: 'Phone', Pose: 'Fan', FanSelf: 'Fan', Eat: 'Haw', Flag: 'Flag', Shoot: 'Dslr', TVCam: 'TvCam', Report: 'Mic' };
const SNAP = { Photo: 1, Selfie: 1, Shoot: 1 };   // 会闪闪光灯的
// 实例化的看客用到的片段（烘进骨骼贴图）
const GREETING = new Set(['Wave', 'Flag', 'Cheer', 'Pump', 'Clap', 'Point']);
// 手在背后、腰间或握着道具时，先垂手再换动作，避免手穿过身体或道具突然换手。
const NEEDS_REST = new Set(['Back', 'Hips', ...Object.keys(PROP)]);
const USE = ['Idle', 'Clasp', 'Back', 'Hips', 'Chat', 'Photo', 'Selfie', 'FanSelf', 'Eat', 'Point', 'Clap', 'Wave', 'Flag', 'Pump', 'Cheer', 'Shoot'];
// 各场面挑动作的权重（这种人没有的片段跳过）
const MENU = {
  lobby: { Idle: 4.2, Clasp: 2.4, Back: 0.9, Hips: 0.35, Chat: 1.4, Photo: 0.5, Selfie: 0.2, FanSelf: 0.8, Eat: 0.35 },
  count: { Idle: 2, Clasp: 1, Back: 0.7, Hips: 0.6, Photo: 1.6, Point: 1.0, Chat: 0.6, Clap: 0.8, Flag: 0.5, FanSelf: 0.4, Wave: 0.3 },
  // 船靠近才更常挥手、鼓掌，间隔有歇息。
  race: { Clap: 2.4, Photo: 1.5, Point: 0.65, Idle: 2.7, Wave: 0.55, Pump: 0.17, Cheer: 0.2, Flag: 0.5, Clasp: 0.5, Back: 0.4, Hips: 0.5, Chat: 0.5, FanSelf: 0.3 },
  near: { Clap: 3.0, Photo: 1.6, Point: 0.7, Idle: 1.5, Wave: 0.9, Pump: 0.3, Cheer: 0.45, Flag: 0.5, Clasp: 0.3, Chat: 0.3 },   // 船正从面前划过
  result: { Clap: 3.0, Photo: 1.3, Cheer: 0.9, Wave: 1.0, Pump: 0.7, Flag: 0.6, Point: 0.5, Idle: 1.4, Chat: 0.8, Hips: 0.3, Clasp: 0.3 },
};
const KIND_W = { Scholar: { Back: 2.2, Clasp: 1.4, Pump: 0.5, Cheer: 0.6 }, Worker: { Hips: 1.6, Pump: 1.4, Cheer: 1.3 }, Lady: { Clasp: 1.3, Pump: 0.4 },
  Press: { Photo: 1.4, Hips: 1.2 }, Anchor: { Photo: 1.3, Selfie: 1.5 }, Boy: { Cheer: 1.6, Wave: 1.4 }, Girl: { Cheer: 1.4, Wave: 1.5, Clap: 1.3 } };
// 一种人的样子挑多久（秒）
const HOLD = { lobby: [7, 20], count: [5, 12], race: [4, 10], near: [3, 7], result: [4, 9] };

const hex = (a) => a.map((c) => new THREE.Color(c));
const PAL = {
  tee: hex(['#f2f2ee', '#1d1f24', '#2f4a7a', '#b8312f', '#e8c33a', '#5f7f5a', '#8a8f96', '#d98a3a', '#3c7ca8', '#efe3cf']),
  jeans: hex(['#2f3f5c', '#1c1c1f', '#7a6a50', '#4a4f57', '#3a4d6b']),
  jacket: hex(['#3a3f46', '#6b5a44', '#20252c', '#8a7a5c', '#2e4057', '#5a2f2f', '#d6d2c8']),
  blazer: hex(['#b02a34', '#1f2f52', '#f0ece4', '#2b2b2f', '#7a8fa6', '#c98a5a', '#3f6b5a']),
  shirt: hex(['#ffffff', '#f2ece0', '#dfe8f2', '#1d1f24']),
};
export function colors(kind, R) {
  const pk = (a) => a[Math.floor(R() * a.length)];
  if (kind === 'Press') return { Tunic: pk(PAL.tee), Pants: pk(PAL.jeans), Accent: pk(PAL.jacket) };
  if (kind === 'Anchor') return { Tunic: pk(PAL.blazer), Pants: pk(PAL.jeans), Accent: pk(PAL.shirt) };
  return songColors(kind, R);
}
const PART = (m) => /HDTunic/.test(m.name) ? 'Tunic' : /HDPants/.test(m.name) ? 'Pants' : /HDAccent/.test(m.name) ? 'Accent' : null;

// ---------- GPU 蒙皮的着色器片段 ----------
const SKIN_PARS = /* glsl */`
uniform highp sampler2D uBones;
uniform highp sampler2D uTransitions;
uniform float uTime;
uniform float uCheap;          // 1：画水里倒影那一遍（只取最重的一根骨头、最近的一帧；倒影里不画道具）
uniform vec4 uLook;            // x 船的位置、z 航道中线、w 跟着船转的总强度
attribute vec4 aClipA;         // 片段 A：起始行、帧数（过渡时改为 -1 - 过渡行）、相位（秒）、速度
attribute vec4 aClipB;         // 片段 B：起始行、帧数、相位、开始淡入的时刻
attribute vec4 aLook;          // 跟着转多少、看船前面多远、最多转多少（弧度）
attribute float aTurn;
uniform vec2 uCameraRows;
attribute vec4 skinIndex;
attribute vec4 skinWeight;
mat4 cBone(float i, int r) {
  int x = int(i) * 3;
  if (r < 0) {
    int y = -1 - r;
    return mat4(texelFetch(uTransitions, ivec2(x, y), 0), texelFetch(uTransitions, ivec2(x + 1, y), 0),
                texelFetch(uTransitions, ivec2(x + 2, y), 0), vec4(0.,0.,0.,1.));
  }
  return mat4(texelFetch(uBones, ivec2(x, r), 0), texelFetch(uBones, ivec2(x + 1, r), 0), texelFetch(uBones, ivec2(x + 2, r), 0), vec4(0.0, 0.0, 0.0, 1.0));
}
mat4 cLerp(float i, int r0, int r1, float a) { if (r0 == r1) return cBone(i, r0); return cBone(i, r0) * (1.0 - a) + cBone(i, r1) * a; }
#ifdef CROWD_FAR
// 远处的人（Lo、Far 档）：最多三根骨头（第三根太轻就不要）。帧间照样插值：道具（另画）要和手对得上
mat4 cPose(int r0, int r1, float a) {
  if (uCheap > 0.5) return cBone(skinIndex.x, a < 0.5 ? r0 : r1);
  float wz = skinWeight.z > 0.12 ? skinWeight.z : 0.0;
  mat4 m = skinWeight.x * cLerp(skinIndex.x, r0, r1, a);
  if (skinWeight.y > 0.0) m += skinWeight.y * cLerp(skinIndex.y, r0, r1, a);
  if (wz > 0.0) m += wz * cLerp(skinIndex.z, r0, r1, a);
  return m * (1.0 / (skinWeight.x + skinWeight.y + wz));
}
#else
mat4 cPose(int r0, int r1, float a) {
  if (uCheap > 0.5) return cBone(skinIndex.x, a < 0.5 ? r0 : r1);
  mat4 m = skinWeight.x * cLerp(skinIndex.x, r0, r1, a);
  if (skinWeight.y > 0.0) m += skinWeight.y * cLerp(skinIndex.y, r0, r1, a);
  if (skinWeight.z > 0.0) m += skinWeight.z * cLerp(skinIndex.z, r0, r1, a);
  if (skinWeight.w > 0.0) m += skinWeight.w * cLerp(skinIndex.w, r0, r1, a);
  return m;
}
#endif
mat4 cClip(vec3 c, float rate) {
  float f = mod((uTime * rate + c.z) * ${FPS.toFixed(1)}, c.y), f0 = floor(f);
  return cPose(int(c.x + f0), int(c.x + mod(f0 + 1.0, c.y)), f - f0);
}
uniform vec4 uJoyRows;
float joyAt(float row) {
  vec4 matches = 1.0 - step(vec4(0.5), abs(uJoyRows - row));
  return dot(matches,vec4(1.0,0.6,0.75,0.45));
}
float crowdJoy() {
  return mix(joyAt(aClipA.x),joyAt(aClipB.x),smoothstep(aClipB.w, aClipB.w + ${FADE.toFixed(2)}, uTime));
}
mat4 crowdSkin() {
  if (aClipA.y < 0.) return cPose(int(aClipA.y), int(aClipA.y), 0.);
  if (uTime < aClipB.w) return cClip(aClipA.xyz, aClipA.w);
  return cClip(aClipB.xyz, aClipA.w);
}
float cameraPose(float row) {
  return any(lessThan(abs(uCameraRows-row),vec2(.5))) ? 1. : 0.;
}
mat3 crowdYaw() {
  vec3 P0 = instanceMatrix[3].xyz, fw = instanceMatrix[0].xyz;
  vec2 tg = vec2(uLook.x + aLook.y - P0.x, uLook.z - P0.z);
  float d = atan(-tg.y, tg.x) - atan(-fw.z, fw.x);
  d = mod(d + 3.14159265, 6.2831853) - 3.14159265;
  d = clamp(d, -aLook.z, aLook.z) * aLook.x * uLook.w;
  // 摄影时头和机身一起转，避免眼睛离开取景器。下肢保持站位。
  float lockHead = mix(cameraPose(aClipA.x), cameraPose(aClipB.x),
                       smoothstep(aClipB.w, aClipB.w + ${FADE.toFixed(2)}, uTime));
  d *= mix(aTurn, min(aTurn, .59), lockHead);
  float c = cos(d), s = sin(d);
  return mat3(c, 0.0, -s, 0.0, 1.0, 0.0, s, 0.0, c);
}
`;
// 几个部件合成一个网格：aPart 0 皮肤和道具（顶点色）、1 上衣、2 下裳（这两种带麻布贴图）、3 点缀
// 每人三种布色压成一个实例属性 aCols（每个分量是一种颜色的 sRGB 0xRRGGBB；顶点属性最多 16 个，分开放会超）
const MERGE_VERT_PARS = `attribute float aPart;
attribute vec3 aCols;
varying float vCloth;
vec3 cUnpack(float f) {
  f = floor(f);
  vec3 c = vec3(floor(f / 65536.0), mod(floor(f / 256.0), 256.0), mod(f, 256.0)) / 255.0;
  return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}
`;
const MERGE_VERT = `
  vColor.rgb *= aPart < 0.5 ? vec3(1.0) : cUnpack(aPart < 1.5 ? aCols.x : aPart < 2.5 ? aCols.y : aCols.z);
  vCloth = aPart > 0.5 && aPart < 2.5 ? 1.0 : 0.0;`;
const MERGE_MAP = `
#ifdef USE_MAP
  diffuseColor *= mix(vec4(1.0), texture2D(map, vMapUv), vCloth);
#endif`;
// 片段贴图里存的是每根骨头矩阵的前三行 r0 r1 r2：mat4(r0, r1, r2, (0,0,0,1)) 是它的转置，v * 它 = M v
const SKIN_NORMAL = 'mat4 cS = crowdSkin(); mat3 cR = crowdYaw();\nobjectNormal = cR * (objectNormal * mat3(cS));';
const SKIN_POS = '#ifdef FACE_SEED\nvec3 transformed = cR * (vec4(position + faceD, 1.0) * cS).xyz;\n#else\nvec3 transformed = cR * (vec4(position, 1.0) * cS).xyz;\n#endif';   // faceD：这个人的脸（faces.js）

// crowd.py 的 make_props 单独摆了一次手。烘循环时 IK 从上一圈接着算，手腕可能
// 选了另一个角度。用实际的第 0 帧校准刚性道具，之后仍由原来的右手骨驱动。
function fitProp(K, clip, skel, pre, post) {
  const camera = clip === 'Shoot', node = K.props[camera ? 'Dslr' : 'Flag'];
  if (!node) return;
  const bone = name => { const re = nameRe(name); return skel.bones.findIndex(b => re.test(b.name)); };
  const pose = i => pre.clone().multiply(skel.bones[i].matrixWorld).multiply(skel.boneInverses[i]).multiply(post);
  const wrist = bone('handR'); if (wrist < 0) return;
  const hand = pose(wrist);
  const center = points => points.reduce((s, p) => s.add(p), V()).divideScalar(points.length);
  const frame = (at, axis, side) => {
    const x = axis.clone().normalize(), y = V().crossVectors(side, x).normalize();
    return new THREE.Matrix4().makeBasis(x, y, V().crossVectors(x, y)).setPosition(at);
  };
  const dark = [], bright = [], rest = [];
  node.traverse(o => {
    if (!o.isSkinnedMesh) return;
    const { position, color } = o.geometry.attributes;
    if (camera && !color) return;
    for (let i = 0; i < position.count; i++) {
      // 单反的前镜片、浅灰镜筒、机身；旗子的竹竿和旗面。
      const part = camera ? (color.getX(i) < .006 ? dark : color.getX(i) > .5 ? bright : rest)
                          : PART(o.material) === 'Accent' ? bright : dark;
      part.push(V().fromBufferAttribute(position, i).applyMatrix4(hand));
    }
  });
  if (!dark.length || !bright.length) return;
  let from, to;
  if (camera) {
    const head = bone('head'); if (head < 0 || !K.face) return;
    const lens = center(bright), forward = center(dark).sub(lens).normalize();
    // CAM 的镜筒中心在机身前 19.4 cm、下 5 mm。机身中间的截面只有右侧握把有顶点。
    const axis = lens.addScaledVector(forward, -.194);
    const plane = axis.dot(forward);
    const grip = rest.filter(p => Math.abs(p.dot(forward) - plane) < .012);
    if (!grip.length || forward.x > .99) return;
    const right = center(grip).sub(axis);
    const up = V().crossVectors(right, forward);
    if (up.lengthSq() < 1e-6) return;
    const body = axis.clone().addScaledVector(up.normalize(), .005);
    from = frame(body, forward, right);
    const eyes = V().copy(K.face.uFaceFrame.value).applyMatrix4(pose(head));
    to = new THREE.Matrix4().makeTranslation(eyes.x + .09, eyes.y - .034, eyes.z + .033);
  } else {
    // 杆两端各有一圈顶点。旗面所在的一头朝上，握点在距底 8 cm 处。
    const mid = center(dark), cloth = center(bright).sub(mid);
    const top = dark.filter(p => p.dot(cloth) > mid.dot(cloth));
    if (!top.length) return;
    const pole = center(top).sub(mid).normalize();
    const a = bone('middle01R'), b = bone('middle03R');
    if (pole.y > 0 || a < 0 || b < 0) return;
    from = frame(mid.addScaledVector(pole, -.17), pole, cloth);
    const grip = skel.bones[a].getWorldPosition(V()).lerp(skel.bones[b].getWorldPosition(V()), .5);
    to = frame(grip, V(.1, 1, 0), V(0, 0, 1));
  }
  const fix = hand.clone().invert().multiply(to).multiply(from.invert()).multiply(hand);
  node.traverse(o => { if (o.isSkinnedMesh) o.geometry = o.geometry.clone().applyMatrix4(fix); });
}

// 把一种人的片段逐帧烘成骨骼矩阵贴图
function bake(K, names) {
  const root = cloneSkinned(K.obj); root.position.set(0, 0, 0); root.quaternion.identity(); root.scale.set(1, 1, 1); root.updateMatrixWorld(true);
  let sk = null; root.traverse((o) => { if (o.isSkinnedMesh && (!sk || /Lo(_\d+)?$/.test(o.name))) sk = o; });
  const skel = sk.skeleton;
  const pre = new THREE.Matrix4().multiplyMatrices(sk.matrixWorld, sk.bindMatrixInverse), post = sk.bindMatrix;
  root.traverse((o) => {   // 同一副骨架的别的网格（Mid、道具）要和 Lo 的绑定矩阵一样，才能共用这张贴图
    if (!o.isSkinnedMesh || o === sk) return;
    const a = new THREE.Matrix4().multiplyMatrices(o.matrixWorld, o.bindMatrixInverse).elements, b = o.bindMatrix.elements;
    if (a.some((v, i) => Math.abs(v - pre.elements[i]) > 1e-4) || b.some((v, i) => Math.abs(v - post.elements[i]) > 1e-4)) console.warn('audience: 绑定矩阵不一致', K.name, o.name);
  });
  const rows = {}; let total = 0;
  for (const n of names) { const f = Math.max(1, Math.round(K.clips[n].duration * FPS)); rows[n] = [total, f]; total += f; }
  const pose = new CrowdPose(skel, pre, post, total), mixer = new THREE.AnimationMixer(root);
  for (const n of names) {
    const act = mixer.clipAction(K.clips[n]); act.play();
    const [r0, f] = rows[n];
    for (let i = 0; i < f; i++) {
      mixer.setTime(i / FPS); root.updateMatrixWorld(true);
      if (!i && (n === 'Shoot' || n === 'Flag')) fitProp(K, n, skel, pre, post);
      pose.capture(r0 + i, pre);
    }
    act.stop(); mixer.uncacheAction(K.clips[n]);
  }
  return { tex: pose.tex, pose, rows };
}
// 共用顶点数据、自己一套属性（好挂实例属性）
function shareGeo(g0) {
  const g = new THREE.BufferGeometry(); for (const [k, a] of Object.entries(g0.attributes)) g.setAttribute(k, a);
  g.setIndex(g0.index); for (const gr of g0.groups) g.addGroup(gr.start, gr.count, gr.materialIndex);
  g.boundingSphere = g0.boundingSphere; return g;
}

// 只在载入时从蒙皮权重算一次。手、道具和上胸转同一个角度，腰椎到颈椎逐段增加。
// GLTFLoader 会去掉骨头名字里的点，重复的名字还带编号。
function turnWeights(geo, skeleton) {
  const amount = skeleton.bones.map(({ name }) => {
    // 裙片上端随腰略转，下摆只跟布料烘焙动作，不跟着胸口扭。
    if (/^skirt\d+[ab]/.test(name)) return /^skirt\d+a/.test(name) ? .06 : 0;
    if (/^(root|thigh|shin|foot|toe)/.test(name)) return 0;
    if (/^hips/.test(name)) return .1;
    if (/^spine/.test(name)) return .22;
    if (/^chest/.test(name)) return .4;
    if (/^neck/.test(name)) return .78;
    if (/^head/.test(name)) return 1;
    return .59;
  });
  const { skinIndex, skinWeight } = geo.attributes, data = new Float32Array(skinIndex.count);
  for (let i = 0; i < data.length; i++) {
    for (let j = 0; j < 4; j++) data[i] += amount[skinIndex.getComponent(i, j)] * skinWeight.getComponent(i, j);
  }
  geo.setAttribute('aTurn', new THREE.BufferAttribute(data, 1));
}

export class Audience {
  // places：比赛时的看客站位 [{x, y, z, face, front, kid}]（scene3d 按岸、桥、台、楼上平座排好）；market：候场的写实人群（摊子、会走的人）
  constructor(gltf, ctx) {
    this.ctx = ctx; this.root = new THREE.Group(); this.root.name = 'Audience'; ctx.scene.add(this.root); this._fr = new THREE.Frustum();
    let seed = 97; this.rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    this.time = 0; this.uTime = { value: 0 }; this.uCheap = { value: 0 }; this.uLook = { value: new THREE.Vector4(0, 0, 0, 0) }; this.mats = {};
    this.kinds = {};
    const src = (this.src = gltf.scene);   // 隔离绳、闪光灯在 build() 里从这儿取
    for (const k of KINDS) {
      const obj = src.children.find((c) => nameRe(k + 'Rig').test(c.name)); if (!obj) continue;
      const clips = {}; for (const a of gltf.animations) if (a.name.startsWith(k + '.')) clips[a.name.slice(k.length + 1)] = a;
      const props = {}; obj.traverse((o) => { const m = new RegExp('^' + k + 'Prop([A-Za-z]+)$').exec(o.name); if (m) props[m[1]] = o; });
      this.kinds[k] = { name: k, obj, clips, props, full: find(obj, k), lo: find(obj, k + 'Lo'), mid: find(obj, k + 'Mid'), far: find(obj, k + 'Far'), vfar: find(obj, k + 'Vfar') };
      const fr = faceFrame(obj, k, eyeWhiteByColor); if (fr) this.kinds[k].face = faceUniforms(k, fr);   // 各人各一张脸（faces.js）：这种人两眼在哪、头多大
    }
    this.phase = null; this.people = []; this.groups = {}; this.hero = []; this.flashes = null; this.marketOn = null;
  }

  // 烘贴图、排人：分几帧做（候场时不卡）
  async build(places, market) {
    for (const K of Object.values(this.kinds)) {
      if (!K.lo || !K.mid) continue;
      K.lift = soleLift(K.full);
      K.use = USE.filter((n) => K.clips[n]); Object.assign(K, bake(K, K.use));
      await new Promise((r) => setTimeout(r, 0));
    }
    const R = this.rnd, ok = Object.keys(this.kinds).filter((k) => this.kinds[k].tex);
    if (!ok.length) return;
    const pickKind = (kid, modern = 0.09) => {
      if (kid) return R() < 0.5 ? 'Boy' : 'Girl';
      if (R() < modern) return R() < 0.5 ? 'Press' : 'Anchor';
      return ['Scholar', 'Worker', 'Lady', 'Lady', 'Scholar', 'Worker', 'Lady'][Math.floor(R() * 7)];
    };
    const mk = (tier, x, y, z, face, kind, extra = {}) => {
      if (!ok.includes(kind)) kind = ok.includes('Worker') ? 'Worker' : ok[0];
      const p = { tier, kind, x, y, z, face, s: KID[kind] ? lerp(0.92, 1.06, R()) : lerp(0.94, 1.05, R()), col: colors(kind, R), e: R(), rate: lerp(0.84, 1.04, R()),
        A: null, B: null, t0: -100, next: 0, mode: null, look: [lerp(0.55, .95, R()), lerp(-4, 9, R()), lerp(0.46, 0.76, R())], fs: seedAt(x, z), ...extra };
      this.people.push(p); return p;
    };
    // 比赛时：整条岸（终点旁记者区让出来）、仙桥、水心殿台、楼上平座
    const PEN = { x0: 146.6, x1: 152.4 };
    let n = 0;
    for (const q of places) {
      if (q.bank && q.z > -28.6 && q.x > PEN.x0 && q.x < PEN.x1) continue;     // 扛摄像机的站在这儿
      const kind = pickKind(q.kid, q.front ? 0.08 : 0.1);
      // hd：在写实人群那一段，候场时不画。refl：水里倒影只画前排和桥上、台上的人（后排在倒影里被前排和岸墙挡住）
      const hd = market ? market.hides(q.x, q.z) : false;
      // 隔离绳在 z=-26.75，前排要给伸到身前的手和衣袖留地方。
      const z = q.bank && q.x > 141.5 && q.x < 157.7 ? Math.min(q.z, -27.18) : q.z;
      const p = mk('lo', q.x, q.bank ? GROUND : q.y, z, q.face + (R() - 0.5) * (q.bank ? 0.6 : 0.3), kind, { hd, onBank: !!q.bank, refl: q.bank ? !!q.front : true });
      // 沿岸前排隔一段一个拿长焦跟拍的摄影师（记者区附近不放）
      if (q.front && q.bank && !q.kid && (n++ % 41) === 20 && Math.abs(q.x - 148) > 12 && ok.includes('Press')) Object.assign(p, { kind: 'Press', col: colors('Press', R), fixed: 'Shoot', look: [1, 2, 1.4] });
      if (!q.bank) p.look = [p.look[0] * 0.6, p.look[1], 0.9];          // 桥上、台上、楼上的人只略微转
    }
    // 候场时：摊子前几排（写实人群那一段）
    if (market) {
      const taken = market.actors.filter((a) => a.fixed).map((a) => [a.root.position.x, a.root.position.z]), mine = [];
      ROWS.forEach((z, ri) => {
        for (let x = ZONE.x0 + 0.6; x < ZONE.x1 - 0.5; x += lerp(0.55, 0.95, R())) {
          if (ri === 3 && R() < 0.45) continue;
          const px = x + (R() - 0.5) * 0.25, pz = z + (R() - 0.5) * 0.3;
          if (TRUNKS.some(([tx, tz]) => Math.hypot(px - tx, pz - tz) < 0.75)) continue;
          if (market.chase.some(([cx, cz, r]) => Math.hypot(px - cx, pz - cz) < r + 0.55)) continue;
          if (taken.some(([tx, tz]) => Math.hypot(px - tx, pz - tz) < 0.6)) continue;
          if (mine.some(([tx, tz]) => Math.abs(px - tx) < 0.52 && Math.hypot(px - tx, pz - tz) < 0.52)) continue;   // 两人中心至少隔 0.52 m（肩宽约 0.45 m）：不挤进彼此身子里
          mine.push([px, pz]);
          mk('mid', px, ri === 0 ? COPING : GROUND, pz, -Math.PI / 2 + (R() - 0.5) * 0.7, pickKind(ri === 0 && R() < 0.22, 0.07), { refl: ri === 0 });
        }
      });
    }
    for (const k of Object.keys(this.kinds)) this._group(k);
    this._press(this.src);
    this._flashes(this.src);
    for (const p of this.people) this._choose(p, 'lobby', true);
  }

  _mat(m0, K, far, merged = false) {
    const key = K.name + '|' + m0.uuid + (far ? '|far' + far : '') + (merged ? '|merged' : ''); if (this.mats[key]) return this.mats[key];
    const m = m0.clone();
    if (merged) { m.vertexColors = true; m.side = THREE.DoubleSide; m.color.set(0xffffff); }
    m.onBeforeCompile = (sh) => {
      sh.uniforms.uCameraRows = { value: new THREE.Vector2(K.rows.Photo?.[0] ?? -1, K.rows.Shoot?.[0] ?? -1) };
      sh.uniforms.uTransitions = K.pose.transitions;
      sh.uniforms.uBones = { value: K.tex }; sh.uniforms.uTime = this.uTime; sh.uniforms.uLook = this.uLook; sh.uniforms.uCheap = this.uCheap;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + (far ? '#define CROWD_FAR\n' : '') + (far > 1 ? '#define CROWD_FLATFACE\n' : '') + SKIN_PARS + (merged ? MERGE_VERT_PARS : ''))
        .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + SKIN_NORMAL)
        .replace('#include <begin_vertex>', SKIN_POS);
      if (merged) {
        sh.vertexShader = sh.vertexShader.replace('#include <color_vertex>', '#include <color_vertex>\n' + MERGE_VERT);
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vCloth;')
          .replace('#include <map_fragment>', MERGE_MAP)
          .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n  roughnessFactor = mix(0.62, 0.87, vCloth);')
          .replace('#include <normal_fragment_maps>', 'vec3 nGeo = normal;\n#include <normal_fragment_maps>\n  normal = normalize(mix(nGeo, normal, vCloth));');
      }
    };
    m.customProgramCacheKey = () => 'crowdskin' + (far ? '-far' + far : '') + (merged ? '-merged' : '');
    if (merged && K.face) {
      const rows = ['Cheer','Clap','Pump','Wave'].map((name) => K.rows[name]?.[0] ?? -1);
      addFace(m, { U: { ...K.face, uJoyRows: { value: new THREE.Vector4(...rows) } }, instanced: true, ownPos: true });
    }
    return (this.mats[key] = m);
  }

  // 一种人一档的几个部件合成一个网格（每档每种人只画一次，不是四次：画的次数比三角形贵）；合不了就返回 null
  _merge(K, node) {
    K.merged ??= new Map(); if (K.merged.has(node)) return K.merged.get(node);
    const prims = []; node.traverse((o) => { if (o.isSkinnedMesh) prims.push(o); });
    const ID = { Tunic: 1, Pants: 2, Accent: 3 }, KEEP = ['position', 'normal', 'uv', 'color', 'skinIndex', 'skinWeight'];
    let out = null;
    try {
      const cloth = prims.find((o) => PART(o.material) === 'Tunic') || prims.find((o) => PART(o.material) === 'Pants');
      const geos = prims.map((o) => {
        const g = new THREE.BufferGeometry();
        for (const k of KEEP) { if (!o.geometry.attributes[k]) throw new Error('缺 ' + k); g.setAttribute(k, o.geometry.attributes[k]); }
        g.setIndex(o.geometry.index);
        g.setAttribute('aPart', new THREE.BufferAttribute(new Float32Array(o.geometry.attributes.position.count).fill(ID[PART(o.material)] || 0), 1));
        return g;
      });
      const g = mergeGeometries(geos, false);
      if (g && cloth) out = { geometry: g, material: cloth.material, skeleton: cloth.skeleton };
    } catch (e) { console.warn('audience: 部件合不成一个网格', K.name, e.message); }
    K.merged.set(node, out); return out;
  }

  // 一种人一组：每档精度（Mid、Lo、Far）一个实例网格（部件合在一起），每帧按离镜头远近把人分到各档；
  // 道具也是实例网格，只放正拿着它的人。tier 'mid' 的人（摊子前那几排）只在候场时画，hd 的人只在比赛时画
  _group(kind) {
    const K = this.kinds[kind];
    const list = this.people.filter((p) => p.kind === kind); if (!list.length || !K.tex) return;
    const n = list.length, q = new THREE.Quaternion(), up = V(0, 1, 0), m4 = new THREE.Matrix4();
    for (const p of list) { p.lev = -1; p.idx = -1; p.mat = m4.compose(V(p.x, p.y + K.lift * p.s, p.z), q.setFromAxisAngle(up, p.face), V(p.s, p.s, p.s)).toArray(new Float32Array(16)); }   // Float32Array：toArray 只见过 Float32Array（传普通数组进去，V8 把 Matrix4.toArray 变成慢的通用版，全场骨骼更新都跟着慢一半）
    const attr = (k = 4) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(n * k), k); a.setUsage(THREE.DynamicDrawUsage); return a; };
    const G = { kind, list, levels: [], props: {}, dirty: true, pdirty: true };
    const have = LEVELS.filter(([name]) => K[name]);
    have.forEach(([name, far, th], li) => {
      const L = { name, th: li === have.length - 1 ? Infinity : th, aA: attr(), aB: attr(), aL: attr(), aC: attr(3), ims: [], who: [], nRefl: 0 };
      const MG = this._merge(K, K[name]);
      const add = (g, mat, part, skeleton) => {
        turnWeights(g, skeleton);
        g.setAttribute('aClipA', L.aA); g.setAttribute('aClipB', L.aB); g.setAttribute('aLook', L.aL);
        const im = new THREE.InstancedMesh(g, mat, n); im.frustumCulled = false; im.receiveShadow = true; im.count = 0;   // 先留着可见：载入时 compileAsync 才会把这档的着色器编好（不然第一次走近时卡一下）
        im.instanceMatrix.setUsage(THREE.DynamicDrawUsage); im.userData.part = part; if (part) im.setColorAt(0, new THREE.Color());
        this.root.add(im); L.ims.push(im);
      };
      if (MG) { const g = shareGeo(MG.geometry); g.setAttribute('aCols', L.aC); add(g, this._mat(MG.material, K, far, true), null, MG.skeleton); }
      else K[name].traverse((o) => { if (o.isSkinnedMesh) add(shareGeo(o.geometry), this._mat(o.material, K, far), PART(o.material), o.skeleton); });
      G.levels.push(L);
    });
    for (const [pn, node] of Object.entries(K.props)) {
      const P = { users: [], ims: [], aA: attr(), aB: attr(), aL: attr() };
      node.traverse((o) => {
        if (!o.isSkinnedMesh) return;
        const g = shareGeo(o.geometry); turnWeights(g, o.skeleton); g.setAttribute('aClipA', P.aA); g.setAttribute('aClipB', P.aB); g.setAttribute('aLook', P.aL);
        const im = new THREE.InstancedMesh(g, this._mat(o.material, K, false), n); im.frustumCulled = false; im.count = 0; im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        im.userData.part = PART(o.material); if (im.userData.part) im.setColorAt(0, new THREE.Color());
        this.root.add(im); P.ims.push(im);
      });
      G.props[pn] = P;
    }
    this.groups[kind] = G;
  }

  // 给一个人挑下一个样子：mode = lobby / count / race / near / result
  _choose(p, mode, now = false) {
    // 换场、船驶近同时发生时，不从半截姿势突然跳回某个片段。
    if (!now && p.B && this.time < p.t0 + FADE) { p.next = p.t0 + FADE; return; }
    const K = this.kinds[p.kind], R = this.rnd;
    const last = p.B?.clip;
    const resting = NEEDS_REST.has(last) || GREETING.has(last);
    let clip = p.fixed || (resting ? 'Idle' : null);
    if (!clip) {
      const menu = MENU[mode], kw = KIND_W[p.kind] || {}, ex = mode === 'race' || mode === 'near' || mode === 'result';
      let tot = 0; const opts = [];
      for (const [c, w0] of Object.entries(menu)) {
        if (!K.rows[c] || (last && last !== 'Idle' && NEEDS_REST.has(c))) continue;
        let w = w0 * (kw[c] ?? 1);
        if (ex && (c === 'Cheer' || c === 'Pump' || c === 'Wave')) w *= 0.4 + 1.2 * p.e;   // 有的人爱喊，有的人只看
        if (p.B && c === p.B.clip) w *= 0.25;                                            // 少挑刚做过的
        opts.push([c, w]); tot += w;
      }
      let r = R() * tot; clip = opts[opts.length - 1][0];
      for (const [c, w] of opts) if ((r -= w) <= 0) { clip = c; break; }
    }
    const t = this.time, [a, b] = HOLD[mode];
    p.mode = mode;
    // 短促的助威只做两三下。计入反应和抬手的时间，留出自然的停顿。
    const hold = GREETING.has(clip) ? [2.6, 4.1] : resting && mode !== 'lobby' ? [2.0, 4.0] : [a, b];
    p.next = t + lerp(hold[0], hold[1], R());
    const ph = R() * 10;
    if (now || !p.B) { p.A = p.B = { clip, ph }; p.t0 = -100; }
    else if (p.B.clip !== clip) { p.A = p.B; p.B = { clip, ph }; p.t0 = t + R() * 0.35; }
    else return;
    const G = this.groups[p.kind]; if (!G) return;
    G.pdirty = true;
    if (p.lev >= 0) { const L = G.levels[p.lev]; this._wr(L.aA, L.aB, L.aL, p.idx, p); L.aA.needsUpdate = L.aB.needsUpdate = true; }
  }

  _wr(A, B, L, i, p) {
    const K = this.kinds[p.kind], ra = K.rows[p.A.clip], rb = K.rows[p.B.clip];
    A.setXYZW(i, ra[0], p.transition ?? ra[1], p.A.ph, p.rate); B.setXYZW(i, rb[0], rb[1], p.B.ph, p.t0); L.setXYZW(i, p.look[0], p.look[1], p.look[2], p.fs);   // w：这个人的脸的种子（faces.js）
  }
  _shown(p) { return p.tier === 'mid' ? this.marketOn : !(p.hd && this.marketOn); }

  // 按离镜头远近分档（近景回差 0.5 m，其余 1.5 m），有人换档才重写这一组的实例数据
  // 视野左右两侧、镜头身后的人不进实例（水面倒影是同一个水平视角，左右照样看不见；上下不剔，倒影会照到画面上沿以外的人）
  _inView(p, F) {
    const m = p.lev >= 0 ? 3 : 2; _pv.set(p.x, p.y + 1, p.z);   // 门槛内外差 1 m，免得在边上来回进出
    return F[0].distanceToPoint(_pv) > -m && F[1].distanceToPoint(_pv) > -m && F[5].distanceToPoint(_pv) > -m;
  }

  _sync(G, cam) {
    const c = cam ? cam.position : null, F = this._fr.planes; let changed = G.dirty; G.dirty = false;
    const nl = G.levels.length;
    for (const p of G.list) {
      let lev = -1;
      if (this._shown(p) && (!c || this._inView(p, F))) {
        lev = nl - 1;
        if (c) {
          const d = Math.hypot(p.x - c.x, p.y + 1 - c.y, p.z - c.z);
          for (let i = 0; i < nl - 1; i++) {
            const band = G.levels[i].name === 'full' ? 0.5 : 1.5;
            if (d < G.levels[i].th + (p.lev >= 0 && p.lev <= i ? band : -band)) { lev = i; break; }
          }
        }
      }
      if (lev !== p.lev) { p.lev = lev; changed = true; }
    }
    // 当前可见的过渡姿势紧排成一张小贴图；身体、道具、倒影引用同一行。
    const K = this.kinds[G.kind], active = [];
    for (const p of G.list) {
      const inFade = p.lev >= 0 && p.A !== p.B && this.time >= p.t0 && this.time < p.t0 + FADE;
      const row = inFade ? -1 - active.length : null;
      if (inFade) active.push(p);
      // 举起前拿出道具，放下后才收起，避免手机在半空中闪现。
      const prop = this.time < p.t0 + FADE * (PROP[p.A.clip] ? .86 : .14) ? PROP[p.A.clip] : PROP[p.B.clip];
      if (p.prop !== prop) { p.prop = prop; G.pdirty = true; }
      if (row === p.transition) continue;
      p.transition = row;
      if (!changed && p.lev >= 0) {
        const L = G.levels[p.lev];
        L.aA.setY(p.idx, row ?? K.rows[p.A.clip][1]);
        L.aA.needsUpdate = true;
        if (p.prop) G.pdirty = true;
      }
    }
    K.pose.reserve(active.length);
    active.forEach((p, i) => {
      const phase = this.time * p.rate;
      K.pose.blend(i, K.rows[p.A.clip], (phase + p.A.ph) * FPS, K.rows[p.B.clip], (phase + p.B.ph) * FPS,
        THREE.MathUtils.smoothstep(this.time, p.t0, p.t0 + FADE));
    });
    if (changed) {
      for (const L of G.levels) L.who.length = 0;
      for (const p of G.list) if (p.lev >= 0) G.levels[p.lev].who.push(p);
      for (const L of G.levels) {
        L.who.sort((a, b) => (b.refl ? 1 : 0) - (a.refl ? 1 : 0));        // 进倒影的人排在前面：画倒影那一遍只画到 nRefl
        L.nRefl = 0;
        L.who.forEach((p, i) => {
          p.idx = i; if (p.refl) L.nRefl++;
          this._wr(L.aA, L.aB, L.aL, i, p);
          L.aC.setXYZ(i, p.col.Tunic.getHex(), p.col.Pants.getHex(), p.col.Accent.getHex());
          for (const im of L.ims) { im.instanceMatrix.array.set(p.mat, i * 16); if (im.userData.part) im.setColorAt(i, p.col[im.userData.part]); }
        });
        L.aA.needsUpdate = L.aB.needsUpdate = L.aL.needsUpdate = L.aC.needsUpdate = true;
        for (const im of L.ims) { im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true; im.count = L.who.length; im.visible = im.count > 0; }
      }
      G.pdirty = true;
    }
    if (G.pdirty) {
      G.pdirty = false;
      for (const [pn, P] of Object.entries(G.props)) {
        P.users = G.list.filter((p) => p.lev >= 0 && p.prop === pn);
        P.users.forEach((p, i) => this._wr(P.aA, P.aB, P.aL, i, p));
        P.aA.needsUpdate = P.aB.needsUpdate = P.aL.needsUpdate = true;
        for (const im of P.ims) {
          im.count = P.users.length; im.visible = im.count > 0;
          P.users.forEach((p, i) => { im.instanceMatrix.array.set(p.mat, i * 16); if (im.userData.part) im.setColorAt(i, p.col[im.userData.part]); });
          im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true;
        }
      }
    }
  }

  // 水面倒影那一遍（把整个场景再画一遍）：看客只画前排、最省的蒙皮、不画道具；记者区的人离镜头近才画
  reflectPass(on) {
    this.uCheap.value = on ? 1 : 0;
    for (const G of Object.values(this.groups)) {
      for (const L of G.levels) { const n = on ? L.nRefl : L.who.length; for (const im of L.ims) { im.count = n; im.visible = n > 0; } }
      for (const P of Object.values(G.props)) for (const im of P.ims) im.visible = !on && im.count > 0;
    }
    for (const H of this.hero) H.root.visible = on ? H.vis && H.near : H.vis;
    if (this.rope) this.rope.visible = !on;
  }

  // 载入时整个显示一下（scene3d 的 _warmup 整场画一遍：着色器连影子那一遍的都编好、几何传上显卡）：各档、道具、记者区、隔离绳、闪光灯。
  // 实例数是 0 也照样编着色器；off 时交回 _sync 按人数重排
  showAll(on) {
    if (on) {
      this._shown0 ??= { hero: this.hero.map((H) => H.root.visible), rope: this.rope?.visible };
      for (const G of Object.values(this.groups)) {
        for (const L of G.levels) for (const im of L.ims) im.visible = true;
        for (const P of Object.values(G.props)) for (const im of P.ims) im.visible = true;
      }
      for (const H of this.hero) H.root.visible = true;
      if (this.rope) this.rope.visible = true;
      if (this.flashes) this.flashes.pts.visible = true;
    } else if (this._shown0) {
      this.hero.forEach((H, i) => { H.root.visible = this._shown0.hero[i]; });
      if (this.rope) this.rope.visible = this._shown0.rope;
      this._shown0 = null;
      for (const G of Object.values(this.groups)) G.dirty = true;
    }
  }

  // ---------- 终点旁记者区 ----------
  _hero(kind, clip, x, z, face, col, extra = {}) {
    const K = this.kinds[kind]; if (!K || !K.clips[clip]) return null;
    const root = cloneSkinned(K.obj), H0 = {};
    const drop = []; root.traverse((o) => { if (/(Mid|Lo|Far|Vfar)(_\d+)?$/.test(o.name) && o !== root) drop.push(o); });
    for (const o of drop) o.parent?.remove(o);
    root.traverse((m) => {
      if (!m.isMesh) return;
      m.frustumCulled = false; m.castShadow = m.receiveShadow = true;
      const part = PART(m.material); if (part) { m.material = m.material.clone(); m.material.color.copy(col[part]); }
      else if (K.face && /HDRest/.test(m.material.name) && !/Prop/.test(m.name + (m.parent?.name || ''))) {   // 脸（faces.js）：皮肤头发那份材质每人一份
        H0.faceMat ??= addFace(m.material.clone(), { U: { ...K.face, uFaceSeed: { value: seedAt(x, z) } } }); m.material = H0.faceMat;
      }
    });
    for (const [pn, node] of Object.entries(K.props)) { const n = find(root, node.name); if (n) n.visible = PROP[clip] === pn; }
    const mixer = new THREE.AnimationMixer(root), act = mixer.clipAction(K.clips[clip]); act.play(); act.time = this.rnd() * K.clips[clip].duration;
    root.position.set(x, (extra.y ?? COPING) + K.lift, z); root.rotation.y = face; this.root.add(root);
    // 脚朝来船与终点之间。转体主要靠胸椎，头、手和长焦镜头一起转。
    const twist = extra.follow === undefined ? [] : turnPose(root, { spine: [.17, 0], chest: [.43, 0], upper_chest: [.4, 0] });
    const H = { root, mixer, face, twist, yaw: 0, ...extra }; this.hero.push(H); return H;
  }
  _press(src) {
    const R = this.rnd, black = new THREE.Color('#1c1d21'), khaki = new THREE.Color('#8a7a5c');
    const cam = (t, j) => ({ Tunic: new THREE.Color(['#1c1d21', '#2f3d55', '#5a5f66'][j % 3]), Pants: j % 2 ? black : khaki, Accent: [khaki, black, new THREE.Color('#3f4a3a')][j % 3] });
    // 摄影师站在岸边石沿上（比步道高 7 cm），对着来的船，跟着船转
    // （岸边石沿顶 1.046 m，步道 0.972 m；x = 140、148、156 各有一根灯杆，站位让开）
    // 终点标竿 x=146.2 前后：赛道加长前整片在 100 附近，挪了 48 米（灯杆每 8 米一根，挪整数倍照样让开；隔离绳 crowd.py 的 PEN_X 一起挪）
    [[143.2, -25.55], [145.9, -25.7], [152.6, -25.5], [154.4, -25.75]].forEach(([x, z], j) =>
      this._hero('Press', 'Shoot', x, z, -Math.PI * .74, cam(0, j), { follow: lerp(-3, 6, R()) }));
    // 出镜记者背对着水、面朝摄像机；扛摄像机的在她对面
    this._hero('Anchor', 'Report', 149.5, -25.75, Math.PI / 2, { Tunic: new THREE.Color('#b02a34'), Pants: new THREE.Color('#1d1f24'), Accent: new THREE.Color('#f4f1ea') }, { mic: new THREE.Color('#1f4fa0') });
    this._hero('Press', 'TVCam', 149.6, -28.1, -Math.PI / 2 + 0.04, cam(0, 1), { y: GROUND });
    for (const H of this.hero) if (H.mic) H.root.traverse((m) => { if (m.isMesh && /HDAccent/.test(m.material.name) && /Prop/.test(m.parent?.name + m.name)) { m.material = m.material.clone(); m.material.color.copy(H.mic); } });
    // 隔离绳：不锈钢立柱和红绳（crowd.py 按世界坐标建好的 PenPosts / PenRopes，原样放进来；立柱投影、绳子不投）
    this.rope = new THREE.Group(); this.root.add(this.rope);
    for (const n of ['PenPosts', 'PenRopes']) {
      const o = find(src, n); if (!o) continue;
      this.rope.attach(o); o.traverse((m) => { if (m.isMesh) { m.castShadow = n === 'PenPosts'; m.receiveShadow = false; } });
    }
  }

  // ---------- 闪光灯 ----------
  _flashes(src) {   // crowd.py 的 Flashes：一串散点（POINTS）带光斑图；位置、颜色网页每帧改
    const pts = find(src, 'Flashes'); if (!pts) return;
    const g = pts.geometry, N = g.attributes.position.count;
    g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(N * 3), 3));
    Object.assign(pts.material, { size: 0.9, sizeAttenuation: true, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
    pts.frustumCulled = false; pts.castShadow = pts.receiveShadow = false; this.root.attach(pts);
    this.flashes = { pts, life: new Float32Array(N), next: 0, k: 0 };
  }
  _flash(pos) {
    const F = this.flashes; if (!F) return; const i = F.k++ % F.life.length;
    F.pts.geometry.attributes.position.setXYZ(i, pos.x, pos.y, pos.z); F.life[i] = 0.11;
  }
  _updFlashes(dt, mode) {
    const F = this.flashes; if (!F) return;
    const P = F.pts.geometry.attributes.position, C = F.pts.geometry.attributes.color;
    for (let i = 0; i < F.life.length; i++) {
      if (F.life[i] <= 0) continue;
      F.life[i] -= dt; const k = Math.max(0, F.life[i] / 0.11); C.setXYZ(i, 2.4 * k, 2.4 * k, 2.6 * k);
      if (F.life[i] <= 0) P.setXYZ(i, 0, -1000, 0);
    }
    if (mode && mode !== 'lobby') {
      const rate = mode === 'count' ? 1.5 : mode === 'result' ? 7 : 4;      // 每秒大约几下
      F.next -= dt;
      while (F.next < 0) {
        F.next += -Math.log(1 - this.rnd() * 0.999) / rate;
        const lead = this.uLook.value.x, R = this.rnd;
        const cand = this.people.filter((p) => p.tier !== 'mid' && p.lev >= 0 && this.time >= p.t0 + FADE && SNAP[p.B?.clip]);
        if (!cand.length) break;
        // 多半在船附近
        let p = cand[Math.floor(R() * cand.length)];
        for (let k = 0; k < 4 && Math.abs(p.x - lead) > 18; k++) p = cand[Math.floor(R() * cand.length)];
        const f = p.face, h = p.B.clip === 'Selfie' ? 1.75 : 1.55;
        this._flash(V(p.x + Math.cos(f) * 0.42, p.y + h * p.s, p.z - Math.sin(f) * 0.42));
      }
    }
    P.needsUpdate = C.needsUpdate = true;
  }

  // phase：lobby / count / race / result；lead：船（领先那条）的 x；marketOn：候场的写实人群在显示
  update(t, dt, st, lead, cam, marketOn) {
    this.time = t; this.uTime.value = t;
    if (marketOn !== this.marketOn) { this.marketOn = marketOn; for (const G of Object.values(this.groups)) G.dirty = true; }
    const ph = st.phase === 'count' || st.phase === 'race' || st.phase === 'result' ? st.phase : 'lobby';
    const L = this.uLook.value;
    // 看哪儿：倒数时看起点，比赛时看领先的船（往前一点），夺标后看终点；候场时各看各的
    const tx = ph === 'count' ? 6 : ph === 'race' ? lead + 2 : ph === 'result' ? Math.max(lead, 136) : L.x;
    L.x = lerp(L.x, tx, 1 - Math.exp(-3 * dt)); L.z = 0;
    L.w = lerp(L.w, ph === 'lobby' ? 0 : ph === 'count' ? 0.55 : 1, 1 - Math.exp(-1.5 * dt));
    if (ph !== this.phase) {
      const was = this.phase; this.phase = ph;
      // 换场面：大家先后反应过来（开划那一下快，别的慢一点）
      const spread = ph === 'race' ? 2 : ph === 'result' ? 2.6 : 4;
      if (was !== null || ph !== 'lobby') {
        for (const p of this.people) p.next = t + this.rnd() * spread;
      }
    }
    // 船划到面前的那一段：提前一点来劲，船过去一会儿再慢慢平下来
    let budget = 80;
    for (const p of this.people) {
      let mode = ph;
      if (ph === 'race' && p.tier !== 'mid') {
        const d = p.x - L.x;
        if (d > -10 && d < 16 && p.onBank) { mode = 'near'; if (p.mode !== 'near' && p.mode !== 'near*') { p.next = Math.min(p.next, t + this.rnd() * 0.9); p.mode = 'near*'; } }
      }
      if (t >= p.next && budget-- > 0) this._choose(p, mode);
    }
    if (cam) { cam.updateMatrixWorld(); this._fr.setFromProjectionMatrix(_fm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); }
    for (const G of Object.values(this.groups)) this._sync(G, cam);
    // 记者区
    for (const H of this.hero) {
      if (H.twist.length) {
        const { x, z } = H.root.position;
        const turn = Math.atan2(z, L.x + H.follow - x) - H.face;
        H.yaw = lerp(H.yaw, ph === 'lobby' ? 0 : clamp(turn, -.68, .68), 1 - Math.exp(-2.5 * dt));
      }
      const d = cam ? cam.position.distanceTo(H.root.position) : 0, vis = d < 55;
      H.vis = vis; H.near = d < 30; H.root.visible = vis; H.skip = (H.skip || 0) + dt;
      if (vis) {
        advancePose(H, H.skip, H.yaw);
        H.skip = 0;
      }
    }
    this._updFlashes(dt, ph);
  }
}
