// 手机：选船、读体感、对时、把每一桨的时刻发给大屏。
import { link } from './net.js';
import { CFG, TEAMS, nearestBeat, judge, GRADE_TEXT, beatAt } from './rules.js';
import { StrokeDetector } from './stroke.js';
import { RealDrum } from './drum.js';
import { Lake } from './lake.js';
import { Chime } from './chime.js';

const Q = new URLSearchParams(location.search), $ = (s) => document.querySelector(s);
const ROOM = (Q.get('r') || '').toUpperCase(), DEBUG = Q.has('debug');
const now = () => performance.now() / 1000;
const ID = (() => { const k = 'jmc-id-' + ROOM; let v = sessionStorage.getItem(k); if (!v) { v = Math.random().toString(36).slice(2, 12); sessionStorage.setItem(k, v); } return v; })();

const me = { team: -1, seat: -1, ready: false, want: -1, sensor: false, strokes: 0, lastK: -1, race: 0, left: false, joinAt: 0, pend: null, pendAt: 0 };
let st = null, offset = null, samples = [], rtt = 0;
const drum = new RealDrum();                  // only used when the big screen says live: a real drum beats
const view = (s) => { if (document.body.dataset.s !== s) document.body.dataset.s = s; scene(); };

// ---------- the lake behind the page, the chime of the winner ----------
const fit = () => document.documentElement.style.setProperty('--vh', innerHeight / 100 + 'px'); fit(); addEventListener('resize', fit);          // the browser's address bar counts in vh, not in innerHeight
const lake = new Lake($('#lake')), chime = new Chime($('#chime'));
function scene() {                             // tells the lake what stands in it
  const at = document.body.dataset.s, mine = st?.seats || [], n = st?.n?.length || 2, mates = [0, 1, 2, 3].filter((k) => k !== me.seat).map((k) => { const s = mine.find((q) => q[1] === me.team && q[2] === k); return { here: !!s, ready: !!s?.[3] }; });
  document.documentElement.classList.toggle('three', n > 2); document.body.classList.toggle('boarding', at === 'conn' && me.want >= 0); document.documentElement.toggleAttribute('data-dim', at === 'race' || at === 'res' || at === 'pick');
  lake.show(at, { boats: n, team: me.team >= 0 ? me.team : me.want, want: me.want >= 0 ? me.want : me.tried, mates, ready: me.ready, dist: st?.dist || [], win: st?.ph === 'result' ? st.win : -1 });
  const won = at === 'res' && st?.win === me.team; if (won !== document.body.classList.contains('won')) { document.body.classList.toggle('won', won); if (won) chime.load().then(() => 0), requestAnimationFrame(() => { if (chime.S) chime.fit(); chime.breath(); }); else chime.on = false; }
}

// ---------- 网络与对时 ----------
if (!ROOM) { $('#connMsg').textContent = '请扫大屏上的二维码进来。'; }
const net = ROOM ? link({ room: ROOM, role: 'phone', broker: +Q.get('b') || 0, local: Q.get('net') === 'local', onMsg, onStatus }) : null;
const send = (o) => net && net.send({ ...o, id: ID });
function onStatus(s) {
  if (s === 'online') { send({ t: 'hi' }); syncClock(5); if (me.want >= 0 && !me.left) send({ t: 'join', team: me.want }); }
  else if (document.body.dataset.s === 'conn') $('#connMsg').textContent = s === 'connecting' ? '正在连上大屏…' : '网络断了，重连中…';
  document.body.classList.toggle('offline', s !== 'online');
}
function syncClock(n) { for (let i = 0; i < n; i++) setTimeout(() => send({ t: 'pi', c: now(), rtt }), i * 130); }
// 大屏时间 = 手机时间 + offset；取往返最快的几次，抖动最小
function onPong(m) {
  const t = now(), r = t - m.c; if (r < 0 || r > 5) return;
  samples.push({ r, off: m.s + r / 2 - t }); samples = samples.slice(-12);
  const best = [...samples].sort((a, b) => a.r - b.r).slice(0, 3);
  offset = best.reduce((s, x) => s + x.off, 0) / best.length; rtt = best[0].r;
}
const screenNow = () => now() + (offset || 0);

