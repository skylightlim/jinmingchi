// 大屏：房间、计分、鼓点、画面。
import { link, randomRoom, BROKERS } from './net.js';
import { CFG, TEAMS, beatAt, nearestBeat, judge } from './rules.js';
import { Scene3D } from './scene3d.js';
import { Audio } from './audio.js';
import { strike } from './drumplan.js';
import qrcode from '../vendor/qrcode.mjs';

const Q = new URLSearchParams(location.search), $ = (s) => document.querySelector(s);
const now = () => performance.now() / 1000;
const LOCAL = Q.get('net') === 'local', BROKER = Math.max(0, Math.min(BROKERS.length - 1, +Q.get('b') || 0));
const ROOM = (Q.get('room') || localStorage.getItem('jmc-room') || randomRoom()).toUpperCase();
const NB = Q.get('boats') === '3' ? 3 : 2, TEAM_IDS = [...Array(NB).keys()]; // 几条船：?boats=3 加一条金龙
const DEMO_IDLE = Q.has('demo') ? +Q.get('demo') || 0 : 40; // 候场没人超过这么多秒，自动来一场机器人表演赛；?demo=0 不要
localStorage.setItem('jmc-room', ROOM);
// 调试：?spector 先载入 Spector.js 再建 WebGL（抓一帧看每个绘制调用、着色器、贴图和状态；左上角有抓帧按钮）。要联网，平时不载
if (Q.has('spector')) await new Promise((ok) => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/spectorjs@0.9.33/dist/spector.bundle.js'; s.onload = s.onerror = ok; document.head.append(s); })
  .then(() => { if (!window.SPECTOR) { console.warn('[jmc] Spector.js 没载入（没网？）'); return; } const sp = (window.__spector = new window.SPECTOR.Spector()); sp.spyCanvases(); sp.displayUI(); });

const audio = new Audio(), scene = new Scene3D($('#cv'), $('#tags')); scene.audio = audio;
scene.onPaddle = (e) => audio.paddle(audio.at(e.t), e);   // 每位桨手的桨入水、出水声（音频时钟上准点）
scene.load((p) => { $('#loadBar').style.width = Math.round(p * 100) + '%'; })
  .then(() => document.body.classList.add('loaded'))
  .catch((e) => { console.error(e); $('#loading').textContent = '画面载入失败：' + e.message; });
const S = {
  phase: 'lobby', players: new Map(), t0: 0, phaseAt: now(), raceId: 0,
  boats: null, stats: null, hits: null, syncK: -1, pacer: TEAM_IDS.map(() => false), winner: -1, flagTaken: -1, finishRel: 0,
  drumK: -CFG.COUNT, paceK: 0, debug: Q.has('debug'), demo: false, idleAt: now(), live: false,
};
const resetRace = () => {
  S.boats = TEAM_IDS.map(() => ({ dist: 0, seats: [] }));
  S.stats = TEAM_IDS.map(() => ({ strokes: 0, perfect: 0, good: 0, sync: 0, beats: 0 }));
  S.hits = TEAM_IDS.map(() => new Map()); S.syncK = -1; S.winner = -1; S.flagTaken = -1; S.drumK = -CFG.COUNT; S.paceK = 0;
};
resetRace();

// ---------- 网络 ----------
let netState = 'connecting';
const net = link({ room: ROOM, role: 'screen', broker: BROKER, local: LOCAL, onMsg, onStatus: (s) => { netState = s; renderNet(); if (s === 'online') pushState(true); } });
function send(o) { return net.send(o); }

function onMsg(m) {
  if (!m || typeof m.id !== 'string' || m.id.length > 40) return;
  const p = S.players.get(m.id);
  if (p) p.seen = now();
  switch (m.t) {
    case 'pi': send({ t: 'po', id: m.id, c: m.c, s: now() }); if (p && m.rtt) p.rtt = m.rtt; break;
    case 'hi': pushState(true); break;
    case 'join': join(m.id, m.team | 0); break;
    case 'rdy': if (p) { p.ready = !!m.v; p.again = p.ready && S.phase === 'result'; pushState(true); maybeAutoStart(); } break; // again：结果页上点了「再来一轮」，回候场后保持准备好
    case 'bye': if (p) { S.players.delete(m.id); pushState(true); maybeAutoStart(); } break;
    case 'sk': if (p) stroke(p, +m.ts, +m.p || 0.6, m.tap); break;
    case 'hb': if (p && m.rtt) p.rtt = m.rtt; break;
  }
}

function seatsOf(team) { return [...S.players.values()].filter((p) => p.team === team); }
function join(id, team) {
  if (!(team >= 0 && team < NB)) return;
  if (S.demo && S.phase !== 'lobby' && !id.startsWith('bot-')) endDemo(); // 表演赛中有人上船：马上收场
  let p = S.players.get(id);
  if (p && p.team === team) { pushState(true); return; }
  const taken = new Set(seatsOf(team).map((q) => q.seat));
  if (taken.size >= CFG.SEATS) { send({ t: 'full', id, team }); return; }
  if (p && S.phase !== 'lobby') { pushState(true); return; } // 比赛中不换船
  let seat = 0; while (taken.has(seat)) seat++;
  p = { id, team, seat, ready: false, seen: now(), rtt: 0, lastK: -1, late: S.phase === 'race', strokes: 0, perfect: 0, last: null };
  S.players.set(id, p);
  audio.tick(); pushState(true);
}

let lastPush = 0, pushTimer = 0;
function pushState(force) {
  const t = now();
  if (!force && t - lastPush < 1) return;
  if (t - lastPush < 0.15) { clearTimeout(pushTimer); pushTimer = setTimeout(() => pushState(true), 160); return; }
  lastPush = t;
  send({
    t: 'st', ph: S.phase, race: S.raceId, t0: S.t0, now: t,
    seats: [...S.players.values()].filter((p) => !p.bot).map((p) => [p.id, p.team, p.seat, p.ready ? 1 : 0, p.strokes]),
    n: TEAM_IDS.map((k) => seatsOf(k).length), dist: S.boats.map((b) => Math.round(b.dist)),
    win: S.winner, fin: +S.finishRel.toFixed(1), stats: S.stats, pacer: S.pacer,
    ret: S.phase === 'lobby' && scene.busy() ? 1 : 0, // 船还在开马达回起点（人齐了也要等它停好才倒数）
  });
}

// ---------- 流程 ----------
function setPhase(ph) { S.phase = ph; S.phaseAt = S.idleAt = now(); document.body.dataset.phase = ph; pushState(true); } // 换阶段时表演赛的空闲计时重来（回候场那一刻船还没开始回起点）

function maybeAutoStart() {
  if (S.phase !== 'lobby' || scene.busy()) return; // 船还在开马达回起点：等它停好
  const ps = [...S.players.values()].filter((p) => !p.bot);
  if (ps.length && ps.every((p) => p.ready)) startCount();
}
function startCount() {
  if (S.phase !== 'lobby') return;
  resetRace(); S.raceId++;
  const T = now(); S.t0 = T + CFG.COUNT + 0.2;
  for (const p of S.players.values()) { p.lastK = -1; p.late = false; p.strokes = 0; p.perfect = 0; }
  setPhase('count');
}
function startRace() {
  S.pacer = TEAM_IDS.map((t) => seatsOf(t).length === 0);
  setPhase('race');
}
function finish(winner) {
  S.winner = winner; S.finishRel = now() - S.t0;
  if (winner >= 0) S.flagTaken = winner;
  audio.hush(); audio.lock(false); audio.gong(0, 0.6); setTimeout(() => audio.cheer(), 250);
  setPhase('result'); renderResult();
}
function backToLobby() {
  for (const [id, p] of S.players) { p.ready = !!(p.bot || p.key || p.again); p.again = false; if (now() - p.seen > 8 && !p.bot) S.players.delete(id); }
  if (S.demo) { for (const [id, p] of S.players) if (p.demo) S.players.delete(id); setDemo(false); }
  audio.hush(); audio.lock(false); resetRace(); setPhase('lobby');
}
function setDemo(v) { S.demo = v; document.body.classList.toggle('demo', v); }
// 表演赛：候场一直没人时，两条船坐满机器人比一场（镜头照常飞），右下角留个小二维码
function maybeDemo(t) {
  const humans = [...S.players.values()].some((p) => !p.bot);
  if (humans || !S.live || !scene.ready || scene.busy() || !(DEMO_IDLE > 0)) { S.idleAt = t; return; }
  if (t - S.idleAt > DEMO_IDLE) { addBots(TEAM_IDS.map(() => CFG.SEATS), true); startCount(); }
}
// 表演赛中途有人扫码上船：画面闪黑一下，船和镜头直接回起点（不开马达回去），空出座位给真人
function endDemo() {
  document.body.classList.add('cut'); void $('#fade').offsetWidth;
  requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.remove('cut')));
  backToLobby(); scene.home();
}

