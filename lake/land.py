# land.py (blender -b -P lake/land.py): the ground round the lake at true size, as one mesh with a point every 0.5 m, and the places of stones and grass. Bank heights: measured from the Street View spheres (27 Dec: eye 4.0 to 4.6 m above the water on the east and south-east banks, so the ground there is 2 to 2.5 m up, slope about 1:3).
# out/land.fbx: Unreal X = x, Y = z, Z = up, cm. UV0 = plan in metres, UV1 = (along the shore, distance from the water) in metres. Vertex colour: R road, G paved path, B stones and gravel, A bare and shaded ground. out/stones.bin, out/grass.bin: float32 x, y, z (cm, Unreal axes), turn, size, tilt x, tilt y, kind. out/land.png: a look from above with shadows.
import bpy, json, math, os, sys, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from course import *; from mathutils.kdtree import KDTree
OUT = os.environ.get('LAND_OUT') or os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True); R = np.random.default_rng(7); T0 = time.time(); STEP, BOX = .5, (-76, 272, -100, 88)
def smooth(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def ring(v, sigma, ds): f = np.fft.fftfreq(len(v), ds); return np.fft.ifft(np.fft.fft(v, axis=0) * np.exp(-2 * (math.pi * sigma * f) ** 2).reshape(-1, *[1] * (v.ndim - 1)), axis=0).real          # smooth round the closed shore
def even(p, ds): q = np.vstack([p, p[:1]]); s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))]); t = np.linspace(0, s[-1], int(s[-1] / ds) + 1)[:-1]; return np.stack([np.interp(t, s, q[:, i]) for i in (0, 1)], -1), s[-1]
def noise(x, z, waves, seed):          # soft hills and hollows, about -1 to 1
    r = np.random.default_rng(seed); o = 0
    for lam in waves:
        for _ in range(4): a = r.uniform(0, 2 * math.pi); o = o + np.sin((x * math.cos(a) + z * math.sin(a)) * 2 * math.pi / lam / r.uniform(.8, 1.25) + r.uniform(0, 6.3))
    return o / math.sqrt(2 * len(waves) * 4) * .7
# the shore: the surveyed outline with round corners and small natural bays; what kind of bank stands where
E, L = even(P, .25); E = ring(E, 1.7, .25); E, L = even(E, .25); n = len(E); x, z = E.T
quay = smooth(x, -48, -44) * (1 - smooth(x, -8, -4)) * (z > 12); stone = smooth(x, 160, 172) * (1 - quay); low = (z > 8) * (1 - quay) * (1 - stone); grass = (1 - quay) * (1 - stone) * (1 - low); gravel = np.maximum(smooth(x, -30, -22) * (1 - smooth(x, 40, 52)) * (z < -26), stone)
KIND = np.clip(ring(np.stack([grass, low, stone, quay, gravel], -1).astype(float), 2.5, .25), 0, 1); KIND[:, :4] /= KIND[:, :4].sum(1, keepdims=True)
def frame(e): t = np.roll(e, -1, 0) - np.roll(e, 1, 0); t /= np.hypot(*t.T)[:, None]; return t, np.stack([t[:, 1], -t[:, 0]], -1)
area = np.sum(x * np.roll(z, -1) - np.roll(x, -1) * z) / 2; t_, n_ = frame(E); n_ *= 1 if area > 0 else -1          # points away from the water
u = np.arange(n) / n * 2 * math.pi; wob = sum(R.normal() * np.sin(u * max(3, round(L / lam)) + R.uniform(0, 6.3)) for lam in (18, 14, 11, 9, 7, 5.5, 4.4, 3.5, 2.8)) / 3
E = E + n_ * (wob * (.30 * (KIND[:, 0] + KIND[:, 1]) + .12 * KIND[:, 2]))[:, None]; t_, n_ = frame(E); n_ *= 1 if area > 0 else -1
tree = KDTree(n); [tree.insert((a, b, 0), i) for i, (a, b) in enumerate(E)]; tree.balance()
def near(x, z):          # nearest shore point and the distance from the water's edge, negative in the water
    i = np.fromiter((tree.find((a, b, 0))[1] for a, b in zip(x.tolist(), z.tolist())), int, len(x)); v = np.stack([x, z], -1) - E[i]; out = (v * n_[i]).sum(1); far = np.hypot(*v.T); return i, np.where(far < .7, out, np.sign(out) * far)
