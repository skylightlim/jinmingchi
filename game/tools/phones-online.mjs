// Three simulated phones that open the public phone page and race against a game that is already running somewhere (the 5060): the whole way a visitor takes, over the real relay.
// node tools/phones-online.mjs ROOM [relay number, default 0] [seconds to wait for the game, default 120]
import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const [ROOM, B = '0', WAIT = '120'] = process.argv.slice(2), PAGE = process.env.PAGE || 'https://skylightlim.github.io/jinmingchi/row.html', CHROME = process.env.CHROME || '/usr/bin/chromium';
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms)); let fail = 0; const OK = (n, c, d = '') => { console.log(`${c ? 'ok  ' : 'FAIL'} ${n}  ${d}`); if (!c) fail++; };
const dir = await mkdtemp(join(tmpdir(), 'jmc-online-')), br = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--window-size=412,915', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
process.on('exit', () => br.kill());
const url = await new Promise((ok, no) => { let s = ''; br.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); br.on('exit', () => no(new Error('no browser'))); });
const ws = new WebSocket(url); await new Promise((ok) => { ws.onopen = ok; }); let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } };
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { const n = ++id; wait.set(n, (m) => (m.error ? no(new Error(method + ' ' + m.error.message)) : ok(m.result))); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
class Phone {
  async open(team, n) {
    this.team = team; this.n = n; const { browserContextId } = await cdp('Target.createBrowserContext'), { targetId } = await cdp('Target.createTarget', { url: `${PAGE}?r=${ROOM}&b=${B}&debug=1`, browserContextId });
    this.s = (await cdp('Target.attachToTarget', { targetId, flatten: true })).sessionId; return this;
  }
  async ev(x) { const r = await cdp('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true }, this.s); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; }
  async until(x, sec = 10) { const end = Date.now() + sec * 1000; while (Date.now() < end) { try { const v = await this.ev(x); if (v) return v; } catch { /* page not ready */ } await sleep(60); } throw new Error(`phone ${this.n} waited ${sec} s for: ${x.slice(0, 90)}; it shows ${await this.ev('document.body.dataset.s').catch(() => '?')}`); }
}
try {
  const P = await Promise.all([0, 0, 1].map((t, i) => new Phone().open(t, i + 1)));
  await Promise.all(P.map((p) => p.until(`document.body.dataset.s === 'pick' && __jmc.st`, Number(WAIT)))); OK('the game answers, the phones see the boats', true);
  await Promise.all(P.map((p) => p.ev(`document.querySelector('.team[data-team="${p.team}"]').click()`))); await Promise.all(P.map((p) => p.until(`document.body.dataset.s === 'seat'`, 15)));
  OK('all three sit in a boat', true, (await Promise.all(P.map((p) => p.ev(`document.querySelector('#seatName').textContent`)))).join(', '));
  await Promise.all(P.map((p) => p.until(`document.body.classList.contains('tapmode')`, 15))); await sleep(4000);
  await Promise.all(P.map((p, i) => p.ev(`(async () => { const { beatAt } = await import('./src/rules.js'); let k = 0, race = -1; const tap = document.querySelector('#tap'); window.__g = [];
    setInterval(() => { const { st, offset } = __jmc; if (!st || offset == null) return; if (st.race !== race) { race = st.race; k = 0; } if (st.ph !== 'race') return; const rel = performance.now() / 1000 + offset - st.t0;
      if (rel >= beatAt(k) + ${[0.01, -0.02, 0.05][i]}) { tap.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); window.__g.push(document.querySelector('#grade').textContent); k++; while (beatAt(k) < rel) k++; } }, 4); return 1; })()`)));
  for (const p of P) await p.ev(`document.querySelector('#ready').click()`);
  await P[0].until(`__jmc.st.ph === 'count'`, 25); OK('all ready: the countdown starts', true);
  await P[0].until(`__jmc.st.ph === 'race'`, 8); await P[0].until(`__jmc.st.ph === 'result'`, 75);
  const R = await P[0].ev(`({ win: __jmc.st.win, fin: __jmc.st.fin, stats: __jmc.st.stats, dist: __jmc.st.dist })`); OK('the race ends with a winner', R.win >= 0, JSON.stringify(R));
  await sleep(1500); const G = await Promise.all(P.map((p) => p.ev(`({ g: window.__g, title: document.querySelector('#resTitle').textContent, off: __jmc.offset })`)));
  const said = G.reduce((s, q) => s + q.g.filter((x) => x.startsWith('准')).length, 0), counted = R.stats.reduce((s, q) => s + q.perfect, 0);
  OK('what the phones said is what the game counted', Math.abs(said - counted) <= 2, `phones ${said}, game ${counted}, strokes ${G.map((q) => q.g.length).join(' ')}`);
  OK('winner and loser are told so', G.every((q, i) => q.title === (P[i].team === R.win ? '夺标！' : '惜败')), G.map((q) => q.title).join(' '));
  for (const p of P) await p.ev(`document.querySelector('#again')?.click()`); await P[0].until(`__jmc.st.ph === 'lobby'`, 20); OK('back in the lobby', true);
  await P[0].until(`__jmc.st.ph === 'count'`, 60); OK('a second race starts', true);
} catch (e) { OK('the whole way', false, e.message); }
br.kill(); await sleep(300); await rm(dir, { recursive: true, force: true }).catch(() => {}); console.log(fail ? `${fail} failed` : 'all fine'); process.exit(fail ? 1 : 0);