// ---------- 计分 ----------
function stroke(p, ts, power, tap) {
  if (S.phase !== 'race' || p.late) return;
  const rel = ts - S.t0, nb = nearestBeat(rel);
  if (!nb || nb.k <= p.lastK) return;
  p.lastK = nb.k;
  const j = judge(nb.err, power), team = p.team, n = Math.max(1, seatsOf(team).length);
  const b = S.boats[team], st = S.stats[team];
  b.dist += (CFG.BASE * j.v) / n;
  st.strokes++; if (j.grade === 'perfect') st.perfect++; if (j.grade === 'good') st.good++;
  p.strokes++; if (j.grade === 'perfect') p.perfect++; p.last = { err: nb.err, grade: j.grade, tap };
  if (!S.hits[team].has(nb.k)) S.hits[team].set(nb.k, new Map());
  S.hits[team].get(nb.k).set(p.id, j.grade);
  scene.stroke(team, p.seat, j.grade);   // 水声由场景按这位桨手的桨叶入水、出水的时刻排（scene.onPaddle）
}

function settleBeats(rel) {
  // 每拍窗口关闭后（留出网络延迟）结算“齐桨”
  while (beatAt(S.syncK + 1) + 0.7 < rel) {
    const k = ++S.syncK;
    for (const team of TEAM_IDS) {
      const b = S.boats[team];
      if (S.pacer[team]) { // 官船陪跑
        if (Math.random() < 0.92) b.dist += CFG.BASE * CFG.PACER * (0.8 + Math.random() * 0.4);
        continue;
      }
      const crew = seatsOf(team).filter((p) => !p.late), n = crew.length, hits = S.hits[team].get(k);
      S.stats[team].beats++;
      if (n && hits && crew.every((p) => hits.has(p.id) && hits.get(p.id) !== 'off')) {
        b.dist += CFG.BASE * CFG.SYNC[Math.min(n, CFG.SYNC.length - 1)];
        if (n >= 2) { S.stats[team].sync++; scene.sync(team); }
      }
      S.hits[team].delete(k - 2);
    }
  }
}

