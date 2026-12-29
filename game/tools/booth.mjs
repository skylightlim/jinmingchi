// npm run booth：正式活动用。不靠公共 MQTT 中转，也不用把网页放到网上：
//   本机起一个只听 127.0.0.1 的网页 + 中转（同源 /mqtt，对应 src/net.js 的 ?b=3），
//   再用 Cloudflare Tunnel 把它变成一个真 https 网址（证书有效，手机不弹警告，体感权限照常）。
//   手机走自己的流量连这个网址；大屏直接读本机，不再每次从网上下载 36 MB 的模型。
//   二维码还是只有一张（见 src/screen.js 的 phoneUrl）。
// 默认用免费的「快速隧道」（不用账号，每次网址不同，没有可用性保证）。
// 想要固定网址：先在 Cloudflare 建好命名隧道（cloudflared tunnel login / create / route dns），再
//   BOOTH_TUNNEL=隧道名 BOOTH_HOST=game.example.com npm run booth
// 隧道断了会自己重开；快速隧道重开后网址会变，大屏会带着新网址重开，已经在玩的手机要重新扫码。
import http from 'node:http';
import https from 'node:https';
import { spawn, execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { relay } from './relay.mjs';

const PORT = +process.env.BOOTH_PORT || 8083;
const NAMED = process.env.BOOTH_TUNNEL || '', FIXED = process.env.BOOTH_HOST || '';
const ROOM = Math.random().toString(36).slice(2, 7).toUpperCase().padEnd(5, 'X');
const ROOT = fileURLToPath(new URL('..', import.meta.url));
const OPEN = !process.argv.includes('--no-open');

// 隧道是公开的：只给游戏要用的文件（不给 models/src 里的 .blend、工具、备份）
const ALLOW = /^\/(index\.html|row\.html|style\.css|phone\.css|(src|vendor|fonts|phone|audio)\/.+|models\/[^/]+\.(glb|hdr|ktx2))$/;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.hdr': 'application/octet-stream', '.ktx2': 'image/ktx2', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
const server = http.createServer(async (req, res) => {
  try {
    let p = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (p === '/') p = '/index.html';
    if (!ALLOW.test(p) || p.includes('/.')) throw 0;
    const body = await readFile(join(ROOT, p));
    res.writeHead(200, { 'Content-Type': MIME[extname(p)] || 'application/octet-stream', 'Cache-Control': 'no-cache' }).end(body);
  } catch (e) { res.writeHead(404).end(); }
});
server.on('upgrade', relay);
server.on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${PORT} 已被占用：是不是另一个 npm run booth 还开着？` : e.message); process.exit(1); });

function cloudflared() {
  try { execFileSync('cloudflared', ['--version'], { stdio: 'ignore' }); return 'cloudflared'; } catch (e) { /* 不在 PATH */ }
  console.error('找不到 cloudflared：sudo pacman -S cloudflared（或从 github.com/cloudflare/cloudflared/releases 下载放进 PATH）');
  process.exit(1);
}

let tunnel = null, host = '', screenUrl = '', stopping = false;
function startTunnel() {
  const args = NAMED ? ['tunnel', '--no-autoupdate', 'run', '--url', `http://127.0.0.1:${PORT}`, NAMED]
    : ['tunnel', '--no-autoupdate', '--url', `http://127.0.0.1:${PORT}`];
  tunnel = spawn(cloudflared(), args, { stdio: ['ignore', 'pipe', 'pipe'] });
  let found = !!NAMED;
  if (NAMED) ready(FIXED);
  const scan = (chunk) => {
    const s = chunk.toString();
    if (process.env.BOOTH_VERBOSE) process.stderr.write(s);
    const m = !found && s.match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/);
    if (m) { found = true; ready(new URL(m[0]).host); }
  };
  tunnel.stdout.on('data', scan);
  tunnel.stderr.on('data', scan);
  tunnel.on('exit', (code) => {
    if (stopping) return;
    console.log(`隧道断了（${code}），3 秒后重开…`);
    setTimeout(startTunnel, 3000);
  });
}

// 新开的快速隧道，域名要 1–2 分钟才在公共 DNS 里查得到；手机太早扫码会打不开，还会把「查无此名」记上一分钟。
// 所以等公共 DNS（dns.google，绕开这台笔电自己的 DNS 缓存）查到、网页真能经隧道打开，才开大屏、出二维码。
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
async function publicIp(h) {
  try {
    const j = await (await fetch(`https://dns.google/resolve?name=${h}&type=A`, { signal: AbortSignal.timeout(4000) })).json();
    return j.Status === 0 ? j.Answer?.find((a) => a.type === 1)?.data : '';
  } catch (e) { return null; } // 场地网络连不上 dns.google：交给本机 DNS
}
const opens = (h, ip) => new Promise((ok) => {
  const req = https.get({ host: ip || h, servername: h, path: '/row.html', headers: { host: h }, timeout: 5000 }, (res) => { res.resume(); ok(res.statusCode === 200); });
  req.on('error', () => ok(false));
  req.on('timeout', () => { req.destroy(); ok(false); });
});
async function ready(h) {
  if (!h) { console.error('命名隧道要同时给 BOOTH_HOST（隧道绑定的域名）'); process.exit(1); }
  const phone = `https://${h}/row.html`, changed = host && host !== h, t0 = Date.now();
  host = h;
  console.log(`隧道：https://${h}，等它在公共 DNS 里生效（快速隧道一般 1–2 分钟）…`);
  let ok = false;
  while (!ok && host === h && Date.now() - t0 < 240000) {
    const ip = await publicIp(h);
    ok = ip !== '' && await opens(h, ip);
    if (!ok) await sleep(4000);
  }
  if (host !== h) return; // 等的时候隧道又重开了
  if (!ok) console.log('4 分钟还没通：先开大屏，手机扫码打不开就过一会儿再扫');
  screenUrl = `http://127.0.0.1:${PORT}/?${new URLSearchParams({ room: ROOM, b: '3', phone })}`;
  console.log(`${ok ? `隧道已通（${Math.round((Date.now() - t0) / 1000)} 秒）\n` : ''}手机：${phone}?r=${ROOM}&b=3\n大屏：${screenUrl}\nCtrl+C 结束`);
  if (OPEN && (changed || !ready.opened)) {
    ready.opened = true;
    spawn(join(ROOT, 'tools/screen.sh'), [screenUrl], { stdio: ['ignore', 'inherit', 'inherit'], detached: true }).unref();
  }
}

server.listen(PORT, '127.0.0.1', () => { console.log(`本机网页 + 中转：http://127.0.0.1:${PORT}，正在开隧道…`); startTunnel(); });
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { stopping = true; tunnel?.kill(); process.exit(); });
