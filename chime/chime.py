"""chime.py: the bell chime that hangs over the finish line (after references/chime) -> chime/out/chime.fbx, chime.json, picture_*.png
Seven meshes, each with its hinge at its own origin (cm, z up, the front looks to -y): chime_hang (cord and cloud plate), chime_canopy, chime_bell (chain and bell, six times), chime_ball (thin chain, clapper, jingle ball, six times), chime_rod, chime_tablet, chime_tassel. chime.json says where each one hangs from which. 1 pixel of the front picture = .247 cm; from the hook to the end of the tassel 270 cm.
Point colour: bronze: R rubbed bright, G dark and dirty; silk: R brightness of the thread, G how far it swings (0 top, 1 end), B its own rhythm.
First chime/paint_chime.py. Run: blender -b --factory-startup -t 8 -P chime/chime.py -- [--shots front,near,below,bell,tablet,tassel] [--px 1000] [--samples 40]"""
import sys, json; from pathlib import Path
import bpy, numpy as np; from mathutils.geometry import delaunay_2d_cdt
H = Path(__file__).resolve().parent; O, T = H / 'out', H / 'textures'; sys.path[:0] = [str(H.parent / 'boat')]
from shapes import sweep
CM = .247; PX = 24; Z = np.load(O / 'relief.npz'); pi = np.pi; at = lambda y: -(y + 10) * CM                       # height below the hook of a pixel row
OUT_ = np.array([(207, 0), (209, 12), (215, 27), (224, 54), (235, 78), (250, 104), (270, 129), (290, 148), (305, 160), (325, 172), (345, 182), (365, 191), (385, 199), (408, 206)], float)
RIM = [(432, 354.4), (416, 355.2), (400, 360), (390, 366), (382.5, 373.7), (375, 378.2), (363.7, 379.4), (355, 382.5), (346, 390), (336, 396), (325, 399.4), (318, 401.5)]
RIB = np.array([(207, 0), (212, 14), (215, 24), (225, 41), (240, 56), (255, 66), (270, 74.5), (285, 81.5), (300, 87.5), (315, 93), (330, 98), (345, 102), (365, 106), (385, 109), (408, 111)], float)
from scipy.interpolate import CubicSpline, PchipInterpolator; from scipy.ndimage import map_coordinates
_t = np.r_[0, np.cumsum(np.hypot(*np.diff(OUT_, axis=0).T))]; _q = np.linspace(0, _t[-1], 4000); _y, _r = PchipInterpolator(_t, OUT_[:, 0])(_q), PchipInterpolator(_t, OUT_[:, 1])(_q); S_ = np.r_[0, np.cumsum(np.hypot(np.diff(_y), np.diff(_r)))] * CM; LONG = S_[-1]
radius, drop, way = (lambda s: np.interp(s, S_, _r * CM)), (lambda s: np.interp(s, S_, (_y - 207) * CM)), (lambda z: np.interp(z, (_y - 207) * CM, S_)); rib = PchipInterpolator(RIB[:, 0], RIB[:, 1])
def line(p, n=16, closed=False): p = np.asarray(p, float); p = np.r_[p, p[:1]] if closed else p; t = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(p, axis=0), axis=1), 1e-6) ** .6)]; q = CubicSpline(t, p, bc_type='periodic' if closed else 'natural')(np.linspace(0, t[-1], n * len(p))); return q[:-1] if closed else q
_e = line(RIM, 30); _a = np.abs(_e[:, 0] - 432) / rib(np.clip(_e[:, 1], 209, 407)); _i = np.argsort(_a); lower = lambda a: np.interp(np.abs(a), _a[_i], way((_e[:, 1] - 207) * CM)[_i]) + .55          # the same edge as in ornament.py
PIV = dict(hang=at(-10), canopy=at(188), bell=at(402), ball=at(530), rod=at(236), tablet=at(473), tassel=at(713)); ARM = 206 * CM * .985
parts = {}
def add(part, v, f, uv, mat, rub=0., dark=0., third=0., n=None):
    f = [tuple(int(i) for i in q) for q in f]; k = len(v); parts.setdefault(part, []).append((np.asarray(v, float), f, np.asarray(uv, float), mat, *(np.broadcast_to(np.asarray(c, float), k) for c in (rub, dark, third)), n))
def grid(m, n, flip=False):
    i = np.arange(m * n).reshape(m, n); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); return q[:, ::-1] if flip else q
def turn(part, prof, seg=48, mat='bronze', rub=0., dark=0., tile=20., place=(0, 0, 0), wave=None, fine=0):
    """a solid turned round z from (r, z); the picture joins up behind"""
    p = np.asarray(prof, float); p = line(p, fine) if fine else p; th = np.linspace(0, 2 * pi, seg + 1); r = np.repeat(p[None, :, 0], seg + 1, 0); r = r if wave is None else r + wave(th[:, None], p[None, :, 1]); P = np.stack([r * np.cos(th)[:, None], r * np.sin(th)[:, None], np.broadcast_to(p[:, 1], r.shape)], -1); l = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; k = max(1, round(2 * pi * p[:, 0].max() / tile))
    c = lambda q: np.broadcast_to(q(p[:, 0], p[:, 1]) if callable(q) else q, r.shape).ravel(); add(part, P.reshape(-1, 3) + place, grid(seg + 1, len(p)), np.stack(np.broadcast_arrays(th[:, None] / (2 * pi) * k, l[None] / tile), -1).reshape(-1, 2), mat, c(rub), c(dark))
