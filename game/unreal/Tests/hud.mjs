// JmcHud 排出来的画面和真的 index.html + style.css 并排截图。左边网页，右边 C++。出图：Tests/build/hud/*.png
// 用法：先 hud_shot Tests/build/hud，再 node unreal/Tests/hud.mjs
import http from 'node:http';
import { spawn } from 'node:child_process';
import { readFile, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { CFG, TEAMS, beatAt, nearestBeat } from '../../src/rules.js';
import qrcode from '../../vendor/qrcode.mjs';
const ROOT = fileURLToPath(new URL('../..', import.meta.url)), DIR = ROOT + 'unreal/Tests/build/hud/', W = 1600, H = 900, CHROME = process.env.CHROME || '/usr/bin/chromium';
const srv = http.createServer(async (q, r) => {
  try { const p = normalize(new URL(q.url, 'http://x').pathname); let b = await readFile(p.startsWith('/hud-') ? DIR + p : join(ROOT, p)); if (p === '/index.html') b = String(b).replace(/<script type="module".*?<\/script>/, '').replace(/<div id="loading">[\s\S]*?<\/div>/, '').replace(/<button id="cover">[\s\S]*?<\/button>/, '');
    r.writeHead(200, { 'Content-Type': p.endsWith('.html') ? 'text/html' : p.endsWith('.css') ? 'text/css' : 'application/octet-stream' }).end(b); } catch { r.writeHead(404).end(); } });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok)); const port = srv.address().port;
