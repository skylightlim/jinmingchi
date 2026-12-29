// 拿网页版的 JS 算一份标准答案，给 core_test.cpp 逐项对。每次测试现算，网页版改了规则这里马上就对不上。
// 用法：node golden.mjs 输出目录
import { writeFileSync, mkdirSync } from 'node:fs';
import { beatAt, nearestBeat, judge, CFG, TEAMS } from '../../src/rules.js';
import { strike } from '../../src/drumplan.js';
import { WaterSynth } from '../../src/water-synth.js';
import { BoatPhysics } from '../../src/physics.js';
import qrcode from '../../vendor/qrcode.mjs';

const out = process.argv[2]; mkdirSync(out, { recursive: true });
const mul32 = (seed) => { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
const G = { cfg: CFG, teams: TEAMS.map((t) => [t.name, t.short, parseInt(t.color.slice(1), 16), parseInt(t.light.slice(1), 16), parseInt(t.dark.slice(1), 16)]) };

G.beats = Array.from({ length: 200 }, (_, k) => beatAt(k));
G.near = []; for (let t = -0.8; t < 70; t += 0.0371) { const n = nearestBeat(t); G.near.push([t, n ? n.k : -1, n ? n.err : 0]); }
G.judge = []; for (let e = -0.6; e <= 0.6; e += 0.013) for (const p of [-1, 0, 0.3, 0.75, 1, 2]) { const j = judge(e, p); G.judge.push([e, p, j.v, ['perfect', 'good', 'off'].indexOf(j.grade)]); }
G.strikes = []; for (let team = 0; team < 3; team++) for (let k = -3; k < 120; k++) { const s = strike(team, k); G.strikes.push([team, k, s.stick === 'L' ? 1 : 0, s.lat, s.vel, s.edge ? 1 : 0, s.accent ? 1 : 0, s.u]); }

// 二维码：版本、每格黑白
G.qr = ['HELLO', 'https://skylightlim.github.io/jinmingchi/row.html?r=LOTUS', 'https://some-long-tunnel-name-here.trycloudflare.com/row.html?r=ABCDE&b=3',
  'https://example.com/' + 'x'.repeat(170)].map((text) => { const q = qrcode(0, 'M'); q.addData(text); q.make(); return [text, q.getModuleCount()]; });

// 桨声：两种声音各几颗种子，逐个采样
{
  const sr = 48000, n = sr, ev = [
    { kind: 'catch', at: 0, gain: 1, pan: -0.3, lp: 16000, size: 1.1, depth: 0.9, bright: 1.05, power: 1, mess: 0.1, seed: 12345 },
    { kind: 'exit', at: 14400, gain: 0.8, pan: 0.2, lp: 12000, size: 0.95, depth: 1.1, bright: 0.9, power: 0.8, mess: 0.5, seed: 777 },
    { kind: 'catch', at: 20001, gain: 0.6, pan: 0.7, lp: 5000, size: 0.8, depth: 1.2, bright: 1.2, power: 1.2, mess: 0.9, seed: 4000000000 },
  ];
  const real = Math.random; Math.random = mul32(99);
  const syn = new WaterSynth(sr), L = new Float32Array(n), R = new Float32Array(n);
  for (const e of ev) syn.add({ ...e, frame: e.at });
  for (let f = 0; f < n; f += 128) syn.render(L.subarray(f, f + 128), R.subarray(f, f + 128), f, Math.min(128, n - f));
  Math.random = real;
  writeFileSync(out + '/water.f32', Buffer.concat([Buffer.from(L.buffer), Buffer.from(R.buffer)]));
}
// 马达：音频线程的类搬到 node 里跑
{
  let Cls; globalThis.sampleRate = 48000; globalThis.AudioWorkletProcessor = class { constructor() { this.port = {}; } }; globalThis.registerProcessor = (_, c) => { Cls = c; };
  await import('../../src/engine-worklet.js');
  const real = Math.random; Math.random = mul32(4242); const e = new Cls(); Math.random = real;
  const n = 48000 * 2, x = new Float32Array(n - (n % 128));
  for (let f = 0; f < x.length; f += 128) {
    const t = f / 48000, P = { rpm: [900 + 2600 * Math.min(1, t)], load: [0.2 + 0.4 * t], miss: [t < 0.5 ? 0.2 : 0.02], gain: [0.6] };
    const o = new Float32Array(128); e.process(null, [[o]], P); x.set(o, f);
  }
  writeFileSync(out + '/engine.f32', Buffer.from(x.buffer));
}
// 船：比赛（四桨齐划）→ 压桨 → 拴住 → 跟着路线；每帧记下位置姿态
{
  const P = await BoatPhysics.create([{ x: 0, y: -0.1, z: -5 }, { x: 0, y: -0.1, z: 5 }]), dt = 1 / 60, beat = 0.8, N = 30, end = 1 + N * beat, rec = [];
  let xs = 0, k = 0;
  for (let f = 1; f <= 60 * 44; f++) {
    const t = f * dt;
    for (; k < N && 1 + k * beat <= t; k++) {
      const bt = 1 + k * beat; xs += 1.7;
      for (let i = 0; i < 4; i++) { P.drive(0, bt + 0.04, bt + 0.34, { x: -3 + i * 1.7, y: -0.05, z: i % 2 ? -0.82 : 0.82 }, 1 / 4); if (i < 2) P.drive(1, bt + 0.04, bt + 0.34, { x: -3 + i * 1.7, y: -0.05, z: 0.82 }, 1 / 2, 0.8); }
    }
    const race = t < end, u = Math.max(0, t - 36), c = (lane, i) => race ? { mode: 'race', lane, x0: 0, xs: xs * (i ? 0.9 : 1) } : t < 32 ? { mode: 'free', lane, x0: 0, hold: i === 1 }
      : t < 36 ? { mode: 'moor', lane, x0: 40 } : { mode: 'path', lane, x0: 0, path: { x: 40 + 3 * u, z: lane + 2 * Math.sin(u * 0.5), yaw: -Math.atan2(Math.cos(u * 0.5), 3), vx: 3, vz: Math.cos(u * 0.5), wy: 0 } };
    P.step(t, dt, [c(-5, 0), c(5, 1)]);
    for (let i = 0; i < 2; i++) { const s = P.read(i); rec.push([s.x, s.y, s.z, s.q.x, s.q.y, s.q.z, s.q.w, s.vf]); }
  }
  G.boats = rec;
}
writeFileSync(out + '/golden.json', JSON.stringify(G));