def rod(part, C, r, k=10, mat='bronze', rub=0., dark=0., closed=False, up=(.1, .2, .97), sq=2.): v, f, uv, _ = sweep(np.asarray(C, float), r, k=k, up=up, uvs=1 / 20., closed=closed, sq=sq); add(part, v, f, uv, mat, rub, dark)
def ring(part, c, R, w, turned=0, n=36, k=12, **q): a = np.linspace(0, 2 * pi, n + 1)[:-1]; x = np.stack([R * np.cos(a), 0 * a, R * np.sin(a)], 1); rod(part, (x if not turned else x[:, [1, 0, 2]]) + c, w, k, closed=True, up=(0, 1., 0) if not turned else (1., 0, 0), **q)
def link(part, z, h, b, w, turned, k=8, n=20, **q):
    """one link: half length h, half width b (both to the middle of the wire), wire w"""
    a = np.linspace(0, 2 * pi, n + 1)[:-1]; x = np.stack([b * np.cos(a), 0 * a, (h - b) * np.sign(np.round(np.sin(a), 6)) + b * np.sin(a) + z], 1); rod(part, x if not turned else x[:, [1, 0, 2]], w, k, closed=True, up=(0, 1., 0) if not turned else (1., 0, 0), **q)
def chain(part, z0, z1, pitch, b, w, first=0, **q):
    n = max(1, round((z0 - z1) / pitch)); p = (z0 - z1) / n
    for i in range(n): link(part, z0 - (i + .5) * p, p / 2 + w, b, w, (i + first) % 2, **{'rub': .35, 'dark': .22, **q})
def within(P, L):
    x, y = P[:, 0], P[:, 1]; a, b = L, np.roll(L, -1, 0); c = np.zeros(len(P), bool)
    for (x0, y0), (x1, y1) in zip(a, b): k = ((y0 > y) != (y1 > y)); c ^= k & (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-12) + x0)
    return c
def slab(part, L, hole, relief, y0, w, size, thick, mat, to, step=.24, px=48.):
    """a flat cast piece from its outline (x, y down): both faces carry the relief, the edge is rounded; to(x, y) -> height above the hinge"""
    even = lambda C: (lambda C, l: np.stack([np.interp(np.linspace(0, l[-1], int(l[-1] / step) + 1)[:-1], l, C[:, i]) for i in (0, 1)], 1))(np.r_[C, C[:1]], np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[C, C[:1]], axis=0), axis=1))])
    rims = [even(L)] + ([even(hole)] if hole is not None else []); lo, hi = L.min(0), L.max(0); g = np.stack(np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step * .9)), -1); g[::2, :, 0] += step / 2; g = g.reshape(-1, 2); allr = np.concatenate(rims); ok = within(g, L) & (True if hole is None else ~within(g, hole)); g = g[ok]; g = g[np.array([np.min(np.sum((allr - p) ** 2, 1)) for p in g]) > (step * .55) ** 2]
    P = np.r_[allr, g]; E, n = [], 0
    for r in rims: E += [(n + i, n + (i + 1) % len(r)) for i in range(len(r))]; n += len(r)
    V, _, F, *_ = delaunay_2d_cdt([tuple(p) for p in P], E, [], 0, 1e-5); V = np.array([tuple(v) for v in V]); F = np.array(F); c = V[F].mean(1); F = F[within(c, L) & (True if hole is None else ~within(c, hole))]; a = V[F]; s = np.cross(np.c_[a[:, 1] - a[:, 0], 0 * a[:, 0, :1]], np.c_[a[:, 2] - a[:, 0], 0 * a[:, 0, :1]])[:, 2]; F[s < 0] = F[s < 0][:, ::-1]
    d = np.min([np.sqrt(((V[:, None] - r[None]) ** 2).sum(-1)).min(1) for r in rims], 0) if len(V) < 20000 else 1; h = map_coordinates(relief, [(V[:, 1] - y0) * px - .5, (V[:, 0] + w / 2) * px - .5], order=1, mode='nearest') - .30 * np.clip(1 - d / .22, 0, 1) ** 2; uv = np.c_[(V[:, 0] + w / 2) / w, 1 - (V[:, 1] - y0) / size]
    for s in (1, -1): add(part, np.c_[V[:, 0] * s, -s * (thick / 2 + h), to(V[:, 1])], F[:, ::-1], uv, mat, n=np.tile([0, -s, 0.], (len(V), 1)))
    for j, r in enumerate(rims):
        t = np.roll(r, -1, 0) - np.roll(r, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; o = np.stack([t[:, 1], -t[:, 0]], 1); area = np.sum(r[:, 0] * np.roll(r[:, 1], -1) - r[:, 1] * np.roll(r[:, 0], -1)); o = o * np.sign(area) * (1 if j == 0 else -1); q = np.linspace(-1, 1, 7); rr = np.r_[r, r[:1]]; oo = np.r_[o, o[:1]]; hh = np.interp(0, [0], [0]) + thick / 2 - .16
        W = np.stack([np.c_[rr[:, 0] + oo[:, 0] * .16 * (1 - k * k), np.full(len(rr), k * hh), to(rr[:, 1] + oo[:, 1] * .16 * (1 - k * k))] for k in q]); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rr, axis=0), axis=1))]; add(part, W.reshape(-1, 3), grid(7, len(rr), flip=(area > 0) == (j == 0)), np.stack(np.broadcast_arrays(l[None] / 20, q[:, None] * hh / 20), -1).reshape(-1, 2), 'bronze', .75, .05)


