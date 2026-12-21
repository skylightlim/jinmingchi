// 鼓手每一拍怎么打：哪只槌、落在鼓面哪儿、多重。
// 大屏的鼓声（audio.js）与鼓手的手、鼓面的亮光（scene3d.js）都照这一份来，所以看到哪儿落槌、就从哪儿亮起，听到的也是那一下该有的声音。
// 只由（船，第几拍）算出，不存状态。k 从 0 起是比赛的拍，倒数时是 -3、-2、-1。

// 可复现的随机数 0..1
function rnd(team, k, salt) {
  let h = Math.imul(team + 1, 0x9e3779b1) ^ Math.imul(k + 4096, 0x85ebca6b) ^ Math.imul(salt + 1, 0xc2b2ae35);
  h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 12; h = Math.imul(h, 0x297a2d39); h ^= h >>> 15;
  return (h >>> 0) / 4294967296;
}

export function strike(team, k) {
  const stick = ((k % 2) + 2) % 2 ? 'R' : 'L'; // 左右槌轮流：偶数拍左槌（与 Drummer.Drum 动作一致）
  const count = k < 0, accent = !count && k % 4 === 0; // 每四拍一个重拍
  const edge = !count && !accent && rnd(team, k, 1) < 0.14; // 偶尔偏到鼓边：声音更亮、更短
  const out = stick === 'L' ? 1 : -1; // 「往外」= 这只槌自己那一侧
  const g = (rnd(team, k, 2) + rnd(team, k, 3) + rnd(team, k, 4) - 1.5) * 2; // 近似正态，标准差约 1
  // 横向偏移（米，鼓手的左为正），相对这只槌平常的落点（离鼓心约 5 cm）
  const lat = edge ? out * (0.07 + 0.035 * rnd(team, k, 5)) : Math.max(-0.035, Math.min(0.035, g * 0.016));
  const vel = (count ? 0.74 : accent ? 1 : 0.8) * (0.92 + 0.14 * rnd(team, k, 6));
  return { stick, lat, vel, edge, accent, u: rnd(team, k, 7) };
}
