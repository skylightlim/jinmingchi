// 展位当天用：双击 start.cmd 就是跑这个。
// 网页 + 中转 + 隧道原样用 tools/booth.mjs（放在子进程里，不让它开浏览器）；等它给出手机网址，再带着网址开打包好的 Unreal 大屏。
// 游戏、中转、隧道，谁死了谁自己回来。隧道重开后网址会变：带新网址重开大屏，有真人在比就先等比完。
//   node start.mjs                      正式用，要有网、有 cloudflared
//   node start.mjs --offline            没网试机：手机连同一个 Wi-Fi 扫码（http 网页读不到体感，只能点「划」）
//   node start.mjs -boats=3 -demo=60    单横线的参数原样交给游戏，见 JmcScreen.cpp
// 环境变量：BOOTH_GAME 游戏在哪个文件夹；BOOTH_LOAD 开场最多等几秒（300）；BOOTH_PORT、BOOTH_TUNNEL、BOOTH_HOST 同 tools/booth.mjs（固定网址的话，隧道断了不用重新扫码）。
// 窗口里的字给现场的人看，用英文，和 OPERATOR.md 对得上；细节都记在 unreal/Saved/booth.log。
import { execFileSync, spawn } from 'node:child_process';
import dgram from 'node:dgram';
import { EventEmitter } from 'node:events';
import { appendFileSync, existsSync, mkdirSync, readdirSync, renameSync, statSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import { syncBuiltinESMExports } from 'node:module';
import net from 'node:net';
import { networkInterfaces } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Worker } from 'node:worker_threads';

const ME = fileURLToPath(import.meta.url), HERE = path.dirname(ME), UNREAL = path.resolve(HERE, '../..'), ROOT = path.dirname(UNREAL);
const WIN = process.platform === 'win32', ARGS = process.argv.slice(2), LOAD = (+process.env.BOOTH_LOAD || 300) * 1000, sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

