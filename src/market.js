import { songColors } from './wardrobe.js';
import { soleLift, releaseToes, turnPose, advancePose } from './stance.js';
import { dressStall } from "./stall-fittings.js";
// 候场时远岸的写实人群和小吃摊（models/crowd.glb，Blender blender/crowd.py 生成）。
// 只在候场（lobby）显示、更新；开赛后整个藏起来，不占比赛时的帧率。载入是在主场景好了以后另外慢慢载（不拖开场）。
//   水边几排看客不在这里：audience.js 按镜头距离分四档实例化（GPU 蒙皮、各做各的动作）
//   会动的人：摊主招呼、买东西的、吃糖葫芦的小孩、一家人牵着手逛、并排散步的、给摆姿势的姑娘拍照的、自拍的、追着跑的小孩、前排静候的
//   小吃摊：冰糖葫芦、灌汤包子、胡饼、馄饨、时新果子、香饮子、炙羊肉、吹糖人；蒸笼、汤锅冒热气，炭炉冒烟
// 坐标：three（x 沿赛道，y 向上，z 朝观众这侧）；远岸步道地面 y = 0.972，水边石沿顶 1.046（z -24.9 ~ -26.6）。
import * as THREE from 'three';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { addFace, faceFrame, faceUniforms, eyeWhiteByColor, seedAt } from './faces.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const LOD_D = [7, 18];   // 换精度的距离（按 36° 视角折算），和 scene3d.js 船上的人一样
const nameRe = (n) => new RegExp('^' + n + '(\\.?\\d{3})?(_\\d+)?$');
function find(root, name) { const r = nameRe(name); let out = null; root.traverse((o) => { if (!out && r.test(o.name)) out = o; }); return out; }

// crowd.py 的低精度档在减面前已把头发、衣服分层。小孩近景的完整档也要留一点
// 间距，尤其是跑动时后腰的裤子会透过短衣。只动头发和腰间内层，不改脸和骨架。
function fitChildLayers(body, eyes) {
  if (!body) return;
  const hair = new THREE.Color('#15100d'), c = new THREE.Color(), v = V();
  const center = V(eyes.x - .08 * eyes.w, eyes.y + .026 * eyes.w, eyes.z);
  body.traverse(m => {
    if (!m.isSkinnedMesh || !/HDRest|HDPants/.test(m.material.name)) return;
    const pants = /HDPants/.test(m.material.name);
    const g = m.geometry = m.geometry.clone(), { position, color } = g.attributes;
    for (let i = 0; i < position.count; i++) {
      v.fromBufferAttribute(position, i);
      if (pants) {
        const y = v.y / eyes.y;
        if (y < .48 || y > .65) continue;
        const w = .066 * THREE.MathUtils.smoothstep(y, .48, .52) * (1 - THREE.MathUtils.smoothstep(y, .61, .65));
        v.x = lerp(v.x, .02, w); v.z *= 1 - w;
      } else {
        if (!color || v.y < eyes.y - .07 || (v.x > eyes.x - .02 && v.y < eyes.y + .03)) continue;
        c.fromBufferAttribute(color, i);
        if (Math.abs(c.r - hair.r) + Math.abs(c.g - hair.g) + Math.abs(c.b - hair.b) > .004) continue;
        v.sub(center);
        v.setLength(v.length() + .0025).add(center);
      }
      position.setXYZ(i, v.x, v.y, v.z);
    }
    g.computeBoundingBox(); g.computeBoundingSphere();
  });
}

export const GROUND = 0.972;   // 远岸步道（石板，z -26.5 ~ -33.5）顶面：人站这上面（以前写 0.9，脚陷进石板 7 cm）
export const COPING = 1.046;  // 水边石沿顶面，前排和记者站在这里
const STALL_GROUND = 0.9;      // 步道后面的土地面：摊子、摊主在这上面

// 这一段远岸换成写实的人（原来的简易看客在这一段藏起来）
export const ZONE = { x0: 3, x1: 70, z0: -37, z1: -25.5 };
// 远岸柳树干（在 env.blend 里量的），站人、走路都绕开
export const TRUNKS = [[8.6, -30.6], [18.9, -29.7], [24.2, -29.3], [34.6, -29.3], [46.7, -28.4], [56.2, -30.5], [62.5, -29.6]];
const STALL_X = [7.5, 15, 22.5, 30, 37.5, 45, 52.5, 60], STALL_Z = -35.1;
const STALLS = ['StallHaw', 'StallBun', 'StallFruit', 'StallSkewer', 'StallBing', 'StallDrink', 'StallSugar', 'StallWonton'];   // 馄饨摊前有桌凳，放在散步环路外头
export const ROWS = [-26.35, -27.05, -27.75, -28.5];   // 水边看客几排（看客本身在 audience.js，实例化、会动）
const FACE_WATER = -Math.PI / 2, FACE_SHOPS = Math.PI / 2;   // 人面朝 +x（Blender 里）：转到面朝水面 / 面朝摊子

