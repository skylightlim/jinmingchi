// 真手机页对 C++ 的大屏：本机起网页 + 中转（tools/relay.mjs，和 npm run booth 用的是同一份），
// 无界面的 Chromium 开三张 row.html 当三台手机，上船、准备、跟着鼓点点「划」，打完一场再来一轮。
// --drum：真鼓（runner 假装有人在麦克风前打鼓）。RUN=别处编好的 runner
// 用法：node unreal/Tests/phones.mjs [--quick]      --quick：打完一场就停（约 50 秒），不等船开回来再来一轮。录声音：WAV=出.wav node …
import http from 'node:http';
import { spawn } from 'node:child_process';
import { readFile, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { relay } from '../../tools/relay.mjs';

const ROOT = fileURLToPath(new URL('../..', import.meta.url)), QUICK = process.argv.includes('--quick'), RUN = process.env.RUN || ROOT + 'unreal/Tests/build/runner', DRUM = process.argv.includes('--drum'), CHROME = process.env.CHROME || '/usr/bin/chromium', ROOM = 'E2E42';
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms)), MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2' };
let fail = 0; const OK = (n, c, d = '') => { console.log(`${c ? '✓' : '✗'} ${n}${c ? '' : '  ' + d}`); if (!c) fail++; };
const srv = http.createServer(async (q, r) => { try { const p = normalize(new URL(q.url, 'http://x').pathname); if (!/^\/(row\.html|phone\.css|(src|vendor|fonts|phone)\/.+)$/.test(p)) throw 0; r.writeHead(200, { 'Content-Type': MIME[extname(p)] || 'application/octet-stream' }).end(await readFile(join(ROOT, p))); } catch { r.writeHead(404).end(); } });
srv.on('upgrade', relay); await new Promise((ok) => srv.listen(0, '127.0.0.1', ok)); const port = srv.address().port;

const log = [], args = ['--room', ROOM, '--url', `ws://127.0.0.1:${port}/mqtt`, '--seconds', QUICK ? '62' : '170', '--demo', '0', '--root', ROOT, ...(DRUM ? ['--drum', 'real'] : [])]; if (process.env.WAV) args.push('--wav', process.env.WAV);
const run = spawn(RUN, args, { stdio: ['ignore', 'pipe', 'inherit'] }); let buf = '';
run.stdout.on('data', (d) => { buf += d; let k; while ((k = buf.indexOf('\n')) >= 0) { log.push(JSON.parse(buf.slice(0, k))); buf = buf.slice(k + 1); } });
const seen = async (f, sec, from = 0) => { const end = Date.now() + sec * 1000; while (Date.now() < end) { const i = log.findIndex((e, j) => j >= from && f(e)); if (i >= 0) return [log[i], i]; await sleep(30); } return [null, log.length]; };

