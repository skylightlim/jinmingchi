// 桨的水声：音频线程里跑 water-synth.js。主线程发 { kind: 'catch' | 'exit', t: 音频时刻（秒）, gain, pan, lp, size, depth, bright, power, mess, seed }，
// 按采样精确地在那一刻开始；输出立体声（每一声自带左右声像）。
import { WaterSynth } from './water-synth.js';
class Water extends AudioWorkletProcessor {
  constructor() {
    super(); this.syn = new WaterSynth(sampleRate);
    this.port.onmessage = (e) => { const d = e.data; if (d && d.kind) { d.frame = Math.max(currentFrame, Math.round(d.t * sampleRate)); this.syn.add(d); } };
  }
  process(_, outs) { const o = outs[0]; this.syn.render(o[0], o[1] || o[0], currentFrame, o[0].length); return true; }
}
registerProcessor('jmc-water', Water);