def hang():
    p = 'chime_hang'; c = lambda L: np.array([(x * CM, d, at(y)) for x, d, y in L]); half = [(0, 0, -12.6), (6, 0, -10), (10.3, 0, 0), (9, 0, 16), (5, 0, 34), (3, 0, 50)]; rod(p, line(np.r_[c([(-x, d, y) for x, d, y in half[:0:-1]]), c(half)], 9), .68, 12, rub=.25, dark=.45)
    turn(p, [(0, at(46)), (1.9, at(46)), (2.35, at(48)), (2.45, at(52)), (2.45, at(62)), (2.35, at(66)), (1.9, at(68)), (1.7, at(69)), (2.0, at(70)), (2.05, at(73)), (1.7, at(76)), (0, at(76))], 40, dark=.6)
    for s in (1, -1):                                                                          # the plaited bead: cords that cross over and under
        for i in range(7): t = np.linspace(0, 1, 26); a = i / 7 * 2 * pi + s * t * 1.35 * pi; r = 2.62 + .16 * np.cos(t * 7 * 1.35 * pi + (0 if s > 0 else pi)); rod(p, np.stack([r * np.cos(a), r * np.sin(a), at(48.5) + (at(65.5) - at(48.5)) * t], 1), .27, 7, rub=.5, dark=.15)
    for y in (47.4, 66.6): ring_flat(p, (0, 0, at(y)), 2.5, .34, rub=.6)
    for x, lean, w in ((-1.45, -.25, .50), (0, 0, .56), (1.45, .25, .50), (-.75, .5, .40), (.75, -.5, .40)): rod(p, line(c([(x * 1.4, 0, 72), (x * 2.6 + lean * 4, -1.7, 86), (x * 2.9 - lean * 4, -2.25, 104), (x * 3.2, -2.2, 120), (x * 3.2, -1.0, 129.4), (x * 3.2, 1.0, 129.4), (x * 3.2, 2.2, 120), (x * 2.9 + lean * 4, 2.25, 104), (x * 2.6 - lean * 4, 1.7, 86)]), 8, closed=True), w, 9, closed=True, rub=.3, dark=.4, up=(1, .1, 0))
    slab(p, Z['plate_out'], Z['plate_hole'], Z['plate'], float(Z['plate_y0']), 32., 20., 2.0, 'plate', lambda y: -(y + 2.47)); link(p, at(178.6), 3.45, 1.55, .42, 1, 12, 32, rub=.6, dark=.1)
def ring_flat(part, c, R, w, n=40, k=10, **q): a = np.linspace(0, 2 * pi, n + 1)[:-1]; rod(part, np.stack([R * np.cos(a), R * np.sin(a), 0 * a], 1) + c, w, k, closed=True, up=(0, 0, 1.), **q)


def shell(a, s, k):
    """a point of the canopy: a = -1..1 across field k, s = cm down from the top; between a circle and a hexagon"""
    f = a * pi / 6; b = .48 * np.clip((s - 5) / 22, 0, 1); r = radius(s) * (1 - b + b * np.cos(pi / 6) / np.cos(f)); g = f + (k - 1.5) * pi / 3; return np.stack([r * np.cos(g), r * np.sin(g), at(207) - PIV['canopy'] - drop(s)], -1)
