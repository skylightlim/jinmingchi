"""Sews a garment from clothes/outfits.json and drapes it on the MetaHuman body.

  blender -b --factory-startup -t 4 -P clothes/sew.py -- A A3 [--quality draft|final] [--stage all|sim|lift|detail|render]
  blender -b --factory-startup -t 4 -P clothes/sew.py -- B B3 --quality mid        (outfit B is sewn on Epic's Kelvin, PERSON)

Stages (each can be run again alone; the sim result is kept in clothes/out/cache):
  sim     cut the flat pieces into even triangles, lay them on the body with the arms held out, pull the seams
          shut with Blender cloth sewing springs, lower the arms to the MetaHuman A pose, wait until it hangs still
  detail  rebuild every piece fine on top of the draped cloth: thickness, turned hems, seam ditches and allowances,
          raised bands, piping and stitches are real geometry; UVs come from the flat pattern at true size
  render  five pictures

Units: outfits.json is in cm; Blender in m, person faces -Y, her left is +X (Unreal x, -y, z).
"""
import bpy, json, math, sys, time
try: import resource
except ImportError: resource = None          # Windows, the 5060
import numpy as np
from collections import defaultdict
from pathlib import Path
from mathutils import Vector, bvhtree, geometry

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
MH = HERE.parent / 'metahuman' / 'out'
PERSON = {'A': 'body', 'B': 'Kelvin', 'C': 'Kelvin'}.get((sys.argv[sys.argv.index('--') + 1:] or ['A'])[0] if '--' in sys.argv else 'A', 'body')      # whose body the outfit is sewn on
CACHE = OUT / 'cache' / ('' if PERSON == 'body' else PERSON)
D = json.loads((HERE / 'outfits.json').read_text())
FAB = D['fabrics']

# h: triangle size of the simulated cloth, fine: triangle size of the finished mesh, along: step along hems (cm)
QUALITY = {'draft': dict(h=1.5, fine=0.8, along=0.5, steps=120, px=900, samples=48),
           'mid': dict(h=0.8, fine=0.45, along=0.3, steps=300, px=1300, samples=96),
           'final': dict(h=0.5, fine=0.35, along=0.25, steps=240, px=1800, samples=160)}

# What the pattern file does not say: how a garment is laid out before sewing.
# main: pieces that lie on the body in their own coordinates; follow: (piece, seam) laid flat beside an edge;
# bands: strips that stand on an edge; ride: strips stitched on top (not simulated, built in the detail stage);
# open: how far apart (cm) the wearer lets the two front bands hang;
# same: seams whose two sides run in the same direction in the file
LAYOUT = {
    'A3': dict(kind='coat', main=['A3_body'], follow=[('A3_sleeve', 'A3-s4'), ('A3_cuff', 'A3-s6')],
               bands=[('A3_collar', 'A3-s9')], ride=[('A3_piping', 'A3-s11')], open=8, same=['A3-s8', 'A3-s9', 'A3-s10', 'A3-s11']),
    # cross: left front over right; back: seams whose chain runs backwards along the flipped (right) pieces; belt: (height, half width, room for cloth under it) in cm
    'B3': dict(kind='coat', main=['B3_body'], follow=[('B3_sleeve', 'B3-s5'), ('B3_overlap', 'B3-s2')], bands=[('B3_collar', 'B3-s7')], ride=[],
               skip=['B3_tie'], same=['B3-s7'], back=['B3-s7'], cross=True, belt=(108, 3.0, 2.3)),
    'B2': dict(kind='trousers', ride=[], skip=['B2_tie'], same=['B2-s8'], back=['B2-s8'], belt=(108.5, 3.2, .45), tied='B2_waistband'),
    # closed: the two fronts are sewn together; tied_top: that many cm from the top edge stay at their height
    'C1': dict(kind='skirt', ride=[], same=['C1-s1', 'C1-s2'], belt=(100, 2.0, .8), top=103.5, tied_top=2.0, without=['B3'], bell=True),      # the jacket shows only at neck and wrists: its skirt is left out
    'C2': dict(kind='coat', main=['C2_body'], follow=[('C2_sleeve', 'C2-s5')], bands=[], ride=[('C2_collar', 'C2-s7')], same=['C2-s7'], closed=True, belt=(101.5, 2.6, 2.6), belt_at=100, above={'B3': 101}, bell=True),
    'B5': dict(kind='cap', ride=[], skip=['B5_tie'], same=[], tied='B5_band', rim=(171.6, 167.6)),      # rim: height of the lower edge over the brow and behind
}
SHEAR = {'fluid': 14., 'medium': 28., 'stiff': 60.}      # shear rigidity, N/m per radian (light silk about 0.25 gf/cm per degree)
BEND = {'fluid': 2e-6, 'medium': 8e-6, 'stiff': 3e-5}   # bending rigidity, N m (light silk about 1e-6 to 1e-5)
T0 = time.time()


def log(*a):
    print(f'[{time.time() - T0:6.1f}s {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 if resource else 0:5.0f}MB]', *a, flush=True)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def new_obj(name, v, f, e=()):
    m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(p) for p in np.asarray(v, float)], [tuple(map(int, x)) for x in e], [tuple(map(int, x)) for x in f])
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def coords(o, evaluated=True):
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data if evaluated else o.data
    a = np.empty(len(m.vertices) * 3, 'f')
    m.vertices.foreach_get('co', a)
    return a.reshape(-1, 3).astype(float)


# ------------------------------------------------------------------ body
def read_bin(p):
    b = p.read_bytes()
    n, t = np.frombuffer(b, '<i4', 2)
    return np.frombuffer(b, '<f4', n * 3, 8).reshape(-1, 3).astype(float), np.frombuffer(b, '<i4', t * 3, 8 + 12 * n).reshape(-1, 3)


def edges_of(f):
    u, c = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0, return_counts=True)
    return u, c


def component(n, f, seed):
    lab, e = np.arange(n), edges_of(f)[0]
    while True:
        m, old = np.minimum(lab[e[:, 0]], lab[e[:, 1]]), lab.copy()
        np.minimum.at(lab, e[:, 0], m)
        np.minimum.at(lab, e[:, 1], m)
        lab = lab[lab]
        if (lab == old).all():
            return lab == lab[seed]


