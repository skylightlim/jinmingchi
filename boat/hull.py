"""hull.py: the boat without dragon, drum, flags and lanterns: planked hull, rail, frames, floors, seats, foot blocks, bead band, from spec.json -> boat/out/hull.blend, hull.fbx, hull_*.png
Outside paint first: boat/paint_hull.py. Run: blender -b --factory-startup -t 6 -P boat/hull.py -- [--shots side,bow,inside,top] [--px 1400] [--samples 64] [--no-pictures]
Spec axes: x bow, y up, z starboard, cm. Blender: X = x, Y = -z, Z = y, metres; origin amidships as in the spec."""
import bpy, json, math, sys
import numpy as np
from pathlib import Path
from mathutils import Vector
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H)); from shapes import grid, join, sweep; from hullform import section, PLANKS, S
O = H / 'out'; O.mkdir(exist_ok=True); T = H / 'textures'; A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; arg = lambda n, d: A[A.index(n) + 1] if n in A else d
R = np.random.default_rng(3); TH = S['planking']['thickness']; parts = []


def add(name, v, f, uv, mat, wear=0., dirt=0.): v = np.asarray(v, float); parts.append((name, v, [tuple(int(i) for i in q) for q in f], np.asarray(uv, float), mat, np.broadcast_to(np.asarray(wear, float), len(v)).copy(), np.broadcast_to(np.asarray(dirt, float), len(v)).copy()))
def bilge(v): return np.clip((S['floors'][0]['top_y'] + 9 - np.asarray(v)[:, 1]) / 9, 0, 1) ** 1.5                      # damp and dirty where water stands


def inner(x, y):
    """half-breadth of the inner plank face at height y"""
    s = np.linspace(0, 1, 160); z, h, _ = section(x, s); dz, dh = np.gradient(z, axis=1), np.gradient(h, axis=1); l = np.hypot(dz, dh) + 1e-9; zi, hi = z - TH * dh / l, h + TH * dz / l; return np.array([np.interp(y, b, a, left=0) for a, b in zip(zi, hi)])


def box(x0, x1, y0, y1, z0, z1, r=.35, nx=2, uvs=1 / 100., along='x', sag=None):
    """a board with rounded edges; z0, z1 may change along x. uv at true size, 1 m to a tile, grain along the board"""
    n = max(nx, 2); x = np.linspace(x0, x1, n); z0, z1 = (np.interp(x, np.linspace(x0, x1, len(np.atleast_1d(q))), np.atleast_1d(q)) for q in (z0, z1)); c = [(0, r), (r * .3, r * .3), (r, 0)]; o = R.random(2)
    ring = [(z0 + a, y0 + b) for a, b in c] + [(z1 - b, y0 + a) for a, b in c] + [(z1 - a, y1 - b) for a, b in c] + [(z0 + b, y1 - a) for a, b in c]; e = np.r_[x[0] + 0, x, x[-1]]; k = np.r_[0, np.arange(n), n - 1]; ins = np.r_[r, np.zeros(n), r]
    P = np.array([[(e[i], np.broadcast_to(b, x.shape)[k[i]] if np.ndim(b) else b, a[k[i]]) for a, b in ring] for i in range(n + 2)]); mid = np.array([(z0[k[i]] + z1[k[i]]) / 2 for i in range(n + 2)]); q = [0, n + 1]
    for i in q: P[i, :, 1] = (P[i, :, 1] - (y0 + y1) / 2) * (1 - .8 * r / (y1 - y0)) + (y0 + y1) / 2; P[i, :, 2] = (P[i, :, 2] - mid[i]) * (1 - .8 * r / max(z1[0] - z0[0], 1)) + mid[i]
    P[1, :, 0] += r * .5; P[n, :, 0] -= r * .5
    if sag is not None: up = np.abs(P[..., 1] - y1) < r * 1.2; P[..., 1] -= up * sag(P[..., 0], P[..., 2])
    P = np.concatenate([P, P[:, :1]], 1); per = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[1], axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(o[0] + P[..., 0] * uvs, o[1] + per[None] * uvs), -1); w = np.tile(np.r_[[0, .7, 0] * 4, 0], (n + 2, 1)); w[q] = .6; m = P.shape[1]; v = P.reshape(-1, 3); uv = uv.reshape(-1, 2); f = grid(P, flip=True); a = len(v)
    v = np.r_[v, [P[0, :-1].mean(0)], [P[-1, :-1].mean(0)]]; uv = np.r_[uv, uv[:1], uv[-1:]]; f += [(a, i, i + 1) for i in range(m - 1)] + [(a + 1, (n + 1) * m + i + 1, (n + 1) * m + i) for i in range(m - 1)]; return v, f, uv, np.r_[w.ravel(), .5, .5]