const dir = await mkdtemp(join(tmpdir(), 'jmc-hud-')), br = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', `--window-size=${W},${H}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((ok) => { let s = ''; br.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); });
const ws = new WebSocket(wsUrl); await new Promise((ok) => { ws.onopen = ok; }); let id = 0; const wait = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)(m); wait.delete(m.id); } else if (m.method === 'Page.loadEventFired') loaded.get(m.sessionId)?.(); };
const loaded = new Map(), go = async (url, s) => { const p = new Promise((ok) => loaded.set(s, ok)); await cdp('Page.navigate', { url }, s); await p; };
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { const n = ++id; wait.set(n, (m) => (m.error ? no(new Error(method + m.error.message)) : ok(m.result))); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
// 照 screen.js 的写法把同一刻的数填进网页
const fill = (S, opt) => { const $ = (s) => document.querySelector(s), { CFG, TEAMS, beat, qr, room, wifi, wifiQr } = opt; document.body.style.background = '#24364f'; document.documentElement.style.background = '#24364f'; $('#cv').remove();
  document.head.insertAdjacentHTML('beforeend', '<style>*{transition:none!important;animation:none!important}</style>'); document.body.dataset.phase = S.ph; if (S.boats === 3) { $('#barRow2').hidden = false; document.body.classList.add('nb3'); } if (opt.demo) document.body.classList.add('demo');
  const draw = (c, q) => { const n = q.length, px = 8, pad = 3; c.width = c.height = (n + 6) * px; const x = c.getContext('2d'); x.fillStyle = '#fff4dc'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = '#101a30'; q.forEach((r, i) => [...r].forEach((d, k) => { if (d === '1') x.fillRect((k + pad) * px, (i + pad) * px, px, px); })); };
  draw($('#qr'), qr); draw($('#qrMini'), qr); $('#room').textContent = $('#roomMini').textContent = room;
  if (wifi) { const g = $('#lobby .card'), card = g.cloneNode(true), p = card.querySelector('p'); draw(card.querySelector('canvas'), wifiQr); card.querySelector('canvas').removeAttribute('id'); card.querySelector('canvas').style.cssText = 'width:26rem;height:26rem;border-radius:1rem;display:block;margin:0 auto;image-rendering:pixelated'; p.style.cssText = 'font-size:1.7rem;letter-spacing:.04em;text-indent:0'; p.textContent = wifi; card.style.right = '38rem'; g.before(card); }
  const left = Math.ceil(-S.rel); $('#countNum').textContent = left > 0 ? ['', '一', '二', '三'][Math.min(3, left)] : '划！';
  const rel = S.ph === 'result' ? S.fin : S.rel; $('#clock').textContent = `${Math.max(0, CFG.LIMIT - rel).toFixed(0)} 秒`; $('#clock').classList.toggle('hot', CFG.LIMIT - rel < 10); $('#tempo').textContent = `鼓 ${beat.bpm}`; S.dist.forEach((d, i) => { $('#bar' + i).style.transform = `translateX(${Math.min(100, d) - 100}%)`; });
  const u = Math.min(1, beat.until / 0.8), ring = $('#beat .ring'), face = $('#beat .face'); ring.style.transform = `scale(${1 + u * 1.5})`; ring.style.opacity = beat.until < 0.8 ? 0.35 + 0.65 * (1 - u) : 0; face.textContent = beat.hit && S.rel >= 0 ? '划' : '鼓'; $('#beat').classList.toggle('hit', beat.hit);
  const w = S.win; $('#resTitle').textContent = w < 0 ? '并驾齐驱！' : TEAMS[w].name + '夺标！'; $('#resTitle').style.color = w < 0 ? '#ffd27a' : TEAMS[w].light; $('#resSub').textContent = w >= 0 && S.dist[w] >= 100 ? `用时 ${S.fin.toFixed(1)} 秒` : '时间到，比谁划得远';
  $('#resStats').innerHTML = S.stats.map(([st, p, g, sy, pacer, crew], i) => pacer ? `<div class="col" style="--c:${TEAMS[i].light}"><h3>${TEAMS[i].name}</h3><p>官船陪跑</p></div>` : `<div class="col" style="--c:${TEAMS[i].light}"><h3>${TEAMS[i].name}</h3><p><b>${st}</b> 桨</p><p>踩准鼓点 <b>${Math.round((p + g * .5) / st * 100)}%</b></p>${crew < 2 ? '' : `<p>全队齐桨 <b>${sy}</b> 次</p>`}</div>`).join(''); };
const qr = (t) => { const q = qrcode(0, 'M'); q.addData(t); q.make(); const n = q.getModuleCount(); return Array.from({ length: n }, (_, r) => Array.from({ length: n }, (_, c) => (q.isDark(r, c) ? '1' : '0')).join('')); };
const one = async (name) => {
  const { targetId } = await cdp('Target.createTarget', { url: 'about:blank' }), s = (await cdp('Target.attachToTarget', { targetId, flatten: true })).sessionId;
  await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false }, s); await cdp('Page.enable', {}, s);
  const ev = async (e) => { const r = await cdp('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true }, s); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value; }, ready = 'new Promise((ok) => { const f = () => document.readyState === "complete" ? document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(ok))) : setTimeout(f, 20); f(); })';
  const shot = async (f) => writeFile(DIR + f, Buffer.from((await cdp('Page.captureScreenshot', { format: 'png' }, s)).data, 'base64'));
  await go(`http://127.0.0.1:${port}/hud-${name}.html`, s); await ev(ready); const S = await ev('ST'); await shot(`${name}-cpp.png`); await go(`http://127.0.0.1:${port}/index.html`, s); await ev(ready);
  const r = S.rel, nb = nearestBeat(S.ph === 'result' ? S.fin : r); let prev, next; if (r < 0) { prev = Math.floor(r); next = prev + 1; } else { let k = nearestBeat(r).k; if (beatAt(k) > r) k--; prev = beatAt(k); next = beatAt(k + 1); }
  const wifi = ['wifi', 'race3', 'result3'].includes(name); await ev(`(${fill})(${JSON.stringify(S)}, ${JSON.stringify({ CFG, TEAMS, room: 'KM7Q4', demo: name === 'demo', qr: qr('https://skylightlim.github.io/jinmingchi/row.html?r=KM7Q4'), wifi: wifi ? '① Wi-Fi：Booth 2026　密码：a;b c' : '', wifiQr: wifi ? qr('WIFI:T:WPA;S:Booth 2026;P:a\\;b c;;') : null, beat: { bpm: Math.round(Math.min(CFG.BPM1, CFG.BPM0 + (nb ? nb.k : 0) * CFG.BPM_STEP)), until: next - r, hit: r - prev < 0.28 } })})`);
  await ev(ready); await shot(`${name}-web.png`); await cdp('Target.closeTarget', { targetId });
};
let bad = 0; await Promise.all(['lobby', 'count', 'race', 'hit', 'result', 'wifi', 'race3', 'result3', 'demo'].map((n) => one(n).catch((e) => { bad++; console.error(n, e.message); })));
br.kill(); srv.close(); await new Promise((ok) => setTimeout(ok, 200)); await rm(dir, { recursive: true, force: true }).catch(() => {}); console.log('截好了：' + DIR); process.exit(bad ? 1 : 0);
