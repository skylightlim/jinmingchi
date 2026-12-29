// The night lake behind the phone page: the game's own picture, its water moving. The phone is the paddle, so the paddle stays fixed to the glass and the world moves:
// tilt the phone and the lake stays level, pull it down and the water climbs up the shaft. The team flags are real cloth in the same scene.
// Lengths are screen widths, heights count from the top. Without WebGL the page shows still pictures (class "flat"); nothing here is needed to play.
import { CFG } from './rules.js';
const ART = new URL('../phone/art/', import.meta.url);
const PIC = { hor: 0.594, wide: 1.1 };                 // the night picture: where its waterline is (from the top), how much wider than the screen it is shown
const PADDLE = { long: 1.215, wide: 0.21 };           // metres in paddle.webp
const FLAG = 0.692, CLOTH = 1.0965, POLE = { wide: 0.16, long: 1.53, above: 0.295, at: 0.055 };   // the flag pictures: height / width, width in metres; pole.webp: size, how far it stands above the cloth's picture, where in the cloth it stands

// a spring that keeps its speed when the goal changes (damping ratio, response in seconds)
class Spring {
  constructor(x, z = 1, r = 0.5) { this.x = this.to = x; this.v = 0; this.z = z; this.r = r; }
  step(dt) { const k = (6.2832 / this.r) ** 2, c = (4 * Math.PI * this.z) / this.r; for (let n = Math.ceil(dt / 0.008), h = dt / n; n--;) { this.v += (k * (this.to - this.x) - c * this.v) * h; this.x += this.v * h; } return this.x; }
}

const VS = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
const FS = `precision highp float;uniform vec2 R;uniform float T,roll,hor,pv,rough,dim,glow;uniform vec4 pic;uniform sampler2D N,P;uniform vec4 pad[4];uniform vec4 mine;uniform vec4 ring[6];
float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
vec4 paddle(vec2 l,float s){vec2 u=vec2(.5+l.x/(s*${(PADDLE.wide / PADDLE.long).toFixed(4)}),1.+l.y/s);return u.x<0.||u.x>1.||u.y<0.||u.y>1.?vec4(0.):texture2D(P,u);}
void main(){vec2 s=gl_FragCoord.xy/R.x;float cs=cos(roll),sn=sin(roll);vec2 c=vec2(pv,R.y/R.x-hor),d=s-c,w=vec2(cs*d.x-sn*d.y,sn*d.x+cs*d.y),slip=vec2(0.);float shine=0.,deep=max(0.,-w.y);
if(w.y<0.){float q=1./(deep+.05);vec2 g=vec2(w.x*q*1.6,q*2.2);
 slip=(vec2(n(g*3.+vec2(T*.5,T*.9)),n(g*4.1+vec2(7.-T*.4,T*1.1)))-.5)*(deep*.34+.004)*vec2(.42,1.)*rough;
 slip+=(vec2(n(g*9.+vec2(-T,T*1.7)),n(g*11.+T*1.3))-.5)*(deep*.1+.002)*rough;
 for(int i=0;i<6;i++){if(ring[i].w>.01){vec2 e=(w-ring[i].xy)*vec2(1.,2.5);float r=length(e),f=r-ring[i].z*.5,k=ring[i].w*exp(-ring[i].z*1.9)*exp(-f*f*130.),o=sin(f*62.);slip+=e/(r+.02)*o*k*.05;shine+=max(o,0.)*k;}}}
vec2 u=vec2(.5+(w.x+pv-.5+slip.x)/pic.x,1.-pic.z+(w.y+slip.y)/pic.y);vec3 k=texture2D(N,clamp(u,.002,.998)).rgb;if(w.y<0.){vec2 m=vec2(u.x,1.-pic.z+(-w.y*1.04+slip.y*1.5)/pic.y);vec3 r=texture2D(N,clamp(m,.002,.998)).rgb;k=k*.55+r*vec3(.74,.66,.6)*(.95-min(.5,deep*.55))*smoothstep(0.,.03,deep);}k*=dim;k+=shine*vec3(.95,.66,.36)*.42;
for(int i=3;i>=0;i--){vec4 a=pad[i];if(a.w>.01){float len=i==0?mine.x:mine.y,e=i==0?mine.z:a.z;vec2 l=i==0?s-vec2(a.x,a.y):w-vec2(a.x,a.y);float under=-w.y-e;
 vec3 lit=i==0?vec3(1.):vec3(.62,.6,.62);lit+=glow*vec3(.3,.16,.02)*(i==0?1.:0.);
 if(under>0.){vec2 m=vec2(w.x+slip.x*1.6,-2.*e-w.y+slip.y*2.),b=vec2(cs*m.x+sn*m.y,-sn*m.x+cs*m.y);vec4 t=paddle(i==0?c+b-vec2(a.x,a.y):m-vec2(a.x,a.y),len);float f=.5*exp(-under*2.6)*a.w;k=mix(k,t.rgb/max(t.a,.01)*lit*vec3(.7,.66,.62),t.a*f);
  t=paddle(l+slip*1.3,len);k=mix(k,t.rgb/max(t.a,.01)*vec3(.24,.4,.42),t.a*a.w*.62*exp(-under*4.5));
  float x=i==0?mine.w:a.x,r=length((w-vec2(x,-e))*vec2(1.,3.2));k+=vec3(.9,.7,.45)*a.w*.16*smoothstep(.016,0.,abs(r-len*.062+slip.x*2.));}
 else{vec4 t=paddle(l,len);k=mix(k,t.rgb/max(t.a,.01)*lit,t.a*a.w);}}}
gl_FragColor=vec4(k,1.);}`;
const VC = `attribute vec2 a;uniform vec4 box;uniform vec3 wave;uniform float A,T,V;varying vec2 u;varying float sh;
void main(){float g=a.x*a.x*.6+a.x*.4,p=a.x*8.4-T*3.1+wave.z+a.y*.9,s=sin(p)*g,s2=sin(p*1.9+1.7)*g*.35;vec2 q=vec2(box.x+box.z*(a.x-.035*g*wave.x*(1.+cos(p))),box.y+box.w*a.y+box.z*(.045*wave.x*(s+s2)+wave.y*g*.34));u=vec2(a.x,1.-a.y*V);sh=1.+wave.x*(.2*cos(p)*g+.12*cos(p*1.9+1.7)*g);gl_Position=vec4(q.x*2.-1.,1.-q.y/A*2.,0.,1.);}`;
const FC = 'precision mediump float;uniform sampler2D F;uniform vec2 al;varying vec2 u;varying float sh;void main(){vec4 t=texture2D(F,u);gl_FragColor=vec4(t.rgb*sh*al.y,t.a)*al.x;}';
const VD = 'attribute vec4 a;uniform float A,R;varying float k;void main(){gl_Position=vec4(a.x*2.-1.,1.-a.y/A*2.,0.,1.);gl_PointSize=a.z*R;k=a.w;}';
const FD = 'precision mediump float;varying float k;void main(){vec2 p=gl_PointCoord-.5;float d=length(p);if(d>.5)discard;float l=smoothstep(.5,.1,d);gl_FragColor=vec4(mix(vec3(.55,.66,.72),vec3(1.,.8,.52),smoothstep(.1,-.4,p.x+p.y)),1.)*l*k;}';

