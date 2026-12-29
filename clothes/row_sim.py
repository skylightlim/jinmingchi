"""row_sim.py: the robe on a rower who sits down and paddles. The finished drape of sew.py moves with his real body (rowbody.py) past bench, planks and rail.
  blender -b --factory-startup -t 4 -P clothes/row_sim.py -- Kelvin --drape C2_sim_draft --out plain [--seat Seat0] [--strokes 3] [--port] [--tie]      -> clothes/out/row/<out>.npz
--port: he paddles on the other side (body, boat and paddle mirrored, the robe not: it closes on his right as always). --drum: he is the drummer (clip Drum, drum seat, drum, both sides of the hull, two sticks). --steer: he is the steersman (clip Steer): he stands on the stern deck, raises his arms, the oar comes in below the sleeves, his hands come down on it. --win pump --after Kelvin_Row --strokes 1: from the catch before the last stroke of that run his own joy (cheers.py: pump, spear, wave, roar; --drum sticks, --steer fist), its loop twice, and back. Then row_look.py for pictures and numbers. cm outside, metres inside the solver. Seat top z = 0, he faces -y, his left is +x."""
import json, math, sys, subprocess, ctypes; from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent / 'boat')]
import sew, rowbody
from hullform import section
from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index('--') + 1:]; sew.CACHE = HERE / 'out/cache' / A[0]                 # the robe was draped on Kelvin; refit.py -- <who> drape carries it to another man
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
S = json.loads((HERE.parent / 'boat/spec.json').read_text()); FLIP = rowbody.FLIP; ease = lambda t: (lambda q: q * q * (3 - 2 * q))(np.clip(t, 0, 1)); FLOOR = -27.5; PORT = '--port' in A; DRUM = '--drum' in A; STEER = '--steer' in A; WIN = '--win' in A; SIDE = np.array([-1. if PORT else 1., 1, 1]); UP = np.array([0, 0, 0.]) if STEER else np.array([0, -3., FLOOR + 17])       # he starts standing over the bench, hem above it, so that the side slits let the front panel fall before it and the back panel behind it


# ---- his movement: standing in front of the bench, sitting upright with raised arms, then the stroke
def quat(m):
    from mathutils import Matrix
    return np.array([Matrix(a.tolist()).to_quaternion()[:] for a in m[:, :3, :3]])
def local(B, G): return np.array([G[i] if p < 0 else np.linalg.inv(G[p]) @ G[i] for i, p in enumerate(B.parent)])
def order(B):
    done, o = set(), []
    while len(o) < len(B.parent):
        for i, p in enumerate(B.parent):
            if i not in done and (p < 0 or p in done): o.append(i); done.add(i)
    return o
def world(B, L):
    G = L.copy()
    for i in B.order:
        if B.parent[i] >= 0: G[i] = G[B.parent[i]] @ L[i]
    return G
def between(B, a, b, t):
    """pose from local matrices a to b"""
    from mathutils import Quaternion
    q, r = quat(a), quat(b); out = a.copy(); out[:, :3, 3] = a[:, :3, 3] * (1 - t) + b[:, :3, 3] * t
    for i in range(len(q)): out[i, :3, :3] = np.array(Quaternion(q[i]).slerp(Quaternion(r[i]), t).to_matrix())
    return out
def aim(B, G, bone, child, way):
    """turn a bone (and all below it) so that it points along way"""
    from mathutils import Vector
    i, c = B.names.index(bone), B.names.index(child); d = G[c, :3, 3] - G[i, :3, 3]; R = np.eye(4); R[:3, :3] = np.array(Vector(d).rotation_difference(Vector(way)).to_matrix()); P = G[i, :3, 3].copy(); below = {i}
    for k in B.order:
        if B.parent[k] in below: below.add(k)
    for k in below: G[k, :3, 3] -= P; G[k] = R @ G[k]; G[k, :3, 3] += P
    return G


CHEER = {}
def movement(B, strokes, seat):
    """[bones per frame], first frame of the stroke clip in it, sideways shift of the hull per frame. Engine axes."""
    row = B.clip('Drum' if DRUM else 'Steer' if STEER else 'Row')[:-1]; row = B.mirror(row) if PORT else row; n = len(row); low = B.names.index('hand_l' if PORT else 'hand_r'); k0 = 0 if STEER else int(row[:, low, 2, 3].argmax()); B.order = order(B); print('the stroke begins at clip frame', k0, 'lower hand highest,', row[k0, low, 2, 3].round(1), flush=True)
    stand = B.rest.copy(); stand[:, :3, 3] += UP; goal = row[k0]
    up = local(B, B.rest); g = local(B, goal)
    for i, b in enumerate(B.names):
        if any(b.startswith(x) for x in ('root', 'pelvis', 'thigh', 'calf', 'foot', 'ball')): up[i] = g[i]
    sit = world(B, up); hip = sit[B.names.index('pelvis'), :3, 3]
    for s, x in (('l', 1), ('r', -1)):
        if not STEER and goal[B.names.index('foot_' + s), 1, 3] < goal[B.names.index('calf_' + s), 1, 3]: sit = aim(B, sit, 'calf_' + s, 'foot_' + s, (0, .12, -1))     # the tucked leg goes under the bench last
        sit = aim(B, sit, 'upperarm_' + s, 'lowerarm_' + s, (x * .75, .62, .12)); sit = aim(B, sit, 'lowerarm_' + s, 'hand_' + s, (x * .45, .85, .22))
    a, b, c = local(B, stand), local(B, sit), g; M, H = [], []
    for f in range(44): M.append(world(B, between(B, a, b, float(ease(f / 40))))); H.append((46 if DRUM else -46 if STEER else -46 * SIDE[0]) * (1 - float(ease((f - 8) / 30))))
    for f in range(30): M.append(world(B, between(B, b, c, float(ease((f + 1) / 26))))); H.append(0.)
    if STEER: M[44:44] = [M[43]] * 16; H[44:44] = [0.] * 16          # arms up until the oar is there
    start = len(M)
    for f in range(strokes * n + 1): M.append(row[(k0 + f) % n]); H.append(0.)
    if WIN:          # the joy: up, the loop twice (row_loop.py closes it), down again the way it came up, a moment of rest
        Z = np.load(rowbody.M / f"{B.who}_cheer_{opt('--win')}.npz"); F, W, u, l, d = Z['bones'], Z['tools'], int(Z['up']), int(Z['loop']), int(Z['down']); m = np.diag([-1., 1, 1, 1]); F, W = (B.mirror(F), m @ W @ m) if PORT else (F, W); assert np.abs(F[0] - M[-1]).max() < 1e-3, 'cheers.py begins in another picture: run it again'
        i = [*range(1, u + l + 1), *range(u + 1, u + l + 1), *range(u + l + 1, u + l + d + 1), *([0] * 14)]; CHEER.update(end=len(M) - 1, up=u, loop=l, down=d, way=np.concatenate([W[:, :1], W[:, i]], 1)); M += [F[k] for k in i]; H += [0.] * len(i)
    return np.array(M), start, k0, n, H


