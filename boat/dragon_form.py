"""dragon_form.py: the shape of the dragon's head, neck and tail after the owner's sheets references/boat/dragon-gold-*.jpg (27 Dec) -> boat/out/dragon_mesh.npz (dragon.py paints and photographs it)
Every scale, spike, flame and tooth is its own carved piece; skull and jaw are one rounded solid. Axes as in spec.json: x bow, y up, z starboard, cm.
Per point: colour (linear), gold leaf 0..1, wear 0..1, uv (1 m to a tile). Run: ~/.local/opt/hunyuan3d/env/bin/python boat/dragon_form.py          (about 1 minute)"""
import json, sys
import numpy as np
from pathlib import Path
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import gaussian_filter, map_coordinates
from skimage.measure import marching_cubes
H = Path(__file__).resolve().parent; S = json.loads((H / 'spec.json').read_text()); R = np.random.default_rng(12)
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
hx = lambda h: lin(np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]))
C = {k: hx(v) for k, v in dict(green0='#0c3f36', green1='#1b7362', green2='#3aa088', blue0='#122f63', blue1='#2459a6', blue2='#6fa9dc', white='#e2d8c0', cream='#dcc490', red0='#6d0f0d', red1='#b01d15', red2='#d5432a', orange='#dd6416', yellow='#eeb020', pink='#cf6a68', gum='#8f2a2c', black='#14100e', black2='#2c2522', gold='#d9a441', bole='#4a1c0c', teal0='#06363d', teal1='#095662', teal2='#197684', leaf0='#0f5226', leaf1='#176c2a', leaf2='#3c8a2b', amber='#d4600a', amber2='#ea8c18', scar='#c3121a', scar0='#6e0a10', mint='#79bd95', ink='#0b100f', ink2='#26302c', bone='#efe8d6', glaze0='#123f7c', glaze1='#1f6cb8', glaze2='#2f7fc8').items()}
mix = lambda a, b, t: a + (b - a) * np.clip(np.asarray(t, float), 0, 1)[..., None]; unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9); smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
parts = {}


def add(group, v, f, uv, col, gild=0., wear=0., out=None):
    """a piece; its faces are turned outwards: an open one along `out`, a closed one by its volume"""
    n = len(v); f = np.asarray(f, int); q = v - v.mean(0); vol = (np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]) * np.broadcast_to(out, v.shape)[f[:, 0]]).sum() if out is not None else sum((q[f[:, 0]] * np.cross(q[f[:, i]], q[f[:, i + 1]])).sum() for i in range(1, f.shape[1] - 1)); f = f if vol > 0 else f[:, ::-1]; parts.setdefault(group, []).append((np.asarray(v, float), f, np.asarray(uv, float), np.broadcast_to(np.asarray(col, float), (n, 3)), np.broadcast_to(np.asarray(gild, float), n), np.broadcast_to(np.asarray(wear, float), n)))


def both(group, fn):
    """the same piece on both sides of the boat"""
    for s in (1, -1): fn(s)


def tube(group, P, up, wide, thick, k=12, sq=2., col=None, gild=0., wear=.0, cap=True, cuts=(), carve=None):
    """a carved bar along P (n, 3): half width `wide` across `up`, half thickness `thick` along `up`; col(t, a) or a colour, t 0..1 along, a angle round it (0 = the edge, 90 degrees = the face). `cuts`: t where the colour changes sharply (doubled rings)"""
    P = np.asarray(P, float); n = len(P); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = l / l[-1]
    if len(cuts):
        q = np.sort(np.r_[t, [c - 1e-4 for c in cuts], [c + 1e-4 for c in cuts]]); keep = np.r_[True, np.diff(q) > 5e-5]; q = q[keep]; wide, thick = (np.interp(q, t, np.broadcast_to(np.asarray(w, float), n)) for w in (wide, thick)); up = np.asarray(up, float); up = np.stack([np.interp(q, t, up[:, i]) for i in range(3)], 1) if up.ndim == 2 else up; P = np.stack([np.interp(q, t, P[:, i]) for i in range(3)], 1); t, n = q, len(q); l = t * l[-1]
    T = unit(np.gradient(P, l + np.arange(n) * 1e-9, axis=0)); up = np.broadcast_to(np.asarray(up, float), P.shape); s = unit(np.cross(up, T)); u = np.cross(T, s); wide, thick = (np.broadcast_to(np.asarray(w, float), n) for w in (wide, thick))
    a = np.linspace(0, 2 * np.pi, k, endpoint=False); c, d = np.cos(a), np.sin(a); q = (np.abs(c) ** sq + np.abs(d) ** sq) ** (-1 / sq); V = P[:, None] + s[:, None] * (q * c)[None, :, None] * wide[:, None, None] + u[:, None] * ((q * d)[None] * (carve(t[:, None], a[None]) if carve else 1) * thick[:, None])[..., None]
    i = np.arange(n * k).reshape(n, k); j = np.roll(i, -1, 1); F = np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4); uv = np.stack(np.broadcast_arrays((np.abs(((a / np.pi + 1) % 2) - 1) * (wide.mean() + thick.mean()) / 100 * 1.2)[None], l[:, None] / 100), -1).reshape(-1, 2) + R.random(2) * 7; tt, aa = np.broadcast_arrays(t[:, None], a[None]); val = lambda x: x(tt.ravel(), aa.ravel()) if callable(x) else x; v = V.reshape(-1, 3); co, gi, we = (val(x) for x in (col, gild, wear)); m = n * k; co = np.broadcast_to(co, (m, 3)); gi = np.broadcast_to(gi, m); we = np.broadcast_to(we, m)
    if cap: v = np.r_[v, P[:1], P[-1:]]; uv = np.r_[uv, uv[:1], uv[-1:]]; co = np.r_[co, co[:1], co[-1:]]; gi = np.r_[gi, gi[:1], gi[-1:]]; we = np.r_[we, we[:1], we[-1:]]; F = np.r_[F, np.c_[np.full(k, m), i[0], j[0], np.full(k, m)], np.c_[np.full(k, m + 1), j[-1], i[-1], np.full(k, m + 1)]]
    add(group, v, F, uv, co, gi, we); return P


def curl(p, d, side, L, turn, n=26):
    """a line from p in direction d, bending in the plane of d and side; turn(t) is the angle in degrees"""
    d, side = unit(np.asarray(d, float)), np.asarray(side, float); side = unit(side - d * (side @ d)); t = np.linspace(0, 1, n); a = np.radians(turn(t)); D = d * np.cos(a)[:, None] + side * np.sin(a)[:, None]; return np.asarray(p, float) + np.r_[[[0, 0, 0]], np.cumsum((D[1:] + D[:-1]) / 2, 0)] * L / (n - 1)


def flame(group, p, d, side, L, W, wave=38, phase=0., k=10, tones=('red0', 'red1', 'orange', 'yellow'), cuts=(.50, .80), hook=55, flat=.55, n=30):
    """a flame of the mane: S-shaped, red, then orange, then a yellow hooked tip, as on the roof"""
    f = lambda t: wave * np.sin(2 * np.pi * (t * 1.05 + phase)) - wave * np.sin(2 * np.pi * phase) + hook * smooth(.72, 1, t); P = curl(p, d, side, L, f, n); t = np.linspace(0, 1, n); w = W * (.82 + .25 * np.sin(np.pi * np.clip(t * 1.6, 0, 1))) * (1 - .45 * t) * np.sqrt(1 - t ** 7 + 1e-4); nrm = np.cross(unit(np.asarray(d, float)), np.asarray(side, float)); a, b, c, e = (C[x] for x in tones)
    def col(t, g): x = mix(a, b, t / max(cuts[0], .01) * 1.3 + .1); x = np.where((t > cuts[0])[:, None], mix(b, c, .55 + 1.5 * (t - cuts[0])), x); x = np.where((t > cuts[1])[:, None], e, x); return x * (1 - .28 * np.abs(np.cos(g)) ** 3)[:, None]
    ring = lambda t, g: np.max([np.exp(-((t - c) * L / .32) ** 2) for c in cuts], 0) > .5
    return tube(group, P, nrm, w, w * flat, k, 1.45, col, lambda t, g: ring(t, g) * 1., lambda t, g: .25 + .5 * np.abs(np.cos(g)) ** 4 + .3 * (t > .9), cuts=[q for c in cuts for q in (c - .45 / L, c + .45 / L)])


def blade(group, p, d, side, L, W, bend=40, tones=('blue0', 'blue1', 'blue2'), flat=.20, k=8, n=12, edge=.35, gilt=0.):
    """a curved pointed spike with a ridge down the middle and lighter edges"""
    P = curl(p, d, side, L, lambda t: bend * t ** 1.2, n); t = np.linspace(0, 1, n); w = W * np.sqrt(np.clip(np.sin(np.pi * (.22 + .78 * t) ** .9), 0, 1)) * (1 - .35 * t) + .02; nrm = np.cross(unit(np.asarray(d, float)), np.asarray(side, float)); a, b, c = (C[x] for x in tones); return tube(group, P, nrm, w, W * flat * (1 - .8 * t) + .05, k, 1.15, lambda t, g: mix(mix(a, b, t * 1.7), c, edge * np.abs(np.cos(g)) ** 2 + .75 * smooth(.45, 1, t)), gilt, lambda t, g: .2 + .5 * t)


