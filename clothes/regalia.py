#!/usr/bin/env python3
"""regalia.py: everything of the rower's red outfit (C) that is not a sewn sheet, after the owner's picture references/clothes/rower_robe.jpg.
  blender -b --factory-startup -t 4 -P clothes/regalia.py -- C [--make hat,belt,boots,gold,trim,white]
  hat    C3  black cap: low front dome, tall rear dome, two gauze wings, knot behind
  belt   C4  brown leather belt with jade plaques in gold frames and two hanging straps, laid round the draped robe
  boots  C5  black boots with white, turned-up soles, shaped over his own feet
  gold   C6  the embroidery of embroidery.py as thin patches on the finished robe
  trim   C7  edge of the front flap (neck to right armpit) and the knotted buttons
  white  C0  collar and cuffs of the white under-robe, cut from the jacket B3
Needs the drape of C2 (sew.py) for belt, gold, trim and white. Units cm, he faces -Y, his left is +X. Makes out/<id>.blend and .fbx. 5 to 20 seconds each."""
import sys, math
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import bvhtree
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sew
from sew import log, smooth, unit, wave, arg, circle
from ties import grid_faces, save
HERE = Path(__file__).resolve().parent; TAU = 2 * math.pi; EMB = HERE / 'fabric/embroidery'
# plain look for the Blender pictures: colour, roughness, metal; Unreal gets the same names from dress_job.py
LOOK = dict(hat_black=('#272524', .75, 0), hat_edge=('#121111', .6, 0), leather_brown=('#5C3829', .5, 0), leather_black=('#2B2928', .55, 0), sole_white=('#DDD5C4', .8, 0), gold=('#C79A4B', .38, .85), jade=('#8FAE97', .28, 0), robe_red=('#A83A28', .7, 0), under_white=('#E9E3D4', .8, 0))
TILE = dict(hat_black=9.0, leather_brown=14.0, leather_black=14.0)
RELIEF = ('gold', 'jade')                                      # their UV runs 0..1 over each plaque


def look(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    pic = {'gold_thread': None}.get(name, 0) is None or name.startswith('gold_')
    if name.startswith('gold_') or name in RELIEF or name == 'hat_gauze':
        d, n = (EMB / f"{name.replace('gold_', '')}_{k}.png" for k in ('diff', 'nor_gl'))
        if name == 'hat_gauze': d = n = None
        if d and d.exists():
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(d)); nt.links.new(t.outputs[0], b.inputs['Base Color'])
            if name.startswith('gold_'): nt.links.new(t.outputs[1], b.inputs['Alpha'])
            u = nt.nodes.new('ShaderNodeTexImage'); u.image = bpy.data.images.load(str(n)); u.image.colorspace_settings.name = 'Non-Color'; q = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(u.outputs[0], q.inputs[1]); nt.links.new(q.outputs[0], b.inputs['Normal'])
        else: b.inputs['Base Color'].default_value = (*sew.lin('#1A1918'), 1)
        b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = (.42, .55) if name.startswith('gold_') else (.6, 0) if name == 'hat_gauze' else LOOK[name][1:]
        if name == 'hat_gauze': b.inputs['Alpha'].default_value = .55
        return m
    if name in sew.FAB and name not in ('hat_black',): bpy.data.materials.remove(m); return sew.material(name)
    c, r, k = LOOK[name]; b.inputs['Base Color'].default_value = (*sew.lin(c), 1); b.inputs['Roughness'].default_value = r; b.inputs['Metallic'].default_value = k
    return m


class Kit:
    """collects pieces with their own material"""
    def __init__(s): s.V, s.F, s.uv, s.m, s.names, s.n = [], [], [], [], [], 0
    def add(s, V, F, uv, mat):
        if mat not in s.names: s.names.append(mat)
        F = [tuple(int(i) + s.n for i in f) for f in F]; s.V.append(np.asarray(V, float)); s.uv.append(np.asarray(uv, float)); s.F += F; s.m += [s.names.index(mat)] * len(F); s.n += len(V)
    def make(s, name, weld=.004):
        o = sew.new_obj(name, np.concatenate(s.V) / 100, s.F); m = o.data
        for k in s.names: m.materials.append(look(k))
        m.polygons.foreach_set('material_index', s.m); m.polygons.foreach_set('use_smooth', np.ones(len(m.polygons), bool))
        li = np.empty(len(m.loops), 'i'); m.loops.foreach_get('vertex_index', li); uv = np.concatenate(s.uv)
        m.uv_layers.new(name='weave').data.foreach_set('uv', uv[li].astype('f').ravel())
        b = bmesh.new(); b.from_mesh(m); bmesh.ops.remove_doubles(b, verts=b.verts, dist=weld / 100); loose = sum(e.is_boundary for e in b.edges); b.to_mesh(m); b.free()
        log(f'{name}: {len(m.vertices)} points, {len(m.polygons)} faces, open edges {loose}, materials {s.names}, z {np.concatenate(s.V)[:, 2].min():.1f}..{np.concatenate(s.V)[:, 2].max():.1f}'); return o


def tube(path, r, mat, kit, sides=10, closed=False, tile=9.0, flat=None):
    """a round cord along a path (cm); r a number or one per point"""
    P = np.asarray(path, float); n = len(P); t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else unit(np.gradient(P, axis=0)); r = np.broadcast_to(r, n)
    up = np.array([0, 0, 1.0]) if abs(t[0, 2]) < .8 else np.array([0, 1.0, 0]); a = []
    for k in t: up = unit(up - k * (up @ k)); a.append(up)
    a = np.array(a); b = np.cross(t, a); q = np.linspace(0, TAU, sides, endpoint=False)
    V = P[:, None] + r[:, None, None] * (np.cos(q)[None, :, None] * a[:, None] + np.sin(q)[None, :, None] * b[:, None]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    F = [(i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % n) * sides + (j + 1) % sides, ((i + 1) % n) * sides + j) for i in range(n if closed else n - 1) for j in range(sides)]
    if not closed: F += [tuple(range(sides))[::-1], tuple((n - 1) * sides + j for j in range(sides))]
    kit.add(V.reshape(-1, 3), F, np.stack(np.broadcast_arrays(s[:, None], q[None] * r[:, None]), -1).reshape(-1, 2) / tile, mat)


