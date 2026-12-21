// 音效：鼓用真鼓录音（audio/dagu-*.wav，中国大鼓，CC0）；铜锣、冲线的欢呼和鞭炮、烟花、湖水声用录音（audio/*.ogg，Sonniss GDC 音效包，见 THIRD_PARTY.md），
// 录音没载入时铜锣、欢呼退回 Web Audio 实时合成；舷外马达实时合成（engine-worklet.js），
// 桨的水声按气泡的物理模型逐个采样合成（water-synth.js，在音频线程 water-worklet.js 里跑）。
// 鼓点按音频时钟排：每一下都提前排好，间隔精确到采样；并扣掉声卡输出延迟，让声音正好在那一拍从喇叭出来。
import { WaterSynth } from './water-synth.js';
const PRE = 0.004; // 录音里击打瞬间之前留的秒数（tools/drum_samples.py 裁的）
const LOOKAHEAD = 0.006; // 浏览器的 DynamicsCompressor 固定先看 6 ms，所有声音都晚这么多，排的时候提前
const FILES = { cl: 'dagu-center-loud', cs: 'dagu-center-soft', el: 'dagu-edge-loud', es: 'dagu-edge-soft' };
const FX = { gong: 'gong', roar: 'crowd-roar', go: 'crowd-cheer', cracker: 'firecracker', fw: 'fireworks', lake: 'lake' };
const FW_AT = [[0.3, 6.3], [6.81, 3.3], [10.2, 2.85], [13.11, 2.75], [15.94, 6.5]];   // fireworks.ogg 里的五声（还带着楼房的回声）：[开头, 长度] 秒
const TUNE = [0.97, 1.03, 0.92]; // 每条船一面鼓，音高略不同：赤龙低一点，青龙高一点，金龙（第三条）再低些
const gauss = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };

export class Audio {
  constructor() { this.ctx = null; this.muted = false; this.drums = null; this.fx = {}; this.amb = null; this.offs = []; this.off = null; this.locked = false; this.pend = []; }
  unlock() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
      this._init(new AC({ latencyHint: 'interactive' }));
    }
    if (this.ctx.state !== 'running') this.ctx.resume();
  }
  _init(c) { // 搭好音频图；测试时可传 OfflineAudioContext
    this.ctx = c;
    this.master = c.createGain(); this.master.gain.value = this.muted ? 0 : 0.9;
    const comp = c.createDynamicsCompressor(); comp.threshold.value = -8; comp.knee.value = 6; comp.ratio.value = 4; comp.attack.value = 0.004; comp.release.value = 0.25;
    this.master.connect(comp); comp.connect(c.destination);
    const n = c.sampleRate * 2, b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    this.noise = b;
    this.verb = c.createConvolver(); this.verb.buffer = this._room(1.5);
    const wet = c.createGain(); wet.gain.value = 0.35; this.verb.connect(wet); wet.connect(this.master);
    this.engineReady = false; this.water = null;
    const wk = c.audioWorklet ? c.audioWorklet.addModule(new URL('./engine-worklet.js', import.meta.url)).then(() => { this.engineReady = true; }, (e) => console.warn('[jmc] 马达声没载入', e)) : Promise.resolve();
    const ww = c.audioWorklet ? c.audioWorklet.addModule(new URL('./water-worklet.js', import.meta.url)).then(() => {
      // 一个节点出所有桨的水声（立体声，每一声自带声像），再送一点进湖面回响
      const n = new AudioWorkletNode(c, 'jmc-water', { numberOfInputs: 0, outputChannelCount: [2] }), g = c.createGain(), w = c.createGain();
      g.gain.value = 1.0; w.gain.value = 0.3; n.connect(g); g.connect(this.master); g.connect(w); w.connect(this.verb); this.water = n;
    }, (e) => console.warn('[jmc] 水声没载入', e)) : Promise.resolve();
    return Promise.all([this._loadDrums(), this._loadFx(), wk, ww]);
  }
  get ok() { return !!this.ctx && this.ctx.state === 'running'; }
  get now() { return this.ctx ? this.ctx.currentTime : 0; }
  mute(m) { this.muted = m; if (this.master) this.master.gain.value = m ? 0 : 0.9; }

  async _loadDrums() {
    const c = this.ctx, out = {};
    try {
      await Promise.all(Object.entries(FILES).map(async ([k, f]) => {
        const r = await fetch(new URL(`../audio/${f}.wav`, import.meta.url)); if (!r.ok) throw new Error(f + ' ' + r.status);
        out[k] = await c.decodeAudioData(await r.arrayBuffer());
      }));
      this.drums = out;
    } catch (e) { console.warn('[jmc] 鼓声录音没载入，改用合成鼓', e); }
  }

  async _loadFx() {   // 一个没载入只是那一种退回合成或不响，不影响别的
    const c = this.ctx, out = {};
    await Promise.all(Object.entries(FX).map(async ([k, f]) => {
      try {
        const r = await fetch(new URL(`../audio/${f}.ogg`, import.meta.url)); if (!r.ok) throw new Error(f + ' ' + r.status);
        out[k] = await c.decodeAudioData(await r.arrayBuffer());
      } catch (e) { console.warn('[jmc] 音效没载入：', f, e); }
    }));
    this.fx = out; this._ambience();
  }
  // 湖面的水声一直轻轻铺着（60 秒的无缝循环，从随机位置开始）
  _ambience() {
    if (!this.fx.lake || this.amb || !this.ctx) return;
    const c = this.ctx, s = c.createBufferSource(), g = c.createGain();
    s.buffer = this.fx.lake; s.loop = true; g.gain.value = 0.22;
    s.connect(g); g.connect(this.master); s.start(c.currentTime + 0.05, Math.random() * 30);
    this.amb = { s, g };
  }
  // 放一段录音：t 音频时刻；offset/dur 只放其中一段（结尾 0.15 秒淡出，不咔哒）
  _play(buf, t, { gain = 1, pan = 0, rate = 1, wet = 0.2, offset = 0, dur = 0 } = {}) {
    const c = this.ctx, s = c.createBufferSource(), g = c.createGain(), p = c.createStereoPanner();
    s.buffer = buf; s.playbackRate.value = rate; g.gain.value = gain; p.pan.value = pan;
    s.connect(g); g.connect(p); p.connect(this.master);
    if (wet) { const w = c.createGain(); w.gain.value = wet; p.connect(w); w.connect(this.verb); }
    if (dur) { const end = t + dur / rate; g.gain.setValueAtTime(gain, end - 0.15); g.gain.linearRampToValueAtTime(0, end); s.start(t, offset, dur); }
    else s.start(t, offset);
    return s;
  }

  // ---------- 时钟 ----------
  // 页面时钟（performance.now，秒）→ 音频时钟。音频线程按块推进，直接读 currentTime 每帧会抖十几毫秒，
  // 所以取近 30 帧的中位数；比赛开始后锁定，整场用同一个换算，鼓点间隔才稳。
  track() {
    const c = this.ctx; if (!c || c.state !== 'running' || this.locked) return;
    const ts = c.getOutputTimestamp ? c.getOutputTimestamp() : null;
    const o = ts && ts.performanceTime > 0 && ts.contextTime > 0
      ? ts.contextTime - ts.performanceTime / 1000 // 这一刻从喇叭出来的是哪个音频时刻：已含输出延迟
      : c.currentTime - performance.now() / 1000 - (c.outputLatency || 0) - (c.baseLatency || 0);
    const h = this.offs; h.push(o); if (h.length > 30) h.shift();
    const s = [...h].sort((a, b) => a - b); this.off = s[s.length >> 1];
  }
  lock(on = true) { this.locked = false; this.track(); this.locked = on; }
  at(t) { if (this.off === null) this.track(); return t + (this.off ?? 0) - LOOKAHEAD; } // 想在页面时刻 t 听到，就排在 at(t)

  _room(sec) {
    // 湖上的回响：岸边楼阁、邻船的几道早期反射，加一条越往后越闷的尾音
    const c = this.ctx, sr = c.sampleRate, n = Math.floor(sr * sec), b = c.createBuffer(2, n, sr);
    for (let ch = 0; ch < 2; ch++) {
      const d = b.getChannelData(ch); let lp = 0;
      for (let i = 0; i < n; i++) {
        const t = i / sr, a = Math.min(0.97, 0.2 + t * 1.6); // 一阶低通，系数随时间变大：高频衰减得快
        lp = lp * a + (Math.random() * 2 - 1) * (1 - a);
        d[i] = lp * Math.sqrt((1 + a) / (1 - a)) * 0.55 * Math.exp(-t * 4.6) * Math.min(1, t / 0.02);
      }
      for (const [t, g, w] of [[0.011, 0.5, 0.002], [0.023, 0.32, 0.003], [0.047, 0.25, 0.005], [0.13, 0.2, 0.012], [0.21, 0.12, 0.02]]) {
        const i0 = Math.floor((t + ch * 0.0017) * sr), m = Math.floor(w * sr); // 两声道错开一点，听着宽
        for (let j = 0; j < m && i0 + j < n; j++) d[i0 + j] += (Math.random() * 2 - 1) * g * Math.exp(-j / (m * 0.35));
      }
    }
    return b;
  }
  _osc(type, f, t, dur, vol, { f2, wet = 0.2 } = {}) {
    const c = this.ctx, o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.setValueAtTime(f, t); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.005); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(this.master); if (wet) { const w = c.createGain(); w.gain.value = wet; g.connect(w); w.connect(this.verb); }
    o.start(t); o.stop(t + dur + 0.05);
  }
  _burst(t, dur, vol, { type = 'lowpass', f = 800, q = 1, wet = 0.2 } = {}) {
    const c = this.ctx, s = c.createBufferSource(), fl = c.createBiquadFilter(), g = c.createGain();
    s.buffer = this.noise; fl.type = type; fl.frequency.value = f; fl.Q.value = q;
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(fl); fl.connect(g); g.connect(this.master); if (wet) { const w = c.createGain(); w.gain.value = wet; g.connect(w); w.connect(this.verb); }
    s.start(t, Math.random()); s.stop(t + dur + 0.05);
  }

  // 一下鼓。at = 音频时刻（用 at() 换算）；hit = drumplan.strike() 给的这一下：力度 vel、落点 lat/edge
  // space = { pan, gain }：这条船在画面里的左右与远近
  drum(at, hit = { vel: 0.8 }, team = 0, space = {}) {
    if (!this.ok) return;
    const v = hit.vel ?? 0.8;
    if (!this.drums) { this._synthDrum(Math.max(at, this.now), v); return; }
    const c = this.ctx;
    // 选录音：鼓心/鼓边看落点；重/轻看力度，交界处带点随机，两种都会出现
    const key = (hit.edge ? 'e' : 'c') + (v + (Math.random() - 0.5) * 0.16 > 0.86 ? 'l' : 's');
    const rate = TUNE[team] * (1 + gauss() * 0.006);
    const t = Math.max(at - PRE / rate, c.currentTime);
    const src = c.createBufferSource(); src.buffer = this.drums[key];
    // 打得越重，鼓皮那一瞬绷得越紧：开头音高略高，几十毫秒内落回
    src.playbackRate.setValueAtTime(rate * (1 + 0.022 * v * v), t); src.playbackRate.setTargetAtTime(rate, t + 0.003, 0.045);
    // 音色：力度越大越亮；离鼓心越远越亮；鼓腔共鸣每一下也略不同
    const body = c.createBiquadFilter(); body.type = 'peaking'; body.frequency.value = 160 + 120 * Math.random(); body.Q.value = 1.3; body.gain.value = gauss() * 1.6;
    const air = c.createBiquadFilter(); air.type = 'highshelf'; air.frequency.value = 2200;
    air.gain.value = Math.max(-8, Math.min(6, (v - 0.85) * 20 + Math.abs(hit.lat || 0) * 25 + gauss() * 1.0));
    const g = c.createGain(); g.gain.value = 0.5 * Math.pow(v, 1.6) * (1 + gauss() * 0.04) * (space.gain ?? 1);
    const pan = c.createStereoPanner(); pan.pan.value = space.pan ?? 0;
    const w = c.createGain(); w.gain.value = 0.22;
    src.connect(body); body.connect(air); air.connect(g); g.connect(pan); pan.connect(this.master); pan.connect(w); w.connect(this.verb);
    src.start(t);
    this.pend = this.pend.filter((p) => p.t > c.currentTime); this.pend.push({ src, t });
  }
  hush() { // 比赛结束：已经排好、还没响的鼓点取消
    if (!this.ctx) return; const now = this.ctx.currentTime;
    for (const p of this.pend) if (p.t > now + 0.005) p.src.stop();
    this.pend = [];
  }
  _synthDrum(t, accent) { // 录音没载入时的替补
    this._osc('sine', 120, t, 0.6, 1.1 * accent, { f2: 52, wet: 0.3 });
    this._osc('triangle', 240, t, 0.12, 0.2 * accent, { f2: 110 });
    this._burst(t, 0.06, 0.45 * accent, { f: 900 });
  }
  gong(at, vol = 0.5) {
    if (!this.ok) return; const t = Math.max(at || 0, this.now);
    if (this.fx.gong) { this._play(this.fx.gong, t, { gain: vol * 1.25, rate: 0.98 + Math.random() * 0.04, wet: 0.35 }); return; }   // 录音开头就是击打那一下（裁掉了前面的静音），踩得准拍子
    [[196, 1, 3.2], [262, 0.6, 2.6], [415, 0.4, 2], [588, 0.25, 1.4], [831, 0.15, 1]].forEach(([f, a, d]) => this._osc('sine', f, t, d, vol * a, { f2: f * 0.985, wet: 0.5 }));
    this._burst(t, 0.4, 0.25 * vol, { type: 'bandpass', f: 2400, q: 0.8, wet: 0.5 });
  }
  // 一位桨手这一桨的入水（kind 'catch'）或出水（'exit'）声。at = 音频时刻；e 见 water-synth.js（声像、远近、桨手的嗓子、力度）
  paddle(at, e) {
    if (!this.ok) return;
    const c = this.ctx, ev = { kind: e.kind, t: Math.max(at, c.currentTime), gain: e.gain, pan: e.pan, lp: e.lp, size: e.size, depth: e.depth,
      bright: e.bright, power: e.power, mess: e.mess, seed: (Math.random() * 4294967296) >>> 0 };
    if (this.water) { this.water.port.postMessage(ev); return; }
    // 没有 AudioWorklet（不是 https / localhost 打开的页面）：在主线程把这一声算成一段音频再放
    const syn = (this.wsyn ??= new WaterSynth(c.sampleRate)), n = Math.round(c.sampleRate * 0.9), b = c.createBuffer(2, n, c.sampleRate);
    syn.add({ ...ev, frame: 0 }); const L = b.getChannelData(0), R = b.getChannelData(1);
    for (let f = 0; f < n && (f === 0 || syn.busy); f += 128) syn.render(L.subarray(f, f + 128), R.subarray(f, f + 128), f, Math.min(128, n - f));
    syn.clear();   // 超出 0.9 秒的尾巴丢掉（几乎没有）
    const s = c.createBufferSource(); s.buffer = b; const w = c.createGain(); w.gain.value = 0.3;
    s.connect(this.master); s.connect(w); w.connect(this.verb); s.start(ev.t);
  }
  splash(vol = 0.3) { if (!this.ok) return; const t = this.now; this._burst(t, 0.22, vol, { type: 'bandpass', f: 1500 + Math.random() * 900, q: 0.7, wet: 0.15 }); }
  // 冲线：岸上一片欢呼，再放几挂鞭炮（左右各处，一挂接一挂）
  cheer() {
    if (!this.ok) return; const t = this.now;
    if (this.fx.roar) {
      this._play(this.fx.roar, t, { gain: 0.6, wet: 0.25 });
      if (this.fx.cracker) for (const [d, pan] of [[0.35, -0.6], [0.95, 0.55], [1.55, -0.15], [2.3, 0.4]]) this._play(this.fx.cracker, t + d + Math.random() * 0.15, { gain: 0.3, pan, rate: 0.9 + Math.random() * 0.2, wet: 0.3 });
      return;
    }
    for (let i = 0; i < 14; i++) this._burst(t + i * 0.07, 0.6, 0.12, { type: 'bandpass', f: 500 + Math.random() * 1600, q: 2, wet: 0.4 });
  }
  // 开赛那声锣后，岸上叫一声好（没录音就不响）
  go(at) { if (this.ok && this.fx.go) this._play(this.fx.go, Math.max(at || 0, this.now) + 0.35, { gain: 0.32, wet: 0.3 }); }
  // 一朵烟花：pan 画面里的左右，gain 远近，delay 声音从那儿传过来要多久（秒）
  firework({ pan = 0, gain = 0.5, delay = 0 } = {}) {
    if (!this.ok || !this.fx.fw) return;
    const [offset, dur] = FW_AT[(Math.random() * FW_AT.length) | 0];
    this._play(this.fx.fw, this.now + delay, { gain: gain * 0.75, pan, rate: 0.92 + Math.random() * 0.16, wet: 0.35, offset, dur });
  }
  tick() { if (!this.ok) return; this._osc('square', 1320, this.now, 0.05, 0.08, { wet: 0 }); }

  // ---------- 舷外马达 ----------
  _spaced(node, space = {}, wet = 0.12) {   // 节点 → 左右声像 → 总线（再送一点回响）；返回声像节点
    const c = this.ctx, pan = c.createStereoPanner(); pan.pan.value = space.pan ?? 0;
    node.connect(pan); pan.connect(this.master);
    if (wet) { const w = c.createGain(); w.gain.value = wet; pan.connect(w); w.connect(this.verb); }
    return pan;
  }
  // 一台马达：返回 { set(rpm, load, gain, pan), stop() }。set 每帧调，数值会平滑过渡
  engine(space = {}) {
    const dummy = { set() {}, stop() {} };
    if (!this.ok || !this.engineReady) return dummy;
    const c = this.ctx, node = new AudioWorkletNode(c, 'jmc-engine', { outputChannelCount: [1] }), pan = this._spaced(node, space, 0.14);
    const p = (n) => node.parameters.get(n), t = () => c.currentTime;
    p('rpm').setValueAtTime(320, t()); p('rpm').setTargetAtTime(2600, t() + 0.02, 0.05); p('rpm').setTargetAtTime(1150, t() + 0.3, 0.12);   // 着车：先轰一下再落到怠速
    p('load').setValueAtTime(0.9, t()); p('load').setTargetAtTime(0.25, t() + 0.3, 0.1); p('gain').setValueAtTime(space.gain ?? 0.5, t());
    let dead = false, hold = t() + 0.5;
    return {
      set(rpm, load, gain, panV) {
        if (dead || t() < hold) return;
        p('rpm').setTargetAtTime(rpm, t(), 0.08); p('load').setTargetAtTime(load, t(), 0.06); p('gain').setTargetAtTime(gain, t(), 0.1); pan.pan.setTargetAtTime(panV, t(), 0.1);
      },
      stop() {   // 熄火：转速掉下去，突突两下没了
        if (dead) return; dead = true; const s = t();
        p('rpm').cancelScheduledValues(s); p('rpm').setTargetAtTime(380, s, 0.18); p('miss').setTargetAtTime(0.6, s + 0.25, 0.1);
        p('gain').cancelScheduledValues(s); p('gain').setTargetAtTime(0, s + 0.35, 0.12);
        setTimeout(() => { node.port.postMessage('end'); setTimeout(() => { node.disconnect(); pan.disconnect(); }, 400); }, 1400);
      },
    };
  }
  // 拉一下启动绳：绳子刷地抽出来（带通噪声往上扫）+ 棘轮咔咔声
  pull(space = {}) {
    if (!this.ok) return;
    const c = this.ctx, t = c.currentTime, n = Math.floor(c.sampleRate * 0.32), b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
    let tc = 0.004, gap = 0.028;
    while (tc < 0.26) { const i0 = Math.floor(tc * c.sampleRate); for (let j = 0; j < 90 && i0 + j < n; j++) d[i0 + j] += (Math.random() * 2 - 1) * Math.exp(-j / 18) * 0.9; tc += gap; gap = Math.max(0.007, gap * 0.8); }
    for (let i = 0; i < n; i++) { const u = i / n; d[i] += (Math.random() * 2 - 1) * 0.35 * Math.sin(Math.PI * Math.min(1, u * 1.4)) ** 2; }
    const s = c.createBufferSource(); s.buffer = b; s.playbackRate.value = 0.95 + Math.random() * 0.1;
    const f = c.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = 1.1; f.frequency.setValueAtTime(500, t); f.frequency.exponentialRampToValueAtTime(2600, t + 0.2);
    const g = c.createGain(); g.gain.value = 0.55 * (space.gain ?? 1);
    s.connect(f); f.connect(g); this._spaced(g, space, 0.06); s.start(t); s.stop(t + 0.35);
  }
  // 没打着：咳两三下就停
  sputter(space = {}) {
    if (!this.ok || !this.engineReady) return;
    const c = this.ctx, node = new AudioWorkletNode(c, 'jmc-engine', { outputChannelCount: [1] }), pan = this._spaced(node, space, 0.12), t = c.currentTime;
    const p = (n) => node.parameters.get(n);
    p('rpm').setValueAtTime(520 + Math.random() * 200, t); p('rpm').setTargetAtTime(260, t + 0.15, 0.15); p('miss').setValueAtTime(0.35, t); p('load').setValueAtTime(0.7, t);
    p('gain').setValueAtTime(0, t); p('gain').linearRampToValueAtTime(0.7 * (space.gain ?? 1), t + 0.03); p('gain').setTargetAtTime(0, t + 0.3, 0.12);
    setTimeout(() => { node.port.postMessage('end'); setTimeout(() => { node.disconnect(); pan.disconnect(); }, 300); }, 900);
  }
}
