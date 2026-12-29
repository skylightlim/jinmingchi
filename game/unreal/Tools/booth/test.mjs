// 在 Linux 上试 start.mjs，什么都不出这台电脑：每个场景关在自己的网络和进程空间里（unshare），里面只有本机和一张假网卡。
// 假 cloudflared + 自签证书的假「公网入口」顶替 Cloudflare，C++ 游戏核心（Tests/build/runner）顶替打包好的游戏，手机是真网页（Chromium）。
//   node unreal/Tools/booth/test.mjs [场景…]      不写 = 全部，约 3 分钟；浏览器一次只开一个。JOBS=3 同时跑三个场景（不写是六个，每个占 250 MB 左右）。现场留在 unreal/Saved/booth-test/场景/，window.txt 是看摊的人看到的字
import { execFileSync, spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { appendFileSync, cpSync, existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import net from 'node:net';
import path from 'node:path';
import tls from 'node:tls';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ME = fileURLToPath(import.meta.url), HERE = path.dirname(ME), ROOT = path.resolve(HERE, '../../..') + '/', OUT = process.env.OUT || ROOT + 'unreal/Saved/booth-test';
const RUN = ROOT + 'unreal/Tests/build/runner', CHROME = process.env.CHROME || '/usr/bin/chromium', EDGE = 9443, LAN = '192.168.77.5';
const [role, scene] = process.argv.slice(2), D = process.env.FAKE_DIR || `${OUT}/${scene}`, P = `${D}/金明池 booth`, START = `${P}/unreal/Tools/booth/start.mjs`;   // 路径里故意有空格和中文
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms)), text = (f) => { try { return readFileSync(`${D}/${f}`, 'utf8'); } catch { return ''; } }, tunnel = () => JSON.parse(text('tunnel.json') || '{}');
const noNet = () => existsSync(D + '/net-off');       // 场景靠建、删这些小文件来断网、弄坏隧道、让游戏一开就崩