def planks():
    x = np.unique(np.r_[np.linspace(-600, 600, 241), -599, 599]); _, _, g = section(x, [0]); cut, dep = [], []
    for i in range(7):                                                                            # every plank: a sunk seam, a rounded edge, a flat middle that stands out a little
        a, b = PLANKS[i], PLANKS[i + 1]; e = .004; inside = [a + e, a + 3 * e, a + .25 * (b - a), a + .5 * (b - a), a + .75 * (b - a), b - 3 * e, b - e]; d = [-.10, 0, .10, .14, .10, 0, -.10]
        if i == 0: inside[0], d[0] = 0, .10; inside[1], d[1] = .03, .10
        cut += [a] * (i > 0) + inside; dep += [-S['planking']['seam_groove_depth']] * (i > 0) + d
    cut, dep = np.r_[cut, 1], np.r_[dep, 0]; z, y, g = section(x, cut); z2, y2, _ = section(x, np.linspace(0, 1, 121)); fine = np.linspace(0, 1, 121); dz, dy = np.gradient(z2, axis=1), np.gradient(y2, axis=1); l = np.hypot(dz, dy) + 1e-9; nz = np.array([np.interp(cut, fine, a) for a in dy / l]); ny = -np.array([np.interp(cut, fine, a) for a in dz / l]); nz[:, 0], ny[:, 0] = 0, -1
    M, N_ = [], []
    for sd, s in enumerate((1, -1)):
        P = np.stack([np.broadcast_to(x[:, None], z.shape), y + ny * dep, s * np.maximum(z + nz * dep, 0)], -1); uv = np.stack(np.broadcast_arrays((x[:, None] + 600) / 1200, (.5 if sd == 0 else 0) + cut[None] * .5 * .9995 + .0002), -1); M.append((P.reshape(-1, 3), grid(P, flip=s > 0), uv.reshape(-1, 2), 0.))
        c = np.linspace(0, 1, 40); zi, yi, gi = section(x, c); nzi = np.array([np.interp(c, fine, a) for a in dy / l]); nyi = -np.array([np.interp(c, fine, a) for a in dz / l]); nzi[:, 0], nyi[:, 0] = 0, -1; Q = np.stack([np.broadcast_to(x[:, None], zi.shape), yi - nyi * TH, s * np.maximum(zi - nzi * TH, 0)], -1); Q[:, -1, 1] = yi[:, -1]; top = np.stack([P[:, -1], Q[:, -1]], 1); uvi = np.stack(np.broadcast_arrays(x[:, None] / 100, c[None] * gi[:, None] / 100 + sd * .37), -1); N_.append((Q.reshape(-1, 3), grid(Q, flip=s < 0), uvi.reshape(-1, 2), .1)); N_.append((top.reshape(-1, 3), grid(top, flip=s > 0), np.stack([np.repeat(x, 2) / 100, np.tile([0, .03], len(x))], -1), .5))
    v, f, u, w = join(*M); add('hull_outside', v, f, u, 'outside', w); v, f, u, w = join(*N_); add('hull_inside', v, f, u, 'inside', w, bilge(v))
    E = []
    for xe, sg in ((-600, -1), (600, 1)):                                                         # transom and stem: a thick board closes each end
        s = np.linspace(0, 1, 30); a, b, _ = section(xe, s); o = np.r_[np.c_[a[0], b[0]], np.c_[-a[0][::-1], b[0][::-1]]] * [1.0, 1.0]; c = o.mean(0); L = [(xe - sg * 4, .93), (xe + sg * .6, .995), (xe + sg * 1.6, .97), (xe + sg * 2.0, .90)]; P = np.array([np.c_[np.full(len(o), xx), (o[:, 1] - c[1]) * k + c[1], (o[:, 0] - c[0]) * k + c[0]] for xx, k in L]); P = np.concatenate([P, P[:, :1]], 1); v = np.r_[P.reshape(-1, 3), [[xe + sg * 2.0, c[1], 0]], [[xe - sg * 4, c[1], 0]]]; m = P.shape[1]; f = grid(P, flip=sg > 0) + [((4 * m), 3 * m + i, 3 * m + i + 1)[::(1 if sg < 0 else -1)] for i in range(m - 1)] + [((4 * m + 1), i + 1, i)[::(1 if sg < 0 else -1)] for i in range(m - 1)]; E.append((v, f, v[:, [2, 1]] / 100, .3))
    v, f, u, w = join(*E); add('hull_ends', v, f, u, 'rail', w)


