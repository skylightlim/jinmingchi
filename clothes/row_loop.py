"""row_loop.py: makes the moving outfit for the game from a paddling robe of row_sim.py: one light mesh and two pictures that hold every point's place and normal in all 24 frames of the stroke. The graphics card moves the points (metahuman/jobs/rowfilm.py).
  blender -b --factory-startup -t 8 -P clothes/row_loop.py -- Kelvin_Row4 Kelvin_Loop      -> clothes/out/row/Kelvin_Loop.npz (the closed stroke, readable by row_look.py and row_dress.py), Kelvin_Loop.fbx, Kelvin_Loop_pos.exr, Kelvin_Loop_nor.png, Kelvin_Loop.json
The gold embroidery is no layer of its own here: it has its place in the cutting pattern (regalia.py, gold()), so the robe's material paints it on through the second uv set. Third uv set: which texel belongs to the point. The hat stays apart, it hangs on the head bone."""
import json, sys, time; from multiprocessing import get_context; from pathlib import Path
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE)]; RUN, NAME = sys.argv[sys.argv.index('--') + 1:][:2]; OUT = HERE / 'out/row'; T0 = time.time(); WIDE = 4096
def log(*a): print(f'[loop {time.time() - T0:5.1f}s]', *a, flush=True)


def close():
    """the last stroke, led over into the stroke before it, so that its end meets its beginning"""
    Z = dict(np.load(OUT / f'{RUN}.npz')); C = Z['cloth'].astype(float); n = int(Z['n']); a = len(C) - 1 - n; w = np.linspace(0, 1, n + 1); w = w * w * (3 - 2 * w)
    X = np.array([(1 - w[k]) * C[a + k] + w[k] * C[a + k - n] for k in range(n + 1)]); assert np.abs(X[0] - X[-1]).max() < 1e-9
    Z.update(cloth=np.concatenate([C[:1], X]).astype(np.float32), bones=np.concatenate([Z['bones'][:1], Z['bones'][a:a + n + 1]]), start=int(Z['start']) - a + 1); np.savez_compressed(OUT / f'{NAME}.npz', **Z); log('stroke closed: it was open by', np.percentile(np.linalg.norm(C[a] - C[a + n], axis=1), [50, 95]).round(2), 'cm')
