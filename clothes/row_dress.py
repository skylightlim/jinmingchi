"""row_dress.py: puts the finished red outfit (C0 and C2 to C7, embroidery and all, with white under-sleeves shirt C8 and trousers C9) on a paddling man, in single moments of the stroke that row_sim.py worked out.
  blender -b --factory-startup -t 4 -P clothes/row_dress.py -- Kelvin_Row 4,13,21      -> clothes/out/row/Kelvin_Row_04.fbx ... (one file per moment, one object per garment) and Kelvin_Row_pose.json for metahuman/jobs/rowdress.py
Robe, gold and trim follow the cloth through the cutting pattern; the white underskirt C1 is left off, since seated it only tears at the slits and the trousers do its work; collar, under-sleeves and boots follow his skin (sleeves and trousers are cut from its shape); the hat his head; the belt is laid anew round the robe's waist."""
import json, sys; from pathlib import Path
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
HERE = Path(__file__).resolve().parent; BLEND = '--blend' in sys.argv; NAME, FRAMES = sys.argv[sys.argv.index('--') + 1:][:2]; sys.argv = sys.argv[:sys.argv.index('--') + 1] + ['C']; sys.path[:0] = [str(HERE), str(HERE.parent / 'boat')]
import sew, regalia, rowbody
OUT = HERE / 'out/row'; Z = np.load(OUT / f'{NAME}.npz'); who = str(Z['who']); TAG = '' if who == 'Kelvin' else '_' + who; DRAPE = HERE / 'out/cache' / who; B = rowbody.Body(who); B.clip(str(Z['clip']).split('_')[0] if 'clip' in Z else 'Row'); FLIP = rowbody.FLIP; F = Z['faces']; C = Z['cloth']; n, start, k0 = int(Z['n']), int(Z['start']), int(Z['k0']); last = len(C) - 1 - n; REST = C[0].astype(float) - ([0, 0, 0] if str(Z['seat']) == 'stern' else [0, 3, -10.5])          # the drape he starts in, moved back to where the garments were made (UP in row_sim.py: a sitting man starts lower, the steersman does not)
PARTS = [k[5:-2] for k in Z.files if k.startswith('boat_') and k.endswith('_v')]          # bench, floor, planks, rail, for the drummer also drum and stand
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def normals(X, f=F): t = X[f]; q = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); return unit(np.stack([sum(np.bincount(f[:, i], q[:, k], len(X)) for i in range(3)) for k in range(3)], 1))
def bary(p, a, b, c): u, v, w = b - a, c - a, p - a; d = lambda x, y: (x * y).sum(1); D = d(u, u) * d(v, v) - d(u, v) ** 2; y, z = (d(v, v) * d(w, u) - d(u, v) * d(w, v)) / D, (d(u, u) * d(w, v) - d(u, v) * d(w, u)) / D; r = np.clip(np.c_[1 - y - z, y, z], 0, 1); return r / r.sum(1, keepdims=True)
class Robe:
    """the finished robe knows its cutting pattern: UV weave = place on the piece in fabric tiles, UV pattern = the same laid out side by side, which tells the pieces apart"""
    def __init__(s):
        o, s.P = next(x for x in load('C2') if x[0].name.split('.')[0] == 'C2'); m = o.data; m.calc_loop_triangles(); k = len(m.loop_triangles); s.T, L = np.empty(k * 3, 'i'), np.empty(k * 3, 'i'); m.loop_triangles.foreach_get('vertices', s.T); m.loop_triangles.foreach_get('loops', L); s.T, L = s.T.reshape(-1, 3), L.reshape(-1, 3); uv = []
        for n_ in ('weave', 'pattern'): q = np.empty(len(m.loops) * 2, 'f'); m.uv_layers[n_].data.foreach_get('uv', q); uv.append(q.reshape(-1, 2).astype(float)[L])
        flat = uv[0] * sew.FAB[sew.Garment('C', 'C2', sew.QUALITY['draft']).P['C2_body:L'].fab]['tile_cm']; side = np.median(np.ptp(flat[:, :, 1], axis=1) / np.maximum(np.ptp(uv[1][:, :, 1], axis=1), 1e-9)); off = (uv[1] * side - flat).mean(1); K = s.K = np.load(DRAPE / 'C2_sim_draft.npz'); keys = [str(k) for k in K['keys']]; _, piece = np.unique(np.round(off / 2).astype(int), axis=0, return_inverse=True); piece = piece.ravel(); assert np.array_equal(K['fw'], F)
        Y = np.load(DRAPE / 'C2_sim.npz'); fy = Y['fw']; t = BVHTree.FromPolygons(Y['xw'].tolist(), fy.tolist()); own = np.repeat(np.arange(len(keys)), [len(Y[f'F|{k}']) for k in Y['keys']]); rng = np.random.default_rng(1); name = {}; share = []
        for c in range(piece.max() + 1): j = np.flatnonzero(piece == c); j = rng.permutation(j)[:400]; got = np.bincount([own[t.find_nearest(p)[2]] for p in s.P[s.T[j]].mean(1).tolist()], minlength=len(keys)); name[c] = got.argmax(); share.append(got.max() / got.sum())
        s.part = np.array([name[c] for c in range(piece.max() + 1)])[piece]; print('robe pieces', [keys[name[c]] for c in name], 'sure to', np.round(share, 2)); s.flat = flat; s.tree = BVHTree.FromPolygons(s.P.tolist(), s.T.tolist()); s.corner = np.zeros(len(s.P), int); s.corner[s.T.ravel()] = np.arange(s.T.size); s.trees = [BVHTree.FromPolygons(np.c_[K[f'V|{k}'], np.zeros(len(K[f'V|{k}']))].tolist(), K[f'F|{k}'].tolist()) for k in keys]; s.start = np.cumsum([0] + [len(K[f'F|{k}']) for k in keys]); s.keys = keys
    def place(s, P):
        """triangle of the moving cloth and the place in it"""
        if len(P) == len(s.P) and np.abs(P - s.P).max() < 1e-6: u, part = s.flat.reshape(-1, 2)[s.corner], s.part[s.corner // 3]
        else: h = [s.tree.find_nearest(p) for p in P.tolist()]; j = np.array([x[2] for x in h]); w = bary(np.array([x[0][:] for x in h]), *(s.P[s.T[j, i]] for i in range(3))); u, part = np.einsum('nk,nkc->nc', w, s.flat[j]), s.part[j]
        face, W = np.zeros(len(P), int), np.zeros((len(P), 3)); far = 0
        for i, k in enumerate(s.keys):
            m = np.flatnonzero(part == i)
            if len(m): V, T = s.K[f'V|{k}'].astype(float), s.K[f'F|{k}']; h = [s.trees[i].find_nearest((*p, 0)) for p in u[m].tolist()]; g = np.array([x[2] for x in h]); W[m] = bary(np.array([x[0][:2] for x in h]), *(V[T[g, c]] for c in range(3))); face[m] = g + s.start[i]; far = max(far, max(x[3] for x in h))
        return face, W, far
class OnCloth:
    """points tied to a triangle of the draped cloth with their own offset in the triangle's axes: robe pieces through the cutting pattern, other things to the nearest triangle"""
    def __init__(s, P, robe=None):
        s.f, s.b, k = np.zeros((len(P), 3), int), np.zeros((len(P), 3)), np.ones(len(P), bool)
        if robe: j, s.b, far = robe.place(P); s.f = F[j]; k = np.linalg.norm(P - s.at(REST), axis=1) > .9; print(len(P), 'points through the pattern,', k.sum(), 'to the nearest cloth: the band sewn on round the neck is not in the pattern')
        if k.any(): t = BVHTree.FromPolygons(REST.tolist(), F.tolist()); h = [t.find_nearest(p) for p in P[k].tolist()]; s.f[k] = F[[x[2] for x in h]]; s.b[k] = bary(np.array([x[0][:] for x in h]), *(REST[s.f[k][:, i]] for i in range(3)))
        s.o = np.einsum('nab,nb->na', s.axes(REST), P - s.at(REST))
    def mend(s, o, P):
        """where the stroke crumples the cloth so tightly that triangles tear apart (armpits), the points are laid evenly between their neighbours in every frame"""
        m = o.data; m.calc_loop_triangles(); T = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', T); T = T.reshape(-1, 3); L = lambda X: np.stack([np.linalg.norm(X[T[:, a]] - X[T[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1).max(1); l0 = L(P)
        def torn(): w = np.max([L(s.put(C[last + k].astype(float))) for k in range(0, n, 3)], 0); return (w > 2.5 * l0) & (w > 1.0), w
        bad, w = torn(); first, w0 = bad.sum(), w.max(); e = np.empty(len(m.edges) * 2, 'i'); m.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); e = np.r_[e, e[:, ::-1]]; share = lambda: np.bincount(T[bad].ravel(), minlength=len(P)) / np.maximum(np.bincount(T.ravel(), minlength=len(P)), 1); moved = 0
        for _ in range(6):                                # at the slits a point may hang on the wrong side: it changes over to the cloth of its best neighbour, if that helps
            if not bad.any(): break
            q = share(); best = q.copy(); np.minimum.at(best, e[:, 0], q[e[:, 1]]); k = q[e[:, 1]] == best[e[:, 0]]; to = np.arange(len(P)); to[e[k, 0]] = e[k, 1]; j = np.flatnonzero((q > .3) & (best < q)); old = s.f.copy(), s.b.copy(), s.o.copy(); s.f[j], s.b[j] = old[0][to[j]], old[1][to[j]]; s.o[j] = np.einsum('nab,nb->na', s.axes(REST), P - s.at(REST))[j]; was = bad.sum(); bad, w = torn(); moved += len(j)
            if bad.sum() >= was: s.f, s.b, s.o = old; bad, w = torn(); moved -= len(j); break
        sick = np.zeros(len(P), bool); sick[T[bad]] = True; crossed = bad.sum()
        for _ in range(3): sick[e[sick[e[:, 1]], 0]] = True
        s.sick = np.flatnonzero(sick); at = np.full(len(P), -1); at[s.sick] = np.arange(len(s.sick)); s.e = e[sick[e[:, 0]]]; s.row = at[s.e[:, 0]]; s.deg = np.maximum(np.bincount(s.row, minlength=len(s.sick)), 1)[:, None]; bad, w = torn(); print(f'{o.name}: {first} of {len(T)} triangles torn (longest {w0:.1f} cm), {crossed} after {moved} points changed sides, {len(s.sick)} points mended, {bad.sum()} left (longest {w.max():.1f} cm)', s.at(REST)[T[bad].ravel()].round(0)[::3].tolist()[:6])
    def at(s, X): return np.einsum('nk,nkc->nc', s.b, X[s.f])
    def axes(s, X): m = np.einsum('nk,nkc->nc', s.b, normals(X)[s.f]); m = unit(m); e = X[s.f[:, 1]] - X[s.f[:, 0]]; e = unit(e - m * np.einsum('ij,ij->i', e, m)[:, None]); return np.stack([e, np.cross(m, e), m], 1)
    sick = ()
    def put(s, X):
        Q = s.at(X) + np.einsum('nba,nb->na', s.axes(X), s.o)
        if len(s.sick):
            for _ in range(60): Q[s.sick] = np.stack([np.bincount(s.row, Q[s.e[:, 1], c], len(s.sick)) for c in range(3)], 1) / s.deg
        return Q