class Skin:
    """a closed skin round a line in the middle plane: s 0..1 along it, angle 0 = back, 180 degrees = belly, + = starboard. rho gives the radius along each ray; fan (degrees) tips the rays forward, to close the front of the head"""
    def __init__(k, line, rho, ns=220, na=180, fan=None):
        k.ns, k.na = ns, na; k.s = np.linspace(0, 1, ns); k.C = np.c_[line(k.s), 0 * k.s]; d = np.gradient(k.C, k.s, axis=0); k.L = np.linalg.norm(d, axis=1).mean(); k.T = unit(d); k.D = np.c_[-k.T[:, 1], k.T[:, 0], 0 * k.s]; k.a = np.linspace(-np.pi, np.pi, na + 1); f = np.radians(fan(k.s) if fan else 0 * k.s)[:, None, None]
        k.ray = (k.D[:, None] * np.cos(k.a)[None, :, None] + np.array([0, 0, 1.]) * np.sin(k.a)[None, :, None]) * np.cos(f) + k.T[:, None] * np.sin(f); k.rho = rho(k); k.P = k.C[:, None] + k.ray * k.rho[..., None]
    def at(k, s, a):
        s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float)); i = np.clip(s, 0, 1) * (k.ns - 1); j = ((a + np.pi) % (2 * np.pi)) / (2 * np.pi) * k.na; return np.stack([map_coordinates(k.P[..., q], [i, j], order=1) for q in range(3)], -1), map_coordinates(k.rho, [i, j], order=1)
    def frame(k, s, a, e=.012):
        """point, outward direction, the way along (+s), across (+a), radius"""
        p, r = k.at(s, a); ds = unit(k.at(s + e, a)[0] - k.at(s - e, a)[0]); da = unit(k.at(s, a + .06)[0] - k.at(s, a - .06)[0]); n = unit(np.cross(da, ds)); m = unit(np.stack([0 * r, 0 * r, 0 * r], -1) + (p - np.stack([map_coordinates(k.C[:, q], [np.clip(s, 0, 1) * (k.ns - 1)], order=1) for q in range(3)], -1))); n = n * np.sign((n * m).sum(-1, keepdims=True) + 1e-9); return p, n, ds, da, r
    def mesh(k, group, col, a0=-np.pi, a1=np.pi, s0=0., s1=1., out=0., m=160, n=96, wear=.1):
        s, a = np.linspace(s0, s1, m), np.linspace(a0, a1, n); S_, A_ = np.meshgrid(s, a, indexing='ij'); p, nn, *_ , r = k.frame(S_, A_); v = p + nn * out; i = np.arange(m * n).reshape(m, n); add(group, v.reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), np.stack([A_ * r.mean() / 100, S_ * k.L / 100], -1).reshape(-1, 2), col if not callable(col) else col(S_.ravel(), A_.ravel(), v.reshape(-1, 3)), 0., wear)


RINGS = np.array([0, .34, .62, .80, .875, .885, .95, 1., 1.]); GOLDEN = np.array([0, 0, 0, 0, 0, 1, 1, 1, 0.]); K = 14


def scales(group, skin, s0, s1, N, keep, tall=1.0, blue=.13, rowgap=.62, plump=.24, size=None, tone='gold', centre=lambda s: s > .74):
    """overlapping scales, free round edge towards -s; every one bends with the skin. N round the skin (size follows the radius), or `size(s)` in cm, counted from the middle of each side"""
    th = np.linspace(0, 2 * np.pi, K, endpoint=False); s, row, n = s1, 0, 0; ring = np.repeat(RINGS, K); ang = np.tile(th, len(RINGS)); X, Y = ring * np.cos(ang), ring * np.sin(ang); X = np.where(X > 0, X * .9, X); last = np.repeat(np.arange(len(RINGS)) == len(RINGS) - 1, K); i = np.arange(len(ring)).reshape(len(RINGS), K); j = np.roll(i, -1, 1); F = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4); fine = np.linspace(0, np.pi, 361)
    while s > s0:
        if size is None: w0 = 2 * np.pi * float(np.median(skin.at(np.full(64, s), np.linspace(-np.pi, np.pi, 64))[1])) / N; a = ((np.arange(N) + .5 * (row % 2)) / N) * 2 * np.pi - np.pi
        else: w0 = size(s); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(skin.at(np.full(361, s), fine)[0], axis=0), axis=1))]; v = l[180] + np.arange(-60, 60) * w0 + .5 * w0 * (row % 2); a = np.interp(v[(v > .3 * w0) & (v < l[-1] - .3 * w0)], l, fine); a = np.r_[a, -a]; a = np.r_[a[(np.abs(a) < np.pi - .45 * w0 / max(float(np.median(skin.at(np.full(9, s), np.linspace(2.6, np.pi, 9))[1])), .5)) & (np.abs(a) > .45 * w0 / max(float(np.median(skin.at(np.full(9, s), np.linspace(0, .5, 9))[1])), .5))], np.pi, 0.] if centre(s) else a[np.abs(a) > .001]
        p, nn, ds, da, r = skin.frame(np.full(len(a), s), a); ok = keep(np.full(len(a), s), a, p); e = .004; gs = np.linalg.norm(skin.at(s + e, a)[0] - skin.at(s - e, a)[0], axis=-1) / (np.clip(s + e, 0, 1) - np.clip(s - e, 0, 1)); ga = np.linalg.norm(skin.at(np.full(len(a), s), a + .03)[0] - skin.at(np.full(len(a), s), a - .03)[0], axis=-1) / .06
        for q in np.nonzero(ok)[0]:
            w = min(2 * np.pi * r[q] / N, w0 * 1.5) if size is None else w0; half, long_ = w * .60 * R.uniform(.97, 1.03), w * .78; ta = X * long_; tb = Y * half; P, NN, *_ = skin.frame(s + (ta - .1 * w) / gs[q], a[q] + tb / max(ga[q], 3.) + R.normal(0, .004)); lift = plump * w * tall; h = lift * (1 - ring ** 2.2) * .85 + (-X) * .17 * w + .05 * w  - last * .22 * w + R.normal(0, .006 * w); v = P + NN * h[:, None]
            r1 = R.random(); rim = ring > .88
            if tone == 'gold': c = mix(C['bole'], C['gold'], .75 + .5 * r1 - .4 * ring); g = np.where(rim, 0., 1.); we = .05 + .30 * ring ** 8 * (X < .2) + .10 * r1
            else: c = mix(C['ink'], C['ink2'], .3 + .5 * r1 + .4 * smooth(.2, -.9, X)); c = mix(c, C['gold'] * .45, .5 * np.exp(-((ring - .90) / .05) ** 2) * (X < .1)); g = 0.; we = .08 + .25 * ring ** 8
            add(group, v, F, np.c_[tb, ta] / 100 + R.random(2) * 9, np.where(last[:, None], c * .3, np.where(rim[:, None], C['bole'] * .55, c)) if tone == 'gold' else np.where(last[:, None], c * .4, c), g, we, out=NN); n += 1
        s -= w0 * rowgap * (.72 if size is None and s < .11 else 1) / float(np.median(gs) if size is None or not centre(s) else np.percentile(gs[ok] if ok.any() else gs, 80)); row += 1; assert np.isfinite(s), 'a row of scales is empty'
    return n


def belly(group, skin, s0, s1, a0, tones=(('bole', 'gold'), ('bole', 'gold')), gap=8.5, fat=1.9):
    """broad gilded plates across the belly, each over the next, dark in the joints"""
    s, q = s1, 0
    while s > s0:
        r = float(skin.at([s], [np.pi])[1][0]); h = gap * (r / 22) ** .8; m, n = 9, 41; u = np.array([0, .12, .35, .6, .8, .90, .905, 1, 1.]); a = np.pi + np.linspace(-1, 1, n) * (np.pi - a0); bow = .55 * h * np.cos(np.linspace(-1, 1, n) * np.pi / 2); U, A_ = np.meshgrid(u, a, indexing='ij'); W = np.broadcast_to(np.linspace(-1, 1, n), U.shape); P, N_, *_ = skin.frame(s + (h * .25 - U * h * 1.22 + (bow - .3 * h)) / skin.L, A_); e = np.sqrt(np.clip(1 - np.abs(W) ** 8, 0, 1)); hh = (fat * (np.sin(np.pi * (.10 + .62 * U)) * .7 + .35 * U) * (r / 22) ** .6) * e - .4 * (1 - e); hh[-1] -= 1.1; hh[0] -= .8; v = P + N_ * hh[..., None]; i = np.arange(m * n).reshape(m, n); lo, hi = tones[q % 2]; col = mix(C[lo], C[hi], U.ravel()) * (.92 + .08 * np.cos(W.ravel() * 9))[:, None]
        add(group, v.reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), np.stack([A_ * r / 100, U * h / 100 + q], -1).reshape(-1, 2), col, ((U < .97) & (np.abs(W) < .985)).ravel() * 1., .06 + .30 * U.ravel() ** 6, out=N_.reshape(-1, 3)); s -= h / skin.L; q += 1


def trim(group, skin, s0, s1, a, W=1.7, T=1.0, col='red2', lobes=True, n=None):
    """the red band that parts the scales from belly and back, with small lobes over the scales and a gold line on each side"""
    n = n or int((s1 - s0) * skin.L / 1.2) + 4; s = np.linspace(s0, s1, n)
    for sg in (1, -1):
        p, nn, ds, da, r = skin.frame(s, np.full(n, a * sg)); tube(group, p + nn * .75, nn, W, T, 12, 2.6, lambda t, g: mix(C['red1'], C[col], .5 + .5 * np.sin(g)), lambda t, g: (np.abs(np.cos(g)) > .93) * 1., lambda t, g: .2 + .4 * np.abs(np.sin(g)) ** 6)
        if lobes:
            for q in np.arange(s0 + 6 / skin.L, s1 - 6 / skin.L, 11 / skin.L):
                p, nn, ds, da, r = (x[0] for x in skin.frame(np.array([q]), np.array([a * sg]))); L = 5.2; tube(group, curl(p + nn * 1.1, da * sg * np.sign(np.pi / 2 - a), -ds, L, lambda t: 75 * t, 9), nn, 1.5 * np.sqrt(np.linspace(1, .12, 9)), .85 * np.sqrt(np.linspace(1, .12, 9)), 8, 2, C['red2'], 0., .3)


