// The phone's grades with a real drum must be the big screen's: random drummer, random strokes, late messages.   node tools/drum-test.mjs
import { RealDrum } from '../src/drum.js'; import { judge } from '../src/rules.js';
let seed = 5; const u = () => (seed = (seed * 16807) % 2147483647) / 2147483647, g = () => Math.sqrt(-2 * Math.log(u() + 1e-9)) * Math.cos(6.2832 * u());
let same = 0, all = 0, slow = 0, wait = 0, early = 0;
for (let r = 0; r < 200; r++) {
  const D = new RealDrum(), H = []; let t = 0.1; while (t < 40) { H.push(t); t += Math.max(0.45, 0.8 + 0.1 * g()) + (u() < 0.04 ? 3 : 0); }
  const ev = []; H.forEach((at, k) => ev.push([at + 0.05 + 0.25 * u(), () => D.message({ k, h: H.slice(Math.max(0, k - 2), k + 1) })])); const S = H.map((at) => at + 0.12 * g()).filter(() => u() > 0.1).sort((a, b) => a - b); S.forEach((s) => ev.push([s + 0.005, () => D.stroke(s, 0.7)])); ev.sort((a, b) => a[0] - b[0]);
  const got = []; let e = 0; for (let now = 0; now < 42; now += 1 / 60) { while (e < ev.length && ev[e][0] <= now) { ev[e++][1](); } for (const q of D.settle(now)) got.push({ ...q, now }); }
  for (const s of S) { let b = 0; H.forEach((at, k) => { if (Math.abs(s - at) < Math.abs(s - H[b])) b = k; }); const q = got.find((x) => Math.abs(H[Math.max(0, x.k)] + x.err - s) < 1e-6); all++; if (q && q.k === b && judge(q.err, 0.7).grade === judge(s - H[b], 0.7).grade) same++; if (q) { slow = Math.max(slow, q.now - s); wait += q.now - s; if (s < H[b]) early++; } }
}
console.log(`${same} of ${all} grades are right; shown after ${Math.round((1000 * wait) / all)} ms on average, ${Math.round(slow * 1000)} at most (${early} strokes came before their hit)`); process.exit(same === all ? 0 : 1);
