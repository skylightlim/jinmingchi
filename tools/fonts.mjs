// 裁剪字体：只保留页面和脚本里用到的字（与《裂盏》同款字体）。改了文字后运行 npm run fonts。
// 需要 pyftsubset（fonttools）；默认借用 qiyu-wusheng 里装好的那份。
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, readdirSync, existsSync } from 'node:fs';
const R = new URL('..', import.meta.url).pathname;
const py = process.env.PYFTSUBSET || [R + '../qiyu-wusheng/.venv-tools/bin/pyftsubset'].find(existsSync) || 'pyftsubset';
const text = ['index.html', 'row.html', ...readdirSync(R + 'src').map((f) => 'src/' + f)].map((f) => readFileSync(R + f, 'utf8')).join('');
const ascii = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join('');
const chars = [...new Set(text + ascii + '，。！？、；：“”‘’（）《》「」【】—…·零一二三四五六七八九十')].filter((c) => c >= ' ').join('');
writeFileSync(R + 'fonts/chars.txt', chars);
const SRC = [
  ['QY Title', 400, 'title', process.env.TITLE_TTF || R + '../qiyu-wusheng-ce/fonts/src/MaShanZheng-Regular.ttf'],
  ['QY Song', 700, 'song', '/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc', '2'],
];
let css = '';
for (const [fam, wt, name, src, num] of SRC) {
  if (!existsSync(src)) { console.warn('缺字体源文件，跳过：', src); continue; }
  execFileSync(py, [src, `--text-file=${R}fonts/chars.txt`, '--flavor=woff2', `--output-file=${R}fonts/${name}.woff2`, '--layout-features=', ...(num ? [`--font-number=${num}`] : [])], { stdio: ['ignore', 'ignore', 'inherit'] });
  css += `@font-face{font-family:"${fam}";font-weight:${wt};font-display:block;src:url(./${name}.woff2) format("woff2")}\n`;
}
writeFileSync(R + 'fonts/fonts.css', css);
console.log(chars.length, 'glyphs');