def to_line(x, z, line):          # distance to a line of points, and which side
    d, side = np.full(len(x), 1e9), np.zeros(len(x))
    for a, b in zip(line[:-1], line[1:]):
        e = b - a; l = e @ e
        if l < 1e-9: continue
        t = np.clip(((x - a[0]) * e[0] + (z - a[1]) * e[1]) / l, 0, 1); q = np.hypot(x - a[0] - t * e[0], z - a[1] - t * e[1]); c = q < d; d = np.where(c, q, d); side = np.where(c, np.sign((x - a[0]) * e[1] - (z - a[1]) * e[0]), side)
    return d, side
WAYS = [game(w['pts']) for w in J['ways'] if w['tags'].get('highway') in ('footway', 'path', 'steps', 'pedestrian')]; WAYS = [w for w in WAYS if ((w[:, 0] > BOX[0]) & (w[:, 0] < BOX[1]) & (w[:, 1] > BOX[2]) & (w[:, 1] < BOX[3])).any()]
LONG = np.vstack([[-62, ROAD[0, 1] + 2], [-40, ROAD[0, 1] - 1], ROAD, [185, ROAD[-1, 1] - 3], [215, ROAD[-1, 1] - 7], [280, ROAD[-1, 1] - 12]]); TOP = 2.25          # the road runs on beyond both ends of the plan
BX = np.arange(-70., 290., 1.); BZ = np.interp(BX, LONG[:, 0], LONG[:, 1]); BZ = np.array([BZ[max(0, i - 9):i + 10].min() for i in range(len(BZ))]); K_ = np.exp(-.5 * (np.arange(-20, 21) / 8.) ** 2); BZ = np.convolve(np.pad(BZ, 20, 'edge'), K_ / K_.sum(), 'valid')          # a calmer line that never comes nearer to the water than the road: the shops stand along it
PADS = (2.3, 1.9, 1.9, 1.9); AWAY = to_line(np.array([70.]), np.array([-95.]), LONG)[1][0]
def shop_row(names, x, gap=.5, back=11., W_=dict(Shop00=12.9, Shop03=10.1, Shop05=9.7, Shop08=10.8, Shop11=13.4, Shop14=12.4)):          # wall by wall along the calmer line, each on its own width
    n = np.stack([-np.gradient(BZ, BX), np.ones(len(BX))], -1); n /= np.linalg.norm(n, axis=1)[:, None]; L = np.stack([BX, BZ], -1) - n * back; p = np.array([np.interp(x, L[:, 0], L[:, k]) for k in (0, 1)]); r = []
    for nm in names: m = L[L[:, 0] > p[0]]; q = m[np.argmax(np.linalg.norm(m - p, axis=1) >= W_[nm] + gap)]; e = q - p; q = p + e / np.linalg.norm(e) * (W_[nm] + gap); c = (p + q) / 2; r.append((nm, c[0], c[1], math.degrees(math.atan2(e[1], e[0])))); p = q
    return r