BODY = B.v * FLIP; BF = B.f; _t = BODY[BF]; BF = BF if np.einsum('ij,ij->i', _t.mean(1) - [0, 0, 95], np.cross(_t[:, 1] - _t[:, 0], _t[:, 2] - _t[:, 0])).sum() > 0 else BF[:, ::-1]; SKIN = BVHTree.FromPolygons(BODY.tolist(), BF.tolist())
def on_skin(P):
    """weights for points near his skin, evened over the triangle below them"""
    h = [SKIN.find_nearest(p) for p in P.tolist()]; f = BF[[x[2] for x in h]]; d = np.maximum(np.linalg.norm(BODY[f] - np.array([x[0][:] for x in h])[:, None], axis=2), .05); k = 1 / d; k /= k.sum(1, keepdims=True); return (B.w[f] * k[:, :, None]).reshape(len(P), -1), B.i[f].reshape(len(P), -1), np.array([x[0][:] for x in h]), np.array([x[1][:] for x in h])
def bend(P, w, i, G): return B.skin(G, P * FLIP, w, i) * FLIP


ROOM = np.interp(BODY[BF].mean(1)[:, 2], [36, 40], [2.1, .62])          # cm of clothing on his skin below the robe: boots, higher up trousers and shirt, round the neck shirt and collar
NECK = np.linalg.inv(B.back[B.names.index('neck_01')])[:3, 3] * FLIP; _c = BODY[BF].mean(1); ROOM = np.maximum(ROOM, np.interp(np.linalg.norm(_c[:, :2] - NECK[:2], axis=1), [15, 19], [1.05, 0]) * (_c[:, 2] > 132))
def clear(X, tree, ROOM=ROOM, reach=2.4):
    """pushes the cloth out where the clothes below it need the room (it may lie up to reach inside); the push is evened over the neighbours"""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.r_[e, e[:, ::-1]]; deg = np.maximum(np.bincount(e[:, 0], minlength=len(X)), 1)[:, None]; X = X.copy(); most = 0
    for _ in range(3):
        D = np.zeros_like(X)
        for i, p in enumerate(X.tolist()):
            q, m, j, d = tree.find_nearest(p, reach)
            if q is None: continue
            h = (p[0] - q[0]) * m[0] + (p[1] - q[1]) * m[1] + (p[2] - q[2]) * m[2]
            if h < ROOM[j] and abs(h) > .7 * d: D[i] = np.array(m) * (ROOM[j] - h)
        L = np.linalg.norm(D, axis=1, keepdims=True); most = max(most, L.max()); N = np.stack([np.bincount(e[:, 0], D[e[:, 1], k], len(X)) for k in range(3)], 1) / deg; X += np.where(L > 0, D, .5 * N)
    return X, most