def clip(V, F, g):
    """the part of a triangle mesh where g >= 0, cut cleanly; returns points, triangles and the cut as pairs of points"""
    V, F, new, out, cut = list(map(tuple, V)), np.asarray(F), {}, [], []
    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in new: t = g[a] / (g[a] - g[b]); V.append(tuple(np.array(V[a]) + t * (np.array(V[b]) - np.array(V[a])))); new[k] = len(V) - 1
        return new[k]
    for f in F:
        s = g[f] >= 0
        if s.all(): out.append(tuple(f)); continue
        if not s.any(): continue
        k = int(np.argmax(s)) if s.sum() == 1 else int(np.argmin(s)); a, b, c = f[k], f[(k + 1) % 3], f[(k + 2) % 3]; p, q = mid(a, b), mid(a, c)
        if s.sum() == 1: out.append((a, p, q)); cut.append((p, q))
        else: out += [(p, b, c), (p, c, q)]; cut.append((q, p))
    return np.array(V), np.array(out), cut


def chain(cut, V):
    """the cut edges as one ordered line, the longest one"""
    nx = dict(cut); starts = set(nx) - set(nx.values()) or {next(iter(nx))}; best = []
    for a in starts:
        l = [a]
        while l[-1] in nx and nx[l[-1]] != a: l.append(nx[l[-1]])
        if len(l) > len(best): best = l
    return V[best]


def smooth_line(P, k, closed=False):
    for _ in range(k): P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4 if closed else np.r_[P[:1], (P[:-2] + 2 * P[1:-1] + P[2:]) / 4, P[-1:]]
    return P


def even(P, step, closed=False):
    if closed: P = np.r_[P, P[:1]]
    c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = max(3, round(c[-1] / step)); t = np.linspace(0, c[-1], n + (not closed), endpoint=not closed); return np.stack([np.interp(t, c, P[:, k]) for k in range(P.shape[1])], 1)


