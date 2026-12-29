import { Color } from 'three';

// 按参考图的配色成套选择上衣、下裳和缘边。岸边和市集用同一套染色。
const sets = rows => rows.map(row => row.split(' ').map(hex => new Color('#' + hex)));
const robes = sets([
  'a6c8ac 394b45 1e5354', 'e4bf91 735449 543233', 'bc4029 504039 392729',
  '865280 453e56 532850', '99ac80 495c48 e0bc80', '556f71 46453c dec58e',
  'cf7034 664030 f1d9ac', 'ece1c9 5c6b69 335c62', '63819a 303d53 e1ceb0',
]);
const coats = sets([
  'f2e4ca 88b5ab 235b5b', 'ede5ce 9cabba 55434a', 'ecd5c9 a85b55 763946',
  'bfdad1 4d847f f7e7ca', 'e4cfaf a65342 684047', 'ded8e8 726384 544770',
  'bad2da e6c89e 435772', 'e8e2d9 859d8a 314e50',
]);
const short = sets([
  'bd503d 503038 e8ba78', 'd99444 48433c 704136', '81ae98 394f4a e8dcbc',
  '6293af 30445a e2cdac', 'df9a91 663a44 953b3a', 'ede2c7 42515e 276969',
]);

export function songColors(kind, random) {
  const options = kind === 'Lady' ? coats : kind === 'Boy' || kind === 'Girl' ? short : robes;
  const [tunic, pants, accent] = options[Math.floor(random() * options.length)];
  // 保持三次抽样，站位和动作种子稳定。让同色衣服有轻微深浅变化。
  const dye = .88 + random() * .18;
  const hem = .84 + random() * .2;
  return { Tunic: tunic.clone().multiplyScalar(dye), Pants: pants, Accent: accent.clone().multiplyScalar(hem) };
}