def joy(step=1):
    """row_sim.py --win: way up, one turn of the closed loop, way down; it begins and ends in the picture of the stroke where the game changes robes. The parts are led over into each other"""
    Z = dict(np.load(OUT / f'{RUN}.npz')); C = Z['cloth'].astype(float); e, u, l, w = (int(Z[f'cheer_{k}']) for k in ('end', 'up', 'loop', 'down')); M, W = Z['bones'], Z['cheer_way']; s = lambda t: t * t * (3 - 2 * t); a, b, d = e + u, e + u + l, e + u + 2 * l; loop = np.array([(1 - s(k / l)) * C[b + k] + s(k / l) * C[a + k] for k in range(l + 1)]); assert np.abs(loop[0] - loop[-1]).max() < 1e-9
    up = np.array([C[e + k] + s(k / u) * (loop[0] - C[a]) for k in range(u + 1)]); down = np.array([C[d + k] + (1 - s(k / w)) * (loop[-1] - C[d]) + s(k / w) * (up[0] - C[d + w]) for k in range(w + 1)]); X = np.concatenate([up[:-1], loop[:-1], down])[::step]; i = np.r_[np.arange(e, a), np.arange(b, d), np.arange(d, d + w + 1)][::step]; assert 0 == u % step == l % step == w % step
    kind = str(Z['clip']).split('_')[0]; Z.update(cloth=np.concatenate([C[:1], X]).astype(np.float32), bones=np.concatenate([M[:1], M[i]]), start=1, k0=0, n=len(X) - 1, paddle_m=W[:, i - e][:, :-1], clip=f'{kind}_CheerPort' if Z['port'] else f'{kind}_Cheer'); np.savez_compressed(OUT / f'{NAME}.npz', **Z); json.dump(dict(up=u // step, loop=l // step, down=w // step, fps=24 / step, catch=int(np.load(OUT / f'{RUN}.npz')['k0'])), open(OUT / f'{NAME}_parts.json', 'w')); log('joy:', len(X) - 1, 'pictures; loop was open by', np.percentile(np.linalg.norm(C[b] - C[d], axis=1), [50, 95]).round(2), 'cm, the end by', np.percentile(np.linalg.norm(up[0] - C[d + w], axis=1), [50, 95]).round(2), 'cm')
def joy_keys():
    """his bones in the pictures of the joy, for metahuman/jobs/port.py: a copy of the stroke's clip with these keys"""
    import rowbody as Q; Z = np.load(OUT / f'{NAME}.npz'); who, new = str(Z['who']), str(Z['clip']); B = Q.Body(who); B.clip('Row'); G = Z['bones'][1:].astype(float); L = np.array([G[:, i] if p < 0 else np.linalg.inv(G[:, p]) @ G[:, i] for i, p in enumerate(B.parent)]); r = np.array([B.rest[i] if p < 0 else np.linalg.inv(B.rest[p]) @ B.rest[i] for i, p in enumerate(B.parent)])
    json.dump({b: dict(at=L[i][:, :3, 3].round(5).tolist(), turn=Q.turns(L[i][:, :3, :3]).round(7).tolist(), still=bool(np.abs(L[i] - r[i]).max() < 2e-3)) for i, b in enumerate(B.names)}, open(Q.M / f'{who}_{new}_keys.json', 'w'))
    json.dump(dict(rest={b: [*B.rest[i, :3, 3].tolist(), *Q.turns(B.rest[i:i + 1, :3, :3])[0].tolist()] for i, b in enumerate(B.names)}, frames=[{b: g[i, :3, 3].round(5).tolist() for i, b in enumerate(B.names)} for g in G]), open(Q.M / f'{who}_{new}_bones.json', 'w')); log('bones written for', who, new, len(G), 'keys')
if NAME.endswith('Cheer'): joy(); joy_keys()
else: close()
sys.argv = sys.argv[:sys.argv.index('--') + 1] + [NAME, '0']
import row_dress as D
N = D.n; LIGHT = dict(C2=.30, C4=.4, C5=.25, C0=.5, C7=1); full = D.load


def outside(m):
    """the robe without its lining: thinned apart, the two faces came through each other. The outer face turns to the left in the cutting pattern, the lining to the right. The material shows plain silk on the back"""
    import bmesh
    _, _, _, (a,) = corners(m, 'weave'); x, y = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]; keep = x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0] > 0
    b = bmesh.new(); b.from_mesh(m); b.faces.ensure_lookup_table(); assert len(b.faces) == len(keep); bmesh.ops.delete(b, geom=[f for f, k in zip(b.faces, keep) if not k], context='FACES'); b.to_mesh(m); b.free(); log('outer face', keep.sum(), 'of', len(keep), 'triangles')


def darn(m, most=.04):
    """draws tiny holes of the finished robe (less than 4 cm round, one sat on his knee) together"""
    import bmesh
    b = bmesh.new(); b.from_mesh(m); left = {e for e in b.edges if e.is_boundary}; shut = []
    while left:
        ring, todo = set(), [left.pop()]
        while todo: e = todo.pop(); ring.add(e); new = {x for v in e.verts for x in v.link_edges if x in left}; left -= new; todo += new
        if sum(e.calc_length() for e in ring) < most: shut.append(ring)
    bmesh.ops.collapse(b, edges=[e for r in shut for e in r], uvs=True); b.to_mesh(m); b.free(); log('tiny holes closed', len(shut))


def no_front_straps(o, P):
    """seated, the two front straps would leave the belt inside the fold between belly and thighs, so only the two at the back stay"""
    low, y = D.lowest(o.data, P); keep = ~((low < D.STRAP) & (y < 0)); D.only(o, keep); log('front straps left off:', (~keep).sum(), 'points'); return P[keep]