function onMsg(m) {
  if (m.t === 'po') { if (m.id === ID) onPong(m); return; }
  if (m.t === 'full' && m.id === ID) { me.tried = me.want; me.want = -1; view('full'); return; }
  if (m.t === 'dr') { if (st && m.race === st.race) { drum.message(m); grades(); } return; }
  if (m.t !== 'st') return;
  if (offset == null && m.now) offset = m.now - now(); // 先粗对，等 pong 再精对
  st = m; render();
}

// ---------- 界面 ----------
function render() {
  if (!st || me.left) return;
  requestAnimationFrame(scene);
  const mine = st.seats.find((s) => s[0] === ID);
  if (mine) {
    me.team = mine[1]; me.seat = mine[2]; me.counted = mine[4] || 0;
    // 点了「准备」先按自己点的显示，等大屏的状态跟上（经中转来回要零点几秒，不然按钮像没反应）
    const srv = !!mine[3]; if (me.pend != null && (srv === me.pend || now() - me.pendAt > 3)) me.pend = null;
    me.ready = me.pend ?? srv;
  } else { me.team = -1; me.seat = -1; }
  st.n.forEach((n, k) => { const e = $('#n' + k), free = CFG.SEATS - n; if (e) e.textContent = free > 0 ? `还有${'零一二三四'[free]}个空位` : '坐满了'; });   // 大屏开了 ?boats=3 时 n 有三项，第三条船的按钮才露出来
  document.querySelectorAll('.team').forEach((b) => { b.hidden = +b.dataset.team >= st.n.length; });
  document.querySelectorAll('.team').forEach((b) => { b.disabled = st.n[b.dataset.team] >= CFG.SEATS && me.team !== +b.dataset.team; });
  const cur = document.body.dataset.s;
  if (me.team < 0) {
    if (cur !== 'full' && cur !== 'bye') view(me.want >= 0 ? 'conn' : 'pick');
    // 选了船却不在船上：大屏把这台手机清掉了（锁屏、切到别的应用超过 8 秒没消息），再上一次船
    if (me.want >= 0) { $('#connMsg').textContent = '正在上船…'; if (now() - me.joinAt > 2) { me.joinAt = now(); send({ t: 'join', team: me.want }); } }
    return;
  }
  const seatView = () => {
    if (cur !== 'seat') { view('seat'); me.strokes = 0; }
    $('#seatName').textContent = `${TEAMS[me.team].name} · ${'一二三四'[me.seat]}号桨`;
    $('#ready').textContent = me.ready ? (st.ret ? '等龙舟回到起点…' : '已就位，等其他人…') : '准备好了'; // 都准备好了也要等船开回来才倒数
    $('#ready').classList.toggle('on', me.ready);
  };
  if (st.ph === 'lobby') seatView();
  else if (st.ph === 'count' || st.ph === 'race') {
    if (cur !== 'race') { view('race'); me.strokes = 0; me.lastK = -1; $('#myStrokes').textContent = 0; document.body.classList.remove('rowing'); $('#grade').textContent = ''; drum.clear(); }
    me.race = st.race;
  } else if (st.ph === 'result') {
    if (me.race !== st.race || cur === 'seat') seatView(); // 结果页时才上船（没划这一场），或已点了「再来一轮」：在座位上等下一场
    else if (cur !== 'res') {
      view('res');
      $('#resTitle').textContent = st.win < 0 ? '并驾齐驱' : st.win === me.team ? '夺标！' : '惜败';
      const s = st.stats[me.team], acc = s.strokes ? Math.round(((s.perfect + s.good * 0.5) / s.strokes) * 100) : 0, solo = st.n[me.team] < 2;
      $('#resMine').innerHTML = `你划了 <b>${me.counted || me.strokes}</b> 桨<br>${solo ? '踩准鼓点' : '全队踩准鼓点'} <b>${acc}%</b>` + (solo ? '' : ` · 齐桨 <b>${s.sync}</b> 次`);
    }
  }
}

