#!/usr/bin/env python3
"""ties.py: what is tied, not sewn, for outfit B: the waist sash (B4: ring, knot, two ends) and the knot and tails of the headcloth (B5T).
The rings and knots are shaped with folds that run along the cloth; the hanging ends are draped with the cloth of sew.py over what is worn below.
  blender -b --factory-startup -t 4 -P clothes/ties.py -- B [--frames 60]
Needs clothes/out/cache/Kelvin/B2_sim, B3_sim, B5_sim. Makes out/B4.blend + .fbx and out/B5T.blend + .fbx."""
import sys, math
from pathlib import Path
import bpy, numpy as np
from mathutils import bvhtree
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sew
from sew import log, smooth, unit, wave, arg, circle

TAU = 2 * math.pi


def folds(s, v, n, seed, wander=.16):
    """0..1: soft ridges that run along the strip (s, cm) and wander over its width (v, -1..1); 0 in the creases between them"""
    c = [-1.0] + [-1 + 2 * (j + 1) / n + wander * (wave(s, seed + 7 * j, 9.0) + .5 * wave(s, seed + 7 * j + 3, 3.5)) for j in range(n - 1)] + [1.0]
    out = np.zeros(np.broadcast(s, v).shape)
    for j in range(n):
        lo, hi = c[j], c[j + 1]
        w = np.maximum(hi - lo, .05)
        u = (v - lo) / w
        amp = np.clip(.62 + .55 * wave(s, seed + 50 + j, 11.0), .12, 1)      # a fold runs a while, then goes under
        out = np.maximum(out, np.where((u >= 0) & (u <= 1), amp * np.sqrt(np.clip(4 * u * (1 - u), 0, 1)) * np.clip(w * n / 2, .3, 1.3), 0))
    return out


def grid_faces(a, b, wrap=False):
    i, j = np.meshgrid(np.arange(a if wrap else a - 1), np.arange(b - 1), indexing='ij')
    p = lambda i, j: (i % a) * b + j
    return np.stack([p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)], -1).reshape(-1, 4)


class Heap:
    """collects closed cloth shells of one garment"""
    def __init__(s): s.V, s.F, s.uv, s.lay, s.n = [], [], [], [], 0
    def add(s, P, flat, t, wrap=False):
        """P (a, b, 3) cm, flat (a, b, 2) cm on the cloth, t (a, b) half thickness"""
        a, b = P.shape[:2]
        du = np.roll(P, -1, 0) - np.roll(P, 1, 0) if wrap else np.gradient(P, axis=0)
        N = unit(np.cross(du, np.gradient(P, axis=1)))
        f = grid_faces(a, b, wrap)
        o, i = P + N * t[..., None], P - N * t[..., None]
        rim = []
        p = lambda i, j: (i % a) * b + j
        for x in range(a if wrap else a - 1):
            rim += [(p(x, 0), p(x, 0) + a * b, p(x + 1, 0) + a * b, p(x + 1, 0)), (p(x + 1, b - 1), p(x + 1, b - 1) + a * b, p(x, b - 1) + a * b, p(x, b - 1))]
        if not wrap:
            for y in range(b - 1):
                rim += [(p(0, y + 1), p(0, y + 1) + a * b, p(0, y) + a * b, p(0, y)), (p(a - 1, y), p(a - 1, y) + a * b, p(a - 1, y + 1) + a * b, p(a - 1, y + 1))]
        s.V.append(np.r_[o.reshape(-1, 3), i.reshape(-1, 3)])
        s.F.append(np.r_[f, f[:, ::-1] + a * b, np.array(rim)] + s.n)
        s.uv.append(np.r_[flat.reshape(-1, 2), flat.reshape(-1, 2)]); s.n += 2 * a * b
    def make(s, name, fab):
        V, F, uv = map(np.concatenate, (s.V, s.F, s.uv))
        o = sew.new_obj(name, V / 100, F); m = o.data
        m.materials.append(sew.material(fab))
        m.polygons.foreach_set('use_smooth', np.ones(len(m.polygons), bool))
        li = np.empty(len(m.loops), 'i'); m.loops.foreach_get('vertex_index', li)
        t = np.array(sew.FAB[fab]['tile_cm'], float)
        m.uv_layers.new(name='weave').data.foreach_set('uv', (uv / t)[li].astype('f').ravel())
        m.uv_layers.new(name='pattern').data.foreach_set('uv', (uv / 260 + [0, .5])[li].astype('f').ravel())
        import bmesh
        b = bmesh.new(); b.from_mesh(m); bmesh.ops.recalc_face_normals(b, faces=b.faces); open_ = sum(e.is_boundary for e in b.edges); b.to_mesh(m); b.free()
        log(f'{name}: {len(m.vertices)} points, {len(m.polygons)} faces, open edges {open_}')
        return o