export class Lake {
  constructor(canvas) {
    this.c = canvas; this.calm = matchMedia('(prefers-reduced-motion: reduce)').matches; this.at = 'conn'; this.o = {}; this.rings = []; this.drops = []; this.scale = 0.85; this.slow = 0; this.ok = false;
    const S = (x, z, r) => new Spring(x, z, r); this.hor = S(0.55, 1, 0.9); this.roll = S(0, 0.42, 0.75); this.heave = S(0, 0.5, 0.42); this.dim = S(1, 1, 0.8); this.glow = S(0, 1, 0.6); this.pv = S(0.5, 1, 0.8); this.rough = S(1, 1, 1.2);
    this.pads = [0, 1, 2, 3].map(() => ({ up: S(1.6, 0.82, 0.8), a: S(0, 1, 0.5) })); this.flags = [0, 1, 2].map(() => ({ x: S(0.1, 0.86, 0.7), y: S(0.4, 0.86, 0.7), w: S(0.8, 0.86, 0.7), a: S(0, 1, 0.4), l: S(1, 1, 0.3) })); this.move = 0; this.pole = { x: S(0.1, 1, 0.7), y: S(0.1, 1, 0.7), w: S(0.7, 1, 0.7), a: S(0, 1, 0.4) };
    const g = this.g = location.search.includes('gl=0') ? null : canvas.getContext('webgl', { alpha: false, antialias: false, depth: false, powerPreference: 'low-power', failIfMajorPerformanceCaveat: !location.search.includes('gl=1') }); if (!g) { this.flat(); return; }
    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.flat(); });
    const prog = (v, f) => { const p = g.createProgram(); for (const [t, s] of [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]]) { const q = g.createShader(t); g.shaderSource(q, s); g.compileShader(q); if (!g.getShaderParameter(q, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(q)); g.attachShader(p, q); } g.bindAttribLocation(p, 0, 'a'); g.linkProgram(p); const u = {}; for (let i = g.getProgramParameter(p, g.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const n = g.getActiveUniform(p, i).name; u[n.replace('[0]', '')] = g.getUniformLocation(p, n); } return { p, u }; };
    try { this.water = prog(VS, FS); this.cloth = prog(VC, FC); this.drop = prog(VD, FD); } catch (e) { console.warn(e); this.flat(); return; }
    const buf = (d) => { const b = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, b); g.bufferData(g.ARRAY_BUFFER, d, g.STATIC_DRAW); return b; }; this.full = buf(new Float32Array([-1, -1, 3, -1, -1, 3]));
    const v = []; for (let x = 0; x < 24; x++) for (let y = 0; y < 5; y++) for (const [i, j] of [[0, 0], [1, 0], [0, 1], [0, 1], [1, 0], [1, 1]]) v.push((x + i) / 24, (y + j) / 5); this.mesh = buf(new Float32Array(v)); this.count = v.length / 2; this.pts = g.createBuffer();
    this.tex = {}; this.ready = Promise.all([this.load('night'), this.load('paddle')]).then(() => { this.ok = true; canvas.classList.add('on'); for (const f of ['red', 'green', 'gold', 'pole']) this.load(f).catch(() => 0); }).catch(() => this.flat());
  }
  flat() { this.dead = true; document.documentElement.classList.add('flat'); }
  async load(n) { const i = new Image(); i.src = new URL(n + '.webp', ART); await i.decode(); const g = this.g, t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, true); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, i); for (const [k, q] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, q); this.tex[n] = t; }

  // what the page shows: at = the section; o = { boats, team, mates: [{here, ready}], ready, dist: [..], win }
  show(at, o) { this.at = at; this.o = { ...this.o, ...o }; }
  // up: gravity's opposite in the phone's axes; v: vertical speed, m/s
  motion(up, v, dt) {
    if (this.calm) return; const n = Math.hypot(up.x, up.y, up.z) || 1, flat = Math.hypot(up.x, up.y) / n; let r = Math.atan2(up.x, up.y); if (Math.abs(r) > Math.PI / 2) r -= Math.sign(r) * Math.PI;             // Apple's phones give gravity the other sign
    this.roll.to = Math.max(-0.5, Math.min(0.5, r)) * Math.min(1, Math.max(0, flat * 1.6 - 0.4)) * Math.max(0, Math.min(1, (1.5 - Math.abs(r)) * 2)); this.move = (this.move + v * dt) * Math.exp(-dt / 0.4); this.heave.to = Math.max(-0.42, Math.min(0.42, -this.move * 1.5));
  }
  stroke(power = 0.7, grade) {
    const A = innerHeight / innerWidth, x = this.at === 'race' ? 0.5 : this.entry?.x ?? 0.5, y = this.at === 'race' ? A * 0.86 : this.entry?.y ?? A * 0.75, s = 0.6 + power * 0.6; this.rings.unshift({ x: this.at === 'race' ? 0 : this.entry?.wx ?? 0, y: this.at === 'race' ? -0.2 : -(this.entry?.e ?? 0.3), t: 0, s }); this.rings.length = Math.min(6, this.rings.length);
    if (this.calm) return; const gold = grade === 'perfect', N = gold ? 46 : 30;
    for (let i = 0; i < N; i++) { const a = -Math.PI / 2 + (Math.random() - 0.5) * (gold ? 1.5 : 2.3), v = (0.55 + Math.random() * 1.15) * s; this.drops.push({ x: x + (Math.random() - 0.5) * 0.1, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: 0.006 + Math.random() ** 3 * 0.022, t: 0, y0: y }); }
    this.drops = this.drops.slice(-140);
  }

  goals() {
    const { boats = 2, team = -1, mates = [], ready, dist = [] } = this.o, at = this.at, A = innerHeight / innerWidth, big = at === 'pick';
    this.hor.to = { conn: 0.62, pick: 0.8, seat: 0.625, race: 0.76, res: 0.6, full: 0.62, bye: 0.56 }[at] * A; this.dim.to = { race: 0.5, pick: 0.62, res: 0.7, seat: 0.85 }[at] ?? 1; this.glow.to = at === 'seat' && ready ? 1 : 0; this.pv.to = at === 'seat' ? 0.8 : 0.5;                       // the lake turns about the place where the paddle stands in it
    this.pads.forEach((p, i) => { const on = at === 'seat' && (i === 0 || mates[i - 1]?.here); p.a.to = on ? 1 : 0; p.up.to = on ? 0 : 1; });
    this.flags.forEach((f, i) => {
      const own = i === team, n = boats === 3; let x = 0.115, y = 0.4 * A, w = n ? 0.6 : 0.78, a = 0;
      if ((big && i < boats) || (at === 'conn' && own)) { w = Math.min(w, (n ? 0.18 : 0.255) * A / FLAG); x = 0.5 - w * 0.5; y = A * (n ? 0.125 + i * 0.24 : 0.14 + i * 0.315) + 0.01; a = 1; } else if (at === 'seat' && own) { x = 0.066; y = 0.05 * A; w = Math.min(0.26, 0.09 * A / FLAG); a = A > 1.85 ? 1 : 0; }
      else if (at === 'race' && i < boats) { w = 0.13; x = 0.06 + 0.66 * Math.min(1, (dist[i] || 0) / CFG.LEN); y = 0.06 * A + i * 0.125; a = A > 1 ? 1 : 0; } else if (at === 'res' && own && this.o.win !== team) { x = 0.09; y = 0.13 * A; w = 0.8; a = 1; } else if (at === 'full' && i === this.o.want) { y = 0.16 * A; a = 1; }
      f.x.to = x; f.y.to = y; f.w.to = w; f.a.to = a; f.x.r = at === 'race' && f.a.x > 0.9 ? 1.4 : 0.7; f.l.to = f.press ? 1.18 : 1;
      if (f.a.x < 0.02 && a > 0) { f.x.x = x; f.y.x = y + 0.05; f.w.x = w; }
    });
    const f0 = this.flags[0], side = Math.round((f0.x.to + f0.w.to * 0.11) * innerWidth + 12); if (big && side !== this.side) { this.side = side; document.documentElement.style.setProperty('--side', side + 'px'); }          // the words stand beside the pole
    const lost = at === 'res' && this.o.win !== team, lead = this.flags[at === 'pick' || at === 'conn' || team < 0 ? 0 : team], p = this.pole, on = big || (at === 'conn' && team >= 0) || lost;          // all flags of the list fly on one pole
    p.a.to = on ? 1 : 0; if (on) { p.x.to = lead.x.to; p.w.to = lead.w.to; p.y.to = lead.y.to; if (at === 'conn') { const n3 = boats === 3; p.x.to = this.flags[team].x.to; p.w.to = this.flags[team].w.to; p.y.to = A * (n3 ? 0.125 : 0.14) + 0.01; } if (p.a.x < 0.02) for (const k of 'xyw') p[k].x = p[k].to; }
  }
  frame(now) {
    const dt = Math.min(0.05, now - (this.last ?? now)); this.last = now; if (this.dead || !this.ok) return; const g = this.g, W = innerWidth, H = innerHeight, A = H / W;
    this.slow = this.slow * 0.96 + (dt > 0.024 ? 0.04 : 0); if (this.slow > 0.5 && this.scale > 0.4) { this.scale *= 0.8; this.slow = 0; }                                     // an old phone: fewer pixels instead of fewer frames
    const px = Math.round(W * Math.min(devicePixelRatio || 1, 2.5) * this.scale), py = Math.round(px * A); if (this.c.width !== px || this.c.height !== py) { this.c.width = px; this.c.height = py; } g.viewport(0, 0, px, py);
    this.goals(); for (const s of [this.hor, this.roll, this.heave, this.dim, this.glow, this.rough, this.pv]) s.step(dt); for (const p of this.pads) { p.up.step(dt); p.a.step(dt); } for (const f of this.flags) for (const k of 'xywal') f[k].step(dt); for (const k of 'xywa') this.pole[k].step(dt);
    for (const r of this.rings) r.t += dt; const roll = this.roll.x, hor = this.hor.x - this.heave.x * (this.at === 'seat' ? 1 : 0.35), T = this.calm ? 0 : now % 1000, cs = Math.cos(roll), sn = Math.sin(roll);
    // my paddle: fixed to the glass; where it goes through the surface
    const len = Math.min(1.5, A * 0.68), top = 0.074 * A + this.pads[0].up.x * 1.2, e = 0.1 * A, x0 = 0.8, pv = this.pv.x, sy = hor + (e + sn * (x0 - pv)) / cs, wx = cs * (x0 - pv) - sn * (hor - sy); this.entry = { x: x0, y: sy, wx, e };
    g.disable(g.BLEND); let { p, u } = this.water; g.useProgram(p); g.bindBuffer(g.ARRAY_BUFFER, this.full); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
    const tex = (n, k, loc) => { g.activeTexture(g.TEXTURE0 + k); g.bindTexture(g.TEXTURE_2D, this.tex[n]); g.uniform1i(loc, k); }; tex('night', 0, u.N); tex('paddle', 1, u.P);
    const wide = Math.max(PIC.wide, (A * 0.62) / (this.aspect ??= this.pic || 2077 / 1000)); g.uniform2f(u.R, px, py); g.uniform1f(u.T, T); g.uniform1f(u.roll, roll); g.uniform1f(u.hor, hor); g.uniform1f(u.pv, pv); g.uniform1f(u.rough, this.calm ? 0.4 : this.rough.x + Math.min(1.5, Math.abs(this.heave.v) * 0.5 + Math.abs(this.roll.v) * 0.3)); g.uniform1f(u.dim, this.dim.x); g.uniform1f(u.glow, this.glow.x); g.uniform4f(u.pic, wide, wide * this.aspect, PIC.hor, 0);
    const mx = [-0.37, -0.23, -0.1], my = [0.11, 0.15, 0.1], bob = (i) => (this.calm ? 0 : Math.sin(T * (0.9 + i * 0.17) + i * 2) * 0.006), small = Math.min(0.46, A * 0.2), pad = [x0, A - top, 0, this.pads[0].a.x];
    for (let i = 1; i < 4; i++) { const q = this.pads[i], ready = this.o.mates?.[i - 1]?.ready; q.lift ??= new Spring(0, 0.8, 0.6); q.lift.to = ready ? 0.09 : 0; q.lift.step(dt); pad.push(mx[i - 1] + 0.5 - pv, small * 0.82 - my[i - 1] + bob(i) + q.lift.x - q.up.x * 0.5, my[i - 1], q.a.x); }
    g.uniform4fv(u.pad, new Float32Array(pad)); g.uniform4f(u.mine, len, small, e, wx); const rg = new Float32Array(24); this.rings.forEach((r, i) => rg.set([r.x, r.y, r.t, r.t < 3 ? r.s : 0], i * 4)); g.uniform4fv(u.ring, rg); g.drawArrays(g.TRIANGLES, 0, 3);
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); ({ p, u } = this.cloth); g.useProgram(p); g.bindBuffer(g.ARRAY_BUFFER, this.mesh); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0); g.uniform1f(u.A, A); g.uniform1f(u.T, T); g.activeTexture(g.TEXTURE0); g.uniform1i(u.F, 0);
    const lost = this.at === 'res' && this.o.win >= 0 && this.o.win !== this.o.team, o = this.pole, s = o.w.x / CLOTH, y0 = o.y.x - POLE.above * s;
    if (this.tex.pole && o.a.x > 0.01) { g.bindTexture(g.TEXTURE_2D, this.tex.pole); g.uniform4f(u.box, o.x.x + (POLE.at * CLOTH - POLE.wide / 2) * s, y0, POLE.wide * s, A - y0); g.uniform1f(u.V, (A - y0) / (POLE.long * s)); g.uniform3f(u.wave, 0, 0, 0); g.uniform2f(u.al, o.a.x, 0.9); g.drawArrays(g.TRIANGLES, 0, this.count); }
    g.uniform1f(u.V, 1); this.flags.forEach((f, i) => { const t = this.tex[['red', 'green', 'gold'][i]]; if (!t || f.a.x < 0.01) return; g.bindTexture(g.TEXTURE_2D, t); const w = f.w.x; g.uniform4f(u.box, f.x.x, f.y.x, w, w * FLAG); g.uniform3f(u.wave, this.calm ? 0.25 : lost ? 0.45 : 1, lost ? 0.5 : 0.02 - roll * 0.25, i * 2.1); g.uniform2f(u.al, f.a.x, f.l.x * (lost ? 0.72 : 1)); g.drawArrays(g.TRIANGLES, 0, this.count); });
    if (this.drops.length) { const v = []; this.drops = this.drops.filter((d) => { d.t += dt; d.vy += 3.4 * dt; d.x += d.vx * dt; d.y += d.vy * dt; const live = d.y < d.y0 + 0.03 && d.t < 1.6; if (live) v.push(d.x, d.y, d.r, Math.min(1, 1.5 - d.t)); return live; }); ({ p, u } = this.drop); g.useProgram(p); g.bindBuffer(g.ARRAY_BUFFER, this.pts); g.bufferData(g.ARRAY_BUFFER, new Float32Array(v), g.DYNAMIC_DRAW); g.vertexAttribPointer(0, 4, g.FLOAT, false, 0, 0); g.uniform1f(u.A, A); g.uniform1f(u.R, px); g.drawArrays(g.POINTS, 0, v.length / 4); }
  }
}