document.querySelectorAll('.team').forEach((b) => { const f = lake.flags[+b.dataset.team]; b.addEventListener('pointerdown', () => { f.press = true; }); for (const e of ['pointerup', 'pointercancel', 'pointerleave']) b.addEventListener(e, () => { f.press = false; }); });
document.querySelectorAll('.team').forEach((b) => b.addEventListener('click', async () => {
  me.want = +b.dataset.team; me.left = false; chime.unlock();
  await enableMotion(); keepAwake();
  me.joinAt = now(); send({ t: 'join', team: me.want }); view('conn'); $('#connMsg').textContent = '正在上船…';
}));
const setReady = (v) => { me.pend = v; me.pendAt = now(); send({ t: 'rdy', v }); render(); };
$('#ready').addEventListener('click', () => setReady(!me.ready));
$('#swap').addEventListener('click', () => {   // 换到下一条还有空位的船
  const nb = st?.n?.length || 2; let t = me.team;
  for (let i = 1; i < nb; i++) { const k = (me.team + i) % nb; if ((st?.n?.[k] ?? 0) < CFG.SEATS) { t = k; break; } }
  if (t !== me.team) { me.want = t; send({ t: 'join', team: t }); }
});
const leave = () => { send({ t: 'bye' }); me.left = true; me.want = -1; view('bye'); };
$('#leave').addEventListener('click', leave); $('#leave2').addEventListener('click', leave);
$('#again').addEventListener('click', () => { view('seat'); setReady(true); }); // 再来一轮 = 下一场准备好了（结果页还没走完也算，回候场后不用再点一次）
$('#back').addEventListener('click', () => view('pick'));
$('#rejoin').addEventListener('click', () => { me.left = false; view('pick'); render(); });
addEventListener('pagehide', () => send({ t: 'bye' }));
setInterval(() => { if (!me.left && me.team >= 0) send({ t: 'hb', rtt }); }, 2000);
setInterval(() => { if (!me.left) syncClock(1); }, 4000);

// ---------- 体感 ----------
const det = new StrokeDetector(onStroke);
const sens = +localStorage.getItem('jmc-sens') || 1; det.setSensitivity(sens);
$('#sensIn').value = sens; $('#sensV').textContent = sens.toFixed(2);
$('#sensIn').addEventListener('input', (e) => { const v = +e.target.value; det.setSensitivity(v); localStorage.setItem('jmc-sens', v); $('#sensV').textContent = v.toFixed(2); });

async function enableMotion() {
  if (me.sensor) return;
  try { if (typeof DeviceMotionEvent !== 'undefined' && DeviceMotionEvent.requestPermission) { const r = await DeviceMotionEvent.requestPermission(); if (r !== 'granted') throw 0; } } catch (e) { tapMode(); return; }
  addEventListener('devicemotion', (e) => {
    if (!e.accelerationIncludingGravity || e.accelerationIncludingGravity.x == null) return;
    if (!me.sensor) { me.sensor = true; document.body.classList.remove('tapmode'); }
    const t = now(), g = e.accelerationIncludingGravity, a = e.acceleration, dt = Math.min(0.05, t - (me.moved ?? t)); me.moved = t; det.feed(t, a, g);
    lake.motion(a?.x != null ? { x: g.x - a.x, y: g.y - a.y, z: g.z - a.z } : g, det.vNow, dt); chime.tilt = -lake.roll.to; if (a?.x != null && Math.abs(a.x) > 2) chime.push(-a.x * dt * 1.1);
  });
  setTimeout(() => { if (!me.sensor) tapMode(); }, 2500);
}
function tapMode() { document.body.classList.add('tapmode'); $('#tryMsg').innerHTML = '这台手机没有体感：<br>跟着鼓点点「划」'; }
$('#tap').addEventListener('pointerdown', (e) => { e.preventDefault(); onStroke({ t: now() + CFG.LAG, power: 0.7 }, true); });

function onStroke(s, tap) {
  const cur = document.body.dataset.s;
  if (cur === 'seat') { // 试划
    me.strokes++; $('#tryMsg').innerHTML = me.strokes < 2 ? '感应到了！再来一桨' : `第 <b>${me.strokes}</b> 桨，划得好`; lake.stroke(s.power); return;
  }
  if (cur !== 'race' || !st || st.ph !== 'race' || offset == null) return;
  const ts = s.t + offset - CFG.LAG;
  send({ t: 'sk', ts: +ts.toFixed(3), p: +s.power.toFixed(2), tap: tap ? 1 : undefined });
  if (st.live) { lake.stroke(s.power); drum.stroke(ts - st.t0, s.power); grades(); return; }
  const nb = nearestBeat(ts - st.t0); lake.stroke(s.power, nb && judge(nb.err, s.power).grade); show(nb, s.power);
}
const grades = () => { if (st && offset != null) for (const g of drum.settle(screenNow() - st.t0)) if (g.k >= 0) show(g, g.power); };
function show(nb, power) {
  if (!nb || nb.k <= me.lastK) return;
  me.lastK = nb.k; me.strokes++; $('#myStrokes').textContent = me.strokes; document.body.classList.add('rowing');
  const j = judge(nb.err, power), g = $('#grade');
  g.textContent = GRADE_TEXT[j.grade] + (j.grade === 'off' ? (nb.err < 0 ? '·早' : '·晚') : ''); g.dataset.g = j.grade;
  g.classList.remove('pop'); void g.offsetWidth; g.classList.add('pop');
}
function vibrate(p) { try { navigator.vibrate && navigator.vibrate(p); } catch (e) { /* iOS 不支持 */ } }