# ---- things that do not give way
def box(lo, hi): v = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float); q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; return v, np.array([t for a, b, c, d in q for t in ((a, b, c), (a, c, d))])
def outward(v, f): a = v[f]; return f if np.einsum('ij,ij->i', a[:, 0] - v.mean(0), np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])).sum() > 0 else f[:, ::-1]
def strip(R):
    """closed rings (stations, points, 3) joined to a tube"""
    n, m = R.shape[:2]; i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij'); q = np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m], -1).reshape(-1, 4); f = np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]; v = R.reshape(-1, 3); a = v[f]; c = np.repeat(R.mean(1), m, 0)[f[:, 0]]; d = np.einsum('ij,ij->i', a.mean(1) - c, np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])); return v, f
def boat(seat):
    """bench, floor, planks and rail beside one seat, in the rower's own axes; his paddle side is always his right here (the other side is the mirror image)"""
    q = next(x for x in S['crew']['rowers'] if x['name'] == seat); zs = abs(q['z']) if (q['z'] > 0) == (q['paddles_to'] == 'starboard') else -abs(q['z']); own = lambda x, y, z: np.stack([-(z - zs), -(x - q['x']), y - q['y']], -1); t = next(x for x in S['thwarts']['list'] if x['seat'] == seat); T = S['planking']['thickness']; L = S['rail']; parts = {}
    X = np.arange(q['x'] - 95, q['x'] + 150, 6.); s = np.linspace(.25, 1, 26); z, y, _ = section(X, s); d = np.stack([np.gradient(z, axis=1), np.gradient(y, axis=1)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); zi, yi = z - T * d[..., 1], y + T * d[..., 0]
    ring = np.concatenate([np.stack([np.repeat(X[:, None], 26, 1), y, z], -1), np.stack([np.repeat(X[:, None], 26, 1), yi, zi], -1)[:, ::-1]], 1); v, f = strip(own(ring[..., 0], ring[..., 1], ring[..., 2])); parts['planks'] = v, f
    a, h = [-L['inboard_of_plank_face'], L['outboard_of_plank_face']], L['height']; c = [(a[0], 0), (a[1], 0), (a[1], h - 1.4), (a[1] - 1.4, h), (a[0] + 1.4, h), (a[0], h - 1.4)]; ring = np.stack([np.stack([X, y[:, -1] + b, z[:, -1] + e], -1) for e, b in c], 1); parts['rail'] = strip(own(ring[..., 0], ring[..., 1], ring[..., 2]))
    for k in parts:                                    # which way is out: a point well outboard must see a face that looks at it
        v, f = parts[k]; p = np.array([v[:, 0].min() - 30, v[:, 1].mean(), v[:, 2].mean()]); n = BVHTree.FromPolygons(v.tolist(), f.tolist()).find_nearest(p.tolist()); parts[k] = v, f if (p - np.array(n[0])) @ np.array(n[1]) > 0 else f[:, ::-1]
    for k, lo, hi in (('bench', (t['x_from'], 18, -60), (t['x_to'], 22, t['length_back_edge'] / 2)), ('floor', (q['x'] - 90, -9, -60), (q['x'] + 140, -5.5, 45))): v, f = box(lo, hi); v = own(*v.T); parts[k] = v, outward(v, f)
    return {k: (v * SIDE, f[:, ::-1] if PORT else f) for k, (v, f) in parts.items()}


def stern_place():
    """the deck he stands on and the hull on both sides, in the steersman's own axes (he faces the bow)"""
    q, t, L, T = S['crew']['steersman'], next(x for x in S['floors'] if x['name'] == 'steersman deck'), S['rail'], S['planking']['thickness']; own = lambda x, y, z: np.stack([-z, -(x - q['x']), y - q['y']], -1); parts = {}
    X = np.arange(q['x'] - 100, q['x'] + 110, 6.); z, y, _ = section(X, np.linspace(.05, 1, 26)); z = np.abs(z); n = np.stack([np.gradient(z, axis=1), np.gradient(y, axis=1)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); zi, yi = z - T * n[..., 1], y + T * n[..., 0]; X_ = np.repeat(X[:, None], 26, 1); i = np.abs(X - q['x']).argmin(); wide = float(np.interp(t['top_y'], yi[i], zi[i])); print(f"deck {wide:.0f} cm to each side, rail {y[i, -1] + L['height'] - q['y']:.0f} cm above it and {z[i, -1]:.0f} cm out", flush=True)
    v, f = box((t['x_from'], t['top_y'] - t['thickness'], -wide), (t['x_to'], t['top_y'], wide)); v = own(*v.T); parts['floor'] = v, outward(v, f)
    ring = np.concatenate([np.stack([X_, y, z], -1), np.stack([X_, yi, zi], -1)[:, ::-1]], 1); a, h = [-L['inboard_of_plank_face'], L['outboard_of_plank_face']], L['height']; c = [(a[0], 0), (a[1], 0), (a[1], h - 1.4), (a[1] - 1.4, h), (a[0] + 1.4, h), (a[0], h - 1.4)]; rail = np.stack([np.stack([X, y[:, -1] + b, z[:, -1] + e], -1) for e, b in c], 1)
    for k, r in (('planks', ring), ('rail', rail)): v, f = strip(own(r[..., 0], r[..., 1], r[..., 2])); p = np.array([v[:, 0].min() - 30, v[:, 1].mean(), v[:, 2].mean()]); m = BVHTree.FromPolygons(v.tolist(), f.tolist()).find_nearest(p.tolist()); f = f if (p - np.array(m[0])) @ np.array(m[1]) > 0 else f[:, ::-1]; parts[k] = v, f; parts[k + '2'] = v * [-1, 1, 1], f[:, ::-1]
    return parts
def oar():
    """the steering oar along its own +z from the handle's end, and its place in every frame; the blade stands upright"""
    o = S['steering_oar']; b = o['blade']; a = np.linspace(0, 2 * math.pi, 14, endpoint=False); L = o['length']; r0, r1 = o['shaft_radius_handle'], o['shaft_radius_blade']; ring = lambda rx, ry, z: np.c_[rx * np.cos(a), ry * np.sin(a), np.full(14, z)]; R = [ring(.01, .01, 0), ring(r0 * .8, r0 * .8, .01), ring(r0, r0, .5)] + [ring(r0 + (r1 - r0) * u, r0 + (r1 - r0) * u, .5 + u * (L - b['length'] - .5)) for u in np.linspace(.05, 1, 14)] + [ring(w * b['width'] / 2, b['thickness'] / 2, L - b['length'] * (1 - u)) for u, w in ((.12, .7), (.25, 1), (.9, 1), (.99, .85))] + [ring(.01, .01, L)]
    v, f = strip(np.stack(R)); f = outward(v, f); M = rowbody.matrices(dict(enumerate(json.loads((rowbody.M / 'retarget_Steersman_Steer_tools.json').read_text())['tools']['oar'])), range(97))[:-1]
    for m in M: d = m[:3, 2]; h = np.cross(d, [0, 0, 1]); h /= np.linalg.norm(h); m[:3, 0] = np.cross(h, d); m[:3, 1] = np.cross(d, m[:3, 0])
    return v, f[:, ::-1], M
def turned(profile, m=36): a = np.linspace(0, 2 * math.pi, m, endpoint=False); v, f = strip(np.stack([np.c_[r * np.cos(a), r * np.sin(a), np.full(m, z)] for r, z in [(.01, profile[0][1]), *profile, (.01, profile[-1][1])]])); return v, outward(v, f)          # (radius, height) from bottom to top
def drum_place():
    """the drummer's bench, deck, drum with its stand and the hull on both sides, in his own axes (he faces the stern)"""
    q, t, d, s_ = S['crew']['drummer'], S['drummer_seat'], S['drum'], S['drum_stand']; own = lambda x, y, z: np.stack([z, x - q['x'], y - q['y']], -1); T = S['planking']['thickness']; L = S['rail']; parts = {}
    for k, lo, hi in (('bench', (q['x'] - t['front_to_back'] / 2, t['top_y'] - t['thickness'], -t['length'] / 2), (q['x'] + t['front_to_back'] / 2, t['top_y'], t['length'] / 2)), ('floor', (300, s_['deck_y'] - 2, -46), (q['x'] + 60, s_['deck_y'], 46)), *((f'leg{i}', (g['x'] - g['size'] / 2, s_['deck_y'], g['z'] - g['size'] / 2), (g['x'] + g['size'] / 2, s_['ring']['bottom_y'], g['z'] + g['size'] / 2)) for i, g in enumerate(s_['legs']))): v, f = box(lo, hi); v = own(*v.T); parts[k] = v, outward(v, f)
    mid = (d['body_bottom_y'] + d['skin_top_y']) / 2; v, f = turned([(s_['ring']['radius'] + s_['ring']['width'] / 2, s_['ring']['bottom_y']), (s_['ring']['radius'] + s_['ring']['width'] / 2, d['body_bottom_y']), *((d['body_radius_at_head'] + (d['body_radius_greatest'] - d['body_radius_at_head']) * math.cos(u * math.pi / 2), mid + u * (d['skin_top_y'] - d['body_bottom_y']) / 2) for u in np.linspace(-1, 1, 9))]); parts['drum'] = v + [0, d['centre_x'] - q['x'], -q['y']], f
    X = np.arange(q['x'] - 135, q['x'] + 60, 6.); z, y, _ = section(X, np.linspace(.05, 1, 26)); z = np.abs(z); n = np.stack([np.gradient(z, axis=1), np.gradient(y, axis=1)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); zi, yi = z - T * n[..., 1], y + T * n[..., 0]; X_ = np.repeat(X[:, None], 26, 1)
    ring = np.concatenate([np.stack([X_, y, z], -1), np.stack([X_, yi, zi], -1)[:, ::-1]], 1); a, h = [-L['inboard_of_plank_face'], L['outboard_of_plank_face']], L['height']; c = [(a[0], 0), (a[1], 0), (a[1], h - 1.4), (a[1] - 1.4, h), (a[0] + 1.4, h), (a[0], h - 1.4)]; rail = np.stack([np.stack([X, y[:, -1] + b, z[:, -1] + e], -1) for e, b in c], 1)
    for k, r in (('planks', ring), ('rail', rail)): v, f = strip(own(r[..., 0], r[..., 1], r[..., 2])); p = np.array([v[:, 0].max() + 30, v[:, 1].mean(), v[:, 2].mean()]); m = BVHTree.FromPolygons(v.tolist(), f.tolist()).find_nearest(p.tolist()); f = f if (p - np.array(m[0])) @ np.array(m[1]) > 0 else f[:, ::-1]; parts[k] = v, f; parts[k + '2'] = v * [-1, 1, 1], f[:, ::-1]
    return parts
def sticks():
    """one drum stick along its own +z from the grip, and the places of both in every frame"""
    d = S['drum']['sticks']; r = d['ball_radius']; b = [(r * math.cos(u), d['length'] + r * math.sin(u)) for u in np.linspace(-1.1, 1.5, 7)]; v, f = turned([(d['shaft_radius_grip'], 0), (d['shaft_radius_grip'], 12), (d['shaft_radius_tip'], d['length'] - r), *b], 14)
    T = json.loads((rowbody.M / 'retarget_Drummer_Drum_tools.json').read_text())['tools']; return v, f[:, ::-1], np.array([rowbody.matrices(dict(enumerate(T[k])), range(len(T[k])))[:-1] for k in ('stick_L', 'stick_R')])


def paddle():
    """shaft and blade as one solid, along its own +z from the top grip, and its place in every frame of the clip"""
    a = np.linspace(0, 2 * math.pi, 12, endpoint=False); L = [0, 3, 20, 40, 60, 69]; ring = lambda rx, ry, z: np.c_[rx * np.cos(a), ry * np.sin(a), np.full(12, z)]; R = np.stack([ring(1.7, 1.7, z) for z in L] + [ring(w, 1.7 - .1 * i, 70 + 47 * i / 9) for i, w in enumerate(S['paddle']['blade']['half_width_from_shoulder_to_tip'])]); v, f = strip(R); n = len(v); v = np.r_[v, [[0, 0, 0], [0, 0, 117]]]; j = np.arange(12); f = np.r_[f, np.c_[np.full(12, n), j, (j + 1) % 12], np.c_[np.full(12, n + 1), n - 12 + (j + 1) % 12, n - 12 + j]]; c = v[f]; m = np.zeros(3); f = f if np.einsum('ij,ij->i', c[:, 0] - [0, 0, 60], np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])).sum() > 0 else f[:, ::-1]
    import grip; M = grip.paddle(rowbody.M)[:-1]
    if SIDE[0] < 0: m = np.diag([-1., 1, 1, 1]); M = m @ M @ m          # port: the mirror picture
    return v, f[:, ::-1], M                                                                                                      # turned over with the mirrored y


def look(C, solids, clear):
    """Cloth.touch, but asking only for points that are anywhere near"""
    C.planes = []
    for bvh, f, vel, reach, lo, hi in solids:
        I = np.where((C.x > lo - reach).all(1) & (C.x < hi + reach).all(1))[0]; hit = [(i, *h) for i, h in zip(I.tolist(), (bvh.find_nearest(x, reach) for x in C.x[I].tolist())) if h[0] is not None]
        if hit: C.planes.append((np.array([h[0] for h in hit]), np.array([h[1][:] for h in hit]), np.array([h[2][:] for h in hit]), vel[f[[h[3] for h in hit]]].mean(1), clear))


def fists(B, G):
    """each hand as one smooth closed fist, as it holds the paddle: (points relative to the hand bone's frame G, faces), and which body points it replaces"""
    import bmesh
    v = B.skin(G); out, gone = [], np.zeros(len(v), bool); main = B.i[np.arange(len(v)), B.w.argmax(1)]
    for s in 'lr':
        h = B.names.index('hand_' + s); below = {h}
        for k in B.order:
            if B.parent[k] in below: below.add(k)
        m = np.isin(main, list(below)); gone |= m; b = bmesh.new(); [b.verts.new(p) for p in v[m]]; r = bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.delete(b, geom=[x for x in b.verts if not x.link_faces], context='VERTS'); bmesh.ops.triangulate(b, faces=b.faces)
        for _ in range(2): bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if e.calc_length() > 1.8], cuts=1); bmesh.ops.triangulate(b, faces=b.faces)
        for _ in range(5): bmesh.ops.smooth_vert(b, verts=b.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        b.verts.index_update(); x = np.array([p.co[:] for p in b.verts]); f = np.array([[p.index for p in q.verts] for q in b.faces]); b.free(); f = outward(x, f); inv = np.linalg.inv(G[h]); out.append((h, x @ inv[:3, :3].T + inv[:3, 3], f))
    return out, gone


def thick(B):
    """his skin with what he wears below the robe: boots to 32 cm, a close white sleeve on each arm (row_dress.py)"""
    v, f = B.v, B.f; a = v[f]; fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); n = np.stack([sum(np.bincount(f[:, i], fn[:, k], len(v)) for i in range(3)) for k in range(3)], 1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; n *= np.sign((n * (v - [0, 3, 95]))[np.abs(v[:, 0]) < 15].sum())
    names = [b.startswith(('lowerarm', 'upperarm')) for b in B.names]; arm = (B.w * np.array(names, float)[B.i]).sum(1); boot = 1.1 * np.clip((33 - v[:, 2]) / 2, 0, 1); return v + n * np.maximum(boot, .3 * arm)[:, None]


def hat(B):
    """head and cap of the hat as one simple closed shape on the head bone"""
    import bmesh
    h = np.load(HERE / f"out/row/hat{'' if B.who == 'Kelvin' else '_' + B.who}.npy").astype(float) * FLIP; h = h[np.abs(h[:, 0]) < 11]; hb = (rowbody.M / f'{B.who}_head.bin').read_bytes(); k = np.frombuffer(hb, '<f4', 24049 * 3, 8).reshape(-1, 3).astype(float); k = k[k[:, 2] > 158][::9]
    b = bmesh.new(); [b.verts.new(p) for p in np.r_[h[::2], k]]; r = bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.delete(b, geom=[x for x in b.verts if not x.link_faces], context='VERTS'); bmesh.ops.triangulate(b, faces=b.faces); b.verts.index_update(); v = np.array([p.co[:] for p in b.verts]); f = np.array([[p.index for p in q.verts] for q in b.faces]); b.free(); return v, outward(v, f)[:, ::-1]


def web(P):
    """closed shape round a set of points, faces as numbers of these points: spans the bend of the tucked knee, or the skirt is caught in it when he sits down"""
    import bmesh
    b = bmesh.new(); [b.verts.new(p) for p in P.tolist()]; b.verts.index_update(); r = bmesh.ops.convex_hull(b, input=b.verts); f = np.array([[v.index for v in t] for q in b.faces for t in ([q.verts[0], q.verts[i], q.verts[i + 1]] for i in range(1, len(q.verts) - 1))]); b.free(); return outward(P, f)


def laid(gid, G, drape, cache):
    Z = dict(np.load(cache / f'{drape}.npz')); keys = [str(k) for k in Z['keys']]
    if opt('--from'):                                  # the coarse cloth takes the place of the fine drape the finished garments were made on, point by point through the cutting pattern
        Y = np.load(cache / f"{opt('--from')}.npz"); base = {}; at = 0
        for k in (str(k) for k in Y['keys']): base[k] = at; at += len(Y[f'V|{k}'])
        P, far = [], 0
        for k in keys:
            V, T = Y[f'V|{k}'].astype(float), Y[f'F|{k}']; tree = BVHTree.FromPolygons(np.c_[V, np.zeros(len(V))].tolist(), T.tolist()); h = [tree.find_nearest((*p, 0)) for p in Z[f'V|{k}'].tolist()]; t = T[[x[2] for x in h]]; p = np.array([x[0][:2] for x in h]); far = max(far, max(x[3] for x in h)); u, v, w_ = V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]], p - V[t[:, 0]]; D = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]; b1, b2 = (w_[:, 0] * v[:, 1] - w_[:, 1] * v[:, 0]) / D, (u[:, 0] * w_[:, 1] - u[:, 1] * w_[:, 0]) / D
            P.append(np.einsum('nk,nkc->nc', np.c_[1 - b1 - b2, b1, b2], Y['xw'][Y['grp'][t + base[k]]].astype(float)))
        P = np.concatenate(P); n_ = np.bincount(Z['grp']); new = np.stack([np.bincount(Z['grp'], P[:, c]) for c in range(3)], 1) / n_[:, None]; apart = np.linalg.norm(P - new[Z['grp']], axis=1).max(); print(f'coarse cloth laid on the fine drape: pattern edges differ by {far:.2f} cm, seams by {apart:.2f} cm, moved {np.linalg.norm(new - Z["xw"], axis=1).mean():.2f} cm on average'); Z['xw'] = new
    return Z