const PROP = { Photo: 'Phone', Selfie: 'Phone', Pose: 'Fan', FanSelf: 'Fan', Eat: 'Haw', Flag: 'Flag', Shoot: 'Dslr', TVCam: 'TvCam', Report: 'Mic' };

// 一个人身上四个部件（皮肤头发等 / 上衣 / 下裳 / 点缀）合成一个网格，每遍每人只画一次，不是四次（画的次数比三角形贵）。
// 画出来和分开画一样：aPart 标出每个三角形是哪个部件，颜色、布纹贴图（上衣、下裳各用各的）、法线贴图、粗糙度都按部件取；
// 皮肤那一块两面都画（原来就是），布料原来只画正面：背面在片段里丢掉；投影那一遍布料原来只画背面，也照样丢
const BODY_ID = { Rest: 0, Tunic: 1, Pants: 2, Accent: 3 };
const BODY_VS = ['#include <common>', '#include <common>\nattribute float aPart;\nflat varying float vPart;', '#include <begin_vertex>', '#include <begin_vertex>\n\tvPart = aPart;'];
function bodyShader(sh, U) {
  Object.assign(sh.uniforms, U);
  sh.vertexShader = sh.vertexShader.replace(BODY_VS[0], BODY_VS[1]).replace(BODY_VS[2], BODY_VS[3]);
  sh.fragmentShader = sh.fragmentShader
    .replace('#include <common>', '#include <common>\nflat varying float vPart;\nuniform vec3 bTunic;\nuniform vec3 bPants;\nuniform vec3 bAccent;\nuniform vec4 bRough;\nuniform sampler2D bMapP;')
    .replace('vec4 diffuseColor = vec4( diffuse, opacity );', 'if ( vPart > 0.5 && ! gl_FrontFacing ) discard;\n\tvec4 diffuseColor = vec4( vPart < 0.5 ? diffuse : vPart < 1.5 ? bTunic : vPart < 2.5 ? bPants : bAccent, opacity );')
    .replace('#include <map_fragment>', 'if ( vPart > 0.5 && vPart < 2.5 ) diffuseColor *= vPart < 1.5 ? texture2D( map, vMapUv ) : texture2D( bMapP, vMapUv );')
    .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vPart < 0.5 ? bRough.x : vPart < 1.5 ? bRough.y : vPart < 2.5 ? bRough.z : bRough.w;')
    .replace('#include <normal_fragment_maps>', 'if ( vPart > 0.5 && vPart < 2.5 ) {\n#include <normal_fragment_maps>\n\t}');
}
let bodyDepthMat = null;
function bodyDepth() {
  if (bodyDepthMat) return bodyDepthMat;
  const m = (bodyDepthMat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }));
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace(BODY_VS[0], BODY_VS[1]).replace(BODY_VS[2], BODY_VS[3]);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nflat varying float vPart;')
      .replace('#include <clipping_planes_fragment>', 'if ( vPart > 0.5 && gl_FrontFacing ) discard;\n\t#include <clipping_planes_fragment>');
  };
  m.customProgramCacheKey = () => 'marketBodyDepth';
  return m;
}

// 跑道形的环路：中心 (cx, cz)，直道半长 a，两头半圆半径 r；先沿 z = cz + r（靠水一侧）往 +x 走，绕回来沿 z = cz − r 往 −x
class Loop {
  constructor(cx, cz, a, r) { Object.assign(this, { cx, cz, a, r }); this.L = 4 * a + 2 * Math.PI * r; }
  at(s, out, dir) {
    const { cx, cz, a, r } = this; s = ((s % this.L) + this.L) % this.L;
    const arc = Math.PI * r;
    if (s < 2 * a) { out.set(cx - a + s, 0, cz + r); dir.set(1, 0, 0); return; }
    s -= 2 * a;
    if (s < arc) { const th = Math.PI / 2 - s / r; out.set(cx + a + r * Math.cos(th), 0, cz + r * Math.sin(th)); dir.set(Math.sin(th), 0, -Math.cos(th)); return; }
    s -= arc;
    if (s < 2 * a) { out.set(cx + a - s, 0, cz - r); dir.set(-1, 0, 0); return; }
    s -= 2 * a; const th = -Math.PI / 2 - s / r;
    out.set(cx - a + r * Math.cos(th), 0, cz + r * Math.sin(th)); dir.set(Math.sin(th), 0, -Math.cos(th));
  }
}