// ---------- 子进程：网页 + 中转 + 隧道 ----------
async function serve() {
  const bye = () => { if (!process.emit('SIGTERM')) process.exit(); };       // 启动器没了，stdin 就断：走 booth.mjs 自己的收摊
  process.stdin.on('end', bye).on('close', bye).on('error', bye).resume();
  // Windows 的 normalize 把 / 换成 \，booth.mjs 的白名单就谁都不认，手机打开全是 404：/ 开头的（网址）换成自己这个（不能借 path.posix.normalize：在 Linux 上它就是 path.normalize，会自己叫自己）。
  // 别的（C:\…）一定要交还给原来那个：Windows 上 path 就是 path.win32，path.join 里头调的也是它，一起拦下来的话文件一个都读不到，又全是 404。
  // 网址里不该有反斜杠和冒号，一律不给，免得有人借它们跳出目录（隧道是公开的）
  const real = path.normalize;
  path.normalize = (p) => (p[0] !== '/' ? real(p) : /[\\:]/.test(p) ? '' : '/' + p.split('/').reduce((o, x) => { if (x === '..') o.pop(); else if (x && x !== '.') o.push(x); return o; }, []).join('/')); syncBuiltinESMExports();
  if (!ARGS.includes('--offline')) { await import('../../../tools/booth.mjs'); return; }

  const { relay } = await import('../../../tools/relay.mjs'), { randomRoom } = await import('../../../src/net.js'), port = +process.env.BOOTH_PORT;
  const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2' };
  // 手机要连得到的那个地址。虚拟网卡、联机用的 VPN 不算，没分到地址的（169.254）也不算；别写 lo：Windows 自己开的热点叫 Local Area Connection* 2
  const all = Object.entries(networkInterfaces()).filter(([n]) => !/^(docker|br-|veth|virbr|tun|wg|tailscale|vEthernet|VirtualBox|VMware|Radmin|Hamachi|ZeroTier)/i.test(n)).flatMap(([, a]) => a).filter((a) => a.family === 'IPv4' && !a.internal && !a.address.startsWith('169.254.')).map((a) => a.address);
  // 剩下不止一个，就用系统往外走的那张：UDP 的 connect 只查路由，不发包
  const s = dgram.createSocket('udp4').on('error', () => {}), out = await new Promise((ok) => s.connect(9, '192.0.2.1', (e) => ok(e ? '' : s.address().address))), ip = all.includes(out) ? out : all[0] ?? '127.0.0.1'; s.close();
  const srv = http.createServer(async (q, r) => {
    try {
      const p = path.normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)); if (!/^\/(row\.html|phone\.css|(src|fonts)\/.+)$/.test(p) || p.includes('/.')) throw 0;
      const body = await readFile(path.join(ROOT, p)); r.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream', 'Cache-Control': 'no-cache' }).end(body);
    } catch { r.writeHead(404).end(); }
  });
  srv.on('upgrade', relay); srv.on('error', (e) => { console.error(e.message); process.exit(1); });
  srv.listen(port, ip === '127.0.0.1' ? ip : '0.0.0.0', () => console.log(`大屏：http://127.0.0.1:${port}/?${new URLSearchParams({ room: randomRoom(), b: '3', phone: `http://${ip}:${port}/row.html` })}`));
}

// ---------- 窗口里的字 ----------
// 打印放到另一条线程：老式的 Windows 控制台里用鼠标点一下窗口，写字的人就被卡住，直到按键；看门的不能陪着停
const LOG = path.join(UNREAL, 'Saved/booth.log');
let pen = null, owed = 0;
const log = (s) => { try { appendFileSync(LOG, `${new Date().toLocaleString('sv')}  ${s}\n`); } catch { /* 记不了就算了 */ } };
const put = (s) => { log(s); owed++; pen.postMessage(s + '\n'); }, say = (s) => put(`${new Date().toTimeString().slice(0, 8)}  ${s}`);
const SAY = {
  net: 'No internet. Connect this laptop to Wi-Fi or to a phone hotspot. The booth carries on by itself once it is back.',
  wait: 'Getting the phone link. This usually takes 1 to 2 minutes.',
  lost: 'The QR code does not work right now. Getting the phone link back, usually 1 to 2 minutes.',
  dead: 'The phone link is not answering. If it stays like this for 2 minutes, a new QR code follows by itself.',
  load: 'Starting the game. This can take a minute or two, longer the very first time.',
  race: 'The new phone link is ready. Waiting for the race to finish before showing it.',
  off: 'Running without internet. Phones must be on the same Wi-Fi as this laptop, and players tap the button instead of pulling the phone. If Windows asks about Node.js, click Allow.',
  run: 'All running. Visitors can scan the QR code on the big screen.',
};

// ---------- 找游戏 ----------
// 直接开里面那个 exe。最外层的 JinMingChi.exe 只是个引子，杀了它游戏还在
const NAME = 'JinMingChi', [PLAT, BIN, EXE] = WIN ? ['Windows', 'Win64', /^JinMingChi(-Win64-\w+)?\.exe$/i] : ['Linux', 'Linux', /^JinMingChi(-Linux-\w+)?$/], INNER = `${NAME}/Binaries/${BIN}`;
const list = (d, f) => { try { return readdirSync(d, { withFileTypes: true }).filter(f).map((x) => path.join(d, x.name)); } catch { return []; } };
function findGame() {
  const exe = (d) => list(d, (x) => x.isFile() && EXE.test(x.name)).sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0];
  const set = (process.env.BOOTH_GAME || '').trim().replace(/^"|"$/g, '');
  if (set) { const d = /\.exe$/i.test(set) ? path.dirname(set) : set; return [`${PLAT}/${INNER}`, INNER, `Binaries/${BIN}`, ''].map((s) => exe(path.join(d, s))).find(Boolean); }
  const dirs = (b) => [b, ...list(b, (x) => x.isDirectory())];      // Packaged 里多找一层：Windows 解压 zip 时常会多套一个文件夹
  return [HERE, ...dirs(path.join(UNREAL, 'Packaged')), UNREAL, path.join(UNREAL, 'Saved/StagedBuilds'), ROOT, path.dirname(ROOT)].flatMap(dirs).map((d) => exe(path.join(d, INNER))).find(Boolean);
}

