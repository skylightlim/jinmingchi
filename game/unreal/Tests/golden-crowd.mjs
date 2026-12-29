// 岸上的人：跑网页版 scene3d.js（_places）、market.js、audience.js 里真正的代码，记下每个人的站位、衣色和整场的动作，给 core_test.cpp 逐人对。
// 模型、着色器那些部分换成空壳（只留下抽随机数的先后）。用法：node golden-crowd.mjs 输出目录
import './web.mjs';
import { readFileSync, writeFileSync } from 'node:fs';
import * as THREE from '../../vendor/three.module.min.js';
const { Scene3D } = await import('../../src/scene3d.js');
const { Audience, KINDS, colors } = await import('../../src/audience.js');
const { Market } = await import('../../src/market.js');
const { songColors } = await import('../../src/wardrobe.js');
const out = process.argv[2], venue = JSON.parse(readFileSync(new URL('../Content/Data/venue.json', import.meta.url)));

// 每种人有哪些动作、多长、走多快：直接读 crowd.glb
const b = readFileSync(new URL('../../models/crowd.glb', import.meta.url)), j = JSON.parse(b.toString('utf8', 20, 20 + b.readUInt32LE(12)));
const kinds = {};
for (const k of KINDS) {
  const clips = {}; for (const a of j.animations) if (a.name.startsWith(k + '.')) clips[a.name.slice(k.length + 1)] = { duration: Math.round(Math.max(...a.samplers.map((s) => j.accessors[s.input].max[0])) * 24) / 24 };
  const speeds = {}; for (const kv of String(j.nodes.find((q) => q.name === k + 'Rig').extras?.speeds || '').split(',')) { const [n, v] = kv.split(':'); if (v) speeds[n] = +v; }
  kinds[k] = { name: k, clips, speeds, lift: 0 };
}

// 站位
const root = new THREE.Group(), trunks = new THREE.Object3D(); trunks.name = 'TrunkPts';
trunks.geometry = { attributes: { position: { count: venue.trunks.length, getX: (i) => venue.trunks[i][0], getY: (i) => venue.trunks[i][1], getZ: (i) => venue.trunks[i][2] } }, dispose() {} }; root.add(trunks);
venue.balconies.forEach((p, i) => { const o = new THREE.Object3D(); o.name = 'CrowdSpot' + String(i).padStart(3, '0'); o.position.set(...p); root.add(o); });
const S = Object.create(Scene3D.prototype); S._places(root);

// 小吃摊、散步的
let ms = 77; const M = Object.create(Market.prototype);
Object.assign(M, { ctx: {}, on: false, root: new THREE.Group(), rnd: () => ((ms = (ms * 16807) % 2147483647) / 2147483647), kinds, actors: [], emit: [], lights: [] });
const glb = new THREE.Group();   // 摊子的节点和 Vendor、冒热气的位置照 crowd.glb 摆，零件不要
{
  const mk = (i, par) => { const n = j.nodes[i]; if (/Mesh$/.test(n.name)) return; const o = new THREE.Group(); o.name = n.name; if (n.translation) o.position.set(...n.translation); par.add(o); for (const c of n.children || []) mk(c, o); };
  for (const i of j.scenes[0].nodes) if (/^Stall/.test(j.nodes[i].name)) mk(i, glb);
}
const hash = (x, z) => { const s = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453; return s - Math.floor(s); };
M._actor = function (kind, clip, o = {}) {
  const K = this.kinds[kind]; if (!K || !K.clips[clip]) throw new Error(kind + ' 没有 ' + clip);
  const col = o.col || songColors(kind, this.rnd), start = this.rnd() * K.clips[clip].duration, A = { root: new THREE.Object3D(), kind, clip, nat: K.speeds[clip] || 0, col, last: null, lods: [[], [], []], lod: 2, clock: start, ...o };
  const ts = o.path ? 1 : 0.78 + (1 - 0.78) * hash(o.x, o.z);
  A.mixer = { update: (d) => { A.clock += d * ts; } };
  const g = o.path ? 0.972 : o.z >= -26.6 ? 1.046 : o.z < -33.5 ? 0.9 : 0.972; A.root.position.set(o.x ?? 0, o.y ?? g, o.z ?? 0); A.root.rotation.y = o.face ?? 0;
  this.actors.push(A); return A;
};
M._mergeStalls = () => {}; M._stalls(glb); M._people();