def cut_larger(flat, a, b):
    """refit.py gave another man the robe by stretching it, so for him it is cut larger: every triangle of the pattern grows until the cloth on him (b) is as tight as it was on Kelvin (a)"""
    E = np.stack([flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]], 2); I = np.linalg.inv(E); C_ = []
    for x in (a, b): M_ = np.stack([x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]], 2) @ I; w, v = np.linalg.eigh(np.einsum('nki,nkj->nij', M_, M_)); C_.append(np.einsum('nij,nj,nkj->nik', v, np.sqrt(np.maximum(w, 1e-6)), v))
    U = np.linalg.inv(C_[0]) @ C_[1]; u, s, vt = np.linalg.svd(U); s = np.clip(s, .85, 1.6); Q = np.einsum('nji,nj,njk->nik', vt, s, vt) @ E; print('cut larger for him: along the threads', np.percentile(s, [5, 50, 95]).round(2), 'times')
    r = np.zeros_like(flat); r[:, 1], r[:, 2] = Q[:, :, 0], Q[:, :, 1]; return r


def cloth(gid, drape, q):
    """the solver of sew.py, filled with the finished drape"""
    G = sew.Garment('C', gid, q); G.mesh(); Z = laid(gid, G, drape, sew.CACHE); keys = [str(k) for k in Z['keys']]; assert keys == list(G.V) and all(len(Z[f'V|{k}']) == len(G.V[k]) for k in keys), 'drape and pattern differ: use the quality it was made with'
    R0 = np.concatenate([G.V[k] for k in keys]); F, f, w = Z['f'], Z['fw'], Z['grp']; a = lambda k: 2 if G.P[k].double else 1; per = lambda val: np.concatenate([np.full(len(G.F[k]), float(val(k))) for k in keys]); fab = lambda k: sew.FAB[G.P[k].fab]
    gsm = per(lambda k: fab(k)['weight_gsm'] * (a(k) + .7 * (a(k) > 1))); stiff = per(lambda k: sew.BEND[fab(k)['stiffness']] * (6 if a(k) > 1 else 1)); shear = per(lambda k: sew.SHEAR[fab(k)['stiffness']] * (6 if a(k) > 1 else 1))
    flat = R0[F] / 100; f_ = Z['fw']; flat = flat if A[0] == 'Kelvin' else cut_larger(flat, laid(gid, G, drape, HERE / 'out/cache/Kelvin')['xw'][f_] / 100, Z['xw'][f_] / 100); e = np.concatenate([flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]], 1); area = np.abs(e[:, 0] * e[:, 3] - e[:, 1] * e[:, 2]) / 2; x = Z['xw'] / 100; mass = sum(np.bincount(f[:, i], area * gsm / 1000 / 3, len(x)) for i in range(3)); C = sew.Cloth(x, f, flat, mass, stiff, 1 / 24 / q['steps'], shear)
    piece = np.concatenate([np.full(len(G.V[k]), i) for i, k in enumerate(keys)]); C.rest = np.zeros((len(x), 3)); C.rest[w] = np.c_[R0 / 100, piece * 10.]; C.onseam = np.bincount(w) > 1; body = np.zeros(len(x), bool); body[w[np.array(['sleeve' not in keys[i] for i in piece])]] = True; flatw = np.zeros((len(x), 2)); flatw[w] = R0
    return G, C, body, flatw


