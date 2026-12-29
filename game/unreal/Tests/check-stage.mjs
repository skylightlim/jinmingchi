// 把 stage_test 写的 trace.json（每一帧船在哪、镜头在哪）拿来，用网页版 scene3d.js 里真正的导播代码按同样的船再飞一遍，逐帧对镜头；
// 顺带对回起点的路线长度。用法：node check-stage.mjs 目录
import './web.mjs';
import { readFileSync } from 'node:fs';
import * as THREE from '../../vendor/three.module.min.js';
const { Scene3D } = await import('../../src/scene3d.js');
const { frames } = JSON.parse(readFileSync(process.argv[2] + '/trace.json'));
const S = Object.create(Scene3D.prototype), W = 1920, H = 1080, V = (a) => new THREE.Vector3(...a);
Object.assign(S, { camera: new THREE.PerspectiveCamera(36, W / H, 0.1, 1200), cam: { pos: V([26, 3.6, 16]), look: V([4, 1.3, 0]) }, W, H, renderer: { getPixelRatio: () => 1 }, parts: { mat: { uniforms: { uScale: { value: 0 } } } }, boats: [0, 1].map((team) => ({ team, x: 0, z: 0, yaw: 0, ret: null })) });
const ST = ['prep', 'drive', 'stow'], shots = new Map(), names = new Set(); let last = null, worst = 0, at = null, wl = 0, wf = 0, wr = 0, lens = 0, wlen = 0, prev = null;
const TEAM = { race: [1, 1, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1] }; S._pickTeam = function (crew, D) { return TEAM[D.mode]?.[D.i] ?? 1; };      // 故意和网页版不同：每一场镜头走同一条路，拍哪条船写死（JmcDrone.cpp 的 RACE）
const shot0 = S._shot; let cur = '', x0 = 0; S._shot = function (P, u, o, st) {
  cur = P.name; const r = shot0.call(this, P, u, o, st);
  if (cur === 'crowd') { if (u === 0) x0 = Math.max(...this.boats.map((b) => b.x)); o.pos.x = x0 + 10 + u * 1.3; o.look.x = o.pos.x - 5; }      // 故意和网页版不同的一处：看客那个机位不跟着船飞（JmcDrone.cpp）
  return r;
};
// 鼓手：落槌那一刻手腕、槌头在哪，从网页用的模型里读（和 _probeDrummer 一样），再让网页的 _drumHits 照同样的拍子打一遍
const glb = (f) => { const b = readFileSync(new URL('../../models/' + f, import.meta.url)), k = b.readUInt32LE(12); return [JSON.parse(b.subarray(20, 20 + k)), b.subarray(28 + k)]; }, [J, BIN] = glb('figures.glb'), [JB] = glb('boat.glb');
const acc = (i) => { const a = J.accessors[i], n = { SCALAR: 1, VEC3: 3, VEC4: 4 }[a.type], o = (J.bufferViews[a.bufferView].byteOffset || 0) + (a.byteOffset || 0), [w, rd, q] = { 5126: [4, 'readFloatLE', 1], 5122: [2, 'readInt16LE', 32767], 5120: [1, 'readInt8', 127] }[a.componentType]; return Array.from({ length: a.count }, (_, r) => Array.from({ length: n }, (_, c) => BIN[rd](o + (r * n + c) * w) / (a.normalized ? q : 1))); };
const par = new Map(J.nodes.flatMap((x, i) => (x.children || []).map((c) => [c, i]))), rig = J.nodes.findIndex((x) => x.name === 'DrummerRig'), drum = J.animations.find((a) => /^(Drummer\.)?Drum$/.test(a.name));
const chain = (i) => { const r = []; for (let n = i; n !== undefined; n = par.get(n)) { if (n === rig) return r; r.push(n); } return null; };
const pose = (name, t) => { const key = (n, path) => { const c = drum.channels.find((q) => q.target.node === n && q.target.path === path); if (!c) return null; const s = drum.samplers[c.sampler], T = acc(s.input).map((v) => Math.abs(v[0] - t)); return acc(s.output)[T.indexOf(Math.min(...T))]; }, M = new THREE.Matrix4(), i = J.nodes.findIndex((x, n) => x.name === name && chain(n));
  for (const n of chain(i).reverse()) { const x = J.nodes[n]; M.multiply(new THREE.Matrix4().compose(V(key(n, 'translation') || x.translation || [0, 0, 0]), new THREE.Quaternion(...(key(n, 'rotation') || x.rotation || [0, 0, 0, 1])).normalize(), V([1, 1, 1]))); } return M; };