// 屏幕常亮
let lock = null;
async function keepAwake() { try { if ('wakeLock' in navigator && !lock) { lock = await navigator.wakeLock.request('screen'); lock.addEventListener('release', () => { lock = null; }); } } catch (e) { /* 不支持就算了 */ } }
document.addEventListener('visibilitychange', () => { if (!document.hidden) { keepAwake(); syncClock(3); send({ t: 'hi' }); } }); // 回到前台：马上要一份最新状态

// ---------- 鼓点：手机也跟着闪、震 ----------
let beatK = 0, raceSeen = -1, seen = null;
function loop() {
  const t = now(); lake.frame(t); chime.frame(t, Math.min(0.05, t - (seen ?? t))); seen = t;
  if (st && offset != null && (st.ph === 'count' || st.ph === 'race') && document.body.dataset.s === 'race') {
    if (raceSeen !== st.race) { raceSeen = st.race; beatK = 0; }
    const rel = screenNow() - st.t0;
    const ct = $('#countText');
    // 外圈收拢：贴住内圈的那一刻就是鼓点
    if (st.live) grades();
    const next = rel < 0 ? Math.floor(rel) + 1 : st.live ? drum.next(rel) ?? rel + 9 : beatAt(beatK), until = next - rel, u = Math.min(1, Math.max(0, until / 0.7)), ap = $('#approach');
    ap.style.transform = `scale(${1 + u * 0.55})`; ap.style.opacity = until < 0.7 ? 0.3 + 0.7 * (1 - u) : 0;
    if (rel < 0) { ct.textContent = ['划', '一', '二', '三'][Math.min(3, Math.ceil(-rel))]; beatK = 0; }
    else { ct.textContent = rel < 0.9 && !me.strokes ? '划' : ''; while (!st.live && beatAt(beatK) <= rel) { if (rel - beatAt(beatK) < 0.15) { const p = $('#pulse'), d = $('#drum'); p.classList.remove('on'); d.classList.remove('hit'); void p.offsetWidth; p.classList.add('on'); d.classList.add('hit'); vibrate(80); } beatK++; } }
  }
  if (DEBUG) scope();
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

// 调试：?debug=1 显示竖直速度曲线和灵敏度滑块
const trace = [];
function scope() {
  const c = $('#scope'), x = c.getContext('2d'), w = (c.width = c.clientWidth * 2), h = (c.height = c.clientHeight * 2);
  trace.push(det.vNow); if (trace.length > 240) trace.shift();
  x.clearRect(0, 0, w, h); const y = (v) => h / 2 - v * h / 6;
  x.strokeStyle = 'rgba(255,210,122,.6)'; x.setLineDash([6, 6]); x.beginPath(); x.moveTo(0, y(-det.k.V_ON)); x.lineTo(w, y(-det.k.V_ON)); x.stroke(); x.setLineDash([]);
  x.strokeStyle = '#7fe3d6'; x.lineWidth = 3; x.beginPath(); trace.forEach((v, i) => { const px = (i / 240) * w; i ? x.lineTo(px, y(v)) : x.moveTo(px, y(v)); }); x.stroke();
  x.fillStyle = '#fff'; x.font = '24px sans-serif'; x.fillText(`rtt ${Math.round(rtt * 1000)}ms  off ${offset == null ? '-' : offset.toFixed(3)}  sensor ${me.sensor}`, 12, 30);
}
if (DEBUG) { document.body.classList.add('debug'); window.__jmc = { me, get st() { return st; }, get offset() { return offset; }, det, id: ID, msg: onMsg, lake, chime, onStroke }; }