// 看客、记者区
let as = 97; const A = Object.create(Audience.prototype);
Object.assign(A, { ctx: {}, root: new THREE.Group(), _fr: new THREE.Frustum(), rnd: () => ((as = (as * 16807) % 2147483647) / 2147483647), time: 0, uTime: { value: 0 }, uCheap: { value: 0 }, uLook: { value: new THREE.Vector4() }, mats: {}, kinds: {}, src: glb,
  phase: null, people: [], groups: {}, hero: [], flashes: null, marketOn: null });
for (const [k, K] of Object.entries(kinds)) A.kinds[k] = { ...K, tex: true, rows: Object.fromEntries(['Idle', 'Clasp', 'Back', 'Hips', 'Chat', 'Photo', 'Selfie', 'FanSelf', 'Eat', 'Point', 'Clap', 'Wave', 'Flag', 'Pump', 'Cheer', 'Shoot'].filter((n) => K.clips[n]).map((n, i) => [n, [i, 1]])) };
A._group = () => {};
A._hero = function (kind, clip, x, z, face, col, extra = {}) { const H = { root: new THREE.Object3D(), kind, clip, col, clock: this.rnd() * this.kinds[kind].clips[clip].duration, face, twist: extra.follow === undefined ? [] : [{ bone: new THREE.Object3D(), pose: new THREE.Quaternion(), yaw: 0, lean: 0 }], yaw: 0, mixer: { update: (d) => { H.clock += d; } }, ...extra }; H.root.position.set(x, extra.y ?? 1.046, z); this.hero.push(H); return H; };
await A.build(S.crowdPlaces, M);

const c6 = (c) => [c.Tunic, c.Pants, c.Accent].flatMap((q) => [q.r, q.g, q.b]);
const G = { market: M.actors.map((a) => [a.kind, a.clip, a.root.position.x, a.root.position.y, a.root.position.z, a.root.rotation.y, a.clock, ...c6(a.col)]),
  people: A.people.map((p) => [p.kind, p.tier === 'mid' ? 1 : 0, p.x, p.y, p.z, p.face, p.s, p.rate, p.hd ? 1 : 0, p.fs, ...c6(p.col)]),
  hero: A.hero.map((h) => [h.kind, h.clip, h.root.position.x, h.root.position.y, h.root.position.z, h.face, h.clock, ...c6(h.col)]),
  emit: M.emit.map((e) => [e.p.x, e.p.y, e.p.z, e.smoke ? 1 : 0]), frames: [] };
// 整场：候场 12 秒 → 倒数 3 秒 → 比赛 45 秒 → 结果 9 秒 → 候场 10 秒。每秒记一次每个人在做什么
const dt = 1 / 60, phaseAt = (t) => (t < 12 ? 'lobby' : t < 15 ? 'count' : t < 60 ? 'race' : t < 69 ? 'result' : 'lobby');
const leadAt = (t) => (t < 15 ? 0 : t < 60 ? (t - 15) * 3.1 : 139.5);
for (let f = 1; f <= 60 * 79; f++) {
  const t = f * dt, ph = phaseAt(t); A.update(t, dt, { phase: ph }, leadAt(t), null, ph === 'lobby'); M.update(t, dt, true, null, null);
  if (f % 60 === 0) G.frames.push({ t, clips: A.people.map((p) => [p.A.clip, p.B.clip, p.t0, p.B.ph]), look: [A.uLook.value.x, A.uLook.value.w], hero: A.hero.map((h) => h.yaw),
    walk: M.actors.filter((a) => a.path).map((a) => [a.root.position.x, a.root.position.z, a.root.rotation.y, a.clock]) });
}
writeFileSync(out + '/crowd.json', JSON.stringify(G));
console.log(`看客 ${G.people.length}，摊前与散步 ${G.market.length}，记者区 ${G.hero.length}`);