def rim(m, P):
    """points on the open edge round his neck"""
    e = np.empty(len(m.edges) * 2, 'i'); m.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); l = np.empty(len(m.loops), 'i'); m.loops.foreach_get('edge_index', l); r = np.unique(e[np.bincount(l, minlength=len(e)) == 1]); r = r[(P[r, 2] > 135) & (np.linalg.norm(P[r, :2] - D.NECK[:2], axis=1) < 17)]; return r
def from_rim(P, R): return np.concatenate([np.min(np.linalg.norm(p[:, None] - R[None], axis=2), 1) for p in np.array_split(P, len(P) // 2000 + 1)])
def flat_under(C):
    """the shirt lies flat on his skin where the white collar covers it, or it comes through the collar when he turns his head"""
    H = D.HEAD.p * D.FLIP; d = np.full(len(H), 9.); k = np.flatnonzero(np.linalg.norm(H - D.NECK, axis=1) < 32); d[k] = from_rim(H[k], C[::2]); return np.interp(d, [1.2, 3.], [.08, .31])[:, None]
def raised(o, put, room=.36, reach=3.):
    """the white collar rises where a tendon stands out under it; the lift goes over softly into the cloth round it"""
    m = o.data; e = np.empty(len(m.edges) * 2, 'i'); m.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); e = np.r_[e, e[:, ::-1]]; n = len(m.vertices); deg = np.maximum(np.bincount(e[:, 0], minlength=n), 1)[:, None]; near = lambda A: np.stack([np.bincount(e[:, 0], A[e[:, 1], k], n) for k in range(3)], 1) / deg
    def go(X, G):
        Q = put(X, G).copy(); t = D.HEAD.tree(G)
        for turn in range(4):
            A = np.zeros_like(Q)
            for i, p in enumerate(Q.tolist()):
                q, u, _j, d = t.find_nearest(p, reach)
                if q is None: continue
                h = (p[0] - q[0]) * u[0] + (p[1] - q[1]) * u[1] + (p[2] - q[2]) * u[2]
                if h < room and abs(h) > .5 * d: A[i] = np.array(u) * (room - h)
            need = A.copy()
            for _ in range(12): A = near(A); k = np.linalg.norm(need, axis=1) > np.linalg.norm(A, axis=1); A[k] = need[k]
            Q += A
        return Q
    return go
def buttoned(P, R, put, near=2., far=6.5):
    """the neck band lies on his neck and chest as it was sewn (tied to his skin, like the white collar below it) and goes over into the moving cloth between near and far cm from its edge. Tied to the coarse cloth its edge was a zigzag and cut through the collar"""
    d = from_rim(P, R); k = np.flatnonzero((d < far) & (P[:, 2] > 125)); on = D.OnNeck(P[k]); w = np.clip((far - d[k]) / (far - near), 0, 1); w = (w * w * (3 - 2 * w))[:, None]
    def go(X, G): Q = put(X, G).copy(); Q[k] = w * on.put(G) + (1 - w) * Q[k]; return Q
    return go


def fine_neck(o, P, d):
    """the band round the neck keeps all its triangles, the rest gives way"""
    a = np.flatnonzero(from_rim(P, P[rim(o.data, P)][::3]) > 4.5); v = o.vertex_groups.new(name='thin'); v.add(a.tolist(), 1., 'REPLACE'); d.vertex_group = 'thin'; d.vertex_group_factor = 1000
def light(g):
    """the finished garment with fewer triangles; without the hat, the stitches (thinner than half a millimetre) and the gold layer"""
    r = []
    for o, P in full(g) if g in LIGHT else ():
        if o.name.split('.')[0] != g: continue
        if g == 'C2': outside(o.data)
        if g == 'C4': P = no_front_straps(o, P)
        if LIGHT[g] < 1:
            bpy.context.scene.collection.objects.link(o); d = o.modifiers.new('light', 'DECIMATE'); d.ratio = LIGHT[g]; g == 'C2' and fine_neck(o, P, d); m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); g == 'C2' and darn(m); q = bpy.data.objects.new(g, m); bpy.context.scene.collection.objects.unlink(o); v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v); o, P = q, v.reshape(-1, 3).astype(float) * 100
        r.append((o, P))
    return r