# ------------------------------------------------------------------ hat
def hat():
    kit = Kit(); mid = np.array([0, -2.9]); a, bf, bb = 9.25, 10.75, 10.95      # half width, front and back depth of the opening (his head: 16.6 x 19.6, hair on top)
    rim = lambda y: np.interp(y, [mid[1] - bf, mid[1] + bb], [171.9, 167.3])
    def dome(ax, yc, df, db, top, base, e1, e2, nu=220, nv=90):
        """super-ellipsoid standing on its rim; e1 rounds the plan, e2 the profile (small = boxy)"""
        th, ph = np.meshgrid(np.linspace(0, TAU, nu, endpoint=False), np.linspace(0, 1, nv) ** .9 * math.pi / 2, indexing='ij'); p = lambda x, e: np.sign(x) * np.abs(x) ** e
        ring = np.cos(ph) ** e2; y = p(np.sin(th), e1); X = ax * p(np.cos(th), e1) * ring; Y = yc + np.where(y < 0, df, db) * y * ring; z0 = base(Y); return np.stack([X, Y, z0 + (top - z0) * np.sin(ph) ** e2], -1)
    def tri(P):
        n, m = P.shape[:2]; q = grid_faces(n, m, True); return P.reshape(-1, 3), np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    def shell(V, F, t, uv):
        N = np.zeros_like(V); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); [np.add.at(N, F[:, i], fn) for i in range(3)]; N = unit(N + 1e-9); mdl = V.mean(0)
        if np.einsum('ij,ij->i', N, V - mdl).sum() < 0: F, N = F[:, ::-1], -N
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); key = {tuple(x) for x in e.tolist()}; bd = [(p, q) for p, q in e.tolist() if (q, p) not in key]; n = len(V)
        kit.add(np.r_[V, V - N * t], [*map(tuple, F), *map(tuple, F[:, ::-1] + n), *[(q, p, p + n, q + n) for p, q in bd]], np.r_[uv, uv], 'hat_black'); return N
    flat = lambda V: np.c_[np.arctan2(V[:, 0], -(V[:, 1] - mid[1])) * 9.5, V[:, 2]] / TILE['hat_black']
    # tall rear dome, with a raised seam over the middle and one from side to side
    P = dome(8.75, 2.2, 6.4, 5.75, 190.3, rim, .86, .52); V, F = tri(P); seam = .07 * np.exp(-(V[:, 0] / .10) ** 2) - .04 * np.exp(-((np.abs(V[:, 0]) - .26) / .09) ** 2); side = .06 * np.exp(-((V[:, 1] - 1.6) / .11) ** 2) * smooth((V[:, 2] - 176) / 3)
    V = V + unit(V - [0, 2.2, 176]) * (np.where(V[:, 2] > 168.5, seam, 0) + side)[:, None]; shell(V, F, .18, flat(V))
    # low front dome with the band that runs back round the head
    P = dome(a, mid[1], bf, bb, 184.6, rim, .90, .60, 320, 120); V, F = tri(P)
    edge = lambda z: np.interp(z, [170, 174.0, 176.5, 180, 183, 185], [3.6, 2.1, 1.0, -.6, -2.0, -2.6])      # behind this line the front dome ends
    A, B_ = edge(V[:, 2]) - V[:, 1], (rim(V[:, 1]) + 4.3 + .06 * (V[:, 1] - 8)) - V[:, 2]; k = 1.2; g = k * np.logaddexp(A / k, B_ / k) - .25
    V2, F2, cut = clip(V, F, g); shell(V2, F2, .22, flat(V2)); line = chain(cut, V2); closed = np.linalg.norm(line[0] - line[-1]) < 1; line = even(smooth_line(line, 30, closed), .25, closed); tube(line + unit(line - [0, -1, 176]) * .02, .13, 'hat_edge', kit, 8, closed)
    th = np.linspace(0, TAU, 260, endpoint=False); p = lambda x, e: np.sign(x) * np.abs(x) ** e; y = p(np.sin(th), .9); ring = np.c_[a * p(np.cos(th), .9), mid[1] + np.where(y < 0, bf, bb) * y]; ring = np.c_[ring, rim(ring[:, 1])]; tube(even(ring, .25, True) - [0, 0, .02], .15, 'hat_edge', kit, 8, True)
    # wings: gauze on a wire, from the knot behind outwards
    yk, zk = mid[1] + bb + .55, 170.3
    for sg in (-1, 1):
        u = np.linspace(0, 1, 90); L = 20.6; top = np.interp(u, [0, .10, .36, .55, .9, 1], [.75, 1.0, 2.55, 3.05, 3.2, 3.2]); low = np.interp(u, [0, .10, .36, .55, .9, 1], [.75, .95, 2.35, 3.0, 3.35, 3.35])
        c = 1.7; end = np.sqrt(np.clip(1 - np.clip((u * L - (L - c)) / c, 0, 1) ** 2, 0, 1)); top, low = ((q - c) + c * end if True else q for q in (top, low)); top, low = np.maximum(top, .7 * (u < .3)), np.maximum(low, .7 * (u < .3)); from_ = lambda q: np.convolve(np.pad(q, 6, 'edge'), np.ones(13) / 13, 'valid') if False else q
        v = np.linspace(-1, 1, 23); U, W = np.meshgrid(u, v, indexing='ij'); z = np.where(W > 0, W * top[:, None], W * low[:, None]); X = sg * (U * L + .4); Y = yk + .35 + .9 * np.sin(U * math.pi * .5) - 1.6 * U ** 2 + .18 * np.sin(W * 7) * (1 - smooth(U / .4)); Z = zk + z + .5 * U
        P = np.stack([X, Y, Z], -1); q = grid_faces(90, 23); kit.add(P.reshape(-1, 3), q, np.stack([U * L, z], -1).reshape(-1, 2) / 2.2, 'hat_gauze')
        rimw = np.r_[P[:, -1], P[-1, ::-1][1:], P[::-1, 0][1:]]; tube(smooth_line(even(rimw, .22), 3), .17, 'hat_edge', kit, 8)
    # the knot
    th, ph = np.meshgrid(np.linspace(0, TAU, 40, endpoint=False), np.linspace(-math.pi / 2, math.pi / 2, 24), indexing='ij'); p = lambda x, e: np.sign(x) * np.abs(x) ** e; w = 1 + .07 * np.sin(5 * th + 1.2 * ph)
    K = np.stack([1.75 * p(np.cos(ph), .6) * p(np.cos(th), .7) * w, .85 * p(np.cos(ph), .6) * p(np.sin(th), .7) * w, 1.6 * p(np.sin(ph), .75)], -1) + [0, yk + .55, zk]; kit.add(K.reshape(-1, 3), grid_faces(40, 24, True), np.stack([th * 1.4, ph * 1.4], -1).reshape(-1, 2) / TILE['hat_black'], 'hat_black')
    save(kit.make('C3'), 'C3')


# ------------------------------------------------------------------ belt
def robe():
    z = np.load(sew.CACHE / 'C2_sim.npz'); return z['xw'], z['fw']


class Ring:
    """a closed band round the waist; at(s, z) gives a place on it and the way out"""
    def __init__(s, C, N): s.C, s.N = np.r_[C, C[:1]], np.r_[N, N[:1]]; s.c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s.C, axis=0), axis=1))]; s.L = s.c[-1]
    def at(s, t): t = np.mod(t, s.L); return np.stack([np.interp(t, s.c, s.C[:, k]) for k in (0, 1)], -1), unit(np.stack([np.interp(t, s.c, s.N[:, k]) for k in (0, 1)], -1))


def plate(kit, place, w, h, r, lift, thick, bevel, mat, dome=0.0, relief=0.0):
    """a rounded plate w x h; place(u, v) -> point and outward normal"""
    m = 96; q = np.linspace(0, TAU, m, endpoint=False); c, s = np.cos(q), np.sin(q); e = max(.12, min(1, 2 * r / min(w, h))); sx, sy = np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e
    rows = [(1, 0), (1, .55), (1 - .3 * bevel / (h / 2), .86), (1 - bevel / (h / 2), 1)] + [(k, 1 + 1e-6) for k in (.8, .62, .45, .3, .16, .06)]; V, uv = [], []
    for k, t in rows:
        u, v = sx * w / 2 * k, sy * h / 2 * k; P, N = place(u, v); hgt = lift + thick * min(t, 1) + dome * (1 - k ** 2) * (t >= 1); V.append(P + N * (np.broadcast_to(hgt, m))[:, None]); uv.append(np.c_[u / w + .5, v / h + .5])
    P, N = place(np.zeros(1), np.zeros(1)); V.append(P + N * (lift + thick + dome)); uv.append(np.array([[.5, .5]])); n = len(rows); F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)] + [((n - 1) * m + j, (n - 1) * m + (j + 1) % m, n * m) for j in range(m)]; kit.add(np.concatenate(V), F, np.concatenate(uv), mat)