def ramp(stops):
    """colour along a flame from [(t, name)...]"""
    q = [t for t, _ in stops]; c = np.array([C[n] for _, n in stops]); return lambda t: np.stack([np.interp(t, q, c[:, i]) for i in range(3)], -1)


def groove(t, a, n=3):
    """n carved lines along a leaf, 0 .. 1 deep; they run out at both ends"""
    return (.5 + .5 * np.cos(np.pi * (n * np.cos(a) + (0 if n % 2 else 1)))) * smooth(0, .10, t) * (1 - smooth(.70, .97, t))


def spike(group, p, d, side, L, W, bend, stops, flat=.34, k=8, n=13, sq=1.25, root=.55, wear=.12, belly_=.35):
    """a carved, slightly bent flame: broad below, pointed above, a ridge down its face"""
    P = curl(p, d, side, L, lambda t: bend * t ** 1.15, n); return ribbon(group, P, np.cross(unit(np.asarray(d, float)), np.asarray(side, float)), W, stops, flat, k, sq, root, wear, belly_)


def ribbon(group, P, nrm, W, stops, flat=.34, k=8, sq=1.25, root=.55, wear=.12, belly_=.35):
    t = np.linspace(0, 1, len(P)); w = W * (root + (1 - root) * smooth(0, belly_, t)) * (1 - smooth(belly_, 1.02, t) ** 1.0 * .55) * np.sqrt(np.clip(1 - t ** 2.6, 0, 1)) + .04; f = ramp(stops)
    cut = (lambda t, g: groove(t, g)) if k >= 16 else (lambda t, g: 0 * t)
    return tube(group, P, nrm, w, w * flat + .05, k, sq, lambda t, g: f(t) * ((1 - .30 * np.abs(np.cos(g)) ** 6) * (1 - .42 * cut(t, g)))[:, None], 0., lambda t, g: wear + .30 * smooth(.80, 1, t) + .30 * np.abs(np.cos(g)) ** 10, carve=(lambda t, g: 1 - .48 * groove(t, g)) if k >= 16 else None)


def tentacle(group, pts, nrm, W, seg=7., tones=('teal0', 'teal1', 'teal2', 'leaf1', 'leaf2'), turn=.42, flat=.42, back=True, sm=1.):
    """a row of glazed, pillow-shaped tiles that ends in a hooked point: teal near the body, then green. `turn`: where teal becomes green; the back stays white plaster"""
    q = np.asarray(pts, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; L = u[-1] * 1.02; n = max(int(round(L / seg)), 3); m = n * 8 + 1; P = CubicSpline(u / u[-1], q)(np.linspace(0, 1, m)); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; P = np.stack([np.interp(np.linspace(0, l[-1], m), l, P[:, i]) for i in range(3)], 1); t = np.linspace(0, 1, m); h = np.abs(np.sin(np.pi * t * n)) ** .45; h = np.where(t > 1 - .5 / n, 1, h)
    W0, W1 = np.broadcast_to(W, 2); w = (W1 + (W0 - W1) * (1 - smooth(0, .55, t))) * (1 - .30 * smooth(.45, 1, t)) * np.sqrt(np.clip(1 - np.clip((t - .72) / .28, 0, 1) ** 2.2, .002, 1)); tone = R.uniform(-.25, .25, n + 1); a, b, c, d, e = (C[x] for x in tones)
    def col(t, g):
        i = np.minimum((t * n).astype(int), n - 1); mid = (i + .5) / n; f = (t * n) % 1; x = mix(mix(a, b, .75 + tone[i]), c, .35 + .8 * tone[i] + .25 * np.sin(g)); y = mix(d, e, smooth(turn, 1, mid) * .9 + tone[i]); x = mix(x, y, smooth(turn - .10, turn + .16, mid + .10 * tone[i])); x = x * (.45 + .55 * np.minimum(np.minimum(f, 1 - f) / .09, 1))[:, None]; return np.where(((np.sin(g) < -.05) & (np.sin(g) > -.50))[:, None], C['bone'] * .8, x) if back else x
    return tube(group, P, nrm, w * (.90 + .10 * h), np.maximum(w * flat * (.52 + .48 * h), .12), 14, 2.1, col, 0., lambda t, g: .10 + .10 * (np.sin(g) < 0) + .30 * np.abs(np.cos(g)) ** 8 + .25 * (t > .93))


def fringe(group, skin, s0, s1, a=0., red=(20, 17), blue=(9.5, 8), every=13., pitch=2.1, band=True, W=4.6, way=-1, pair=0.):
    """the comb: a raised blue band, two dense rows of blue leaves, tall red spikes in the middle, all bent towards the tail (`way` -1: towards smaller s)"""
    along = lambda s, a: (x[0] for x in skin.frame(np.array([s]), np.array([a])))
    for i, s in enumerate(np.arange(s0, s1, pitch / skin.L)):
        l = np.interp(s, [s0, s1], blue)
        for sg in (1, -1):
            for row, (e, o, m) in enumerate(((.05, .25, 1.12), (.13, .85, .95))): p, nn, ds, da, r = along(s + row * .5 * pitch / skin.L, a + sg * e * 22 / max(16, 1)); spike(group, p - nn * .6, nn + way * .55 * ds + sg * o * da + R.normal(0, .06, 3), way * ds, l * m * R.uniform(.88, 1.12), 1.35, 22, [(0, 'glaze0'), (.35, 'blue1'), (1, 'glaze2')], .40, 6, 8, 1.4)
    for s in np.arange(s0 + 4 / skin.L, s1, every / skin.L):
        for sg in ((1, -1) if pair else (0,)): p, nn, ds, da, r = along(s, a + sg * pair); spike(group, p - nn * 1.5, nn + way * .30 * ds + sg * .10 * da, way * ds, np.interp(s, [s0, s1], red) * R.uniform(.92, 1.1), W, 48, [(0, 'scar0'), (.30, 'scar'), (1, 'scar')], .36, 18, 18, 1.5, .85, .10, .12)
    if band:
        for sg in (1, -1): s = np.linspace(s0, s1, int((s1 - s0) * skin.L / 1.4) + 3); p, nn, ds, da, r = skin.frame(s, np.full(len(s), a + sg * .27)); tube(group, p + nn * .5, nn, 1.25, 1.0, 10, 2.2, lambda t, g: mix(C['glaze0'], C['glaze1'], .5 + .5 * np.sin(g)), 0., .15)


# ---------------------------------------------------------------- neck and tail
def line_of(pts):
    """a smooth line through [x, y, radius]; s runs evenly along it"""
    q = np.asarray(pts, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1))]; f = CubicSpline(u / u[-1], q[:, :2]); t = np.linspace(0, 1, 800); p = f(t); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; g = lambda s: np.interp(np.clip(s, 0, 1), l / l[-1], t); return (lambda s: f(g(s))), (lambda s: PchipInterpolator(u / u[-1], q[:, 2])(g(s)))


def inside_planks(k, rho, gap=3.5):
    """the foot of neck or tail stands inside the planks: shrink it there"""
    from hullform import section
    q = np.linspace(0, 1, 200); xs = np.linspace(-600, 600, 601); z, y, _ = section(xs, q); rho = rho.copy()
    for _ in range(60):
        P = k.C[:, None] + k.ray * rho[..., None]; i = np.clip(np.round((P[..., 0] + 600) / 2).astype(int), 0, 600); top = y[i, -1]; low = P[..., 1] < top + 1; wide = np.empty(P.shape[:2])
        for u in np.unique(i[low]): m = i == u; wide[m] = np.interp(P[..., 1][m], y[u], z[u], left=0)
        out = low & ((np.abs(P[..., 2]) > wide - gap) | (np.abs(P[..., 0]) > 597 - gap)) & (rho > 3)
        if not out.any(): break
        rho[out] *= .95
    return np.minimum(rho, gaussian_filter(rho, (5, 4), mode=('nearest', 'wrap')))


def neck():
    line, rad = line_of(S['dragon_head']['neck_line']); k = Skin(line, lambda k: inside_planks(k, np.repeat((rad(k.s) * np.sqrt(np.clip(1 - (1 - np.clip(k.s / .05, 0, 1)) ** 2, .0004, 1)))[:, None], k.na + 1, 1) * (1 + .05 * np.cos(2 * k.a))[None])); A0 = 2.25; G = 'head'
    k.mesh(G, C['bole']); n = scales(G, k, .006, 1.0, 22, lambda s, a, p: (np.abs(a) > .24) & (np.abs(a) < A0 + .04), centre=lambda s: False); belly(G, k, .20, 1.0, A0); fringe(G, k, .07, .97, red=(31, 25), blue=(10, 9), every=14.5, W=5.6); print('neck scales', n); return k