def rail():
    q = S['rail']; o, i, h, r = q['outboard_of_plank_face'], q['inboard_of_plank_face'], q['height'], q['corner_radius']; a = np.linspace(0, np.pi / 2, 7); prof = np.vstack([[[o - .5, 0], [o - .12, .12], [o, .5]], np.c_[o - r + r * np.cos(a), h - r + r * np.sin(a)], np.c_[-i + r - r * np.sin(a), h - r + r * np.cos(a)], [[-i, .5], [-i + .12, .12], [-i + .5, 0], [o - .5, 0]]]); per = np.r_[0, np.cumsum(np.hypot(*np.diff(prof, axis=0).T))]; M = []
    x = np.arange(q['x_from'], q['x_to'] + .1, 5.); z, y, _ = section(x, [1.])
    for s in (1, -1):
        P = np.stack([np.broadcast_to(x[:, None], (len(x), len(prof))), y + prof[None, :, 1], s * (z + prof[None, :, 0])], -1); grip = smooth_band(x); w = np.clip(np.outer(grip, np.isin(np.arange(len(prof)), range(4, 17))) * .85 + .10, 0, 1); f = grid(P, flip=s < 0); v = P.reshape(-1, 3); m = len(prof); uv = np.stack(np.broadcast_arrays(x[:, None] / 100, per[None] / 100 + .2 * s), -1).reshape(-1, 2); n = len(v); v = np.r_[v, [P[0, :-1].mean(0)], [P[-1, :-1].mean(0)]]; uv = np.r_[uv, uv[:1], uv[-1:]]; f += [(n, k + 1, k)[::s] for k in range(m - 1)] + [(n + 1, (len(x) - 1) * m + k, (len(x) - 1) * m + k + 1)[::s] for k in range(m - 1)]; M.append((v, f, uv, np.r_[w.ravel(), .6, .6]))
    v, f, u, w = join(*M); add('rail', v, f, u, 'rail', w); b = q['bead_band']; B = []; k = np.linspace(0, 2 * np.pi, 25); pr = np.array([[1, -.1], [1, .28], [.90, .42], [.80, .40], [.72, .34], [.52, .62], [.28, .86], [0, 1.]]) * [b['disc_diameter'] / 2, b['disc_height']]
    for x0 in np.arange(b['x_from'], b['x_to'] + .1, b['spacing']):
        s_ = np.linspace(.6, 1, 200); z, y, g = section(x0, s_); j = np.argmin(np.abs(y[0] - (y[0, -1] - b['below_gunwale']))); z2, y2, _ = section(x0 + 1, s_[j:j + 1]); z3, y3, _ = section(x0 - 1, s_[j:j + 1]); tx = np.array([2, (y2 - y3)[0, 0], (z2 - z3)[0, 0]]); ts = np.array([0, y[0, j] - y[0, j - 1], z[0, j] - z[0, j - 1]]); tx /= np.linalg.norm(tx); ts /= np.linalg.norm(ts); nn = np.cross(tx, ts); nn /= np.linalg.norm(nn); nn *= np.sign(nn[2]); c = np.array([x0, y[0, j], z[0, j]])
        for s in (1, -1): Q = c + pr[:, None, :1] * (np.cos(k)[None, :, None] * tx + np.sin(k)[None, :, None] * ts) + pr[:, None, 1:] * nn; Q = Q * [1, 1, s]; B.append((Q.reshape(-1, 3), grid(Q, flip=s < 0), Q.reshape(-1, 3)[:, :2] / 12, 0.))
    v, f, u, w = join(*B); add('bead_band', v, f, u, 'gold', w)