SHOPS = shop_row(['Shop00', 'Shop05', 'Shop08', 'Shop03', 'Shop11', 'Shop14', 'Shop08', 'Shop00', 'Shop05', 'Shop11', 'Shop03', 'Shop14', 'Shop00', 'Shop08', 'Shop05'], -18.); STALL0, STALL, STALLS = -14, 8.2, 21
def off(x, back): z = lambda q: float(np.interp(q, LONG[:, 0], LONG[:, 1])); a = math.atan2(z(x + 2) - z(x - 2), 4.); return x + back * math.sin(a), z(x) - back * math.cos(a)          # a place beside the road
# where feet have worn the grass away (the owner, 28 Dec): from the road to every stall, wide; through the gap between two stalls to every shop's door, narrow
TROD = [(np.array([off(STALL0 + i * STALL, b) for b in (1.5, 4.6)]), 1.35) for i in range(STALLS)]
for _, cx, cz, deg in SHOPS: g = STALL0 + STALL * (round((cx - STALL0) / STALL - .5) + .5); a = math.radians(deg); TROD.append((np.array([off(g, 1.5), off(g, 5.6), (cx - 3.2 * math.sin(a), cz + 3.2 * math.cos(a))]), .62))
def ground(x, z):
    i, d = near(x, z); K = KIND[i]; h = 0
    for k, (H, W, lip) in enumerate(((2.2, 7.5, .16), (.95, 4., .14), (2.1, 2.5, .30), (.60, 1.0, .30))): up = lip * smooth(d, -.05, .22) + (H - lip) * (1 - (1 - np.clip(d / W, 0, 1)) ** 1.7); h = h + K[:, k] * np.where(d > 0, up, np.maximum(-1.4, d * .6))
    q, side = to_line(x, z, LONG); q = q * side; land = d > 0; south = smooth(-z, 8, 24); back = q * AWAY          # back: distance from the middle of the road, away from the water positive
    path = np.zeros(len(x)); [np.maximum(path, 1 - smooth(to_line(x, z, w)[0], .75, 1.05), out=path) for w in WAYS]; path *= land * smooth(d, .6, 1.4) * (1 - south * smooth(back, -7, -5))
    rough = .07 * noise(x, z, (7, 12, 19), 3) + .02 * noise(x, z, (2.2, 3.4), 4); h = h + land * (rough * smooth(d, .3, 3) + .012 * np.clip(d - 6, 0, 40) + smooth(d, 26, 95) * 5 * south + smooth(d, 14, 60) * 1.6 * (1 - south))
    flat = south * smooth(back, -8.5, -5) * (1 - smooth(back, 26, 38)); road = south * (1 - smooth(np.abs(back) + .25 * noise(x, z, (2.5, 5), 9), 2.5, 3.0)); h = h * (1 - flat) + flat * (TOP + .012 * noise(x, z, (3, 6), 5) - road * (.05 + .03 * np.exp(-((np.abs(back) - .8) / .22) ** 2))); h = h * (1 - path) + path * (h + .02)
    for (px, pz, _), top in zip(PAVILIONS, PADS): e = np.hypot(x - px, z - pz); w = (1 - smooth(e, 4.6, 8.5)) * land; h = h * (1 - w) + w * top; path = np.maximum(path, .75 * (1 - smooth(e + .5 * noise(x, z, (1.5, 3), 8), 3.6, 4.4)) * land)          # level ground for the pavilions, trodden round them
    worn, ragged = np.zeros(len(x)), .45 * noise(x, z, (1.6, 3.1), 31); [np.maximum(worn, 1 - smooth(to_line(x, z, l)[0] + ragged * w, w * .55, w * 1.6), out=worn) for l, w in TROD]; worn *= flat; h = h - .015 * worn
    stones = np.clip(K[:, 4] * (1 - smooth(d, .7 + 2.0 * K[:, 2], 1.3 + 2.4 * K[:, 2])) + (1 - smooth(d, .05, .22)) * .8, 0, 1); bare = land * np.clip((.25 + .9 * noise(x, z, (3, 6, 11), 11)) * np.clip(flat * .9 + (1 - smooth(np.abs(back), 3, 5.5)) * south * .6 + smooth(d, 24, 45) * .9, 0, 1), 0, 1); bare = np.maximum(bare, .8 * worn); road = np.maximum(road, .82 * smooth(worn, .25, 1)); return h, d, i * .25, np.stack([road, path, stones, bare], -1), K, flat