def lift(Q, tree, room, reach=2.0):
    """points closer to the skin than room, or up to reach below it, are lifted off it"""
    Q = Q.copy()
    for i, p in enumerate(Q.tolist()):
        q, m, _j, d = tree.find_nearest(p, reach)
        if q is None: continue
        h = (p[0] - q[0]) * m[0] + (p[1] - q[1]) * m[1] + (p[2] - q[2]) * m[2]
        if h < room and abs(h) > .7 * d: Q[i] += np.array(m) * (room - h)
    return Q


def load(g):
    with bpy.data.libraries.load(str(HERE / f'out/{g}{TAG}.blend')) as (a, b): b.objects = [x for x in a.objects if not x.endswith('_sim')]
    r = []
    for o in b.objects:
        if o and TAG: o.name = o.name.replace(g + TAG, g)          # refit.py's names for another man
        if o is None or o.type != 'MESH' or not (o.name.split('.')[0] in (g, g + '_stitches')): continue
        v = np.empty(len(o.data.vertices) * 3, 'f'); o.data.vertices.foreach_get('co', v); r.append((o, v.reshape(-1, 3).astype(float) * 100))
    return r
def only(o, keep):
    """the object without the points that are not kept"""
    import bmesh
    b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); bmesh.ops.delete(b, geom=[v for v in b.verts if not keep[v.index]], context='VERTS'); b.to_mesh(o.data); b.free()