def smooth_band(x): return np.exp(-((((x + 300) % 170) - 85) / 45) ** 2) * ((x > -390) & (x < 300))


def ribs():
    q = S['frames']; M = []; s = np.linspace(0, .985, 40); s = np.r_[-s[::-1], s[1:]]
    for x0 in q['x']:
        z, y, _ = section(x0, np.abs(s)); z, y = z[0] * np.sign(s), y[0]; dz, dy = np.gradient(z), np.gradient(y); l = np.hypot(dz, dy); nz, ny = -dy / l, dz / l; C = np.stack([np.full(len(s), x0), y + ny * TH, z + nz * TH], -1); N_ = np.stack([0 * nz, ny, nz], -1); d, w = q['depth'], q['width'] / 2; ring = [(-w, -.3), (-w, d - .5), (-w + .5, d), (w - .5, d), (w, d - .5), (w, -.3), (-w, -.3)]; P = np.stack([C + N_ * b + np.array([a, 0, 0]) for a, b in ring], 1); per = np.r_[0, np.cumsum([math.dist(ring[i], ring[i + 1]) for i in range(6)])]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(L[:, None] / 100, per[None] / 100 + R.random()), -1); v = P.reshape(-1, 3); f = grid(P, flip=False); M.append((v, f, uv.reshape(-1, 2), np.tile([.1, .5, .5, .5, .5, .1, .1], len(s))))
    v, f, u, w = join(*M); add('frames', v, f, u, 'timber', w, bilge(v))


def floors():
    M, NL = [], []
    for q in S['floors']:
        x0, x1, t, th, n, gap = q['x_from'], q['x_to'], q['top_y'], q['thickness'], q['boards'], q['gap']; xs = np.linspace(x0, x1, max(3, int((x1 - x0) / 12))); half = inner(xs, t - th) - .8; pieces = [(x0, x1)] if x1 - x0 < 300 else None; fr = [f for f in S['frames']['x'] if x0 + 4 < f < x1 - 4]
        for b in range(n):
            a, c = -half + 2 * half * b / n + gap / 2, -half + 2 * half * (b + 1) / n - gap / 2; cuts = pieces or (lambda m: [(x0, m), (m + .5, x1)])(fr[2 + (b * 3) % 5])
            for p0, p1 in cuts:
                m = (xs >= p0 - 12) & (xs <= p1 + 12); X = np.linspace(p0, p1, 40); dy = R.normal(0, .06); M.append(box(p0, p1, t - th + dy, t + dy, np.interp(X, xs[m], a[m]), np.interp(X, xs[m], c[m]), r=.28, nx=40))
                for f_ in fr:
                    if p0 + 2 < f_ < p1 - 2: za, zc = np.interp(f_, xs, a), np.interp(f_, xs, c); NL += [(f_ + R.normal(0, .3), t + dy, za + k * (zc - za)) for k in (.2, .8)]
    v, f, u, w = join(*M); add('floor_boards', v, f, u, 'timber', w); K = []; k = np.linspace(0, 2 * np.pi, 9); pr = np.array([[.62, -.1], [.60, .06], [.40, .13], [0, .15]])
    for c in NL: Q = np.array(c) + np.stack([pr[:, :1] * np.cos(k), np.broadcast_to(pr[:, 1:], (4, 9)), pr[:, :1] * np.sin(k)], -1); K.append((Q.reshape(-1, 3), grid(Q, flip=False), Q.reshape(-1, 3)[:, [0, 2]] / 12, 0.))
    v, f, u, w = join(*K); add('floor_nails', v, f, u, 'iron', w)


