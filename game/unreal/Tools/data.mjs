// 给 Unreal 版准备散文件（不用进编辑器导入，程序直接读）：
//   Content/Data/audio/*.pcm   48 kHz 双声道 16 位，从 ../audio 转来（混音器自己放）
//   Content/Data/fonts/*       标题、宋体、等宽三款字，只留用得到的字（SIL OFL，许可见 fonts/OFL-*.txt）
// 用法：node unreal/Tools/data.mjs（要 ffmpeg；字体要 pyftsubset，默认借 ../qiyu-wusheng 里装好的那份）
import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
const R = new URL('../..', import.meta.url).pathname, OUT = R + 'unreal/Content/Data/';
mkdirSync(OUT + 'audio', { recursive: true }); mkdirSync(OUT + 'fonts', { recursive: true });
let total = 0; for (const f of readdirSync(R + 'audio').filter((x) => /\.(wav|opus|ogg|mp3|m4a|webm)$/.test(x))) { const o = OUT + 'audio/' + f.replace(/\.\w+$/, '.pcm'); execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', R + 'audio/' + f, '-f', 's16le', '-ar', '48000', '-ac', '2', o]); total += statSync(o).size; }
console.log('声音', (total / 1e6).toFixed(1), 'MB');
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(d + e.name + '/') : [d + e.name])), src = walk(R + 'unreal/Source/').filter((f) => /\.(cpp|h)$/.test(f)).map((f) => readFileSync(f, 'utf8')).join('');
const strings = (src.match(/"(?:[^"\\\n]|\\.)*"/g) || []).join(''), ascii = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join(''), chars = [...new Set(strings + ascii + '，。！？、；：①②（）%·●—…零一二三四五六七八九十')].filter((c) => c >= ' ').sort().join('');
const list = tmpdir() + `/jmc-chars-${process.pid}.txt`; writeFileSync(list, chars);
const py = process.env.PYFTSUBSET || [R + '../qiyu-wusheng/.venv-tools/bin/pyftsubset'].find(existsSync) || 'pyftsubset', mono = String(execFileSync('fc-match', ['-f', '%{file}', 'JetBrains Mono:style=Regular'])).trim();
for (const [file, out, num] of [[process.env.TITLE_TTF || R + '../qiyu-wusheng-ce/fonts/src/MaShanZheng-Regular.ttf', 'Title.ttf'], ['/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc', 'Song.otf', '2'], [mono, 'Mono.ttf']]) {
  if (!existsSync(file)) { console.warn('缺字体源文件，跳过：', file); continue; }
  execFileSync(py, [file, `--text-file=${list}`, `--output-file=${OUT}fonts/${out}`, '--layout-features=', '--notdef-outline', ...(num ? [`--font-number=${num}`] : [])], { stdio: ['ignore', 'ignore', 'inherit'] }); console.log(out, (statSync(OUT + 'fonts/' + out).size / 1024).toFixed(0), 'KB');
}
console.log([...chars].length, '个字；等宽：' + mono);
