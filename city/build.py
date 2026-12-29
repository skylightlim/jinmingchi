"""blender -b -P city/build.py : Kuala Lumpur round Tasik Varsiti as one light mesh -> city/out/city.fbx. Outlines, places and heights from OpenStreetMap (ODbL: "© OpenStreetMap contributors" in the credits), ground heights from SRTM; Menara TM and its two annexes shaped after the photos of the lake.
Axes as in the game (x west along the race, z north, metres; Blender y = -z). Farther than 1 km a tower comes nearer and gets smaller by the same factor, so that it looks the same from the lake and still stands inside the sky (radius 1.5 km).
UV sets: wall = metres along the wall, metres above the ground; what = kind, a number of its own; far = real distance in km, height of the top in metres
kinds: 0 offices, 1 flats, 2 floodlit steel (Petronas), 3 glass (Menara TM), 4 shines by itself (white), 5 dark, 6 red crown, 7 glass with bright edges (Merdeka 118, Exchange 106), 8 red lamp, 9 lit glass (heads of towers)"""
import bpy, json, math, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, '../lake')]; from plan import at, num
J = lambda n: json.load(open(os.path.join(H, 'osm', n)))['elements']; G = {int(k): v for k, v in json.load(open(os.path.join(H, 'osm/ground.json'))).items()}; C, LAKE = np.array([70., 0.]), 33.
V, F, U1, U2, U3, NAMES = [], [], [], [], [], {}
def area(p): q = np.roll(p, -1, 0); return .5 * float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))
def outline(g, k=1.): p = np.array([at(a['lat'], a['lon']) for a in g]); p = p[:-1] if np.allclose(p[0], p[-1]) else p; return p if area(p) > 0 else p[::-1]
def near(p, base):          # brings a far tower nearer
    c = p.mean(0); d = float(np.hypot(*(c - C))); s = 1. if d < 1000 else (1000 + 350 * (1 - math.exp(-(d - 1000) / 2500))) / d; return s, d
class T:
    """one tower: its rings are given in real metres"""
    def __init__(q, mid, ground=0., seed=0.): q.mid = np.asarray(mid, float); q.d = float(np.hypot(*(q.mid - C))); q.s = 1. if q.d < 1000 else (1000 + 350 * (1 - math.exp(-(q.d - 1000) / 2500))) / q.d; q.g, q.seed = min(max(ground - LAKE, 0), 34), seed
    def put(q, x, z, y): p = C + (np.array([x, z]) - C) * q.s; V.append((p[0], -p[1], (y + q.g) * q.s)); return len(V) - 1
    def face(q, pts, uv, kind, top): F.append([q.put(*p) for p in pts]); U1.append(uv); U2.append([(kind + .5, q.seed)] * len(pts)); U3.append([(q.d / 1000, top)] * len(pts))
    def wall(q, a, b, y0, y1, kind, top=None):          # between two rings with the same number of points
        n = len(a); u = 0.
        for i in range(n):
            j = (i + 1) % n; w = float(np.hypot(*(a[j] - a[i])))
            if w < .05: continue
            q.face([(*a[i], y0), (*a[j], y0), (*b[j], y1), (*b[i], y1)], [(u, y0), (u + w, y0), (u + w, y1), (u, y1)], kind, top or y1); u += w
    def cap(q, a, y, kind=5): q.face([(*p, y) for p in a], [(0, 0)] * len(a), kind, y)
    def block(q, a, y0, y1, kind, k=1., top=None): c = a.mean(0); b = c + (a - c) * k; q.wall(a, b, y0, y1, kind, top); q.cap(b, y1); return b
    def lamp(q, x, z, y, r=1.2): a = ring((x, z), r, 6); q.wall(a, a, y, y + 2 * r, 8); q.cap(a, y + 2 * r, 8)