def seats():
    M, F_ = [], []; q = S['thwarts']; t, th = q['top_y'], q['thickness']; row = {r['name']: r['z'] for r in S['crew']['rowers']}
    for b in q['list']:
        L0, L1 = b['length_back_edge'] / 2, b['length_front_edge'] / 2; zs = row[b['seat']]; n = 60; z = np.linspace(-1, 1, n); w = b['x_to'] - b['x_from']; r = q['edge_radius']; a = np.linspace(0, np.pi / 2, 5); ring = np.vstack([np.c_[r - r * np.sin(a), -th + r - r * np.cos(a)][::-1] * [1, 1], np.c_[r - r * np.cos(a), -r + r * np.sin(a)], np.c_[w - r + r * np.sin(a), -r + r * np.cos(a)], np.c_[w - r + r * np.cos(a), -th + r - r * np.sin(a)]]); ring = np.r_[ring, ring[:1]]; ln = L0 + (L1 - L0) * ring[:, 0] / w; P = np.stack([np.broadcast_to(b['x_from'] + ring[:, 0], (n, len(ring))), np.broadcast_to(t + ring[:, 1], (n, len(ring))).copy(), z[:, None] * ln], -1); sit = np.exp(-((P[..., 2] - zs) / 17) ** 4); topf = ring[:, 1] > -r * .7; P[..., 1] -= .45 * sit * topf * np.sin(np.pi * np.clip(ring[:, 0] / w, 0, 1)) ** .5; per = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]; uv = np.stack(np.broadcast_arrays(P[..., 2] / 100 + b['x_from'] * .013, per[None] / 100), -1); wr = np.clip(.12 + .95 * sit * topf, 0, 1); v = P.reshape(-1, 3); f = grid(P, flip=True); m = len(ring); k = len(v); v = np.r_[v, [P[0, :-1].mean(0)], [P[-1, :-1].mean(0)]]; uv = np.r_[uv.reshape(-1, 2), [[0, 0], [0, 0]]]; f += [(k, i, i + 1) for i in range(m - 1)] + [(k + 1, (n - 1) * m + i + 1, (n - 1) * m + i) for i in range(m - 1)]; M.append((v, f, uv, np.r_[wr.ravel(), .3, .3]))
        fb = S['foot_blocks']; xa, xb = (b['x_from'] + 16 + c for c in fb['forward_of_seat']); za, zb = sorted(zs + (1 if zs > 0 else -1) * c for c in fb['sideways_from_sitting_line']); f0 = S['floors'][0]['top_y']; v, f, u, w_ = box(xa, xb, f0 - .1, fb['top_y'], za, zb, r=.5, nx=8); k = (v[:, 0] - xa) / (xb - xa); hi = v[:, 1] > f0 + .6; v[:, 1] = np.where(hi, v[:, 1] - 2.6 * (1 - np.clip(k, 0, 1)) * (v[:, 1] - f0) / (fb['top_y'] - f0), v[:, 1]); F_.append((v, f, u, np.clip(w_ + .5 * hi, 0, 1)))
    d = S['drummer_seat']; M.append((lambda b: (b[0], b[1], b[2], np.clip(b[3] + .5 * (np.abs(b[0][:, 2]) < 20) * (b[0][:, 1] > d['top_y'] - 1), 0, 1)))(box(d['x'] - d['front_to_back'] / 2, d['x'] + d['front_to_back'] / 2, d['top_y'] - d['thickness'], d['top_y'], -d['length'] / 2, d['length'] / 2, r=1.1, nx=20)))
    x = np.linspace(-372, 318, 120); y1 = t - th; z = inner(x, y1 - 1.5)                                              # the strip that carries the seats
    for s in (1, -1): C = np.stack([x, np.full(len(x), y1 - 1.5), s * (z - 1.7)], -1); q_ = sweep(C, np.tile([[2., 1.5]], (len(x), 1)) [:, ::-1], 16, up=(0, 1., 0), uvs=1 / 100., sq=6.); M.append((q_[0], q_[1], q_[2][:, ::-1], .15))      # grain along the strip
    v, f, u, w = join(*M); add('seats', v, f, u, 'rail', w); v, f, u, w = join(*F_); add('foot_blocks', v, f, u, 'timber', w)


