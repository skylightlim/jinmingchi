// 网页版 faces.js 的顶点着色器原样编译，用变换反馈把每个点推到哪、法线转到哪、这个人的肤色胡子……读出来，给 Tests/faces.py 对。
// 用法：node unreal/Tests/golden-faces.mjs → Tests/build/golden/faces.json
import http from 'node:http';
import { spawn } from 'node:child_process';
import { readFile, mkdtemp, rm, writeFile, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
const ROOT = fileURLToPath(new URL('../..', import.meta.url)), OUT = ROOT + 'unreal/Tests/build/golden/faces.json', CHROME = process.env.CHROME || '/usr/bin/chromium';
const PAGE = '<!doctype html><script type="importmap">{"imports":{"three":"/vendor/three.module.min.js"}}</script>';
const srv = http.createServer(async (q, r) => { const p = normalize(new URL(q.url, 'http://x').pathname); let b = null; try { b = p === '/' ? PAGE : await readFile(join(ROOT, p)); } catch {} r.writeHead(b === null ? 404 : 200, { 'Content-Type': p.endsWith('js') ? 'text/javascript' : p === '/' ? 'text/html' : 'application/octet-stream' }).end(b ?? ''); });
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const dir = await mkdtemp(join(tmpdir(), 'jmc-faces-')), br = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', '--enable-unsafe-swiftshader', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((ok) => { let s = ''; br.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); });
const ws = new WebSocket(wsUrl); await new Promise((ok) => { ws.onopen = ok; }); let id = 0; const wait = new Map(); let loaded; ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)(m); wait.delete(m.id); } else if (m.method === 'Page.loadEventFired') loaded?.(); };
const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => { const n = ++id; wait.set(n, (m) => (m.error ? no(new Error(method + m.error.message)) : ok(m.result))); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });
const run = async () => {
  const f = await import('/src/faces.js'); await f.loadFaceGrid('/models/faces.bin');
  const gl = new OffscreenCanvas(8, 8).getContext('webgl2'); const G = f.faceGrid.uFaceGrid.value, im = G.image, N = 600, out = { q: [], n: [], runs: [] };
  let s = 12345; const R = () => (s = (s * 16807) % 2147483647) / 2147483647; const pos = new Float32Array(N * 3), nor = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { pos.set([-.17 + .23 * R(), -.21 + .35 * R(), -.1 + .2 * R()], i * 3); const a = [R() - .5, R() - .5, R() - .5], l = Math.hypot(...a); nor.set(a.map((v) => v / l), i * 3); }
  out.q = [...pos]; out.n = [...nor];
  const VS = '#version 300 es\n#define varying out\n#define texture2D texture\n#define FACE_SEED uFaceSeed\nprecision highp float; precision highp int; precision highp sampler3D;\nin vec3 position; in vec3 normal; out vec3 oD; out vec3 oN;\n' + f.FACE_VS_PARS + '\nvoid main() { vec3 objectNormal = normal;\n' + f.FACE_VS_NORMAL + '\noD = faceD; oN = objectNormal; vFaceM = vec3(0.); vFaceH = vec3(0.); gl_Position = vec4(0.); }';
  const mk = (t, src) => { const h = gl.createShader(t); gl.shaderSource(h, src); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); return h; };
  const P = gl.createProgram(); gl.attachShader(P, mk(gl.VERTEX_SHADER, VS)); gl.attachShader(P, mk(gl.FRAGMENT_SHADER, '#version 300 es\nprecision highp float; out vec4 c; void main() { c = vec4(1.); }')); gl.bindAttribLocation(P, 0, 'position'); gl.bindAttribLocation(P, 1, 'normal');
  gl.transformFeedbackVaryings(P, ['oD', 'oN', 'vFaceA', 'vFaceB', 'vExpression', 'vGaze'], gl.INTERLEAVED_ATTRIBS); gl.linkProgram(P); if (!gl.getProgramParameter(P, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(P)); gl.useProgram(P);
  [pos, nor].forEach((a, i) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, a, gl.STATIC_DRAW); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 0, 0); });
  gl.bindTexture(gl.TEXTURE_3D, gl.createTexture()); gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA16F, im.width, im.height, im.depth, 0, gl.RGBA, gl.HALF_FLOAT, im.data); for (const k of ['TEXTURE_MIN_FILTER', 'TEXTURE_MAG_FILTER']) gl.texParameteri(gl.TEXTURE_3D, gl[k], gl.LINEAR); for (const k of ['S', 'T', 'R']) gl.texParameteri(gl.TEXTURE_3D, gl['TEXTURE_WRAP_' + k], gl.CLAMP_TO_EDGE);
  const U = (n, v) => { const l = gl.getUniformLocation(P, n); if (!l) return; if (typeof v === 'number') gl.uniform1f(l, v); else gl.uniform4f(l, v.x, v.y, v.z, v.w); }; const W = 19, B = gl.createBuffer(); gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, B); gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER, N * W * 4, gl.DYNAMIC_READ); gl.enable(gl.RASTERIZER_DISCARD);
  U('uFaceGridLo', f.faceGrid.uFaceGridLo.value); U('uFaceGridN', f.faceGrid.uFaceGridN.value); U('uFaceFrame', { x: 0, y: 0, z: 0, w: 1 });
  for (const kind of ['Scholar', 'Worker', 'Lady', 'Boy', 'Girl', 'Press', 'Anchor', 'Rower', 'Drummer', 'Steersman']) { const u = f.faceUniforms(kind, null); U('uFaceKind', u.uFaceKind.value); U('uFaceKind2', u.uFaceKind2.value);
    for (const [seed, joy, t] of [[f.seedAt(3.01, 5.13), 0, 1.3], [f.seedAt(12.7, -26.1), .6, 7.77], [f.seedAt(-40.2, -27.3), 1, 100.4]]) { U('uFaceSeed', seed); U('uFaceJoy', joy); U('uFaceTime', t);
      gl.beginTransformFeedback(gl.POINTS); gl.drawArrays(gl.POINTS, 0, N); gl.endTransformFeedback(); const d = new Float32Array(N * W); gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER, 0, d); const e = gl.getError(); if (e) throw new Error('GL ' + e);
      const D = [], O = []; for (let i = 0; i < N; i++) { D.push(...d.subarray(i * W, i * W + 3)); O.push(...d.subarray(i * W + 3, i * W + 6)); } out.runs.push({ kind, seed, joy, t, d: D, n: O, a: [...d.subarray(6, 10)], b: [...d.subarray(10, 14)], e: [...d.subarray(14, 17)], g: [...d.subarray(17, 19)] }); } }
  out.gpu = gl.getParameter(gl.RENDERER); return JSON.stringify(out);
};
let code = 0;
try {
  const { targetId } = await cdp('Target.createTarget', { url: 'about:blank' }), { sessionId: S } = await cdp('Target.attachToTarget', { targetId, flatten: true }); await cdp('Page.enable', {}, S);
  const p = new Promise((ok) => { loaded = ok; }); await cdp('Page.navigate', { url: `http://127.0.0.1:${srv.address().port}/` }, S); await p;
  const r = await cdp('Runtime.evaluate', { expression: `(${run})()`, awaitPromise: true, returnByValue: true }, S); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  await mkdir(ROOT + 'unreal/Tests/build/golden', { recursive: true }); await writeFile(OUT, r.result.value); const j = JSON.parse(r.result.value); console.log(`${j.runs.length} 张脸 × ${j.q.length / 3} 点（${j.gpu}）→ ${OUT}`);
} catch (e) { console.error(e); code = 1; } finally { br.kill(); srv.close(); await rm(dir, { recursive: true, force: true }).catch(() => {}); }
process.exit(code);
