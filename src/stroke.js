// 划桨识别：只认“往下拉”。
// 先用重力方向把手机的加速度投到竖直方向，再积分成竖直速度（带泄漏，免得漂移）。
// 往下拉 → 速度明显为负，记一桨，时刻取下拉最快的那一瞬；抬手回位是正速度，不算。
// 所以手机怎么握都行，横着竖着都认。

export const DETECT = {
  V_ON: 0.55,    // 向下速度超过多少 m/s 开始算一桨
  V_OFF: 0.2,    // 回落到多少以下这一桨结束
  V_FULL: 1.8,   // 多快算满力
  TAU: 1.5,      // 速度泄漏时间常数（秒）。不能小：泄漏快的话，抬手后停住会被算成往下的速度，抬手就记一桨
  STILL_A: 0.8,  // 竖直加速度小于这个、
  STILL_T: 0.08, // 持续这么久，就当手停住了，
  STILL_TAU: 0.05, // 速度很快归零
  GAP: 0.3,      // 两桨最短间隔（秒）
  MAX: 0.7,      // 一桨最长（秒），超过就当结束
};

export class StrokeDetector {
  constructor(onStroke, opts = {}) {
    this.onStroke = onStroke; this.k = { ...DETECT, ...opts };
    this.g = null; this.v = 0; this.still = 0; this.t = null; this.pull = null; this.last = -1e9; this.vNow = 0;
  }
  setSensitivity(s) { // 0.5（要用力）～ 1.5（轻拉就算）
    this.k.V_ON = DETECT.V_ON / s; this.k.V_OFF = DETECT.V_OFF / s; this.k.V_FULL = DETECT.V_FULL / s;
  }
  // t：秒；acc：去掉重力的加速度（可为 null）；accG：含重力的加速度
  feed(t, acc, accG) {
    if (!accG || accG.x == null) return;
    const k = this.k, dt = this.t == null ? 0.016 : Math.min(0.05, Math.max(0.004, t - this.t)); this.t = t;
    let lin, up;
    if (acc && acc.x != null) { // 系统已分离重力：重力 = 含重力 − 线性
      lin = acc; up = { x: accG.x - acc.x, y: accG.y - acc.y, z: accG.z - acc.z };
    } else { // 只有含重力的读数：低通估重力
      const a = 1 - Math.exp(-dt / 0.6);
      this.g = this.g ? { x: this.g.x + (accG.x - this.g.x) * a, y: this.g.y + (accG.y - this.g.y) * a, z: this.g.z + (accG.z - this.g.z) * a } : { ...accG };
      up = this.g; lin = { x: accG.x - up.x, y: accG.y - up.y, z: accG.z - up.z };
    }
    const n = Math.hypot(up.x, up.y, up.z); if (n < 4) return; // 自由落体之类，跳过
    const aUp = (lin.x * up.x + lin.y * up.y + lin.z * up.z) / n; // 竖直向上的加速度
    this.still = Math.abs(aUp) < k.STILL_A ? this.still + dt : 0;
    this.v = this.v * Math.exp(-dt / (this.still > k.STILL_T ? k.STILL_TAU : k.TAU)) + aUp * dt; this.vNow = this.v;
    const down = -this.v;
    if (!this.pull) {
      if (down > k.V_ON && t - this.last > k.GAP) this.pull = { t0: t, peak: down, tp: t };
    } else {
      if (down > this.pull.peak) { this.pull.peak = down; this.pull.tp = t; }
      if (down < k.V_OFF || t - this.pull.t0 > k.MAX) {
        const p = this.pull; this.pull = null; this.last = p.tp;
        this.onStroke({ t: p.tp, power: Math.min(1, (p.peak - k.V_ON) / (k.V_FULL - k.V_ON) + 0.15) });
      }
    }
  }
}