def load_body():
    """MetaHuman body + the neck part of a head mesh (cut below the jaw) + a plain egg for a head, as one closed skin."""
    c = CACHE / 'body.npz'
    if c.exists():
        z = np.load(c)
        return dict(z)
    v, f = read_bin(MH / ('body_rest.bin' if PERSON == 'body' else PERSON + '_rest.bin'))
    rim = np.unique(edges_of(f)[0][edges_of(f)[1] == 1])
    J = {k: np.array(x['at']) for k, x in json.loads((MH / f'{PERSON}_joints.json').read_text())['joints'].items()}
    objs = [new_obj('b', v, f)]
    hp = MH / 'ScanTest_points.bin'
    if PERSON != 'body':                                       # his real head with the neck: outer skin only; its lower rim is the body's upper rim
        w, g = read_bin(MH / (PERSON + '_head.bin'))
        g = g[(g < 24049).all(1)]
        up = smooth((w[:, 2] - 165.5 - .5 * w[:, 1]) / 3)[:, None]      # his cropped hair, 8 mm thick (Unreal: the face looks along +y)
        w = w + unit(w - [0, 3, 168]) * .8 * up
        ids = np.unique(g); re = np.full(len(w), -1); re[ids] = np.arange(len(ids))
        objs.append(new_obj('n', w[ids], re[g]))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1, location=(0, -1.5, 182.5), scale=(3.7, 3.7, 6.3), rotation=(.18, 0, 0))      # a topknot under the headcloth
        objs.append(bpy.context.object)
    elif hp.exists():
        w, g = read_bin(hp)
        w, inv = np.unique(w.round(3), axis=0, return_inverse=True)
        g = inv.ravel()[g]
        g = g[(g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 0] != g[:, 2])]
        skin = component(len(w), g, w[:, 2].argmin())
        g = g[skin[g[:, 0]]]
        e, k = edges_of(g)
        r2 = np.unique(e[k == 1])
        r2 = r2[w[r2, 2] < w[skin, 2].min() + 8]
        lo, hi, LO, HI = w[r2].min(0), w[r2].max(0), v[rim].min(0), v[rim].max(0)
        jaw = lo[2] + 14.5                                     # nothing of the face is kept
        g = g[(w[g][:, :, 2] < jaw).all(1)]
        g = g[component(len(w), g, r2[0])[g[:, 0]]]
        blend = smooth((w[:, 2] - lo[2]) / 14)[:, None]        # full fit at the rim, plain shift higher up
        k = np.array([(HI - LO)[0] / (hi - lo)[0], (HI - LO)[1] / (hi - lo)[1], (HI - LO)[2] / (hi - lo)[2]])
        fit = (w - (lo + hi) / 2) * (k * (1 - blend) + blend) + (LO + HI) / 2
        ids = np.unique(g)
        re = np.full(len(w), -1)
        re[ids] = np.arange(len(ids))
        objs.append(new_obj('n', fit[ids], re[g]))
        neck_top = fit[ids][:, 2].max()
    import bmesh
    for o in objs:
        b = bmesh.new()
        b.from_mesh(o.data)
        bmesh.ops.holes_fill(b, edges=[e for e in b.edges if e.is_boundary], sides=0)
        bmesh.ops.triangulate(b, faces=b.faces)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.to_mesh(o.data)
        b.free()
    nk, hd = J['neck_01'], J['head']
    for loc, sc in (((nk + hd) / 2 + [0, .5, 1.5], (5.9, 5.9, 11)), (hd + [0, 3.0, 8.0], (7.3, 9.2, 11.3))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1, location=loc, scale=sc)
        objs.append(bpy.context.object)
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, object=objs[0]):
        bpy.ops.object.join()
    o = objs[0]
    r = o.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size = 'VOXEL', 0.8
    s = o.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = .5, 3
    t = o.modifiers.new('t', 'TRIANGULATE')
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    p = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', p); p = p.reshape(-1, 3).astype(float)
    q = np.empty(len(m.polygons) * 3, 'i'); m.polygons.foreach_get('vertices', q); q = q.reshape(-1, 3)
    bpy.data.objects.remove(o)
    keep = component(len(p), q, p[:, 2].argmin())              # drop anything the remesher left inside
    ids = np.where(keep)[0]
    re = np.full(len(p), -1); re[ids] = np.arange(len(ids))
    p, q = p[ids], re[q[keep[q[:, 0]]]]
    p = p * [1, -1, 1]                                         # Unreal (left-handed) -> Blender
    a = p[q]
    if np.einsum('ij,ij->i', a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() < 0:
        q = q[:, ::-1]
    E = edges_of(q)[0]
    deg = np.bincount(E.ravel(), minlength=len(p))[:, None].astype(float)
    W = {}
    for s_ in 'lr':                                            # two-bone arm weights, spread like heat over the skin
        S, L, H = (J[f'{b}_{s_}'] * [1, -1, 1] for b in ('upperarm', 'lowerarm', 'hand'))
        d = (p - S) @ unit(L - S)
        seed = np.linalg.norm(p - H, axis=1).argmin()
        for cut in range(8, 26):
            far = q[(d[q] > cut).all(1)]
            arm = component(len(p), far, seed) & (d > cut)
            if arm.sum() < .25 * len(p):
                break
        fixed = arm | (d < -4) | (d > cut) | (np.sign(p[:, 0]) != np.sign(S[0]))
        w = arm.astype(float)
        for _ in range(500):
            n = np.zeros(len(p)); np.add.at(n, E[:, 0], w[E[:, 1]]); np.add.at(n, E[:, 1], w[E[:, 0]])
            w = np.where(fixed, w, n / deg[:, 0])
        k = unit(unit(L - S) + unit(H - L))
        W['wa_' + s_], W['wf_' + s_] = w, w * smooth(((p - L) @ k + 4) / 8)
        log('arm', s_, 'cut', cut, 'points', arm.sum())
    out = dict(v=p, f=q, **W, **{'j_' + k: x * [1, -1, 1] for k, x in J.items() if k[:-2] in ('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot') or k in ('neck_01', 'head', 'pelvis')})
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(c, **out)
    return out


def pose(B, k, droop=-7):
    """k=0: the MetaHuman A pose exactly; k=1: arms straight out, a little above level so that shoulder and wrist line up"""
    v = B['v'].copy()
    if k == 0:
        return v
    from mathutils import Quaternion
    for s in 'lr':
        S, L, H = (B[f'j_{b}_{s}'] for b in ('upperarm', 'lowerarm', 'hand'))
        t = np.array([np.sign(S[0]) * math.cos(math.radians(droop)), 0, -math.sin(math.radians(droop))])
        def rot(a):
            q = Vector(unit(a)).rotation_difference(Vector(t))
            return np.array(Quaternion().slerp(q, k).to_matrix())
        R1, R2 = rot(L - S), rot(H - L)
        X1 = (B['v'] - S) @ R1.T + S
        X2 = (B['v'] - L) @ R2.T + (L - S) @ R1.T + S
        a, f = B['wa_' + s][:, None], B['wf_' + s][:, None]
        v += (a - f) * (X1 - B['v']) + f * (X2 - B['v'])
    return v


def hull_len(P):
    P = P[np.lexsort((P[:, 1], P[:, 0]))]
    def half(P):
        h = []
        for q in P:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    H = np.array(half(P) + half(P[::-1]))
    return np.linalg.norm(H - np.roll(H, -1, 0), axis=1).sum()


def measure(B):
    """tape-measure girths of the torso, arms held out so that they do not count"""
    v, f = pose(B, 1), B['f']
    keep = (np.maximum(B['wa_l'], B['wa_r'])[f] < .3).all(1)
    g = {}
    for z in np.arange(78, 131, 1.0):
        a = v[f[keep]]
        s = a[:, :, 2] > z
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            c = s[:, i] != s[:, j]
            t = (z - a[c, i, 2]) / (a[c, j, 2] - a[c, i, 2])
            pts.append(a[c, i] + t[:, None] * (a[c, j] - a[c, i]))
        g[z] = hull_len(np.concatenate(pts)[:, :2])
    wz = min((z for z in g if 98 <= z <= 116), key=g.get)
    r = dict(bust=max(g[z] for z in g if 116 <= z <= 128), waist=g[wz], waist_height=wz, hip=max(g[z] for z in g if z < 98),
             shoulder_line=float(v[(np.abs(v[:, 0]) > 8.5) & (np.abs(v[:, 0]) < 16), 2].max()),
             arm=float(np.linalg.norm(B['j_lowerarm_l'] - B['j_upperarm_l']) + np.linalg.norm(B['j_hand_l'] - B['j_lowerarm_l'])),
             centre_to_wrist=float(B['j_upperarm_l'][0] + np.linalg.norm(B['j_lowerarm_l'] - B['j_upperarm_l']) + np.linalg.norm(B['j_hand_l'] - B['j_lowerarm_l'])))
    return {k: round(float(x), 1) for k, x in r.items()}


# ------------------------------------------------------------------ flat pieces
class Piece:
    """one cut copy of a pattern piece; edges are polylines in cm, seen in the drawing's outline order"""
    def __init__(s, p, copy):
        s.d, s.id, s.copy, s.key = p, p['id'], copy, f"{p['id']}:{copy}"
        s.o = np.array(p['outline'], float)
        s.flip = copy in p.get('mirror', [])
        if s.flip:
            s.o = s.o * [-1, 1]
        s.fab, s.double = p['fabric'], bool(p.get('folded_double'))
        s.e, s.cuts = {}, {}
        for n, e in p['edges'].items():
            i, r = e['from'], [e['from']]
            while i != e['to']:
                i = (i + 1) % len(s.o)
                r.append(i)
            q = s.o[r]
            c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            s.e[n] = dict(e, name=n, idx=r, q=q, c=c, L=c[-1])
            s.cuts[n] = list(c)
        x, y = s.o.T
        s.ccw = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0

    def at(s, n, t):
        e = s.e[n]
        t = np.asarray(t, float)
        return np.stack([np.interp(t, e['c'], e['q'][:, k]) for k in (0, 1)], -1)

    def inward(s, n, t, soft=0.0):
        """unit normal pointing into the piece at arc length t, averaged over +-soft cm"""
        e = s.e[n]
        t = np.asarray(t, float)
        d = unit(np.diff(e['q'], axis=0))
        nr = np.stack([-d[:, 1], d[:, 0]], -1) * (1 if s.ccw else -1)
        acc = 0
        for k in (np.linspace(-soft, soft, 9) if soft else [0]):
            i = np.clip(np.searchsorted(e['c'], np.clip(t + k, 1e-6, e['L'] - 1e-6)) - 1, 0, len(d) - 1)
            acc = acc + nr[i]
        return unit(acc)

    def dist(s, P, n):
        """distance of points to an edge, and where along it (arc length)"""
        e, best, where = s.e[n], np.full(len(P), 1e9), np.zeros(len(P))
        for a, b, c in zip(e['q'], e['q'][1:], e['c']):
            l = np.linalg.norm(b - a)
            t = np.clip((P - a) @ (b - a) / l ** 2, 0, 1)
            d = np.linalg.norm(P - a - t[:, None] * (b - a), axis=1)
            m = d < best
            best[m], where[m] = d[m], c + t[m] * l
        return best, where


def inside(P, o):
    r = np.zeros(len(P), bool)
    for a, b in zip(o, np.roll(o, -1, 0)):
        c = (a[1] > P[:, 1]) != (b[1] > P[:, 1])
        if c.any():
            x = a[0] + (P[:, 1] - a[1]) / (b[1] - a[1] if b[1] != a[1] else 1e-9) * (b[0] - a[0])
            r ^= c & (P[:, 0] < x)
    return r


def triangulate(loop, inner):
    """constrained Delaunay inside the closed loop; returns points and counter-clockwise triangles; loop points keep their order"""
    P = np.concatenate([loop, inner]) if len(inner) else loop
    n = len(loop)
    r = geometry.delaunay_2d_cdt([Vector(p) for p in P], [], [list(range(n))], 1, 1e-6)
    V, F, orig = np.array([tuple(p) for p in r[0]]), r[2], r[3]
    back = {}
    for i, o in enumerate(orig):
        for k in o:
            back[k] = i
    assert len(V) == len(P) and all(back[k] == k for k in range(n)), 'triangulation moved points'
    F = np.array([f for f in F if len(f) == 3])
    a = V[F]
    ar = np.cross(np.c_[a[:, 1] - a[:, 0], np.zeros(len(a))], np.c_[a[:, 2] - a[:, 0], np.zeros(len(a))])[:, 2]
    F[ar < 0] = F[ar < 0][:, ::-1]
    return V, F[np.abs(ar) > 1e-9]


def hexgrid(o, h):
    lo, hi = o.min(0), o.max(0)
    ys = np.arange(lo[1] + h * .4, hi[1], h * math.sqrt(3) / 2)
    P = np.concatenate([np.c_[np.arange(lo[0] + (h / 2 if i % 2 else 0) + h * .1, hi[0], h), np.full(len(np.arange(lo[0] + (h / 2 if i % 2 else 0) + h * .1, hi[0], h)), y)] for i, y in enumerate(ys)])
    return P[inside(P, o)]


class Garment:
    def __init__(s, outfit, gid, q):
        s.outfit = next(o for o in D['outfits'] if o['id'] == outfit)
        s.g = next(g for g in s.outfit['garments'] if g['id'] == gid)
        s.id, s.q = gid, q
        if gid not in LAYOUT:
            sys.exit(f'{gid}: no layout yet. Known: {", ".join(LAYOUT)}. Add an entry to LAYOUT in sew.py.')
        s.lay = LAYOUT[gid]
        s.P = {f"{p['id']}:{c}": Piece(p, c) for p in s.g['pieces'] if p['id'] not in s.lay.get('skip', []) for c in p['copies']}
        s.ride = {k for k, p in s.P.items() if p.id in dict(s.lay['ride'])}
        s.seams = [s.parse(x) for x in s.g['seams'] if not any(k.split(':')[0] in s.lay.get('skip', []) for k in x['a'] + x['b'])]
        s.sim_seams = [x for x in s.seams if not any(k in s.ride for k, *_ in x['a'] + x['b'])]

    def parse(s, x):
        def side(l):
            out = []
            for r in l:
                r, _, part = r.partition('@')
                pid, c, e = r.split(':')
                k = f'{pid}:{c}'
                a, b = map(float, part.split('-')) if part else (0, s.P[k].e[e]['L'])
                if x['id'].rstrip('LR') in s.lay.get('back', []) and s.P[k].flip:
                    a, b = b, a                                # a > b: the chain runs against the edge
                out.append((k, e, a, b))
            return out
        a, b = side(x['a']), side(x['b'])
        same = s.P[a[0][0]].ccw != s.P[b[0][0]].ccw            # neighbours in the drawing run opposite ways
        if x['id'].rstrip('LR') in s.lay['same']:
            same = True
        return dict(x, a=a, b=b, same=same)

    def cut(s, h):
        """points along every edge, so that the two sides of a seam have partners"""
        def total(side): return sum(abs(b - a) for *_, a, b in side)
        def marks(side):
            out, base = [], 0
            for k, e, a, b in side:
                out += [base + abs(t - a) for t in s.P[k].cuts[e] if min(a, b) - 1e-6 <= t <= max(a, b) + 1e-6]
                base += abs(b - a)
            return sorted(set(np.round(out, 4)))
        def add(side, T):
            n, base = 0, 0
            for k, e, a, b in side:
                for t in T:
                    u = a + (t - base) * (1 if b > a else -1)
                    if min(a, b) - 1e-6 <= u <= max(a, b) + 1e-6 and min(abs(u - c) for c in s.P[k].cuts[e]) > .35 * h:
                        s.P[k].cuts[e].append(u); n += 1
                base += abs(b - a)
            return n
        def share():
            n = 1
            while n:
                n = 0
                for x in s.sim_seams:
                    LA, LB = total(x['a']), total(x['b'])
                    f = (lambda t, L, M: t * M / L) if x['same'] else (lambda t, L, M: M - t * M / L)
                    n += add(x['b'], [f(t, LA, LB) for t in marks(x['a'])])
                    n += add(x['a'], [f(t, LB, LA) for t in marks(x['b'])])
        def fill(c):
            c = sorted(c)
            return [u for a, b in zip(c, c[1:]) for u in np.linspace(a, b, max(1, round((b - a) / h)) + 1)[1:-1]]
        share()
        for x in s.sim_seams:
            add(x['a'], fill(marks(x['a'])))
            share()
        for k, p in s.P.items():
            for e in p.cuts:
                p.cuts[e] = sorted(p.cuts[e] + fill(p.cuts[e]))
        s.pairs_t = []
        for x in s.sim_seams:
            a, b = marks(x['a']), marks(x['b'])
            assert len(a) == len(b), f"{x['id']}: {len(a)} against {len(b)} points"
            s.pairs_t.append((x, s.spots_unique(x['a'], a), s.spots_unique(x['b'], b if x['same'] else b[::-1])))

    def spots_unique(s, side, L):
        out = []
        for t in L:
            base = 0
            for k, e, a, b in side:
                if t <= base + abs(b - a) + 1e-4:
                    out.append((k, e, a + (t - base) * (1 if b > a else -1))); break
                base += abs(b - a)
        return out

    def mesh(s):
        h = s.q['h']
        s.cut(h)
        s.V, s.F, s.start, n = {}, {}, {}, 0
        for k, p in s.P.items():
            if k in s.ride:
                continue
            loop, s_at = [], {}
            order = sorted(p.e.values(), key=lambda e: e['idx'][0])
            for e in order:
                c = p.cuts[e['name']]
                for t in c[:-1]:
                    s_at[(e['name'], round(t, 3))] = len(loop)
                    loop.append(p.at(e['name'], t))
            for i, e in enumerate(order):                       # the last point of an edge is the first of the next
                s_at[(e['name'], round(p.cuts[e['name']][-1], 3))] = s_at[(order[(i + 1) % len(order)]['name'], 0.0)]
            loop = np.array(loop)
            G = hexgrid(p.o, h)
            d = np.min([p.dist(G, e)[0] for e in p.e], axis=0)
            V, F = triangulate(loop, G[d > .6 * h])
            s.V[k], s.F[k], s.start[k] = V, F, n
            p.s_at = s_at
            n += len(V)
        def vid(k, e, t):
            m = s.P[k].s_at
            c = min((x for x in m if x[0] == e), key=lambda x: abs(x[1] - t))
            return s.start[k] + m[c]
        s.sew, s.sew_id = [], {}
        for x, a, b in s.pairs_t:
            for i, j in zip(a, b):
                s.sew.append((vid(*i), vid(*j)))
                s.sew_id[s.sew[-1]] = x['id']
        s.sew = np.array([p for p in dict.fromkeys(map(tuple, s.sew)) if p[0] != p[1]])
        s.n = n
        log(f'{s.id}: {n} points, {sum(map(len, s.F.values()))} triangles, {len(s.sew)} sewing springs')

    def seam_side(s, sid, copy):
        x = next(x for x in s.seams if x['id'] in (sid, sid + copy))
        return x


# ------------------------------------------------------------------ laying the pieces on the body
def lay_coat(G, B, under=()):
    """The coat is laid round the body like a flat T that somebody opened up: tubes round the raised arms, a loose shell
    round the trunk. That is how the sleeves get on: the arms are held level first, so nothing has to be pulled over them."""
    v = np.concatenate([pose(B, 1)] + [u['v'] for u in under])  # laid outside whatever is worn below
    v = v[(v[:, 2] < B['j_neck_01'][2] + 3) | (np.abs(v[:, 0]) > 14)]      # the head does not count: his ears are further out than the neck opening
    x = np.abs(v[:, 0])
    top = v[(x > 8) & (v[:, 2] > 125)][:, 2].max() + 1.0
    trunk = v[(x < 24) & (v[:, 2] < top - 12) & (v[:, 2] > 40)]
    yf, yb = trunk[:, 1].min() - 1.6, trunk[:, 1].max() + 1.6
    ridge, arm_y, yc = B['j_neck_01'][1] + 4.5, B['j_upperarm_l'][1], (yf + yb) / 2   # neck point a little behind the shoulder
    r, gap = 5.0, .25
    gx = np.arange(0, 90, 2.0)                                  # height of shoulder and arm under each part of the fold
    gz = np.array([v[(np.abs(x - max(c, 9)) < 1.5) & (v[:, 2] > 100)][:, 2].max(initial=0) for c in gx])
    gz = np.where(gz > 0, gz, gz[gz > 0][-1])
    gz = np.array([max(gz[j] - max(0, abs(gx[j] - c) - 3) * .5 for j in range(len(gx))) for c in gx])
    gz = np.convolve(np.pad(gz, 3, 'edge'), np.ones(7) / 7, 'valid') + 1.4
    rise = lambda X: np.interp(np.abs(X), gx, gz) - top
    log(f'coat laid at height {top:.1f}, ridge y {ridge:.1f}, front {yf:.1f}, back {yb:.1f}')
    side = {}                                                   # filled below: outline of the flat T beyond the armpit

    def tube(X, S):
        """closed loop round the arm, as long as the sleeve is wide at X"""
        P, N, ax = np.zeros((len(X), 3)), np.zeros((len(X), 3)), np.abs(X)
        th = np.linspace(0, math.pi, 181)
        for c in np.unique(np.round(ax)):
            m = np.round(ax) == c
            d = np.interp(c, side['x'], side['d'])
            w = np.interp(c, [20, 34, 60], [9.5, 8, 6.5])
            for h in np.linspace(3, 24, 70):                    # ellipse: half width w, half height h, half girth d
                y, z = w * np.sin(th), h * np.cos(th)
                l = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]
                if l[-1] >= d:
                    break
            t = np.interp(np.abs(S[m]) / d * l[-1], l, th)
            g = np.sign(S[m])
            P[m] = np.c_[X[m], arm_y + g * w * np.sin(t), h * np.cos(t) - h + top]
            N[m] = np.c_[0 * t, g * np.sin(t) / w, np.cos(t) / h]
        return P, unit(N)

    cross = G.lay.get('cross')
    layer = lambda k: (-1 if G.P[k].flip else 1) if cross else 0
    def sheet(X, S, over=0):
        """pattern (X across, S along: front < 0 < back) -> place and outward normal"""
        P, N, ax = np.zeros((len(X), 3)), np.zeros((len(X), 3)), np.abs(X)
        for sgn, y1, m in ((-1, yf, S < 0), (1, yb, S >= 0)):
            u = np.abs(S[m])
            flat = abs(y1 - ridge) - r
            a = np.clip((u - flat) / r, 0, math.pi / 2)
            down = np.maximum(u - flat - r * math.pi / 2, 0)
            q = np.clip((np.interp(u, side['s'], side['w']) - ax[m]) / 17, 0, 1)       # 0 at the side seam
            shut = 1 - (1 - q) ** 2 * smooth((u - 12) / 16)
            y = ridge + sgn * (np.minimum(u, flat) + r * np.sin(a))
            part = 11 * smooth((u - 6) / 40) if sgn < 0 and not cross and not G.lay.get('closed') else 0         # worn open: the fronts start apart
            if sgn < 0 and cross:                               # her or his left front lies over the right one
                y = y - (.5 + .9 * np.broadcast_to(over, len(X))[m]) * smooth((u - 6) / 12)
            P[m] = np.c_[X[m] + np.sign(X[m]) * part, yc + (y - yc) * shut, top - r * (1 - np.cos(a)) - down]
            N[m] = np.c_[np.sign(X[m]) * (1 - shut), sgn * np.maximum(np.sin(a), .02) * (.05 + shut), np.cos(a)]
        t = (smooth((ax - 14) / 15) * (1 - smooth((np.abs(S) - 20) / 11) * (1 - smooth((ax - 27) / 7) * ((np.abs(S) < 45) | (not G.lay.get('closed'))))))[:, None]      # below the armpit the wide skirt of a robe is no sleeve
        if (t > 0).any():
            Q, M = tube(X, S)
            P, N = P * (1 - t) + Q * t, N * (1 - t) + M * t
        P[:, 2] += rise(X)
        return P, unit(N)

    pos, nrm, T = {}, {}, {}
    for k, p in G.P.items():
        if p.id in G.lay['main']:
            T[k] = (np.eye(2), np.array([-gap if p.flip else gap, 0]))
    for pid, sid in G.lay['follow']:                            # lay the piece flat next to the edge it is sewn to
        for k, p in G.P.items():
            if p.id != pid:
                continue
            sm = G.seam_side(sid, p.copy)
            own, other = (sm['a'], sm['b']) if sm['a'][0][0] == k else (sm['b'], sm['a'])
            ends = lambda q, t: G.P[q[0]].at(q[1], [q[2], q[3]]) @ T[q[0]][0].T + T[q[0]][1] if t else G.P[q[0]].at(q[1], [q[2], q[3]])
            A, C = ends(own[0], False), ends(other[0], True)
            if not sm['same']:
                C = C[::-1]
            da, dc = A[1] - A[0], C[1] - C[0]
            an = math.atan2(dc[1], dc[0]) - math.atan2(da[1], da[0])
            R = np.array([[math.cos(an), -math.sin(an)], [math.sin(an), math.cos(an)]])
            T[k] = (R, C.mean(0) - R @ A.mean(0))
            inn = R @ p.inward(own[0][1], own[0][3] / 2)
            nb = G.P[other[0][0]].inward(other[0][1], other[0][3] / 2) @ T[other[0][0]][0].T
            if inn @ nb > 0:                                    # would lie on top of its neighbour: turn it over
                M = np.array([[1, 0], [0, 1.0]]) - 2 * np.outer(nb, nb)
                T[k] = (M @ R, C.mean(0) - M @ R @ A.mean(0))
    flat = np.abs(np.concatenate([G.V[k] @ R.T + t for k, (R, t) in T.items()]))
    pit = max(x_ for x_ in np.arange(15, 50, 1.0) if flat[np.abs(flat[:, 0] - x_) < 1][:, 1].max() > 45) if flat[:, 1].max() > 45 else 26
    side['x'] = np.arange(0, flat[:, 0].max() + 1, 1.5)         # half girth of the sleeve at each distance from the centre
    side['d'] = np.array([min(flat[np.abs(flat[:, 0] - max(c, 1)) < 1.2][:, 1].max(), 32 if c < 44 else 42) for c in side['x']])
    side['s'] = np.arange(0, flat[:, 1].max() + 1, 1.5)         # half width of the trunk at each distance from the shoulder
    side['w'] = np.array([min(flat[np.abs(flat[:, 1] - c) < 1.2][:, 0].max(), pit) if c > 27 else pit for c in side['s']])
    for k, (R, t) in T.items():
        q = G.V[k] @ R.T + t
        pos[k], nrm[k] = sheet(q[:, 0], q[:, 1], layer(k))
    for pid, sid in G.lay['bands']:                             # stands up round the neck, turns flat down the front
        for k, p in G.P.items():
            if p.id != pid:
                continue
            sm = G.seam_side(sid, p.copy)
            other = sm['b'] if sm['a'][0][0] == k else sm['a']
            s_, w = G.V[k][:, 0].copy(), G.V[k][:, 1]
            if p.flip:
                s_ = -s_
            base, inn, off, lap = np.zeros((len(s_), 2)), np.zeros((len(s_), 2)), 0, np.zeros(len(s_))
            for kk, e, a, b in other:
                m = (s_ >= off - 1e-6) & (s_ <= off + abs(b - a) + 1e-3)
                u = a + (s_[m] - off) * (1 if b > a else -1)
                base[m] = G.P[kk].at(e, u) @ T[kk][0].T + T[kk][1]
                inn[m] = G.P[kk].inward(e, u, 1.5) @ T[kk][0].T
                lap[m] = layer(kk)
                off += abs(b - a)
            P, N = sheet(base[:, 0], base[:, 1], lap)
            P2, _ = sheet(base[:, 0] - inn[:, 0] * .1, base[:, 1] - inn[:, 1] * .1, lap)
            flat, up = unit(P2 - P), np.array([0, 0, 1.0])
            m = smooth((-base[:, 1] - 8) / 22)[:, None]
            d = unit(up * (1 - m) + flat * m)
            pos[k] = P + d * w[:, None]
            nrm[k] = unit(N * m + np.c_[np.sign(base[:, 0]) * .5, np.sign(base[:, 1] + .5), np.zeros(len(P))] * (1 - m) + 1e-6)
    return pos, nrm


