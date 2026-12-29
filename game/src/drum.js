// A real drum: the big screen hears it and sends the time of every hit ({t:'dr', race, k, h: the last three, in seconds from the start}).
// A stroke can come before its hit, so its grade waits until the hit it belongs to is certain. Same rules as unreal/.../Core (heardBeat, settleLive); tested by tools/drum-test.mjs.
import { CFG } from './rules.js';
const LATE = 0.45;                         // hearing plus the way here take this long at most (s)

export class RealDrum {
  constructor() { this.clear(); }
  clear() { this.hits = []; this.period = 60 / CFG.BPM0; this.wait = []; }
  message(m) { const h = m.h || []; h.forEach((at, i) => { const k = m.k - h.length + 1 + i; if (k >= 0) this.hits[k] = at; }); const d = []; for (let i = this.hits.length - 1; i > 0 && d.length < 4; i--) { const q = this.hits[i] - this.hits[i - 1]; if (q < 1.6) d.push(q); } if (d.length) { d.sort((a, b) => a - b); const n = d.length >> 1; this.period = d.length % 2 ? d[n] : (d[n - 1] + d[n]) / 2; } }
  nearest(t) { let n = null; for (let k = this.hits.length - 1; k >= 0; k--) { const at = this.hits[k]; if (at == null) continue; const err = t - at; if (n && Math.abs(err) >= Math.abs(n.err)) break; n = { k, err }; } return n; }
  // the next hit, guessed from the last ones; none while the drummer rests
  next(t) { if (!this.hits.length) return null; const at = this.hits[this.hits.length - 1] + this.period; return at < t - 0.3 ? null : at; }
  stroke(t, power) { if (this.wait.length < 20) this.wait.push({ t, power }); }
  // strokes whose hit is certain now: [{k, err, power}], k = -1 when there was no hit at all
  settle(now) {
    const out = [], last = this.hits[this.hits.length - 1];
    this.wait = this.wait.filter((w) => { const n = this.nearest(w.t), sure = now > w.t + CFG.GOOD + LATE || (n && (Math.abs(n.err) <= 0.2 || last >= w.t)); if (sure) out.push({ k: n ? n.k : -1, err: n ? n.err : 9, power: w.power }); return !sure; });
    return out;
  }
}