// ---------- 假 cloudflared：真的转发，只是入口在本机 ----------
function cloudflared(a) {
  if (a[0] === '--version') { console.log('cloudflared version 0.0.0 (fake)'); return; }
  if (noNet()) { console.error('failed to request quick Tunnel: dial tcp: lookup api.trycloudflare.com: no such host'); process.exit(1); }
  const host = process.env.BOOTH_HOST || `fake-${randomBytes(4).toString('hex')}.trycloudflare.com`, to = +(a.join(' ').match(/--url \S+:(\d+)/)?.[1] || process.env.BOOTH_PORT), live = new Set(), bad = () => noNet() || text('tunnel-dead') === host;
  const srv = net.createServer((s) => { if (bad()) { s.destroy(); return; } const o = net.connect(to, '127.0.0.1'); live.add(s); s.pipe(o).pipe(s); for (const x of [s, o]) x.on('error', () => {}).on('close', () => { live.delete(s); s.destroy(); o.destroy(); }); });
  setInterval(() => { if (bad()) live.forEach((s) => s.destroy()); }, 200);
  srv.listen(0, '127.0.0.1', () => { writeFileSync(D + '/tunnel.json', JSON.stringify({ host, port: srv.address().port, pid: process.pid, t: Date.now() })); console.error(`INF |  https://${host}  |\nINF Registered tunnel connection`); });
}
// 预先塞进启动器和 booth.mjs：fetch、https.get 只认假的外网，别的一律记下来当泄漏。新网址 2 秒后才在 DNS 里生效
const OUTSIDE = `import https from 'node:https'; import { appendFileSync, existsSync, readFileSync } from 'node:fs'; import { syncBuiltinESMExports } from 'node:module';
const D = process.env.FAKE_DIR, get = https.get, mine = (h) => /^(fake-\\w+\\.trycloudflare\\.com|game\\.example\\.com)$/.test(h), no = () => new TypeError('fetch failed'), leak = (u) => { appendFileSync(D + '/leaks', u + '\\n'); throw no(); };
const tunnel = () => { try { return JSON.parse(readFileSync(D + '/tunnel.json')); } catch { return {}; } }, edge = (h, o, cb) => get({ ...o, host: '127.0.0.1', port: ${EDGE}, servername: h, headers: { host: h }, rejectUnauthorized: false, agent: false }, cb);
https.get = (o, cb) => (mine(o.servername) ? edge(o.servername, o, cb) : leak(o.host));
globalThis.fetch = async (u, o = {}) => {
  u = new URL(u); if (existsSync(D + '/net-off')) throw no();
  if (u.host === 'api.trycloudflare.com') return new Response(null, { status: 404 });
  if (u.host === 'dns.google') { const t = tunnel(), h = u.searchParams.get('name'); return Response.json(t.host === h && Date.now() - t.t > 2000 ? { Status: 0, Answer: [{ name: h, type: 1, data: '127.0.0.1' }] } : { Status: 3 }); }
  if (!mine(u.host)) return leak(u.href);
  return new Promise((ok, bad) => edge(u.host, { path: u.pathname, method: o.method }, (r) => { r.resume(); ok(new Response(null, { status: r.statusCode })); }).on('error', () => bad(no())));
};
syncBuiltinESMExports();
`;
// 在 Linux 上装成 Windows，只装启动器和 booth.mjs 碰得到的那几样：C:\ 开头的反斜杠路径，path 就是 path.win32（换掉 normalize，join 也跟着变），找 cloudflared 会补 .exe，
// 具名管道，主人没了孩子跟着没（libuv 的作业对象），Windows 才有的错误码和网卡名字。规矩抄自 Node 和 libuv 的源码；真的 cmd.exe、控制台、防火墙、杀毒软件这里试不到
const WINDOWS = String.raw`import cp from 'node:child_process'; import fs from 'node:fs'; import fsp from 'node:fs/promises'; import net from 'node:net'; import os from 'node:os'; import path from 'node:path'; import url from 'node:url'; import { syncBuiltinESMExports } from 'node:module';
if (/(start|booth)\.mjs$/.test(process.argv[1])) {
  const real = { ...fs }, w = path.win32, x = { ...path }, { spawn, execFileSync } = cp, { readFile } = fsp, { fileURLToPath } = url, { listen } = net.Server.prototype, D = process.env.FAKE_DIR, has = (f) => real.existsSync(D + '/' + f), fail = (o, code, text) => Object.assign(new Error(text), { code, syscall: o });
  const win = (p) => typeof p === 'string' && p.startsWith('C:'), lin = (p) => (win(p) ? p.slice(2).replaceAll('\\', '/') : p), exe = (f) => (f === 'cloudflared' ? f + '.exe' : lin(f));
  Object.defineProperty(process, 'platform', { value: 'win32' });
  x.join = (...a) => x.normalize(a.filter(Boolean).join('/'));      // Linux 的路径照旧：Node 自己也要用
  for (const k of ['join', 'resolve', 'dirname', 'basename', 'extname']) path[k] = (...a) => (win(a[0]) ? w : x)[k](...a);
  Object.defineProperty(path, 'normalize', { get: () => w.normalize, set: (f) => { w.normalize = f; } });
  for (const k of ['existsSync', 'readdirSync', 'statSync', 'mkdirSync', 'appendFileSync']) fs[k] = (p, ...a) => real[k](lin(p), ...a);
  fs.renameSync = (a, b) => real.renameSync(lin(a), lin(b)); fsp.readFile = (p, ...a) => readFile(lin(p), ...a); url.fileURLToPath = (u) => 'C:' + fileURLToPath(u).replaceAll('/', '\\');
  net.Server.prototype.listen = function (p, ...a) {
    if (p === 8083 && has('port-reserved')) { setImmediate(() => this.emit('error', fail('listen', 'EACCES', 'listen EACCES: permission denied 127.0.0.1:8083'))); return this; }
    return listen.call(this, typeof p === 'string' ? p.replace('\\\\.\\pipe\\', '\0') : p, ...a);
  };
  cp.execFileSync = (f, ...a) => { if (has('cloudflared-blocked')) throw fail('spawnSync', 'UNKNOWN', 'spawnSync cloudflared UNKNOWN'); return execFileSync(exe(f), ...a); };
  cp.spawn = (f, a, o) => {
    if (/JinMingChi/.test(f) && has('game-blocked')) throw fail('spawn', 'UNKNOWN', 'spawn UNKNOWN');
    const p = spawn('setpriv', ['--pdeathsig', 'KILL', exe(f), ...a.map(lin)], o), { emit } = p; p.emit = (e, c, ...r) => emit.call(p, e, e === 'exit' && c === 53 ? 0xc0000135 : c, ...r); return p;
  };
  if (has('nics')) os.networkInterfaces = () => JSON.parse(real.readFileSync(D + '/nics'));
  syncBuiltinESMExports();
}
`;
// 顶替游戏：记下参数，换成 runner 的写法
const GAME = (d) => `#!/bin/sh
{ printf '%s' "$$"; for a; do printf '\\t%s' "$a"; done; echo; } >> '${d}/game.args'
[ -e '${d}/game-crash' ] && exit 3
[ -e '${d}/game-dll' ] && exit 53
[ -e '${d}/game-mute' ] && exec sleep 1000
for a; do case "$a" in -room=*) r=\${a#*=};; -broker=*) u=\${a#*=};; -boats=*) b=\${a#*=};; -demo=*) i=\${a#*=};; esac; done
exec '${RUN}' --room "$r" --url "$u" --seconds 100000 --boats "\${b:-2}" --demo "\${i:-40}" --root '${ROOT}' >> '${d}/game.log' 2>&1
`;
// 顶替黑窗口。click 文件一出现就停住输出：和 Windows 老控制台里用鼠标点了一下的效果一样
const WINDOW = `import fcntl, os, select, subprocess, sys, termios
d = sys.argv[1]; m, s = os.openpty(); held = False
p = subprocess.Popen(sys.argv[2:], stdin=s, stdout=s, stderr=s, start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
while p.poll() is None or select.select([m], [], [], 0)[0]:
    if not held and os.path.exists(d + '/click'): termios.tcflow(s, termios.TCOOFF); held = True
    for f in select.select([m, 0], [], [], .1)[0]:
        b = os.read(f, 4096); os.write(1 if f == m else m, b)
sys.exit(p.returncode)
`;