def lay_trousers(G, B, under=()):
    """two tubes: half an oval each round the hips, a whole one round each leg, the gusset between them"""
    J, top, z0 = B, G.lay['belt'][0] + 4.0 - 8.0, G.lay['belt'][0] + 4.0
    v = pose(B, 1)
    trunk = v[(np.abs(v[:, 0]) < 26) & (v[:, 2] > 78) & (v[:, 2] < z0)]
    yc, b, a = (trunk[:, 1].min() + trunk[:, 1].max()) / 2, np.ptp(trunk[:, 1]) / 2 + 1.5, np.abs(trunk[:, 0]).max() + 1.5
    hip, knee, foot = (B['j_' + n + '_l'] for n in ('thigh', 'calf', 'foot'))
    pos, nrm = {}, {}
    wide, d1, d2, long_ = 34, -G.P['B2_leg:L'].o[3][1], -G.P['B2_leg:L'].o[4][1], -G.P['B2_leg:L'].o[5][1]      # depth of the two gusset corners and of the hem below the band
    def leg(X, Y, sx):
        """X -w..w: centre front, outer side, centre back of her or his left leg; Y down from the band"""
        half = np.interp(-Y, [0, d2, long_], [wide, wide, G.P['B2_leg:L'].o[5][0]])
        u, d, z = np.clip(X / half, -1, 1), -Y, top + Y
        q = u * math.pi / 2
        k = 1 - .16 * (1 - smooth(d / 14))                     # gathered at the band
        P1 = np.c_[a * k * np.cos(q), yc + b * k * np.sin(q), z]
        N1 = np.c_[np.cos(q) / a, np.sin(q) / b, 0 * q]
        c = np.stack([np.interp(z, [foot[2], knee[2], hip[2]], [foot[i], knee[i], hip[i] + (1.5 if i == 0 else 0)]) for i in (0, 1)], 1)
        r, q = half / math.pi, u * math.pi
        P2 = np.c_[c[:, 0] + r * np.cos(q), c[:, 1] + r * np.sin(q), z]
        N2 = np.c_[np.cos(q), np.sin(q), 0 * q]
        t = smooth((d - d1 * .9) / (d2 - d1 * .9))[:, None]       # the centre seams stay in front and behind down to the gusset
        P, N = P1 * (1 - t) + P2 * t, unit(N1) * (1 - t) + N2 * t
        return P * [sx, 1, 1], unit(N) * [sx, 1, 1]
    for c, sx in (('L', 1), ('R', -1)):
        k = f'B2_leg:{c}'
        V = G.V[k]
        pos[k], nrm[k] = leg(V[:, 0] * sx, V[:, 1], sx)
    o = lambda x, y, sx: leg(np.array([x]), np.array([y]), sx)[0][0]
    F, K, L, R = (o(-34, -d1, 1) + o(-34, -d1, -1)) / 2, (o(34, -d1, 1) + o(34, -d1, -1)) / 2, o(34, -d2, 1), o(34, -d2, -1)
    s, t = G.V['B2_gusset:1'].T / 22.0
    w = lambda x: x[:, None]
    pos['B2_gusset:1'] = w((1 - s) * (1 - t)) * F + w(s * (1 - t)) * R + w(s * t) * K + w((1 - s) * t) * L - np.array([0, 0, 1.0]) * w(8 * s * t * (1 - s) * (1 - t))
    nrm['B2_gusset:1'] = np.tile([0, 0, -1.0], (len(s), 1))
    x, y = G.V['B2_waistband:1'].T                             # starts and ends at the right side, runs over the front
    q = math.pi + x / 88 * 2 * math.pi
    pos['B2_waistband:1'] = np.c_[a * .84 * np.cos(q), yc + b * .84 * np.sin(q), top + y]
    nrm['B2_waistband:1'] = unit(np.c_[np.cos(q) / a, np.sin(q) / b, 0 * q])
    log(f'trousers laid: band at {top:.0f} to {top + 8:.0f}, oval {a:.1f} x {b:.1f}, hem at {top - long_:.0f}')
    return pos, nrm


def hull(P):
    P = sorted(map(tuple, P))
    def half(P):
        h = []
        for p in P:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return np.array(half(P) + half(P[::-1]))


def circle(P, n, off):
    """convex ring round points, n even steps, counter-clockwise from above, off cm outside; positions and outward normals"""
    h = hull(P); h = np.r_[h, h[:1]]
    c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))]
    t = np.linspace(0, c[-1], n, endpoint=False)
    q = np.stack([np.interp(t, c, h[:, k]) for k in (0, 1)], 1)
    k = np.exp(-.5 * (np.arange(-12, 13) / 5.0) ** 2); k /= k.sum()
    q = sum(np.roll(q, i, 0) * w for i, w in zip(range(-12, 13), k))
    d = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0))
    nr = np.c_[d[:, 1], -d[:, 0]]
    return q + nr * off, nr


def lay_cap(G, B, under=()):
    """a band tied round the head (it stays as it is laid here) and a bag of two halves standing on it, the seam from ear to ear"""
    v, (zf, zb) = B['v'], G.lay['rim']
    slope = lambda y: zf + (zb - zf) * np.clip((y + 12) / 19, -.1, 1.1)
    W, H, vis = G.P['B5_crown:front'].o[:, 0].max(), G.P['B5_crown:front'].o[:, 1].max(), G.P['B5_band:1'].o[:, 1].max()
    rings, hs, long_ = [], np.linspace(0, vis, 6), []
    for h in hs:                                               # the head at several heights over the rim, from his right ear over the brow and round
        m = v[(np.abs(v[:, 2] - slope(v[:, 1]) - h) < .5) & (np.abs(v[:, 0]) < 9.6)]
        C, _ = circle(m[:, :2], 720, .5)
        mid = (C.min(0) + C.max(0)) / 2
        C = np.roll(C, -np.where(C[:, 0] < mid[0], np.abs(C[:, 1] - mid[1]), 99).argmin(), 0)
        rings.append(C); long_.append(np.linalg.norm(np.roll(C, -1, 0) - C, axis=1).sum())
    rings = np.array(rings)
    mid = (rings[-1].min(0) + rings[-1].max(0)) / 2
    def on(t, h):
        """t: 0..1 round the head, h: height over the rim"""
        i, f = np.divmod((np.asarray(t) % 1) * 720, 1); i = i.astype(int) % 720; f = f[:, None]
        j = np.clip(h / vis * 5, 0, 5); a = np.minimum(j.astype(int), 4); g = (j - a)[:, None]
        at = lambda k: rings[k, i] * (1 - f) + rings[k, (i + 1) % 720] * f
        return at(a) * (1 - g) + at(a + 1) * g
    cone = sorted({(round(float(y) / H, 4), round(abs(float(x) - W / 2) / (W / 2), 4)) for x, y in G.P['B5_crown:front'].o if y < H})
    pos, nrm = {}, {}
    V = G.V['B5_band:1']                                       # sewn on upside down: its lower edge is the seam with the bag
    q = on(1 - V[:, 0] / (2 * W), vis - V[:, 1])
    pos['B5_band:1'], nrm['B5_band:1'] = np.c_[q, slope(q[:, 1]) + vis - V[:, 1]], unit(np.c_[q - mid, 0 * q[:, 0]])
    for k, t0 in (('B5_crown:front', 0), ('B5_crown:back', .5)):
        V = G.V[k]
        up = np.clip(V[:, 1] / H, 0, 1)                        # a cone that leans back over the topknot
        w = np.interp(up, *zip(*cone))
        q = on(t0 + np.clip(.5 + (V[:, 0] / W - .5) / np.maximum(w, .02), 0, 1) / 2, 0 * up + vis)
        z = slope(q[:, 1]) * (1 - up) + zf * up + vis + V[:, 1] * .9
        q = mid + (q - mid) * (w * np.sqrt(np.clip(1 - up ** 6, 0, 1)))[:, None] + np.c_[0 * up, 1.5 * up]
        pos[k], nrm[k] = np.c_[q, z], unit(np.c_[q - mid, 4 * up])
    log(f'cap laid: round the head {min(long_):.1f} to {max(long_):.1f} cm, band {2 * W:.1f}')
    return pos, nrm