def ring(c, r, n, r2=None, turn=0.): a = np.arange(n) * 2 * math.pi / n; p = np.stack([np.cos(a) * r, np.sin(a) * (r2 or r)], -1); co, si = math.cos(turn), math.sin(turn); p = p @ np.array([[co, si], [-si, co]]); return np.asarray(c) + p
def cut(p, n, c, keep=1):          # the part of an outline on one side of a line
    o = []; s = (p @ n - c) * keep
    for i in range(len(p)):
        j = (i + 1) % len(p)
        if s[i] >= 0: o.append(p[i])
        if s[i] * s[j] < 0: o.append(p[i] + (p[j] - p[i]) * s[i] / (s[i] - s[j]))
    return np.array(o)
E = {}
for f in ('tall.json', 'mid.json', 'near.json', 'far.json'):
    for e in J(f):
        if e.get('geometry'): E[e['id']] = e
used = set(); rnd = lambda i: (i * 2654435761 % 2 ** 32) / 2 ** 32
# Menara TM: seen from the lake a tall slab on the left with a lit head, a lower one on the right that leans, with a round cap
e = E[154443873]; p = outline(e['geometry']); m = p.mean(0); t = T(m, 46.5, .37); w = (m - C) / np.hypot(*(m - C)); right = np.array([w[1], -w[0]])          # right: to the right for somebody at the lake
right = right if (outline(E[594896262]['geometry']).mean(0) - m) @ right > 0 else -right; r = float(m @ right)
a, b = cut(p, right, r - 2, -1), cut(p, right, r + 3); ca, cb = a.mean(0), b.mean(0)
s = lambda q, c, k, move=0.: c + (q - c) @ np.eye(2) * k + right * move
t.wall(a, s(a, ca, .80, 1.5), 0, 252, 3, 310); a2 = s(a, ca, .80, 1.5); a3 = s(a, ca, .62, 3.); t.wall(a2, a3, 252, 292, 9, 310); t.cap(a3, 292); a4 = cut(a3, right, float(a3.mean(0) @ right) - 3, -1); t.block(a4, 292, 306, 5, .8); t.lamp(*a4.mean(0), 306)
b2 = s(b, cb, .66, 5.); t.wall(b, b2, 0, 205, 3, 310); t.cap(b2, 205); c2 = b2.mean(0) + right * 4
for (r0, y0), (r1, y1), k in (((9, 203), (23, 211), 5), ((23, 211), (25, 214), 4), ((25, 214), (16, 219), 5)): t.wall(ring(c2, r0, 28), ring(c2, r1, 28), y0, y1, k)
t.cap(ring(c2, 16, 28), 219); n = (cut(a, right, float(ca @ right), 1).mean(0) + b.mean(0)) / 2
for y in range(24, 200, 22): t.block(ring(n, 9, 10), y, y + 3, 9, 1.)          # the gardens in the gap between the two
used.add(154443873); NAMES['Menara TM'] = t.d
for i, h in ((594896265, 71), (594896262, 105)):          # its two annexes: eight sides, a red crown
    p = outline(E[i]['geometry']); t = T(p.mean(0), 46.5, rnd(i)); q = t.block(p, 0, h - 12, 0, 1.); c = p.mean(0); q = c + (p - c) * .55; t.wall(q, q, h - 12, h - 7, 5); t.wall(q, c + (q - c) * 1.35, h - 7, h, 6); t.cap(c + (q - c) * 1.35, h, 6); t.lamp(*c, h, .8); used.add(i)
# Petronas Twin Towers: the map has every ring of them with its height; the bridge between them at 170 m
parts = [e for e in E.values() if 'building:part' in e['tags'] and num(e['tags'].get('height', 0)) > 150 and e['geometry'][0]['lon'] > 101.70]; mid = np.mean([outline(e['geometry']).mean(0) for e in parts], 0); t = T(mid, 45, .5); below = {}
for e in sorted(parts, key=lambda e: num(e['tags']['height'])):
    p = outline(e['geometry']); h = num(e['tags']['height'])
    if len(p) > 40: p = p[::2]
    t.block(p, num(e['tags'].get('min_height', 0)), h, 2, 1., 452)
    if h > 445: t.lamp(*p.mean(0), h, 2.)
