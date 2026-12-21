// 自测：划桨识别（模拟各种握法、只抬不拉、左右乱晃）和鼓点规则。运行：npm test
import assert from 'node:assert/strict';
import { StrokeDetector } from '../src/stroke.js';
import { beatAt, nearestBeat, judge, CFG } from '../src/rules.js';
import * as THREE from '../vendor/three.module.min.js';
import { advancePose, releaseToes, soleLift, turnPose } from '../src/stance.js';
import { CrowdPose } from '../src/crowd-pose.js';

const rot = (a, b, c) => { const [ca, sa, cb, sb, cc, sc] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b), Math.cos(c), Math.sin(c)]; return [[cb * cc, -cb * sc, sb], [sa * sb * cc + ca * sc, -sa * sb * sc + ca * cc, -sa * cb], [-ca * sb * cc + sa * sc, ca * sb * sc + sa * cc, ca * cb]]; };
const toDevice = (R, v) => [0, 1, 2].map((j) => R[0][j] * v[0] + R[1][j] * v[1] + R[2][j] * v[2]);
const posY = (t, P, A, pull) => { const ph = ((t % P) + P) % P, up = P - pull; return ph < up ? A * (0.5 - 0.5 * Math.cos((Math.PI * ph) / up)) : A * (0.5 + 0.5 * Math.cos((Math.PI * (ph - up)) / pull)); };
function simulate({ P = 0.85, A = 0.35, pull = 0.3, R = rot(0, 0, 0), sideways = false, linear = true, T = 6 }) {
  const out = [], d = new StrokeDetector((s) => out.push(s)), h = 1e-3;
  for (let t = 0; t < T; t += 1 / 60) {
    const a = (posY(t + h, P, A, pull) - 2 * posY(t, P, A, pull) + posY(t - h, P, A, pull)) / (h * h), n = () => (Math.random() - 0.5) * 0.6;
    const lin = toDevice(R, sideways ? [a, 0, 0] : [0, 0, a]).map((x) => x + n()), g = toDevice(R, [0, 0, 9.81]);
    d.feed(t, linear ? { x: lin[0], y: lin[1], z: lin[2] } : null, { x: lin[0] + g[0], y: lin[1] + g[1], z: lin[2] + g[2] });
  }
  const mids = Array.from({ length: Math.ceil(T / P) }, (_, k) => k * P + P - pull / 2).filter((m) => m < T - 0.1);
  return { out, mids };
}
let n = 0; const ok = (name, fn) => { fn(); n++; console.log('✓', name); };
for (const [name, opt] of [['平放', {}], ['斜握', { R: rot(1.05, 0.52, 0.78) }], ['倒握', { R: rot(Math.PI, 0.3, 0) }], ['只有含重力读数', { R: rot(0.5, 0.2, 1), linear: false }], ['快鼓 96', { P: 0.625, pull: 0.22 }]]) {
  ok(`${name}：一拉一桨，时刻准`, () => {
    const { out, mids } = simulate(opt);
    assert.equal(out.length, mids.length);
    out.forEach((s, i) => assert.ok(Math.abs(s.t - mids[i]) < 0.08, `第 ${i} 桨偏 ${(s.t - mids[i]).toFixed(3)}s`));
  });
}
ok('举高停着等鼓点不算桨，往下拉才算', () => {
  const out = [], d = new StrokeDetector((x) => out.push(x));
  let t = 0; // [秒, 位移（米，上为正）]，每段 minimum-jerk
  for (const [T, D] of [[1, 0], ...Array(3).fill([[0.4, 0.4], [0.8, 0], [0.3, -0.4], [0.6, 0]]).flat(), [1, 0]])
    for (let u = 0; u < T; u += 1 / 60, t += 1 / 60) {
      const q = u / T, a = (D * (60 * q - 180 * q * q + 120 * q ** 3)) / (T * T);
      d.feed(t, { x: 0, y: 0, z: a }, { x: 0, y: 0, z: a + 9.81 });
    }
  assert.equal(out.length, 3);
  [2.35, 4.45, 6.55].forEach((m, i) => assert.ok(Math.abs(out[i].t - m) < 0.1, `第 ${i} 桨记在 ${out[i].t.toFixed(2)}s`));
});
ok('左右乱晃不算桨', () => assert.equal(simulate({ sideways: true, R: rot(0.3, 0.2, 0.1) }).out.length, 0));
ok('轻拉力度小，用力拉力度大', () => { const soft = simulate({ A: 0.15 }).out[2].power, hard = simulate({ A: 0.4 }).out[2].power; assert.ok(soft < 0.6 && hard > 0.9, `${soft} ${hard}`); });
ok('鼓点由慢到快、封顶', () => { assert.equal(beatAt(0), 0); assert.ok(Math.abs(beatAt(1) - 60 / CFG.BPM0) < 1e-9); const last = beatAt(201) - beatAt(200); assert.ok(Math.abs(last - 60 / CFG.BPM1) < 1e-9); });
ok('最近一拍与判定', () => {
  const k = 10, t = beatAt(k) + 0.05; assert.deepEqual(nearestBeat(t).k, k);
  assert.equal(judge(0.05, 1).grade, 'perfect'); assert.equal(judge(-0.2, 1).grade, 'good'); assert.equal(judge(0.3, 1).grade, 'off');
  assert.ok(judge(0, 1).v > judge(0, 0).v);
});
// 船的物理（Rapier）：四支桨每拍各推一下、比分每拍 +1.7 米，划 30 拍后停桨
{
  const { BoatPhysics } = await import('../src/physics.js');
  const P = await BoatPhysics.create([{ x: 0, y: -0.1, z: -5 }]), dt = 1 / 60, beat = 0.8, N = 30, end = 1 + N * beat, rec = [];
  let xs = 0, k = 0;
  for (let t = dt; t < end + 8; t += dt) {
    for (; k < N && 1 + k * beat <= t; k++) {
      const bt = 1 + k * beat; xs += 1.7;
      for (let i = 0; i < 4; i++) P.drive(0, bt + 0.04, bt + 0.34, { x: -3 + i * 1.7, y: -0.05, z: i % 2 ? -0.82 : 0.82 }, 1 / 4);
    }
    P.step(t, dt, [{ mode: t < end ? 'race' : 'free', lane: -5, x0: 0, xs }]);
    const s = P.read(0); rec.push({ t, x: s.x, xs, z: s.z, y: s.y, v: s.vf });
  }
  const mid = rec.filter((r) => r.t > 6 && r.t < end);
  ok('船的物理：跟着比分走（差不到 1.5 米）', () => { const e = Math.max(...mid.map((r) => Math.abs(r.xs - r.x))); assert.ok(e < 1.5, `差 ${e.toFixed(2)} 米`); });
  ok('船的物理：每一桨往前窜一下', () => {
    for (let b = 10; b < 25; b++) {
      const v = rec.filter((r) => r.t >= 1 + b * beat && r.t < 1 + (b + 1) * beat).map((r) => r.v), sw = (Math.max(...v) - Math.min(...v)) / (v.reduce((a, c) => a + c) / v.length);
      assert.ok(sw > 0.05 && sw < 0.4, `第 ${b} 拍速度起伏 ${(sw * 100).toFixed(0)}%`);
    }
  });
  ok('船的物理：停桨还滑出去好几米，然后停住', () => {
    const a = rec.find((r) => r.t >= end), b = rec[rec.length - 1];
    assert.ok(b.x - a.x > 3, `只滑了 ${(b.x - a.x).toFixed(2)} 米`); assert.ok(Math.abs(b.v) < 0.25, `还在走 ${b.v.toFixed(2)} m/s`);
  });
  ok('船的物理：守在水道里、浮在水面', () => {
    const dz = Math.max(...rec.map((r) => Math.abs(r.z + 5))), dy = Math.max(...rec.filter((r) => r.t > 1).map((r) => Math.abs(r.y + 0.1)));
    assert.ok(dz < 0.1 && dy < 0.06, `偏出水道 ${dz.toFixed(3)} 米，浮沉 ${dy.toFixed(3)} 米`);
  });
  ok('船的物理：放回起点就停稳', () => {
    P.place(0, 0, -5); P.step(99, 1 / 60, [{ mode: 'moor', lane: -5, x0: 0 }]); const s = P.read(0);
    assert.ok(Math.abs(s.x) < 0.01 && Math.abs(s.vf) < 0.05 && Math.abs(s.yaw) < 1e-3);
  });
}
// 莲花灯：船开马达（path 模式）沿 z=14 直着开过去，路上排着一串灯，灯要被船身拨开，不能留在船身里
{
  const { BoatPhysics } = await import('../src/physics.js');
  const P = await BoatPhysics.create([{ x: 0, y: -0.1, z: 14 }]), dt = 1 / 60, v = 8;
  const items = Array.from({ length: 12 }, (_, i) => ({ x: 20 + i * 3, z: 14 + (i % 3 - 1) * 0.3, rot: 0, sp: 0.1, zlo: 12, zhi: 27 }));
  P.addFloaters(items, 0.5, [-25, 30]);
  let worst = 9;
  for (let t = dt; t < 9; t += dt) {
    const x = Math.min(70, v * t);
    P.step(t, dt, [{ mode: 'path', lane: 14, x0: 0, path: { x, z: 14, yaw: 0, vx: x < 70 ? v : 0, vz: 0, wy: 0 } }]);
    const b = P.read(0);
    items.forEach((_, i) => { const f = P.readFloater(i), u = f.x - b.x; if (Math.abs(u) < 5) worst = Math.min(worst, Math.abs(f.z - b.z)); });
  }
  ok('莲花灯：船开过去把灯拨开，不穿过船身', () => assert.ok(worst > 0.55, `灯离船身中线只有 ${worst.toFixed(2)} 米`));
  ok('莲花灯：灯和灯不重叠', () => {
    let m = 9; for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) { const a = P.readFloater(i), c = P.readFloater(j); m = Math.min(m, Math.hypot(a.x - c.x, a.z - c.z)); }
    assert.ok(m > 0.9, `两盏灯中心只隔 ${m.toFixed(2)} 米`);
  });
}
ok('落脚高度按鞋底量，忽略无蒙皮的道具', () => {
  const body = new THREE.Group(), shoe = new THREE.BufferGeometry();
  shoe.setAttribute('position', new THREE.Float32BufferAttribute([0, .2, 0, 0, -.016, 0], 3));
  body.add(new THREE.SkinnedMesh(shoe), new THREE.Mesh(new THREE.BoxGeometry()));
  assert.ok(Math.abs(soleLift(body) - .016) < 1e-6);
});
ok('脚趾跨循环平滑离地，保留原片段和裙摆轨道', () => {
  const times = Array.from({ length: 17 }, (_, i) => i / 24);
  const rotation = a => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), a).toArray();
  const toe = new THREE.QuaternionKeyframeTrack('toeR_2.quaternion', times,
    times.flatMap((_, i) => rotation(i === 12 ? .12 : i === 13 ? .47 : 0)));
  const skirt = new THREE.QuaternionKeyframeTrack('skirt1a.quaternion', times, toe.values.slice());
  const clip = new THREE.AnimationClip('Girl.Run', 16 / 24, [toe, skirt]);
  const smooth = releaseToes(clip);
  assert.equal(smooth.tracks[1], skirt);
  assert.deepEqual(toe.values, skirt.values);
  const at = i => new THREE.Quaternion().fromArray(smooth.tracks[0].values, 4 * i);
  assert.ok(at(14).angleTo(at(13)) < .001 && at(0).angleTo(at(16)) < .001);
  for (let i = 0; i < 16; i++) assert.ok(at(i).angleTo(at(i + 1)) < .36);
});
ok('转体和侧倾不累加，双脚保留原姿势', () => {
  const root = new THREE.Group(), chest = new THREE.Bone(), foot = new THREE.Bone();
  chest.name = 'upper_chest_4'; foot.name = 'footR_4'; root.add(chest, foot);
  const base = chest.rotateX(.12).quaternion.clone();
  const actor = { mixer: new THREE.AnimationMixer(root), twist: turnPose(root, { upper_chest: [.4, .5] }) };
  const expected = chest.clone().rotateY(.2).rotateZ(-.1).quaternion;
  for (let i = 0; i < 240; i++) advancePose(actor, 1 / 60, .5, .2);
  assert.ok(chest.quaternion.angleTo(expected) < 1e-6);
  assert.equal(foot.quaternion.angleTo(new THREE.Quaternion()), 0);
  advancePose(actor, 1 / 60, 0);
  assert.ok(chest.quaternion.angleTo(base) < 1e-6);
});
ok('放下手到挥手的过渡保持臂长，手腕与道具沿关节圆弧移动', () => {
  const root = new THREE.Group(), elbow = new THREE.Bone(), wrist = new THREE.Bone();
  root.add(elbow); elbow.add(wrist);
  elbow.position.set(0, 1, 0); wrist.position.set(0, -.24, 0);
  root.updateMatrixWorld(true);
  // GLB 骨头编号不保证父骨在前。
  const skel = new THREE.Skeleton([wrist, elbow]);
  const id = new THREE.Matrix4(), pose = new CrowdPose(skel, id, id, 3);
  for (const [row, angle] of [0, Math.PI / 3, Math.PI * .95].entries()) {
    elbow.rotation.z = angle;
    root.updateMatrixWorld(true);
    pose.capture(row, id);
  }
  pose.reserve(21);
  const { data, width } = pose.transitions.value.image;
  for (let row = 0; row <= 20; row++) {
    const t = row / 20;
    // 片段 A 从末帧跨回首帧，片段 B 只有一帧。
    pose.blend(row, [0, 2], 1.5, [2, 1], 0, t);
    const k = row * width * 4;
    const matrix = new THREE.Matrix4().set(...data.slice(k, k + 12), 0, 0, 0, 1);
    const hand = new THREE.Vector3(0, .76, 0).applyMatrix4(matrix);
    const angle = THREE.MathUtils.lerp(Math.PI / 6, Math.PI * .95, t);
    const expected = new THREE.Vector3(.24 * Math.sin(angle), 1 - .24 * Math.cos(angle), 0);
    assert.ok(hand.distanceTo(expected) < 1e-5);
    assert.ok(Math.abs(matrix.determinant() - 1) < 1e-5);
  }
});
console.log(`\n${n} 项全部通过`);
