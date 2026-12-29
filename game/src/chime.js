// The finish chime on the winner's phone: the game's bronze bells as pendulums. Shake the phone or touch a bell and it swings; the ball inside strikes and it rings with the game's own bell sound.
// Everything is a cut-out of the approved model (phone/art.py); sizes in metres from art/sizes.json.
const ART = new URL('../phone/art/', import.meta.url);
const ARM = 0.501, HANG = 0.489, BELL = 0.5286, HEART = 0.1186, G = 9.81;      // chime/out/chime.json: arm of a bell, the canopy's hinge, a bell and the heart below it
const PENTA = [0, 1, 2, 3, 4, 5];

export class Chime {
  constructor(box) { this.box = box; this.parts = []; this.w = []; this.ctx = null; this.snd = []; this.tilt = 0; this.on = false; this.calm = matchMedia('(prefers-reduced-motion: reduce)').matches; }
  // call inside a tap, otherwise phones keep the sound locked
  unlock() { try { this.ctx ??= new (window.AudioContext || window.webkitAudioContext)(); if (this.ctx.state === 'suspended') this.ctx.resume(); } catch { /* no sound then */ } }
  async load() {
    if (this.loading) return this.loading; const S = await (await fetch(new URL('sizes.json', ART))).json(); this.S = S;
    const add = (n, z, x, y, k, L) => { const i = new Image(); i.src = new URL(n + '.webp', ART); i.alt = ''; i.draggable = false; i.style.zIndex = z; this.box.append(i); const p = { n, x, y, k, L, i, a: 0, v: 0, side: 0, last: 0 }; this.parts.push(p); return p; };
    for (let q = 0; q < 6; q++) { const a = (q * 60 + 14) * Math.PI / 180, near = -Math.sin(a); add('bell', near > 0 ? 4 : 1, Math.cos(a) * ARM, BELL - near * 0.03, q, 0.55); }
    this.heart = add('heart', 2, 0, HEART, -1, 1.5); this.roof = add('canopy', 3, 0, 0, -2, 0.5); this.fit(); addEventListener('resize', () => this.fit());
    this.box.addEventListener('pointerdown', (e) => { this.unlock(); this.touch(e, true); this.box.setPointerCapture?.(e.pointerId); }); this.box.addEventListener('pointermove', (e) => { if (e.buttons) this.touch(e); });
    this.loading = Promise.all(PENTA.map(async (q) => { try { const b = await (await fetch(new URL(`bell_${q}.mp3`, ART))).arrayBuffer(); this.raw ??= []; this.raw[q] = b; } catch { /* silent bell */ } })); return this.loading;
  }
  fit() {                                                                                             // how big: the whole chime between the top edge and the words
    const W = this.box.clientWidth || innerWidth, H = (document.querySelector('#resTitle')?.getBoundingClientRect().top || innerHeight * 0.58) - 6; this.m = Math.min(W * 0.84 / 1.24, H / 2.68); this.cx = W / 2; this.cy = HANG * this.m + 2;
    for (const p of this.parts) { const s = this.S[p.n], w = s.width * this.m, h = s.height * this.m; p.i.style.width = w + 'px'; p.i.style.height = h + 'px'; p.w = w; p.h = h; p.i.style.transformOrigin = `${s.hinge[0] * 100}% ${s.hinge[1] * 100}%`; p.i.style.left = -s.hinge[0] * w + 'px'; p.i.style.top = -s.hinge[1] * h + 'px'; }
  }
  touch(e, first) { // the finger pushes what it touches, with its own speed
    const b = this.box.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top, dx = first ? 0 : e.movementX || 0; let best = null, d = 1e9;
    for (const p of this.parts) { if (p.k < 0) continue; const px = this.cx + p.x * this.m + Math.sin(this.roof.a) * p.y * this.m, py = this.cy + p.y * this.m, q = Math.hypot(x - px, (y - py - 0.25 * this.m) * 0.6); if (q < d) { d = q; best = p; } }
    if (best && d < 0.3 * this.m) { best.v += first ? (x < this.cx + best.x * this.m ? 2.6 : -2.6) : dx * 0.06; if (first) this.ring(best, 0.7); } else if (Math.abs(x - this.cx) < 0.2 * this.m || first) this.heart.v += first ? 0.9 : dx * 0.02;
  }
  push(a) { if (!this.on) return; for (const p of this.parts) p.v += a * (p.k < 0 ? 0.35 : 0.7 + 0.5 * Math.sin(p.k * 2.4)); }   // the phone is shaken
  breath() { this.on = true; this.t0 = null; for (const p of this.parts) { p.a = 0; p.v = 0; } }                                    // the dragon's breath: one gust from the left
  async ring(p, hard) {
    const t = performance.now(); if (p.k < 0 || t - p.last < 140) return; p.last = t; const c = this.ctx; if (!c || c.state !== 'running') return;
    if (!this.snd[p.k] && this.raw?.[p.k]) { const b = this.raw[p.k]; this.raw[p.k] = null; try { this.snd[p.k] = await c.decodeAudioData(b); } catch { return; } } if (!this.snd[p.k]) return;
    const s = c.createBufferSource(), g = c.createGain(); s.buffer = this.snd[p.k]; g.gain.value = Math.min(0.5, 0.08 + hard * 0.4); s.connect(g).connect(c.destination); s.start();
  }
  frame(now, dt) {
    if (!this.on || !this.parts.length || !dt) return; this.t0 ??= now; const t = now - this.t0, wind = this.calm ? 0 : t < 2.6 ? Math.sin(Math.min(1, t / 0.5) * 1.57) * Math.max(0, 1 - Math.max(0, t - 0.9) / 1.7) : 0;
    for (const p of this.parts) {
      for (let n = 0; n < 4; n++) { const h = dt / 4, gust = p.k === -2 ? 0.35 : p.k === -1 ? 0.5 : 2.4 + 1.3 * Math.sin(now * 7 + p.k * 1.9); p.v += (-(G / p.L) * Math.sin(p.a - this.tilt) - (p.k < 0 ? 0.7 : 0.42) * p.v + wind * gust * 2) * h; p.a += p.v * h; } p.a = Math.max(-0.9, Math.min(0.9, p.a));
      const s = Math.sign(p.v); if (p.k >= 0 && s && s !== p.side) { if (Math.abs(p.a - this.tilt) > 0.13) this.ring(p, Math.abs(p.a - this.tilt)); p.side = s; }          // the ball strikes where the bell turns back
      const r = this.roof.a * (p.k === -2 ? 1 : 0.999), y = p.k === -2 ? 0 : p.y, x = p.k === -2 ? 0 : p.x, X = this.cx + (x * Math.cos(r) - y * Math.sin(r)) * this.m, Y = this.cy + (y * Math.cos(r) + x * Math.sin(r)) * this.m; p.i.style.transform = `translate(${X.toFixed(1)}px,${Y.toFixed(1)}px) rotate(${p.a.toFixed(4)}rad)`;
    }
  }
}
