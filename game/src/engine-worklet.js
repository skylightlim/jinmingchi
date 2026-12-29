// 舷外马达（二冲程，一圈点火一次）的声音，在音频线程里逐个采样合成。
// 每次点火：一下带噪声的短脉冲，激励几只共振器——排气管的低频「噗」、机壳的中频、金属的「咔」；再软削波成嗡嗡的粗声。
// 怠速时一下一下分得开（突突突），转速高了连成一片（呜——）。参数：rpm 转速、load 油门（越大越冲）、miss 熄火概率、gain 音量。
class Res {   // 两极带通共振器（RBJ）
  constructor() { this.x1 = this.x2 = this.y1 = this.y2 = 0; this.set(100, 2); }
  set(f, q) {
    const w = 2 * Math.PI * Math.min(f, sampleRate * 0.45) / sampleRate, a = Math.sin(w) / (2 * q), a0 = 1 + a;
    this.b0 = a / a0; this.b2 = -a / a0; this.a1 = -2 * Math.cos(w) / a0; this.a2 = (1 - a) / a0;
  }
  run(x) { const y = this.b0 * x + this.b2 * this.x2 - this.a1 * this.y1 - this.a2 * this.y2; this.x2 = this.x1; this.x1 = x; this.y2 = this.y1; this.y1 = y; return y; }
}
class Engine extends AudioWorkletProcessor {
  static get parameterDescriptors() {
    return [{ name: 'rpm', defaultValue: 1100, minValue: 0, maxValue: 9000 }, { name: 'load', defaultValue: 0.3, minValue: 0, maxValue: 1 },
      { name: 'miss', defaultValue: 0.02, minValue: 0, maxValue: 1 }, { name: 'gain', defaultValue: 0, minValue: 0, maxValue: 4 }];
  }
  constructor() {
    super(); this.ph = Math.random(); this.amp = 0; this.pt = 1; this.seed = (Math.random() * 1e9) | 0; this.g = 0; this.alive = true; this.lp = 0; this.wh = 0;
    this.r = [new Res(), new Res(), new Res(), new Res()];
    this.port.onmessage = (e) => { if (e.data === 'end') this.alive = false; };
  }
  rnd() { this.seed = (this.seed * 1664525 + 1013904223) | 0; return ((this.seed >>> 0) / 4294967296); }
  process(_, outs, P) {
    const out = outs[0], L = out[0], n = L.length, rpm = P.rpm[0], load = P.load[0], miss = P.miss[0], gT = P.gain[0];
    const f = Math.max(1, rpm / 60), hi = Math.min(1, Math.max(0, (rpm - 1500) / 4500));
    this.r[0].set(95 + rpm * 0.012, 3.5);          // 排气管：低频的「噗」
    this.r[1].set(230 + rpm * 0.04, 2.2);          // 机壳
    this.r[2].set(1250 + rpm * 0.15, 3.0);         // 金属的「咔」
    this.r[3].set(3200 + rpm * 0.3, 1.6);          // 进气和机械的嘶声
    const tau = Math.min(0.006, 0.45 / f);
    for (let i = 0; i < n; i++) {
      this.g += (gT - this.g) * 0.0015;
      this.ph += (f * (1 + (this.rnd() - 0.5) * 0.04)) / sampleRate;
      if (this.ph >= 1) { this.ph -= 1; this.pt = 0; this.amp = this.rnd() < miss ? 0 : (0.72 + 0.28 * this.rnd()) * (0.55 + 0.45 * load); }
      const e = this.amp * Math.exp(-this.pt / tau) * (0.65 + 0.7 * this.rnd()); this.pt += 1 / sampleRate;
      const nz = (this.rnd() * 2 - 1);
      let y = this.r[0].run(e) * 1.9 + this.r[1].run(e) * 0.9 + this.r[2].run(e) * (0.25 + 0.35 * load) + this.r[3].run(nz * (0.03 + 0.06 * hi) * (0.4 + load));
      this.lp += (e - this.lp) * 0.08; y += this.lp * 0.8;              // 一点直接的低频冲击
      y = Math.tanh(y * (1.6 + 1.4 * load)) * 0.55;
      L[i] = y * this.g;
    }
    for (let c = 1; c < out.length; c++) out[c].set(L);
    return this.alive || this.g > 1e-4;
  }
}
registerProcessor('jmc-engine', Engine);