def tail():
    T_ = S['dragon_tail']; line, rad = line_of(T_['line'][::-1]); end = lambda s: np.sqrt(np.clip(1 - (1 - np.clip(s / .085, 0, 1)) ** 2, .0004, 1) * np.clip(1 - (1 - np.clip((1 - s) / .05, 0, 1)) ** 2, .0004, 1)); k = Skin(line, lambda k: inside_planks(k, np.repeat((rad(k.s) * end(k.s))[:, None], k.na + 1, 1))); G = 'tail'
    k.mesh(G, C['bole']); n = scales(G, k, .006, .994, 20, lambda s, a, p: np.abs(a) < np.pi - .22, centre=lambda s: False); fringe(G, k, .015, .60, a=np.pi, red=(20, 21), blue=(8.5, 10), every=12.5, W=4.4, pair=.34)
    p, nn, ds, da, r = (x[0] for x in k.frame(np.array([.004]), np.array([0.]))); c, f, u, z = k.C[0], -k.T[0], k.D[0], np.array([0, 0, 1.])                                 # the fringe closes over the tip
    for q in range(9): a = np.pi + np.linspace(-1.1, 1.1, 9)[q]; o = u * np.cos(a) + z * np.sin(a); spike(G, c + o * r * .5, f * .8 + o, f, 9, 1.5, 20, [(0, 'glaze0'), (.35, 'blue1'), (1, 'glaze2')], .4, 6, 8, 1.4)
    # the plume: ten rows of tiles, measured on the sheet (.42 cm to a pixel), turned back so that it stays under the flag
    P_ = T_['plume']; th = np.radians(P_['turn']); M_ = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]) * P_['scale']; at = lambda q, z_: np.c_[(np.asarray(q, float) - P_['centre']) @ M_.T + P_['root'], np.linspace(0, 1, len(q)) * z_]
    rows = [[(8, 8), (18, 14), (25, 26), (25, 38), (20, 49), (15, 57), (15, 67)], [(6, 8), (13, 20), (16, 32), (13, 43), (5, 53), (-3, 62), (-8, 72), (-6, 82)], [(4, 9), (7, 22), (5, 36), (-4, 48), (-16, 58), (-27, 66), (-33, 76), (-34, 88)], [(2, 9), (1, 23), (-6, 37), (-17, 48), (-31, 56), (-45, 62), (-53, 72), (-58, 82)], [(0, 8), (-5, 22), (-14, 34), (-26, 44), (-42, 50), (-58, 52), (-70, 62), (-83, 74)], [(-1, 6), (-10, 18), (-21, 28), (-33, 38), (-47, 43), (-60, 42), (-70, 45), (-78, 52)], [(-2, 4), (-14, 12), (-25, 20), (-35, 29), (-47, 34), (-59, 31), (-68, 31), (-76, 36)], [(-3, 2), (-16, 6), (-27, 13), (-36, 22), (-46, 26), (-56, 23), (-66, 21)], [(-4, 0), (-17, 0), (-26, 4), (-34, 11), (-43, 15), (-51, 12), (-58, 10)], [(-4, -3), (-14, -8), (-22, -10), (-29, -4), (-36, 1), (-43, 2), (-52, -1)]]
    for i, q in enumerate(rows):
        tentacle(G, at(q, [0, 3, -2][i % 3]) + [0, 0, 1.2 * (i % 2) - .6], [0, 0, 1], (6.4, 4.0), 7.5, turn=.50, flat=.95, back=False)
    print('tail scales', n); return k


# ---------------------------------------------------------------- clouds at the foot of neck and tail
def cloud(group, p, out, up, r, hand=1, tone=('blue0', 'blue1', 'blue2')):
    """one carved cloud curl: a raised spiral on a domed board"""
    out = unit(np.asarray(out, float)); up = unit(up - out * (np.asarray(up) @ out)); s = np.cross(up, out) * hand; a, b, c = (C[x] for x in tone); t = np.linspace(0, 1, 64); th = t * 2 * np.pi * 1.75 - .6; q = r * (1 - .80 * t); P = p + out * (1.4 + r * .34 * t)[:, None] + (up * np.sin(th)[:, None] + s * np.cos(th)[:, None]) * q[:, None]; w = r * .125 * (1 - .30 * t); w[:6] *= np.linspace(.25, 1, 6)
    tube(group, P, out, w, w * .95, 10, 2.2, lambda t, g: mix(C['cream'] * .8, C['bone'], .5 + .6 * np.sin(g)), 0., .15)
    rr, aa = np.linspace(0, 1, 9), np.linspace(0, 2 * np.pi, 33); X, Y = np.meshgrid(rr, aa, indexing='ij'); v = p + (up * np.sin(Y)[..., None] + s * np.cos(Y)[..., None]) * (X * r * 1.02)[..., None] + out * (r * .42 * np.sqrt(1 - .98 * X ** 2) - .5 - 2.5 * (X > .99))[..., None]; i = np.arange(9 * 33).reshape(9, 33); f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); v = v + out * (.05 * r * np.sin(Y * 5 + X * 6) * np.sin(X * np.pi))[..., None]; add(group, v.reshape(-1, 3), f if hand > 0 else f[:, ::-1], np.stack([X * np.cos(Y), X * np.sin(Y)], -1).reshape(-1, 2) * r / 100, mix(C['glaze0'], C['glaze2'], .35 + .35 * np.sin(Y * 5 + X * 6).ravel() * np.sin(X * np.pi).ravel()), 0., .12, out=out); e = np.linspace(0, 2 * np.pi, 49); tube(group, p + out * -.4 + (up * np.sin(e)[:, None] + s * np.cos(e)[:, None]) * r * 1.02, out, r * .105, r * .17, 10, 2.2, lambda t, g: mix(C['cream'] * .8, C['bone'], .5 + .6 * np.sin(g)), 0., .15, cap=False)


def clouds(group, k, x0, x1, end, n=8):
    """two rows of curls on the gunwale, outside planks and neck, closing round the end of the boat"""
    from hullform import section
    rr = k.rho.max(1); wide = lambda x, y: (lambda d: float(np.sqrt(np.clip((rr ** 2 - d), 0, None).max())))((k.C[:, 0] - x) ** 2 + (k.C[:, 1] - y) ** 2); gun = lambda x: tuple(float(q[0, 0]) for q in section(np.clip(x, -598, 598), [1.])[:2]); xs = np.linspace(x0, x1, n)
    for i, x in enumerate(xs):
        z, y = gun(x)
        for sg in (1, -1):
            r = [8.0, 10.2, 8.8][i % 3]; yy = y + 3.0 + 2 * (i % 2); cloud(group, np.array([x, yy, sg * (max(z, wide(x, yy)) + 1.6)]), [.12 * end, .10, sg], np.array([.15 * end, 1, 0]), r, sg * end * (1 if i % 2 else -1))
            if i < n - 1: xx, yy = x + (x1 - x0) / (2 * n - 2), y + 14 + 3 * (i % 2); cloud(group, np.array([xx, yy, sg * (max(z - 5, wide(xx, yy)) + .6)]), [.15 * end, .35, sg], np.array([.1 * end, 1, 0]), r * .80, -sg * end * (1 if i % 2 else -1), ('blue1', 'blue2', 'white') if i % 3 == 1 else ('blue0', 'blue1', 'blue2'))
    z, y = gun(598 * end)
    for zz, dy, r in ((-11, 2, 9.5), (11, 2, 9.5), (0, 11, 10.5), (0, -8, 8.0)): cloud(group, np.array([600 * end + end * 2.4, y + dy, zz]), [end, .12, zz * .02], np.array([0, 1., 0]), r, 1 if zz >= 0 else -1)


# ---------------------------------------------------------------- the head: x, y, z from the neck joint, in cm as read from the grid over dragon-gold-head.jpg (.215 cm to a pixel, eye at (43, 0)); widths from dragon-gold-front.jpg (.36)
J = np.array([S['dragon_head']['head_joint'][q] for q in 'xyz'], float)
def ell(p, c, r, rot=0.):
    q = p - np.asarray(c, float); a = np.radians(rot); x, y = q[..., 0] * np.cos(a) + q[..., 1] * np.sin(a), -q[..., 0] * np.sin(a) + q[..., 1] * np.cos(a); q = np.stack([x, y, q[..., 2]], -1); r = np.asarray(r, float); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / r ** 2, axis=-1) + 1e-9; return k0 * (k0 - 1) / k1
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)
SIDE = [(-66, 14), (-30, 17), (-12, 20), (0, 21), (15, 23), (30, 24.5), (42, 23), (50, 18), (54, 10), (57, 3), (65, 5.5), (75, 7.5), (84, 5.5), (91, -1), (95.5, -8), (97, -15), (95, -24), (87, -36), (80, -48), (75.5, -58), (73, -67), (71, -75), (66, -82), (57, -85.5), (48, -83), (40, -78), (32, -72), (15, -68), (-5, -64), (-30, -58), (-66, -46)]          # outline with the mouth closed
WIDE = np.array([(-60, 0, 33), (-30, 0, 33), (-30, -22, 34), (-22, -36, 33.5), (-60, -30, 34), (-10, 10, 26), (0, 20, 19), (20, 22, 18), (40, 20, 17), (50, 10, 15.5), (10, -5, 25), (0, -20, 29.5), (12, -27, 27), (0, -45, 28), (-20, -55, 31), (20, -12, 23), (30, -6, 19), (37, 0, 14), (46, -8, 16), (35, -21, 20), (50, -18, 16), (60, -10, 14), (59, 0, 11), (75, -5, 13), (75, 6, 12), (88, -5, 12), (95, -12, 11.5), (80, -16, 13.5), (25, -37, 23), (35, -45, 20), (42, -55, 17), (52, -65, 15.5), (65, -68, 14.5), (57, -80, 14.5), (45, -78, 15.5), (30, -60, 19), (10, -53, 24.5), (50, -40, 16), (72, -32, 13.5), (110, -20, 11), (90, -80, 13), (110, 30, 11)], float)          # half widths
MOUTH = [(13.5, -27), (16, -24.5), (22, -23.8), (38, -24.2), (47, -24), (54, -20.5), (59, -16), (66, -17), (78, -17.5), (90, -14.5), (99, -12.5), (120, -12), (120, -60), (76, -64.5), (60, -64.2), (54, -62), (50, -58), (46, -52), (42, -46), (36, -40.5), (28, -35.8), (20, -31.5)]
X0, Y0, HG = -70., -96., .6; NX, NY, NZ = 321, 221, 62
def polygon(pts):
    """distance to the edge of a polygon on the grid, + inside"""
    from skimage.draw import polygon as fill
    from scipy.ndimage import distance_transform_edt as edt
    q = np.asarray(pts, float); k = 2; m = np.zeros((NX * k, NY * k), bool); i, j = fill((q[:, 0] - X0) / HG * k, (q[:, 1] - Y0) / HG * k, m.shape); m[i, j] = True; return gaussian_filter((edt(m) - edt(~m)) * HG / k, 1.6)[::k, ::k]
