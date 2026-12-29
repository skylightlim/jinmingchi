"""refit.py: moves the finished red robe (C0 to C7) from Kelvin onto another of Epic's men, folds and embroidery included; no new sewing. Every MetaHuman body has the same points, so point for point the difference of the two bodies says how far the cloth has to move.
  blender -b --factory-startup -t 8 -P clothes/refit.py -- Bo          -> clothes/out/C0_Bo.blend, .fbx ... C7_Bo          (about 1 minute)
  ... -- Bo drape    -> only clothes/out/cache/Bo/C2_sim.npz and C2_sim_draft.npz, the robe's drape on him, for row_sim.py; the finished clothes stay as they are
Needs metahuman/out/Bo_rest.bin, Bo_head.bin (metahuman/jobs/body.py with "preset": "Bo", "tag": "Bo")."""
import sys; from pathlib import Path
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
sys.path.insert(0, str(Path(__file__).resolve().parent)); import sew
WHO = sys.argv[sys.argv.index('--') + 1]; DRAPE = 'drape' in sys.argv; bpy.ops.wm.read_factory_settings(use_empty=True); smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def person(n):
    b, h = (sew.read_bin(sew.MH / f'{n}{t}.bin')[0] * [1, -1, 1] for t in ('_rest', '_head')); return b, h[:24049]
(kb, kh), (nb, nh) = person('Kelvin'), person(WHO); assert len(kb) == len(nb) and len(kh) == len(nh), 'the two bodies have different points'
K, N = np.r_[kb, kh], np.r_[nb, nh]; hip = (np.abs(kb[:, 0]) < 25) & (np.abs(kb[:, 2] - 94) < 3); print('size', WHO, 'against Kelvin: height', (nh[:, 2].max() - kh[:, 2].max()).round(1), 'hip width', np.ptp(kb[hip, 0]).round(1), '->', np.ptp(nb[hip, 0]).round(1), flush=True)
_, keep = np.unique(np.round(K / 2.2).astype(int), axis=0, return_index=True); P, D = K[keep], (N - K)[keep]; arm = ((np.abs(P[:, 0]) > 21) & (P[:, 2] > 60) & (P[:, 2] < 150)).astype(float); print(len(P), 'guide points')


def field(X):
    """how far the body moved, near X: near points count most, farther from the body it evens out"""
    out, side = np.empty_like(X), np.empty(len(X)); PP = (P ** 2).sum(1)
    for i in range(0, len(X), 4000): x = X[i:i + 4000]; d2 = np.maximum((x ** 2).sum(1)[:, None] + PP - 2 * x @ P.T, 0); m = d2.min(1); s = 2.5 + .35 * np.sqrt(m); w = np.exp(-(d2 - m[:, None]) / (2 * s[:, None] ** 2)); w /= w.sum(1, keepdims=True); out[i:i + 4000] = w @ D; side[i:i + 4000] = w @ arm
    return out, side


H = 2.5; lo, hi = np.array([-82., -48, -4]), np.array([82., 48, 212]); n = np.ceil((hi - lo) / H).astype(int) + 1; G = np.stack(np.meshgrid(*[l + np.arange(k) * H for l, k in zip(lo, n)], indexing='ij'), -1).reshape(-1, 3); F, A = field(G); F = np.c_[F, A].reshape(*n, 4); print('field ready', n, flush=True)


def look(X):
    q = np.clip((X - lo) / H, 0, n - 1.001); i = q.astype(int); f = q - i; r = 0
    for c in range(8): o = np.array([c >> 2 & 1, c >> 1 & 1, c & 1]); j = i + o; r = r + F[j[:, 0], j[:, 1], j[:, 2]] * np.prod(np.where(o, f, 1 - f), 1)[:, None]
    return r[:, :3], r[:, 3]


def cloth(X):
    """below the hip the skirt hangs from the hip, it does not follow the legs; the sleeves follow the arms"""
    d, a = look(X); z0 = 95.; c = np.array([0., 1.]); v = X[:, :2] - c; r = np.linalg.norm(v, axis=1); u = v / np.maximum(r, 1e-6)[:, None]; ring = np.c_[c + u * [[19, 14]], np.full(len(X), z0)]; h, _ = look(ring); t = smooth(z0 + 2, z0 - 22, X[:, 2]) * (1 - smooth(.25, .75, a)); s = np.c_[h[:, :2], h[:, 2] * np.clip(X[:, 2] / z0, 0, 1)]; return X + d + (s - d) * t[:, None]


def stiff(X, A_, B_, more):
    """a hard thing is only made larger and moved"""
    a, b = A_.mean(0), B_.mean(0); k = ((A_ - a) * (B_ - b)).sum(0) / ((A_ - a) ** 2).sum(0) * more; print('   larger by', k.round(3)); return b + (X - a) * k