export class Market {
  // ctx: { scene, smoke（冒热气用的粒子）}
  constructor(gltf, ctx) {
    this.ctx = ctx; this.on = false;
    this.root = new THREE.Group(); this.root.name = 'Market'; this.root.visible = false; ctx.scene.add(this.root);
    let seed = 77; this.rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const src = gltf.scene;
    this.kinds = {};
    for (const k of ['Scholar', 'Worker', 'Lady', 'Boy', 'Girl']) {
      const obj = src.children.find((c) => nameRe(k + 'Rig').test(c.name)); if (!obj) continue;
      obj.position.set(0, 0, 0);
      const clips = {}; for (const a of gltf.animations) if (a.name.startsWith(k + '.')) clips[a.name.slice(k.length + 1)] = a;
      const speeds = {}; for (const kv of String(obj.userData.speeds || '').split(',')) { const [n, v] = kv.split(':'); if (v) speeds[n] = +v; }
      for (const name of Object.keys(speeds)) if (clips[name]) clips[name] = releaseToes(clips[name]);
      this.kinds[k] = { obj, clips, speeds, lift: soleLift(find(obj, k)) };
      const fr = faceFrame(obj, k, eyeWhiteByColor); if (fr) this.kinds[k].face = faceUniforms(k, fr);   // 各人各一张脸（faces.js）
      if (fr && (k === 'Boy' || k === 'Girl')) fitChildLayers(find(obj, k), fr);
      this._mergeBody(this.kinds[k], k);
    }
    this.actors = []; this.emit = []; this.lights = [];
    this._stalls(src);
    this._people();
    // 两盏暖光跟着镜头看的那一段摊子走（灯的数目不变，着色器不用重编）
    for (let i = 0; i < 2; i++) { const l = new THREE.PointLight(0xffa860, 0, 9, 2); l.position.set(STALL_X[i], GROUND + 2.0, STALL_Z + 1.6); this.root.add(l); this.lights.push(l); }
  }

  // 原来的简易看客在这一段藏起来
  hides(x, z) { return x > ZONE.x0 && x < ZONE.x1 && z < ZONE.z1 && z > ZONE.z0; }

