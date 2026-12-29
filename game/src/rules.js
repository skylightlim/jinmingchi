// 大屏与手机共用的规则：鼓点时刻、划桨判定。两边算法一致，手机才能当场说“准”。
// 时间单位都是秒，用大屏的时钟（手机靠对时换算）。

export const CFG = {
  SEATS: 4,          // 每条船最多几人
  LEN: 100,          // 赛道长度
  LIMIT: 60,         // 最长秒数，到点比谁远
  COUNT: 3,          // 倒数秒数（“三、二、一”之后第一声鼓就开划）
  BPM0: 64, BPM1: 96, BPM_STEP: 0.55, // 鼓点由慢到快
  BASE: 1.8,         // 全队每拍都“准”时一拍前进多少
  SYNC: [0, 0.12, 0.28, 0.36, 0.4], // 全队同一拍都划到，按人数给的加成
  PERFECT: 0.12, GOOD: 0.25,         // 误差多少秒内算“准”“好”
  LAG: 0.06,         // 手机测到的峰值通常略晚于鼓点，判定时往前挪
  PACER: 0.72,       // 只有一队时陪跑官船每拍的平均力
  RESULT: 9,         // 结果页停留秒数
};

// 第 k 拍（从 0 起）距开划的秒数
const cache = [0];
export function beatAt(k) {
  while (cache.length <= k) {
    const j = cache.length - 1, bpm = Math.min(CFG.BPM1, CFG.BPM0 + j * CFG.BPM_STEP);
    cache.push(cache[j] + 60 / bpm);
  }
  return cache[k];
}

// 相对开划的时刻 t → 最近的一拍及误差（负 = 早）
export function nearestBeat(t) {
  if (t < -0.5) return null;
  let k = 0;
  while (beatAt(k + 1) <= t) k++;
  const a = t - beatAt(k), b = t - beatAt(k + 1);
  return Math.abs(a) <= Math.abs(b) ? { k, err: a } : { k: k + 1, err: b };
}

// 一桨的得分：时机 × 力度；返回 { v, grade }
export function judge(err, power) {
  const e = Math.abs(err);
  const grade = e <= CFG.PERFECT ? 'perfect' : e <= CFG.GOOD ? 'good' : 'off';
  const timing = grade === 'perfect' ? 1 : grade === 'good' ? 0.75 : 0.35;
  return { v: timing * (0.6 + 0.4 * Math.max(0, Math.min(1, power))), grade };
}

export const GRADE_TEXT = { perfect: '准', good: '好', off: '乱' };
export const TEAMS = [
  { name: '赤龙', short: '赤', color: '#e0472f', light: '#ff8a6b', dark: '#7a1d10' },
  { name: '青龙', short: '青', color: '#1f9e93', light: '#7fe3d6', dark: '#0b4a45' },
  { name: '金龙', short: '金', color: '#d19a1e', light: '#ffd36b', dark: '#6e4a08' }, // 第三条船：大屏网址加 ?boats=3
];