def outward(a, s, k): e = 1e-3; n = np.cross(shell(a + e, s, k) - shell(a - e, s, k), shell(a, s + .05, k) - shell(a, s - .05, k)); return -n / np.linalg.norm(n, axis=-1, keepdims=True)
def canopy(na=150, ns=230, thick=1.25):
    p = 'chime_canopy'; h, size = Z['panel'], Z['panel'].shape[0] / PX; a = np.linspace(-1, 1, na); v = np.linspace(0, 1, ns); A, V = np.meshgrid(a, v); S = .5 + (lower(A) - .5) * V; X = A * pi / 6 * radius(S); hh = map_coordinates(h, [S * PX - .5, (X + 28) * PX - .5], order=1, mode='nearest'); uv = np.stack([(X + 28) / 56, 1 - S / size], -1)
    a2 = np.linspace(-1, 1, 61); A2, V2 = np.meshgrid(a2, np.linspace(1, 0, 50)); S2 = .5 + (lower(A2) - .5) * V2
    for k in range(6):
        n = outward(A, S, k); w = (np.clip((np.abs(A) * 1 - 1) * pi / 6 * radius(S) / 1.5 + 1, 0, 1) ** 2)[..., None]; g = (k - 1.5 + np.sign(A) * .5) * pi / 3; o = np.stack([np.cos(g) * np.hypot(n[..., 0], n[..., 1]), np.sin(g) * np.hypot(n[..., 0], n[..., 1]), n[..., 2]], -1); n = n * (1 - w) + o * w; n /= np.linalg.norm(n, axis=-1, keepdims=True); P = shell(A, S, k) + n * hh[..., None]; add(p, P.reshape(-1, 3), grid(ns, na, flip=True), uv.reshape(-1, 2), 'panel', n=n.reshape(-1, 3))
        e, ne = shell(a, lower(a), k), outward(a, lower(a), k); dn = shell(a, lower(a) + .5, k) - e; dn /= np.linalg.norm(dn, axis=1)[:, None]; top = hh[-1]; t = np.linspace(0, pi, 9); mid, rad = (top - thick) / 2, (top + thick) / 2; R = np.stack([e + ne * (mid + rad * np.cos(q))[:, None] + dn * (.34 * np.sin(q)) for q in t]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]; add(p, R.reshape(-1, 3), grid(9, na, flip=True), np.stack(np.broadcast_arrays(L[None] / 20, t[:, None] * .05), -1).reshape(-1, 2), 'bronze', .55, .1)
        I = shell(A2, S2, k) - outward(A2, S2, k) * thick; add(p, I.reshape(-1, 3), grid(50, 61, flip=True), np.stack([A2 * pi / 6 * radius(S2) / 20 + k * .37, S2 / 20], -1).reshape(-1, 2), 'bronze', 0, .42)
        s = np.linspace(9, LONG - 4.2, 40); C = shell(1 + 0 * s, s, k) - outward(.999 + 0 * s, s, k) * (thick + .25); rod(p, C, np.tile([.95, .55], (40, 1)), 12, rub=.25, dark=.45, up=(-np.sin((k - 1) * pi / 3), np.cos((k - 1) * pi / 3), 0), sq=3.5)
        s = np.linspace(9, 27, 14); C = shell(0 * s, s, k) - outward(0 * s, s, k) * (thick + .15); g = (k - 1.5) * pi / 3; rod(p, C, np.tile([.7, .45], (14, 1)), 10, rub=.2, dark=.5, up=(-np.sin(g), np.cos(g), 0), sq=3.5)          # short ribs between, up to the ring
    f = np.linspace(-1, 1, 21)[:-1]; C = np.concatenate([shell(f, 27 + 0 * f, k) - outward(f, 27 + 0 * f, k) * (thick + .35) for k in range(6)]); rod(p, C, np.tile([.95, .7], (len(C), 1)), 12, closed=True, rub=.3, dark=.4, sq=3.)
    z = at(207) - PIV['canopy']; turn(p, [(0, z + 1.4), (2.5, z + 1.4), (2.95, z + 1.0), (3.0, z + .45), (3.5, z - .1), (4.9, z - .6), (6.1, z - 1.0), (6.45, z - 1.5), (6.25, z - 2.1), (5.4, z - 2.6), (0, z - 2.7)], 56, rub=.45, dark=.12); ring(p, (0, 0, -1.72), 2.28, .55, 0, rub=.65, dark=.08)
    y = z - drop(9) - thick; turn(p, [(0, y + .75), (8.0, y + .75), (8.6, y + .2), (8.2, y - .5), (6.6, y - .7), (6.3, y - .2), (4.4, y - .2), (4.0, y - .9), (2.6, y - 1.3), (0, y - 1.4)], 56, rub=.3, dark=.4); ring(p, (0, 0, PIV['rod'] - PIV['canopy'] + 1.0), 1.7, .45, 1, rub=.4, dark=.3); parts['hub'] = y - 1.4
    for k in range(6): g = (k - 1) * pi / 3; q = np.array([np.cos(g), np.sin(g), 0]); eye(p, shell(np.array(1.), np.array(LONG - 2.6), k), q)
def eye(p, c, q):
    """the hole at the end of a rib: a dark lens with a bright edge on both sides, and the big link that goes through it"""
    o = outward(np.array(.999), np.array(LONG - 2.6), 1); o = np.array([q[0] * np.hypot(o[0], o[1]), q[1] * np.hypot(o[0], o[1]), o[2]]); u = np.cross([0, 0, 1.], o); u /= np.linalg.norm(u); w = np.cross(o, u); a = np.linspace(0, 2 * pi, 25)
    for h0, s in ((.98, 1), (-1.32, -1)):
        d = c + o * h0; rr = [(1.02, -.12, .7, .05), (.92, .14, .8, 0), (.74, .10, .5, .3), (.66, -.02, 0, 1), (0, -.10, 0, 1)]; P = np.stack([d + r * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w) + o * s * y for r, y, *_ in rr]); add(p, P.reshape(-1, 3), grid(5, 25, flip=s < 0), P.reshape(-1, 3)[:, :2] / 20, 'bronze', np.repeat([x[2] for x in rr], 25), np.repeat([x[3] for x in rr], 25))


