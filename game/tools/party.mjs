// 多人无线：用自签证书在 https 上出网页 + 本机中转（?b=3），大屏走 http://127.0.0.1。
// 一般由 tools/party.sh（npm run party）来跑，它负责开热点。
//   PARTY_IP    手机访问的地址，默认 10.42.0.1（NetworkManager 热点的默认地址）
//   PARTY_WIFI  名称:密码，给了就在大屏上多显示一张 Wi-Fi 二维码
import http from 'node:http';
import https from 'node:https';
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { relay } from './relay.mjs';

const IP = process.env.PARTY_IP || '10.42.0.1', WIFI = process.env.PARTY_WIFI || '';
const TLS_PORT = 8443, LOCAL_PORT = 8082;
const ROOM = Math.random().toString(36).slice(2, 7).toUpperCase().padEnd(5, 'X');
const ROOT = fileURLToPath(new URL('..', import.meta.url));

// 证书放在项目外面，免得跟着网页一起发布出去；每个 IP 一张，留着重用（手机就不用每次再点警告）
const dir = join(homedir(), '.cache/jinmingchi-party'), key = join(dir, `${IP}.key`), cert = join(dir, `${IP}.crt`);
if (!existsSync(cert)) {
  mkdirSync(dir, { recursive: true, mode: 0o700 });
  execFileSync('openssl', ['req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-days', '365',
    '-keyout', key, '-out', cert, '-subj', `/CN=${IP}`, '-addext', `subjectAltName=IP:${IP}`, '-addext', 'extendedKeyUsage=serverAuth'], { stdio: 'ignore' });
}

// 只给游戏要用的文件
const ALLOW = /^\/(index\.html|row\.html|style\.css|phone\.css|(src|vendor|fonts|phone|models|audio)\/.+)$/;
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.ogg': 'audio/ogg', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
async function files(req, res) {
  try {
    let p = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (p === '/') p = '/index.html';
    if (!ALLOW.test(p) || p.includes('/.')) throw 0;
    const body = await readFile(join(ROOT, p));
    res.writeHead(200, { 'Content-Type': MIME[extname(p)] || 'application/octet-stream', 'Cache-Control': 'no-cache' }).end(body);
  } catch (e) { res.writeHead(404).end(); }
}
const listen = (server, port, host) => new Promise((ok) => {
  server.on('upgrade', relay);
  server.once('error', (e) => { console.error(e.code === 'EADDRINUSE' ? `${port} 已被占用：是不是另一个 npm run party 还开着？` : e.message); process.exit(1); });
  server.listen(port, host, ok);
});
await listen(https.createServer({ key: readFileSync(key), cert: readFileSync(cert) }, files), TLS_PORT, process.env.PARTY_BIND || IP);
await listen(http.createServer(files), LOCAL_PORT, '127.0.0.1');

const q = new URLSearchParams({ room: ROOM, b: '3', phone: `https://${IP}:${TLS_PORT}/row.html` });
if (WIFI) q.set('wifi', WIFI);
const url = `http://127.0.0.1:${LOCAL_PORT}/?${q}`;
console.log(`手机：https://${IP}:${TLS_PORT}/row.html?r=${ROOM}&b=3\n大屏：${url}\nCtrl+C 结束`);
if (!process.argv.includes('--no-open')) spawn(join(ROOT, 'tools/screen.sh'), [url], { stdio: ['ignore', 'inherit', 'inherit'], detached: true }).unref();
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => process.exit());