const dir = await mkdtemp(join(tmpdir(), 'jmc-phones-')), br = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--mute-audio', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((ok, no) => { let s = ''; br.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); br.on('exit', () => no(new Error('浏览器没起来'))); }); process.on('exit', () => { br.kill(); run.kill(); });
const ws = new WebSocket(wsUrl); await new Promise((ok) => { ws.onopen = ok; }); let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } };
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { const n = ++id; wait.set(n, (m) => (m.error ? no(new Error(method + ' ' + m.error.message)) : ok(m.result))); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
class Phone {
  async open(team, n) {
    this.team = team; const { browserContextId } = await cdp('Target.createBrowserContext'), { targetId } = await cdp('Target.createTarget', { url: `http://127.0.0.1:${port}/row.html?r=${ROOM}&b=3&debug=1`, browserContextId, width: 412, height: 915 });
    this.s = (await cdp('Target.attachToTarget', { targetId, flatten: true })).sessionId; this.n = n; return this;
  }
  async ev(x) { const r = await cdp('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true }, this.s); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; }
  async until(x, sec = 10) { const end = Date.now() + sec * 1000; let v; while (Date.now() < end) { try { v = await this.ev(x); if (v) return v; } catch { /* 页面还没好 */ } await sleep(40); } throw new Error(`手机 ${this.n} 等不到：${x}（现在是 ${await this.ev('document.body.dataset.s').catch(() => '?')}）`); }
}
try {
  const [on] = await seen((e) => e.ev === 'net' && e.online, 8); OK('大屏：连上中转', !!on);
  const P = await Promise.all([0, 0, 1].map((t, i) => new Phone().open(t, i + 1)));
  await Promise.all(P.map((p) => p.until(`document.body.dataset.s === 'pick'`))); OK('手机：扫码进来，看得到两条船', true);
  await Promise.all(P.map((p) => p.ev(`document.querySelector('.team[data-team="${p.team}"]').click()`)));
  await Promise.all(P.map((p) => p.until(`document.body.dataset.s === 'seat'`)));
  const names = await Promise.all(P.map((p) => p.ev(`document.querySelector('#seatName').textContent`))); OK('手机：上了船，座位对', names.filter((x) => x.startsWith('赤龙')).length === 2 && names.some((x) => x === '青龙 · 一号桨'), names.join('，'));
  await Promise.all(P.map((p) => p.until(`document.body.classList.contains('tapmode')`))); await sleep(1500);
  const E = log[0].epoch, off = await Promise.all(P.map((p) => p.ev(`[__jmc.offset, performance.timeOrigin / 1000]`))), errs = off.map(([o, origin]) => Math.abs(o - (origin - E)) * 1000);
  OK('对时：三台手机和大屏的钟差不到 8 毫秒', errs.every((e) => e < 8), errs.map((e) => e.toFixed(1)).join(' '));
  // 每台手机照自己算的鼓点点「划」（第三台有点手抖）
  await Promise.all(P.map((p, i) => p.ev(`(async () => { const beatAt = ${DRUM ? '(k) => 0.1 + 0.8 * k + 0.06 * Math.sin(1.7 * k)' : `(await import('./src/rules.js')).beatAt`}; let k = 0, race = -1, j = 0; const tap = document.querySelector('#tap'); window.__grades = []; new MutationObserver(() => { const x = document.querySelector('#grade').textContent; if (x) window.__grades.push(x); }).observe(document.querySelector('#grade'), { childList: true });
    setInterval(() => { const { st, offset } = __jmc; if (!st || offset == null) return; if (st.race !== race) { race = st.race; k = 0; } if (st.ph !== 'race') return; const rel = performance.now() / 1000 + offset - st.t0;
      if (rel >= beatAt(k) + j) { tap.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); k++; while (beatAt(k) < rel) k++; j = ${i === 2 ? '(Math.random() - .3) * .3' : '0'}; } }, 4); })()`)));
  const mark = log.length; for (const p of P) await p.ev(`document.querySelector('#ready').click()`);
  const [cnt, ci] = await seen((e) => e.ev === 'phase' && e.ph === 'count', 6, mark); OK('都点了准备：大屏开始倒数', !!cnt);
  await P[0].until(`document.body.dataset.s === 'race'`, 5); const [, ri] = await seen((e) => e.ph === 'race', 6, ci); OK('手机：跟着进了比赛画面', ri < log.length);
  const [res, si] = await seen((e) => e.ph === 'result', 70, ri); OK('比赛：分出胜负', !!res && res.win >= 0, JSON.stringify(res));
  await Promise.all(P.map((p) => p.until(`document.body.dataset.s === 'res'`, 5)));
  const G = await Promise.all(P.map((p) => p.ev(`({ g: window.__grades, title: document.querySelector('#resTitle').textContent, mine: document.querySelector('#resMine').textContent, id: __jmc.st.seats.map((s) => s[0]) })`)));
  const by = (i) => res.players.filter((q) => q.team === P[i].team), good = G[0].g.filter((x) => x === '准').length;
  const more = G.reduce((s, q) => s + q.g.filter((x) => x === '准').length, 0) - res.players.reduce((s, q) => s + q.perfect, 0), { beatAt } = await import('../../src/rules.js'); let last = 0; while (beatAt(last + 1) <= res.fin) last++;
  const photo = !DRUM && res.fin - beatAt(last) < 0.04;          // 最后一声鼓和冲线只差几十毫秒：那一桨可能在路上时比赛就结束了，每台手机最多差一桨（结果页用的是大屏的数）
  OK('比赛：手机当场说的「准」和大屏算的一样', more === 0 || (photo && more > 0 && more <= P.length), JSON.stringify([res.players, G.map((q) => q.g.filter((x) => x === '准').length)]));
  OK('比赛：踩着鼓点点的，九成以上是「准」', good / G[0].g.length > 0.9, `${good}/${G[0].g.length}`);
  OK('比赛：赤龙全队齐桨', res.stats[0].sync > 15, String(res.stats[0].sync));
  OK('结果：赢的那队手机显示夺标，另一队惜败', G.every((q, i) => q.title === (P[i].team === res.win ? '夺标！' : '惜败')) && by(0).length === 2, G.map((q) => q.title).join('，'));
  console.log(`  用时 ${res.fin} 秒，手机上写着：${G[0].mine}`);
  if (!QUICK) {
  for (const p of P) await p.ev(`document.querySelector('#again').click()`);
  const [lob, li] = await seen((e) => e.ph === 'lobby', 14, si); OK('再来一轮：回到候场', !!lob && lob.players.length === 3);
  OK('手机：船在开回起点，等着', (await P[0].until(`document.querySelector('#ready').textContent.includes('等龙舟回到起点') && 'yes'`, 6)) === 'yes');
  const [again] = await seen((e) => e.ph === 'count', 60, li); OK('再来一轮：船停好了自动倒数', !!again, `等了 ${again ? (again.t - lob.t).toFixed(1) : '60+'} 秒`); if (again) console.log(`  船开回来用了 ${(again.t - lob.t).toFixed(1)} 秒`);
  const m2 = log.length; await P[2].ev(`dispatchEvent(new Event('pagehide'))`); const [gone] = await seen((e) => e.ev === 'players' && e.n === 2, 4, m2); OK('手机：关掉网页，座位空出来', !!gone);
  }
} catch (e) { OK('跑完整场', false, e.message); }
if (process.env.WAV) await new Promise((ok) => run.on('exit', ok)); else run.kill();
br.kill(); srv.close(); srv.closeAllConnections?.(); await sleep(300); await rm(dir, { recursive: true, force: true }).catch(() => {});
console.log(fail ? `\n${fail} 项没过` : '\n全部通过'); process.exit(fail ? 1 : 0);