def bell():
    p = 'chime_bell'; y = lambda v: at(v) - PIV['bell']; a = np.linspace(0, 2 * pi, 33)[:-1]; rod(p, np.stack([1.75 * np.cos(a) - .95, 0 * a, 2.15 * np.sin(a) + .30], 1), .36, 10, closed=True, up=(0, 1., 0), rub=.55, dark=.1)          # the link through the canopy's rim (x points outwards)
    chain(p, -1.5, y(499.5), 1.72, .82, .27, 1); ring(p, (0, 0, y(504.6)), 1.35, .42, 1, 28, 10, rub=.5, dark=.25); w = np.array([(0, 510.2), (8, 510.4), (17, 512), (24.5, 516), (30, 523), (33.4, 533), (34.9, 546), (36, 560), (38, 572), (41, 581), (43.4, 586), (44, 587.6)], float); o = line(w, 9); o[:, 0] = np.maximum(o[:, 0], 0); t = np.gradient(o, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; i = o + np.stack([-t[:, 1], t[:, 0]], 1) * np.linspace(2.4, 3.2, len(o))[:, None]; i = i[i[:, 0] > 0]; i = i[i[:, 1] < 586.4]
    prof = np.r_[o, [(44.1, 589.2), (43.2, 590.3), (41.4, 590.0), (40.6, 588.2)], i[::-1], [(0, i[0, 1])]]; prof = np.c_[prof[:, 0] * CM, at(prof[:, 1]) - PIV['bell']]; m = len(o) + 4; n = len(prof); s = np.linspace(0, 1, len(o)); q = np.r_[.10 + .55 * np.exp(-((s - .28) / .12) ** 2) + .8 * np.clip((s - .93) / .07, 0, 1), 1, 1, .7, .4, np.zeros(n - m)]; d = np.r_[.75 * np.exp(-s / .10) + .10 * (s > .8) * (1 - np.clip((s - .9) / .05, 0, 1)), 0, 0, .3, .6, np.full(n - m, .85)]; turn(p, prof, 72, rub=lambda r, z: q, dark=lambda r, z: d)
    turn(p, [(0, y(507.4)), (1.5, y(507.6)), (1.9, y(509)), (2.6, y(510.6)), (2.6, y(511.6))], 28, rub=.2, dark=.5); ring(p, (0, 0, PIV['ball'] - PIV['bell'] + .55), .85, .26, 0, 20, 8, dark=.8); rod(p, [(0, 0, y(513)), (0, 0, y(522)), (0, 0, PIV['ball'] - PIV['bell'] + 1.3)], .3, 8, dark=.8)
def ball():
    p = 'chime_ball'; e = -(671 - 530) * CM; R = 3.72; chain(p, .1, e + R + 1.35, 1.32, .58, .185, 1, k=7, n=16); ring(p, (0, 0, e + R + .62), .80, .27, 0, 22, 9, rub=.5, dark=.15); t = np.linspace(0, pi, 13); turn(p, [(0, -10.2), (1.0, -10.3), (1.3, -10.9), (4.6, -11.2), (5.4, -11.6), (5.4, -12.1), (4.6, -12.5), (1.3, -12.8), (0, -12.9)], 36, rub=.45, dark=.3)          # the round tongue in the bell's mouth: 4.2 cm of room
    n, m = 96, 64; th, ph = np.linspace(0, 2 * pi, n + 1), np.linspace(0, pi, m); A, B = np.meshgrid(th, ph); D = np.stack([np.sin(B) * np.cos(A), np.sin(B) * np.sin(A), np.cos(B)], -1); w = np.where(D[..., 2] < .10, 1., 0); slot = np.clip(1 - np.abs(D[..., 0]) * R / .34, 0, 1) * w; hole = np.maximum(np.clip(1.35 - np.hypot(D[..., 0], D[..., 2] - .10) * R / .62, 0, 1), np.clip(1.35 - np.hypot(D[..., 0], D[..., 1]) * R / .55, 0, 1) * (D[..., 2] < 0)); cut = np.clip(np.maximum(slot, hole) * 2.2, 0, 1); band = np.exp(-((D[..., 2] - .22) * R / .16) ** 2); r = R - .62 * cut + .10 * band; add(p, (D * r[..., None] + [0, 0, e]).reshape(-1, 3), grid(m, n + 1), np.stack([A / (2 * pi) * 1., B / pi * .6], -1).reshape(-1, 2), 'bronze', (.25 + .5 * band).ravel() * (1 - cut.ravel()), np.maximum(cut, .5 * np.exp(-(B / .35) ** 2)).ravel())
def shaft():
    p = 'chime_rod'; y = lambda v: at(v) - PIV['rod']; ring(p, (0, 0, -1.55), 1.9, .40, 0, 30, 10, rub=.5, dark=.2); link(p, y(249), 1.8, .85, .3, 1, 9, 22, rub=.4, dark=.25); E = np.linspace(256, 470, 13)
    turn(p, [(0, y(254.5)), (.9, y(254.7)), (1.1, y(256.2))], 24, dark=.3)
    for a, b in zip(E[:-1], E[1:]): turn(p, [(1.0, y(a)), (1.62, y(a + .3)), (1.86, y(a + 1.3)), (1.90, y(a + 3)), (1.90, y(b - 3)), (1.86, y(b - 1.7)), (1.62, y(b - .7)), (1.0, y(b - .4))], 32, rub=.22, dark=lambda r, z: np.clip((1.75 - r) * 1.6, .05, .9))
    turn(p, [(1.2, y(469.4)), (.8, y(471)), (0, y(471.2))], 20, dark=.4); ring(p, (0, 0, y(473) + .35), .95, .32, 0, 22, 9, rub=.4, dark=.2)
def tablet():
    p = 'chime_tablet'; y = lambda v: at(v) - PIV['tablet']; mid = y(651); chain(p, -.2, y(590), 2.0, 1.0, .33, 1); slab(p, Z['plaque_out'], None, Z['plaque'], -14., 16.4, 28., 1.5, 'plaque', lambda v: mid - v, px=64.)
    for s in (1, -1): ring(p, (0, 0, mid + s * (13.5 + 1.0)), 1.45, .52, 0, 30, 10, rub=.65, dark=.1)


def tassel(cords=400):
    p = 'chime_tassel'; y = lambda v: at(v) - PIV['tassel']; rng = np.random.default_rng(4); W = lambda v: np.interp(v, [798, 810, 830, 850, 900, 1000, 1085], np.array([13.6, 15, 18.6, 21.8, 28.6, 39.5, 46.5]) * CM); go = lambda z: np.clip((y(790) - z) / (y(790) - y(1085)), 0, 1) ** 1.6
    def silk(C, r, k=5, br=.5, ph=0., cap=True, closed=False): v, f, uv, _ = sweep(np.asarray(C, float), r, k=k, up=(.3, .93, .2), uvs=1., closed=closed); n = (k + 1); u = np.tile(np.linspace(0, 1, n), len(C)); uv = np.c_[np.r_[u, np.zeros(len(v) - len(u))], uv[:, 1]]; add(p, v, f, uv, 'silk', br, go(v[:, 2]), ph)
    silk(line([(0, 0, y(738)), (-1.3, -.1, y(728)), (-1.25, 0, y(718)), (0, 0, y(712.4)), (1.25, 0, y(718)), (1.3, .1, y(728))], 7, closed=True), .42, 8, .6, closed=True)
    for v0, r in ((734.5, 1.55), (739, 1.8)): turn(p, [(0, y(v0 - 4)), (r * .7, y(v0 - 3)), (r, y(v0)), (r * .7, y(v0 + 3)), (0, y(v0 + 4))], 24, 'silk', .55, 0, 1., fine=4)
    turn(p, [(0, y(739.6)), (1.9, y(740)), (3.2, y(743)), (3.85, y(749)), (3.95, y(756)), (3.7, y(763)), (3.35, y(768))], 144, 'silk', .5, 0, 1., wave=lambda a, z: .13 * np.abs(np.sin(24 * a)) - .1, fine=5)
    z = np.linspace(767, 800, 150); turn(p, np.c_[3.45 + .14 * np.abs(np.sin((z - 767) / 33 * 21 * pi)) + .12 * np.sin((z - 767) / 33 * pi), y(z)], 48, 'silk', .75, 0, 1.)
    q = np.linspace(797, 1058, 40); turn(p, np.r_[np.c_[W(q) * .86, y(q)], [[0, y(1054)]]], 150, 'silk', np.array(.30), 0, 1., wave=lambda a, z: np.where(z > y(1079), .22 * np.abs(np.sin(37.5 * a + .6 * np.sin(z / 9))) - .1, 0)); parts[p][-1] = (*parts[p][-1][:5], go(parts[p][-1][0][:, 2]), parts[p][-1][6] * 0 + .5, None)
    for i in range(cords):                                                                      # the threads: three layers, each with a little life of its own
        lay = 0 if i < cords * .52 else 1 if i < cords * .86 else 2; rho = (1., .92, .70)[lay] * (1 + rng.normal() * .035); a = rng.random() * 2 * pi if lay else i / (cords * .52) * 2 * pi + rng.normal() * .02; end = 1086 - min(rng.exponential(2.2), 9) + lay * .5; v = np.r_[797, 803, np.linspace(812, end, 13)]; t = (v - 797) / 288; w = W(v) * rho; wob = np.cumsum(rng.normal(size=(15, 2)), 0) * .13 * t[:, None]; g = a + rng.normal() * .10 * t + .04 * np.sin(t * 6 + rng.random() * 6); r = .235 * (1 - .10 * t); r[-1] *= .7; silk(np.c_[w * np.cos(g) + wob[:, 0], w * np.sin(g) + wob[:, 1], y(v)], r, 4, .5 + rng.normal() * .08, rng.random())
    for i in range(230):                                                                       # the ends of the inner threads, seen when it swings up
        rho = .84 * np.sqrt((i + .5) / 230); a = i * 2.39996 + rng.normal() * .1; v = np.array([1040, 1056, 1070, 1084 - min(rng.exponential(2.5), 9)]); w = W(v) * rho; silk(np.c_[w * np.cos(a), w * np.sin(a), y(v)], np.array([.50, .52, .50, .34]), 5, .42 + rng.normal() * .10, rng.random())
    d = -W(905) - .75; u = np.array([.7071, .7071]); q = np.array([-.7071, .7071]); g = 1.42; mid = y(896); pt = lambda s, t, h: np.stack([s * u[0] + t * q[0], d - h + 0 * s, mid + s * u[1] + t * q[1]], -1); row = np.arange(4) - 1.5                                   # the endless knot in front
    for turned in (0, 1):
        L, H_ = [], []
        for i, r_ in enumerate(row): s = np.linspace(-1.5, 1.5, 19) * (1 if i % 2 == 0 else -1); L.append(np.stack([s, 0 * s + r_], 1)); H_.append(np.cos(pi * (s + 1.5)) * (1 if (i + turned) % 2 == 0 else -1) * (1 if i % 2 == 0 else 1)); e = L[-1][-1]; k = np.linspace(-pi / 2, pi / 2, 9)[1:-1]; sg = 1 if i % 2 == 0 else -1; L.append(np.stack([e[0] + sg * .62 * np.cos(k), r_ + .5 + .5 * np.sin(k)], 1) if i < 3 else np.zeros((0, 2))); H_.append(np.zeros(len(L[-1])))
        P = np.concatenate(L) * g; h = np.concatenate(H_) * .30; silk(pt(P[:, 0], P[:, 1], h) if not turned else pt(P[:, 1], P[:, 0], h), .40, 7, .8, .5)
    for a, l, b in ((0, 4.6, 1.5), (pi, 4.6, 1.5), (-pi / 2, 3.3, 1.2), (pi / 2, 3.0, .9), (.62, 3.0, 1.0), (pi - .62, 3.0, 1.0), (-.62, 3.0, 1.0), (pi + .62, 3.0, 1.0)):
        k = np.linspace(0, 2 * pi, 25)[:-1]; s = 1.75 * g * (1 if abs(np.sin(a)) in (0., 1.) or abs(np.sin(a)) < 1e-9 else .78) + l * (.5 - .5 * np.cos(k)); t = b * np.sin(k) * (.55 + .45 * (.5 - .5 * np.cos(k))); silk(np.stack([s * np.cos(a) - t * np.sin(a), d - .12 * np.sin(k) + 0 * s, mid + s * np.sin(a) + t * np.cos(a)], 1), .38, 7, .8, .5, closed=True)
    silk(line([(0, d + 2.6, y(802)), (.12, d + 1.7, y(835)), (-.1, d + .5, y(866)), (0, d, y(881))], 8), .33, 7, .75, .5); c = y(935); k = np.linspace(0, pi, 15); turn(p, np.c_[1.62 * np.sin(k), c + 1.5 * np.cos(k)], 28, 'bronze', .8, 0, place=(0, d, 0)); parts[p][-1] = (*parts[p][-1][:5], go(parts[p][-1][0][:, 2]) * 0 + go(c), parts[p][-1][6], None)
    for s in (-1, 1): silk(line([(0, d, y(914)), (s * .25, d - .05, y(935)), (s * .55, d + .1, y(960)), (s * .9, d - .35, y(1010))], 8), .30, 6, .7, .5)


SLOTS = ('panel', 'plate', 'plaque', 'bronze', 'silk')
def material(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']; tex = {}
    for k in ('colour', 'orm', 'normal'):
        q = tex[k] = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(T / f'{name}_{k}.png'), check_existing=True)
        if k != 'colour': q.image.colorspace_settings.name = 'Non-Color'
    s = n.new('ShaderNodeSeparateColor'); l.new(tex['orm'].outputs[0], s.inputs[0]); w = n.new('ShaderNodeNormalMap'); l.new(tex['normal'].outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal']); vc = n.new('ShaderNodeVertexColor'); vc.layer_name = 'wear'; c = n.new('ShaderNodeSeparateColor'); l.new(vc.outputs[0], c.inputs[0])
    def mixed(a, col, f, mode='MIX'): x = n.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode; l.new(a, x.inputs[6]); x.inputs[7].default_value = (*col, 1); l.new(f, x.inputs[0]) if not isinstance(f, float) else setattr(x.inputs[0], 'default_value', f); return x.outputs[2]
    col = tex['colour'].outputs[0]
    if name == 'bronze': half = n.new('ShaderNodeMath'); half.operation = 'MULTIPLY'; half.inputs[1].default_value = .5; l.new(c.outputs[0], half.inputs[0]); col = mixed(col, (.72, .55, .30), half.outputs[0]); col = mixed(col, (.20, .20, .17), c.outputs[1], 'MULTIPLY')
    if name == 'silk': k = n.new('ShaderNodeHueSaturation'); a = n.new('ShaderNodeMath'); a.operation = 'MULTIPLY_ADD'; a.inputs[1].default_value = 1.; a.inputs[2].default_value = .5; l.new(c.outputs[0], a.inputs[0]); l.new(a.outputs[0], k.inputs['Value']); l.new(col, k.inputs['Color']); col = k.outputs[0]; b.inputs['Sheen Weight'].default_value = .12
    l.new(col, b.inputs['Base Color']); l.new(s.outputs[1], b.inputs['Roughness']); l.new(s.outputs[2], b.inputs['Metallic']); return m
def objects():
    R = {}
    for name, L in parts.items():
        if not name.startswith('chime_'): continue
        V, F, U, C, N, M, k = [], [], [], [], [], [], 0; used = [s for s in SLOTS if any(q[3] == s for q in L)]
        for v, f, uv, mat, r, g, b, n in L: V.append(v); F += [tuple(i + k for i in q) for q in f]; U.append(uv); C.append(np.c_[r, g, b, np.ones(len(v))]); N.append(np.full((len(v), 3), np.nan) if n is None else n); M += [used.index(mat)] * len(f); k += len(v)
        V, U, C, N = map(np.concatenate, (V, U, C, N)); m = bpy.data.meshes.new(name); m.from_pydata((V / 100).tolist(), [], F); [m.materials.append(material(s)) for s in used]; m.polygons.foreach_set('material_index', M); m.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); lv = np.empty(len(m.loops), int); m.loops.foreach_get('vertex_index', lv); m.uv_layers.new(name='uv').data.foreach_set('uv', U[lv].astype('f4').ravel()); m.color_attributes.new('wear', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.clip(C, 0, 1).astype('f4').ravel()); m.update(); own = np.empty(len(V) * 3, 'f4'); m.vertices.foreach_get('normal', own); own = own.reshape(-1, 3); bad = np.isnan(N[:, 0]); N[bad] = own[bad]; m.normals_split_custom_set_from_vertices(N.tolist()); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); R[name] = o; print(name, len(V), 'points', sum(len(f) - 2 for f in F), 'triangles; z', V[:, 2].min().round(1), V[:, 2].max().round(1))
    return R