def fast_step():
    """the same C loop with a higher speed limit: his hands move at up to 3.7 m/s"""
    if sys.platform == 'win32': sew.Cloth.lib = ctypes.CDLL(str(HERE / 'cloth_step_fast.dll')); return          # the 5060: the same C with 9 for 3, cl /O2 /arch:AVX2 /fp:precise /LD
    src = (HERE / 'cloth_step.c').read_text(); assert src.count('fmin(1, 3 / fmax(sp') == 1; d = HERE / 'out/row'; d.mkdir(parents=True, exist_ok=True); c, so = d / f'step_{opt("--out")}.c', d / f'step_{opt("--out")}.so'; c.write_text(src.replace('fmin(1, 3 / fmax(sp', 'fmin(1, 9 / fmax(sp')); subprocess.run(['cc', '-O3', '-march=native', '-ffp-contract=off', '-shared', '-fPIC', '-o', str(so), str(c), '-lm'], check=True); sew.Cloth.lib = ctypes.CDLL(str(so)); c.unlink()


def main():
    who, drape, seat = A[0], opt('--drape', 'C2_sim_draft'), opt('--seat', 'Seat0'); q = dict(sew.QUALITY['draft' if 'draft' in drape else 'mid']); q['steps'] = int(opt('--steps', q['steps'])); fast_step()
    B = rowbody.Body(who); M, start, k0, n, shift = movement(B, int(opt('--strokes', 3)), seat); hands, gone = fists(B, M[start]); keep = B.f[~gone[B.f].all(1)]; ob = drum_place() if DRUM else stern_place() if STEER else boat(seat); G, C, trunk, _ = cloth('C2', drape, q)
    faces = np.concatenate([keep[:, ::-1]] + [f + len(B.v) + sum(len(h[1]) for h in hands[:i]) for i, (_, _, f) in enumerate(hands)])           # turned over with the mirrored y below
    TV = thick(B); HV, hf = hat(B); hb = B.names.index('head'); hl = hf.tolist(); cap = lambda g: B.skin(g[:], HV, np.eye(8)[np.zeros(len(HV), int)], np.full((len(HV), 8), hb)) * FLIP / 100
    tucked = None if STEER else next((x for x in 'lr' if M[-1][B.names.index('foot_' + x), 1, 3] < M[-1][B.names.index('calf_' + x), 1, 3]), None); side = 1 if tucked == 'l' else -1; leg = np.where((B.v[:, 0] * side > 1) & (B.v[:, 2] > 14) & (B.v[:, 2] < 74) & (np.abs(B.v[:, 0]) < 30))[0]; _, k = np.unique(np.round(B.v[leg] / 2.6), axis=0, return_index=True); leg = leg[k]; print('knee web on', tucked, len(leg), 'points', flush=True)
    HD = rowbody.Head(B)          # neck and upper chest: without them the robe sinks into the hole they leave in the body model
    def skin(g): return np.concatenate([B.skin(g, TV, B.w, B.i)] + [x @ g[h][:3, :3].T + g[h][:3, 3] for h, x, _ in hands] + [HD.points(g, .5)]) * FLIP / 100
    P = skin(M[0]); t = P[faces]; vol = lambda f: np.einsum('ij,ij->i', P[f][:, 0], np.cross(P[f][:, 1], P[f][:, 2])).sum()
    nk = len(keep); faces[:nk] = faces[:nk] if vol(faces[:nk]) > 0 else faces[:nk, ::-1]; at = nk
    for _, _, f in hands: k = slice(at, at + len(f)); at += len(f); c = P[faces[k]] - P[np.unique(faces[k])].mean(0); faces[k] = faces[k] if np.einsum('ij,ij->i', c[:, 0], np.cross(c[:, 1], c[:, 2])).sum() > 0 else faces[k][:, ::-1]
    faces = np.concatenate([faces, HD.f + len(B.v) + sum(len(h[1]) for h in hands)])
    C.x = C.x + UP * FLIP / 100; C.v[:] = 0; lf = faces.tolist()
    # the collar is buttoned: the cloth round the neck goes with the skin below it. The belt only presses: the robe can slide under it, as cloth does
    X0 = C.x * 100 - UP * FLIP; ec, cn = sew.edges_of(C.F); rim = np.unique(ec[cn == 1]); rim = rim[(X0[rim, 2] > 140) & (np.abs(X0[rim, 0]) < 14)]; from_rim = np.min(np.linalg.norm(X0[:, None] - X0[rim][None, ::3], axis=2), 1); ring = np.where((from_rim < 1.7) & trunk)[0]
    tree = BVHTree.FromPolygons((B.v * FLIP).tolist(), B.f.tolist()); hit = [tree.find_nearest(p) for p in X0[ring].tolist()]; near = np.array([B.f[h[2]][np.linalg.norm(B.v[B.f[h[2]]] * FLIP - p, axis=1).argmin()] for h, p in zip(hit, X0[ring])]); bw, bi = B.w[near], B.i[near]; base = X0[ring] * FLIP; smooth_w = lambda g: B.skin(g, base, bw, bi) * FLIP / 100; SAT = 50
    hips = B.names.index('spine_01'); band = np.where(trunk & (np.abs(X0[:, 2] - 101.5) < 20))[0]; print(len(C.x), 'cloth points,', len(ring), 'at the collar', flush=True)
    box_ = lambda v: (v.min(0), v.max(0)); still = [(BVHTree.FromPolygons((v / 100).tolist(), f.tolist()), f, np.zeros_like(v), .04, *box_(v / 100)) for v, f in (ob[k] for k in [k for k in ('floor', 'bench') if k in ob] + [k for k in ob if k.startswith(('drum', 'leg'))])]; wall = [(*ob[k], -1 if k[-1] == '2' else 1) for k in ob if k.startswith(('planks', 'rail'))]; out = [C.x.copy() * 100]; part = q['steps'] // 10; pv, pf, PM = sticks() if DRUM else oar() if STEER else paddle(); TOOLS = PM if DRUM else PM[None]; tf = np.concatenate([pf + len(pv) * i for i in range(len(TOOLS))]); LEAD = 54 if STEER else 26; FROM = np.array([0, 20, 40]) if DRUM else np.array([-62, 0, 0]) if STEER else np.array([-12, 95, 12]) * SIDE; came = lambda i: 1 - float(ease((i - start + LEAD) / 22)); on_ = lambda p, i, j: CHEER['way'][j][i - CHEER['end']] if CHEER and i > CHEER['end'] else p[(k0 + i - start) % n]; PV = lambda i: np.concatenate([np.array(pv) @ on_(p, i, j)[:3, :3].T + on_(p, i, j)[:3, 3] if i >= start else np.array(pv) @ p[k0][:3, :3].T + p[k0][:3, 3] + FROM * came(i) for j, p in enumerate(TOOLS)]) * FLIP / 100; pl = tf.tolist(); fixed = None; stretch = []
    def hold(new, fr, now):          # these cloth points (point, place, normal, face of the skin, distance) go with the skin they lie on
        nonlocal ring, base, bw, bi
        if not new: return
        i = np.array([h[0] for h in new]); near = np.array([faces[h[3]][np.linalg.norm(now[faces[h[3]]] - C.x[h[0]], axis=1).argmin()] for h in new]); G_ = M[fr] @ B.back; A_ = np.einsum('nk,nkab->nab', B.w[near], G_[B.i[near]][:, :, :3]); here = C.x[i] * 100 * FLIP; r0 = np.linalg.solve(A_[:, :, :3], (here - A_[:, :, 3])[:, :, None])[:, :, 0]; ring = np.r_[ring, i]; base, bw, bi = np.r_[base, r0], np.r_[bw, B.w[near]], np.r_[bi, B.i[near]]
    def sits(fr, now):
        bt, sk = still[1][0], BVHTree.FromPolygons(now.tolist(), lf); new = [(i, *h) for i, h in ((i, sk.find_nearest(C.x[i].tolist(), .016)) for i in np.where(trunk & (C.x[:, 2] < .05) & (C.x[:, 2] > -.02))[0].tolist() if bt.find_nearest(C.x[i].tolist(), .016)[0] is not None) if h[0] is not None and h[2] < nk]; hold(new, fr, now); print('he sits on', len(new), 'points', flush=True)
    keep_ = HERE / f"out/row/{opt('--out')}_state.npz"; first = 0          # its state every 12 frames: --resume goes on from there
    if '--resume' in A and keep_.exists():
        z = np.load(keep_); first = int(z['fr']); C.x, C.v, C.pairs, C.side, ring, base, bw, bi = (z[k] for k in ('x', 'v', 'pairs', 'side', 'ring', 'base', 'bw', 'bi')); out, stretch = list(z['out'].astype(float)), list(z['stretch']); smooth_w = lambda g: B.skin(g, base, bw, bi) * FLIP / 100; print('goes on from frame', first, flush=True)
    if '--after' in A:          # --win: the cloth goes on from the approved robe, in the very picture where the game changes over from the stroke to the joy; and what lies on his front knee stays there, it slid off while he pumped
        w = np.load(HERE / f"out/row/{opt('--after')}.npz"); first = CHEER['end']; assert w['cloth'].shape[1] == len(C.x) and np.abs(w['bones'][:first + 1] - M[:first + 1]).max() < .02, 'the approved run moved differently'; out = list(w['cloth'][:first + 1].astype(float)); stretch = [0.] * (first + 1)
        if not STEER: C.x = out[SAT] / 100; sits(SAT, skin(M[SAT]))
        C.x = out[first] / 100; C.v[:] = (out[first] - out[first - 1]) / 100 * 24
        now = skin(M[first]); sk = BVHTree.FromPolygons(now.tolist(), lf); knees = [M[first][B.names.index('calf_' + x), :3, 3] * FLIP / 100 for x in ('' if STEER else 'lr' if DRUM else 'r' if tucked == 'l' else 'l')]; new = [(i, *h) for i, h in ((i, sk.find_nearest(C.x[i].tolist(), .02)) for i in (np.where(np.min([np.linalg.norm(C.x - k, axis=1) for k in knees], 0) < .15)[0].tolist() if knees else [])) if trunk[i] and h[0] is not None and h[2] < nk and h[1][2] > .35]; hold(new, first, now); print('on his knees', len(new), 'points; goes on after picture', first, 'of', opt('--after'), flush=True)
    for fr in range(first, len(M) - 1):
        if fr % 12 == 0 and fr > first: np.savez(str(keep_) + '.tmp.npz', fr=fr, x=C.x, v=C.v, pairs=C.pairs, side=C.side, ring=ring, base=base, bw=bw, bi=bi, out=np.array(out, np.float32), stretch=np.array(stretch)); Path(str(keep_) + '.tmp.npz').replace(keep_)
        now, nxt = skin(M[fr]), skin(M[fr + 1]); vel = (nxt - now) * 24; h0, h1 = shift[fr], shift[fr + 1]
        if h0 or h1 or fixed is None: fixed = [(BVHTree.FromPolygons(((v + [h0 * s_, 0, 0]) / 100).tolist(), f.tolist()), f, np.tile([(h1 - h0) * s_ / 100 * 24, 0, 0], (len(v), 1)), .04, *box_((v + [h0 * s_, 0, 0]) / 100)) for v, f, s_ in wall]
        if fr == SAT and not STEER: sits(fr, now)          # what he sits on stays under him, or every stroke draws the skirt a little further in
        c0, c1 = smooth_w(M[fr]), smooth_w(M[fr + 1]); looks = 2 if np.linalg.norm(vel, axis=1).max() < 1.5 else 5; p0, p1 = PV(fr), PV(fr + 1); q0, q1 = cap(M[fr]), cap(M[fr + 1]); T = [m[hips] @ B.back[hips] for m in (M[fr], M[fr + 1])]
        for k in range(10):
            if k % (10 // looks) == 0:
                t = k / 10; a = now + (nxt - now) * t; b = p0 + (p1 - p0) * t; e = q0 + (q1 - q0) * t; bvh = BVHTree.FromPolygons(a.tolist(), lf); look(C, still + fixed + ([(BVHTree.FromPolygons(b.tolist(), pl), tf, (p1 - p0) * 24, .04, *box_(b))] if fr >= start - LEAD else []) + [(BVHTree.FromPolygons(e.tolist(), hl), hf, (q1 - q0) * 24, .04, *box_(e))] + ([(lambda w, f: (BVHTree.FromPolygons(w.tolist(), f.tolist()), f, vel[leg], .05, *box_(w)))(a[leg], web(a[leg]))] if tucked else []) + [(bvh, faces, vel, .05, *box_(a))], .005)
                g = np.linalg.inv(T[0] + (T[1] - T[0]) * t); r = (C.x[band] * 100 * FLIP) @ g[:3, :3].T + g[:3, 3]; on = band[np.abs(r[:, 2] - 101.5) < 2.2]; hit = [(i, *h) for i, h in zip(on.tolist(), (bvh.find_nearest(x, .08) for x in C.x[on].tolist())) if h[0] is not None]
                if hit: N = np.array([h[2][:] for h in hit]); C.planes.append((np.array([h[0] for h in hit]), np.array([h[1][:] for h in hit]) + N * .011, -N, vel[faces[[h[3] for h in hit]]].mean(1), 0.))
            if k % 2 == 0: C.layers(.0025, q['h'] / 100 * .95)
            C.run(part, 2.0, mu=float(opt('--mu', .08))); C.x[ring] = c0 + (c1 - c0) * (k + 1) / 10; C.v[ring] = (c1 - c0) * 24
        if not np.isfinite(C.x).all(): sys.exit(f'cloth blew up at frame {fr}')
        out.append(C.x.copy() * 100); t = np.linalg.norm(np.einsum('tjd,tjk->tdk', C.G, C.x[C.F]), axis=2).max(1) - 1; stretch.append((t > .1).mean() * 100)
        if fr % 12 == 0: sew.log(f'frame {fr} of {len(M) - 1}: z {C.x[:, 2].min() * 100:.0f}..{C.x[:, 2].max() * 100:.0f}, stretched over 10 %: {stretch[-1]:.1f} % of the cloth, fastest {np.linalg.norm(C.v, axis=1).max():.1f} m/s')
    d = HERE / 'out/row'; np.savez_compressed(d / f"{opt('--out')}.npz", cloth=np.array(out, np.float32), faces=C.F, bones=M.astype(np.float32), start=start, k0=k0, n=n, who=who, seat='drum' if DRUM else 'stern' if STEER else seat, port=PORT, clip='Drum_Hat' if DRUM else 'Steer_Hat' if STEER else 'Row_Port' if PORT else 'Row_Hat', shift=np.array(shift), bodyfaces=faces, ring=ring, trunk=trunk, stretch=np.array(stretch), paddle_v=pv * FLIP, paddle_f=pf, paddle_m=PM, **{f'cheer_{k}': v for k, v in CHEER.items()}, **{f'boat_{k}_{a}': x for k, vf in ob.items() for a, x in zip('vf', vf)}); keep_.unlink(missing_ok=True); print('saved', opt('--out'), len(out), 'frames')
if __name__ == '__main__': main()