def strip_ring(H, C, N, zc, half, thick, n, seed, tilt=None, wander=.16):
    """a gathered strip round the body: C ring points, N outward, half its half height"""
    m = len(C); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    L = s[-1] + np.linalg.norm(C[0] - C[-1])
    v = np.sin(np.linspace(-1, 1, 65) * math.pi / 2) * .5 + np.linspace(-1, 1, 65) * .5
    S, W = np.meshgrid(s, v, indexing='ij')
    end = smooth(np.minimum(S, L - S) / 6)                      # the pattern closes behind the knot
    f = folds(S, W, n, seed, wander) * end + folds(S * 0 + 1.0, W, n, seed) * (1 - end)
    h = half * (1 + .07 * wave(S, seed + 90, 14.0) * end)
    out = thick * (.35 + .65 * f) * np.clip((1 - np.abs(W)) / .10, 0, 1) ** .5
    z = zc + (tilt if tilt is not None else 0 * s)[:, None] + W * h
    P = np.stack([C[:, 0:1] + N[:, 0:1] * out, C[:, 1:2] + N[:, 1:2] * out, z], -1)
    H.add(P, np.stack([S, W * half * 2.2], -1), np.full(P.shape[:2], .05), wrap=True)


def knot(H, at, n, t, depth, height, half, thick, seed, turn=.22):
    """a short piece of the cloth passed round the crossing: at centre, n outward, t along the strip"""
    up = np.array([0, 0, 1.0]); up = unit(up - n * (up @ n))
    a = np.linspace(0, TAU, 72, endpoint=False); v = np.linspace(-1, 1, 33)
    A, W = np.meshgrid(a, v, indexing='ij')
    s = A * (depth + height) / 2
    e = np.minimum(A, TAU - A)
    f = folds(np.minimum(s, s.max() - s), W, 3, seed, .1)
    r = 1 + thick / depth * (.3 + .7 * f) * np.sqrt(np.clip(1 - W ** 2, 0, 1)) - .28 * W ** 2      # full in the middle, drawn in at both sides
    pinch = 1 - .22 * np.cos(A - math.pi / 2) ** 2
    x, y, z = W * half * pinch, depth * np.cos(A) * r, height * np.sin(A) * r
    c, q = math.cos(turn), math.sin(turn)
    P = at + (x * c - z * q)[..., None] * t + (x * q + z * c)[..., None] * up + y[..., None] * n
    H.add(P, np.stack([s, W * half * 1.6], -1), np.full(A.shape, .05), wrap=True)