def close(name):
    """close white shirt (C8) or trousers (C9), .3 cm outside his own body with small creases across the limb and a turned edge; the robe slides over them and bares forearm and knee"""
    main = [B.names[i] for i in B.i[np.arange(len(B.i)), B.w.argmax(1)]]; J = lambda b: np.linalg.inv(B.back[B.names.index(b)])[:3, 3] * FLIP; keep = np.zeros(len(BODY), bool); u, a = np.zeros(len(BODY)), np.zeros(len(BODY)); V = [] ; t0 = BODY[BF]; fn = np.cross(t0[:, 1] - t0[:, 0], t0[:, 2] - t0[:, 0]); N = unit(np.stack([sum(np.bincount(BF[:, c], fn[:, k], len(BODY)) for c in range(3)) for k in range(3)], 1))
    for s in 'lr':
        p = [J(b + '_' + s) for b in (('upperarm', 'lowerarm', 'hand') if name == 'C8' else ('thigh', 'calf', 'foot'))]; side = np.sign(p[2][0]) * BODY[:, 0] > (14 if name == 'C8' else 0); l1, l2 = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[2] - p[1]); d1, d2 = (p[1] - p[0]) / l1, (p[2] - p[1]) / l2; low = (BODY - p[1]) @ d2 > 0; q = np.where(low[:, None], BODY - p[1], BODY - p[0]); d = np.where(low[:, None], d2, d1); t = np.einsum('ij,ij->i', q, d); r = q - d * t[:, None]; e = unit(np.cross(d, [0, 1, 0])); g = np.cross(d, e); a_ = np.arctan2(np.einsum('ij,ij->i', r, g), np.einsum('ij,ij->i', r, e)); k = side & np.array([m.startswith(('upperarm', 'lowerarm', 'clavicle', 'spine_04', 'spine_05', 'hand', 'wrist') if name == 'C8' else ('thigh', 'calf', 'pelvis', 'spine_01', 'ankle', 'foot')) for m in main]) & (np.where(low, t, 0) < l2 - (2.6 if name == 'C8' else 14)) & (BODY[:, 2] < 101 if name == 'C9' else True); keep |= k; u[k], a[k] = (t + low * l1)[k], a_[k]
    if name == 'C8':                                    # and the shirt they belong to: chest, back and shoulders up to the collar
        k = ~keep & np.array([m.startswith(('spine_0', 'clavicle', 'upperarm', 'pectoral', 'lat', 'neck')) for m in main]) & (BODY[:, 2] > 100) & (np.abs(BODY[:, 0]) < 24) & ~((np.linalg.norm(BODY[:, :2] - J('neck_01')[:2], axis=1) < 6.8) & (BODY[:, 2] > J('neck_01')[2] - 4)); keep |= k; u[k], a[k] = BODY[k, 2], 3.3 * np.arctan2(BODY[k, 0], -(BODY[k, 1] - 3))
    f = BF[keep[BF].all(1)]; ids = np.unique(f); at = np.full(len(BODY), -1); at[ids] = np.arange(len(ids)); f = at[f]; u, a = u[ids], a[ids]; crease = .5 * np.sin(u * 1.9 + 1.3 * np.sin(a) + .4 * u * np.sin(a * 2 + 1)) + .5 * np.sin(u * 1.1 - 1.7 * np.cos(a + .6)); P = BODY[ids] + N[ids] * (.30 + .10 * crease)[:, None]; w, i = B.w[ids], B.i[ids]
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); _, k, c = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True); e = e[k[c == 1]]; r = np.unique(e); r = r[~((P[r, 2] > 132) & (np.abs(P[r, 0]) < 22))] if name == 'C8' else r; e = e[np.isin(e, r).all(1)]; new = np.full(len(P), -1); new[r] = len(P) + np.arange(len(r)); P = np.r_[P, BODY[ids][r] + N[ids][r] * .03]; w, i, u, a = np.r_[w, w[r]], np.r_[i, i[r]], np.r_[u, u[r] + .4], np.r_[a, a[r]]; f = np.r_[f, np.c_[e[:, 1], e[:, 0], new[e[:, 0]]], np.c_[e[:, 1], new[e[:, 0]], new[e[:, 1]]]]
    m = bpy.data.meshes.new(name); m.from_pydata((P / 100).tolist(), [], f.tolist()); m.materials.append(bpy.data.materials.get('under_white') or bpy.data.materials.new('under_white')); m.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); A_ = a[f]; A_ = A_ + 2 * np.pi * ((A_ - A_[:, :1] < -np.pi).astype(float) - (A_ - A_[:, :1] > np.pi)); m.uv_layers.new(name='weave').data.foreach_set('uv', (np.stack([A_ * (4.5 if name == 'C8' else 8), u[f]], -1) / 27.3).astype(np.float32).ravel()); print(name, len(P), 'points, open edge', len(r)); return bpy.data.objects.new(name, m), P, w, i