def material(name):
    """paint, chips and bare wood in layers; every map lies on the surface at true size (uv: 1 m to a tile, "uv" of the outside: the big paint)"""
    m = bpy.data.materials.new('boat_' + name); m.use_nodes = True; t = m.node_tree; n, l = t.nodes, t.links; b = n['Principled BSDF']; HL = T / 'hull'; lin = lambda h: tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5))
    def put(s, v): l.new(v, s) if isinstance(v, bpy.types.NodeSocket) else setattr(s, 'default_value', (*v, 1) if s.type == 'RGBA' and np.ndim(v) and len(v) == 3 else v)
    def op(k, *v, clamp=False): q = n.new('ShaderNodeMath'); q.operation = k; q.use_clamp = clamp; [put(q.inputs[i], a) for i, a in enumerate(v)]; return q.outputs[0]
    def mix(a, c, f): q = n.new('ShaderNodeMix'); q.data_type = 'RGBA'; q.clamp_factor = True; put(q.inputs[0], f); put(q.inputs[6], a); put(q.inputs[7], c); return q.outputs[2]
    def vec(k, a, c): q = n.new('ShaderNodeVectorMath'); q.operation = k; put(q.inputs[0], a); put(q.inputs[3 if k == 'SCALE' else 1], c); return q.outputs[0]
    ramp = lambda x, lo, hi: op('MULTIPLY_ADD', x, 1 / (hi - lo), -lo / (hi - lo), clamp=True)
    def uvm(name, k): q = n.new('ShaderNodeUVMap'); q.uv_map = name; return vec('SCALE', q.outputs[0], k)
    def tex(p, uv, data=True): q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(p), check_existing=True); q.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; l.new(uv, q.inputs[0]); return q.outputs[0]
    def rgb(c): q = n.new('ShaderNodeSeparateColor'); l.new(c, q.inputs[0]); return q.outputs[0], q.outputs[1], q.outputs[2]
    def nor(c, k, uv): q = n.new('ShaderNodeNormalMap'); q.uv_map = uv; put(q.inputs['Strength'], k); l.new(c, q.inputs['Color']); return q.outputs[0]
    geo = n.new('ShaderNodeNewGeometry').outputs['Normal']; stack = lambda *v: (lambda s: ([s.append(vec('ADD', s[-1], vec('SUBTRACT', x, geo))) for x in v[1:]], vec('NORMALIZE', s[-1], (0, 0, 0)))[1])([v[0]])
    if name in ('gold', 'iron'):
        d, k = dict(gold=(T / 'drum', 'brass'), iron=(T / 'drum', 'iron'))[name]; u = uvm('uv', 1.); _, g, me = rgb(tex(d / f'{k}_orm.png', u)); l.new(tex(d / f'{k}_colour.png', u, False), b.inputs['Base Color']); l.new(g, b.inputs['Roughness']); l.new(me, b.inputs['Metallic']); l.new(nor(tex(d / f'{k}_normal.png', u), 1., 'uv'), b.inputs['Normal']); return m
    true = 'uv_true' if name == 'outside' else 'uv'; at = n.new('ShaderNodeAttribute'); at.attribute_name = 'wear'; wear, dirt, _ = rgb(at.outputs['Color'])
    order, crack, brush = rgb(tex(HL / 'lacquer_mask.png', uvm(true, 1 / .762))); lac = tex(HL / 'lacquer_normal.png', uvm(true, 1 / .762)); wood = tex(HL / 'timber_colour.png', uvm(true, 1.15), False); _, wr, wao = rgb(tex(HL / 'timber_orm.png', uvm(true, 1.15))); wn = tex(HL / 'timber_normal.png', uvm(true, 1.15)); tone, ring, grime = rgb(tex(HL / 'stain_mask.png', uvm(true, .25)))
    if name in ('outside', 'rail'):
        if name == 'outside':
            u = uvm('uv', 1.); team, worn, _ = rgb(tex(HL / 'outside_mask.png', u)); col = mix(tex(HL / 'outside_colour.png', u, False), lin(S['materials']['team_colours']['red_dragon'][0]), team); _, rough, metal = rgb(tex(HL / 'outside_orm.png', u)); base, tint, under, coat = nor(tex(HL / 'outside_normal.png', u), 1., 'uv'), (1.25, .92, .62), lin('#3a1a12'), .30
        else:
            worn = op('MULTIPLY_ADD', wear, op('MULTIPLY_ADD', tone, .75, -.10), .006, clamp=True); col, rough, metal, base, tint, under, coat = mix(lin('#35110c'), lin('#5e1d13'), tone), .27, 0., geo, (1.75, 1.18, .72), lin('#2a120c'), .20
        chip = op('MULTIPLY_ADD', op('SUBTRACT', worn, order), 14., .5, clamp=True); deep = op('MULTIPLY_ADD', op('SUBTRACT', op('MULTIPLY', worn, .72), order), 14., .5, clamp=True)
        lum = op('MULTIPLY_ADD', brush, .42, .79); lum = op('MULTIPLY', lum, op('SUBTRACT', 1., op('MULTIPLY', crack, .55))); col = vec('SCALE', col, lum); col = mix(col, under, chip); col = mix(col, vec('MULTIPLY', wood, tint), deep); col = mix(col, (.045, .032, .022), op('MULTIPLY', grime, .22)); l.new(col, b.inputs['Base Color'])
        r = op('ADD', rough, op('MULTIPLY_ADD', brush, .16, -.08)); r = op('ADD', r, op('MULTIPLY', crack, .25)); r = op('ADD', r, op('MULTIPLY', grime, .16)); r = op('ADD', r, op('MULTIPLY', chip, .24)); r = op('ADD', r, op('MULTIPLY', deep, .10 if name == 'outside' else -.06), clamp=True); l.new(r, b.inputs['Roughness']); solid = op('SUBTRACT', 1., chip); put(b.inputs['Metallic'], op('MULTIPLY', solid, metal)); put(b.inputs['Coat Weight'], op('MULTIPLY', solid, coat)); b.inputs['Coat Roughness'].default_value = .13
        nn = stack(base, nor(lac, 1.6, true), nor(wn, op('MULTIPLY', deep, .8), true)); bu = n.new('ShaderNodeBump'); bu.inputs['Strength'].default_value = 1.; bu.inputs['Distance'].default_value = .0007; l.new(op('MULTIPLY_ADD', op('ADD', chip, deep), -.5, 1.), bu.inputs['Height']); l.new(nn, bu.inputs['Normal']); l.new(bu.outputs[0], b.inputs['Normal']); return m
    if name == 'inside': u = uvm('uv', 1.); src = T / 'dark_wooden_planks'; col = vec('MULTIPLY', tex(src / 'Diffuse.jpg', u, False), (1.15, .86, .62)); rough = rgb(tex(src / 'Rough.jpg', u))[0]; nn = stack(nor(tex(src / 'nor_gl.jpg', u), 1.25, 'uv'), nor(wn, .55, 'uv'))
    else: col = vec('SCALE', vec('MULTIPLY', wood, (2.7, 1.9, 1.22)), op('MULTIPLY_ADD', wao, .8, .2)); rough = wr; nn = nor(wn, 1.15, 'uv')
    col = vec('SCALE', col, op('MULTIPLY_ADD', tone, .75, .62)); col = mix(col, vec('MULTIPLY', col, (1.75, 1.6, 1.45)), op('MULTIPLY', wear, op('MULTIPLY_ADD', tone, 1.2, -.2, clamp=True))); col = vec('SCALE', col, op('SUBTRACT', 1., op('MULTIPLY', ring, .38))); col = mix(col, (.030, .022, .015), op('MAXIMUM', op('MULTIPLY', grime, .45), op('MULTIPLY', dirt, op('MULTIPLY_ADD', tone, .5, .35)))); l.new(col, b.inputs['Base Color'])
    r = op('MULTIPLY_ADD', rough, .55, .24); r = op('SUBTRACT', r, op('MULTIPLY', wear, .10)); r = op('SUBTRACT', r, op('MULTIPLY', dirt, .16), clamp=True); l.new(r, b.inputs['Roughness']); l.new(nn, b.inputs['Normal']); return m