def corners(m, *uv):
    m.calc_loop_triangles(); k = len(m.loop_triangles); T, L, s = np.empty(k * 3, 'i'), np.empty(k * 3, 'i'), np.empty(k, 'i'); m.loop_triangles.foreach_get('vertices', T); m.loop_triangles.foreach_get('loops', L); m.loop_triangles.foreach_get('material_index', s); r = []
    for n in uv:
        q = np.zeros(len(m.loops) * 2, 'f')
        if n in m.uv_layers: m.uv_layers[n].data.foreach_get('uv', q)
        r.append(q.reshape(-1, 2).astype(float)[L.reshape(-1, 3)])
    return T.reshape(-1, 3), L, s, r


def embroidery(o, P):
    """per triangle the name of its gold picture ('' for plain silk) and the place in it: the same rectangles on the cutting pattern as in regalia.py"""
    T, L, _, (flat, side) = corners(o.data, 'weave', 'pattern'); t = BVHTree.FromPolygons(D.REST.tolist(), D.F.tolist()); h = [t.find_nearest(p) for p in P[T].mean(1).tolist()]
    G = D.sew.Garment('C', 'C2', D.sew.QUALITY['draft']); K = [str(k) for k in D.np.load(D.DRAPE / 'C2_sim_draft.npz')['keys']]; own = np.repeat(np.arange(len(K)), [len(D.np.load(D.DRAPE / 'C2_sim_draft.npz')[f'F|{k}']) for k in K]); near = np.array([K[own[x[2]]] for x in h]); c = np.array(D.sew.FAB[G.P['C2_body:L'].fab]['tile_cm'], float); p = flat * c; mid = p.mean(1)
    off = (side * np.median(np.ptp(p[:, :, 1], axis=1) / np.maximum(np.ptp(side[:, :, 1], axis=1), 1e-9)) - p).mean(1); _, isle = np.unique(np.round(off / 2).astype(int), axis=0, return_inverse=True); isle = isle.ravel(); piece = np.empty(len(T), object)
    for i in range(isle.max() + 1): j = np.flatnonzero(isle == i); u, k = np.unique(near[j], return_counts=True); piece[j] = u[k.argmax()] if len(j) > .02 * len(T) else ''          # the band round the neck counts from its own corner
    pic, uv = np.full(len(T), '', object), np.full((len(T), 3, 2), -1.); L_ = 135.0
    def patch(n, keys, m, up, w, h_, flip=False):
        up = np.array(up, float); rt = np.array([up[1], -up[0]]); q = p - np.array(m); u, v = q @ rt / w, q @ up / h_; k = (np.abs(u) < .5).any(1) & (np.abs(v) < .5).any(1) & np.isin(piece, keys) & (pic == '')
        if len(keys) == 2: k &= np.where(piece == 'C2_body:L', mid[:, 0] >= 0, mid[:, 0] < 0)
        pic[k] = 'gold_' + n; uv[k] = np.stack([(-u if flip else u) + .5, v + .5], -1)[k]; log(n, 'on', k.sum(), 'triangles')
    B = ('C2_body:L', 'C2_body:R'); patch('chest', B, (0, -30.5), (0, 1), 27, 27); patch('chest', B, (0, 23.0), (0, -1), 27, 27)
    for sg in (1, -1): patch('shoulder', B, (sg * 29.0, 0), (-sg, 0), 21, 21, sg < 0)
    patch('hem', B, (0, -(L_ - 32.5)), (0, 1), 72, 19.6); patch('hem', B, (0, 132.0 - 32.5), (0, -1), 72, 19.6)
    for c_, sg in (('L', 1), ('R', -1)):
        for y in (-1, 1): patch('cuff', (f'C2_sleeve:{c_}',), (sg * 26.3, y * 17.9), (-sg, 0), 35.8, 10.6)
    return pic, uv