  // 每种人做一个身上部件合好的模板（K.mobj），各人从它拷。哪里对不上（部件、骨架、材质和预想的不一样）就不合，照旧分开画
  _mergeBody(K, kind) {
    try {
      const root = cloneSkinned(K.obj), groups = new Map(), prop = new RegExp('^' + kind + 'Prop');
      // 合并后三角形的先后和原来分开画的先后一样（叠在一起一样深的地方，后画的盖住先画的）：原来按材质先后画，
      // 皮肤那份材质大家共用、最早有；这个人换好颜色的三份按 _actor 里头一回碰到的先后做（Far 档不算，道具算）
      const order = ['Rest'], far = (m) => { for (let n = m; n && n !== root; n = n.parent) { const r = /(Mid|Lo|Far|Vfar)(_\d+)?$/.exec(n.name); if (r) return r[1] === 'Far' || r[1] === 'Vfar'; } return false; };
      root.traverse((m) => { const p = m.isMesh && !far(m) && Market.part(m.material.name); if (p && !order.includes(p)) order.push(p); });
      root.traverse((m) => {
        if (!m.isSkinnedMesh) return;
        for (let n = m; n && n !== root; n = n.parent) if (prop.test(n.name)) return;   // 道具不合（只有拿着的时候才显示）
        const part = Market.part(m.material.name) || (/HDRest/.test(m.material.name) ? 'Rest' : null);
        if (!part) throw new Error('不认识的材质 ' + m.material.name);
        const G = groups.get(m.parent) || {}; groups.set(m.parent, G);
        if (G[part]) throw new Error('一档里有两个' + part); G[part] = m;
      });
      let src = null;
      for (const [parent, G] of groups) {
        const parts = order.filter((p) => G[p]), first = G[parts[0]], M = Object.fromEntries(parts.map((p) => [p, G[p].material]));
        if (parts.length !== Object.keys(G).length) throw new Error('部件先后排不出来');
        if (!G.Tunic || !M.Tunic.map || !M.Tunic.normalMap) throw new Error('上衣缺贴图');   // 书生没有下裳（长袍），下裳那一份就用不上
        if (G.Pants && (!M.Pants.map || M.Pants.normalMap?.image !== M.Tunic.normalMap.image || !M.Pants.normalScale.equals(M.Tunic.normalScale) || !M.Pants.map.matrix.equals(M.Tunic.map.matrix))) throw new Error('上衣、下裳的贴图对不上');
        for (const p of parts) {
          const m = M[p], g = G[p];
          if (m.side !== (p === 'Rest' ? THREE.DoubleSide : THREE.FrontSide) || !m.vertexColors || m.transparent || m.alphaTest || m.metalness !== M.Tunic.metalness || m.emissive.getHex() !== 0 || (p !== 'Tunic' && p !== 'Pants' && (m.map || m.normalMap))) throw new Error('材质和预想的不一样 ' + m.name);
          if (g.bindMatrix.equals(first.bindMatrix) === false || !g.matrix.equals(first.matrix) || g.skeleton.bones.length !== first.skeleton.bones.length || g.skeleton.bones.some((b, i) => b !== first.skeleton.bones[i])) throw new Error('部件骨架对不上');
        }
        if (src && parts.some((p) => src[p] && src[p] !== M[p])) throw new Error('各档材质不一样');
        src = { ...src, ...M };
        const geos = parts.map((p) => {
          const a = G[p].geometry, g = new THREE.BufferGeometry();
          for (const k of Object.keys(a.attributes)) g.setAttribute(k, a.attributes[k]);
          g.setIndex(a.index);
          g.setAttribute('aPart', new THREE.BufferAttribute(new Float32Array(a.attributes.position.count).fill(BODY_ID[p]), 1));
          return g;
        });
        const geo = mergeGeometries(geos, false); if (!geo) throw new Error('mergeGeometries 失败');
        const body = new THREE.SkinnedMesh(geo, M.Tunic);
        body.name = parent.name + 'Body'; body.userData.body = true;
        body.position.copy(first.position); body.quaternion.copy(first.quaternion); body.scale.copy(first.scale);
        body.bind(first.skeleton, first.bindMatrix);
        for (const p of parts) parent.remove(G[p]);
        parent.add(body);
      }
      if (!src) return;
      K.mobj = root;
      K.body = { src, rough: new THREE.Vector4(src.Rest?.roughness ?? 1, src.Tunic.roughness, src.Pants?.roughness ?? 1, src.Accent?.roughness ?? 1) };
    } catch (e) { console.warn('market: 身上部件合不成一个网格，照旧分开画', kind, e.message); }
  }
  // 一个人身上那个合起来的网格的材质（三档共用）：三种布色是这个人的
  _bodyMat(K, col, seed, clip) {
    const S = K.body.src, m = S.Tunic.clone();
    m.name = 'HDBody'; m.side = THREE.DoubleSide; m.color.copy(S.Rest ? S.Rest.color : new THREE.Color(1, 1, 1));
    const U = { bTunic: { value: col.Tunic.clone() }, bPants: { value: col.Pants.clone() }, bAccent: { value: col.Accent.clone() }, bRough: { value: K.body.rough }, bMapP: { value: (S.Pants || S.Tunic).map } };
    m.onBeforeCompile = (sh) => bodyShader(sh, U);
    m.customProgramCacheKey = () => 'marketBody';
    if (K.face) addFace(m, { U: { ...K.face, uFaceSeed: { value: seed }, uFaceJoy: { value: clip === 'Cheer' ? 1 : ['Pose', 'Selfie'].includes(clip) ? .6 : 0 } } });   // 这个人的脸（faces.js）
    return m;
  }
  static part(name) { return /HDTunic/.test(name) ? 'Tunic' : /HDPants/.test(name) ? 'Pants' : /HDAccent/.test(name) ? 'Accent' : null; }