OUT_ = 1 if np.einsum('ij,ij->i', normals(REST), REST - [0, 3, 0])[REST[:, 2] > 60].mean() > 0 else -1          # which way the robe's triangles face
def covered(P): t = BVHTree.FromPolygons(REST.tolist(), F.tolist()); h = [t.find_nearest(p, 4) for p in P.tolist()]; return np.array([x[0] is not None and (p - np.array(x[0])) @ np.array(x[1]) * OUT_ < 0 for x, p in zip(h, P)])
def under(Q, c, X, G):
    """what the robe covered when he stood stays .15 cm below it, but never closer to his skin than the shirt"""
    t = BVHTree.FromPolygons(X.tolist(), F.tolist()); Q = Q.copy()
    for i in np.flatnonzero(c).tolist():
        q, m, _j, d = t.find_nearest(Q[i].tolist(), 3)
        if q is None: continue
        m = np.array(m) * OUT_; h = (Q[i] - np.array(q)) @ m
        if h > -.15: Q[i] -= m * (h + .15)
    return lift(Q, HEAD.tree(G), .42)


class Neck(rowbody.Head):
    def __init__(s): super().__init__(B); s.G = None
    def tree(s, G):
        if s.G is not G: s.G, s.at = G, s.points(G) * FLIP; s.t = BVHTree.FromPolygons(s.at.tolist(), s.f.tolist())
        return s.t
HEAD = Neck()
class OnNeck:
    """points tied to the nearest place on his real neck and chest, room = least distance from the skin"""
    def __init__(s, P, lo=None, hi=None):
        R, f = HEAD.p * FLIP, HEAD.f; t = BVHTree.FromPolygons(R.tolist(), f.tolist()); h = [t.find_nearest(p) for p in P.tolist()]; s.f = f[[x[2] for x in h]]; s.b = bary(np.array([x[0][:] for x in h]), *(R[s.f[:, i]] for i in range(3))); s.o = np.einsum('nab,nb->na', s.axes(R), P - np.einsum('nk,nkc->nc', s.b, R[s.f]))
        if lo is not None: s.o[:, 2] = np.where(hi, np.clip(s.o[:, 2], lo[0], lo[1]), np.maximum(s.o[:, 2], lo[0]))
    def axes(s, X): n_ = normals(X, HEAD.f); m = unit(np.einsum('nk,nkc->nc', s.b, n_[s.f])); e = X[s.f[:, 1]] - X[s.f[:, 0]]; e = unit(e - m * np.einsum('ij,ij->i', e, m)[:, None]); return np.stack([e, np.cross(m, e), m], 1)
    def put(s, G): HEAD.tree(G); X = HEAD.at; return np.einsum('nk,nkc->nc', s.b, X[s.f]) + np.einsum('nba,nb->na', s.axes(X), s.o)
def yoke():
    """the part of the shirt over his upper chest and the base of the neck, which belong to the head model"""
    P = HEAD.p * FLIP; near = np.linalg.norm(P[:, :2] - NECK[:2], axis=1); k = ~((near < 6.8) & (P[:, 2] > NECK[2] - 4)) & (P[:, 2] < NECK[2] + 5); f = HEAD.f[k[HEAD.f].all(1)]; ids = np.unique(f); at = np.full(len(P), -1); at[ids] = np.arange(len(ids)); f = at[f]; m = bpy.data.meshes.new('C8_yoke'); m.from_pydata((P[ids] / 100).tolist(), [], f.tolist()); m.materials.append(bpy.data.materials.get('under_white') or bpy.data.materials.new('under_white')); m.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); m.uv_layers.new(name='weave').data.foreach_set('uv', (P[ids][f][:, :, [0, 2]] / 27.3).astype(np.float32).ravel()); print('yoke', len(ids), 'points')
    def put(X, G): HEAD.tree(G); return (HEAD.at + normals(HEAD.at, HEAD.f) * YOKE)[ids]
    return bpy.data.objects.new('C8_yoke', m), put
