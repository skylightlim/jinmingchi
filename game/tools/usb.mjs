// npm run usb：手机用数据线玩，消息不出这台笔电（往返约 10ms，公共中转要 600ms 以上）。
// 起一个只听 127.0.0.1:9001 的极简 MQTT-over-WebSocket 中转（对应 src/net.js 的 ?b=2），
// 做 adb reverse，在笔电开大屏（tools/screen.sh，走独显）、在手机开划桨页。Ctrl+C 结束。
import http from 'node:http';
import { relay } from './relay.mjs';
import { execFile, spawn } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const PORT = 9001, WEB = 8081;
const ROOM = Math.random().toString(36).slice(2, 7).toUpperCase().padEnd(5, 'X'); // 每次换房间号：上次没关的大屏就不会来抢答

// 自己出网页、不许缓存：python http.server 不发缓存头，改了代码浏览器还在跑旧的
const ROOT = fileURLToPath(new URL('..', import.meta.url));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
const web = http.createServer(async (req, res) => {
  try {
    let p = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (p.endsWith('/')) p += 'index.html';
    const body = await readFile(join(ROOT, p));
    res.writeHead(200, { 'Content-Type': MIME[extname(p)] || 'application/octet-stream', 'Cache-Control': 'no-store' }).end(body);
  } catch (e) { res.writeHead(404).end(); }
});
web.on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${WEB} 已被占用：是不是另一个 npm run usb 还开着？` : e); process.exit(1); });
const server = http.createServer();
server.on('upgrade', relay);
server.on('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${PORT} 已被占用：是不是另一个 npm run usb 还开着？` : e); process.exit(1); });

const adb = (args, cb = () => {}) => execFile('adb', args, cb);
let linked = false;
function tick() { // 拔插之后 reverse 会没掉，所以每 2 秒补一次
  adb(['reverse', `tcp:${PORT}`, `tcp:${PORT}`], (err) => {
    if (err) { if (linked !== null) console.log('等手机：插上数据线、解锁、允许 USB 调试…'); linked = null; return; }
    adb(['reverse', `tcp:${WEB}`, `tcp:${WEB}`]);
    if (linked) return;
    linked = true;
    console.log('手机已接上');
    adb(['shell', `am start -a android.intent.action.VIEW -d 'http://localhost:${WEB}/row.html?r=${ROOM}&b=2&debug=1'`]);
  });
}

server.listen(PORT, '127.0.0.1', () => {
  console.log(`本机中转 ws://localhost:${PORT}（Ctrl+C 结束）`);
  web.listen(WEB, '127.0.0.1', open);
});
function open() {
  const url = `http://localhost:${WEB}/?room=${ROOM}&b=2`;
  console.log(`大屏：${url}`);
  if (!process.argv.includes('--no-open')) spawn(join(ROOT, 'tools/screen.sh'), [url], { stdio: ['ignore', 'inherit', 'inherit'], detached: true }).unref();
  tick(); setInterval(tick, 2000);
}
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => process.exit());