def fields():
    from scipy.interpolate import RBFInterpolator
    from scipy.ndimage import distance_transform_edt as edt
    gx, gy = X0 + HG * np.arange(NX), Y0 + HG * np.arange(NY); XY = np.stack(np.meshgrid(gx, gy, indexing='ij'), -1); W = np.clip(RBFInterpolator(WIDE[:, :2], WIDE[:, 2], smoothing=3., kernel='thin_plate_spline')(XY[::4, ::4].reshape(-1, 2)).reshape(XY[::4, ::4].shape[:2]), 8, 32); W = map_coordinates(W, np.meshgrid(np.arange(NX) / 4, np.arange(NY) / 4, indexing='ij'), order=1, mode='nearest'); d = polygon(SIDE); u = np.clip(d / (.88 * W), None, 1); H2 = W ** 2 * np.where(u > 0, 1 - (1 - np.clip(u, 0, 1)) ** 2, 2 * u)
    z = HG * np.arange(NZ); G = z[None, None] ** 2 - H2[..., None]; grad_ = np.sqrt(sum(g ** 2 for g in np.gradient(G, HG))) + 1e-6; near = G / grad_; full_ = np.concatenate([G[..., :0:-1], G], 2); e = (edt(full_ > 0) - edt(full_ < 0))[..., NZ - 1:] * HG; return H2, gaussian_filter(np.where(np.abs(e) < 2.5, np.clip(near, -4, 4), e), .8, mode='nearest'), polygon(MOUTH)
H2, SDF, GAPE = fields()
def sheet(A, x, y): x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); r = map_coordinates(A, [np.atleast_1d(x - X0) / HG, np.atleast_1d(y - Y0) / HG], order=1, mode='nearest'); return r if x.ndim else r[0]
def hw(x, y): return np.sqrt(np.maximum(sheet(H2, x, y), 0))                                     # half width of the head at a point of the side view
def full(p): p = np.asarray(p, float); return map_coordinates(SDF, [(p[..., 0] - X0) / HG, (p[..., 1] - Y0) / HG, np.abs(p[..., 2]) / HG], order=1, mode='nearest')
def closed(p): p = np.asarray(p, float); x = p[..., 0]; return smax(full(p), ell(np.stack([np.minimum(x, 0), p[..., 1], p[..., 2]], -1), (0, -18, 0), (42, 54, 47)) - 1.5 * np.maximum(x, 0), 4)                               # the head with a rounded back, where the neck comes in
def whole(p): d = smax(closed(p), sheet(GAPE, p[..., 0], p[..., 1]), 1.6); d = smax(d, -ell(p, (66, -15, 0), (36, 7.5, 8.5), 6), 2); d = smax(d, -ell(p, (47, -53, 0), (30, 9, 10), -48), 2); return d      # with the mouth cut out, palate and bed of the tongue
def grad(f, p, e=.5): return unit(np.stack([f(p + e * np.eye(3)[i]) - f(p - e * np.eye(3)[i]) for i in range(3)], -1))
def hit(f, o, d, far=60., n=90):
    """the first surface seen when looking from outside back towards o"""
    t = np.full(o.shape[:-1], far)
    for _ in range(n): t = np.maximum(t - .8 * np.maximum(f(o + d * t[..., None]), 0), 0)
    return t
def solid(group, f, box, h, col, gild=0., wear=.1):
    x = [np.arange(a, b + h, h) for a, b in box]; P = np.stack(np.meshgrid(*x, indexing='ij'), -1).astype(np.float32); D = f(P); v, t, _, _ = marching_cubes(D.astype(np.float32), 0, spacing=(h,) * 3); v = v + [a for a, _ in box]; n = grad(f, v); k = np.abs(n).argmax(1); uv = np.where((k == 0)[:, None], v[:, [2, 1]], np.where((k == 1)[:, None], v[:, [0, 2]], v[:, [0, 1]])) / 100; add(group, v + J, t, uv, col(v, n) if callable(col) else col, gild(v, n) if callable(gild) else gild, wear); return v
def smoothed(P, n, times=3):
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; P = np.stack([np.interp(np.linspace(0, l[-1], n), l, P[:, i]) for i in range(3)], 1)
    for _ in range(times): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P
def round_front(y, cx, a0, n=40):
    """points of the skin at height y(x), from the starboard side (angle a0 from straight ahead) to the middle of the front"""
    a = np.radians(np.linspace(a0, 0, n)); d = np.stack([np.cos(a), 0 * a, np.sin(a)], -1); o = np.stack([np.full(n, float(cx)), np.full(n, float(y(cx))), 0 * a], -1)
    for _ in range(12): t = hit(full, o, d); o[:, 1] = .5 * o[:, 1] + .5 * y((o + d * t[:, None])[:, 0])
    return o + d * t[:, None]
def on(xy, lift=0.): q = np.asarray(xy, float).reshape(-1, 2); return np.c_[q, hw(q[:, 0], q[:, 1]) + lift]