def belt():
    x, f = robe(); zc, half = sew.LAYOUT['C2']['belt'][0], 2.45; trunk = x[(np.abs(x[:, 2] - zc) < half) & (np.abs(x[:, 0]) < 23)]; trunk = trunk[np.linalg.norm(trunk[:, :2] - np.median(trunk[:, :2], 0), axis=1) < 25]
    C, N = circle(trunk[:, :2], 600, .12); k = np.argmin(np.where(C[:, 1] < 0, np.abs(C[:, 0]), 99)); R = Ring(np.roll(C, -k, 0), np.roll(N, -k, 0)); log(f'belt {R.L:.1f} cm round'); kit = Kit()
    n = 520; s = np.linspace(0, R.L, n, endpoint=False); prof = [(-half, 0), (-half, .16), (-half + .08, .27), (-half + .22, .30), (-half + .34, .24), (-half + .5, .24)] + [(v, .24) for v in np.linspace(-half + .8, half - .8, 9)] + [(half - .5, .24), (half - .34, .24), (half - .22, .30), (half - .08, .27), (half, .16), (half, 0)]
    c, nr = R.at(s); G = np.stack([np.c_[c + nr * (o + .012 * wave(s, 3, 4.0))[:, None], np.full(n, zc + v)] for v, o in prof], 1); uv = np.stack(np.broadcast_arrays(s[:, None], np.array([v for v, _ in prof])[None]), -1) / TILE['leather_brown']; fc = grid_faces(n, len(prof), True); kit.add(G.reshape(-1, 3), fc, uv.reshape(-1, 2), 'leather_brown')
    def on(s0, z0=0.0):
        def place(u, v): p, q = R.at(s0 + np.asarray(u, float)); return np.c_[p, zc + z0 + v], np.c_[q, np.zeros(len(p))]
        return place
    plate(kit, on(0), 6.4, 4.5, .35, .20, .22, .10, 'gold'); plate(kit, on(0), 5.7, 3.8, .25, .38, .22, .16, 'jade', .05)
    for sg in (-1, 1): plate(kit, on(sg * 4.35), 1.5, 4.3, .2, .20, .24, .10, 'gold')
    room = R.L - 2 * 6.3; m = 2 * int(room / 6.3 / 2) + 1; at = np.linspace(8.9, R.L - 8.9, m)
    for a in at: plate(kit, on(a), 4.1, 4.2, 1.15, .20, .20, .10, 'gold'); plate(kit, on(a), 3.55, 3.65, 1.0, .36, .20, .16, 'jade', .06)
    # hanging straps, laid on the skirt of the robe
    tree = bvhtree.BVHTree.FromPolygons(x.tolist(), f.tolist())
    for sg in (-1, 1):
        for front in (True, False):
            c0 = min(np.linspace(0, R.L, 2000), key=lambda t: abs(R.at(np.array([t]))[0][0, 0] - sg * 13.0) + (99 if (R.at(np.array([t]))[0][0, 1] < 0) != front else 0)); (p,), (q,) = R.at(np.array([c0])); q3 = np.r_[q, 0]; t3 = np.array([-q[1], q[0], 0.0]); L, w = 17.0, 3.1; zs = np.linspace(0, L, 70); out = np.zeros(70)
            for i, d in enumerate(zs):
                best = 0
                for u in (-w / 2, 0, w / 2):
                    h = tree.ray_cast((np.r_[p, zc - half + .4 - d] + t3 * u + q3 * 14).tolist(), (-q3).tolist(), 26)
                    if h[0] is not None: best = max(best, (np.array(h[0]) - np.r_[p, h[0][2]]) @ q3)
                out[i] = best
            out = np.maximum.accumulate(np.r_[.05, out[1:]]); out = np.convolve(np.pad(out, 8, 'edge'), np.ones(17) / 17, 'valid') + .10; sway = .25 * sg * np.sin(zs / L * 2.2)
            u = np.linspace(-1, 1, 15); taper = np.where(zs > L - w / 2, np.sqrt(np.clip(1 - ((zs - (L - w / 2)) / (w / 2)) ** 2, 0, 1)), 1.0)
            for part, (z0, z1), th, mat, grow in (('strap', (0, L - 4.6), .17, 'leather_brown', 0), ('tip', (L - 5.0, L), .30, 'gold', .06)):
                k = (zs >= z0) & (zs <= z1); zz, oo, sw, tp = zs[k], out[k], sway[k], taper[k]; o_, u_ = np.meshgrid(oo, u, indexing='ij'); W = (w / 2 + grow) * tp[:, None] * u_; edge = np.sqrt(np.clip(1 - np.abs(u_) ** 14, 0, 1)); ends_ = np.ones(len(zz)); ends_[[0, -1]] = .02
                base = np.r_[p, zc - half + .4] + t3 * (W + sw[:, None])[..., None] - np.array([0, 0, 1.0]) * zz[:, None, None]; A, B_ = base + q3 * (o_ + th * edge * ends_[:, None])[..., None], base + q3 * (o_ - .02)[..., None]; g = grid_faces(len(zz), 15); uvs = np.stack([(u_ + 1) / 2, np.broadcast_to(((zz - z0) / (z1 - z0))[:, None], u_.shape)], -1) if mat == 'gold' else np.stack([W, np.broadcast_to(zz[:, None], W.shape)], -1) / 14
                a_, b_ = len(zz), 15; idx = lambda i, j: i * b_ + j; rim = [(idx(i, 0), idx(i + 1, 0), idx(i + 1, 0) + a_ * b_, idx(i, 0) + a_ * b_) for i in range(a_ - 1)] + [(idx(i + 1, b_ - 1), idx(i, b_ - 1), idx(i, b_ - 1) + a_ * b_, idx(i + 1, b_ - 1) + a_ * b_) for i in range(a_ - 1)]
                kit.add(np.r_[A.reshape(-1, 3), B_.reshape(-1, 3)], [*map(tuple, g), *map(tuple, g[:, ::-1] + a_ * b_), *rim], np.r_[uvs.reshape(-1, 2), uvs.reshape(-1, 2)], mat)
            i = int(np.argmin(np.abs(zs - 4.2))); cp = np.r_[p, zc - half + .4 - zs[i]] + t3 * sway[i]
            plate(kit, lambda u, v: (cp + t3 * np.asarray(u)[:, None] + np.array([0, 0, 1.0]) * np.asarray(v)[:, None], np.broadcast_to(q3, (len(u), 3))), 1.5, 1.6, .75, out[i] + .12, .16, .2, 'gold', .12)
    save(kit.make('C4'), 'C4')