def lay_skirt(G, B, under=()):
    """an oval cone round the hips: front panel before him, back panel behind"""
    v = np.concatenate([u['v'] for u in under if not G.lay.get('bell')] or [pose(B, 1)]); w = v[np.abs(v[:, 2] - G.lay['top'] + 4) < 3]; mid = (w[:, 1].min() + w[:, 1].max()) / 2; pos, nrm = {}, {}
    for k, p in G.P.items():
        q, sg = G.V[k], -1 if 'front' in k else 1
        half = np.interp(q[:, 1], [p.o[0, 1], p.o[2, 1]], [p.o[1, 0], p.o[2, 0]]); a = q[:, 0] / half * math.pi / 2; r = 4 * half / (2 * math.pi)
        n = np.c_[np.sin(a) * 1.13, sg * np.cos(a) * .87, 0 * a]; pos[k] = np.c_[0 * a, 0 * a + mid, G.lay['top'] + q[:, 1] * .985] + n * r[:, None]; nrm[k] = unit(n)
    return pos, nrm


LAY = {'skirt': lay_skirt, 'coat': lay_coat, 'trousers': lay_trousers, 'cap': lay_cap}


class Belt:
    """a band that ties cloth to the waist: a convex ring, room cm away from the skin once it is tight; it pushes inwards and rubs"""
    def __init__(s, B, z, half, room):
        v = pose(B, 1)
        w = v[(np.abs(v[:, 2] - z) < half + .5) & (np.maximum(B['wa_l'], B['wa_r']) < .02)][:, :2] / 100
        q = np.linspace(0, 2 * math.pi, 96, endpoint=False)
        s.d, s.z, s.half, s.room = np.c_[np.cos(q), np.sin(q)], z / 100, half / 100, room / 100
        s.mid = (w.min(0) + w.max(0)) / 2
        s.h = ((w - s.mid) @ s.d.T).max(0)

    def planes(s, x, slack, speed, may):
        """points in the band and the ring in front of them, slack m wider than when tight, closing at speed m/s"""
        i = np.where(may & (np.abs(x[:, 2] - s.z) < s.half))[0]
        g = (x[i, :2] - s.mid) @ s.d.T - s.h
        k = g.argmax(1)
        far, d = g[np.arange(len(i)), k] - s.room - slack, s.d[k]
        o = x[i].copy(); o[:, :2] -= d * far[:, None]
        return i, o, np.c_[-d, np.zeros(len(i))], np.c_[-d * speed, np.zeros(len(i))], 0.0


def relax(P, E, L0, pairs, bvh, rounds=4000, beta=.9, clear=.6, guard=None, cross=None, hold=None, fixed=False):
    """Bring every edge of the laid-out pieces to its flat length and every seam together, outside the body, before the
    solver starts: strain left in the layout would throw the cloth about. The correction is kept smooth at first."""
    P, last, P0 = P.copy(), P.copy(), P.copy()
    N = len(P)
    deg = np.maximum(np.bincount(E.ravel(), minlength=N), 1)[:, None]
    n = np.maximum(np.bincount(E.ravel(), minlength=N) + np.bincount(pairs.ravel(), minlength=N), 1)[:, None]
    split = lambda e, c: np.stack([np.bincount(e[:, 0], c[:, i], N) - np.bincount(e[:, 1], c[:, i], N) for i in range(3)], 1)
    near = np.arange(N)
    for r in range(rounds):
        d = P[E[:, 1]] - P[E[:, 0]]
        l = np.linalg.norm(d, axis=1, keepdims=True)
        m = split(E, d * (.5 * (1 - L0[:, None] / np.maximum(l, 1e-9)))) + split(pairs, (P[pairs[:, 1]] - P[pairs[:, 0]]) * .5)
        P, last = P + 1.2 * m / n + beta * (P - last), P
        if hold is not None:                                    # a tied waistband stays at its height
            ax = slice(None) if fixed else slice(2, 3)
            P[hold, ax] = last[hold, ax] = P0[hold, ax]
        if guard:
            i, side, half = guard
            P[i, 0] = side * np.maximum(P[i, 0] * side, half)
        w = .5 * (1 - r / (.4 * rounds))
        if w > 0:
            u = P - P0
            s = np.stack([np.bincount(E[:, 0], u[E[:, 1], i], N) + np.bincount(E[:, 1], u[E[:, 0], i], N) for i in range(3)], 1)
            P = P + w * (s / deg - u)
        if cross and r % 10 == 4:                               # left front stays outside the right one
            from mathutils import kdtree
            if r % 200 == 4:
                kd = kdtree.KDTree(len(cross[1]))
                for n_, i in enumerate(cross[1]):
                    kd.insert((P[i, 0], 0, P[i, 2]), n_)
                kd.balance()
                hit = [(i, cross[1][h[1]]) for i in cross[0] for h in [kd.find((P[i, 0], 0, P[i, 2]))] if h[2] < 1.6]
                hi, hj = np.array(hit).T if hit else (np.zeros(0, int),) * 2
            gap = np.maximum(P[hi, 1] - P[hj, 1] + .7, 0)
            for idx, sg in ((hi, -1), (hj, 1)):
                move = np.zeros(N); np.maximum.at(move, idx, gap * .5)
                P[:, 1] += sg * move; last[:, 1] += sg * move
        if r % 100 == 0:                                        # only points near the body need the finer check
            near = [i for i in range(N) if bvh.find_nearest(P[i], 5)[0] is not None]
        if r % 10 == 9:
            for i in near:
                h = bvh.find_nearest(P[i], 5)
                if h[0] is not None:
                    q, nr = P[i] - np.array(h[0]), np.array(h[1])
                    k = q @ nr
                    if k < clear:
                        P[i] += nr * (clear - k)
                        last[i] = P[i]                          # no speed after a touch
        if arg('--lay') and r % 500 == 499:
            l = np.linalg.norm(P[E[:, 1]] - P[E[:, 0]], axis=1) / L0 - 1
            log(f'  round {r + 1}: 99th {np.percentile(np.abs(l), 99) * 100:.1f}%, mean {np.abs(l).mean() * 100:.2f}%, seams {np.linalg.norm(P[pairs[:, 0]] - P[pairs[:, 1]], axis=1).max():.2f}')
    return P


# ------------------------------------------------------------------ hanging the cloth
def hinges(F, flat, Bend):
    """bending of a cloth that is flat when at rest (quadratic bending, Bergou 2006): four points and weights per inner edge.
    flat: (triangles, 3, 2) pattern corners in m; Bend: rigidity per triangle, N m"""
    own = {}
    ang = lambda p, q, r: np.dot(q - p, r - p) / max(abs((q - p)[0] * (r - p)[1] - (q - p)[1] * (r - p)[0]), 1e-12)   # cotangent at p
    idx, K = [], []
    area = np.abs(np.cross(np.c_[flat[:, 1] - flat[:, 0], np.zeros(len(F))], np.c_[flat[:, 2] - flat[:, 0], np.zeros(len(F))])[:, 2]) / 2
    for t, f in enumerate(F):
        for i in range(3):
            a, b, c = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
            k = (min(a, b), max(a, b))
            if k not in own:
                own[k] = (t, i)
                continue
            u, j = own[k]
            def cots(t, i):
                pa, pb, pc = flat[t][i], flat[t][(i + 1) % 3], flat[t][(i + 2) % 3]
                ca, cb = ang(pa, pb, pc), ang(pb, pa, pc)
                return (ca, cb) if F[t][i] == k[0] else (cb, ca)
            a1, b1 = cots(u, j); a2, b2 = cots(t, i)
            w = math.sqrt(.43 * 3 / (area[u] + area[t]) * (Bend[u] + Bend[t]) / 2)   # .43: measured against Peirce's cantilever formula
            idx.append((k[0], k[1], F[u][(j + 2) % 3], c))
            K.append((w * (b1 + b2), w * (a1 + a2), -w * (a1 + b1), -w * (a2 + b2)))
    return np.array(idx), np.array(K)


def scatter(i, val, n):
    return np.stack([np.bincount(i, val[:, k], n) for k in range(3)], 1)


class Cloth:
    """Position-based cloth in real units (m, kg, s): the threads keep their length along warp and weft (the axes of the flat
    pattern), the weave shears like a soft spring, bending follows the fabric's rigidity, weight comes from g/m2. Small steps,
    one correction each. Holding every triangle edge instead makes paper: no shear, no folds (the first coat)."""
    def __init__(s, x, F, flat, mass, Bend, dt, shear):
        s.x, s.F, s.m, s.dt = x.copy(), F, mass, dt
        s.v, n = np.zeros_like(x), len(x)
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        l = np.concatenate([np.linalg.norm(flat[:, i] - flat[:, j], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))])
        s.E, inv = np.unique(np.sort(e, 1), axis=0, return_inverse=True)
        s.L = np.bincount(inv.ravel(), l) / np.bincount(inv.ravel())
        w = 1 / mass
        s.wa, s.wb = w[s.E[:, 0]] / w[s.E].sum(1), w[s.E[:, 1]] / w[s.E].sum(1)
        s.deg = np.bincount(F.ravel(), minlength=n)[:, None] / 1.2
        d1, d2 = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
        det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        g1, g2 = np.c_[d2[:, 1], -d2[:, 0]] / det[:, None], np.c_[-d1[:, 1], d1[:, 0]] / det[:, None]
        s.G = np.stack([-g1 - g2, g1, g2], 1)                   # how warp and weft vectors follow from the three corners
        s.A, iw = np.abs(det) / 2, (1 / mass)[F]
        s.lam = 1 / np.einsum('ij,ijk->ik', iw, s.G ** 2)
        k = np.zeros(n)
        for i in range(3):
            k += np.bincount(F[:, i], shear * s.A * (s.G[:, i] ** 2).sum(1), n)
        s.Sh = shear * np.minimum(1, .8 / np.maximum(k * dt ** 2 / mass, 1e-9))[F].min(1)         # explicit springs are only stable below a limit
        s.soft = float((s.Sh < shear * .99).mean())
        s.H, s.K = hinges(F, flat, Bend)
        # explicit bending is only stable below a limit; stiffer (never softer than asked by more than that) hinges are capped
        lim = np.sqrt((s.K ** 2 / mass[s.H]).sum(1) * 6 * dt ** 2)
        s.capped, s.K0, s.lim = float((lim > 1).mean()), s.K, lim
        s.press(1)
        s.pin = np.zeros(n, bool)
        s.planes, s.guard, s.wind = [], None, None
        s.pairs = np.zeros((0, 2), int); s.side = np.zeros(0)

    def press(s, k):
        """make the cloth k times stiffer against bending, as far as the step allows"""
        s.K = s.K0 * np.minimum(math.sqrt(k), 1 / np.maximum(s.lim, 1e-9))[:, None]

    def normals(s):
        t = s.x[s.F]
        f = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        return unit(sum(scatter(s.F[:, i], f, len(s.x)) for i in range(3)))

    def step(s, air, mu=.35, grav=9.81):
        n, dt = len(s.x), s.dt
        q = np.einsum('ij,ijk->ik', s.K, s.x[s.H])
        f = sum(scatter(s.H[:, i], -s.K[:, i:i + 1] * q, n) for i in range(4))
        g = np.einsum('tjd,tjk->tdk', s.G, s.x[s.F])
        c = -s.Sh * s.A * (g[:, 0] * g[:, 1]).sum(1)
        for j in range(3):
            f += scatter(s.F[:, j], c[:, None] * (s.G[:, j, :1] * g[:, 1] + s.G[:, j, 1:] * g[:, 0]), n)
        s.v += dt * f / s.m[:, None]
        s.v[:, 2] -= dt * grav
        if s.wind is not None:
            s.v += dt * s.wind
        s.v *= max(0, 1 - air * dt)
        sp = np.linalg.norm(s.v, axis=1, keepdims=True)
        s.v *= np.minimum(1, 3 / np.maximum(sp, 1e-9))          # nothing here moves faster than 3 m/s
        s.v[s.pin] = 0
        p = s.x + dt * s.v
        g = np.einsum('tjd,tjk->tdk', s.G, p[s.F])
        l = np.linalg.norm(g, axis=2)
        r = (l - 1) / np.maximum(l, 1e-9) * s.lam
        m = -sum(scatter(s.F[:, j], np.einsum('td,td,tdk->tk', r, s.G[:, j], g) / s.m[s.F[:, j], None], n) for j in range(3))
        m[s.pin] = 0
        p += m / s.deg
        if len(s.pairs):                                        # cloth on cloth: stay on your own side
            i, j = s.pairs.T
            g = np.einsum('ij,ij->i', p[i] - p[j], s.nj) * s.side
            k = np.clip(s.thick - g, 0, s.thick) * .12
            push = s.nj * (s.side * k)[:, None]
            cnt = np.maximum(np.bincount(i, k > 0, n) + np.bincount(j, k > 0, n), 1)[:, None]
            p += (scatter(i, push, n) - scatter(j, push, n)) / np.sqrt(cnt)
        for i, o, nr, vel, clear in s.planes:                   # skin and inner layers: push out, and rub
            o += vel * dt
            q = p[i] - o
            pen = clear - np.einsum('ij,ij->i', q, nr)
            on = pen > 0
            i, nr, pen = i[on], nr[on], pen[on]
            p[i] += nr * pen[:, None]
            t = p[i] - s.x[i] - vel[on] * dt
            t -= nr * np.einsum('ij,ij->i', t, nr)[:, None]
            tl = np.linalg.norm(t, axis=1)
            p[i] -= t * np.minimum(1, mu * (pen + 2e-6) / np.maximum(tl, 1e-9))[:, None]
        if s.guard:                                             # the wearer's hands: keep the front bands apart
            i, side, half = s.guard
            p[i, 0] = side * np.maximum(p[i, 0] * side, half)
        s.v = (p - s.x) / dt
        s.x = p

    def run(s, steps, air, mu=.35, grav=9.81):
        """the same as calling step() that many times, in C (cloth_step.c)"""
        import ctypes, subprocess
        if not hasattr(Cloth, 'lib'):
            src, so = HERE / 'cloth_step.c', CACHE / 'cloth_step.so'
            if sys.platform == 'win32': so = HERE / 'cloth_step.dll'          # the 5060: cl /O2 /arch:AVX2 /fp:precise /LD cloth_step.c /link /EXPORT:run
            elif not so.exists() or so.stat().st_mtime < src.stat().st_mtime:
                subprocess.run(['cc', '-O3', '-march=native', '-ffp-contract=off', '-shared', '-fPIC', '-o', str(so), str(src), '-lm'], check=True)
            Cloth.lib = ctypes.CDLL(str(so))
        keep = []
        def d(a): a = np.ascontiguousarray(a, np.float64); keep.append(a); return a.ctypes.data_as(ctypes.c_void_p)
        def i(a): a = np.ascontiguousarray(a, np.int64); keep.append(a); return a.ctypes.data_as(ctypes.c_void_p)
        N, R = ctypes.c_int64, ctypes.c_double
        s.x, s.v = np.ascontiguousarray(s.x, np.float64), np.ascontiguousarray(s.v, np.float64)
        pl = s.planes
        co = np.concatenate([p[1] for p in pl]).astype(np.float64) if pl else np.zeros((0, 3))
        g = s.guard or (np.zeros(0, int), np.zeros(0), 0.0)
        assert not s.pin.any(), 'pinned points are only known to step()'
        Cloth.lib.run(N(steps), N(len(s.x)), d(s.x), d(s.v), d(s.m), R(s.dt), R(grav), R(air), R(mu), d(s.wind) if s.wind is not None else None,
                      N(len(s.H)), i(s.H), d(s.K), N(0), None, None, None, None, d(s.deg),
                      N(len(s.pairs)), i(s.pairs), d(s.nj if len(s.pairs) else np.zeros((0, 3))), d(s.side), R(getattr(s, 'thick', 0.0)),
                      N(len(co)), i(np.concatenate([p[0] for p in pl]) if pl else []), d(co), d(np.concatenate([p[2] for p in pl]) if pl else []), d(np.concatenate([p[3] for p in pl]) if pl else []),
                      d(np.concatenate([np.full(len(p[0]), p[4]) for p in pl]) if pl else []), None, N(0), N(len(g[0])), i(g[0]), d(g[1]), R(g[2]),
                      N(len(s.F)), i(s.F), d(s.G), d(s.A), d(s.Sh), d(s.lam))
        a = 0
        for p in pl:                                            # the skin has moved on meanwhile
            p[1][:] = co[a:a + len(p[0])]; a += len(p[0])

    def touch(s, solids, clear):
        """nearest skin point for every cloth point; solids: (search tree, faces, point velocities, reach)"""
        s.planes = []
        X = s.x.tolist()
        for bvh, f, vel, reach in solids:
            hit = [(i, *h) for i, h in ((i, bvh.find_nearest(x, reach)) for i, x in enumerate(X)) if h[0] is not None]
            if hit:
                s.planes.append((np.array([h[0] for h in hit]), np.array([h[1][:] for h in hit]), np.array([h[2][:] for h in hit]),
                                 vel[f[[h[3] for h in hit]]].mean(1), clear))

    def layers(s, thick, reach):
        """pairs of cloth points that lie on each other but are not neighbours in the cloth"""
        s.thick = thick
        n, nr = len(s.x), s.normals()
        c = np.floor(s.x / reach).astype(np.int64) + 512
        key = c[:, 0] << 20 | c[:, 1] << 10 | c[:, 2]
        order = np.argsort(key, kind='stable')
        ks = key[order]
        I, J = [], []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (c[:, 0] + dx) << 20 | (c[:, 1] + dy) << 10 | (c[:, 2] + dz)
                    lo, hi = np.searchsorted(ks, q, 'left'), np.searchsorted(ks, q, 'right')
                    cnt = hi - lo
                    i = np.repeat(np.arange(n), cnt)
                    J.append(order[np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt) + np.repeat(lo, cnt)]); I.append(i)
        I, J = np.concatenate(I), np.concatenate(J)
        d = s.x[I] - s.x[J]
        ok = (I != J) & (np.einsum('ij,ij->i', d, d) < reach ** 2)
        I, J, d = I[ok], J[ok], d[ok]
        far = np.linalg.norm(s.rest[I] - s.rest[J], axis=1) > 2.6 * reach      # not simply neighbours in the same piece
        far &= ~s.near(I, J)
        h_ = np.einsum('ij,ij->i', d, nr[J])                    # one above the other, not side by side
        far &= np.einsum('ij,ij->i', d, d) - h_ ** 2 < (.55 * reach) ** 2
        far &= np.abs(np.einsum('ij,ij->i', nr[I], nr[J])) > .5
        I, J, d = I[far], J[far], d[far]
        side = np.sign(np.einsum('ij,ij->i', d, nr[J])); side[side == 0] = 1
        k = I.astype(np.int64) * n + J                          # keep the side a pair was first seen on
        if len(s.pairs):
            old = s.pairs[:, 0].astype(np.int64) * n + s.pairs[:, 1]
            o = np.argsort(old); w = np.searchsorted(old[o], k); w[w == len(o)] = 0
            hit = old[o][w] == k
            side[hit] = s.side[o][w[hit]]
        s.pairs, s.side, s.nj = np.c_[I, J], side, nr[J]

    def near(s, I, J):
        """true when two points are within a few steps of each other across a seam"""
        if not hasattr(s, 'ring'):
            n = len(s.x)
            nb = [set() for _ in range(n)]
            for a, b in s.E.tolist():
                nb[a].add(b); nb[b].add(a)
            seam = np.where(s.onseam)[0]
            zone = set(seam.tolist())
            for _ in range(3):
                zone |= set().union(*(nb[i] for i in zone))
            keys = []
            for i in zone:
                r, edge = {i}, {i}
                for _ in range(5):
                    edge = set().union(*(nb[q] for q in edge)) - r
                    r |= edge
                keys += [i * n + q for q in r]
            s.ring = np.sort(np.array(keys, np.int64))
        k = I.astype(np.int64) * len(s.x) + J
        w = np.searchsorted(s.ring, k); w[w == len(s.ring)] = 0
        return s.ring[w] == k