def true_size(v):
    """uv of the outside at 1 m to a tile: along the boat, and up the plank face from the keel"""
    s = np.linspace(0, 1, 160); xs = np.linspace(-600, 600, 121); zz, yy, g = section(xs, s); from_ = np.clip(np.searchsorted(xs, v[:, 0]), 0, 120); run = np.array([np.interp(y, yy[i], s * g[i]) for y, i in zip(v[:, 1], from_)]); return np.c_[v[:, 0] / 100, np.where(v[:, 2] >= 0, run / 100, run / 100 + 3.31)]


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); planks(); rail(); ribs(); floors(); seats(); mats = {}; tri = 0
    for name, v, f, uv, mat, wear, dirt in parts:
        me = bpy.data.meshes.new(name); me.from_pydata((np.c_[v[:, 0], -v[:, 2], v[:, 1]] / 100).tolist(), [], f); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); L = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', L); me.uv_layers.new(name='uv').data.foreach_set('uv', uv[L].astype(np.float32).ravel()); name == 'hull_outside' and me.uv_layers.new(name='uv_true').data.foreach_set('uv', true_size(v)[L].astype(np.float32).ravel()); c = me.color_attributes.new('wear', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.c_[wear, dirt, 0 * wear, np.ones(len(wear))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.validate()
        if mat not in mats: mats[mat] = material(mat)
        me.materials.append(mats[mat]); tri += sum(len(q) - 2 for q in f)
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    '--no-export' in A or np.savez_compressed(O / 'hull_mesh.npz', **{p[0]: p[1] for p in parts}); a = np.concatenate([p[1] for p in parts]); print(tri, 'triangles; spans', a.min(0).round(1), a.max(0).round(1))