# ------------------------------------------------------------------ boots
def boots():
    v, f = sew.read_bin(sew.MH / 'Kelvin_rest.bin'); v = v * [1, -1, 1]; top = 35.0; kit = Kit()
    an = math.atan2(1.8, 15.3); ax, sd, heel = np.array([math.sin(an), -math.cos(an), 0]), np.array([math.cos(an), math.sin(an), 0]), np.array([14.6, 0, 0])      # along his left foot, outwards, ankle
    leg = f[(v[f][:, :, 0] > 0).all(1) & (v[f][:, :, 2] < top + 2).all(1)]; q = v[np.unique(leg)] - heel; A, S, Z = q @ ax, q @ sd, q[:, 2]
    low = Z < 6; log(f'his foot from {A[low].min():.1f} to {A[low].max():.1f} along, {S[low].min():.1f} to {S[low].max():.1f} across')
    a = np.linspace(A.min() - .8, A[low].max() + 3.4, 60); lo, hi = a[0], a[-1]
    def span(c, w=1.1): m = low & (np.abs(A - c) < w); return (S[m].min(), S[m].max(), Z[m].max()) if m.any() else (np.nan,) * 3
    M = np.array([span(c) for c in a]); ok = ~np.isnan(M[:, 0]); M = np.stack([np.interp(a, a[ok], M[ok, k]) for k in range(3)], 1); u = (a - lo) / (hi - lo)
    toe = np.sqrt(np.clip(1 - np.clip((u - .62) / .385, 0, 1) ** 2.4, 0, 1)); back = np.sqrt(np.clip(1 - np.clip((.13 - u) / .135, 0, 1) ** 2, 0, 1)); mid_, wid = (M[:, 0] + M[:, 1]) / 2, (M[:, 1] - M[:, 0]) / 2 + .55; k = np.ones(9) / 9
    mid_, wid = (np.convolve(np.pad(x, 4, 'edge'), k, 'valid') for x in (mid_, wid)); wid = np.minimum(wid, np.interp(u, [0, .15, .4, .62, .8, 1], [4.1, 4.3, 5.2, 6.3, 6.3, 6.3])); half = np.maximum(wid * np.minimum(toe, back), .25)
    rise = 4.2 * smooth((u - .74) / .32) ** 1.5 + .25 * smooth((.1 - u) / .1); hgt = np.interp(a, [lo, -3, 3, 7, 10, 13, 17, 21, hi - 2.5, hi], [6.5, 9.5, 9.6, 8.2, 6.9, 6.0, 4.9, 4.4, 3.2, 1.8])
    def loft(low_, high, wide, e, mat, tile, mirror):
        m = 48; t = np.linspace(0, TAU, m, endpoint=False); p = lambda x: np.sign(x) * np.abs(x) ** e; V = []
        for i in range(len(a)): c = heel + ax * a[i] + sd * mid_[i]; V.append(c + sd * (p(np.cos(t)) * wide[i])[:, None] + np.array([0, 0, 1.0]) * ((low_[i] + high[i]) / 2 + p(np.sin(t)) * (high[i] - low_[i]) / 2)[:, None])
        V = np.array(V); F = [tuple(x) for x in grid_faces(len(a), m)] + [(i * m + m - 1, i * m, (i + 1) * m, (i + 1) * m + m - 1)[::-1] for i in range(len(a) - 1)] + [tuple(range(m)), tuple((len(a) - 1) * m + j for j in range(m))[::-1]]; return V.reshape(-1, 3), F
    # upper: foot last and shank in one skin, smoothed, a little larger than the leg
    lastV, lastF = loft(rise - .1, rise * .9 + hgt, half, .8, None, 1, 1); o1 = sew.new_obj('last', lastV, lastF)
    rows = []; t = np.linspace(0, TAU, 64, endpoint=False)
    for z in np.linspace(7, top, 42):
        m = np.abs(q[:, 2] - z) < 1.0; pts = q[m & (A < 9) | (m & (q[:, 2] > 14))][:, :2] + heel[:2]; c = (pts.min(0) + pts.max(0)) / 2; r = (pts.max(0) - pts.min(0)) / 2 + .75; r = np.maximum(r, np.interp(z, [7, 14, 24, top], [[4.6, 5.6], [5.2, 5.7], [6.1, 6.4], [6.9, 7.1]][0][0] if False else [4.6, 5.2, 6.1, 6.7])); rows.append(np.c_[c[0] + r[0] * np.cos(t), c[1] + r[1] * np.sin(t), np.full(64, z)])
    G = np.array(rows); F = [tuple(x) for x in grid_faces(42, 64)] + [(i * 64 + 63, i * 64, (i + 1) * 64, (i + 1) * 64 + 63)[::-1] for i in range(41)] + [tuple(range(64)), tuple(41 * 64 + j for j in range(64))[::-1]]; o2 = sew.new_obj('shank', G.reshape(-1, 3), F)
    for o in (o1, o2):
        b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
    with bpy.context.temp_override(active_object=o1, selected_editable_objects=[o1, o2], object=o1): bpy.ops.object.join()
    r = o1.modifiers.new('r', 'REMESH'); r.mode, r.voxel_size = 'VOXEL', .32; s = o1.modifiers.new('s', 'SMOOTH'); s.factor, s.iterations = .5, 26; o1.modifiers.new('t', 'TRIANGULATE'); me = o1.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    V = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float); F = np.empty(len(me.polygons) * 3, 'i'); me.polygons.foreach_get('vertices', F); F = F.reshape(-1, 3); bpy.data.objects.remove(o1)
    F = F[sew.component(len(V), F, V[:, 2].argmax())[F[:, 0]]]; ids = np.unique(F); re = np.full(len(V), -1); re[ids] = np.arange(len(ids)); V, F = V[ids], re[F]
    skin = bvhtree.BVHTree.FromPolygons(v.tolist(), leg.tolist())
    def nrm(V): N = np.zeros_like(V); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); [np.add.at(N, F[:, i], n) for i in range(3)]; return unit(N)
    N = nrm(V); N = -N if np.einsum('ij,ij->i', N, V - V.mean(0)).sum() < 0 else N; E = sew.edges_of(F)[0]; deg = np.bincount(E.ravel(), minlength=len(V))
    for _ in range(3):                                          # nowhere closer than .35 cm to his skin
        need = np.zeros(len(V))
        for i, p in enumerate(V):
            h = skin.find_nearest(p.tolist(), 3)
            if h[0] is not None and p[2] < top - .5: need[i] = max(0, .4 - (p - np.array(h[0])) @ np.array(h[1]))
        for _ in range(14): need = np.maximum(need, .97 * (np.bincount(E[:, 0], need[E[:, 1]], len(V)) + np.bincount(E[:, 1], need[E[:, 0]], len(V))) / deg)
        V = V + N * need[:, None]
    # folds at the ankle, a seam down the middle of the shaft and round the foot
    th = np.arctan2(V[:, 1] - 0, V[:, 0] - 14.6); fold = sum(w * np.sin((V[:, 2] + k1 * np.sin(th + p1)) * TAU / lam + p2) for w, k1, p1, lam, p2 in ((.5, 1.6, .4, 4.6, .3), (.35, 2.1, 2.2, 3.1, 1.9), (.25, 1.2, 4.0, 2.2, .7))); amp = .30 * np.exp(-((V[:, 2] - 13) / 5.0) ** 2) + .07 * smooth((V[:, 2] - 15) / 6); B_ = (V - heel) @ ax
    seam = .055 * np.exp(-(((V - heel) @ sd - np.interp(V[:, 2], [5, 14, 35], [0, 0, 0])) / .12) ** 2) * (V[:, 2] > 5); welt = .06 * np.exp(-((V[:, 2] - (7.4 - .10 * B_)) / .13) ** 2) * (B_ > -9); V = V + N * (amp * np.maximum(fold, -.45) + seam + welt)[:, None]
    lip = .10 * np.exp(-((V[:, 2] - (top - .9)) / .25) ** 2); V = V + N * lip[:, None]
    uvb = np.c_[th * 5.5, V[:, 2] + .4 * B_] / TILE['leather_black']; sv, sf = loft(rise - 2.2 + .9 * smooth((u - .8) / .2), rise + .5, half + .42, .55, None, 1, 1); a_ = np.repeat(a, 48)
    for sg in (1, -1):
        m = np.array([sg, 1, 1]); kit.add(V * m, F if sg > 0 else F[:, ::-1], uvb, 'leather_black'); kit.add(sv * m, sf if sg > 0 else [x[::-1] for x in sf], np.c_[a_, sv[:, 2]] / 14, 'sole_white')
    o = kit.make('C5'); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free(); save(o, 'C5')