G_BELL = {}
def bell(mid):
    """what fills the skirts of the robe out: an oval bell with soft waves, half widths measured from the owner's picture"""
    n = 96; z = np.linspace(101, 12, 40); w = np.interp(-z, [-101, -92, -80, -61, -21, -12], [12.0, 17.0, 21.0, 23.5, 28.0, 28.8]); d = np.interp(-z, [-101, -92, -80, -61, -21, -12], [7.0, 11.5, 15.0, 16.5, 18.6, 19.0]); a = np.linspace(0, 2 * math.pi, n, endpoint=False); wave = .8 * smooth((85 - z) / 60)[:, None] * np.sin(9 * a + .9 * np.sin(2 * a + .6))
    v = np.stack([(w[:, None] + wave) * np.cos(a), mid + (d[:, None] + wave) * np.sin(a), z[:, None] + 0 * a], -1).reshape(-1, 3); i, j = np.meshgrid(np.arange(39), np.arange(n), indexing='ij'); q = np.stack([i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n], -1).reshape(-1, 4); f = np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]; k = len(v); v = np.r_[v, [[0, mid, 101], [0, mid, 12]]]; j = np.arange(n)
    return dict(v=v, f=np.r_[f, np.c_[np.full(n, k), j, (j + 1) % n], np.c_[np.full(n, k + 1), 39 * n + (j + 1) % n, 39 * n + j]])


def envelope(B, layers):
    """what is worn below, with the body in it, as one smooth closed shape: cloth catches in the folds and openings of a single thin layer.
    layers: (drape, height above which it counts or None)"""
    Vs, Fs, n, sleeved = [], [], 0, False
    for z, above in layers:
        v, f = z['xw'], z['fw']
        if any('sleeve' in str(k) for k in z['keys']):          # its sleeves hang down already, but the arms are held out while the next layer is put on: only the trunk counts
            sleeved = True
            c = np.concatenate([np.abs(z[f'V|{k}'][z[f'F|{k}']].mean(1)) + [99 * ('sleeve' in str(k)), 0] for k in z['keys']]); f = f[(c[:, 0] < 16) | ((c[:, 1] > 40) & (c[:, 0] < 60))]
        if above: f = f[(v[f][:, :, 2] > above).all(1)]
        Vs.append(v); Fs.append(f + n); n += len(v)
    v, f = np.concatenate(Vs), np.concatenate(Fs)
    o = new_obj('shell', v, f)
    m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness, m.offset = 1.0, -1
    b = new_obj('body', pose(B, 1 if sleeved else 0), B['f'])
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.copy()
    bpy.data.objects.remove(o); o = bpy.data.objects.new('shell', me); bpy.context.scene.collection.objects.link(o)
    more = [b] + ([new_obj('bell', G_BELL['v'], G_BELL['f'])] if G_BELL else [])
    with bpy.context.temp_override(active_object=o, selected_editable_objects=[o, *more], object=o):
        bpy.ops.object.join()
    for n, k in (('r', 'REMESH'), ('s', 'SMOOTH'), ('q', 'TRIANGULATE')):
        m = o.modifiers.new(n, k)
        if k == 'REMESH': m.mode, m.voxel_size = 'VOXEL', .9
        if k == 'SMOOTH': m.factor, m.iterations = .5, 6 if len(layers) == 1 else 40
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    p = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3).astype(float)
    q = np.empty(len(me.polygons) * 3, 'i'); me.polygons.foreach_get('vertices', q); q = q.reshape(-1, 3)
    bpy.data.objects.remove(o)
    low = p[:, 2] < v[:, 2].max() + 1                           # without the arms, which move
    keep = component(len(p), q, np.where(low & (np.abs(p[:, 0]) < 22), np.abs(p[:, 0]), -1).argmax())      # the outer skin, not the hollows inside
    q = q[keep[q[:, 0]] & low[q].all(1) & (np.abs(p[q][:, :, 0]) < np.where(p[q][:, :, 2] > 120, 17 if sleeved else 26, np.where(p[q][:, :, 2] < 95, 40, 26))).all(1)]
    ids = np.unique(q); re = np.full(len(p), -1); re[ids] = np.arange(len(ids))
    log(f'worn below, as one shape: {len(ids)} points, z {p[ids, 2].min():.0f}..{p[ids, 2].max():.0f}, half width {np.abs(p[ids, 0]).max():.1f}')
    return dict(v=p[ids], f=re[q])