def layout():
    """who hangs where: (name, mesh, hangs from, place there, turned by degrees)"""
    L = [('hang', 'chime_hang', None, (0, 0, 0), 0), ('canopy', 'chime_canopy', 'hang', (0, 0, PIV['canopy']), 0)]; L += [(f'bell{k}', 'chime_bell', 'canopy', (ARM * np.cos(k * pi / 3), ARM * np.sin(k * pi / 3), PIV['bell'] - PIV['canopy']), 60 * k) for k in range(6)]; L += [(f'ball{k}', 'chime_ball', f'bell{k}', (0, 0, PIV['ball'] - PIV['bell']), 0) for k in range(6)]; return L + [('rod', 'chime_rod', 'canopy', (0, 0, PIV['rod'] - PIV['canopy']), 0), ('tablet', 'chime_tablet', 'rod', (0, 0, PIV['tablet'] - PIV['rod']), 0), ('tassel', 'chime_tassel', 'tablet', (0, 0, PIV['tassel'] - PIV['tablet']), 0)]


def pictures(R, shots, px, samples):
    sc = bpy.context.scene; made = {}
    for name, mesh, up, p, deg in layout(): o = bpy.data.objects.new(name, R[mesh].data); sc.collection.objects.link(o); o.location = np.array(p) / 100; o.rotation_euler[2] = np.radians(deg); o.parent = made.get(up); made[name] = o
    [setattr(o, 'hide_render', True) for o in R.values()]; sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links; bg = n['Background']; g, r, c = n.new('ShaderNodeTexGradient'), n.new('ShaderNodeValToRGB'), n.new('ShaderNodeTexCoord'); sep, add_ = n.new('ShaderNodeSeparateXYZ'), n.new('ShaderNodeMath'); l.new(c.outputs['Generated'], sep.inputs[0]); add_.operation = 'MULTIPLY_ADD'; add_.inputs[1].default_value = .5; add_.inputs[2].default_value = .5; l.new(sep.outputs[2], add_.inputs[0]); l.new(add_.outputs[0], r.inputs[0]); r.color_ramp.elements[0].color = (.16, .15, .14, 1); r.color_ramp.elements[1].color = (.85, .9, 1., 1); l.new(r.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .55
    from mathutils import Vector
    def lamp(p, to, e, s): d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.size = s; o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.location = p; o.rotation_euler = (Vector(to) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    lamp((-2.6, -3.2, 1.2), (0, 0, -1), 190, 1.4); lamp((3.2, -1.6, -.2), (0, 0, -1.2), 70, 1.0); lamp((1.2, 3.0, .8), (0, 0, -.9), 160, 1.2)
    V = dict(front=((0, -8, -1.15), (0, 0, -1.33), 20.5, .72), near=((-.9, -2.6, -.25), (-.02, 0, -.83), 27., 1.2), below=((.35, -2.1, -2.9), (0, 0, -1.05), 34., .9), bell=((-.75, -1.7, -1.35), (-.25, -.42, -1.33), 16., 1.), tablet=((.25, -1.7, -1.55), (0, 0, -1.62), 14., .8), tassel=((.35, -2.3, -2.0), (0, 0, -2.25), 24., .8), top=((-.5, -1.6, .15), (0, 0, -.33), 26., .8))
    cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    for s in shots: p, to, fov, asp = V[s]; co.location = p; co.rotation_euler = (Vector(to) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.sensor_fit = 'VERTICAL'; cam.angle_y = np.radians(fov); sc.render.resolution_y = px; sc.render.resolution_x = int(px * asp); sc.render.filepath = str(O / f'picture_{s}.png'); bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; opt = lambda k, d: A[A.index(k) + 1] if k in A else d; bpy.ops.wm.read_factory_settings(use_empty=True); [f() for f in (hang, canopy, bell, ball, shaft, tablet, tassel)]; R = objects(); bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in R.values()]
    bpy.ops.export_scene.fbx(filepath=str(O / 'chime.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='OFF', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False); (O / 'chime.json').write_text(json.dumps([dict(name=a, mesh=b, on=c, at=[round(float(x), 3) for x in d], turn=e) for a, b, c, d, e in layout()], indent=0)); s = opt('--shots', ''); s and pictures(R, s.split(','), int(opt('--px', 1000)), int(opt('--samples', 40)))