class InTurn:          # Windows cannot fork: the same work one after the other (on the 5060 several outfits run side by side instead)
    def Pool(s, n): return s
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def map(s, f, x, _): return [f(i) for i in x]
def shut(P, JOY):
    """the loop inside the joy: its last picture becomes its first, the pictures between carry their share, the way down takes it back"""
    a, b = JOY['up'], JOY['up'] + JOY['loop']; g = P[a] - P[b]
    for k in range(a + 1, len(P)): P[k] += g * ((k - a) / (b - a) if k <= b else 1 - (k - b) / (len(P) - b))
    return float(np.linalg.norm(g, axis=-1).max())
def cleared(k): G = BONES[k]; t = BVHTree.FromPolygons((D.B.skin(G) * D.FLIP).tolist(), D.BF.tolist()); X, a = D.clear(X_[k], t); X, b = D.clear(X, D.HEAD.tree(G), np.full(len(D.HEAD.f), .85)); return X, max(a, b)
def waist(k): return BELT.now(X_[k], BONES[k])[1]
def held(k): return BELT.hang.hold(X_[k], BONES[k], BELT.now)
def dressed(k):
    X, G = X_[k], BONES[k]; D.HEAD.G = None; r = []
    for o, put in OUTFIT:
        p = put(X, G); assert np.isfinite(p).all(), o.name; n = o.name.split('.')[0]
        if n == 'C2': over = BVHTree.FromPolygons(p.tolist(), ROBE.tolist())
        if n in ('C5', 'C8', 'C8_yoke', 'C9'): q = tuck(p, over, below=.18 if n == 'C5' else .3); p = np.where(FREE[:, None], p, q) if n == 'C8_yoke' else q          # not round the neck: the folded edge of the robe's band turned the shirt outwards there
        r.append(p.astype(np.float32))
    return r
def tuck(P, over, reach=1.6, below=.18):
    """shirt, trousers and boots stay under the finished robe: points that come through it (by less than reach) go back"""
    P = P.copy()
    for _ in range(2):
        for i, p in enumerate(P.tolist()):
            q, m, _j, d = over.find_nearest(p, reach)
            if q is None: continue
            h = (p[0] - q[0]) * m[0] + (p[1] - q[1]) * m[1] + (p[2] - q[2]) * m[2]
            if h > -below and abs(h) > .8 * d: P[i] -= np.array(m) * (h + below)
    return P