// ---------- 场景里用的东西 ----------
let fail = 0; const OK = (n, c, d = '') => { console.log(`  ${c ? '✓' : '✗'} ${n}${d === '' ? '' : `  [${d}]`}`); if (!c) fail++; return c; }, since = (t) => ((Date.now() - t) / 1000).toFixed(1) + ' 秒';
const wait = async (f, sec) => { for (const end = Date.now() + sec * 1000; Date.now() < end; await sleep(40)) { const v = await f(); if (v) return v; } return null; };
const ps = () => readdirSync('/proc').filter((x) => /^\d+$/.test(x) && +x !== process.pid).flatMap((x) => { try { const s = readFileSync(`/proc/${x}/stat`, 'utf8'), cmd = readFileSync(`/proc/${x}/cmdline`, 'utf8').replaceAll('\0', ' ').trim(); return s.slice(s.lastIndexOf(')') + 2)[0] === 'Z' || !cmd || /chrom/i.test(cmd) ? [] : [{ pid: +x, cmd }]; } catch { return []; } });
const alive = (pid) => ps().some((x) => x.pid === pid), left = () => ps().map((x) => `${x.pid} ${x.cmd.replaceAll(D, '').slice(0, 90)}`), named = (s, not) => ps().filter((x) => x.cmd.includes(s) && !(not && x.cmd.includes(not))).map((x) => x.pid);
const games = () => text('game.args').split('\n').filter(Boolean).map((l) => { const [pid, ...a] = l.split('\t'); return { pid: +pid, a, flag: (k) => a.find((x) => x.startsWith(`-${k}=`))?.slice(k.length + 2) }; }), game = () => games().at(-1), nth = (n, sec) => wait(() => games().length >= n && game(), sec);
const events = () => text('game.log').split('\n').flatMap((l) => { try { return [JSON.parse(l)]; } catch { return []; } }), event = (f, sec, from = 0) => wait(() => events().slice(from).find(f), sec);
const web = (h, p, o = {}) => new Promise((ok) => https.get({ host: '127.0.0.1', port: EDGE, servername: h, headers: { host: h }, path: p, rejectUnauthorized: false, agent: false, ...o }, (r) => { r.resume(); ok(r.statusCode); }).on('error', (e) => ok(e.code))), local = (p) => new Promise((ok) => http.get({ host: '127.0.0.1', port: 8083, path: p, agent: false }, (r) => { r.resume(); ok(r.statusCode); }).on('error', (e) => ok(e.code)));
const ENV = { PATH: `${D}/bin:/usr/bin:/bin`, HOME: D, TERM: 'xterm', LANG: 'C.UTF-8', FAKE_DIR: D, NODE_OPTIONS: `--import=${pathToFileURL(D + '/outside.mjs')}` }, WIN = { NODE_OPTIONS: `${ENV.NODE_OPTIONS} --import=${pathToFileURL(D + '/windows.mjs')}` };
function boot(args = [], env = {}, tty = false) {
  const cmd = [process.execPath, START, ...args], p = spawn(tty ? 'python3' : cmd[0], tty ? ['-c', WINDOW, D, ...cmd] : cmd.slice(1), { env: { ...ENV, ...env } }), L = { p, out: '', at: 0, key: (k) => p.stdin.write(k), done: new Promise((ok) => p.on('close', ok)) };
  for (const s of [p.stdout, p.stderr]) s.setEncoding('utf8').on('data', (d) => { L.out += d; appendFileSync(D + '/window.txt', d); }); p.stdin.on('error', () => {});
  L.until = (re, sec) => wait(() => { const m = L.out.slice(L.at).match(re); if (m) L.at += m.index + m[0].length; return m; }, sec);   // 一句接一句往后找
  return L;
}
const up = async (...a) => { const t = Date.now(), L = boot(...a); OK('开起来', await L.until(/All running|Running without internet/, 60), since(t)); return L; };
const quit = async (L, how = 'Q', f = () => L.key('q')) => { const t = Date.now(); f(); await wait(() => !left().length, 8); OK(`${how}：一个进程都不剩`, !left().length, left().join(' | ') || since(t)); };
const qr = (g = game()) => `${g.flag('phone')}?r=${g.flag('room')}&b=${g.flag('b')}`;
async function phones() {       // 写法同 Tests/phones.mjs；返回 scan(网址, 哪条船)
  const br = spawn(CHROME, ['--headless=new', '--no-sandbox', '--remote-debugging-port=0', `--user-data-dir=${D}/chrome`, '--no-first-run', '--ignore-certificate-errors', `--host-resolver-rules=MAP *.trycloudflare.com 127.0.0.1:${EDGE}`, '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--mute-audio', 'about:blank'], { env: { ...process.env, HOME: D }, stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = new WebSocket(await new Promise((ok, no) => { let s = ''; br.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); br.on('exit', () => no(new Error('浏览器没起来 ' + s.slice(-300)))); })); await new Promise((ok) => { ws.onopen = ok; });
  let id = 0; const box = new Map(); ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { box.get(m.id)?.(m); box.delete(m.id); } };
  const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { const n = ++id; box.set(n, (m) => (m.error ? no(new Error(method + ' ' + m.error.message)) : ok(m.result))); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
  return async (link, team) => {
    const { browserContextId } = await cdp('Target.createBrowserContext'), { targetId } = await cdp('Target.createTarget', { url: link + '&debug=1', browserContextId, width: 412, height: 915 }), s = (await cdp('Target.attachToTarget', { targetId, flatten: true })).sessionId;
    const ev = async (x) => { const r = await cdp('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true }, s); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
    const until = async (x, sec = 15) => { if (!await wait(() => ev(x).catch(() => 0), sec)) throw new Error(`手机等不到：${x}（现在是 ${await ev('document.body.dataset.s + " " + location.href').catch((e) => e.message)}）`); };
    const shot = async (f) => writeFileSync(`${D}/${f}.png`, (await cdp('Page.captureScreenshot', {}, s)).data, 'base64');
    await until(`document.body.dataset.s === 'pick'`, 25); await ev(`document.querySelector('.team[data-team="${team}"]').click()`); await until(`document.body.dataset.s === 'seat'`); await until(`document.body.classList.contains('tapmode')`);
    await ev(`(async () => { const { beatAt } = await import('./src/rules.js'); let k = 0, race = -1; window.taps = 0; const tap = document.querySelector('#tap');
      setInterval(() => { const { st, offset } = __jmc; if (!st || offset == null) return; if (st.race !== race) { race = st.race; k = 0; } if (st.ph !== 'race') return; const rel = performance.now() / 1000 + offset - st.t0; if (rel >= beatAt(k)) { tap.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true })); taps++; while (beatAt(k) < rel) k++; } }, 4); })()`);
    return { ev, until, shot, ready: async () => { await until(`document.body.dataset.s === 'seat'`); await ev(`document.querySelector('#ready').click()`); } };
  };
}

// ---------- 场景 ----------
const SCENES = {
  async dead() {        // 隧道成了空壳：进程还在，网址不通
    const L = await up(), old = tunnel().host, t = Date.now(); writeFileSync(D + '/tunnel-dead', old);
    OK('网址不通：说了', await L.until(/not answering/, 100), since(t)); OK('没人在船上，自己换一条', await L.until(/went dead/, 120) && await L.until(/Phone link: https/, 40), since(t));
    const g = await nth(2, 20); OK('大屏带着新网址重开', g?.flag('phone') === `https://${tunnel().host}/row.html` && tunnel().host !== old && await L.until(/All running/, 20), since(t)); await quit(L);
  },
  async tunnel() {      // 比赛中隧道断掉
    const L = await up(['-demo=0'], {}, true), g = game(), scan = await phones(), A = await scan(qr(), 0), B = await scan(qr(), 1); await A.ready(); await B.ready();
    OK('两台手机扫码上船、开赛', await event((e) => e.ph === 'race', 15)); await sleep(5000);
    const m = events().length, t = Date.now(); process.kill(tunnel().pid, 'SIGKILL'); OK('隧道断了：说了', await L.until(/does not work/, 5), since(t));
    OK('新网址好了：先等比完', await L.until(/Waiting for the race/, 40) && games().length === 1 && alive(g.pid), since(t));
    OK('手机都断了线：不陪着空船等到底，八秒后收场', await event((e) => e.ph === 'lobby', 20, m), since(t));
    const h = await nth(2, 10); OK('这才换码：同一个房间，新网址', h?.flag('room') === g.flag('room') && h.flag('phone') !== g.flag('phone') && h.flag('phone').includes(tunnel().host) && await L.until(/All running/, 20), since(t));
    const n = events().findLastIndex((e) => e.ev === 'start'); await scan(qr(h), 0); OK('扫新码上了船', await event((e) => e.ev === 'players' && e.n === 1, 10, n)); await quit(L, '关掉窗口', () => L.p.kill('SIGKILL'));
  },
  async nonet() {       // 开场没网；中途断网
    writeFileSync(D + '/net-off', ''); const L = boot(); OK('没网：说了', await L.until(/WAITING +for internet/, 10) && await L.until(/No internet/, 10)); await sleep(12000); OK('没网时不开大屏', !games().length);
    let t = Date.now(); rmSync(D + '/net-off'); OK('网来了，自己接着走', await L.until(/All running/, 60), since(t)); const g = game();
    t = Date.now(); writeFileSync(D + '/net-off', ''); OK('中途断网：说了', await L.until(/No internet/, 60), since(t)); await sleep(15000);
    t = Date.now(); rmSync(D + '/net-off'); OK('网回来：码没变，大屏没重开', await L.until(/All running/, 60) && games().length === 1 && alive(g.pid), since(t)); await quit(L);
  },
  async freeze() {      // 画面卡死；笔电睡一觉
    const L = await up(), g = game(), t = Date.now(); process.kill(g.pid, 'SIGSTOP'); const h = await nth(2, 50); OK('画面卡死：自己重开', h && !alive(g.pid) && await L.until(/froze/, 1) && await L.until(/All running/, 20), since(t));
    const all = ps().map((x) => x.pid); all.forEach((p) => process.kill(p, 'SIGSTOP')); await sleep(40000); all.forEach((p) => process.kill(p, 'SIGCONT')); await sleep(12000); OK('笔电睡 40 秒醒来：大屏不重开', games().length === 2 && alive(h.pid)); await quit(L);
  },
  async port() {        // 端口有人用；又双击一次；游戏一开就崩
    net.createServer().listen(8083, '127.0.0.1'); const L = await up(); OK('8083 有人用：换 8084', game().flag('broker') === 'ws://127.0.0.1:8084/mqtt', game().flag('broker'));
    let t = Date.now(); const M = boot(); OK('又双击一次：说已经开着，退出码 3', await M.until(/already running/, 20) && await M.done === 3, since(t)); OK('原来的照常', games().length === 1 && alive(game().pid));
    t = Date.now(); writeFileSync(D + '/game-crash', ''); process.kill(game().pid, 'SIGKILL'); OK('一开就崩：说人话', await L.until(/keeps closing/, 40), `${since(t)}，开了 ${games().length - 1} 次`); await sleep(16000); OK('越等越久，不疯狂重开', games().length < 8, `${since(t)}，开了 ${games().length - 1} 次`);
    rmSync(D + '/game-crash'); OK('修好以后自己回来', await L.until(/All running/, 45), since(t)); await quit(L);
  },
  async race() {        // 平常的一天；比赛中大屏崩掉
    const L = await up(['-demo=0', '-boats=3', '-wifi=Booth:a,b'], {}, true), g = game(), h = tunnel().host; OK('给游戏的参数', /^[A-Z0-9]{5}$/.test(g.flag('room')) && g.flag('b') === '3' && g.flag('broker') === 'ws://127.0.0.1:8083/mqtt' && g.flag('phone') === `https://${h}/row.html` && g.flag('wifi') === '"Booth:a,b"' && g.flag('boats') === '3' && ['-unattended', '-noscreenmessages', '-NoDebugExecBindings', '-fullscreen'].every((x) => g.a.includes(x)), '\n      ' + g.a.join('\n      '));
    const codes = await Promise.all(['/row.html', '/src/phone.js', '/tools/booth.mjs', '/package.json', '/unreal/Tools/booth/start.mjs'].map((p) => web(h, p))); OK('外面打得开手机网页，打不开别的', codes.join() === '200,200,404,404,404', codes.join());
    const scan = await phones(), A = await scan(qr(), 0), B = await scan(qr(), 1); await A.shot('phone-seat'); await A.ready(); await B.ready(); OK('两台手机扫码上船、开赛', await event((e) => e.ph === 'race', 15)); await sleep(8000); OK('手机在划', await A.ev('taps') > 5, `${await A.ev('taps')} 下`);
    const m = events().length, t = Date.now(); process.kill(g.pid, 'SIGKILL'); const k = await nth(2, 10); OK('比赛中大屏崩了：自己回来，同一个码', k && qr(k) === qr(g), since(t));
    OK('两台手机自己回到船上，不用重新扫', await event((e) => e.ev === 'players' && e.n === 2, 20, m), since(t)); await A.ready(); await B.ready(); OK('马上再开一场', await event((e) => e.ph === 'race', 15, m), since(t));
    await quit(L); OK('退出码 0（start.cmd 就不会再开）', await L.done === 0);
  },
  async relay() {       // 网页 + 中转死掉；启动器自己被强杀
    const L = await up(), g = game(), t = Date.now(); process.kill(named('--relay')[0], 'SIGKILL'); OK('中转死了：说了', await L.until(/relay stopped/, 5), since(t));
    const h = await nth(2, 40); OK('新房间、新网址，大屏重开', h && h.flag('room') !== g.flag('room') && h.flag('phone') !== g.flag('phone') && await L.until(/All running/, 20), since(t)); OK('旧隧道没留下', named('--cloudflared').length === 1 && named('--relay').length === 1 && named('runner').length === 1);
    process.kill(L.p.pid, 'SIGKILL'); await sleep(1500); OK('启动器被强杀：中转、隧道自己退。游戏在 Linux 上会留下，Windows 上归作业对象收', !named('--relay').length && !named('--cloudflared').length, left().join(' | '));
  },
  async click() {       // 窗口被鼠标点住，字写不出来
    for (const how of ['Q', '关掉窗口']) {
      const L = await up([], {}, true), n = games().length; writeFileSync(D + '/click', ''); await sleep(500); process.kill(game().pid, 'SIGKILL'); const t = Date.now(); OK('窗口被点住：看门照旧', await nth(n + 1, 10), since(t)); await sleep(1500);
      await quit(L, how, how === 'Q' ? undefined : () => L.p.kill('SIGKILL')); rmSync(D + '/click');
    }
  },
  async silent() {      // 游戏开着却一直连不上中转
    writeFileSync(D + '/game-mute', ''); const L = boot([], { BOOTH_LOAD: '5' }), t = Date.now(); OK('一直没出声：重开两次，再说人话', await L.until(/does not get through/, 60) && games().length === 3, since(t)); await sleep(8000); OK('之后不折腾', games().length === 3);
    rmSync(D + '/game-mute'); L.key('r'); OK('按 R 重开', await L.until(/All running/, 20)); await quit(L);
  },
  async fixed() {       // 固定网址的隧道
    const L = await up([], { BOOTH_TUNNEL: 'jmc', BOOTH_HOST: 'game.example.com' }), g = game(), t = Date.now(); OK('固定网址', g.flag('phone') === 'https://game.example.com/row.html'); process.kill(tunnel().pid, 'SIGKILL');
    OK('隧道断了又回来：大屏不用重开', await L.until(/does not work/, 10) && await L.until(/All running/, 40) && games().length === 1 && alive(g.pid), since(t)); await quit(L);
  },
  async offline() {     // 没网试机；这台电脑有两张网卡，路由走后面那张
    for (const c of ['link del lan0', 'link add eth9 type dummy', 'addr add 192.168.56.1/24 dev eth9', 'link set eth9 up', 'link add lan0 type dummy', `addr add ${LAN}/24 dev lan0`, 'link set lan0 up', 'route add default dev lan0']) execFileSync('ip', c.split(' '));
    const L = await up(['--offline', '-demo=0']); OK('手机网址是这台电脑的 Wi-Fi 地址，没碰 cloudflared', game().flag('phone') === `http://${LAN}:8083/row.html` && !existsSync(D + '/tunnel.json'), game().flag('phone'));
    const scan = await phones(), A = await scan(qr(), 0); await A.ready(); OK('手机点「划」能开赛', await event((e) => e.ph === 'race', 20)); await sleep(5000); OK('划上了', await A.ev('taps') > 3, `${await A.ev('taps')} 下`); await A.shot('phone-race');
    const codes = await Promise.all(['/row.html', '/tools/booth.mjs', '/src/x%5c..%5c..%5cpackage.json', '/src/..%2f..%2fpackage.json'].map(local)); OK('只给手机网页', codes.join() === '200,404,404,404', codes.join());
    L.key('n'); const t = Date.now(); L.key('o'); OK('按 O 换回有网的玩法', await L.until(/over the internet/, 5) && await wait(() => game().flag('phone').startsWith('https://fake-'), 90) && await L.until(/All running/, 20), since(t)); await quit(L);
  },
  async win() {         // Windows 的路径：网页、中转、隧道那个子进程
    renameSync(D + '/bin/cloudflared', D + '/bin/cloudflared.exe'); const run = async (cmd, ps) => { const p = spawn(process.execPath, cmd, { env: { ...ENV, ...WIN, BOOTH_PORT: '8083' } }), gone = new Promise((ok) => p.on('exit', ok)); let out = ''; p.stdout.on('data', (d) => { out += d; }); await wait(() => local('/').then((c) => c === 404 || c === 200), 10); const r = []; for (const x of ps) r.push(await local(x)); p.kill(); await gone; return [r.join(), out]; };
    const good = ['/row.html', '/phone.css', '/src/net.js'], evil = ['/src/x%5c..%5c..%5cpackage.json', '/src/..%5c..%5cpackage.json', '/src/x:/y', '/C:/Windows/win.ini', '/src/..%2f..%2fpackage.json', '/tools/booth.mjs'];
    const [a] = await run([P + '/tools/booth.mjs', '--no-open'], good); OK('照原样跑 tools/booth.mjs：手机什么都打不开（要绕开的毛病）', a === '404,404,404', a); const [b] = await run([START, '--relay', '--no-open'], good); OK('经过 start.mjs：打得开', b === '200,200,200', b); const [c] = await run([START, '--relay', '--no-open'], evil); OK('跳不出目录', /^404(,404){5}$/.test(c), c);
    const nic = (address) => [{ address, family: 'IPv4', internal: false }]; writeFileSync(D + '/nics', JSON.stringify({ 'Radmin VPN': nic('26.1.2.3'), 'Ethernet 3': nic('169.254.7.7'), 'Local Area Connection* 2': nic(LAN) }));
    const [d, out] = await run([START, '--relay', '--offline'], [...good, ...evil]); OK('没网的玩法：也打得开，也跳不出', /^200,200,200(,404){6}$/.test(d), d); OK('手机网址挑对了网卡：不是 VPN，不是没插线的', out.includes(encodeURIComponent(`http://${LAN}:8083/row.html`)), out.trim());
  },
  async windows() {     // 整个启动器按 Windows 的规矩走一遍
    const dir = `${P}/unreal/Tools/booth`, bin = `${P}/unreal/Packaged/Windows/Windows/JinMingChi/Binaries/Win64`, env = { ...WIN, PATH: `${dir}:/usr/bin:/bin` }; mkdirSync(bin, { recursive: true });
    renameSync(`${P}/unreal/Packaged/Linux/JinMingChi/Binaries/Linux/JinMingChi`, bin + '/JinMingChi.exe'); renameSync(D + '/bin/cloudflared', dir + '/cloudflared-windows-amd64.exe'); writeFileSync(D + '/port-reserved', '');
    writeFileSync(D + '/cloudflared-blocked', ''); const K = boot([], env); OK('Windows 不让 cloudflared 跑：不说成是缺', await K.done === 3 && /MISSING +cloudflared is there but does not run/.test(K.out)); rmSync(D + '/cloudflared-blocked');
    const L = await up([], env), g = game(), host = tunnel().host; OK('游戏外面多套一层文件夹、cloudflared 没改名：都认得', g && existsSync(dir + '/cloudflared.exe')); OK('8083 被 Windows 留走了：跳开一段', g.flag('broker') === 'ws://127.0.0.1:8183/mqtt', g.flag('broker'));
    const codes = await Promise.all(['/row.html', '/phone.css', '/src/phone.js', '/tools/booth.mjs', '/src/..%5c..%5cpackage.json'].map((p) => web(host, p))); OK('外面打得开手机网页，打不开别的', codes.join() === '200,200,200,404,404', codes.join());
    const M = boot([], env); OK('又双击一次：说已经开着，退出码 3', await M.until(/already running/, 20) && await M.done === 3);
    let t = Date.now(); writeFileSync(D + '/game-blocked', ''); process.kill(g.pid, 'SIGKILL'); OK('Windows 不让游戏开：说该点哪儿，启动器自己没倒', await L.until(/Windows blocks the game/, 10) && L.p.exitCode === null && named('--relay').length === 1, since(t));
    t = Date.now(); writeFileSync(D + '/game-dll', ''); rmSync(D + '/game-blocked'); OK('缺运行库：说双击哪个', await L.until(/lacks a part.*C:\\.*\\Packaged\\Windows\\Windows\\Engine\\Extras\\Redist\\en-us\\vc_redist\.x64\.exe/, 45), since(t)); t = Date.now(); rmSync(D + '/game-dll'); OK('装好以后自己回来，码没变', await L.until(/All running/, 45) && qr() === qr(g), since(t));
    t = Date.now(); process.kill(L.p.pid, 'SIGKILL'); await wait(() => !left().length, 5); OK('启动器被强杀：游戏、中转、隧道都跟着走', !left().length, left().join(' | ') || since(t));
  },
  async missing() {     // 缺东西
    const L = boot([], { PATH: '/usr/bin:/bin', BOOTH_GAME: '/nowhere' }); OK('缺 cloudflared 和游戏：都说，退出码 3', await L.done === 3 && /MISSING +No game in "\/nowhere"/.test(L.out) && /MISSING +cloudflared/.test(L.out));
    renameSync(P + '/unreal/Packaged', D + '/别处 game'); const M = boot(); OK('游戏不在：说放哪儿', await M.done === 3 && /MISSING +The game\. Copy its folder/.test(M.out)); const N = await up([], { BOOTH_GAME: `"${D}/别处 game/Linux"` }); await quit(N);
  },
};

if (role === '--cloudflared') cloudflared(process.argv.slice(3));
else if (role === '--in') {
  tls.createServer({ key: readFileSync(OUT + '/key.pem'), cert: readFileSync(OUT + '/cert.pem') }, (s) => s.on('error', () => {}).once('data', (d) => {       // 「公网入口」：按域名找到活着的隧道
    s.pause(); const t = tunnel(), no = () => s.end('HTTP/1.1 530 x\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'); if (String(d).match(/^host: *([^\s:]+)/im)?.[1] !== t.host || noNet()) { no(); return; }
    const o = net.connect(t.port, '127.0.0.1', () => { o.write(d); s.pipe(o).pipe(s); }).on('error', no).on('close', () => s.destroySoon()); s.on('close', () => o.destroy());
  })).listen(EDGE, '127.0.0.1');
  setTimeout(() => { OK('没超时', false); process.exit(1); }, 285000); try { await SCENES[scene](); } catch (e) { OK('跑完', false, e.stack); } OK('没有往外连', !text('leaks'), text('leaks')); process.exit(fail ? 1 : 0);
} else {
  const todo = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(SCENES), bad = [], T = Date.now(); mkdirSync(OUT, { recursive: true });
  execFileSync('openssl', ['req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-days', '2', '-subj', '/CN=fake', '-keyout', OUT + '/key.pem', '-out', OUT + '/cert.pem'], { stdio: 'ignore' });
  const one = (n) => new Promise((ok) => {
    const d = `${OUT}/${n}`, p = `${d}/金明池 booth`, g = `${p}/unreal/Packaged/Linux/JinMingChi/Binaries/Linux`; rmSync(d, { recursive: true, force: true }); for (const x of [g, `${p}/unreal/Tools/booth`, `${d}/bin`]) mkdirSync(x, { recursive: true });
    for (const x of ['tools', 'src', 'fonts', 'row.html', 'phone.css', 'package.json']) cpSync(ROOT + x, `${p}/${x}`, { recursive: true }); cpSync(HERE + '/start.mjs', `${p}/unreal/Tools/booth/start.mjs`);
    writeFileSync(`${d}/bin/cloudflared`, `#!/bin/sh\nexec '${process.execPath}' '${ME}' --cloudflared "$@"\n`, { mode: 0o755 }); writeFileSync(`${g}/JinMingChi`, GAME(d), { mode: 0o755 }); writeFileSync(`${d}/outside.mjs`, OUTSIDE); writeFileSync(`${d}/windows.mjs`, WINDOWS);
    const c = spawn('unshare', ['-rnpf', '--mount-proc', '--kill-child', 'sh', '-c', `ip link set lo up; ip link add lan0 type dummy; ip addr add ${LAN}/24 dev lan0; ip link set lan0 up; exec "$@"`, 'sh', process.execPath, ME, '--in', n], { env: { ...process.env, OUT }, stdio: ['ignore', 'pipe', 'inherit'] }); let s = '';
    c.stdout.on('data', (x) => { s += x; }); c.on('close', (code) => { console.log(`${n}\n${s}`); if (code) bad.push(n); ok(); });
  });
  const web = todo.filter((n) => /phones\(\)/.test(SCENES[n])), rest = todo.filter((n) => !web.includes(n)), lane = async (q) => { while (q.length) await one(q.shift()); };      // 要开浏览器的排一条队，一次一个
  await Promise.all([lane(web).then(() => lane(rest)), ...Array.from({ length: (+process.env.JOBS || 6) - 1 }, () => lane(rest))]); console.log(bad.length ? `没过：${bad.join('，')}` : `全部通过，${since(T)}`); process.exit(bad.length ? 1 : 0);
}