def mittens(B):
    """the same body with a smooth closed hull instead of each hand, so that no thumb catches in a cuff"""
    import bmesh
    v, f = [B['v']], B['f']
    more = {k: [B[k]] for k in B if k[:3] in ('wa_', 'wf_')}
    n = len(B['v'])
    for s in 'lr':
        w, a = B['j_hand_' + s], unit(B['j_hand_' + s] - B['j_lowerarm_' + s])
        t = (B['v'] - w) @ a
        near = np.linalg.norm(B['v'] - w - t[:, None] * a, axis=1) < 13
        hand = (t > 0) & (t < 26) & near
        b = bmesh.new()
        for p in B['v'][(t > -2.5) & (t < 26) & near]:
            b.verts.new(p)
        h = bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=[x for x in b.verts if not x.link_faces], context='VERTS')
        bmesh.ops.triangulate(b, faces=b.faces)
        for _ in range(2):                                      # even triangles, so that its corners are round
            bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if e.calc_length() > 1.6], cuts=1)
            bmesh.ops.triangulate(b, faces=b.faces)
        for _ in range(6):
            bmesh.ops.smooth_vert(b, verts=b.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.verts.index_update()
        x = np.array([p.co[:] for p in b.verts]); g = np.array([[p.index for p in q.verts] for q in b.faces])
        b.free()
        if np.einsum('ij,ij->i', np.cross(x[g[:, 1]] - x[g[:, 0]], x[g[:, 2]] - x[g[:, 0]]), x[g].mean(1) - x.mean(0)).sum() < 0:
            g = g[:, ::-1]
        x += unit(x - x.mean(0)) * .25
        f = np.concatenate([f[~np.r_[hand, np.zeros(n - len(hand), bool)][f].all(1)], g + n])
        v.append(x); n += len(x)
        for k in more:                                          # it moves with the forearm
            more[k].append(np.full(len(x), 1.0 if k[-1] == s else 0.0, B[k].dtype))
    return dict(B, v=np.concatenate(v), f=f, **{k: np.concatenate(a) for k, a in more.items()})


def sides(G):
    """for a crossed garment: 1 = points of the left (outer) front, -1 = of the right (inner) one"""
    lap = np.zeros(G.n, int)
    for k, p in G.P.items():
        a = G.start[k]; n = len(G.V[k])
        lap[a:a + n] = np.where(G.V[k][:, 0] > p.o[:, 0].max() / 2, 1, -1) if p.copy == '1' else -1 if p.flip else 1
    return lap


def lift(x, f, lap, gap=.45):
    """the outer front is raised softly wherever the inner one is closer than gap (cm) or shows through it"""
    x = x.copy()
    front = x[:, 1] < -3
    E = edges_of(f)[0]; deg = np.bincount(E.ravel(), minlength=len(x)).astype(float)
    def spread(u): return np.stack([np.bincount(E[:, 0], u[E[:, 1], k], len(x)) + np.bincount(E[:, 1], u[E[:, 0], k], len(x)) for k in range(u.shape[1])], 1) / deg[:, None]
    out = np.where((lap > 0) & front)[0]
    inner = f[((lap[f] < 0) & front[f]).all(1)]
    tree = bvhtree.BVHTree.FromPolygons(x.tolist(), inner.tolist())
    rim = np.zeros(len(x), bool); e, c = edges_of(inner); rim[e[c == 1]] = True
    for turn in range(6):
        t = x[f]; fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n = np.stack([sum(np.bincount(f[:, i], fn[:, k], len(x)) for i in range(3)) for k in range(3)], 1)
        n = unit(n)
        for _ in range(12): n = unit(n + spread(n))
        need, worst, count = np.zeros(len(x)), 9.0, 0
        for i in out:
            q, m, j, d = tree.find_nearest(x[i], 2.5)
            if q is None or rim[inner[j]].any(): continue
            s = float((x[i] - np.array(q)) @ np.array(m)); worst = min(worst, s); count += s < 0
            need[i] = min(max(gap - s, 0), 1.5)
        log(f'fronts: outer over inner at least {worst:.2f} cm, {count} of {len(out)} points show through')
        if worst > gap * .6: break
        for _ in range(30): need = np.maximum(need, spread(need[:, None])[:, 0] * .985)
        need[lap <= 0] = 0
        x += n * need[:, None]
    return x


def simulate(G, B, under):
    q = G.q
    G.mesh()
    pos, nrm = LAY[G.lay['kind']](G, B, under)
    B = mittens(B)                                              # from here on the cloth meets closed hands, sewing included
    P0, R0, F, stiff, gsm, shear = np.zeros((G.n, 3)), np.zeros((G.n, 2)), [], [], [], []
    for i, (k, V) in enumerate(G.V.items()):
        a, f, p = G.start[k], G.F[k], G.P[k]
        x = pos[k][f]
        out = np.einsum('ij,ij->i', np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]), nrm[k][f].mean(1))
        p.turned = bool(out.sum() < 0)                          # drawn side faces inward
        F.append((f[:, ::-1] if p.turned else f) + a)
        P0[a:a + len(V)], R0[a:a + len(V)] = pos[k], V
        n = 2 if p.double else 1
        gsm += [FAB[p.fab]['weight_gsm'] * (n + .7 * (n > 1))] * len(f)     # doubled bands carry an interlining
        stiff += [BEND[FAB[p.fab]['stiffness']] * (6 if p.double else 1)] * len(f)
        shear += [SHEAR[FAB[p.fab]['stiffness']] * (6 if p.double else 1)] * len(f)
    F, gsm, stiff = np.concatenate(F), np.array(gsm, float), np.array(stiff)
    E = edges_of(F)[0]
    L0 = np.linalg.norm(R0[E[:, 0]] - R0[E[:, 1]], axis=1)
    off = lambda P: np.percentile(np.abs(np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1) / L0 - 1), 99) * 100
    before = off(P0)
    guard = None
    if G.lay.get('open'):
        i = np.concatenate([np.arange(G.start[k], G.start[k] + len(G.V[k])) for k, p in G.P.items() if p.id in dict(G.lay['bands'])])
        i = i[(P0[i, 1] < -10) & (P0[i, 2] < 135)]
        guard = (i, np.sign(P0[i, 0]), G.lay['open'] / 2)
    tied = np.concatenate([np.arange(G.start[k], G.start[k] + len(G.V[k])) for k in G.V if k.split(':')[0] == G.lay['tied']]) if G.lay.get('tied') else None
    if G.lay.get('tied_top'): tied = np.where(P0[:, 2] > P0[:, 2].max() - G.lay['tied_top'])[0]
    fronts = None
    if G.lay.get('cross'):                                      # front points below the collarbone, left pieces and right pieces
        lap = sides(G)
        f_ = (P0[:, 1] < -6) & (np.abs(P0[:, 0]) < 27) & (P0[:, 2] < P0[:, 2].max() - 10)
        fronts = np.where(f_ & (lap > 0))[0].tolist(), np.where(f_ & (lap < 0))[0].tolist()
    import hashlib                                              # sewing takes 100 s and is the same as long as pattern, body and code are
    up = pose(B, 1)
    tag = hashlib.sha1(b''.join(np.ascontiguousarray(a).tobytes() for a in [P0, E, L0, G.sew, up] + [u['v'] for u in under]) + Path(__file__).read_text().split('def relax')[1].split('\nclass ')[0].encode()).hexdigest()[:12]
    kept = CACHE / f'{G.id}_sewn_{tag}.npy'
    if kept.exists():
        P0 = np.load(kept)
    else:
        solid, faces_, n_ = [up], [B['f']], len(up)
        for u in under:
            solid.append(u['v']); faces_.append(u['f'] + n_); n_ += len(u['v'])
        P0 = relax(P0, E, L0, G.sew, bvhtree.BVHTree.FromPolygons(np.concatenate(solid).tolist(), np.concatenate(faces_).tolist()), guard=guard, cross=fronts, hold=tied, fixed=G.lay['kind'] == 'cap')
        np.save(kept, P0)
    gap = np.linalg.norm(P0[G.sew[:, 0]] - P0[G.sew[:, 1]], axis=1)
    log(f'sewn: edges off by {before:.0f}% as laid out, {off(P0):.1f}% after pulling the seams shut; widest seam {gap.max() * 10:.1f} mm')

    grp = np.arange(G.n)                                        # sewn points become one point
    for _ in range(12):
        m = np.minimum(grp[G.sew[:, 0]], grp[G.sew[:, 1]])
        np.minimum.at(grp, G.sew[:, 0], m); np.minimum.at(grp, G.sew[:, 1], m); grp = grp[grp]
    where = {}                                                  # a seam sewn the wrong way round folds an edge onto itself
    for k, p in G.P.items():
        for (e, t), i in getattr(p, 's_at', {}).items():
            if t < .01 or t > p.e[e]['L'] - .01:                # the two ends may meet: an armhole is a loop
                continue
            j = where.setdefault((k, e, grp[G.start[k] + i]), i)
            if j != i:
                sys.exit(f'{k}: edge {e} is folded onto itself by the seams. Check the direction of its seams (LAYOUT same).')
    ids, w = np.unique(grp, return_inverse=True)
    cnt = np.bincount(w)
    x = scatter(w, P0, len(ids)) / cnt[:, None] / 100
    if G.lay['kind'] == 'cap':
        x[w[tied]] = P0[tied] / 100                             # the band decides where its seam lies
    f = w[F]
    flat = R0[F] / 100
    area = np.abs(np.cross(np.c_[flat[:, 1] - flat[:, 0], np.zeros(len(F))], np.c_[flat[:, 2] - flat[:, 0], np.zeros(len(F))])[:, 2]) / 2
    mass = sum(np.bincount(f[:, i], area * gsm / 1000 / 3, len(ids)) for i in range(3))
    dt = 1 / 24 / q['steps']
    C = Cloth(x, f, flat, mass, stiff, dt, np.array(shear))
    piece = np.concatenate([np.full(len(V), i) for i, V in enumerate(G.V.values())])
    C.rest = np.zeros((len(ids), 3)); C.rest[w] = np.c_[R0 / 100, piece * 10.0]
    C.onseam = cnt > 1
    if guard:
        j, one = np.unique(w[guard[0]], return_index=True)
        C.guard = (j, guard[1][one], guard[2] / 100)
    log(f'cloth {area.sum():.2f} m2, {mass.sum() * 1000:.0f} g with interlining, {len(ids)} points, step {dt * 1000:.2f} ms, bending capped on {C.capped * 100:.0f}% of the hinges, shear on {C.soft * 100:.0f}% of the triangles')

    if tied is not None:
        tied = np.unique(w[tied]); ax = slice(None) if G.lay['kind'] == 'cap' else slice(2, 3); begin = C.x[tied, ax].copy()      # a headband is tied fast, a waistband only stays at its height
    faces = B['f'].tolist()
    low, a0, a1, last = pose(B, 0) / 100, 24, 94, int(arg('--frames', 330))
    shells = [(bvhtree.BVHTree.FromPolygons((u['v'] / 100).tolist(), u['f'].tolist()), u['f'], np.zeros_like(u['v']), .03) for u in under]
    now = pose(B, 1) / 100
    bvh, still, quiet = bvhtree.BVHTree.FromPolygons(now.tolist(), faces), np.zeros_like(now), 0
    snaps = [int(i) for i in arg('--snap', '').split(',') if i]
    first, breeze = 0, float(arg('--breeze', .35))
    if arg('--resume'):                                         # a snapshot after the arms are down: go on from there, at rest
        first = int(Path(arg('--resume')).stem.split('_')[-1]) + 1
        assert first > a1 + 1, 'resume only from a snapshot after the arms are down'
        C.x[:], now = np.load(arg('--resume'))['v'] / 100, low
        C.v[:] = 0
        C.press(1)
        bvh = bvhtree.BVHTree.FromPolygons(now.tolist(), faces)
        log(f'goes on from frame {first}')
    clear, hit = .005, arg('--self', '1') == '1'
    belt = Belt(B, *G.lay['belt']) if G.lay.get('belt') else None
    may = np.zeros(len(ids), bool)                              # the belt holds the trunk of the garment, never a sleeve
    for k in G.V:
        if 'sleeve' not in k:
            may[w[G.start[k]:G.start[k] + len(G.V[k])][np.abs(G.V[k][:, 0]) < 33]] = True
        if k.split(':')[0] in ('B3_collar', 'B2_waistband', 'B2_leg', 'C1_front', 'C1_back'):
            may[w[G.start[k]:G.start[k] + len(G.V[k])]] = True
    slack = lambda fr: .07 * (1 - float(smooth((fr - G.lay.get('belt_at', 2)) / 16)))      # tied within the first second; a closed robe hangs free first
    for fr in range(first, last + 1):
        moving = a0 <= fr <= a1
        if moving:                                              # the arms come down to the MetaHuman pose
            nxt = pose(B, 1 - smooth((fr + 1 - a0) / (a1 - a0))) / 100 if fr < a1 else low
            bvh = bvhtree.BVHTree.FromPolygons(now.tolist(), faces)
            vel, now = (nxt - now) * 24, nxt
        else:
            vel = still
            if fr == a1 + 1:
                bvh = bvhtree.BVHTree.FromPolygons(now.tolist(), faces)
        C.press(60 if fr < a0 - 8 else 1)                       # stiff at first, to iron out creases left by the layout
        if fr == a1 + 78:
            C.guard = None
        # a light, turning breeze (about 1 m/s) moves the silk before it comes to rest, so that the folds are its own
        gust = float(smooth((fr - a1 + 20) / 20) * (1 - smooth((fr - a1 - 45) / 35)))
        if gust > 0:
            t, X = fr / 24, C.x
            to = np.array([.12 * math.sin(1.7 * t), .8 * math.cos(1.1 * t + .6), 0])      # hardly sideways: soft silk would slide round the body
            swirl = np.sin(X[:, 0] * 23 + 2.1 * t) + np.sin(X[:, 2] * 7 - 1.3 * t + X[:, 0] * 11) + np.sin(X[:, 1] * 27 + 1.7 * t + 1)
            nw = C.normals()
            C.wind = nw * ((nw @ to) * 5 + swirl * 1.6)[:, None] * gust * breeze
        else:
            C.wind = None
        x0 = C.x.copy()
        air = 2.0 if fr < a1 + 110 else 2 + 10 * smooth((fr - a1 - 110) / 60)
        part = q['steps'] // 10                                 # ten looks a frame at which layers lie on each other
        for k in range(0, q['steps'], part):
            if k % (q['steps'] // 2) == 0 and not (moving and k):
                C.touch([(bvh, B['f'], vel, .05)] + shells, clear)
                if belt:
                    C.planes.append(belt.planes(C.x, slack(fr + k / q['steps']), (slack(fr) - slack(fr + 1)) * 24, may))
            if hit and (fr >= a0 - 6 or G.lay.get('cross')):                            # cloth on cloth only once the coat hangs free
                C.layers(.0025, q['h'] / 100 * .95)
            if arg('--check') and fr in (0, a0 + 3):            # the C loop against the readable one
                y = C.x.copy(), C.v.copy(), [p[1].copy() for p in C.planes]
                for _ in range(6):
                    C.step(air)
                want = C.x
                C.x, C.v = y[0].copy(), y[1].copy()
                for p, o in zip(C.planes, y[2]):
                    p[1][:] = o
                C.run(6, air)
                log(f'check at frame {fr}: C and Python differ by at most {np.abs(C.x - want).max():.2e} m after 6 steps, which moved {np.abs(want - y[0]).max():.2e} m')
                C.x, C.v = y[0], y[1]
                for p, o in zip(C.planes, y[2]):
                    p[1][:] = o
            if G.lay.get('closed'):                            # a closed robe is first tugged down without friction, which pulls out the folds of the layout
                C.run(part, air, mu=.35 * float(smooth((fr - 16) / 6)), grav=9.81 * (2 - float(smooth((fr - 4) / 6))))
            else:
                C.run(part, air)
            if tied is not None:
                C.x[tied, ax] = begin; C.v[tied, ax] = 0
        mv = np.linalg.norm(C.x - x0, axis=1).mean() * 1000
        if not np.isfinite(C.x).all():
            sys.exit(f'cloth blew up at frame {fr}')
        if fr in snaps:
            np.savez(Path(arg('--snapdir')) / f'{G.id}_{fr:03d}.npz', v=C.x * 100, f=C.F, b=now * 100, bf=B['f'])
        if fr % 20 == 0 or fr == last:
            t = np.linalg.norm(np.einsum('tjd,tjk->tdk', C.G, C.x[C.F]), axis=2).ravel() - 1
            log(f'frame {fr}: move {mv:.2f} mm, stretch mean {t.mean() * 100:.2f}% 99th {np.percentile(np.abs(t), 99) * 100:.1f}%, z {C.x[:, 2].min() * 100:.1f}..{C.x[:, 2].max() * 100:.1f}, layer pairs {len(C.pairs)}')
        quiet = quiet + 1 if fr > a1 + 140 and mv < .2 else 0
        if quiet > 5:
            log(f'hangs still at frame {fr}')
            break
    if G.lay['kind'] == 'cap':                                  # Unreal draws his hair up to 14 mm thick: the crown gives way, the band keeps its fit
        z = C.x[:, 2:3] * 100 - np.interp(C.x[:, 1:2] * 100, [-12, 7], G.lay['rim'])
        C.x += unit(C.x - [0, -.03, 1.70]) * .007 * smooth((z - 1.5) / 4)
    np.savez_compressed(CACHE / f"{G.id}_sim{arg('--tag', '')}.npz", v=C.x[w] * 100, f=F, grp=w, xw=C.x * 100, fw=w[F], frames=fr, h=q['h'],
                        keys=np.array(list(G.V)), turned=np.array([G.P[k].turned for k in G.V]),
                        **{f'V|{k}': v for k, v in G.V.items()}, **{f'F|{k}': v for k, v in G.F.items()})
    log('saved the draped cloth')


# ------------------------------------------------------------------ fine geometry
def wave(s, seed, lam):
    """soft random wave along a seam, -1..1"""
    r = np.random.default_rng(seed)
    return sum(np.sin(s * 2 * math.pi / (lam * k) + p) * w for k, p, w in zip((.8, 1.27, 2.1), r.uniform(0, 6.3, 3), (.4, .35, .25)))


class Skin:
    """the draped cloth as a smooth surface over the flat pattern"""
    def __init__(s, G, Z):
        s.G, s.Z = G, Z
        v, f = Z['v'], Z['f']
        n = np.zeros_like(v)
        fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        for i in range(3):
            np.add.at(n, Z['grp'][f[:, i]], fn)
        s.v, s.n, s.k = v, unit(n[Z['grp']]), {}
        a = 0
        for k, t in zip(Z['keys'], Z['turned']):
            k = str(k)
            V, F = Z[f'V|{k}'], Z[f'F|{k}']
            s.k[k] = (a, V, F, bvhtree.BVHTree.FromPolygons([(x, y, 0) for x, y in V], [tuple(map(int, q)) for q in F]))
            G.P[k].turned = bool(t)
            a += len(V)

    def at(s, k, P):
        a, V, F, bvh = s.k[k]
        hit = [bvh.find_nearest((x, y, 0)) for x, y in P]
        T = F[[h[2] for h in hit]]
        Q = np.array([h[0][:2] for h in hit])
        A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        cr = lambda u, w: u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
        d = cr(B - A, C - A)
        b1, b2 = cr(Q - A, C - A) / d, cr(B - A, Q - A) / d
        b = np.stack([1 - b1 - b2, b1, b2], 1)
        p, n = s.v[T + a], s.n[T + a]
        flat = np.einsum('ij,ijk->ik', b, p)
        dd = np.einsum('ijk,ijk->ij', flat[:, None] - p, n)
        proj = flat[:, None] - dd[:, :, None] * n
        return .3 * flat + .7 * np.einsum('ij,ijk->ik', b, proj), unit(np.einsum('ij,ijk->ik', b, n))


SINGLE, G0 = .028, .010                                        # shown thickness of one silk layer, and of a seam ditch (cm)


def finish(e):
    f = e['finish']
    if f.startswith('turned'):
        return 'hem', float(f.split()[-1])
    return ('sewn', 0) if f == 'sewn' else ('fold', 0)


def rows(kind, w, sa, thick):
    r = {'hem': [.03, .08, .16, w - .3, w - .2, w - .13, w - .06, w, w + .06, w + .16],
         'sewn': [.04, .1, .2, .35] + ([] if thick else [sa - .12, sa, sa + .12]),
         'fold': [.02, .05, .1, .18, .3]}[kind]
    return [x for x in r if x > 0]


def fine_piece(G, k, q, ride=False):
    """flat points and triangles of the finished piece, with rows of points that follow every hem and seam"""
    p, thick = G.P[k], G.P[k].double or ride
    loop, inner, off = [], [], {}
    for e in sorted(p.e.values(), key=lambda e: e['idx'][0]):
        kind, w = finish(e)
        n = [np.linspace(a, b, max(1, math.ceil((b - a) / q['along'])) + 1)[:-1] for a, b in zip(e['c'], e['c'][1:])]
        t = np.concatenate(n)
        near = np.array([x for x in (.03, .08, .16, .30) if x < e['L'] / 3])   # fine steps into every corner
        t = np.sort(np.concatenate([t, near, e['L'] - near]))
        t = t[np.r_[True, np.diff(t) > .012]]
        loop.append(p.at(e['name'], t))
        off[e['name']] = rows(kind, w, min(e['seam_allowance'], 1.2), thick)
        for d in off[e['name']]:
            tt = np.linspace(0, e['L'], max(2, math.ceil(e['L'] / q['along'])) + 1)
            tt = np.unique(np.concatenate([tt, near, e['L'] - near]))
            inner.append(np.c_[p.at(e['name'], tt) + p.inward(e['name'], tt) * d, np.full(len(tt), d)])
    loop = np.concatenate(loop)
    R = np.concatenate(inner)
    R = R[inside(R[:, :2], p.o)]
    d = np.min([p.dist(R[:, :2], e)[0] for e in p.e], axis=0)
    R = R[(d > .015) & (d <= R[:, 2] + 1e-6), :2]
    near = np.array([p.dist(R, e)[0] for e in p.e])            # a row stops where another edge's row is closer than it
    H = hexgrid(p.o, q['fine'])
    ok = np.ones(len(H), bool)
    for e in p.e:
        d = p.dist(H, e)[0]
        for r in [0] + off[e]:
            ok &= np.abs(d - r) > .22 * min(1, max(r * 2, .6))
    P = np.concatenate([R, H[ok]])
    _, i = np.unique((P / .018).round(), axis=0, return_index=True)
    P = P[np.sort(i)]
    return triangulate(loop, P)


def profile(G, k, P, ride=False):
    """how far the outer and inner face stand off the cloth, the pucker, and how many layers lie there"""
    p = G.P[k]
    if ride:
        half = .045
    elif p.double:
        half = .075
    else:
        half = SINGLE / 2
    o, i, m, lay = np.full(len(P), half), np.full(len(P), half), np.zeros(len(P)), np.full(len(P), 3.0 if p.double else 1.0)
    if p.double:                                               # a padded band is fuller in the middle
        w = np.min([p.dist(P, e)[0] for e in ('bottom', 'top')], axis=0)
        o += .03 * smooth(w / 1.2); i += .02 * smooth(w / 1.2)
    ends = []
    for n, e in p.e.items():
        d, s = p.dist(P, n)
        kind, w = finish(e)
        seed = sum(map(ord, k + n))
        if kind == 'hem' and not ride:
            on = 1 - smooth((d - w) / .07 + .5)
            o += .018 * on
            i += .055 * on
            lay += 1.4 * on
            o -= .035 * np.exp(-((d - w + .1) / .07) ** 2)
            m += .05 * wave(s, seed, 1.3) * np.exp(-((d - w + .1) / .55) ** 2) + .035 * wave(s, seed + 1, 2.6) * np.exp(-(d / .5) ** 2)
            ends.append((d, .07))
        elif kind == 'sewn' and not ride:
            sa = min(e['seam_allowance'], 1.2)
            if not p.double:
                on = smooth(d / .1) * (1 - smooth((d - sa) / .12 + .5))
                o += .022 * on
                i += .05 * on
                lay += 1.0 * on
                m += .045 * wave(s, seed, 1.1) * np.exp(-((d - .25) / .5) ** 2) * smooth(d / .2)
            else:
                o -= .045 * np.exp(-((d - .3) / .08) ** 2)     # row of stitches that holds the band down
                m += .02 * wave(s, seed, .9) * np.exp(-((d - .3) / .4) ** 2) * smooth(d / .2)
        elif ride and kind == 'sewn' and n in ('left', 'right'):
            ends.append((d + .03, .05))                        # joined to the other half of the strip: only a fine crease
        else:
            ends.append((d, max(.06, half * 1.3)))
    for n, e in p.e.items():                                   # seams dip to a ditch, open edges are rounded off
        if finish(e)[0] == 'sewn' and not ride:
            r = .13 if p.double else .07
            d = np.clip(p.dist(P, n)[0] / r, 0, 1)
            c = np.sqrt(1 - (1 - d) ** 2)
            o, i = G0 + (o - G0) * c, G0 + (i - G0) * c
    for d, r in ends:
        c = np.sqrt(1 - (1 - np.clip(d / r, 0, 1)) ** 2)
        o, i = o * c, i * c
    return o, i, m, lay


def ride_to(G, sid, k, P):
    """a strip stitched onto another piece: its flat points -> points on that piece"""
    p = G.P[k]
    sm = G.seam_side(sid, p.copy)
    other = sm['b'] if sm['a'][0][0] == k else sm['a']
    s, off, out, host = np.abs(P[:, 0]), 0, np.zeros((len(P), 2)), other[0][0]
    for kk, e, a, b in other:
        m = (s >= off - 1e-6) & (s <= off + b - a + 1e-3)
        t = np.clip(s[m] - off + a, 0, G.P[kk].e[e]['L'])
        out[m] = G.P[kk].at(e, t) + G.P[kk].inward(e, t, 1.0) * (P[m, 1:2] + .12)
        off += b - a
    return host, out


def capsule(A, B, N, r):
    """short thread lying on the cloth from A to B: a flat-ended bump, 12 points"""
    n = len(A)
    t = unit(B - A)
    side = unit(np.cross(N, t))
    V = []
    for f, h in ((0, -.2), (.22, .8), (.78, .8), (1, -.2)):
        c = A + (B - A) * f
        w = .55 if h < 0 else 1
        V += [c - side * r * w - N * r * .3, c + N * r * h * 1.1, c + side * r * w - N * r * .3]
    V = np.stack(V, 1).reshape(-1, 3)
    q = np.array([(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(3) for j in range(2)])
    return V, (q[None] + 12 * np.arange(n)[:, None, None]).reshape(-1, 4)


def build(G, Z=None):
    q = G.q
    Z = Z or dict(np.load(CACHE / f'{G.id}_sim.npz'))          # bank.py builds the coat on every frame of its cloth
    S = Skin(G, Z)
    parts = []                                                 # v, f, uv, material, layers, piece id
    stitches = []
    ride_seam = dict(G.lay['ride'])
    for k, p in G.P.items():
        ride = k in G.ride
        P, F = fine_piece(G, k, q, ride)
        o, i, m, lay = profile(G, k, P, ride)
        if ride:
            host, H = ride_to(G, ride_seam[p.id], k, P)
            X, N = S.at(host, H)
            ho, _, hm, _ = profile(G, host, H)
            ho = np.maximum(ho, SINGLE / 2 + .022)             # the strip bridges the seams under it
            turned = G.P[host].turned ^ (p.ccw != G.P[host].ccw)
            # ride strips are drawn from the seam inward, so they follow the coat's own drawn side
            a = X[F]
            turned = np.einsum('ij,ij->i', np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), N[F[:, 0]]).sum() < 0
            f = F[:, ::-1] if turned else F
            V = X + N * (ho + hm + 2 * o - .004)[:, None]
            parts.append((V, f, P, p.fab, lay + 2, k))
        else:
            X, N = S.at(k, P)
            f = F[:, ::-1] if p.turned else F
            n = len(P)
            parts.append((np.concatenate([X + N * (m + o)[:, None], X + N * (m - i)[:, None]]),
                          np.concatenate([f, f[:, ::-1] + n]), np.concatenate([P, P]), p.fab, np.concatenate([lay, lay]), k))
        # stitches: small running stitches on hems, bands and strips
        for nme, e in p.e.items():
            kind, w = finish(e)
            if ride:
                lines = [(.14, .42, .24)] if nme in ('bottom', 'top') else []
            elif kind == 'hem':
                lines = [(w - .1, .62, .16)]
            elif kind == 'sewn' and p.double and nme == 'bottom':
                lines = [(.3, .5, .26)]
            else:
                lines = []
            for d, step, ln in lines:
                t = np.arange(.3, e['L'] - .3, step)
                A, C = (p.at(nme, x) + p.inward(nme, x) * d for x in (t, t + ln))
                ok = inside(A, p.o) & inside(C, p.o)
                A, C = A[ok], C[ok]
                if ride:
                    host, HA = ride_to(G, ride_seam[p.id], k, A)
                    _, HC = ride_to(G, ride_seam[p.id], k, C)
                    pts = []
                    for a, h in ((A, HA), (C, HC)):
                        x, nn = S.at(host, h)
                        pts.append((x + nn * (np.maximum(profile(G, host, h)[0], SINGLE / 2 + .022) + profile(G, host, h)[2] + 2 * profile(G, k, a, True)[0] - .002)[:, None], nn))
                else:
                    pts = []
                    for a in (A, C):
                        x, nn = S.at(k, a)
                        oo, _, mm, _ = profile(G, k, a)
                        pts.append((x + nn * (oo + mm)[:, None], nn))
                if len(A):
                    stitches.append((pts[0][0], pts[1][0], pts[0][1], p.fab))
        log(f'{k}: {len(P)} fine points')
    return parts, stitches, Z


# ------------------------------------------------------------------ colour and cloth
WEAVE = 2.2                                                    # 1 = thread contrast as scanned
LOOM = {'fluid': .03, 'medium': .04, 'stiff': .08}              # how uneven the hand-woven cloth is (map: 0.5 +- 0.13)
# pieces that carry the painted scroll: how many repeats fit along the piece (None = natural 30 cm), and the height of the flowers
PAINT = {'A3_collar': (None, 1.0), 'A3_cuff': (2, .78)}
def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def material(fid, px=2048):
    fid, _, paint = fid.partition('+')
    f = FAB[fid]
    m = bpy.data.materials.new(fid + ('_painted_scroll' if paint else ''))
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    d = HERE / 'fabric' / f['texture_folder']
    N, L = nt.nodes.new, nt.links.new
    uvw = N('ShaderNodeUVMap'); uvw.uv_map = 'weave'
    def tex(pat, colour):
        g = sorted(d.glob(pat))
        if not g:
            return None
        im = bpy.data.images.load(str(g[0]), check_existing=True)
        im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
        if im.size[0] > px:
            im.scale(px, px)
        t = N('ShaderNodeTexImage')
        t.image = im
        L(uvw.outputs[0], t.inputs[0])
        return t
    c = tex('*_diff_*', True)
    im = c.image.copy(); im.scale(32, 32)
    mean = np.array(im.pixels[:]).reshape(-1, 4)[:, :3].mean(0)
    bpy.data.images.remove(im)
    mean = np.where(mean <= .04045, mean / 12.92, ((mean + .055) / 1.055) ** 2.4)
    mul = N('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = lin(f['tint_hex']) / mean
    # the scans are flat-lit and very even; the thread contrast is raised so the weave can be seen (WEAVE)
    con = N('ShaderNodeMix'); con.data_type = 'RGBA'; con.clamp_factor = False; con.inputs['Factor'].default_value = WEAVE
    con.inputs[6].default_value = (*lin(f['tint_hex']), 1)
    L(c.outputs['Color'], mul.inputs[0]); L(mul.outputs[0], con.inputs[7])
    # hand-loomed silk: uneven weft, slubs, uneven dye (one tile = 60 cm of cloth)
    mp = N('ShaderNodeVectorMath'); mp.operation = 'MULTIPLY'; mp.inputs[1].default_value = (f['tile_cm'][0] / 60, f['tile_cm'][1] / 60, 1)
    L(uvw.outputs[0], mp.inputs[0])
    loom = N('ShaderNodeTexImage'); loom.image = bpy.data.images.load(str(HERE / 'fabric' / 'painted' / 'handloom_60cm_2k.png'), check_existing=True)
    loom.image.colorspace_settings.name = 'Non-Color'; L(mp.outputs[0], loom.inputs[0])
    amt = LOOM[f['stiffness']]
    lm = N('ShaderNodeMapRange'); lm.clamp = False; lm.inputs[3].default_value, lm.inputs[4].default_value = 1 - amt, 1 + amt
    L(loom.outputs['Color'], lm.inputs[0])
    un = N('ShaderNodeVectorMath'); un.operation = 'SCALE'; L(con.outputs[2], un.inputs[0]); L(lm.outputs[0], un.inputs['Scale'])
    colour = un.outputs[0]
    if paint:
        uvp = N('ShaderNodeUVMap'); uvp.uv_map = 'paint'
        def ptex(name, space):
            t = N('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(HERE / 'fabric' / 'painted' / name), check_existing=True)
            t.image.colorspace_settings.name = space
            t.image.alpha_mode = 'CHANNEL_PACKED'
            L(uvp.outputs[0], t.inputs[0])
            return t
        pic = ptex('scroll_paint_4k.png', 'sRGB')
        # pigment sits on the threads: the weave shows through it
        thr = N('ShaderNodeVectorMath'); thr.operation = 'DIVIDE'; thr.inputs[1].default_value = lin(f['tint_hex']); L(colour, thr.inputs[0])
        onto = N('ShaderNodeVectorMath'); onto.operation = 'MULTIPLY'; L(pic.outputs['Color'], onto.inputs[0]); L(thr.outputs[0], onto.inputs[1])
        cov = N('ShaderNodeMath'); cov.operation = 'MULTIPLY'; cov.inputs[1].default_value = .93; L(pic.outputs['Alpha'], cov.inputs[0])
        mx = N('ShaderNodeMix'); mx.data_type = 'RGBA'; L(cov.outputs[0], mx.inputs['Factor']); L(colour, mx.inputs[6]); L(onto.outputs[0], mx.inputs[7])
        colour = mx.outputs[2]
    L(colour, b.inputs['Base Color'])
    r = tex('*_rough_*', False)
    if r:
        L(r.outputs['Color'], b.inputs['Roughness'])
    n = tex('*_nor_gl_*', False)
    if n:
        nm = N('ShaderNodeNormalMap'); nm.uv_map = 'weave'; nm.inputs['Strength'].default_value = 1.4
        L(n.outputs['Color'], nm.inputs['Color'])
        out = nm.outputs[0]
        if paint:                                              # pigment is about 0.1 mm thick
            bp = N('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1; bp.inputs['Distance'].default_value = .00012
            L(ptex('scroll_height_4k.png', 'Non-Color').outputs['Color'], bp.inputs['Height']); L(out, bp.inputs['Normal'])
            out = bp.outputs[0]
        L(out, b.inputs['Normal'])
    silk = f['stiffness'] == 'fluid' or 'juan' in fid
    b.inputs['Sheen Weight'].default_value = .25 if silk else .1
    b.inputs['Sheen Roughness'].default_value = .4
    if f.get('sheer'):                                         # one layer lets light through, hems and seams do not
        at = N('ShaderNodeAttribute'); at.attribute_name = 'layers'
        p = N('ShaderNodeMath'); p.operation = 'POWER'; p.inputs[0].default_value = .50   # light let through per face
        s = N('ShaderNodeMath'); s.operation = 'SUBTRACT'; s.inputs[0].default_value = 1
        dn = N('ShaderNodeMath'); dn.operation = 'MULTIPLY'; L(at.outputs['Fac'], dn.inputs[0]); L(lm.outputs[0], dn.inputs[1]); L(dn.outputs[0], p.inputs[1]); L(p.outputs[0], s.inputs[1]); L(s.outputs[0], b.inputs['Alpha'])
    m.diffuse_color = (*lin(f['tint_hex']), 1)
    return m


def assemble(G, parts, stitches):
    """one mesh, sewn edges merged, UV 'weave' (1 = one fabric tile, true size) and UV 'pattern' (all pieces laid out in 0..1)"""
    import bmesh
    mats, V, F, uv, uv2, mi, lay, base = [], [], [], [], [], [], [], 0
    boxes = sorted(((np.ptp(P[2], axis=0) + 2, P[5]) for P in parts), key=lambda b: -b[0][1])   # simple shelf packing
    width, x, y, row, place = 160, 0, 0, 0, {}
    for (w, h), k in boxes:
        if x + w > width:
            x, y, row = 0, y + row, 0
        place[k] = (x + 1, y + 1); x += w; row = max(row, h)
    side = max(width, y + row)
    uv3 = []
    for v, f, P, fab, l, k in parts:
        p, face = G.P[k], np.full(len(f), 0)
        names = [fab]
        if p.id in PAINT:                                       # outer face painted, inner face plain
            names.append(fab + '+scroll')
            face[:len(f) // 2] = 1
        for n_ in names:
            if n_ not in mats:
                mats.append(n_)
        n_, scale = PAINT.get(p.id, (None, 1))
        lo, hi = p.o.min(0), p.o.max(0)
        rep = 30.0 * scale if n_ is None else (hi[0] - lo[0]) / n_
        uv3.append(np.c_[np.abs(P[:, 0]) / rep, .5 + (P[:, 1] - (lo[1] + hi[1]) / 2) / (6 * scale)])
        t = np.array(FAB[fab]['tile_cm'], float)
        V.append(v); F.append(f + base); uv.append(P / t); uv2.append((P - P.min(0) + place[k]) / side)
        mi += [mats.index(names[i]) for i in face]; lay.append(l); base += len(v)
    V, F, uv, uv2, uv3, lay = map(np.concatenate, (V, F, uv, uv2, uv3, lay))
    o = new_obj(G.id, V / 100, F)
    m = o.data
    for f in mats:
        m.materials.append(material(f))
    m.polygons.foreach_set('material_index', mi)
    m.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    li = np.empty(len(m.loops), 'i'); m.loops.foreach_get('vertex_index', li)
    for n, u in (('weave', uv), ('pattern', uv2), ('paint', uv3)):
        m.uv_layers.new(name=n).data.foreach_set('uv', u[li].astype('f').ravel())
    m.uv_layers['weave'].active_render = True
    a = m.attributes.new('layers', 'FLOAT', 'POINT'); a.data.foreach_set('value', lay.astype('f'))
    b = bmesh.new(); b.from_mesh(m)
    n0 = len(b.verts)
    bmesh.ops.remove_doubles(b, verts=[v for v in b.verts if v.is_boundary], dist=.00012)
    open_ = sum(e.is_boundary for e in b.edges)
    b.to_mesh(m); b.free()
    log(f'{G.id}: {len(m.vertices)} points, {len(m.polygons)} triangles, merged {n0 - len(m.vertices)}, open edges left {open_}')
    if stitches:
        sv, sf, n = [], [], 0
        for A, C, N, fab in stitches:
            v, f = capsule(A, C, N, .022)
            sv.append(v); sf.append(f + n); n += len(v)
        s = new_obj(G.id + '_stitches', np.concatenate(sv) / 100, np.concatenate(sf))
        red = stitches[0][3] == 'robe_red'; th = bpy.data.materials.new('thread_red' if red else 'silk_thread'); th.use_nodes = True
        bs = th.node_tree.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value = (*lin('#8E2F20' if red else '#E9E1CB'), 1); bs.inputs['Roughness'].default_value = .45
        s.data.materials.append(th)
        s.data.polygons.foreach_set('use_smooth', np.ones(len(s.data.polygons), bool))
        log(f'{n // 12} stitches')
    return o


def export(G, Z, B):
    OUT.mkdir(exist_ok=True)
    sim = new_obj(G.id + '_sim', Z['xw'] / 100, Z['fw'])
    sim.hide_render = True
    bpy.ops.object.select_all(action='DESELECT')
    for o in bpy.data.objects:
        if o.name.startswith(G.id):
            o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(OUT / f'{G.id}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE',
                             use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
    man = {f: dict(FAB[f], folder=str(HERE / 'fabric' / FAB[f]['texture_folder'])) for f in {p.fab for p in G.P.values()}}
    note = dict(garment=G.id, uv0='weave: 1 unit = one fabric tile, so the textures are at true size', uv1='pattern: all pieces laid out in 0..1, for baking and painting',
                uv2='paint: the flower scroll fabric/painted/scroll_paint_4k.png (RGB pigment, A coverage) and scroll_height_4k.png on the slot *_painted_scroll',
                handloom='fabric/painted/handloom_60cm_2k.png: grey, 0.5 = even; multiply colour and opacity by 1 +- LOOM, one tile = 60 cm',
                normal_maps='files *_nor_gl_* are OpenGL; in Unreal tick Flip Green Channel on the texture',
                meshes={G.id: 'finished cloth', G.id + '_stitches': 'thread', G.id + '_sim': 'light single layer for Chaos Cloth'},
                axes='Blender -Y front, metres; the FBX importer turns this into Unreal +Y front, cm', fabrics=man)
    (OUT / f'{G.id}_unreal.json').write_text(json.dumps(note, ensure_ascii=False, indent=1))


# ------------------------------------------------------------------ pictures
def pictures(G, B, Z):
    sc = bpy.context.scene
    v = B['v'] / 100
    man = new_obj('mannequin', v, B['f'])
    man.data.polygons.foreach_set('use_smooth', np.ones(len(B['f']), bool))
    mm = bpy.data.materials.new('mannequin'); mm.use_nodes = True
    b = mm.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.42, .40, .38, 1); b.inputs['Roughness'].default_value = .7
    man.data.materials.append(mm)
    bpy.ops.mesh.primitive_plane_add(size=30)
    fl = bpy.data.materials.new('floor'); fl.use_nodes = True
    fl.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .31, 1)
    bpy.context.object.data.materials.append(fl)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .22
    rig = bpy.data.objects.new('lights', None); sc.collection.objects.link(rig)
    for loc, e, size, col in (((-3.3, -1.25, 2.5), 210, .5, (1, .95, .88)), ((2.8, -2.4, 1.8), 22, 1.6, (.85, .92, 1)), ((1.2, 2.8, 2.6), 95, 1.0, (1, .97, .92))):      # the main lamp rakes across the folds
        l = bpy.data.lights.new('a', 'AREA'); l.energy, l.size, l.color = e, size, col
        o = bpy.data.objects.new('a', l); o.location = loc; o.parent = rig
        o.rotation_euler = (Vector((0, 0, 1.05)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    r, cy = sc.render, sc.cycles
    r.engine, cy.device, cy.samples, cy.use_denoising = 'CYCLES', 'CPU', int(arg('--samples', G.q['samples'])), True
    cy.transparent_max_bounces, cy.max_bounces = 24, 6
    r.use_persistent_data = False
    sc.view_settings.view_transform = 'AgX'
    sim = Z['v'] / 100
    front = sim[sim[:, 1] < 0]
    # hem close-up: the front corner of her right side slit
    c = sim[(sim[:, 0] < -.08) & (sim[:, 1] < .02) & (sim[:, 2] < sim[:, 2].min() + .12)]
    hem_at = Vector(c[(c @ np.array([-1, .0, -.6])).argmax()])
    n = Vector(B['j_neck_01'] / 100)
    px = G.q['px']
    shots = [('front', (0, 0, .87), (0, -4.6, 1.15), 70, (px, int(px * 1.45))),
             ('three_quarter', (0, 0, .87), (2.9, -3.55, 1.35), 70, (px, int(px * 1.45))),
             ('back', (0, 0, .87), (0, 4.6, 1.25), 70, (px, int(px * 1.45))),
             ('collar', tuple(n + Vector((-.035, -.08, -.10))), (-.36, -.74, n.z + .16), 85, (int(px * 1.3), int(px * 1.3))),
             ('hem', tuple(hem_at + Vector((.055, 0, .045))), tuple(hem_at + Vector((-.10, -.42, .13))), 90, (int(px * 1.3), int(px * 1.3))),
             ('nape', tuple(n + Vector((0, .06, .0))), (.10, .75, n.z + .22), 78, (px, px))]
    only = arg('--shots')
    for name, at, frm, lens, res in shots:
        if only and name not in only.split(','):
            continue
        rig.rotation_euler = (0, 0, math.pi * .92 if name in ('back', 'nape') else 0)
        cam.lens, co.location = lens, frm
        co.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler()
        r.resolution_x, r.resolution_y = res
        r.filepath = str(OUT / f'{G.id}_{name}.png')
        bpy.ops.render.render(write_still=True)
        log('picture', r.filepath)


def arg(n, d=None):
    a = sys.argv[sys.argv.index('--') + 1:]
    return a[a.index(n) + 1] if n in a else d


def main():
    a = [x for x in sys.argv[sys.argv.index('--') + 1:]]
    outfit, gid = a[0], a[1]
    q, stage = QUALITY[arg('--quality', 'draft')], arg('--stage', 'all')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    B = load_body()
    want = D['meta']['body']
    log('body against the pattern:', measure(B), '| assumed', {k: want[k] for k in ('height', 'bust', 'waist', 'hip', 'natural_waist_above_floor')})
    G = Garment(outfit, gid, q)
    if stage in ('all', 'sim'):
        under = []
        for other in G.outfit['layers_inside_out']:
            if other == gid:
                break
            if other in G.lay.get('without', ()): continue
            c = CACHE / f'{other}_sim.npz'
            if c.exists():
                z = np.load(c); under.append((dict(z), G.lay.get('above', {}).get(other)))
            else:
                log(f'note: {other} belongs under {gid} but is not made yet; draped without it')
        shapes = []
        if G.lay.get('bell'): b_ = pose(B, 1); b_ = b_[np.abs(b_[:, 2] - 99) < 3]; G_BELL.update(bell((b_[:, 1].min() + b_[:, 1].max()) / 2)); shapes = [] if under else [dict(G_BELL)]
        simulate(G, B, [envelope(B, x) for x in ([under] if G.lay.get('closed') else [[u] for u in under]) if x] + shapes)
    if stage == 'lift' or (G.lay.get('cross') and stage in ('all', 'sim')):
        G.mesh()
        p = CACHE / f"{gid}_sim{arg('--tag', '')}.npz"; z = dict(np.load(p)); lap = np.zeros(len(z['xw']), int); lap[z['grp']] = sides(G)
        z['xw'] = lift(z['xw'], z['fw'], lap); z['v'] = z['xw'][z['grp']]; np.savez_compressed(p, **z)
    if stage in ('sim', 'lift'):
        return
    if stage in ('all', 'detail'):
        parts, st, Z = build(G)
        assemble(G, parts, st)
        export(G, Z, B)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{gid}.blend'), compress=True, relative_remap=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(OUT / f'{gid}.blend'))
        Z = dict(np.load(CACHE / f'{gid}_sim.npz'))
    if stage != 'detail':
        pictures(G, B, Z)
    if not resource: return
    cg = Path('/sys/fs/cgroup' + Path('/proc/self/cgroup').read_text().strip().split('::')[-1])
    pk = [int((cg / x).read_text()) >> 20 for x in ('memory.peak', 'memory.swap.peak') if (cg / x).exists()]
    log('done; peak memory and swap of the whole job, MB:', pk)


if __name__ == '__main__':
    main()