# ------------------------------------------------------------------ what lies on the robe
class Robe:
    """the finished surface of the robe over its flat pattern: at(piece, points) -> outer face and normal"""
    def __init__(s):
        s.G = sew.Garment('C', 'C2', sew.QUALITY['mid']); s.Z = dict(np.load(sew.CACHE / 'C2_sim.npz')); s.S = sew.Skin(s.G, s.Z)
    def at(s, k, P, over=None):
        """over: a second layer that bridges the ditches of the seams, so many cm above the cloth"""
        X, N = s.S.at(k, P); o, _, m, _ = sew.profile(s.G, k, P); o = o if over is None else np.maximum(o, sew.SINGLE / 2 + .022) + over; return X + N * (o + m)[:, None], N
    def body(s, P, over=None):
        """points of the whole trunk: his left half x > 0, his right half x < 0; also tells which lie on the cloth"""
        X, N, ok = np.zeros((len(P), 3)), np.zeros((len(P), 3)), np.zeros(len(P), bool)
        for c, m in (('L', P[:, 0] >= 0), ('R', P[:, 0] < 0)):
            k = f'C2_body:{c}'
            if m.any(): X[m], N[m] = s.at(k, P[m], over); ok[m] = sew.inside(P[m] + [1e-4 if c == 'L' else -1e-4, 0], s.G.P[k].o)
        return X, N, ok