// 游戏根本没跑起来时，Windows 给的码 → 该跟人说什么（OPERATOR.md 里有同样的几行）；别的码都算游戏自己关的，不在这里
const why = (code) => {
  // 缺 DLL、DLL 太旧、DLL 对不上号：都是同一个安装包能修，打包时用 -prereqs 放在游戏文件夹里
  if ([0xc0000135, 0xc0000139, 0xc000007b].includes(code)) return `Windows lacks a part the game needs. Double-click ${path.resolve(path.dirname(GAME), '../../..', 'Engine/Extras/Redist/en-us/vc_redist.x64.exe')}, accept the install, then start the booth again.`;
  if (WIN && ['UNKNOWN', 'EPERM', 'EACCES'].includes(code)) return 'Windows blocks the game. Ask whoever set this up, or see "Windows blocks the game" in OPERATOR.md. The booth keeps trying.';
  return { EFTYPE: 'The game file is damaged. Copy the whole game folder onto this laptop again.', ENOENT: 'The game file is gone. Copy the game folder onto this laptop again. If it disappears again, see "Windows blocks the game" in OPERATOR.md.' }[code];
};

// ---------- 看门 ----------
let GAME = '', NET = null, stopping = false, offline = ARGS.includes('--offline'), online = true, shown = '', last = Date.now();
let relay = null, relayAt = 0, relayBad = 0, port = +process.env.BOOTH_PORT || 8083;
let link = null;                                      // 手机网址：{ key, room, phone, port, down 隧道断了, ok 从外面绕一圈通过, bad 从什么时候起不通 }
let game = null, gameAt = 0, gameBad = 0, mute = 0;   // { p, key, born, seen 最近一次出声, why 我们自己关的, swapBy }
let tap = null, st = null;                            // 在本机中转上旁听大屏发给手机的状态：比到哪儿了、有没有真人、还活着没有

// 连同它的孩子一起结束。Windows 上 libuv 把每个子进程放进「主人没了就一起关」的作业对象，杀它本人就够；别处每个子进程自成一组，杀整组
const kill = (p) => { if (p?.pid) try { if (WIN) p.kill('SIGKILL'); else process.kill(-p.pid, 'SIGKILL'); } catch { /* 已经没了 */ } };
const reach = (u, any) => fetch(u, { method: 'HEAD', signal: AbortSignal.timeout(8000) }).then((r) => any || r.ok, () => false);
const hasNet = () => reach('https://api.trycloudflare.com/', true);   // 快速隧道本来就要连它

function startRelay() {
  const p = relay = start(process.execPath, [ME, '--relay', offline ? '--offline' : '--no-open'], { stdio: ['pipe', 'pipe', 'pipe'], detached: !WIN, env: { ...process.env, BOOTH_PORT: port, BOOTH_VERBOSE: '1' } }), born = Date.now();
  let taken = false, open = false;                    // open：中转刚说过隧道通了
  const line = (s) => {
    if (s.trim()) log('    ' + s); if (relay !== p) return;
    const m = s.match(/http:\/\/127\.0\.0\.1:(\d+)\/\?(room=\S+)/);
    if (m) {
      const q = new URLSearchParams(m[2]), l = { room: q.get('room'), phone: q.get('phone'), port: m[1], down: false, ok: false, bad: 0 }; l.key = `${l.room} ${l.phone} ${l.port}`;
      if (link?.key !== l.key) say(`Phone link: ${l.phone}?r=${l.room}&b=3`);
      link = l; relayBad = 0; if (open) probe();       // 趁刚通马上自己绕一圈：成过一次，以后不通才算数。中转没说通就别急着查，免得本地 DNS 记住「没有这个名字」
    } else if (s.includes('隧道断了')) { open = false; if (link) link.down = true; }
    else if (s.includes('隧道已通')) open = true;
    else if (s.includes('还没通')) say('The phone link is slow today. If phones cannot open it yet, wait a minute and scan again.');
    else if (s.includes('找不到 cloudflared')) { offline = p.why = true; say(`cloudflared, the program that makes the phone link, is missing. Put cloudflared.exe into ${HERE}. Until then the booth runs without internet.`); }
    else if (/已被占用|EADDRINUSE|EACCES/.test(s)) { taken = true; port += s.includes('EACCES') ? 100 : 1; }          // 端口有人用：换下一个。EACCES 是 Windows 留给 Hyper-V、WSL 的，一留就是一段，跳远一点
  };
  for (const o of p.pid ? [p.stdout, p.stderr] : []) { let buf = ''; o.setEncoding('utf8').on('data', (d) => { const a = (buf + d).split(/\r?\n/); buf = a.pop(); a.forEach(line); }); }
  p.stdin?.on('error', () => {});
  p.on('error', (e) => { log(e.message); if (!p.pid) p.emit('exit', e.code); }).on('exit', (code, sig) => {
    kill(p); if (relay !== p || stopping) return;
    relay = link = null; log(`relay exit ${code ?? sig}`);
    if (taken || p.why) { relayAt = 0; return; }
    relayBad = Date.now() - born < 20000 ? relayBad + 1 : 1; relayAt = Date.now() + Math.min(15, 2 ** relayBad) * 1000;
    if (relayBad < 3) say('The relay stopped. Starting it again.');
    else if (relayBad === 3) say(`The relay keeps stopping. Restart the laptop and try again. Details for whoever set this up: ${LOG}`);
  });
}
const renew = (s) => { say(s); if (relay) { relay.why = true; kill(relay); } };

