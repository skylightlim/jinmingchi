// 桨入水、出水的声音，按物理模型逐个采样合成（不碰 Web Audio：音频线程 water-worklet.js 和 node 试听 tools/water_wav.mjs 都用它）。
//
// 水声几乎全是气泡：水里每生成一个气泡，它就「咕」地振一下（明纳尔特共振）——
//   频率 f = 3/r（r 是气泡半径，米：1 mm 约 3 kHz 的「叮」，1 cm 约 300 Hz 的「咕咚」），
//   按 d = 0.13 f + 0.0072 f^1.5 衰减（小气泡一两毫秒就没了，大的拖几十毫秒），往上浮时音高略升 f(t) = f0 (1 + 0.1 d t)。
//   （van den Doel 2005，Physically based models for liquid sounds）
// 一桨分两段：
//   入水：叶面拍水一下闷响（带通噪声）、溅起的水花沙沙响、水珠落回的细碎脆响；桨叶后面拖出一个气穴，
//         收口时成一个大气泡「咕咚」；卷进去的一团大小不一的气泡（小的多、大的少）在头一两百毫秒里接连响。
//         拉桨时水流过桨叶呼呼响（带通噪声，按湍流忽强忽弱），桨叶边上甩出几个漩涡气泡。
//   出水：桨叶上的水哗地流下，然后水珠一滴一滴落回水面：每滴一下脆响，约一半会带进个小气泡「叮」，越往后越稀。
// 每个桨手有自己的嗓子（size 桨叶大小 → 气泡偏大偏小、音高低一点高一点；depth 入水深浅 → 咕咚声；bright 水花多少），
// 每一桨力度（power）、乱不乱（mess：没踩上拍的桨水花大、声音脏）不同，气泡的大小、个数、时刻每次都随机。
const TAU = Math.PI * 2;
function rng(seed) { // mulberry32
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

export class WaterSynth {
  constructor(sr, { maxBub = 768, maxNz = 192 } = {}) {
    this.sr = sr; this.bub = []; this.nz = []; this.freeB = []; this.freeN = []; this.x = 0x2545f491;
    for (let i = 0; i < maxBub; i++) this.freeB.push({});
    for (let i = 0; i < maxNz; i++) this.freeN.push({});
  }
  _noise() { let x = this.x; x ^= x << 13; x ^= x >>> 17; x ^= x << 5; this.x = x; return x / 2147483648; }

  // 一个气泡。t0 帧，r 半径（毫米），a 振幅，pan −1..1，lp 远处的高频衰减（Hz）
  _bubble(t0, r, a, pan, lp) {
    const B = this.freeB.pop(); if (!B) return;
    const f = 3000 / r, d = 0.13 * f + 0.0072 * Math.pow(f, 1.5);
    if (f > this.sr * 0.45) { this.freeB.push(B); return; }
    const amp = a / Math.sqrt(1 + (f / lp) ** 2), p = (clamp(pan, -1, 1) + 1) * Math.PI / 4;
    Object.assign(B, { t0, n: 0, ph: 0, w0: TAU * f / this.sr, ch: (0.1 * d) / this.sr, k: Math.exp(-d / this.sr), e: amp, stop: amp * 1e-4, gl: Math.cos(p), gr: Math.sin(p) });
    this.bub.push(B);
  }
  // 一段噪声。kind: 'bp' 带通 / 'hp' 高通 / 'lp' 低通；shape: 'perc'（起音 att 秒、按 tau 秒衰减）或 'hann'（len 秒内先强后弱）
  // am: [频率 Hz, 深度] 湍流似的忽强忽弱
  _noiseGrain(t0, { kind = 'bp', f = 1000, q = 0.7, shape = 'perc', att = 0.001, tau = 0.02, len = 0.2, amp = 0.1, pan = 0, lp = 20000, am = null }) {
    const N = this.freeN.pop(); if (!N) return;
    const sr = this.sr, w = TAU * clamp(f, 20, sr * 0.45) / sr, cs = Math.cos(w), al = Math.sin(w) / (2 * q), a0 = 1 + al;
    let b0, b1, b2;
    if (kind === 'bp') { b0 = al / a0; b1 = 0; b2 = -al / a0; }
    else if (kind === 'hp') { b0 = (1 + cs) / 2 / a0; b1 = -(1 + cs) / a0; b2 = b0; }
    else { b0 = (1 - cs) / 2 / a0; b1 = (1 - cs) / a0; b2 = b0; }
    const p = (clamp(pan, -1, 1) + 1) * Math.PI / 4, n1 = shape === 'perc' ? Math.round(att * sr) + Math.round(tau * sr * 9.2) : Math.round(len * sr);
    Object.assign(N, {
      t0, n: 0, len: n1, shape, att: Math.max(1, Math.round(att * sr)), kd: Math.exp(-1 / (tau * sr)), e: 1, amp,
      b0, b1, b2, a1: -2 * cs / a0, a2: (1 - al) / a0, x1: 0, x2: 0, y1: 0, y2: 0,
      c: 1 - Math.exp(-TAU * Math.min(lp, sr * 0.45) / sr), z: 0, gl: Math.cos(p), gr: Math.sin(p),
      amw: am ? TAU * am[0] / sr : 0, amd: am ? am[1] : 0, amp0: Math.random() * TAU,
    });
    this.nz.push(N);
  }

  // ev = { kind: 'catch' | 'exit', frame, gain, pan, lp, size, depth, bright, power, mess, seed }
  add(ev) {
    const R = rng(ev.seed ?? (Math.random() * 4294967296)), sr = this.sr, F = ev.frame | 0;
    const g = ev.gain ?? 1, pan = ev.pan ?? 0, lp0 = ev.lp ?? 18000, lp = Math.min(lp0, 9000), size = ev.size ?? 1, depth = ev.depth ?? 1, bright = ev.bright ?? 1;
    const pw = clamp(ev.power ?? 1, 0.3, 1.3), mess = clamp(ev.mess ?? 0.2, 0, 1);
    const at = (s) => F + Math.round(s * sr), sp = () => pan + (R() - 0.5) * 0.25, u = (a, b) => a + (b - a) * R();
    // 一团气泡：半径按 r^-β 分布（小的多），时刻集中在前头
    const cloud = (n, r0, r1, beta, t0, tm, tmax, amp) => {
      const e = 1 - beta, A = Math.pow(r0, e), Bv = Math.pow(r1, e);
      for (let i = 0; i < n; i++) {
        const r = Math.pow(A + R() * (Bv - A), 1 / e) * size, t = Math.min(tmax, t0 - Math.log(1 - R() * 0.999) * tm);
        this._bubble(at(t), r, amp * g * Math.pow(r, 0.75) * u(0.4, 1.1), sp(), lp0);
      }
    };
    if (ev.kind === 'catch') {
      // 叶面拍水：闷的一下 + 水体的低频「嗵」
      this._noiseGrain(at(0), { kind: 'bp', f: 780 / Math.sqrt(size) * u(0.85, 1.15), q: 0.8, att: 0.0006, tau: 0.007 + 0.006 * mess, amp: 0.5 * g * pw * Math.sqrt(depth), pan: sp(), lp });
      this._noiseGrain(at(0.001), { kind: 'bp', f: 195 / size * u(0.9, 1.1), q: 1.1, att: 0.0015, tau: 0.018, amp: 0.55 * g * pw * depth, pan, lp });
      // 溅起的水花：高频沙沙
      this._noiseGrain(at(0.002), { kind: 'bp', f: 3400 * bright * u(0.85, 1.2), q: 0.55, att: 0.0015, tau: 0.028 + 0.04 * mess, amp: 0.16 * g * bright * (0.55 + 0.9 * mess) * pw, pan: sp(), lp });
      // 水珠落回：细碎脆响，头一百多毫秒
      const nd = Math.round((4 + 14 * mess + 4 * R()) * pw * bright);
      for (let i = 0; i < nd; i++) {
        const t = 0.02 + 0.16 * Math.pow(R(), 1.6) * (1 + mess);
        this._noiseGrain(at(t), { kind: 'hp', f: u(3200, 7000), q: 0.7, att: 0.0001, tau: u(0.0006, 0.002), amp: u(0.05, 0.14) * g * bright, pan: sp(), lp });
      }
      // 气穴收口：一两个大气泡「咕咚」
      if (R() < clamp(0.5 + 0.45 * depth * pw, 0, 1)) {
        this._bubble(at(u(0.012, 0.045)), u(7, 13) * size * Math.sqrt(depth), 0.32 * g * pw, sp(), lp);
        if (R() < 0.6) this._bubble(at(u(0.035, 0.09)), u(3.5, 7) * size, 0.2 * g * pw, sp(), lp);
      }
      // 卷进去的一团气泡
      cloud(Math.round((10 + 16 * pw + 10 * mess) * (0.75 + 0.35 * depth)), 0.45, 5.5, 1.9, 0.004, 0.045, 0.24, 0.055 * pw);
      // 拉桨：水流过桨叶呼呼响（带通噪声 + 湍流），水体低频涌动，漩涡气泡
      const pull = u(0.26, 0.32);
      this._noiseGrain(at(0.02), { kind: 'bp', f: 360 / Math.pow(size, 0.3) * u(0.85, 1.2), q: 0.65, shape: 'hann', len: pull, amp: 0.12 * g * pw, pan: sp(), lp, am: [u(10, 17), 0.5] });
      this._noiseGrain(at(0.03), { kind: 'bp', f: 150 * u(0.9, 1.15), q: 0.9, shape: 'hann', len: pull * 0.9, amp: 0.13 * g * pw * depth, pan, lp, am: [u(5, 8), 0.35] });
      cloud(Math.round(u(3, 8) * pw), 1.4, 4.5, 1.5, 0.07, 0.09, 0.33, 0.045 * pw);
    } else {
      // 桨叶上的水哗地流下 + 水膜撕开的嘶声
      this._noiseGrain(at(0), { kind: 'bp', f: 1900 * bright * u(0.85, 1.15), q: 0.8, att: 0.006, tau: 0.05, amp: 0.2 * g * pw * (0.7 + 0.6 * mess), pan: sp(), lp });
      this._noiseGrain(at(0.004), { kind: 'bp', f: 4800, q: 0.6, shape: 'hann', len: u(0.07, 0.11), amp: 0.06 * g * bright * pw, pan: sp(), lp });
      // 桨叶离水时吸进去的一个气泡
      if (R() < 0.45) this._bubble(at(u(0, 0.02)), u(3, 6) * size, 0.14 * g * pw, sp(), lp);
      // 水珠一滴一滴落回：一下脆响，约一半带个小气泡「叮」，偶尔大一点的「噗」；越往后越稀、越轻
      const nd = Math.round((9 + 12 * pw) * (0.75 + 0.45 * bright) * u(0.8, 1.2));
      for (let i = 0; i < nd; i++) {
        const t = 0.03 + 0.6 * Math.pow(R(), 1.9), fade = 1 - t / 0.8;
        this._noiseGrain(at(t), { kind: 'hp', f: u(2800, 6200), q: 0.7, att: 0.0001, tau: u(0.0005, 0.0016), amp: u(0.03, 0.09) * g * fade, pan: sp(), lp });
        if (R() < 0.5) this._bubble(at(t + 0.002), u(0.35, 1.5), u(0.045, 0.11) * g * fade, sp(), lp);
        else if (R() < 0.12) this._bubble(at(t + 0.002), u(1.6, 3) * size, 0.07 * g * fade, sp(), lp);
      }
    }
  }

  // 把 [f0, f0+n) 这一段的声音加进 L、R（数组要先清零或已有别的声音）
  render(L, Rt, f0, n) {
    const f1 = f0 + n, B = this.bub, N = this.nz;
    for (let j = B.length - 1; j >= 0; j--) {
      const b = B[j]; if (b.t0 >= f1) continue;
      let i = Math.max(0, b.t0 - f0), k = b.n, ph = b.ph, e = b.e; const { w0, ch, gl, gr } = b, kd = b.k;
      for (; i < n; i++) { ph += w0 * (1 + ch * k); const y = e * Math.sin(ph); L[i] += y * gl; Rt[i] += y * gr; e *= kd; k++; }
      b.n = k; b.ph = ph; b.e = e;
      if (e < b.stop) { B[j] = B[B.length - 1]; B.pop(); this.freeB.push(b); }
    }
    for (let j = N.length - 1; j >= 0; j--) {
      const z = N[j]; if (z.t0 >= f1) continue;
      let i = Math.max(0, z.t0 - f0), { n: k, e, x1, x2, y1, y2, z: lpz } = z;
      const { len, att, kd, amp, b0, b1, b2, a1, a2, c, gl, gr, amw, amd, amp0 } = z, hann = z.shape === 'hann';
      for (; i < n && k < len; i++, k++) {
        const x = this._noise(), y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = x; y2 = y1; y1 = y;
        let env;
        if (hann) { const s = Math.sin(Math.PI * k / len); env = s * s; }
        else if (k < att) env = k / att;
        else { env = e; e *= kd; }
        if (amw) env *= 1 - amd * (0.5 + 0.5 * Math.sin(amp0 + amw * k));
        lpz += c * (y - lpz); const o = lpz * env * amp; L[i] += o * gl; Rt[i] += o * gr;
      }
      Object.assign(z, { n: k, e, x1, x2, y1, y2, z: lpz });
      if (k >= len) { N[j] = N[N.length - 1]; N.pop(); this.freeN.push(z); }
    }
  }
  get busy() { return this.bub.length + this.nz.length; }
  clear() { while (this.bub.length) this.freeB.push(this.bub.pop()); while (this.nz.length) this.freeN.push(this.nz.pop()); }
}