def points(m): v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', v); return v.reshape(-1, 3).astype(float) * 100
def body_tree(b, h):
    t = []
    for n, v in (('_rest', b), ('_head', h)): f = sew.read_bin(sew.MH / f'Kelvin{n}.bin')[1]; f = f[(f < len(v)).all(1)]; a = v[f]; t.append((v, f if np.einsum('ij,ij->i', a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() > 0 else f[:, ::-1]))
    return BVHTree.FromPolygons(np.r_[t[0][0], t[1][0]].tolist(), np.r_[t[0][1], t[1][1] + len(t[0][0])].tolist())
TK, TN = body_tree(kb, kh), body_tree(nb, nh)
def away(T, X, reach):
    """signed distance to the skin and its direction"""
    d, n = np.full(len(X), reach), np.zeros_like(X)
    for i, p in enumerate(X.tolist()):
        q = T.find_nearest(p, reach)
        if q[0] is not None: n[i] = q[1]; d[i] = (X[i] - np.array(q[0])) @ n[i]
    return d, n
def evened(X, f, r, k):
    e = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, ::2]], 1), axis=0); c = np.bincount(e.ravel(), minlength=len(X)) + 1e-9
    for _ in range(k): s = np.stack([np.bincount(e[:, 0], r[e[:, 1], i], len(X)) + np.bincount(e[:, 1], r[e[:, 0], i], len(X)) for i in range(3)], 1) / c[:, None]; r = np.where((np.linalg.norm(s, axis=1) > np.linalg.norm(r, axis=1))[:, None], s, .5 * (s + r))
    return r
def free(old, X, f, most=1.0):
    """push the cloth out until it lies as far from his skin as it did from Kelvin's (counted up to `most` cm)"""
    want = np.clip(away(TK, old, 4.)[0], .12, most); X0 = X.copy()
    for k in range(6):
        d, n = away(TN, X, 4.); short = np.clip(want - d, 0, 4); print('     pushed', (short > .05).sum(), 'of', len(X), 'points, most', short.max().round(2), flush=True)
        if (short > .05).mean() < .0005: break
        X = X + evened(X, f, n * short[:, None] * 1.1, 6)
    return X - X0


SKIRT = None                                                                                      # how far the robe itself was pushed: all that lies on it or under it goes along
def along(X):
    P_, D_, t = SKIRT; out = np.empty_like(X)
    for i, p in enumerate(X.tolist()): q = t.find_n(p, 4); w = np.array([1 / (h[2] + .05) for h in q]); out[i] = (w[:, None] * D_[[h[1] for h in q]]).sum(0) / w.sum()
    return out
def faces(m): m.calc_loop_triangles(); f = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get('vertices', f); return f.reshape(-1, 3)


for g in ('C2',) if DRAPE else ('C2', 'C1', 'C0', 'C3', 'C4', 'C5', 'C6', 'C7'):
    with bpy.data.libraries.load(str(sew.OUT / f'{g}.blend')) as (a, b): b.objects = list(a.objects)
    made = sorted((o for o in b.objects if o), key=lambda o: not o.name.endswith('_sim')); bpy.ops.object.select_all(action='DESELECT')
    for o in made:
        bpy.context.scene.collection.objects.link(o); m = o.data; X = points(m); old = X.copy()
        if g == 'C3': s = kh[:, 2] > 170; X = stiff(X, kh[s], nh[s], 1.035)
        elif g == 'C5':
            X[:, :2] += look(old)[0][:, :2]                                                       # the boot follows his foot point for point; its height is only scaled, so the sole stays flat
            for sg in (1, -1): s, q = (kb[:, 2] < 32) & (kb[:, 0] * sg > 0), old[:, 0] * sg > 0; X[q, 2] = stiff(old[q], kb[s], nb[s], 1.)[:, 2]; c = X[q, :2].mean(0); X[q, :2] = c + (X[q, :2] - c) * (1.02 + .07 * smooth(7, 2, old[q, 2]) + .03 * smooth(20, 30, old[q, 2]))[:, None]
            X[:, 2] += old[:, 2].min() - X[:, 2].min()
        else:
            X = cloth(X)
            if o.name == 'C2_sim':
                add = free(old, X, faces(m)); t = KDTree(len(old)); [t.insert(p, i) for i, p in enumerate(old.tolist())]; t.balance(); SKIRT = old, add, t; X = X + add
                if DRAPE:
                    (sew.OUT / 'cache' / WHO).mkdir(parents=True, exist_ok=True)
                    for n_ in ('C2_sim', 'C2_sim_draft'): z = dict(np.load(sew.OUT / 'cache/Kelvin' / f'{n_}.npz')); x = z['xw'].astype(float); z['xw'] = cloth(x) + along(x); np.savez_compressed(sew.OUT / 'cache' / WHO / f'{n_}.npz', **z); print('drape', n_, len(x), 'points, moved', np.linalg.norm(z['xw'] - x, axis=1).mean().round(1), 'cm')
                    sys.exit()
            else: X = X + along(old)
            if g == 'C0': X = X + free(old, X, faces(m), .5)
        m.vertices.foreach_set('co', (X / 100).astype(np.float32).ravel()); m.update(); o.name = o.name.replace(g, f'{g}_{WHO}'); m.name = o.name; o.select_set(not o.name.endswith('_sim')); bpy.context.view_layer.objects.active = o; print(o.name, len(X), 'points, moved', np.linalg.norm(X - old, axis=1).mean().round(1), 'cm, width', np.ptp(old[:, 0]).round(1), '->', np.ptp(X[:, 0]).round(1), 'height', old[:, 2].min().round(1), old[:, 2].max().round(1), '->', X[:, 2].min().round(1), X[:, 2].max().round(1), flush=True)
    bpy.data.libraries.write(str(sew.OUT / f'{g}_{WHO}.blend'), set(made), fake_user=True); bpy.ops.export_scene.fbx(filepath=str(sew.OUT / f'{g}_{WHO}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