def drape(specs, fab, solids, frames):
    """the hanging ends: strips pleated together at the top, held there, falling over what is below. Returns fine grids."""
    h, X, R, F, top, shape, n = .75, [], [], [], [], [], 0
    for k, q in enumerate(specs):
        nu, nv = int(q['long'] / h) + 1, int(q['wide'] / h) + 1
        d, w = np.meshgrid(np.linspace(0, q['long'], nu), np.linspace(-q['wide'] / 2, q['wide'] / 2, nv), indexing='ij')
        K = q['pinch'] + (1 - q['pinch']) * smooth(d / q['open'])
        seg = q['wide'] / (2 * q['folds'])
        tri = np.abs(((w / seg + .5) % 2) - 1) - .5
        lean = q['lean'] * d
        P = q['at'] + (w * K + lean)[..., None] * q['t'] - d[..., None] * np.array([0, 0, 1.0]) + (tri * seg * np.sqrt(np.clip(1 - K ** 2, 0, 1)) + q['out'] * smooth(d / 7))[..., None] * q['n']
        P = P + .12 * (wave(d, 3 + 10 * k, 7.0) * smooth(d / 5))[..., None] * q['n']
        X.append(P.reshape(-1, 3)); R.append(np.stack([w, -d], -1).reshape(-1, 2))
        g = grid_faces(nu, nv); F.append(np.r_[g[::2][:, [0, 1, 2]], g[::2][:, [0, 2, 3]], g[1::2][:, [0, 1, 3]], g[1::2][:, [1, 2, 3]]] + n)
        top.append(n + np.arange(3 * nv)); shape.append((nu, nv, n)); n += nu * nv
    x, flat, F, top = np.concatenate(X) / 100, np.concatenate(R) / 100, np.concatenate(F), np.concatenate(top)
    f = sew.FAB[fab]; kind = f['stiffness']
    gsm = np.full(len(F), f['weight_gsm'] * 2.0)                # folded double
    ar = np.abs(np.cross(np.c_[flat[F[:, 1]] - flat[F[:, 0]], np.zeros(len(F))], np.c_[flat[F[:, 2]] - flat[F[:, 0]], np.zeros(len(F))])[:, 2]) / 2
    mass = sum(np.bincount(F[:, i], ar * gsm / 3000, len(x)) for i in range(3))
    steps, looks = 300, 10
    C = sew.Cloth(x, F, flat[F], mass, np.full(len(F), sew.BEND[kind] * 2.0), 1 / 24 / steps, np.full(len(F), sew.SHEAR[kind] * 1.5))
    piece = np.concatenate([np.full(a * b, i) for i, (a, b, _) in enumerate(shape)])
    C.rest, C.onseam = np.c_[flat, piece * 10.0], np.zeros(len(x), bool); C.onseam[top] = True
    hold = x[top].copy()
    sol = [(bvhtree.BVHTree.FromPolygons((v / 100).tolist(), f_.tolist()), f_, np.zeros_like(v), .03) for v, f_ in solids]
    for fr in range(frames):
        x0 = C.x.copy()
        for k in range(looks):
            if k % 5 == 0:
                C.touch(sol, .004)
            C.layers(.0025, h / 100 * .95)
            C.run(steps // looks, 2.0 if fr < frames * .6 else 9.0)
            C.x[top] = hold; C.v[top] = 0
        if fr % 20 == 0 or fr == frames - 1:
            log(f'ends, frame {fr}: move {np.linalg.norm(C.x - x0, axis=1).mean() * 1000:.2f} mm, z {C.x[:, 2].min() * 100:.1f}..{C.x[:, 2].max() * 100:.1f}')
    out = []
    for (a, b, o), q in zip(shape, specs):
        P, W = C.x[o:o + a * b].reshape(a, b, 3) * 100, flat[o:o + a * b].reshape(a, b, 2) * 100
        out.append((fine(P, 3), fine(W, 3)))
    return out


def fine(P, k):
    """smooth curve through the points along both directions, k times as many"""
    for ax in (0, 1):
        Q = np.moveaxis(P, ax, 0); n = len(Q)
        E = np.concatenate([2 * Q[:1] - Q[1:2], Q, 2 * Q[-1:] - Q[-2:-1]])
        t = np.linspace(0, n - 1, (n - 1) * k + 1); i = np.minimum(t.astype(int), n - 2); u = (t - i).reshape(-1, *[1] * (Q.ndim - 1))
        a, b, c, d = E[i], E[i + 1], E[i + 2], E[i + 3]
        P = np.moveaxis(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u ** 2 + (3 * b - a - 3 * c + d) * u ** 3), 0, ax)
    return P