// 测试用机器人：?bots=3,2 → 赤龙 3 人、青龙 2 人（三条船时 ?bots=3,2,4 第三个数给金龙）
function addBots(counts, demo) {
  counts.slice(0, NB).forEach((cnt, team) => {
    for (let i = 0; i < cnt; i++) {
      const taken = new Set(seatsOf(team).map((q) => q.seat)); if (taken.size >= CFG.SEATS) break;
      let seat = 0; while (taken.has(seat)) seat++;
      const id = `bot-${team}-${seat}`;
      S.players.set(id, { id, team, seat, ready: true, seen: now(), rtt: 0, lastK: -1, bot: { sd: 0.05 + Math.random() * 0.12, miss: 0.08, next: 0, noise: 0 }, strokes: 0, perfect: 0, demo: !!demo });
    }
  });
  if (demo) setDemo(true);
  pushState(true);
}
function runBots(rel) {
  for (const p of S.players.values()) {
    const bt = p.bot; if (!bt) continue;
    if (rel < -0.3) { bt.next = 0; bt.noise = gauss() * bt.sd; continue; }
    const due = beatAt(bt.next) + bt.noise;
    if (rel >= due) {
      if (Math.random() > bt.miss) stroke(p, S.t0 + due, 0.5 + Math.random() * 0.5);
      bt.next++; bt.noise = gauss() * bt.sd;
    }
  }
}
const gauss = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
if (Q.get('bots')) addBots(Q.get('bots').split(',').map((x) => +x || 0));