def head():
    G = 'head'; at = lambda p: np.asarray(p, float) + J; mir = lambda p, s: np.asarray(p, float) * [1, 1, s]
    capy_ = PchipInterpolator([-70, -26, -21, -8, 1, 5, 12, 27, 40, 50, 56.5, 58.5], [12, 9, 6.5, 8, 6, .5, -1.5, -1.5, 1.5, 5, 5, 40]); capy = lambda x: capy_(np.clip(x, -70, 58.5))
    near_eye = lambda x, y: np.hypot((x - 38.) / 11.5, (y - 1.) / 9.5)
    def paint(v, n):
        g = sheet(GAPE, v[:, 0], v[:, 1]); inner = (g > -1.6) | ((np.abs(v[:, 2]) < hw(v[:, 0], v[:, 1]) - 3) & (v[:, 0] > 12) & (v[:, 1] < -9) & (v[:, 1] > -66)); return np.where(inner[:, None], mix(C['red0'] * .35, C['red0'] * 1.15, smooth(12, 80, v[:, 0])), C['bole'])
    solid(G, whole, ((-46, 100), (-90, 28), (-32, 32)), .8, paint, wear=.02)
    solid(G, lambda p: smax(smax(closed(p) - 1.7, capy(p[..., 0]) - p[..., 1], 1.2), np.where(np.abs(p[..., 2]) > 5, 1 - near_eye(p[..., 0], p[..., 1]), -9) * 8, 1), ((-46, 62), (-4, 30), (-34, 34)), .7, C['ink'], 0., .05)                                                          # black cap
    before = len(parts[G])
    line = lambda s: np.c_[-22 + 98 * s, -14 + 8 * s]; fan = lambda s: 84 * smooth(.62, 1.04, s) - 84 * smooth(.24, -.03, s); rho = lambda off: (lambda k: hit(closed, np.repeat(k.C[:, None], k.na + 1, 1), k.ray, 70.) + off); sk, sc = Skin(line, rho(0), ns=300, fan=fan), Skin(line, rho(1.7), ns=300, fan=fan)
    free = lambda x, y: (sheet(GAPE, x, y) < -4.6) & (near_eye(x, y) > 1); lower = PchipInterpolator([-40, -20, 0, 20, 36, 60], [-30, -37, -46, -52, -60, -70]); nostril = lambda x, y, z: np.hypot((x - 75) / 12.2, (y + 5) / 6.8) * np.where(np.abs(z) > 5, 1, 9)
    up_ = lambda x, y: ((y > lower(x) - 2) | (x < -26)) & (y < capy(x) + .5) & free(x, y)
    n1 = scales(G, sk, .01, .80, 0, lambda s, a, p: (p[:, 0] < 53) & (p[:, 1] > -34) & up_(p[:, 0], p[:, 1]), size=lambda s: 9.4 - 1.6 * s, plump=.13)                                                                 # large ones on the cheek
    n1 += scales(G, sk, .01, .80, 0, lambda s, a, p: (p[:, 0] < 40) & (p[:, 1] <= -33) & up_(p[:, 0], p[:, 1]), size=lambda s: 6.2)                                                                                 # below the mouth
    n1 += scales(G, sk, .45, .985, 0, lambda s, a, p: (p[:, 0] >= 51) & (p[:, 1] > -20) & (p[:, 1] < capy(p[:, 0]) + .5) & free(p[:, 0], p[:, 1]) & (nostril(p[:, 0], p[:, 1], p[:, 2]) > 1), size=lambda s: 5.3 - .7 * s, centre=lambda s: True)                   # snout
    n1 += scales(G, sc, .01, .985, 0, lambda s, a, p: (p[:, 1] > capy(p[:, 0]) + 1.4) & ((near_eye(p[:, 0], p[:, 1]) > 1.28) | (np.abs(p[:, 2]) < 7)), centre=lambda s: True, size=lambda s: 5.0 + 2.2 * smooth(.45, .75, s), plump=.24, tone='black')                                                                                    # the cap
    ch = Skin(lambda s: np.c_[53 - 3 * s, -79 + 19 * s], lambda k: hit(full, np.repeat(k.C[:, None], k.na + 1, 1), k.ray, 70.), ns=160, fan=lambda s: -84 * smooth(.50, -.05, s)); n1 += scales(G, ch, .02, .99, 0, lambda s, a, p: (p[:, 0] > 35.5) & (sheet(GAPE, p[:, 0], p[:, 1]) < -3.6), size=lambda s: 5.4, centre=lambda s: True); print('head scales', n1)
    for i in range(before, len(parts[G])): parts[G][i] = (parts[G][i][0] + J,) + parts[G][i][1:]
    # lips: one amber band from the nose back round the corner of the mouth and round the chin, a red one inside it
    pts = np.array([(60, -10.5), (57, -13.5), (53, -17.5), (47, -20.8), (38, -21.4), (28, -21), (20, -20.6), (14.5, -22), (11.2, -26), (12.6, -30.5), (18, -34.4), (26, -38), (33.5, -42.5), (39, -48.5), (43, -55), (47, -61), (52, -65), (58, -67)], float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; q = CubicSpline(u, pts)(np.linspace(0, u[-1], 160)); side = on(q); fr = round_front(lambda x: -67.2 + 0 * np.asarray(x), 50, 62); fr = fr[fr[:, 0] > 59.5]; P = np.r_[side, fr]; P = smoothed(np.r_[P, P[-2::-1] * [1, 1, -1]], 420, 6); N_ = grad(full, P); T = unit(np.gradient(P, axis=0)); O_ = np.cross(N_, T); O_ = O_ * np.sign(((P - [62, -38, 0]) * O_ * [1, 1, 0]).sum(-1, keepdims=True)); O_ = unit(gaussian_filter(O_, (4, 0)))
    tube(G, at(P + N_ * 1.3 + O_ * 1.0), N_, 2.1 * np.ones(420), 1.9, 14, 2.1, lambda t, g: mix(C['amber'], C['amber2'], .45 + .55 * np.sin(g)), 0., .08); tube(G, at(P + N_ * .4 - O_ * 1.9), N_, 1.6 * np.ones(420), 1.5, 12, 2.1, lambda t, g: mix(C['red0'], C['red1'], .6 + .5 * np.sin(g)), 0., .05)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; half = l[-1] / 2
    def tooth(b, d, sd, L, W, bend=14, m=11): v = np.linspace(0, 1, m); w = W * (np.clip(1 - v, .004, 1) ** .72 * (1 + .35 * v)); tube(G, at(curl(b, d, sd, L, lambda t: bend * t, m)), sd, w, w * .85, 9, 2, lambda t, g: mix(C['cream'] * .75, C['bone'], .25 + 1.6 * t), 0., .05)
    for s in (1, -1):
        for v in np.r_[np.arange(12, 47, 2.45), np.arange(66, half - 1, 2.6)]:
            j = int(np.searchsorted(l, v if s > 0 else l[-1] - v)); p, nn, oo = P[j], N_[j], O_[j]; tooth(p - oo * 2.6 - nn * 1.4, -oo + nn * .12, nn, (6.0 if v < 47 else 6.6 if v < 105 else 5.4) * R.uniform(.82, 1.18), 1.42)
    # upper lip at the front: dark gum, a golden roll and the row of yellow petals
    yf = PchipInterpolator([40, 60, 70, 80, 90, 97, 105], [-11, -13.2, -15.4, -14.6, -11.8, -10.6, -10.5]); A = round_front(yf, 70, 140, 80); A = A[A[:, 0] > 58.5]; A = smoothed(np.r_[A, A[-2::-1] * [1, 1, -1]], 200, 4); NA = grad(full, A); la = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]; down = np.array([0, -1., 0])
    tube(G, at(A - NA * .8 + down * 2.4), NA, 2.6 * np.ones(200), 1.9, 12, 2.2, lambda t, g: mix(C['red0'], C['red1'], .4 + .5 * np.sin(g)), 0., .05); tube(G, at(A + NA * 1.0), NA, 1.7 * np.ones(200), 1.6, 12, 2, lambda t, g: mix(C['bole'], C['gold'], .8), 1., .05)
    for i, v in enumerate(np.linspace(.8, la[-1] - .8, 21)):
        j = int(np.searchsorted(la, v)); p, nn = A[j], NA[j] * [1, 0, 1]; nn = unit(nn); mid = abs(i - 10); L = 10.5 + 1.8 * (i % 2) - (2.0 if mid > 8 else 0) + (1.5 if mid == 0 else 0); W = 3.0 if i % 2 else 3.4; b = p + NA[j] * (1.3 if i % 2 else .7) + down * .6; Q = curl(b, down + nn * .42 - np.array([.10, 0, 0]), -nn, L, lambda t: 58 * t - 18, 16); ribbon(G, at(Q), nn, W, [(0, 'amber'), (.18, 'amber2'), (.75, 'yellow'), (1, 'amber2')], .34, 12, 1.5, .85, .06, .22)
        for e in (-.42, .42): tt = unit(np.cross(nn, down)); ribbon(G, at(Q[1:-3] + tt * e * W * np.linspace(1, .35, 12)[:, None] + nn * W * .27), nn, .28, [(0, 'amber'), (1, 'amber')], .8, 6, 2, 1, .05)
    for i, v in enumerate(np.linspace(la[-1] * .36, la[-1] * .64, 8)): j = int(np.searchsorted(la, v)); tooth(A[j] - NA[j] * 3.4 + down * 3.5, down - NA[j] * .1, NA[j], 8.6, 1.8, 6)
    whiskers = CubicSpline(np.linspace(0, 1, 21), [(58, -9, 14.5), (63, -13.4, 16), (71, -15.2, 17.2), (81, -13.2, 18), (91, -7.5, 20), (99, 1.5, 23), (104.5, 12, 25.5), (106, 22.5, 26.5), (102.5, 32, 25.5), (94.5, 38.5, 23.5), (83, 39.8, 21.5), (71, 39.4, 20), (62.5, 44, 19.5), (59, 52, 20), (62, 60, 20.5), (70, 64, 20), (78, 68, 19), (80, 74, 18), (75, 79, 17), (67, 81.5, 16.5), (62, 86, 16)])
    for e_, big in ((1., (2.4, 5.6, 6.2)), (0., (2.6, 7.0, 7.4))):                                 # one scale each over the points where the rows close: nose tip and nape
        q = sk.at([e_], [0.])[0][0] * [1, 1, 0]; nq = grad(closed, q[None])[0]; q = q - nq * .5; tilt = np.degrees(np.arctan2(nq[1], nq[0])); print('closing scale', q.round(1)); solid(G, lambda p: ell(p, q, big, tilt), tuple((c - 9, c + 9) for c in q), .4, C['gold'], 1., .04)
    def one(s):
        w = whiskers(np.linspace(0, 1, 170)); r = np.interp(np.linspace(0, 1, 170), [0, .02, .12, .3, .6, 1], [1.2, 2.3, 2.3, 1.75, 1.05, .28]); tube(G, at(mir(w, s)), [0, 0, 1.], r, r, 12, 2, lambda t, g: mix(C['bole'], C['gold'], .9), 1., .04)
        c = np.array([74.5, -5.0, 10.6]); hole = np.array([82.8, -4.4, 15.8]); f = lambda p: smax(ell(p, c, (12, 6.9, 7.6), 4), 3.5 - np.linalg.norm((p - hole) * [1, .86, .8], axis=-1), .9); solid(G, lambda p: f(p * [1, 1, s]), tuple((q - 12, q + 12) if i < 2 else tuple(sorted((s * (q - 8), s * (q + 8)))) for i, q in enumerate(c)), .4, lambda v, n: (lambda e: mix(mix(C['ink'] * .4, C['amber'], smooth(3.3, 3.8, e)), mix(C['scar0'], C['scar'], .75 + .35 * n[:, 1]), smooth(4.1, 4.9, e)))(np.linalg.norm((v * [1, 1, s] - hole) * [1, .86, .8], axis=-1)), 0., .05)          # nostril
        # fangs, and the two curved tusks in the corner of the mouth
        def fang(q, W, flat=.8): Q = CubicSpline(np.linspace(0, 1, len(q)), np.asarray(q, float))(np.linspace(0, 1, 24)); t = np.linspace(0, 1, 24); w = W * np.clip(1 - t, .003, 1) ** .58 * (1 + .25 * t); tube(G, at(mir(Q, s)), [0, 0, s], w, w * flat, 14, 2, lambda t, g: mix(C['cream'] * .85, C['bone'], .3 + 1.2 * t) * (1 - .35 * np.exp(-((g - 1.9) / .12) ** 2))[:, None], 0., .05)
        z0 = float(hw(60, -20)); fang([(59.5, -14, z0 - .4), (63, -25, z0 + 1.2), (62.8, -34, z0 + 1.2), (59.5, -42.5, z0 + .2)], 3.3); z1 = float(hw(50, -64)); fang([(49.5, -63.5, z1 + .2), (54.5, -58.5, z1 + .8), (58.4, -51.5, z1 + .3), (57.6, -42.5, z1 - .8)], 3.3)
        z2 = float(hw(17, -26)); fang([(19, -23.5, z2 + .8), (18.8, -29, z2 + 2.2), (16.0, -35, z2 + 2.8), (9.5, -39.0, z2 + 3.0)], 2.6); fang([(24, -24, z2 + .2), (22.8, -30, z2 + 1.4), (20, -35.6, z2 + 2.0), (14.6, -39.6, z2 + 2.2)], 2.4)
        # flames round the corner of the mouth: amber with white points
        def cling(b, e, arch, W, stops, lift=(.6, 2.6), flat=.40):
            b, e = np.asarray(b, float), np.asarray(e, float); d = e - b; pr = np.array([-d[1], d[0]]); t = np.linspace(0, 1, 18)[:, None]; q = b + d * t + pr * arch * 4 * t * (1 - t); Q = on(q, np.interp(t[:, 0], [0, 1], lift)); ribbon(G, at(mir(Q, s)), mir(grad(full, on(q[9:10]))[0], s), W, stops, flat, 20, 1.4, .8, .10, .2)
        A1, A2 = [(0, 'amber'), (.42, 'amber2'), (.60, 'bone'), (1, 'bone')], [(0, 'amber'), (.7, 'amber2'), (1, 'amber2')]
        F = [((45, -19), (42.5, -16.5), .1), ((42, -19), (35.5, -13), .1), ((36.5, -19), (29.5, -11.5), .12), ((31, -18.6), (24.5, -10.5), .14), ((26, -18.3), (17, -8.2), .16), ((21, -18), (11.5, -6.8), .18), ((16, -18.5), (1.5, -9.6), .20), ((12, -20.5), (-12.5, -16.8), .20), ((9.8, -23.5), (-12.5, -26.5), .20), ((9, -27), (-14.5, -39), .17), ((10, -30.5), (-9, -43.5), .15), ((13, -33.5), (-3, -43.5), .12), ((17, -36), (4.5, -44.8), .10), ((21.5, -38), (12, -44.4), .10), ((27, -41), (19, -44.2), .08), ((32.5, -44.5), (26, -46), .06)]
        for i, (b, e, ar) in enumerate(F):
            ar = -ar if b[1] > -22 else ar * (-1 if e[1] > -30 else -.9); L = np.hypot(*(np.array(e) - b)); cling(b, e, ar * 1.35, 1.6 + .052 * L, A1, (.8, 3.4))
            if i: b2, e2, _ = F[i - 1]; m0, m1 = (np.array(b) + b2) / 2, (np.array(e) + e2) / 2; cling(m0, m0 + (m1 - m0) * .74, ar, 1.4 + .042 * L, A2 if i % 2 else A1, (.4, 2.0)); cling(m0 * .7 + np.array(b) * .3, m0 + (m1 - m0) * .5, ar, 1.3, A2, (.9, 2.0))
        # the red ruffle, then amber flames, then the long white points
        Bi = CubicSpline(np.linspace(0, 1, 11), [(-19, -1), (-22, -8), (-23.5, -16), (-21.5, -25), (-16.5, -32.5), (-10.5, -39), (-2, -45), (9, -49.8), (20, -53), (30, -57), (36.5, -61.5)]); Bo = CubicSpline(np.linspace(0, 1, 11), [(-26, 3), (-30, -6), (-32, -16), (-30, -26.5), (-24, -36), (-17.5, -43), (-8, -49.8), (4, -55.6), (16, -59.6), (27, -63.4), (35, -66.5)])
        for u in np.linspace(.0, 1, 40):
            b, e = Bi(min(u + .02, 1.02)), Bo(max(u - .05, -.03)); d = e - b; pr = np.array([-d[1], d[0]]); t = np.linspace(-.04, 1.30, 18)[:, None]; Q = np.c_[b + d * t - pr * .16 * 4 * t * (1 - t), 0 * t]; Q[:, 2] = hw(Q[:, 0], Q[:, 1]) + .7 + 1.7 * np.sin(np.pi * np.clip(t[:, 0] * .72 + .10, 0, 1)); Q[:, 2] = np.maximum(Q[:, 2], Q[9, 2] - 3); n_ = grad(full, Q[6:7])[0]; run_ = unit(np.r_[Bo(min(u + .02, 1)) - Bo(max(u - .02, 0)), 0.])
            ribbon(G, at(mir(Q, s)), mir(unit(n_ + .50 * run_), s), 2.35, [(0, 'scar0'), (.16, 'scar'), (.72, 'scar'), (.90, 'amber'), (1, 'amber2')], .30, 20, 1.35, .9, .12, .2)
        tips = PchipInterpolator(np.linspace(0, 1, 14), [(-44, 17), (-48, 9), (-49.5, -3), (-49.5, -14), (-46, -25), (-41.5, -35), (-40, -42), (-36, -50), (-27, -58), (-19, -66), (-5, -74.5), (7, -75.5), (15, -74), (27, -69)])
        def ray(u, k, W, stops, lift, arch, jitter=.06):
            b, e = Bo(u) + (Bi(u) - Bo(u)) * .25, tips(u) * 1.; e = b + (e - b) * k * R.uniform(1 - jitter, 1 + jitter); d = e - b; L = np.hypot(*d); pr = np.array([-d[1], d[0]]); t = np.linspace(0, 1, 18)[:, None]; q = b + d * t + pr * arch * 4 * t * (1 - t); z = float(hw(*Bo(u))) + lift + t[:, 0] * L * .42 + .8 * np.sin(np.pi * t[:, 0]); ribbon(G, at(mir(np.c_[q, z], s)), mir(unit(np.array([d[0] * -.25 / L, d[1] * -.25 / L, 1.])), s), W, stops, .36, 20, 1.4, .75, .10, .2)
        for u in np.linspace(.0, .985, 21): ray(u, 1.12, 3.0, [(0, 'amber'), (.30, 'amber2'), (.44, 'bone'), (1, 'bone')], -.4, -.11 if u < .55 else -.14, .05)
        for u in np.linspace(.03, .96, 20): ray(u, .74, 2.4, [(0, 'amber'), (.45, 'amber2'), (.70, 'bone'), (1, 'bone')], -1.8, -.07)
        for u in np.linspace(0, 1, 40): ray(u, .52, 2.0, [(0, 'scar'), (.25, 'amber'), (.8, 'amber2'), (1, 'amber2')], .5, -.08, .14)
        # ear: a red hood, a yellow point, white down below it
        e = CubicSpline(np.linspace(0, 1, 6), [(2.5, .5), (1.5, 6), (-4, 8.8), (-9.5, 7.2), (-14, 4.6), (-22.5, 4.0)])(np.linspace(0, 1, 40)); Q = on(e, 2.6 + 1.6 * np.sin(np.pi * np.linspace(0, 1, 40))); w = np.interp(np.linspace(0, 1, 40), [0, .25, .5, .8, 1], [1.4, 3.2, 3.0, 2.0, .15]); tube(G, at(mir(Q, s)), [0, .2, s], w, w * .75, 14, 2, lambda t, g: np.where((t < .52)[:, None], mix(C['scar0'], C['scar'], .7 + .5 * np.sin(g)), mix(C['amber2'], C['yellow'], .5 + .5 * np.sin(g))), 0., .06, cuts=(.52,)); solid(G, lambda p: ell(p * [1, 1, s], (-6, 2.4, float(hw(-6, 2.4)) + .5), (6.2, 3.4, 2.2), 12), ((-14, 2), (-4, 8), tuple(sorted((s * (float(hw(-6, 2.4)) - 3), s * (float(hw(-6, 2.4)) + 4))))), .45, C['red0'] * .5)
        for b, tip, W in (((-3, 0), (-3, -7), 1.6), ((-5, -.5), (-8.5, -8.6), 1.8), ((-8, -.5), (-14, -8.4), 1.9), ((-11, .3), (-19.5, -5.6), 1.9), ((-13, 2), (-21.5, -1.4), 1.8), ((-1, 0), (.5, -5), 1.4), ((-6.5, 0), (-11, -6), 2.0), ((-9.5, 0), (-16.5, -5), 2.0)): cling(b, tip, .06, W, [(0, 'cream'), (.4, 'bone'), (1, 'bone')], (1.6, 2.6))
        # the bulging eye, its mint lid and the brow of red flames
        c = np.array([37.5, .5, 13.2]); look = unit(np.array([.64, .0, .77])); rows = [(0, 9, 5, 'bone'), (9, 31, 8, 'ink'), (31, 33.5, 3, 'bole'), (33.5, 45, 6, 'bone'), (45, 47.5, 3, 'bole'), (47.5, 180, 40, 'ink')]; gd = np.concatenate([np.linspace(x, y, n) for x, y, n, _ in rows]); col = np.concatenate([np.repeat(C[k][None], n, 0) for *_, n, k in rows]); col = np.where(gd[:, None] > 60, mix(C['ink'], C['cream'] * [.85, .9, .75], smooth(56, 72, gd)), col); th, ph = np.meshgrid(np.radians(gd), np.linspace(0, 2 * np.pi, 65), indexing='ij'); e1 = unit(np.cross([0, 1., 0], look)); e2 = np.cross(look, e1); d = look * np.cos(th)[..., None] + (e1 * np.cos(ph)[..., None] + e2 * np.sin(ph)[..., None]) * np.sin(th)[..., None]; v = c + d * (8.6 + .5 * np.exp(-(th / .5) ** 2))[..., None]; m = np.arange(th.size).reshape(th.shape); F_ = np.stack([m[:-1, :-1], m[:-1, 1:], m[1:, 1:], m[1:, :-1]], -1).reshape(-1, 4)
        add('eye', v.reshape(-1, 3) * [1, 1, s] + J, F_, np.c_[ph.ravel(), th.ravel()] * .06, np.repeat(col, th.shape[1], 0))
        out = unit(np.array([.34, .10, .93])); f1 = unit(np.array([1., 0, 0]) - out * out[0]); f2 = np.cross(out, f1); f2 = f2 * np.sign(f2[1]); No = out * [1, 1, s]; u = np.linspace(0, 1, 70); thin = np.sin(np.pi * (.05 + .90 * u)) ** .5
        def edge(pts): q = CubicSpline(np.linspace(0, 1, len(pts)), np.asarray(pts, float))(u); d = unit(np.gradient(q, axis=0)); return q, np.c_[-d[:, 1], d[:, 0]]                              # the edge of a lid from the back corner to the nose, seen square to the eye, and the way up from it
        on_eye = lambda q, z: (c + f1 * q[:, :1] + f2 * q[:, 1:] + out * z[:, None]) * [1, 1, s]; far_ = lambda q, h: np.sqrt(np.maximum((8.6 + h) ** 2 - (q ** 2).sum(-1), 30.)); tone_ = lambda a, b: (lambda t, g: mix(a, b, .45 + .55 * np.sin(g)))
        q, up_l = edge([(-8.8, -3.2), (-7.2, 1.0), (-3.6, 4.0), (.4, 4.0), (4.2, 1.8), (7.2, -1.2), (9.2, -4.6)]); z = far_(q, .9); hood = np.sin(np.pi * u) ** .7
        tube(G, at(on_eye(q + up_l * .7, z + .5 * hood)), No, 1.35 * thin, 1.5 * thin, 14, 2.2, tone_(C['mint'] * .45, C['mint']), 0., .20); tube(G, at(on_eye(q + up_l * 2.9, z * .94 + 1.5 * hood)), No, 1.6 * thin, 1.7 * thin, 14, 2.2, tone_(C['mint'] * .30, C['mint'] * .80), 0., .16); tube(G, at(on_eye(q + up_l * 4.9, z * .80 + 1.7 * hood)), No, 1.0 * thin, 1.4 * thin, 10, 2, tone_(C['amber'], C['yellow']), 0., .16)
        ql, up_u = edge([(-8.8, -3.2), (-5.4, -5.6), (-.4, -6.4), (4.8, -6.2), (9.2, -4.6)]); zl = far_(ql, .7); tube(G, at(on_eye(ql - up_u * .3, zl + .2)), No, .85 * thin, 1.1 * thin, 10, 2, tone_(C['scar0'] * .7, C['scar']), 0., .14); tube(G, at(on_eye(ql - up_u * 2.0, zl * .86)), No, 1.5 * thin, 1.7 * thin, 12, 2.2, tone_(C['bole'], C['gold']), 1., .20); tube(G, at(on_eye(ql - up_u * 4.4, zl * .62)), No, 1.4 * thin, 1.6 * thin, 12, 2.2, tone_(C['bole'], C['gold']), 1., .20)
        for row, (n, L0, stops, back_, W) in enumerate(((17, 22.0, [(0, 'scar'), (.36, 'scar'), (.52, 'amber'), (.70, 'bone'), (1, 'bone')], 1.6, 2.7), (17, 15.5, [(0, 'scar'), (.55, 'scar'), (.8, 'amber'), (1, 'amber2')], .9, 2.4), (16, 10.5, [(0, 'scar0'), (.6, 'scar'), (1, 'scar')], .3, 2.1))):
            for i, qq in enumerate(np.linspace(.03 if row == 0 else .06, .93, n)):
                j = int(qq * 69); p = on_eye(q[j:j + 1] + up_l[j] * 5.2, z[j:j + 1] * .74 + 1.7 * hood[j] - back_)[0]; d = (f1 * up_l[j, 0] + f2 * up_l[j, 1] + out * (.30 + .15 * hood[j]) + np.array([-.62 + .15 * qq, .06, 0])) * [1, 1, s]; L = L0 * np.interp(qq, [0, .22, .5, .8, 1], [.62, 1.08, 1.0, .74, .52]) * R.uniform(.94, 1.07); spike(G, at(p), d, np.array([-1, .1, 0]), L, W, 22, stops, .42, 18, 16, 1.4, .8, .10, .2)
        # the nose wrinkled up in a snarl
        for i in range(4): x0 = 48.6 + 3.3 * i; Q = CubicSpline(np.linspace(0, 1, 5), [(x0 - 1.2, -11.6 + .7 * i), (x0 + 1.0, -8.0), (x0 + 2.6, -4.0), (x0 + 3.6, -.4), (x0 + 4.0, 2.4)])(np.linspace(0, 1, 30)); t = np.linspace(0, 1, 30); r = 1.75 * np.sin(np.pi * (.08 + .80 * t)) ** .8; Q = on(Q, 1.5); tube(G, at(mir(Q, s)), mir(grad(full, Q), s), r, r * 1.05, 12, 2, tone_(C['bole'], C['gold']), 1., .22)
        # horns: black, jointed like bamboo
        def horn(q, W, seg=8.0): q = np.asarray(q, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; n = max(int(round(u[-1] / seg)), 2); m = n * 8 + 1; t = np.linspace(0, 1, m); Q = CubicSpline(u / u[-1], q)(t); b = np.abs(np.sin(np.pi * t * n)) ** .5; b = np.where(t > 1 - .5 / n, 1, b); r = np.interp(t, np.linspace(0, 1, len(W)), W) * (.82 + .18 * b) * np.sqrt(np.clip(1 - np.clip((t - .90) / .10, 0, 1) ** 2, .003, 1)); tube(G, at(mir(Q, s)), [0, 0, 1.], r, r, 18, 2.2, lambda t, g: mix(mix(C['ink'], C['ink2'], .3 + .5 * np.sin(3 * g + 9 * t)), C['gold'] * .4, .12 * np.exp(-((np.abs(np.sin(np.pi * t * n)) - .35) / .2) ** 2)), 0., .04)
        horn([(-14, 13, 18), (-24, 24, 25), (-33, 36, 31.5), (-39.5, 49, 36), (-42.5, 62, 38), (-44.5, 77, 39), (-47, 92, 40)], (7.6, 6.0, 5.4, 5.2, 4.8, 3.8, 2.6)); horn([(-37, 43, 34), (-46, 49, 38), (-54.5, 54.5, 42), (-62, 63, 46)], (4.4, 3.8, 3.1, 2.0), 7); horn([(-43, 64, 38), (-49, 71.5, 41), (-54, 79, 44), (-57, 88, 46.5)], (4.0, 3.4, 2.8, 1.8), 7); horn([(-13, 17, 19), (-12, 28, 23), (-12.4, 36, 25), (-13, 44, 26)], (4.8, 4.2, 3.5, 2.2), 7); horn([(-14, 9, 23), (-24, 8, 27), (-31, 8.4, 30), (-39, 9, 32)], (4.6, 4.0, 3.2, 1.7), 7)
        # mane: a fan of glazed tentacles behind the white points
        M = [([(-22, 12), (-24, 30), (-24, 46), (-25, 58), (-30, 70)], (21, 25)), ([(-27, 10), (-32, 28), (-34, 44), (-36, 57), (-42, 69)], (23, 31)), ([(-31, 9), (-41, 26), (-47, 42), (-52, 56), (-61, 68)], (24, 36)), ([(-34, 7), (-47, 20), (-56, 36), (-64, 49), (-76, 58)], (24.5, 40)), ([(-36, 3), (-51, 11), (-61, 26), (-71, 41), (-83, 50), (-96, 49)], (25, 45)), ([(-36, -3), (-52, 0), (-63, 11), (-73, 22), (-83, 27.5), (-95, 25)], (25.5, 46)), ([(-35, -12), (-48, -13), (-58, -10), (-67, -5), (-76, -2.5), (-88, -5.5)], (25.5, 44)), ([(-32, -24), (-43, -28), (-53, -28), (-62, -26.5), (-75, -32)], (25, 41)), ([(-24, -37), (-35, -43), (-45, -44), (-53, -45), (-63, -53)], (25, 38)), ([(-12, -48), (-24, -55), (-35, -58), (-43, -60), (-52, -70)], (23.5, 34)), ([(4, -57), (-8, -65), (-19, -69), (-27, -71), (-36, -79)], (21, 30))]
        for i, (q, z) in enumerate(M): q = np.asarray(q, float); uu = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; uu /= uu[-1]; tentacle(G, at(mir(np.c_[q, z[0] + 4 + (z[1] * 1.14 - z[0]) * uu ** 1.1 - 1.1 * (i % 2)], s)), mir([.25, 0, 1], s), (7.6, 4.3), 7.6, turn=.50 if i < 6 else .40)
        # beard
        for q, W in (([(36, -68, 13), (27, -74, 15), (20.5, -82, 16.5), (18, -91, 17), (13.5, -99, 17)], (5.4, 3.8)), ([(43, -76, 10), (35, -84, 12.5), (29, -94, 13.5), (28, -104, 14), (24, -113, 13.5)], (5.6, 4.0)), ([(51, -81, 6), (45, -91, 8), (40.5, -101, 9), (40.5, -111, 9), (37, -120, 8)], (5.6, 4.0))): tentacle(G, at(mir(q, s)), mir([.35, .1, 1], s), W, 7., turn=.42)
    both(G, one)
    tentacle(G, at([(58, -83, 0), (54, -94, 0), (51.5, -105, 0), (53, -115, 0), (50, -124, 0)]), [1, .1, 0], (4.2, 3.2), 7., turn=.42, back=False)
    # tongue: out over the lower teeth, the tip turned down
    m = 70; u = np.linspace(0, 1, m); f = CubicSpline([0, .25, .5, .70, .86, 1], [[28, -31], [43, -39.5], [56, -51], [67, -55.5], [76.5, -55.5], [83, -61]]); Pt = np.c_[f(u), 0 * u]; T = unit(np.gradient(Pt, axis=0)); up2 = np.c_[-T[:, 1], T[:, 0], 0 * u]; tube(G, at(Pt), up2, 9.0 * (1 - .32 * u) * np.sqrt(1 - u ** 5 + .0006), 3.4 * (1 - .5 * u) * np.sqrt(1 - u ** 6 + .002), 26, 2, lambda t, g: mix(C['gum'], C['pink'] * [.80, .42, .50], .25 + .6 * t) * (1 - .55 * np.exp(-(np.cos(g) / .10) ** 2) * (np.sin(g) > 0))[:, None], 0., .03)


# ---------------------------------------------------------------- all together
if __name__ == '__main__':
    k = neck(); clouds('head', k, 520, 592, 1); head(); q = tail(); clouds('tail', q, -556, -593, -1, 5); out = {}
    for g, P in parts.items():
        n = np.r_[0, np.cumsum([len(p[0]) for p in P])]; quad = [np.c_[p[1], p[1][:, 0]] if p[1].shape[1] == 3 else p[1] for p in P]; V = np.concatenate([p[0] for p in P]); F = np.concatenate([f + o for f, o in zip(quad, n)]); T = np.r_[F[:, :3], F[:, [0, 2, 3]]]; a, b, c = (V[T[:, i]] for i in range(3)); area = np.linalg.norm(np.cross(b - a, c - a), axis=1); T = T[area > 1e-7]
        out |= {g + '_v': V.astype(np.float32), g + '_t': T.astype(np.int32), g + '_uv': np.concatenate([p[2] for p in P]).astype(np.float32), g + '_col': np.concatenate([p[3] for p in P]).astype(np.float32), g + '_gild': np.concatenate([p[4] for p in P]).astype(np.float32), g + '_wear': np.concatenate([p[5] for p in P]).astype(np.float32), g + '_piece': np.repeat(np.arange(len(P)), np.diff(n)).astype(np.int32)}; print(g, len(P), 'pieces', len(T), 'triangles, spans', V.min(0).round(1), V.max(0).round(1), 'bad numbers', int(np.isnan(V).sum()))
    np.savez(H / 'out/dragon_mesh.npz', **out)