function startGame() {
  const l = link, g = game = { key: l.key, born: Date.now(), seen: 0, why: false, swapBy: 0 };
  const broker = `ws://127.0.0.1:${l.port}/mqtt`;
  g.p = start(GAME, [`-room=${l.room}`, '-b=3', `-broker=${broker}`, `-phone=${l.phone}`,
    '-httpproxy=""',      // 5.9 的 WebSocket 跟着 Windows 的系统代理走，连 127.0.0.1 也是；VPN 关了却留下代理设置，大屏就连不上中转。空的 = 不走代理
    '-unattended',        // 崩了、显存不够都不弹窗，直接退出，这边才好重开
    '-noscreenmessages', '-NoDebugExecBindings',      // Development 包：显存、Nanite 缓冲不够时引擎会往画面上印英文警告；按 ; 会切到自由镜头。都不要
    '-fullscreen',        // 有人按过 F 换成窗口，下次重开也还是铺满屏幕（想要窗口：start.cmd 那行后面加 -windowed，它说了算）
    // 但 -unattended 会顺手关掉高 DPI，放大过的 4K 屏上画面会糊：在这里开回来。Shipping 包不认 -ini，要写进 Config/DefaultEngine.ini
    '-ini:Engine:[/Script/Engine.UserInterfaceSettings]:bAllowHighDPIInGameMode=True,[/Script/Engine.UserInterfaceSettings]:bAllowHighDpiWhenUnattended=True',
    ...ARGS.filter((a) => /^-[^-]/.test(a)).map((a) => a.replace(/^(-wifi=)([^"\s]+)$/, '$1"$2"'))], {   // 引号：密码里的逗号、括号会让 FParse 提前收尾
     stdio: 'ignore', detached: !WIN });
  tap?.close(); st = null; NET.BROKERS[3] = broker;
  tap = NET.link({ room: l.room, role: 'phone', broker: 3, onMsg: (m) => { if (game !== g) return; g.seen = Date.now(); mute = 0; if (m.t === 'st') st = m; }, onStatus: (s) => { if (s === 'online' && g.seen) g.seen = Date.now(); } });
  const gone = (code, sig) => {
    if (game !== g) return;
    game = null; kill(g.p); if (stopping) return;
    const t = Date.now(), sec = Math.round((t - g.born) / 1000); log(`game exit ${code ?? sig} after ${sec} s${g.why ? ' (we closed it)' : ''}`);
    if (g.why) { gameBad = 0; gameAt = t + 1000; return; }
    gameBad = sec < 60 ? gameBad + 1 : 1; gameAt = t + [1, 1, 3, 10, 30][Math.min(gameBad, 4)] * 1000;
    if (why(code)) say(why(code));
    else if (gameBad < 3) say('The game closed by itself. Starting it again.');
    else if (gameBad === 3) say(`The game keeps closing right after it starts. Restart the laptop and try again. Details for whoever set this up: ${LOG}`);
  };
  g.p.on('error', (e) => { log(e.message); gone(e.code); }).on('exit', gone);
}
// 只有五种错 Node 会走 'error' 事件。Windows 不让开（UNKNOWN、EPERM）、文件坏了（EFTYPE），spawn 当场就抛：不接住，整个启动器跟着倒，start.cmd 再开又倒，没完没了
const start = (file, args, o) => { try { return spawn(file, args, o); } catch (e) { const p = new EventEmitter(); setImmediate(() => p.emit('error', e)); return p; } };
const close = (s) => { if (game && !game.why) { say(s); game.why = true; kill(game.p); } };

function tick() {
  if (stopping) return;                                                               // 正在收摊（窗口被点住时要等半秒）：别又开一个
  const t = Date.now(), g = game;
  if (t - last > 10000 && g) { g.born = t; if (g.seen) g.seen = t; }                  // 笔电睡了一觉刚醒：不算卡住
  last = t;
  if (!relay && t >= relayAt) startRelay();
  if (!g) { if (link && t >= gameAt) startGame(); }
  else if (!g.why) {
    // 有真人在比（倒数到结果页）就等，最多 90 秒；候场和机器人表演赛马上换
    const stale = link && link.key !== g.key, racing = st?.seats.length > 0 && st.ph !== 'lobby' && t - g.seen < 15000;
    g.swapBy = stale ? g.swapBy || t + 90000 : 0;
    if (stale && (!racing || t > g.swapBy)) close('Restarting the game to show the new QR code.');
    // 大屏平时每秒出声，结果页最多静 9 秒。静了 30 秒就是卡死；开场太久没出过声也重开，三次都这样就不折腾了
    else if (tap.up && mute < 3 && t - (g.seen || g.born) > (g.seen ? 30000 : LOAD)) {
      if (g.seen || ++mute < 3) close('The picture froze. Restarting the game.');
      else say('The game runs but does not get through to the phones. Switch off any VPN on this laptop, then press R here.');
    }
  }
  const s = !offline && !online ? 'net' : !link || link.down ? (offline ? '' : game ? 'lost' : 'wait') : !game ? '' : game.swapBy ? 'race' : !game.seen ? 'load' : offline ? 'off' : link.bad && t - link.bad > 45000 ? 'dead' : 'run';
  if (s && s !== shown) say(SAY[shown = s]);
}

// 每 20 秒从外面绕一圈，看手机网址还通不通。网好好的、网址却断了两分钟、船上又没人：隧道成了空壳，换一条
async function probe() {
  const l = link; if (offline || stopping) return;
  if (l && !l.down) { if (await reach(l.phone)) { l.ok = true; l.bad = 0; online = true; return; } if (l.ok) l.bad ||= Date.now(); }
  const was = online; online = await hasNet(); if (online && !was && l?.bad) l.bad = Date.now();
  if (l && l === link && l.bad && online && Date.now() - l.bad > 120000 && !(st?.seats.length > 0)) renew('The phone link went dead. Getting a new one.');
}

async function stop(code = 0, text = 'Stopped. Nothing is left running.') {
  if (stopping) return; stopping = true;
  kill(game?.p); kill(relay); if (text) say(text);
  for (let i = 0; owed && i < 50; i++) await sleep(10);
  if (owed) process.kill(process.pid, 'SIGKILL');                                     // 写字的线程还被卡着，process.exit 会一直等它
  try { process.stdin.setRawMode?.(false); } catch { /* 窗口已经没了 */ }
  process.exit(code);
}

// ---------- 开场 ----------
async function main() {
  try { mkdirSync(path.dirname(LOG), { recursive: true }); } catch { /* 记不了就算了 */ }
  pen = new Worker("const { parentPort: p } = require('worker_threads'), fs = require('fs'); p.on('message', (s) => { try { fs.writeSync(1, s); } catch {} p.postMessage(0); });", { eval: true });
  pen.on('message', () => { owed--; });
  process.on('exit', () => { kill(game?.p); kill(relay); }).on('uncaughtExceptionMonitor', (e) => log(e?.stack ?? e));      // 启动器自己出错，日志里也要有
  for (const s of ['SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK']) process.on(s, () => stop());   // SIGHUP：Windows 上点了窗口的叉
  put('\n  DRAGON BOAT BOOTH.  Leave this window open while the booth runs.\n');

  // 名字当锁：进程没了锁就没了，不留文件
  for (let i = 0; !await new Promise((ok) => { const s = net.createServer(); s.once('error', () => ok(false)).listen(WIN ? '\\\\.\\pipe\\jinmingchi-booth' : '\0jinmingchi-booth', () => ok(true)); }); i++) {
    if (!i) put('  Another booth window is open or still closing. Waiting for it...');
    if (i > 20) return stop(3, 'The booth is already running in another window. Use that one: hold Alt and press Tab until you see it.');
    await sleep(500);
  }

  let bad = 0; const row = (ok, good, miss) => { put(ok ? `  OK       ${good}` : `  MISSING  ${miss}`); if (!ok) bad++; };
  row(+process.versions.node.split('.')[0] >= 22, `Node.js ${process.versions.node}`, `Node.js is too old (${process.versions.node}). Install the LTS version from https://nodejs.org`);
  const lost = ['tools/booth.mjs', 'tools/relay.mjs', 'src/net.js', 'src/phone.js', 'row.html', 'phone.css'].filter((f) => !existsSync(path.join(ROOT, f)));
  row(!lost.length, 'project files', `Part of the project folder is gone (${lost.join(', ')}). Copy the whole folder again.`);
  GAME = findGame();
  row(GAME, `game: ${GAME}`, process.env.BOOTH_GAME ? `No game in "${process.env.BOOTH_GAME}". Correct the BOOTH_GAME line in start.cmd.`
    : `The game. Copy its folder (the one with ${NAME}.exe in it) into ${path.join(UNREAL, 'Packaged')}`);
  if (!offline) {
    let cf = '', no = ''; const ask = () => { try { no = ''; cf = String(execFileSync('cloudflared', ['--version'], { stdio: ['ignore', 'pipe', 'ignore'] })).match(/[\d.]+/)?.[0] || '?'; } catch (e) { no = e.code ?? e.status; } }; ask();
    // 下载来的叫 cloudflared-windows-amd64.exe。资源管理器又把 .exe 藏起来，人照着改名，改出来是 cloudflared.exe.exe：认得出来就替他改好
    if (no === 'ENOENT' && WIN) { const [x] = list(HERE, (x) => x.isFile() && /^cloudflared.*\.exe$/i.test(x.name)); if (x) try { renameSync(x, path.join(HERE, 'cloudflared.exe')); ask(); } catch { /* 改不了就照旧说缺 */ } }
    row(cf, `cloudflared ${cf}`, no === 'ENOENT' ? `cloudflared, the program that makes the phone link. Put cloudflared.exe into ${HERE}`
      : `cloudflared is there but does not run (${no}). See "Windows blocks the game" in OPERATOR.md, the same steps help here. Otherwise get a fresh cloudflared.exe and put it into ${HERE}`);
  }
  if (bad) return stop(3, 'Fix what is marked MISSING, then start again.');
  if (!offline) put((online = await hasNet()) ? '  OK       internet' : '  WAITING  for internet');
  put('\n  Keys in this window:\n    R  restart the game (the picture is frozen)\n    N  new QR code (phones cannot connect)\n    O  play without internet, on or off\n    Q  stop everything\n');

  NET = await import('../../../src/net.js');
  const keys = {
    r: () => { gameBad = gameAt = mute = 0; close('Restarting the game.'); }, n: () => renew('Getting a new QR code.'),
    o: () => { offline = !offline; online = true; renew(offline ? 'Switching to playing without internet.' : 'Switching back to playing over the internet.'); }, q: () => stop(), '\x03': () => stop(),
  };
  if (process.stdin.isTTY) process.stdin.setRawMode(true);
  process.stdin.on('data', (d) => { const s = String(d).normalize('NFKC').toLowerCase(); if (s[0] !== '\x1b') for (const c of s) keys[c]?.(); }).on('error', () => {});
  setInterval(tick, 500); tick();
  for (;;) { await sleep(shown === 'net' ? 5000 : 20000); await probe(); }
}

await (ARGS.includes('--relay') ? serve() : main());