// ---------- 主循环 ----------
// 鼓：两条船各一面鼓，同一拍一起落槌。每一下提前 LOOK 秒按音频时钟排好（倒数三下 k=-3..-1，开划起 k=0,1,2…）；
// 第 0 拍起锁定页面→音频的时钟换算，整场间隔不受帧率和音频线程抖动影响。
const LOOK = 0.3;
const beatTime = (k) => S.t0 + (k < 0 ? k : beatAt(k));
function scheduleDrums(t) {
  while (beatTime(S.drumK) < t + LOOK) {
    const k = S.drumK, bt = beatTime(k);
    if (k === 0) { audio.lock(); audio.gong(audio.at(bt), 0.45); audio.go(audio.at(bt)); }
    for (const team of TEAM_IDS) audio.drum(audio.at(bt), strike(team, k), team, scene.drumSpace(team));
    S.drumK++;
  }
}
function frame() {
  const t = now();
  audio.track();
  const rel = t - S.t0;
  if (S.phase === 'count' || S.phase === 'race') scheduleDrums(t);
  if (S.phase === 'count' && rel >= 0) startRace();
  if (S.phase === 'race') {
    while (S.t0 + beatAt(S.paceK) < t + 0.15) { // 官船桨手跟鼓
      const bt = S.t0 + beatAt(S.paceK);
      TEAM_IDS.forEach((team) => { if (S.pacer[team]) for (let i = 0; i < CFG.SEATS; i++) scene.stroke(team, i, null, bt - t - 0.12 + Math.random() * 0.06); });
      S.paceK++;
    }
    runBots(rel); settleBeats(rel);
    const lead = S.boats.map((b, i) => (b.dist >= CFG.LEN ? i : -1)).filter((i) => i >= 0);
    if (lead.length) finish(lead.reduce((w, i) => (S.boats[i].dist > S.boats[w].dist ? i : w)));   // 同一帧过线的，划得远的赢
    else if (rel >= CFG.LIMIT) { const o = TEAM_IDS.slice().sort((i, j) => S.boats[j].dist - S.boats[i].dist); finish(S.boats[o[0]].dist - S.boats[o[1]].dist < 0.5 ? -1 : o[0]); }
    pushState(false);
  } else if (S.phase === 'count') runBots(rel);
  if (S.phase === 'result' && t - S.phaseAt > CFG.RESULT) backToLobby();
  if (S.phase === 'lobby') { for (const [id, p] of S.players) if (!p.bot && t - p.seen > 8) { S.players.delete(id); pushState(true); } pushState(false); maybeAutoStart(); maybeDemo(t); }

  // 画面状态
  const dt = Math.min(0.05, t - (S.lastFrame || t)); S.lastFrame = t;
  S.boats.forEach((b, team) => {
    const crew = seatsOf(team);
    for (let i = 0; i < CFG.SEATS; i++) {
      const p = crew.find((q) => q.seat === i), seat = b.seats[i] || (b.seats[i] = {});
      seat.filled = !!p || (S.phase !== 'lobby' && S.pacer[team]);
      seat.ready = !!p && p.ready; // 候场不挂字：点了准备的桨手举桨摆好前伸的架势
    }
  });
  const crew = TEAM_IDS.map((team) => seatsOf(team).filter((p) => !p.bot).length); // 每条船上的真人（镜头多拍有真人的船）
  scene.update({ phase: S.phase, rel, boats: S.boats, winner: S.winner, crew }, t, dt);
  renderHud(t, rel);
  requestAnimationFrame(frame);
}