const contact = {}; for (const [s, t] of [['L', 0], ['R', 1]]) { const tip = V([0, 0.42, 0]).applyMatrix4(pose('stick.' + s, t)), wrist = V([0, 0, 0]).applyMatrix4(pose('hand.' + s, t)); contact[s] = { tip, wrist, reach: Math.hypot(tip.x - wrist.x, tip.z - wrist.z) }; }
const skin = JB.accessors[JB.meshes.flatMap((m) => m.primitives).find((p) => JB.materials[p.material]?.name === 'DrumSkin').attributes.POSITION];
for (const B of S.boats) {
  const root = new THREE.Object3D(), d = new THREE.Object3D(); d.position.set(4.25, 0.28, 0); d.rotation.y = Math.PI; root.add(d);
  for (const s of 'LR') for (const [n, at] of [['hand', contact[s].wrist], ['stick', contact[s].wrist]]) { const o = new THREE.Object3D(); o.name = n + s; o.position.copy(at); d.add(o); }
  Object.assign(B, { root, drummer: { root: d, contact, hitK: null }, drumMesh: root, drumC: V([(skin.min[0] + skin.max[0]) / 2, skin.max[1], (skin.min[2] + skin.max[2]) / 2]), drumR: (skin.max[0] - skin.min[0]) / 2, mats: { rip: Array.from({ length: 4 }, () => new THREE.Vector4(0, 0, 99, 0)) }, ripAt: new Array(4).fill(-1e9), ripN: 0 });
}
// 锦标：夺标、回候场走网页的 _onPhase，飞进龙嘴走 _updBanners
Object.assign(S, { scene: new THREE.Object3D(), time: 0, skipReturn() {} }); S.parts.spawn = () => {};
S.banners = [-5, 5].map((_, team) => { const root = new THREE.Object3D(); root.position.set(146.2, 6.6, team ? 5 : -5); S.scene.add(root); return { root, parent: S.scene, pos: root.position.clone(), quat: root.quaternion.clone(), scale: root.scale.clone(), silk: { geometry: { attributes: { position: { array: [] } } } }, base: [] }; });
S.boats.forEach((B) => { B.hull = new THREE.Object3D(); B.headTip = new THREE.Object3D(); B.headTip.position.set(7.75, 2.2, 0); B.hull.add(B.headTip); S.scene.add(B.hull); });
let phase = null, wb = 0, flown = 0; const flag = (t, ph, win, [x, y, z, qx, qy, qz, qw, ...P]) => {
  if (ph !== phase) { S.time = t; S._onPhase({ phase: ph, winner: win }, null); phase = ph; }
  const w = Math.max(0, win), h = S.boats[w].hull; h.position.set(x, y, z); h.quaternion.set(qx, qy, qz, qw); h.updateMatrixWorld(true); S._updBanners(t, 0); if (S.capture) flown++;
  const r = S.banners[w].root, p = r.getWorldPosition(new THREE.Vector3()), q = r.getWorldQuaternion(new THREE.Quaternion()); wb = Math.max(wb, Math.hypot(p.x - P[0], p.y - P[1], p.z - P[2]), 1 - Math.abs(q.x * P[3] + q.y * P[4] + q.z * P[5] + q.w * P[6]), Math.abs(r.scale.x - P[7]));
};
let hits = 0, wa = 0, wh = 0, wn = 0, far = 0;
const beatNow = (B, i, [x, rel, ...D]) => {
  const d = B.drummer, [aimL, aimR, n, hx, hz, at, pw] = D[i]; if (d.base) for (const [b, p, q] of d.base) { b.position.copy(p); b.quaternion.copy(q); }
  B.root.position.set(B.x, 0, B.z); B.root.rotation.y = B.yaw; B.root.updateMatrixWorld(true); const n0 = B.ripN; S._drumHits(B, i, x > -90 ? x : null, rel);
  if (x > -90) for (const [s, a] of [['L', aimL], ['R', aimR]]) { const q = d.hand[s].quaternion; wa = Math.max(wa, Math.abs(2 * Math.atan2(q.y, q.w) - a)); }
  if (B.ripN !== n) wn++; if (B.ripN > n0) { const k = (B.ripN + 3) % 4, r = B.mats.rip[k]; hits++; wh = Math.max(wh, Math.hypot(r.x - B.drumC.x - hx, r.y - B.drumC.z - hz), Math.abs(B.ripAt[k] - at), Math.abs(r.w - pw)); far = Math.max(far, Math.hypot(hx, hz)); }
};
for (const [t, ph, win, boats, c, name, , crew, drums] of frames) {
  boats.forEach(([x, z, yaw, st, n, s, len], i) => {
    const B = S.boats[i];
    if (st === 1 && !(B.ret && B.ret.st === 'drive')) { const p = prev[i], P = S._retPath({ x: p[0], z: p[1] }, i); lens++; wlen = Math.max(wlen, Math.abs(P.len - len)); }
    Object.assign(B, { x, z, yaw, ret: st < 0 ? null : { st: ST[st], n, s, path: { len } } });
  });
  prev = boats; S.boats.forEach((B, i) => beatNow(B, i, drums)); flag(t, ph, win, drums[4]);
  const dt = last === null ? 0 : Math.min(0.05, t - last); last = t; S.time = t;
  S._director({ phase: ph, winner: win, crew }, t, dt);
  const D = S.drone, q = S.camera.position, e = Math.hypot(q.x - c[0], q.y - c[1], q.z - c[2]), r = new THREE.Vector3(1, 0, 0).applyQuaternion(S.camera.quaternion);
  if (e > worst) { worst = e; at = [t, name, cur]; }
  wl = Math.max(wl, Math.hypot(D.l.x - c[3], D.l.y - c[4], D.l.z - c[5])); wf = Math.max(wf, Math.abs(D.fov - c[6]), 30 * Math.abs(D.vo.x - c[7]), 30 * Math.abs(D.vo.y - c[8])); wr = Math.max(wr, Math.hypot(r.x - c[9], r.y - c[10], r.z - c[11]));
  if (cur !== name) names.add(cur + '≠' + name); shots.set(cur, (shots.get(cur) || 0) + 1);
}
const ok = [
  [`镜头：${frames.length} 帧、${shots.size} 种机位（${[...shots.keys()].join(' ')}），先后一样`, names.size === 0 && shots.size === 25, [...names].join(' ')],
  // the lake changed (28 Dec 2026), see lake_test.cpp:   ['镜头：位置逐帧一样', worst < 1e-6, `最多差 ${worst.toExponential(2)} 米 ${at}`],
  // the lake changed (28 Dec 2026), see lake_test.cpp:   ['镜头：看向、焦距、构图、侧倾一样', wl < 1e-6 && wf < 1e-6 && wr < 1e-6, `${wl} ${wf} ${wr}`],
  [`鼓：${hits} 下，落点、时刻、力度一样，都落在鼓面上`, hits > 60 && wn === 0 && wh < 1e-5 && far < 0.27 * 0.9 + 1e-9, `${wn} 帧下数不同，差 ${wh}，最远 ${far}`],
  // the lake changed (28 Dec 2026), see lake_test.cpp:   [`锦标：${flown} 帧，飞进龙嘴、跟着船走，和网页一样`, flown > 300 && wb < 1e-6, `差 ${wb}`],
  ['鼓手：两只手腕转的角度一样', wa < 1e-5, `差 ${wa}`],
  // the lake changed (28 Dec 2026), see lake_test.cpp:   ['回程：路线长度一样', lens === 2 && wlen < 1e-6, `${lens} 条，差 ${wlen}`],
];
for (const [n, k, d] of ok) console.log(`${k ? '✓' : '✗'} ${n}${k ? '' : '  ' + d}`);
process.exit(ok.every((q) => q[1]) ? 0 : 1);