if __name__ == '__main__':
    X, Z = np.arange(BOX[0], BOX[1] + .1, STEP), np.arange(BOX[2], BOX[3] + .1, STEP); gx, gz = (g.ravel() for g in np.meshgrid(X, Z)); h, d, s, col, K, flat = ground(gx, gz); w, m = len(X), len(Z)
    def blur(v, metres): f = [np.fft.fftfreq(2 * k, STEP) for k in (m, w)]; g = np.pad(v.reshape(m, w), ((0, m), (0, w)), 'symmetric'); return np.fft.ifft2(np.fft.fft2(g) * np.exp(-2 * (math.pi * metres) ** 2 * (f[0][:, None] ** 2 + f[1][None] ** 2))).real[:m, :w].ravel()
    on = (d > 0).astype(float); wide = smooth(d, 6, 16) * (1 - flat); h = h * (1 - wide) + wide * blur(h * on, 6.) / np.maximum(blur(on, 6.), 1e-3)          # away from the water no steps where one kind of bank meets the next
    def at(x, z):          # everything the grid knows, between its points
        a, b = np.clip((x - BOX[0]) / STEP, 0, w - 1.001), np.clip((z - BOX[2]) / STEP, 0, m - 1.001); i, j = a.astype(int), b.astype(int); a, b = a - i, b - j; k = j * w + i
        def of(v): e = (slice(None),) + (None,) * (v.ndim - 1); return v[k] * ((1 - a) * (1 - b))[e] + v[k + 1] * (a * (1 - b))[e] + v[k + w] * ((1 - a) * b)[e] + v[k + w + 1] * (a * b)[e]
        return of(h), of(d), None, of(col), of(K), of(flat)
    print(f'ground {time.time() - T0:.1f} s', w, m)
    a = (np.arange(m - 1)[:, None] * w + np.arange(w - 1)[None]).ravel(); F = np.stack([a, a + w, a + w + 1, a + 1], -1); F = F[(d[F] > -3.2).any(1)]; used = np.unique(F); new = np.full(len(h), -1); new[used] = np.arange(len(used)); F = new[F]; V = np.stack([gx, -gz, h], -1)[used]
    print('up or down:', np.sign(np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]])[2])); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; me = bpy.data.meshes.new('land'); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype('f').ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel().astype('i')); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 4, dtype='i')); me.update(calc_edges=True)
    q = used[F.ravel()]; [me.uv_layers.new(name=nm).data.foreach_set('uv', np.stack(uv, -1)[q].astype('f').ravel()) for nm, uv in (('plan', (gx, gz)), ('shore', (s, d)))]; c = me.color_attributes.new('what', 'BYTE_COLOR', 'CORNER'); c.data.foreach_set('color', np.clip(col[q], 0, 1).astype('f').ravel()); me.shade_smooth(); me.materials.append(bpy.data.materials.new('land')); print('valid', not me.validate())
    o = bpy.data.objects.new('land', me); bpy.context.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'land.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); print(f'mesh {time.time() - T0:.1f} s', len(V), 'points', len(F), 'squares')
    FS = 8.; fx, fz = np.arange(-560, 761, FS), np.arange(-500, 481, FS)
    def outside(x, z): return np.hypot(np.maximum(np.maximum(BOX[0] + 1 - x, x - BOX[1] + 1), 0), np.maximum(np.maximum(BOX[2] + 1 - z, z - BOX[3] + 1), 0))
    def country(x, z): e = outside(x, z); return at(np.clip(x, *BOX[:2]), np.clip(z, *BOX[2:]))[0] + smooth(e, 0, 220) * (9 + 7 * noise(x, z, (90, 160, 260), 21)) - .5 * (e < 4)
    def height(x, z): x, z = np.array([x]), np.array([z]); return float((at(x, z)[0] if outside(x, z)[0] <= 0 else country(x, z))[0])
    ax, az = (g.ravel() for g in np.meshgrid(fx, fz)); fh = country(ax, az); fw = len(fx); a = (np.arange(len(fz) - 1)[:, None] * fw + np.arange(fw - 1)[None]).ravel(); FF = np.stack([a, a + fw, a + fw + 1, a + 1], -1); inner = (ax > BOX[0] + 6) & (ax < BOX[1] - 6) & (az > BOX[2] + 6) & (az < BOX[3] - 6); FF = FF[~inner[FF].any(1)]
    me = bpy.data.meshes.new('country'); me.from_pydata(np.stack([ax, -az, fh], -1).tolist(), [], FF.tolist()); me.update(); q = FF.ravel(); [me.uv_layers.new(name=nm).data.foreach_set('uv', np.stack(uv, -1)[q].astype('f').ravel()) for nm, uv in (('plan', (ax, az)), ('shore', (ax, 0 * ax + 99)))]; me.color_attributes.new('what', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.tile([0, 0, 0, .55], (len(q), 1)).astype('f').ravel()); me.shade_smooth(); me.materials.append(bpy.data.materials['land']); o2 = bpy.data.objects.new('country', me); bpy.context.collection.objects.link(o2); bpy.ops.object.select_all(action='DESELECT'); o2.select_set(True); bpy.context.view_layer.objects.active = o2; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'country.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR')
    def put(name, x, z, size, kind, lift, lean):
        h, d, _, col, K, flat = at(x, z); e = .3; hx, hz = (at(x + e, z)[0] - h) / e, (at(x, z + e)[0] - h) / e; k = kind(d, col, K, flat, h); ok = k >= 0; a = np.stack([x * 100, z * 100, (h + lift(size)) * 100, R.uniform(0, 360, len(x)), size, hx * lean, hz * lean, k], -1)[ok].astype('<f4'); a.tofile(os.path.join(OUT, name + '.bin')); print(name, len(a), f'{time.time() - T0:.1f} s')
    # stones at the water: dense in the bay and at the narrow end, a few elsewhere
    c = 9000; i = R.integers(0, n, c); out = R.uniform(-.35, 1, c) ** 1 * (1 + 1.9 * KIND[i, 2] * R.uniform(0, 1, c)); keep = R.uniform(0, 1, c) < KIND[i, 4] * .95 + .07; i, out = i[keep], np.where(KIND[i, 4] > .3, out, np.minimum(out, .12))[keep]; p = E[i] + n_[i] * out[:, None]; put('stones', p[:, 0], p[:, 1], R.lognormal(-1.75, .45, len(p)).clip(.06, .5), lambda d, col, K, flat, h: np.where((K[:, 3] > .3) | (col[:, 0] > .1), -1, R.integers(0, 6, len(d))), lambda s: -.25 * s, .6)
    # grass: thick on the slopes near the race, thinner on the flat ground where people walk, none on road, path and stones
    c = 620000; p = np.stack([R.uniform(-70, 240, c), R.uniform(-95, 60, c)], -1); far = np.hypot(np.maximum(np.maximum(-p[:, 0], p[:, 0] - 150), 0), p[:, 1]); p = p[R.uniform(0, 1, c) < 1 - .75 * smooth(far, 35, 95)]
    def tuft(d, col, K, flat, h): r = R.uniform(0, 1, len(d)); return np.where((d > .08) & (r < (1 - col[:, 0]) * (1 - col[:, 1]) * (1 - .85 * col[:, 2]) * (1 - .75 * flat) * (1 - .8 * col[:, 3] * (d > 9)) * (d < 30)), R.integers(0, 5, len(d)), -1)
    put('grass', p[:, 0], p[:, 1], R.uniform(.7, 1.25, len(p)), tuft, lambda s: -.01, 1.)
    # trees, from the spheres: coconut palms along the top of the south and east bank, wide shade trees behind the shops and behind the path on the camera's side, a wood behind everything; kinds 0-2 palm, 3 big shade tree, 4 small tree, 5-11 bush, 12-15 fern, 16-18 bamboo
    T = []; add = lambda x, z, size, kind, h=None: T.append((x, z, size, kind)); jit = lambda a: R.uniform(-a, a); idx = np.arange(0, n, int(9 / .25)); pal = lambda: int(R.choice([0, 0, 1, 2]))
    for i in idx:
        e, o, (gr, lo, st, qu, gv) = E[i], n_[i], KIND[i]
        if gr > .6 and R.uniform() < .8: p = e + o * R.uniform(3.2, 7.0) + t_[i] * jit(3); add(*p, R.uniform(.85, 1.15), pal())
        if gr > .6 and R.uniform() < .45: p = e + o * R.uniform(.9, 1.8) + t_[i] * jit(4); add(*p, R.uniform(.45, .75), 5 + R.integers(0, 4))
        if lo > .6: p = e + o * R.uniform(9, 11) + t_[i] * jit(2); R.uniform() < .55 and add(*p, R.uniform(.62, .85), 3); p = e + o * R.uniform(6, 9) + t_[i] * jit(4); R.uniform() < .5 and add(*p, R.uniform(.8, 1.2), 4 if R.uniform() < .6 else pal())
        if st > .5:
            for _ in range(3): p = e + o * R.uniform(1.5, 5) + t_[i] * jit(4.5); add(*p, R.uniform(.8, 1.5), 12 + R.integers(0, 4))
            p = e + o * R.uniform(5, 9) + t_[i] * jit(3); add(*p, R.uniform(.9, 1.4), 4 if R.uniform() < .6 else 5 + R.integers(0, 3))
    for x in np.arange(-58, 235, 15.): zr = np.interp(x, BX, BZ); add(x + jit(4), zr - R.uniform(27, 34), R.uniform(.7, 1.), 3); add(x + jit(6), zr - R.uniform(22.5, 26), R.uniform(1., 1.5), 4)
    for x, z, k in ((262, 27, 18), (263.5, 38, 16), (258, 48, 18), (272, 45, 17), (236, 50, 16), (231, 56, 18), (228, 1.5, 17), (213, -7, 16), (196, -9.5, 17), (183, -26, 18), (221, 47, 17)): add(x + jit(1), z + jit(1), R.uniform(.85, 1.1), k)          # bamboo: at the west end and beside the jetty
    T = np.array(T, float); far_ = np.stack([R.uniform(-260, 460, 5200), R.uniform(-290, 270, 5200)], -1); i, d_ = near(far_[:, 0], far_[:, 1]); zr = np.interp(far_[:, 0], BX, BZ); far_ = far_[(d_ > 26) & (d_ < 185) & ((far_[:, 1] > 0) | (far_[:, 1] < zr - 34)) & ((far_[:, 0] > -50) | (far_[:, 1] > zr + 12) | (far_[:, 1] < zr - 12))]; keep = []
    for p in far_:          # not closer than their crowns
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 81 for q in keep): keep.append(p)
    keep = np.array(keep); k = np.where(R.uniform(0, 1, len(keep)) < .62, 3, np.where(R.uniform(0, 1, len(keep)) < .7, 4, 1)); W = np.column_stack([keep, np.where(k == 3, R.uniform(.55, .95, len(k)), np.where(k == 4, R.uniform(1.6, 2.6, len(k)), R.uniform(.9, 1.3, len(k)))), k]); T = np.vstack([T, W])
    # under the crowns, with a random series of its own (28 Dec: without it the far bank looked like an orchard; on the spheres it is a closed dark wall): shrubs and young trees along the camera's side, shrubs between the first trees of the wood, crowns of more different sizes
    R2 = np.random.default_rng(11); tall = T[:, 3] == 3; T[tall, 2] *= R2.uniform(.8, 1.3, tall.sum()); U = []
    for i in np.arange(0, n, int(3 / .25)):
        if KIND[i, 1] > .6: p = E[i] + n_[i] * R2.uniform(5.5, 13) + t_[i] * R2.uniform(-1.5, 1.5); U.append((*p, R2.uniform(1.0, 1.9), 5 + R2.integers(0, 4)) if R2.uniform() < .8 else (*p, R2.uniform(.8, 1.5), 4))
    for wx, wz, wd in zip(W[:, 0], W[:, 1], near(W[:, 0], W[:, 1])[1]):
        if wd < 75: wa = R2.uniform(0, 6.28, 2); wr = R2.uniform(2.5, 5, 2); U += [(wx + wr[q] * math.cos(wa[q]), wz + wr[q] * math.sin(wa[q]), R2.uniform(1.1, 2.0), 5 + R2.integers(0, 4)) for q in (0, 1)]
    T = np.vstack([T, U])
    ok = [True] * len(T); h_ = [height(a, b) for a, b in T[:, :2]]; col_ = at(np.clip(T[:, 0], *BOX[:2]), np.clip(T[:, 1], *BOX[2:]))[3]; ok = (col_[:, 0] < .05) & (col_[:, 1] < .05) & np.all([np.hypot(T[:, 0] - a, T[:, 1] - b) > np.where((T[:, 3] >= 3) & (T[:, 3] < 5), 8, np.where(T[:, 3] > 15, 5.5, 5)) for a, b, _ in PAVILIONS + [JETTY]], 0) & ~((np.abs(T[:, 0] - BRIDGE[0]) < 8) & (np.abs(T[:, 1] - BRIDGE[1]) < 24)); np.stack([T[:, 0] * 100, T[:, 1] * 100, np.array(h_) * 100 - 6, R.uniform(0, 360, len(T)), T[:, 2], 0 * T[:, 0], 0 * T[:, 0], T[:, 3]], -1)[ok].astype('<f4').tofile(os.path.join(OUT, 'trees.bin')); print('trees', {int(a): int(b) for a, b in zip(*np.unique(T[ok, 3], return_counts=True))}, f'{time.time() - T0:.1f} s')
    # what people built: pavilions and jetty at their real places, stalls and shops of the old game along the road, open towards the lake
    put_ = []; road_z = lambda x: float(np.interp(x, LONG[:, 0], LONG[:, 1])); along = lambda x: (road_z(x), math.degrees(math.atan2(road_z(x + 2) - road_z(x - 2), 4.)))
    for (px, pz, t), top in zip(PAVILIONS, PADS): put_.append(('pavilion', px, pz, top + .02, t))
    put_.append(('bridge', BRIDGE[0], BRIDGE[1], 0., BRIDGE[2])); print('ground at the bridge ends', [round(float(height(BRIDGE[0], BRIDGE[1] + q)), 2) for q in (-14.5, -13.5, -12.5, -11, 11, 12.5, 13.5, 14.5)]); put_.append(('jetty', JETTY[0], JETTY[1], 0., JETTY[2]))
    def row(names, x0, step, back):
        for i, nm in enumerate(names): x = x0 + i * step; z, t = along(x); a = math.radians(t); px, pz = x + back * math.sin(a), z - back * math.cos(a); put_.append((nm, px, pz, height(px, pz), t))
    row(['StallHaw', 'StallBun', 'StallFruit', 'StallCloth', 'StallSkewer', 'StallBing', 'StallDrink', 'StallPots', 'StallSugar', 'StallMixed', 'StallWonton', 'StallCloth', 'StallBun', 'StallHaw', 'StallPots', 'StallFruit', 'StallDrink', 'StallMixed', 'StallSkewer', 'StallBing', 'StallSugar'], -14, 8.2, 4.9)
    put_ += [(nm, cx, cz, height(cx, cz) - .9, deg) for nm, cx, cz, deg in SHOPS]          # their floor lies .9 m above their origin
    for x in np.arange(-12, 150, 13.5): px, pz = x, road_z(x) + 3.0; put_.append(('lantern', px, pz, height(px, pz), along(x)[1]))          # lantern posts on the lake side of the road, where the audience stands
    json.dump([dict(name=a, at=[round(float(q), 3) for q in (b, c, d)], turn=round(float(e), 2)) for a, b, c, d, e in put_], open(os.path.join(OUT, 'places.json'), 'w')); print('places', len(put_), [(p[0], round(float(p[3]), 2)) for p in put_[:8]])
    # a look from above: light from the west, colours by kind
    g = lambda v: v.reshape(m, w); dy, dx = np.gradient(g(h), STEP); lit = np.clip(.62 + .55 * (-dx * .7 + dy * .5), .15, 1.3)[..., None]; C = np.where(g(d)[..., None] < 0, [.20, .36, .36], [.42, .56, .24]); [C.__setitem__(..., C * (1 - g(col[:, i])[..., None]) + np.array(k) * g(col[:, i])[..., None]) for i, k in ((3, (.45, .40, .25)), (2, (.55, .52, .48)), (1, (.70, .62, .55)), (0, (.72, .58, .40)))]; lines = (np.abs((g(h) * 2) % 1 - .5) > .46) & (g(d) > 0); C = np.where(lines[..., None], C * .75, C) * np.where(g(d)[..., None] < 0, 1, lit)
    im = bpy.data.images.new('look', w, m); im.pixels.foreach_set(np.concatenate([np.clip(C[::-1], 0, 1), np.ones((m, w, 1))], -1).astype('f').ravel()); im.filepath_raw = os.path.join(OUT, 'land.png'); im.file_format = 'PNG'; im.save(); print(f'done {time.time() - T0:.1f} s')