// ---------- 界面 ----------
const phoneBase = Q.get('phone') || new URL('row.html', location.href).href.split('?')[0];
const phoneUrl = `${phoneBase}?r=${ROOM}` + (BROKER ? `&b=${BROKER}` : '') + (LOCAL ? '&net=local' : '');
function drawQr(c, text) {
  const q = qrcode(0, 'M'); q.addData(text); q.make();
  const n = q.getModuleCount(), px = 8, pad = 3; c.width = c.height = (n + pad * 2) * px;
  const x = c.getContext('2d'); x.fillStyle = '#fff4dc'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = '#101a30';
  for (let r = 0; r < n; r++) for (let k = 0; k < n; k++) if (q.isDark(r, k)) x.fillRect((k + pad) * px, (r + pad) * px, px, px);
}
function renderQr() {
  const c = $('#qr'); drawQr(c, phoneUrl);
  const wifi = Q.get('wifi'); // ?wifi=名称:密码（npm run party）：左边多一张连 Wi-Fi 的码
  if (wifi && !$('#wifiCard')) {
    const i = wifi.indexOf(':'), esc = (s) => s.replace(/([\\;,:"])/g, '\\$1'), card = c.parentElement.cloneNode(true), game = c.parentElement;
    card.id = 'wifiCard'; card.querySelector('p').removeAttribute('id'); card.querySelector('canvas').removeAttribute('id');
    drawQr(card.querySelector('canvas'), `WIFI:T:WPA;S:${esc(wifi.slice(0, i))};P:${esc(wifi.slice(i + 1))};;`);
    card.querySelector('canvas').style.cssText = 'width:26rem;height:26rem;border-radius:1rem;display:block;margin:0 auto;image-rendering:pixelated';
    const p = card.querySelector('p'); p.style.cssText = 'font-size:1.7rem;letter-spacing:.04em;text-indent:0';
    p.textContent = `① Wi-Fi：${wifi.slice(0, i)}　密码：${wifi.slice(i + 1)}`;
    card.style.right = '38rem'; // 摆在游戏码的左边
    game.before(card);
  }
  const m = $('#qrMini'); m.width = c.width; m.height = c.height; m.getContext('2d').drawImage(c, 0, 0); // 表演赛时右下角那个
  $('#room').textContent = $('#roomMini').textContent = ROOM;
  if (location.protocol !== 'https:' && !Q.get('phone')) console.warn('[jmc] 本机 http 地址：只有用数据线连着的手机打得开，展位请用 https 线上版。二维码：' + phoneUrl);
}
function renderNet() {
  const el = $('#net'); el.dataset.s = netState;
  el.textContent = netState === 'online' ? '已连线' : netState === 'connecting' ? '连线中…' : '断线，重连中…';
}
const CN = ['零', '一', '二', '三', '四', '五'];
let hudEl = null;
function renderHud(t, rel) {
  const ph = S.phase;
  const go = ph === 'race' && rel < 0.9;
  document.body.classList.toggle('go', go);
  if (ph === 'count' || go) {
    const left = Math.ceil(-rel), el = $('#countNum'), txt = left > 0 ? CN[Math.min(3, left)] : '划！';
    if (el.textContent !== txt) { el.textContent = txt; el.classList.remove('beat'); void el.offsetWidth; el.classList.add('beat'); }
  }
  if (ph === 'race' || ph === 'count') renderBeat(rel);
  if (ph === 'race') {
    const remain = Math.max(0, CFG.LIMIT - rel), nb = nearestBeat(rel), bpm = Math.round(Math.min(CFG.BPM1, CFG.BPM0 + (nb ? nb.k : 0) * CFG.BPM_STEP));
    // 字和进度条只在变了的时候写（同样的字也重写一遍，整块要重排、重画）；进度条用 transform 挪，只动合成层
    hudEl ??= { clock: $('#clock'), tempo: $('#tempo'), bars: TEAM_IDS.map((team) => $(`#bar${team}`)), last: {} };
    const H = hudEl, L = H.last, clock = `${remain.toFixed(0)} 秒`, tempo = `鼓 ${bpm}`;
    if (L.clock !== clock) H.clock.textContent = L.clock = clock;
    if (L.hot !== remain < 10) H.clock.classList.toggle('hot', (L.hot = remain < 10));
    if (L.tempo !== tempo) H.tempo.textContent = L.tempo = tempo;
    TEAM_IDS.forEach((team) => {
      const tf = `translateX(${(Math.min(100, (S.boats[team].dist / CFG.LEN) * 100) - 100).toFixed(2)}%)`;
      if (L[team] !== tf) H.bars[team].style.transform = L[team] = tf;
    });
  }
  if (S.debug) {
    const lines = [`房间 ${ROOM} · ${net.url} · ${netState} · 阶段 ${ph}`];
    lines.push(`WebGL 报告 ${scene.gpu} · 画质 ${scene.quality} · ${scene.renderer.domElement.width}×${scene.renderer.domElement.height} · ${scene.fps ?? '–'} 帧`);
    for (const p of S.players.values()) lines.push(`${TEAMS[p.team].short}${p.seat + 1} ${p.bot ? '机器人' : p.id.slice(0, 6)} rtt ${Math.round((p.rtt || 0) * 1000)}ms 划 ${p.strokes} 准 ${p.perfect}` + (p.last ? ` 上一桨 ${p.last.err >= 0 ? '+' : ''}${Math.round(p.last.err * 1000)}ms ${p.last.grade}${p.last.tap ? '(点)' : ''}` : ''));
    $('#debug').textContent = lines.join('\n');
  }
}
// 鼓点提示：外圈在下一拍前 0.8 秒出现、收拢，正好在拍上贴住鼓面
let beatK = 0, beatEl = null;
function renderBeat(rel) {
  beatEl ??= { box: $('#beat'), ring: $('#beat .ring'), face: $('#beat .face'), hitK: null };
  let prev, next;
  if (rel < 0) { prev = Math.floor(rel); next = prev + 1; beatK = 0; if (prev < -CFG.COUNT) prev = null; }
  else { if (beatAt(beatK) > rel) beatK = 0; while (beatAt(beatK + 1) <= rel) beatK++; prev = beatAt(beatK); next = beatAt(beatK + 1); }
  const until = next - rel, u = Math.min(1, until / 0.8);
  beatEl.ring.style.transform = `scale(${1 + u * 1.5})`; beatEl.ring.style.opacity = until < 0.8 ? 0.35 + 0.65 * (1 - u) : 0;
  const hit = prev !== null && rel - prev < 0.28;
  if (hit && beatEl.hitK !== prev) { beatEl.hitK = prev; beatEl.box.classList.remove('hit'); void beatEl.box.offsetWidth; beatEl.box.classList.add('hit'); }
  const txt = hit && rel >= 0 ? '划' : '鼓'; if (beatEl.face.textContent !== txt) beatEl.face.textContent = txt;
}
function renderResult() {
  const w = S.winner;
  $('#resTitle').textContent = w < 0 ? '并驾齐驱！' : `${TEAMS[w].name}夺标！`;
  $('#resTitle').style.color = w < 0 ? '#ffd27a' : TEAMS[w].light;
  $('#resSub').textContent = w >= 0 && S.boats[w].dist >= CFG.LEN ? `用时 ${S.finishRel.toFixed(1)} 秒` : '时间到，比谁划得远';
  $('#resStats').innerHTML = TEAM_IDS.map((team) => {
    const st = S.stats[team];
    if (S.pacer[team]) return `<div class="col" style="--c:${TEAMS[team].light}"><h3>${TEAMS[team].name}</h3><p>官船陪跑</p></div>`;
    const acc = st.strokes ? Math.round(((st.perfect + st.good * 0.5) / st.strokes) * 100) : 0, solo = seatsOf(team).length < 2;
    return `<div class="col" style="--c:${TEAMS[team].light}"><h3>${TEAMS[team].name}</h3><p><b>${st.strokes}</b> 桨</p><p>踩准鼓点 <b>${acc}%</b></p>${solo ? '' : `<p>全队齐桨 <b>${st.sync}</b> 次</p>`}</div>`;
  }).join('');
}

// ---------- 启动 ----------
renderQr(); renderNet(); document.body.dataset.phase = 'lobby';
if (NB === 3) { $('#barRow2').hidden = false; document.body.classList.add('nb3'); }
if (S.debug) document.body.classList.add('debug');
if (S.debug) window.__jmc = { scene, audio, S }; // 调试/测试用
$('#cover').addEventListener('click', () => {
  audio.unlock(); $('#cover').remove(); S.live = true; S.idleAt = now();
  if (!Q.has('nofs')) document.documentElement.requestFullscreen?.().catch(() => {});
});
addEventListener('keydown', (e) => {
  audio.unlock(); S.live = true;
  if (e.code === 'Space') { e.preventDefault(); if (S.phase === 'lobby') { scene.skipReturn(); if (!S.players.size) addBots(TEAM_IDS.map(() => 3), true); startCount(); } }
  else if (e.code === 'KeyR') backToLobby();
  else if (e.code === 'KeyM') { audio.mute(!audio.muted); }
  else if (e.code === 'KeyQ') { const q = scene.toggleQuality(), el = $('#net'); el.dataset.q = { high: '高画质', low: '低画质', min: '最低画质' }[q]; el.classList.add('show'); clearTimeout(el.qt); el.qt = setTimeout(() => el.classList.remove('show'), 2500); }
  else if (e.code === 'KeyD') { S.debug = !S.debug; document.body.classList.toggle('debug', S.debug); }
  else if (e.code === 'KeyF') { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.(); }
  else if (/^Digit[1-3]$/.test(e.code) && +e.code[5] <= NB) { // 键盘当桨（调试）：1 赤龙、2 青龙、3 金龙
    const team = +e.code[5] - 1, id = 'key-' + team;
    if (!S.players.has(id)) { join(id, team); const p = S.players.get(id); if (p) { p.ready = true; p.bot = null; p.key = true; } }
    const p = S.players.get(id); if (p) { p.seen = now() + 3600; stroke(p, now(), 0.8, true); }
  }
});
setInterval(() => { for (const p of S.players.values()) if (p.key) p.seen = now(); }, 2000);
requestAnimationFrame(frame);