def gold():
    R, kit = Robe(), Kit(); L = 135.0
    def patch(pic, get, mid, up, w, h, flip=False, step_=.2):
        nu, nv = int(w / step_) + 1, int(h / step_) + 1; u, v = np.meshgrid(np.linspace(-.5, .5, nu), np.linspace(-.5, .5, nv), indexing='ij'); up = np.array(up, float); rt = np.array([up[1], -up[0]]); P = np.array(mid) + (u * w).reshape(-1, 1) * rt + (v * h).reshape(-1, 1) * up; X, N, ok = get(P, .06); F = grid_faces(nu, nv); F = F[ok[F].all(1)]
        V = X; a = V[F]
        if np.einsum('ij,ij->i', np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), N[F[:, 0]]).sum() < 0: F = F[:, ::-1]
        ids = np.unique(F); re = np.full(len(V), -1); re[ids] = np.arange(len(ids)); uv = np.stack([(-u if flip else u) + .5, v + .5], -1).reshape(-1, 2); kit.add(V[ids], re[F], uv[ids], 'gold_' + pic); log(pic, 'patch', len(F), 'faces')
    patch('chest', R.body, (0, -30.5), (0, 1), 27, 27); patch('chest', R.body, (0, 23.0), (0, -1), 27, 27)
    for sg in (1, -1): patch('shoulder', R.body, (sg * 29.0, 0), (-sg, 0), 21, 21, flip=sg < 0)
    patch('hem', R.body, (0, -(L - 32.5)), (0, 1), 72, 19.6); patch('hem', R.body, (0, 132.0 - 32.5), (0, -1), 72, 19.6)
    for c, sg in (('L', 1), ('R', -1)):
        k = f'C2_sleeve:{c}'
        for y in (-1, 1): patch('cuff', lambda P, over: (*R.at(k, P, over), sew.inside(P, R.G.P[k].o)), (sg * 26.3, y * 17.9), (-sg, 0), 35.8, 10.6)
    x, fw = robe(); tree = bvhtree.BVHTree.FromPolygons(x.tolist(), fw.tolist())      # in the small creases of the armholes the layer is lifted clear of the cloth
    for V in kit.V:
        for i, p in enumerate(V):
            for _ in range(3):
                q, n, j, d = tree.find_nearest(p.tolist(), 2.0); s_ = float((p - np.array(q)) @ np.array(n)) if q is not None else 1
                if s_ >= .09: break
                p = p + np.array(n) * (.10 - s_)
            V[i] = p
    save(kit.make('C6', weld=0), 'C6')


def trim():
    """the front flap closes at his right: a doubled edge from the round collar to the armpit, with three knotted buttons"""
    R, kit = Robe(), Kit(); c = np.array([[-10.6, -5.6], [-15.5, -9.5], [-21.5, -19.5], [-28.2, -32.6]]); t = np.linspace(0, 1, 400)[:, None]; path = even((1 - t) ** 3 * c[0] + 3 * (1 - t) ** 2 * t * c[1] + 3 * (1 - t) * t ** 2 * c[2] + t ** 3 * c[3], .25); d = unit(np.gradient(path, axis=0)); inn = np.stack([-d[:, 1], d[:, 0]], -1); inn *= np.sign((inn @ np.array([1.0, 0])).sum())
    rows_ = [(0, .0), (0, .13), (.03, .17), (.10, .185), (.5, .17), (.95, .15), (1.02, .11), (1.09, .15), (1.6, .11), (2.2, .05), (2.6, 0)]; G, uv = [], []
    for w, h in rows_: P = path + inn * w; X, N, _ = R.body(P); G.append(X + N * (h - .004)); uv.append(P / 28.0)
    G = np.stack(G, 1); F = grid_faces(len(path), len(rows_)); X, N, _ = R.body(path); a = G.reshape(-1, 3)[F]; F = F[:, ::-1] if np.einsum('ij,ij->i', np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), np.repeat(N[:-1], len(rows_) - 1, 0)).sum() < 0 else F; kit.add(G.reshape(-1, 3), F, np.stack(uv, 1).reshape(-1, 2), 'robe_red')
    def button(p, along):
        """a ball knot on a doubled cord: loop to one side, two tails to the other"""
        p, along = np.array(p, float), unit(np.array(along, float)); side = np.array([-along[1], along[0]])
        for sg, L in ((1, 2.3), (-1, 2.3)):
            q = np.concatenate([[[u, .17] for u in np.linspace(L, .35, 14)], [[.35 * math.cos(a) * .6, .17 + 0 * a] for a in ()], [[u, -.17] for u in np.linspace(.35, L, 14)]]) if False else np.r_[np.c_[np.linspace(.2, L, 16), np.full(16, .16)], np.c_[L + .16 * np.sin(np.linspace(0, math.pi, 7)[1:-1]), .16 * np.cos(np.linspace(0, math.pi, 7)[1:-1])], np.c_[np.linspace(L, .2, 16), np.full(16, -.16)]]
            P = p + sg * q[:, :1] * along + q[:, 1:] * side; X, N, _ = R.body(P); tube(X + N * .30, .13, 'robe_red', kit, 8, tile=28.0)
        X, N, _ = R.body(p[None]); X, N = X[0] + N[0] * .62, N[0]; e = unit(np.cross(N, [0, 0, 1.0])); f = np.cross(N, e); th, ph = np.meshgrid(np.linspace(0, TAU, 32, endpoint=False), np.linspace(-math.pi / 2, math.pi / 2, 20), indexing='ij'); r = .50 * (1 + .07 * np.sin(3 * th + 4 * ph) + .05 * np.sin(5 * th - 3 * ph)); V = X + (r * np.cos(ph) * np.cos(th))[..., None] * e + (r * np.cos(ph) * np.sin(th))[..., None] * f + (r * np.sin(ph) * .85)[..., None] * N; kit.add(V.reshape(-1, 3), grid_faces(32, 20, True), np.stack([th, ph], -1).reshape(-1, 2) * .02, 'robe_red')
    button((-9.6, -4.3), (-.55, .84)); i = int(.42 * len(path)); button(path[i], inn[i]); button(path[-6], inn[-6]); save(kit.make('C7'), 'C7')