  _stalls(src) {
    STALLS.forEach((name, i) => {
      const s = find(src, name); if (!s) return;
      dressStall(s,name);
      this.root.attach(s); s.position.set(STALL_X[i], STALL_GROUND, STALL_Z); s.rotation.set(0, 0, 0); s.updateMatrixWorld(true);
      s.traverse((o) => {
        if (o.isMesh) { o.castShadow = o.receiveShadow = true; }
        if (/^(Steam|Smoke)/.test(o.name)) this.emit.push({ p: o.getWorldPosition(V()), smoke: o.name.startsWith('Smoke'), acc: 0 });
      });
      const v = find(s, 'Vendor'); const vp = v ? v.getWorldPosition(V()) : V(STALL_X[i], GROUND, STALL_Z - 0.2);
      // 摊主：招呼、递东西
      const kind = ['Worker', 'Lady', 'Scholar', 'Worker', 'Lady', 'Worker', 'Lady', 'Scholar'][i];
      this._actor(kind, 'Serve', { x: vp.x, y: STALL_GROUND, z: vp.z, face: FACE_WATER });
      // 摊前买东西的（馄饨摊前是桌凳，人站在旁边）
      const cz = STALL_Z + (name === 'StallWonton' ? 2.9 : 1.65), n = 1 + Math.floor(this.rnd() * 2.2);
      for (let j = 0; j < n; j++) {
        const kid = this.rnd() < 0.3, kind2 = kid ? (this.rnd() < 0.5 ? 'Boy' : 'Girl') : ['Scholar', 'Worker', 'Lady', 'Lady'][Math.floor(this.rnd() * 4)];
        const clip = kid ? (name === 'StallHaw' || name === 'StallSugar' ? 'Eat' : 'Idle') : (name === 'StallHaw' && this.rnd() < 0.6 ? 'Eat' : 'Idle');
        this._actor(kind2, clip, { x: STALL_X[i] + (j - (n - 1) / 2) * 0.75 + (this.rnd() - 0.5) * 0.3, z: cz + (this.rnd() - 0.5) * 0.3, face: FACE_SHOPS + (this.rnd() - 0.5) * 0.6 });
      }
    });
    this._mergeStalls();
  }
  // 八个摊子不动：同一种材质的零件合成一个网格（木头、布篷、灯笼……每种材质每遍只画一次）。
  // 每个摊子十几个零件、差不多一个零件一种材质，原来每遍要画 100 来次，合起来 30 几次；材质原样不动，画出来一样
  _mergeStalls() {
    const groups = new Map(), parts = [];
    this.root.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(this.root.matrixWorld).invert();
    for (const name of STALLS) {
      const s = this.root.getObjectByName(name); if (!s) continue;
      s.traverse((o) => {
        if (!o.isMesh || o.isSkinnedMesh || Array.isArray(o.material)) return;
        const g = o.geometry, sig = Object.keys(g.attributes).sort().join(',') + (g.index ? '|i' : '');
        const k = o.material.uuid + '|' + sig;
        if (!groups.has(k)) groups.set(k, { material: o.material, geos: [] });
        groups.get(k).geos.push(g.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld)));
        parts.push(o);
      });
    }
    const merged = [...groups.values()].map(({ material, geos }) => ({ material, geos, g: geos.length > 1 ? mergeGeometries(geos, false) : geos[0] }));
    for (const M of merged) if (M.g !== M.geos[0]) for (const x of M.geos) x.dispose();
    if (merged.some((M) => !M.g)) {   // 合不了就整个不动：零件照旧一个一个画
      console.warn('market: 摊子零件合不成网格', merged.filter((M) => !M.g).map((M) => M.material.name).join(' '));
      for (const M of merged) M.g?.dispose(); return;
    }
    for (const { material, g } of merged) {
      const m = new THREE.Mesh(g, material); m.name = 'Stalls_' + material.name; m.castShadow = m.receiveShadow = true;
      this.root.add(m);
    }
    for (const o of parts) o.parent.remove(o);
  }

  // 一个会动的人：kind 哪种人，clip 动作；o 里给 x/z/face（站着不动的）或 path/s/off（沿环路走）
  _actor(kind, clip, o = {}) {
    const K = this.kinds[kind]; if (!K || !K.clips[clip]) return null;
    const root = cloneSkinned(K.mobj || K.obj), col = o.col || songColors(kind, this.rnd);
    // 三档精度（crowd.py 里同一副骨架上的 完整 / Mid / Lo）：离镜头远的用省的，阴影、倒影那一遍都用 Lo；Far 档（远岸实例化看客用）不要
    const level = (m) => { for (let n = m; n && n !== root; n = n.parent) { const r = /(Mid|Lo|Far|Vfar)(_\d+)?$/.exec(n.name); if (r) return { Mid: 1, Lo: 2, Far: 3, Vfar: 3 }[r[1]]; } return 0; };
    const lods = [[], [], []], drop = [], mats = {}; let skel = null, body = null;
    root.traverse((m) => {
      if (!m.isMesh) return;
      const l = level(m); if (l === 3) { drop.push(m); return; }
      m.frustumCulled = false; m.castShadow = m.receiveShadow = true;
      const part = Market.part(m.material.name);   // 各档共用这个人换好颜色的那份材质
      if (m.userData.body) { m.material = body ??= this._bodyMat(K, col, seedAt(this.actors.length * 3.17 + 0.5, kind.length * 1.3 + 0.2), clip); m.customDepthMaterial = bodyDepth(); }
      else if (part) m.material = mats[m.material.name] ??= Object.assign(m.material.clone(), { color: col[part].clone() });
      if (m.isSkinnedMesh) {   // 各档、各部件、道具共用一副骨架：每遍只算一次骨骼矩阵、只传一张骨骼贴图
        if (!skel) skel = m.skeleton;
        else if (m.skeleton.bones.length === skel.bones.length && m.skeleton.bones.every((b, i) => b === skel.bones[i])) m.bind(skel, m.bindMatrix);
      }
      if (!new RegExp('^' + kind + 'Prop').test(m.name) && !new RegExp('^' + kind + 'Prop').test(m.parent?.name || '')) lods[l].push(m);
    });
    for (const m of drop) m.parent?.remove(m);
    root.traverse((o) => { const m = new RegExp('^' + kind + 'Prop([A-Za-z]+)').exec(o.name); if (m) o.visible = PROP[clip] === m[1]; });
    const mixer = new THREE.AnimationMixer(root), act = mixer.clipAction(K.clips[clip]);
    act.play(); act.time = this.rnd() * K.clips[clip].duration;
    // 固定站位错开呼吸、转头和招呼的节奏。沿路行走的人仍按实际步幅计时。
    if (!o.path) act.timeScale = lerp(.78, 1., seedAt(o.x, o.z));
    this.root.add(root);
    const A = { root, mixer, act, kind, clip, nat: K.speeds[clip] || 0, col, last: null, lods, lod: 2, ...o };
    if (clip === 'Run' && o.path) {
      // 追跑的环路都是逆时针圆。按向心加速度略朝内倾，颈部回正一部分，提前看向弯道。
      A.lean = Math.atan(o.sp * o.sp / (9.81 * o.path.r)) * .55;
      A.yaw = Math.min(.32, .18 * o.sp / o.path.r);
      A.twist = turnPose(root, { spine: [0, .55], chest: [.16, .45], neck: [.5, -.5], head: [.34, 0] });
    }
    this._lod(A, 2);
    const ground = o.path ? GROUND : o.z >= -26.6 ? COPING : o.z < -33.5 ? STALL_GROUND : GROUND;
    root.position.y = (o.y ?? ground) + K.lift;
    if (!o.path) { root.position.x = o.x; root.position.z = o.z; root.rotation.y = o.face ?? 0; }
    this.actors.push(A); return A;
  }

  _people() {
    const R = this.rnd;
    // 步道环路两端避开绕树跑的孩子，回程给摊前顾客留出空隙。
    // 牵手时小孩在大人左边 55 cm、稍后 12 cm，让向前伸的手指够到大人的手，避免两只手腕重叠。
    // 一组（一家、两口子、一个人）一个「车位」：沿环路排开（间隔一样），各走各的步速；追上前面那组就跟在后面放慢（不超、不穿过去）
    const walk = (this.walk = new Loop(32, -31.6, 20.48, 1.115)), groups = [
      ['fam', 'Scholar', 'Boy'], ['one', 'Worker'], ['fam', 'Lady', 'Girl'], ['two', 'Scholar', 'Lady'], ['fam', 'Worker', 'Girl'], ['one', 'Scholar'],
      ['two', 'Worker', 'Lady'], ['fam', 'Lady', 'Boy'], ['one', 'Lady'], ['two', 'Lady', 'Lady'], ['fam', 'Scholar', 'Girl'], ['one', 'Worker'],
    ];
    this.units = groups.map(([g, a, b], i) => {
      const sp = g === 'fam' ? Math.min(this.kinds[a].speeds.HoldL || 0.85, this.kinds[b].speeds.HoldR || 0.9) * 0.95
        : g === 'two' ? Math.min(this.kinds[a].speeds.Walk, this.kinds[b].speeds.Walk) * 0.95 : this.kinds[a].speeds.Walk * 0.95;
      const U = { s: (i + 0.06 * ((i * 7) % 5)) * walk.L / groups.length, v: sp, v0: sp };   // 不用 R()：后面看客、追跑小孩的随机站位照旧
      if (g === 'fam') { this._actor(a, 'HoldL', { path: walk, unit: U, ds: 0, off: 0 }); this._actor(b, 'HoldR', { path: walk, unit: U, ds: 0, off: .55, trail: .12 }); }
      else if (g === 'two') { this._actor(a, 'Walk', { path: walk, unit: U, ds: 0, off: 0 }); this._actor(b, 'Walk', { path: walk, unit: U, ds: 0.15, off: 0.62 }); }
      else this._actor(a, 'Walk', { path: walk, unit: U, ds: 0, off: 0 });
      return U;
    });
    // 追着跑的小孩：绕着柳树转圈追（这几棵树边上不站看客）
    this.chase = [[8.6, -30.6, 1.05, ['Boy']], [56.2, -30.5, 1.05, ['Girl', 'Boy']], [62.5, -29.6, 1.15, ['Boy', 'Girl', 'Boy']]];
    for (const [cx, cz, r, ks] of this.chase) {
      const loop = new Loop(cx, cz, 0, r);
      ks.forEach((k, i) => this._actor(k, 'Run', { path: loop, s: -i * loop.L / ks.length + R(), sp: this.kinds[k].speeds.Run * 0.84, off: 0 }));
    }
    // 拍照：姑娘拿团扇摆姿势，站在两个摊子中间（背后是摊子的灯笼）；郎君在她前面举手机给她拍
    for (const x of [18.75, 41.25]) {
      this._actor('Lady', 'Pose', { x, z: -35.25, face: FACE_WATER + 0.25, fixed: true });
      this._actor(x > 30 ? 'Worker' : 'Scholar', 'Photo', { x: x + 0.45, z: -33.58, face: FACE_SHOPS + 0.26, fixed: true });
    }
    // 自拍：姑娘右手举高手机，旁边的人凑过来（在看客后头）
    for (const x of [12.2, 49.4]) {
      this._actor('Lady', 'Selfie', { x, z: -29.55, face: FACE_WATER + 0.15, fixed: true });
      this._actor(x < 30 ? 'Worker' : 'Lady', 'Idle', { x: x - 0.47, z: -29.1, face: FACE_WATER + 0.5, fixed: true });
    }
    // 前排静候的（会动）
    for (let i = 0; i < 9; i++) {
      const x = lerp(6, 66, (i + R() * 0.6) / 9), kid = R() < 0.3;
      if (TRUNKS.some(([tx, tz]) => Math.hypot(x - tx, ROWS[0] - tz) < 0.8)) continue;
      const kind = kid ? (R() < 0.5 ? 'Boy' : 'Girl') : ['Scholar', 'Worker', 'Lady'][Math.floor(R() * 3)];
      this._actor(kind, kid || i % 3 === 0 ? 'Idle' : 'Clasp', { x, z: ROWS[0] - 0.05, face: FACE_WATER + (R() - 0.5) * 0.4, fixed: true });
    }
  }

  // 跟着走：前面那组（环路上 s 比自己大的最近一组）离得近了就放慢，跟它同速；车距 = 1.6 m + 1.4 秒的路
  _follow(dt) {
    const U = this.units, L = this.walk?.L; if (!U?.length || !(dt > 0)) return;
    const o = U.map((u) => [((u.s % L) + L) % L, u]).sort((a, b) => a[0] - b[0]);
    o.forEach(([sm, u], i) => {
      const [sl] = o[(i + 1) % o.length], gap = o.length > 1 ? ((sl - sm) + L) % L || L : L;
      const vt = Math.min(u.v0, Math.max(0, (gap - 1.6) / 1.4));
      u.v += clamp(vt - u.v, -1.5 * dt, 0.6 * dt);
    });
    for (const u of U) u.s += u.v * dt;
  }

  _lod(A, l) { A.lods.forEach((L, i) => { for (const m of L) m.visible = i === l; }); }
  // 阴影、倒影那一遍：都换成 Lo，画完换回来（scene3d 的 _lodSwap 调）
  lodSwap(on) { if (this.on) for (const A of this.actors) if (A.lod !== 2 && A.root.visible) this._lod(A, on ? 2 : A.lod); }
  // 载入时各档都显示一下（先传上显卡、编好着色器）
  showAll(on) { for (const A of this.actors) A.lods.forEach((L, i) => { for (const m of L) m.visible = on || i === A.lod; }); }

  // on：候场时才显示；look：镜头看的地方（两盏暖光挪到那附近的摊子上）；cam：镜头（画面外、太远的人不画也不算动作）
  update(t, dt, on, look, cam) {
    if (on !== this.on) { this.on = on; this.root.visible = on; }
    if (!on) return;
    const p = V(), d = V(), left = V(), sph = this._sph ??= new THREE.Sphere(V(), 1.3), fr = this._fr ??= new THREE.Frustum();
    if (cam) fr.setFromProjectionMatrix((this._pm ??= new THREE.Matrix4()).multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    const kf = cam ? Math.tan((cam.fov * Math.PI) / 360) / Math.tan((18 * Math.PI) / 180) : 1;
    this._follow(dt);
    for (const A of this.actors) {
      let elapsed = dt;
      if (A.path) {
        if (A.unit) A.s = A.unit.s + A.ds; else A.s += A.sp * dt;
        A.path.at(A.s, p, d);
        left.set(d.z, 0, -d.x); p.addScaledVector(left, A.off);
        if (A.trail) p.addScaledVector(d, -A.trail); // 用大人的朝向，转弯时也保持两手的相对位置
        A.root.position.x = p.x; A.root.position.z = p.z; A.root.rotation.y = Math.atan2(-d.z, d.x);
        // 积累实际走过的距离，包括画面外减速、转弯时内圈走的短路程。
        if (A.last && A.nat && dt > 0) elapsed = Math.hypot(p.x - A.last.x, p.z - A.last.z) / A.nat;
        A.last = A.last || V(); A.last.copy(p);
      }
      const dc = cam ? cam.position.distanceTo(A.root.position) : 0;
      const show = !cam || (dc < 50 && fr.intersectsSphere(sph.set(sph.center.copy(A.root.position).setY(GROUND + 0.9), 1.3)));
      A.root.visible = show;
      if (show && cam) {   // 换精度：和船上的人一样按视角折算的距离，两档之间留 0.4 m 回差
        const d = dc * kf; let l = A.lod;
        while (l > 0 && d < LOD_D[l - 1] - 0.4) l--;
        while (l < 2 && d > LOD_D[l] + 0.4) l++;
        if (l !== A.lod) { A.lod = l; this._lod(A, l); }
      }
      A.skip = (A.skip || 0) + elapsed;
      if (show) {
        if (A.twist) advancePose(A, A.skip, A.yaw, A.lean);
        else A.mixer.update(A.skip);
        A.skip = 0;
      }
    }
    // 冒热气 / 冒烟
    const sm = this.ctx.smoke;
    if (sm) for (const E of this.emit) {
      E.acc += dt * (E.smoke ? 7 : 5);
      while (E.acc > 1) {
        E.acc -= 1;
        const j = V((Math.random() - 0.5) * 0.25, 0, (Math.random() - 0.5) * 0.2);
        if (E.smoke) sm.spawn(E.p.clone().add(j), V((Math.random() - 0.5) * 0.15, 0.45 + Math.random() * 0.3, (Math.random() - 0.5) * 0.15), 2.4, 0.16, new THREE.Color(0.42, 0.4, 0.4), 0.2, -0.02, 0.5, 1.6);
        else sm.spawn(E.p.clone().add(j), V((Math.random() - 0.5) * 0.1, 0.35 + Math.random() * 0.2, (Math.random() - 0.5) * 0.1), 1.8, 0.12, new THREE.Color(0.9, 0.9, 0.92), 0.16, -0.03, 0.6, 2.0);
      }
    }
    if (look) {   // 离镜头看的地方最近的两个摊子打暖光
      const near = STALL_X.map((x, i) => [Math.abs(x - look.x), i]).sort((a, b) => a[0] - b[0]);
      const k = look.z < -18 ? 1 : 0;
      this.lights.forEach((l, i) => { l.position.set(STALL_X[near[i][1]], GROUND + 2.0, STALL_Z + 1.6); l.intensity = k * 14; });
    }
  }
}