YOKE = .31          # the shirt round his neck lies this far off his skin (a number, or one for each point of his head model)
COLLAR = (.45, .75)          # least distance of the white collar from his skin, and the most where the robe covers it
def outfit(load=load):
    """[(object, function: moment -> points)]; load: where the garments come from (row_loop.py brings lighter ones)"""
    L = []
    robe = Robe()
    for g in ('C2', 'C6', 'C7'):
        for o, P in load(g): t = OnCloth(P, robe); t.mend(o, P); L.append((o, lambda X, G, t=t: t.put(X)))
    for o, P in load('C0'):                              # the crossed collar: what the robe always hides is left out (the shirt is there), the rest runs in between shirt and robe
        e, c = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0, return_counts=True); r = np.unique(e[c == 1]); r = REST[r[(REST[r, 2] > 135) & (np.linalg.norm(REST[r, :2] - NECK[:2], axis=1) < 17)]]; hid = covered(P); deep = np.min(np.linalg.norm(P[:, None] - r[None, ::2], axis=2), 1) if len(P) < 60000 else np.concatenate([np.min(np.linalg.norm(p[:, None] - r[None, ::2], axis=2), 1) for p in np.array_split(P, 40)]); keep = (P[:, 2] > 139) & ~(hid & (deep > 3.0)); print('collar kept', keep.sum(), 'of', len(P)); only(o, keep); P, hid = P[keep], hid[keep]
        t = OnNeck(P, COLLAR, hid); L.append((o, lambda X, G, t=t, c=hid: under(t.put(G), c, X, G)))
    o, P, w, i = close('C8'); L.append((o, lambda X, G, P=P, w=w, i=i: lift(bend(P, w, i, G), HEAD.tree(G), .30))); L.append(yoke()); o, P, w, i = close('C9'); L.append((o, lambda X, G, P=P, w=w, i=i: bend(P, w, i, G)))
    for o, P in load('C5'): w, i, _, _ = on_skin(P); L.append((o, lambda X, G, P=P, w=w, i=i: bend(P, w, i, G)))
    h = B.names.index('head')
    for o, P in load('C3'): L.append((o, lambda X, G, P=P: bend(P, np.ones((len(P), 1)), np.full((len(P), 1), h), G)))
    for o, P in load('C4'): L.append((o, belt(P, o.data)))
    return L


def lowest(m, P):
    """for each point the lowest height and the mean y of the separate part it belongs to: tells the belt's straps (they reach far down) from ring and plates"""
    e = np.empty(len(m.edges) * 2, 'i'); m.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); l = np.arange(len(P))
    while True:
        a = np.minimum(l[e[:, 0]], l[e[:, 1]]); new = l.copy(); np.minimum.at(new, e[:, 0], a); np.minimum.at(new, e[:, 1], a); new = new[new]
        if (new == l).all(): break
        l = new
    low = np.full(len(P), 1e9); np.minimum.at(low, l, P[:, 2]); return low[l], (np.bincount(l, P[:, 1], len(P)) / np.maximum(np.bincount(l, minlength=len(P)), 1))[l]
STRAP = sew.LAYOUT['C2']['belt'][0] - 4.5          # parts that reach below this are straps


def belt(P, m_):
    """the leather ring keeps its own shape round the outline of the robe where the belt lies now; the hanging straps follow the robe"""
    zc, half = sew.LAYOUT['C2']['belt'][0], 2.45; hips = B.names.index('spine_01'); main = B.i[np.arange(len(B.i)), B.w.argmax(1)]; waist = np.array([B.names[i].startswith(('pelvis', 'spine')) for i in main])[BF[:, 0]]
    def ring(X, tree):           # the robe slides under the belt, so its cloth is found by what lies below it now: hips and back, not thighs or arms
        k = np.flatnonzero(np.abs(X[:, 2] - zc) < half); h = [tree.find_nearest(p) for p in X[k].tolist()]; k = k[[x[0] is not None and x[3] < 9 and waist[x[2]] for x in h]]; c, m = sew.circle(X[k][:, :2], 600, .12); j = np.argmin(np.where(c[:, 1] < c[:, 1].mean(), np.abs(c[:, 0]), 99)); return regalia.Ring(np.roll(c, -j, 0), np.roll(m, -j, 0))
    R0 = ring(REST, SKIN); s = np.linspace(0, R0.L, 3000, endpoint=False); c, m = R0.at(s); t = KDTree(len(c)); [t.insert((*p, 0), i) for i, p in enumerate(c.tolist())]; t.balance(); band = lowest(m_, P)[0] > STRAP; j = np.array([t.find((*p, 0))[1] for p in P[band, :2].tolist()]); u = s[j]; o = np.einsum('ij,ij->i', P[band, :2] - c[j], m[j]); strap = OnCloth(P[~band]); hang = Straps(P[~band], R0, P[~band, 2].max()); print('belt', round(R0.L, 1), 'cm round,', band.sum(), 'points in the ring', (~band).sum(), 'in the straps')
    held = {}
    def now(X, G):
        T = G[hips] @ B.back[hips]
        if G.tobytes() in held: return T, held[G.tobytes()]
        I = np.linalg.inv(T); back = lambda v: ((v * FLIP) @ I[:3, :3].T + I[:3, 3]) * FLIP; return T, ring(back(X), BVHTree.FromPolygons(back(B.skin(G) * FLIP).tolist(), BF.tolist()))
    def put(X, G):
        T, R = now(X, G); c1, m1 = R.at(u * R.L / R0.L); Q = np.empty_like(P); Q[band] = ((np.c_[c1 + m1 * o[:, None], P[band, 2]] * FLIP) @ T[:3, :3].T + T[:3, 3]) * FLIP; Q[~band] = hang.put(G) if G.tobytes() in hang.track else strap.put(X); return Q
    def steady(Gs, Rs, wide=4.0):
        """a belt does not stretch: over a whole stroke its outline is evened out (a fold of the belly made Bo's 12 cm longer for six frames)"""
        k = np.linspace(0, 1, 600, endpoint=False); A = np.array([R.at(k * R.L)[0] for R in Rs]); N_ = len(A); d = np.arange(N_); w = np.exp(-.5 * (np.minimum(d, N_ - d) / wide) ** 2); w /= w.sum()
        for i, G in enumerate(Gs): c = np.einsum('j,jkc->kc', w[(d - i) % N_], A); t = unit(np.roll(c, -1, 0) - np.roll(c, 1, 0)); held[G.tobytes()] = regalia.Ring(c, np.c_[t[:, 1], -t[:, 0]])
        print('belt round, before', np.round([min(R.L for R in Rs), max(R.L for R in Rs)], 1), 'now', np.round([min(R.L for R in held.values()), max(R.L for R in held.values())], 1))
    put.hang, put.now, put.R0, put.steady = hang, now, R0, steady; return put