def export(): bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=str(O / 'hull.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); (O / 'hull_unreal.json').write_text(json.dumps(dict(origin='amidships on the centre line; still water at y = 10 cm', axes=S['about']['to_unreal'], outside='boat/textures/hull/outside_colour, _orm (R occlusion, G roughness, B metal), _normal (OpenGL: tick Flip Green Channel), _mask (R team colour, G how much paint is off)', layers='on the second uv set (outside) or the first (all others), 1 unit = 1 m: lacquer_mask (76.2 cm tile: R order in which paint comes off, G cracks, B brush strokes), lacquer_normal, timber_colour, _orm, _normal (used at 87 cm to a tile), stain_mask (4 m tile: R tone, G water marks, B dirt); the layering is material() in hull.py', vertex_colour='R worn, G damp and dirt', others='inside: dark_wooden_planks; gold and iron: boat/textures/drum'), indent=1))


def pictures():
    sc = bpy.context.scene; bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -.205)); fl = bpy.data.materials.new('floor'); fl.use_nodes = True; fl.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .31, 1); bpy.context.object.data.materials.append(fl); w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .38
    for loc, e, size, col in (((3, -7, 6), 760, 3., (1, .95, .88)), ((9, 5, 5), 420, 3., (.88, .94, 1)), ((-9, -3, 5), 300, 3., (1, .97, .92))): l = bpy.data.lights.new('a', 'AREA'); l.energy, l.size, l.color = e, size, col; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = (Vector((0, 0, .2)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co; r, cy = sc.render, sc.cycles; r.engine, cy.device, cy.samples, cy.use_denoising = 'CYCLES', 'CPU', int(arg('--samples', 64)), True; cy.max_bounces = 5; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; px = int(arg('--px', 1400))
    shots = dict(side=((.25, 0, .22), (3.2, -14.5, 3.4), 40, .34), bow=((4.35, -.3, .24), (6.6, -3.4, 1.05), 40, .56), inside=((.4, 0, .02), (-3.9, -.25, 1.9), 28, .62), seat=((-1.5, -.25, .16), (-.4, -1.55, 1.15), 45, .66), paint=((1.62, -.62, .31), (1.98, -1.62, .72), 52, .62), scales=((3.55, -.50, .34), (4.05, -1.62, .62), 52, .62), wood=((-.62, .05, .20), (-.95, -.55, 1.02), 40, .66)); only = arg('--shots', ','.join(shots)).split(',')
    for k in only: at, frm, lens, asp = shots[k]; cam.lens, co.location = lens, frm; co.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler(); r.resolution_x, r.resolution_y = px, int(px * asp); r.filepath = str(O / f'hull_{k}.png'); bpy.ops.render.render(write_still=True); print('picture', r.filepath, flush=True)


build(); '--no-export' in A or export(); bpy.ops.wm.save_as_mainfile(filepath=str(O / 'hull.blend')) if '--save' in A else None; '--no-pictures' in A or pictures()