used.add(279944536); NAMES['Petronas'] = t.d
# Merdeka 118: a cut crystal, narrower upwards, then the spire
p = outline(E[645604854]['geometry']); t = T(p.mean(0), 48, .2); q = t.block(p, 0, 340, 7, .86, 679); q = t.block(q, 340, 500, 7, .80, 679); c = q.mean(0) + (p[0] - p.mean(0)) * .25; t.wall(ring(c, 9, 6), ring(c, 1.2, 6), 500, 679, 4, 679); t.lamp(*c, 679, 2.); used.add(645604854); NAMES['Merdeka 118'] = t.d
# Exchange 106: a plain shaft, its head of glass shines
p = outline(E[503451214]['geometry']); t = T(p.mean(0), 42, .8); q = t.block(p, 0, 395, 7, .97, 454); t.wall(q, q.mean(0) + (q - q.mean(0)) * .92, 395, 448, 9, 454); t.cap(q.mean(0) + (q - q.mean(0)) * .92, 448, 4); used.add(503451214); NAMES['Exchange 106'] = t.d
# KL Tower: shaft, the wide head, the mast
c = at(3.15283, 101.70379); t = T(c, 90, .6); t.g = 60
for (r0, y0), (r1, y1), k in (((9, 0), (6.5, 255), 2), ((6.5, 255), (22, 282), 4), ((22, 282), (24, 296), 4), ((24, 296), (12, 312), 5), ((12, 312), (6, 335), 4), ((2.6, 335), (1., 421), 4)): t.wall(ring(c, r0, 20), ring(c, r1, 20), y0, y1, k, 421)
t.lamp(*c, 421, 1.6); NAMES['KL Tower'] = t.d
rest = 0
for i, e in E.items():
    g = e['tags']; h = num(g.get('height', 0)) or num(g.get('building:levels', 0)) * 3.5
    if i in used or 'building' not in g or 'building:part' in g or h < 14: continue
    p = outline(e['geometry']); c = p.mean(0); d = float(np.hypot(*(c - C)))
    if len(p) < 3 or d < 260 or math.degrees(math.atan2(h, d)) < (1.0 if d > 1500 else .8) or abs(area(p)) < 60: continue
    if math.hypot(*(c - mid)) < 90: continue
    z = rnd(i); flat = g['building'] in ('apartments', 'residential', 'dormitory') or (g['building'] == 'yes' and z < .5); t = T(c, G.get(i, 45), z); foot = min(h * .16, 22) if h > 80 and z > .35 else 0; q = p
    if foot: t.block(p, 0, foot, 0, 1., h); q = c + (p - c) * .86
    t.block(q, foot, h - 5, int(flat), 1., h); u = c + (q - c) * .55; t.block(u, h - 5, h, 9 if z > .72 and h > 70 and not flat else 5, 1.)
    if h > 100: t.lamp(*c, h, 1.1)
    rest += 1
me = bpy.data.meshes.new('city'); me.from_pydata(V, [], F); me.update()
for n, u in (('wall', U1), ('what', U2), ('far', U3)): me.uv_layers.new(name=n).data.foreach_set('uv', np.array([v for f in u for v in f], 'f').ravel())
o = bpy.data.objects.new('city', me); bpy.context.collection.objects.link(o); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; me.materials.append(bpy.data.materials.new('city'))
bpy.ops.export_scene.fbx(filepath=os.path.join(H, 'out/city.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False)
print('CITY', len(F), 'faces', rest, 'other towers', {k: round(v) for k, v in NAMES.items()}, 'from the middle', round(max(math.hypot(v[0] - 100, v[1], v[2]) for v in V)), 'm at most')
