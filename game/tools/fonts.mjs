// 裁剪字体：只保留页面和脚本里用到的字（与《裂盏》同款字体）。改了文字后运行 npm run fonts。
// 需要 pyftsubset（fonttools）；默认借用 qiyu-wusheng 里装好的那份。
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync, readdirSync, existsSync } from 'node:fs';
const R = new URL('..', import.meta.url).pathname;
const py = process.env.PYFTSUBSET || [R + '../../qiyu-wusheng/.venv-tools/bin/pyftsubset'].find(existsSync) || 'pyftsubset';
const text = [...(existsSync(R + 'index.html') ? ['index.html'] : []), 'row.html', ...readdirSync(R + 'src').map((f) => 'src/' + f)].map((f) => readFileSync(R + f, 'utf8')).join('');
const ascii = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join('');
const chars = [...new Set(text + ascii + '，。！？、；：“”‘’（）《》「」【】—…·零一二三四五六七八九十')].filter((c) => c >= ' ').join('');
if (existsSync(R + 'index.html')) writeFileSync(R + 'fonts/chars.txt', chars);
const SRC = [
  ['QY Title', 400, 'title', process.env.TITLE_TTF || R + '../../qiyu-wusheng-ce/fonts/src/MaShanZheng-Regular.ttf'],
  ['QY Song', 700, 'song', '/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc', '2'],
];
let css = '';
const WEB = existsSync(R + 'index.html');          // 旧网页版的大屏不在这个文件夹里：它的两份大字体留着不动
if (WEB) for (const [fam, wt, name, src, num] of SRC) {
  if (!existsSync(src)) { console.warn('缺字体源文件，跳过：', src); continue; }
  execFileSync(py, [src, `--text-file=${R}fonts/chars.txt`, '--flavor=woff2', `--output-file=${R}fonts/${name}.woff2`, '--layout-features=', ...(num ? [`--font-number=${num}`] : [])], { stdio: ['ignore', 'ignore', 'inherit'] });
  css += `@font-face{font-family:"${fam}";font-weight:${wt};font-display:block;src:url(./${name}.woff2) format("woff2")}\n`;
}
if (WEB) writeFileSync(R + 'fonts/fonts.css', css);
// 手机页单独一份：只有手机上出现的字，小得多，用流量也快
const own = [...new Set(['row.html', 'src/phone.js', 'src/rules.js', 'src/net.js', 'phone.css'].map((f) => readFileSync(R + f, 'utf8').replace(/\/\*[\s\S]*?\*\/|(^|\s)\/\/.*$/gm, '')).join('') + ascii + '，。！？：…·「」零一二三四')].filter((c) => c >= ' ').join(''); let small = '';
for (const [fam, wt, name, src, num] of SRC) { if (!existsSync(src)) continue; execFileSync(py, [src, `--text=${own}`, '--flavor=woff2', `--output-file=${R}fonts/${name}-phone.woff2`, '--layout-features=', ...(num ? [`--font-number=${num}`] : [])], { stdio: ['ignore', 'ignore', 'inherit'] }); small += `@font-face{font-family:"${fam}";font-weight:${wt};font-display:block;src:url(./${name}-phone.woff2) format("woff2")}\n`; }
writeFileSync(R + 'fonts/phone.css', small);
console.log(WEB ? chars.length : own.length, 'glyphs');