def even(P, w): return sum(c * np.roll(P, s, 0) for s, c in w)


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True); BONES = D.Z['bones'][D.last:D.last + N].astype(float); D.COLLAR = (.2, 99.); OUTFIT = D.outfit(light); ROBE = corners(OUTFIT[0][0].data)[0]; REST_ = {o.name: np.array([x.co[:] for x in o.data.vertices]) * 100 for o, _ in OUTFIT}; EDGE = REST_[OUTFIT[0][0].name]; EDGE = EDGE[rim(OUTFIT[0][0].data, EDGE)]; log('open edge round the neck', len(EDGE), 'points'); D.under = lambda Q, c, X, G: Q; WHITE = np.concatenate([p for n, p in REST_.items() if n.startswith('C0')]); D.YOKE = flat_under(WHITE); FREE = from_rim(REST_['C8_yoke'], WHITE[::2]) < 3; OUTFIT = [(o, buttoned(REST_[o.name], EDGE, put)) if o.name.split('.')[0] in ('C2', 'C7') else (o, raised(o, put)) if o.name.startswith('C0') else (o, put) for o, put in OUTFIT]; assert OUTFIT[0][0].name.startswith('C2'); log('outfit tied to the cloth'); X_ = D.C[D.last:D.last + N].astype(float); fork = get_context('fork') if sys.platform != 'win32' else InTurn()
    for turn in range(2):          # the cloth makes room for body, shirt and boots; what it gives way is evened over the frames, or it would flicker
        with fork.Pool(8) as pool: r = pool.map(cleared, range(N), 1)
        give = np.array([x for x, _ in r]) - X_; X_ = X_ + (even(give, ((-1, .25), (0, .5), (1, .25))) if turn == 0 else give); log('cloth moved out', round(max(m for _, m in r), 2), 'cm at most')
    BELT = next(p for o, p in OUTFIT if o.name.startswith('C4'))
    with fork.Pool(8) as pool: rings = pool.map(waist, range(N), 1)
    BELT.steady(BONES, rings)
    with fork.Pool(8) as pool: holds = pool.map(held, range(N), 1)
    JOY = json.loads((OUT / f'{NAME}_parts.json').read_text()) if NAME.endswith('Cheer') else None; BELT.hang.run(X_, BONES, holds, **(dict(sub=12, rounds=2, fps=JOY['fps'], loop=(JOY['up'], JOY['up'] + JOY['loop'])) if JOY else {})); log('straps hung')
    with fork.Pool(8) as pool: R = pool.map(dressed, range(N), 1)
    frame = [(D.k0 + D.last + s - D.start) % N for s in range(N)]; order = np.argsort(frame); parts = []; log('dressed', N, 'frames')
    for i, (o, _) in enumerate(OUTFIT):
        A = np.array([R[s][i] for s in order], float); JOY and log(o.name, 'loop inside was open by', round(shut(A, JOY), 2), 'cm'); m = o.data; T, L, slot, (uv,) = corners(m, 'weave'); rest = even(A, ((-1, -1), (0, 2), (1, -1))); jump = np.linalg.norm(rest, axis=2); names = [x.name.split('.')[0] for x in m.materials]; name = np.array(names, object)[slot]; gold = np.full((len(T), 3, 2), -1.)
        if o.name.split('.')[0] == 'C2': pic, gold = embroidery(o, np.array([x.co[:] for x in m.vertices]) * 100); name = np.array([a + ('+' + b if b else '') for a, b in zip(name, pic)], object)
        nor = []
        for a in A: m.vertices.foreach_set('co', (a / 100).astype(np.float32).ravel()); m.update(); q = np.empty(len(m.loops) * 3, 'f'); m.corner_normals.foreach_get('vector', q); nor.append(q.reshape(-1, 3)[L])
        key, first, own = np.unique(np.c_[T.ravel(), np.round(nor[0] * 20)].astype(int), axis=0, return_index=True, return_inverse=True); parts.append(dict(pos=A[:, T.ravel()[first]], nor=np.array(nor)[:, first], tri=own.reshape(-1, 3), uv=uv, gold=gold, name=name, part=np.full(len(T), o.name.split('.')[0]))); log(o.name, len(T), 'triangles', len(first), 'points, unevenness from frame to frame (95 %, most)', np.percentile(jump, 95).round(2), jump.max().round(2), 'cm')
    base = np.cumsum([0] + [p['pos'].shape[1] for p in parts]); tri = np.concatenate([p['tri'] + b for p, b in zip(parts, base)]); pos, nor = np.concatenate([p['pos'] for p in parts], 1), np.concatenate([p['nor'] for p in parts], 1); uv, gold, name, part = (np.concatenate([p[k] for p in parts]) for k in ('uv', 'gold', 'name', 'part')); LODS = []
    if (OUT / f'{NAME}_thin.npz').exists():          # thin.py: only what the camera needs, near and far away
        H = np.load(OUT / f'{NAME}_thin.npz'); c = tri.ravel(); assert int(H['corners']) == len(c) and np.abs(H['check'] - uv.reshape(-1, 2)[::97]).max() < 1e-4, 'thin.py saw another outfit'; at = [c[H[f'at{l}']] for l in (1, 2, 3)]; used = np.unique(np.concatenate([a.ravel() for a in at])); LODS = [(np.searchsorted(used, a), H[f'name{l}'].astype(object), H[f'uv{l}'], H[f'gold{l}']) for l, a in zip((1, 2, 3), at)]; pos, nor = pos[:, used], nor[:, used]; tri, name, uv, gold = LODS[0]; part = np.full(len(tri), ''); base = [len(used)]
    count = base[-1]; blocks = -(-count // WIDE); mean = (pos.min(0) + pos.max(0)) / 2; log('all', len(tri), 'triangles', count, 'points; picture', WIDE, 'x', blocks * N)
    F_ = D.FLIP; big = np.zeros((blocks * N, WIDE, 4), np.float32); small = np.zeros((blocks * N, WIDE, 3), np.uint8); i = np.arange(count); x, y = i % WIDE, i // WIDE * N
    for k in range(N): big[y + k, x, :3] = (pos[k] - mean) * F_; big[y + k, x, 3] = 1; small[y + k, x] = np.round((D.unit(nor[k] * F_) * .5 + .5) * 255)          # in the engine's axes
    import OpenImageIO as oiio
    for f, a, kind in ((f'{NAME}_pos.exr', big, 'half'), (f'{NAME}_nor.png', small, 'uint8')): s = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], kind); s.attribute('oiio:ColorSpace', 'Linear') if kind == 'half' else None; q = oiio.ImageOutput.create(str(OUT / f)); q.open(str(OUT / f), s); q.write_image(np.ascontiguousarray(a)); q.close()
    names = sorted(set(name)); spot = np.c_[(x + .5) / WIDE, 1 - (i // WIDE + .5) / blocks]
    for l, (tri_, name_, uv_, gold_) in enumerate(LODS or [(tri, name, uv, gold)]):
        n = NAME + (f'_lod{l}' if l else ''); on, t = np.unique(tri_, return_inverse=True); m = bpy.data.meshes.new(n); m.from_pydata((mean[on] / 100).tolist(), [], t.reshape(-1, 3).tolist()); assert len(m.polygons) == len(tri_); own = sorted(set(name_)); [m.materials.append(bpy.data.materials.get(k) or bpy.data.materials.new(k)) for k in own]; m.polygons.foreach_set('material_index', np.searchsorted(np.array(own, str), name_.astype(str))); m.polygons.foreach_set('use_smooth', np.ones(len(tri_), bool))
        for k, u in (('weave', uv_), ('gold', gold_), ('spot', spot[tri_])): m.uv_layers.new(name=k).data.foreach_set('uv', u.astype(np.float32).ravel())
        o = bpy.data.objects.new(n, m); bpy.context.scene.collection.objects.link(o); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=str(OUT / f'{n}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False); log(n, len(tri_), 'triangles', len(on), 'points')
    bpy.ops.object.select_all(action='DESELECT'); v = [D.Z[f'boat_{k}_v'].astype(float) for k in D.PARTS]; j = np.cumsum([0] + [len(x) for x in v]); f = np.concatenate([D.Z[f'boat_{k}_f'] + b for k, b in zip(D.PARTS, j)])
    for n_, p, t, c in (('stand_paddle', D.Z['paddle_v'] * D.FLIP, D.Z['paddle_f'], 'wood_paddle'), ('stand_boat', np.concatenate(v), f, 'stand_in')): m = bpy.data.meshes.new(n_); m.from_pydata((p / 100).tolist(), [], t.tolist()); m.materials.append(bpy.data.materials.new(c)); m.uv_layers.new(name='weave'); o = bpy.data.objects.new(n_, m); bpy.context.scene.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o          # plain stand-ins until the real paddle is made and the boat is there
    bpy.ops.export_scene.fbx(filepath=str(OUT / f'{NAME}_stand.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, use_tspace=False)
    json.dump(dict(who=D.who, clip=str(D.Z['clip']) if 'clip' in D.Z else 'Row_Port' if 'port' in D.Z and D.Z['port'] else 'Row_Hat', frames=N, wide=WIDE, blocks=int(blocks), points=int(count), lods=len(LODS) or 4, slots=names, tools=[[[m[:3, 3].round(4).tolist(), m[:3, 0].round(5).tolist(), m[:3, 2].round(5).tolist()] for m in p] for p in (D.Z['paddle_m'] if D.Z['paddle_m'].ndim == 4 else D.Z['paddle_m'][None])], reach=np.abs(pos - mean).max((0, 1)).round(1).tolist()), open(OUT / f'{NAME}.json', 'w')); np.savez_compressed(OUT / f'{NAME}_baked.npz', pos=pos.astype(np.float32), tri=tri, name=name.astype(str), uv=uv.astype(np.float32), gold=gold.astype(np.float32), part=part.astype(str)); log('written', names)