def ends(H, grids):
    for P, W in grids:
        a, b = P.shape[:2]
        w = np.minimum(W[..., 0] - W[..., 0].min(), W[..., 0].max() - W[..., 0]); d = W[..., 1] - W[..., 1].min()
        e = np.minimum(w, d)
        t = .055 + .035 * (1 - smooth((e - .55) / .1 + .5)) - .03 * np.exp(-((e - .6) / .08) ** 2)      # rolled hem
        H.add(P, W, t * np.sqrt(1 - (1 - np.clip(e / .1, 0, 1)) ** 2) + .012)


def save(o, name):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(sew.OUT / f'{name}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(sew.OUT / f'{name}.blend'), compress=True, relative_remap=True)


def main():
    frames = int(arg('--frames', 70))
    B = sew.load_body(); body = sew.pose(B, 0), B['f']
    sim = {k: np.load(sew.CACHE / f'{k}_sim.npz') for k in ('B2', 'B3', 'B5')}
    shell = {k: (z['xw'], z['fw']) for k, z in sim.items()}
    # ---- the sash
    bpy.ops.wm.read_factory_settings(use_empty=True)
    zc, _, _ = sew.LAYOUT['B3']['belt']
    j = shell['B3'][0]; near = np.abs(j[:, 2] - zc) < 3.0; mid = np.linalg.norm(j[:, :2] - np.median(j[near, :2], 0), axis=1) < 26
    band = j[near & mid & (np.abs(j[:, 0]) < 21)]
    C, N = circle(band[:, :2], 420, .10)
    log(f'waist over the jacket {np.linalg.norm(np.roll(C, -1, 0) - C, axis=1).sum():.1f} cm')
    k = np.argmin(np.where(C[:, 1] < 0, np.abs(C[:, 0] - 7.0), 99)); C, N = np.roll(C, -k, 0), np.roll(N, -k, 0)      # it starts and ends behind the knot, left of his middle
    H = Heap(); strip_ring(H, C, N, zc, 3.1, .62, 5, 11, wander=.3)
    n, t = np.r_[N[0], 0], np.r_[unit(C[3] - C[-3]), 0]
    at = np.r_[C[0], zc] + n * .55
    knot(H, at, n, t, 1.25, 3.3, 2.1, .5, 31)
    x0, y0 = at[0], at[1]
    skirt = j[(np.abs(j[:, 0] - x0) < 7) & (j[:, 2] < zc - 2) & (j[:, 1] < 0)]
    out = max(0, ((skirt - at) @ n).max()) + 1.0
    log(f'knot at {at.round(1)}, the skirt stands {out - 1.0:.1f} cm further out')
    base = dict(n=n, t=t, pinch=.24, open=13, folds=3, out=out)
    specs = [dict(base, at=at + t * -1.5 - [0, 0, 1.6], long=37, wide=7.0, lean=-.09), dict(base, at=at + t * 1.5 - [0, 0, 1.6], long=30, wide=7.0, lean=.11)]
    ends(H, drape(specs, 'ramie_red', [shell['B3'], shell['B2'], body], frames))
    save(H.make('B4', 'ramie_red'), 'B4')
    # ---- the knot and tails of the headcloth
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = shell['B5'][0]; q = c[(np.abs(c[:, 0]) < 1.5) & (c[:, 1] > 0) & (c[:, 2] < 173.5)]
    at = np.array([0, q[:, 1].max() + .35, 170.0]); n, t = np.array([0, 1.0, 0]), np.array([-1.0, 0, 0])
    log(f'headcloth knot at {at.round(1)}')
    H = Heap(); knot(H, at, n, t, .75, 1.7, 1.35, .35, 77, .15)
    base = dict(n=n, t=t, pinch=.35, open=9, folds=2, out=1.6)
    specs = [dict(base, at=at + t * -.7 - [0, 0, .7], long=40, wide=4.6, lean=-.07), dict(base, at=at + t * .7 - [0, 0, .7] - n * .25, long=35, wide=4.6, lean=.09)]
    ends(H, drape(specs, 'ramie_black', [shell['B5'], shell['B3'], body], frames))
    save(H.make('B5T', 'ramie_black'), 'B5T')


if __name__ == '__main__':
    main()