def tuck(V, f, gap, reach=4.0, keep=None):
    """points of a layer underneath are pushed inwards until they lie gap cm below the robe; f: its triangles, to spread the push softly"""
    x, fw = robe(); tree = bvhtree.BVHTree.FromPolygons(x.tolist(), fw.tolist()); e, c = sew.edges_of(fw); rim = np.zeros(len(x), bool); rim[np.unique(e[c == 1])] = True; E = sew.edges_of(f)[0]; deg = np.maximum(np.bincount(E.ravel(), minlength=len(V)), 1); V = V.copy(); body = sew.load_body(); skin = bvhtree.BVHTree.FromPolygons(sew.pose(body, 0).tolist(), body['f'].tolist())
    for turn in range(5):
        need, dirs, n_ = np.zeros(len(V)), np.zeros((len(V), 3)), 0
        for i, p in enumerate(V):
            if keep is not None and not keep[i]: continue
            q, n, j, d = tree.find_nearest(p.tolist(), reach)
            if q is None: continue
            s = float((p - np.array(q)) @ np.array(n)); at_rim = rim[fw[j]].any()
            if s > -gap and not (at_rim and d > 1.2): need[i] = s + gap; dirs[i] = -np.array(n); n_ += 1
        log(f'under the robe: {n_} of {len(V)} points closer than {gap} cm or outside, worst {max(need.max() - gap, 0):.2f} cm outside')
        if n_ < 3: break
        for _ in range(10): b = (np.bincount(E[:, 0], need[E[:, 1]], len(V)) + np.bincount(E[:, 1], need[E[:, 0]], len(V))) / deg; k = need < .9 * b; dirs = np.where((need[:, None] > 0), dirs, 0); g = np.stack([np.bincount(E[:, 0], dirs[E[:, 1], c_], len(V)) + np.bincount(E[:, 1], dirs[E[:, 0], c_], len(V)) for c_ in range(3)], 1); dirs = np.where((need[:, None] > 0), dirs, unit(g + 1e-9)); need = np.maximum(need, .9 * b)
        V += dirs * need[:, None]
    return V


def clear(V, gap):
    """points closer than gap cm to his skin, or in it, are lifted off it: at the neck the robe leaves the white collar little room"""
    v, f = [np.concatenate(x) for x in zip(*[(a, b + n) for (a, b), n in ((skin('_rest'), 0), (skin('_head'), len(skin('_rest')[0])))])]; t = bvhtree.BVHTree.FromPolygons(v.tolist(), f.tolist()); V = V.copy(); k = 0
    for i, p in enumerate(V):
        for _ in range(3):
            q, n, j, d = t.find_nearest(p.tolist(), 3.0); s = float((p - np.array(q)) @ np.array(n)) if q is not None else 9
            if s >= gap: break
            p = p + np.array(n) * (gap + .01 - s); k += 1
        V[i] = p
    log('lifted off the skin', k); return V
def skin(tag):
    v, f = sew.read_bin(sew.MH / f'Kelvin{tag}.bin'); f = f[(f < 24049).all(1)] if tag == '_head' else f; v = v * [1, -1, 1]; a = v[f]; return v, f if np.einsum('ij,ij->i', a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() > 0 else f[:, ::-1]


def skirt():
    """before the detail stage of C1: the white skirt is tucked under the robe that was draped over a smoothed copy of it"""
    p = sew.CACHE / 'C1_sim.npz'; z = dict(np.load(p)); z['xw'] = tuck(z['xw'], z['fw'], .45); z['v'] = z['xw'][z['grp']]; np.savez_compressed(p, **z)


def white():
    """collar and cuffs of the jacket B3 in white; the rest of it is hidden and left out"""
    with bpy.data.libraries.load(str(sew.OUT / 'B3.blend')) as (a, b): b.objects = ['B3']
    m = b.objects[0].data; V = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float) * 100; m.calc_loop_triangles(); F = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', F); F = F.reshape(-1, 3); lo = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('loops', lo); U = np.empty(len(m.loops) * 2, 'f'); m.uv_layers['weave'].data.foreach_get('uv', U); uv = np.zeros((len(V), 2)); uv[F.ravel()] = U.reshape(-1, 2)[lo]
    B = sew.load_body(); kit = Kit(); near = np.linalg.norm(V[:, :2] - B['j_neck_01'][:2], axis=1); part = [(((V[:, 2] > 139) & (near < 14.5)), 0)]
    for s in 'lr': L_, H_ = B[f'j_lowerarm_{s}'], B[f'j_hand_{s}']; d = unit(H_ - L_); t = (V - L_) @ d; far = np.linalg.norm(V - L_ - t[:, None] * d, axis=1); part.append(((t > np.linalg.norm(H_ - L_) - 8.0) & (far < 22) & (np.sign(V[:, 0]) == np.sign(L_[0])), d * 1.6))
    for k, shift in part:
        f = F[k[F].all(1)]; ids = np.unique(f); re = np.full(len(V), -1); re[ids] = np.arange(len(ids)); W = clear(tuck(V[ids] + shift, re[f], .24), .13); kit.add(W, re[f], uv[ids], 'under_white')
    save(kit.make('C0', weld=0), 'C0')


if __name__ == '__main__':
    todo = arg('--make', 'hat,belt,boots,gold,trim,white').split(',')
    for k in todo:
        bpy.ops.wm.read_factory_settings(use_empty=True); globals()[k]()