class Straps:
    """the straps hang from the belt with their own weight and rest on the robe (the robe slides under the belt, so straps tied to the cloth tore). In a whole stroke only: run() works it out, single moments tie them to the cloth"""
    STEP, NODES = .85, 21
    def __init__(s, P, R0, top):
        s.track = {}; s.top = top; s.u = []; _, s.own = np.unique((P[:, 0] > 0) * 2 + (P[:, 1] > 0), return_inverse=True); s.all = range(s.own.max() + 1); s.x = np.zeros((len(P), 3)); t = np.linspace(0, R0.L, 4000, endpoint=False); c, m = R0.at(t)
        for k in s.all:
            j = s.own == k; q = P[j]; i = np.argmin(np.linalg.norm(c - np.median(q[q[:, 2] > top - 3, :2], axis=0), axis=1)); n, side = m[i], np.array([-m[i][1], m[i][0]]); s.u.append(t[i] / R0.L); d = top - q[:, 2]; o = (q[:, :2] - c[i]) @ n; b = np.clip((d / s.STEP).astype(int), 0, s.NODES - 1); low = np.array([o[b == h].min() if (b == h).any() else np.nan for h in range(s.NODES)]); g = np.isfinite(low); low = np.interp(np.arange(s.NODES), np.flatnonzero(g), low[g]); s.x[j] = np.c_[d, (q[:, :2] - c[i]) @ side, o - low[b]]          # way down the strap, across it, off its back
    def hold(s, X, G, now):
        """per strap where it leaves the belt, and the belt's down, outward and sideways there"""
        T, R = now(X, G); c, m = R.at(np.array(s.u) * R.L); z = np.zeros(len(s.u)); turn = lambda v: (v * FLIP) @ T[:3, :3].T * FLIP; return np.stack([((np.c_[c, z + s.top] * FLIP) @ T[:3, :3].T + T[:3, 3]) * FLIP, turn(np.c_[z, z, z - 1]), turn(np.c_[m, z]), turn(np.c_[-m[:, 1], m[:, 0], z])])
    def run(s, Xs, Gs, holds, sub=6, rounds=3, fps=24, loop=None):
        N_, dt = len(Xs), 1 / fps / sub; H = np.array(holds); keep = np.zeros(len(F), bool)
        for X, h in zip(Xs, H): c = X[F].mean(1); keep |= np.min([np.linalg.norm(c - a, axis=1) for a in h[0]], 0) < 24
        f = F[keep].tolist(); x = H[0, 0][:, None] + unit(H[0, 2] - .25 * H[0, 1])[:, None] * (np.arange(s.NODES) * s.STEP)[None, :, None]; v = np.zeros_like(x); deep = []          # they stick out at first and fall onto the robe
        for r in range(rounds * N_ * sub + 1):
            k, w = r // sub % N_, r % sub / sub; X = Xs[k] * (1 - w) + Xs[(k + 1) % N_] * w; h = H[k] * (1 - w) + H[(k + 1) % N_] * w; t = BVHTree.FromPolygons(X.tolist(), f); old = x.copy(); x = x + v * dt * .985 + np.array([0, 0, -981.]) * dt * dt; touched = np.zeros(x.shape[:2], bool)
            for it in range(14):
                x[:, 0] = h[0] + h[2] * .12; x[:, 1] = x[:, 0] + unit(h[1] + h[2] * .3) * s.STEP
                for j in range(1, s.NODES - 1): d = x[:, j + 1] - x[:, j]; l = np.linalg.norm(d, axis=1, keepdims=True); c = d * (1 - s.STEP / l); m_ = 1. if j == 1 else .5; x[:, j + 1] -= c * m_; x[:, j] += c * (1 - m_)
                for j in range(1, s.NODES - 2): d = x[:, j + 2] - x[:, j]; l = np.linalg.norm(d, axis=1, keepdims=True); x[:, j + 2] += d / l * np.maximum(1.9 * s.STEP - l, 0) * .5          # leather does not fold sharply
                if it % 5 == 3:
                    for a in s.all:
                        for j in range(2, s.NODES):
                            for e in (-1.2, 0, 1.2):
                                p = x[a, j] + h[3][a] * e; q, m, _j, d = t.find_nearest(p.tolist(), 3)
                                if q is None: continue
                                m = np.array(m) * OUT_; g = (p - np.array(q)) @ m
                                if g < .22: x[a, j] += m * (.22 - g) * (1 if e == 0 else .7); touched[a, j] = True
            v = (x - old) / dt; v[touched] *= .6; v *= np.minimum(1, 400 / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-9))
            if r % sub == 0 and r >= (rounds - 1) * N_ * sub:
                if r == rounds * N_ * sub: end = x.copy(); continue
                s.track[Gs[k].tobytes()] = (x.copy(), h.copy()); deep.append(np.linalg.norm(np.diff(x, axis=1), axis=2).max(1))
        first = s.track[Gs[0].tobytes()][0]; print('straps: longest link', (np.max(deep, 0) / s.STEP).round(2), 'times its length, the stroke closes to', np.linalg.norm(end - first, axis=2).max(1).round(2), 'cm', 'leave the belt at', H[0, 0].round(0).tolist())
        for k in range(N_):               # the small rest is spread over the stroke
            x, h = s.track[Gs[k].tobytes()]; s.track[Gs[k].tobytes()] = (x + (first - end) * (k / N_), h)
        if loop:                          # a loop inside (the joy): its end meets its beginning, and the way after it takes that back
            a, b = loop; g = s.track[Gs[a].tobytes()][0] - s.track[Gs[b].tobytes()][0]; print('straps: the loop inside was open by', np.linalg.norm(g, axis=2).max(1).round(2), 'cm')
            for k in range(a + 1, N_): x, h = s.track[Gs[k].tobytes()]; s.track[Gs[k].tobytes()] = (x + g * ((k - a) / (b - a) if k <= b else 1 - (k - b) / (N_ - b)), h)
    def put(s, G):
        x, h = s.track[G.tobytes()]; Q = np.empty((len(s.x), 3))
        for a in s.all:
            j = s.own == a; d = unit(np.diff(x[a], axis=0)); n = [unit(h[2][a])]
            for i in range(1, len(d)): c = n[-1] - d[i] * (n[-1] @ d[i]); n.append(unit(c))
            n, d = np.array(n), np.array(d); t = np.clip(s.x[j, 0] / s.STEP, 0, s.NODES - 1.001); i = t.astype(int); w = (t - i)[:, None]; at = lambda M: M[np.minimum(i, len(M) - 1)] * (1 - np.clip(w + .0, 0, 1)) + M[np.minimum(i + 1, len(M) - 1)] * w; m = unit(at(n)); side = np.cross(at(d), m); side *= np.sign(np.einsum('ij,ij->i', side, np.broadcast_to(h[3][a], side.shape)))[:, None]; Q[j] = at(x[a]) + unit(side) * s.x[j, 1:2] + m * s.x[j, 2:3]
        return Q


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True); L = outfit(); moments = [int(x) for x in FRAMES.split(',')]; body = {}
    def thing(name, v, f, mat): m = bpy.data.meshes.new(name); m.from_pydata((v / 100).tolist(), [], f.tolist()); m.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat)); m.uv_layers.new(name='weave'); return bpy.data.objects.new(name, m)
    pv, PM = Z['paddle_v'] * FLIP, Z['paddle_m']; L.append((thing('stand_paddle', pv, Z['paddle_f'], 'wood_paddle'), None))                                # plain stand-ins until the real paddle is made and the boat is there
    for k in PARTS: v = Z[f'boat_{k}_v'].astype(float); L.append((thing('stand_' + k, v, Z[f'boat_{k}_f'], 'stand_in'), (lambda X, G, v=v: v)))
    for o, _ in L: bpy.context.scene.collection.objects.link(o)
    for s in moments:
        X, G = C[last + s].astype(float), Z['bones'][last + s].astype(float); skin = B.skin(G) * FLIP; t = BVHTree.FromPolygons(skin.tolist(), BF.tolist()); X, most = clear(X, t); X, m2 = clear(X, HEAD.tree(G), np.full(len(HEAD.f), .85)); most = max(most, m2); rep = [f'robe moved out {most:.1f} cm at most']; bpy.ops.object.select_all(action='DESELECT')
        for o, put in L:
            i_ = (k0 + last + s - start) % n; P = put(X, G) if put else (pv @ PM[i_][:3, :3].T + PM[i_][:3, 3]) * FLIP; assert np.isfinite(P).all(), o.name; o.data.vertices.foreach_set('co', (P / 100).astype(np.float32).ravel()); o.data.update(); o.select_set(True); bpy.context.view_layer.objects.active = o; k = np.random.default_rng(1).permutation(len(P))[:2500]; d = np.array([(lambda h, p: 9 if h[0] is None else (p - np.array(h[0])) @ np.array(h[1]))(t.find_nearest(p.tolist(), 2.5), p) for p in P[k]]); rep.append(f"{o.name} {(d < -.05).mean() * 100:.1f}%")
        f = OUT / f'{NAME}_{s:02d}.fbx'; bpy.ops.export_scene.fbx(filepath=str(f), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False); print('moment', s, 'clip frame', (k0 + last + s - start) % n, '| inside his skin:', ', '.join(rep), f'| {f.stat().st_size >> 20} MB', flush=True)
        if BLEND or s == moments[0]: bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{NAME}_{s:02d}.blend'), compress=True)
    json.dump(dict(who=who, moments={s: int((k0 + last + s - start) % n) for s in moments}), open(OUT / f'{NAME}_pose.json', 'w'))
