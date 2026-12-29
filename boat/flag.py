"""flag.py: the team flag at the stern -> boat/out/flag.fbx (flag_pole, flag_gilt, flag_cord: they stand still), flag_cloth.fbx with flag_cloth_pos.exr, _nor.png, .json (the silk: every point's place and normal in 96 frames, twice: breeze, racing), flag_*.png
First boat/flag_form.py (the wind) and boat/paint_flag.py. Run: blender -b --factory-startup -t 6 -P boat/flag.py -- [--shots racing,back,breeze,top] [--px 1000] [--samples 32]      axes as in hull.py; the cloth's front (texture's upper half) looks to port"""
import sys; from pathlib import Path
H_ = Path(__file__).resolve().parent; sys.path.insert(0, str(H_)); exec(compile((H_ / 'crutch.py').read_text().split('\nOAR, Q')[0].split('from paddle_form')[0].split('"""', 2)[2], 'crutch.py', 'exec'))
import json; from paddle_form import Tool; from shapes import revolve; from flag_form import LONG, HIGH, TOOTH, LO, HI, END, NS, NT, R as RAD, FRAMES, edge, fly, inside
OAR, F = Tool('oar'), S['flags']['team_flag']; PX, TOP, r0 = float(F['pole_x']), float(F['flag_top_y']), float(F['pole_radius']); WIDE = 4096
src = (H_ / 'crutch.py').read_text(); exec(compile(src[src.index('def rope(C'):src.index('def coil(')].replace('crutch_rope', 'flag_cord') + src[src.index('_material = material'):src.index('def build():')], 'crutch.py', 'exec')); _rope_mat = material
def material(name):
    if name != 'gold': return _rope_mat(name)
    m = bpy.data.materials.new('gold'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.70, .40, .10, 1); b.inputs['Metallic'].default_value = 1; b.inputs['Roughness'].default_value = .32; return m
at = lambda v: np.c_[PX + v[:, 0], v[:, 2], v[:, 1]]                          # solids turned round the pole: their z is the boat's height


def turned(name, prof, mat, seg=40, wear=.2):
    v, f, uv, _ = revolve(prof, seg, uvs=1 / 100. if mat == 'rail' else 1 / 12.); add(name, at(v), f, uv, mat, wear)
def pole():
    top = F['pole_top_y']; low = F['pole_bottom_y']; z = np.linspace(low, top, 160); rng = np.random.default_rng(2); r = r0 * (1 - .10 * np.clip((z - 200) / 125, 0, 1)) - .03 * np.sin(z / 19); prof = np.r_[[[0, low]], np.c_[r, z], [[0, top]]]; v, f, uv, _ = revolve(prof, 40, uvs=1 / 100.)
    hand = np.exp(-((v[:, 2] - 170) / 28) ** 2) * .5 + np.exp(-((v[:, 2] - 82) / 7) ** 2) * .5 + np.exp(-((v[:, 2] - TOP + HI + 3) / 3) ** 2) * .7; add('flag_pole', at(v), f, uv, 'rail', np.clip(.16 + hand, 0, 1), np.clip((96 - v[:, 2]) / 30, 0, .8))
    collar = lambda y, h, d=.55: turned('flag_gilt', [(r0 - .2, y - h), (r0 + d * .6, y - h), (r0 + d, y - h + .3), (r0 + d, y - .55), (r0 + d + .35, y - .35), (r0 + d + .35, y + .35), (r0 + d, y + .55), (r0 + d, y + h - .3), (r0 + d * .6, y + h), (r0 - .2, y + h)], 'gold')
    [collar(*c) for c in ((79.5, 3.2, .9), (140, 1.8), (200, 1.8), (240, 1.4))]
    for y in (TOP - LO + .2, TOP - HI + 1.3, TOP - (LO + HI) / 2):                       # cords that hold the sleeve: three turns, a knot, two ends
        a = np.linspace(0, 6 * np.pi, 121); rr = r0 + .62; rope(np.stack([PX + rr * np.cos(a), y + a / (2 * np.pi) * .60 - .9 + .05 * np.sin(a * 3), rr * np.sin(a)], 1), .28)
        k = np.linspace(0, 1, 15); knot = np.array([PX + rr + .35, y, 0]); th = np.linspace(0, 2 * np.pi, 25)[:-1]; rope(knot + np.stack([.25 * np.sin(2 * th), .62 * np.cos(th), .62 * np.sin(th)], 1), .27, closed=True)
        for s, l in ((1, 8.5), (-1, 7.)): rope(knot + np.stack([.35 + .9 * np.sin(k * 2.2), -l * k - .4 * k, s * (.3 + 1.5 * k ** .7) + .25 * np.sin(k * 7)], 1), .21)


def pearl():
    """a flaming pearl on a lotus, gilded"""
    y = F['pole_top_y']; turned('flag_gilt', [(0, y - 3), (3.4, y - 3), (3.9, y - 2.6), (3.9, y - 1.8), (3.1, y - 1.3), (2.7, y - .5), (3.3, y + .3), (4.6, y + 1.1), (4.9, y + 1.7), (4.2, y + 2.2), (2.4, y + 2.4), (0, y + 2.4)], 'gold')
    for row, n, r, h, w, t0 in ((0, 9, 4.5, 4.4, 2.0, 0.), (1, 9, 3.7, 4.9, 1.7, .5)):               # two rows of petals
        for i in range(n):
            a = (i + t0) / n * 2 * np.pi; u, q = np.meshgrid(np.linspace(-1, 1, 11), np.linspace(0, 1, 13)); wid = w * np.sqrt(np.clip(1 - (np.abs(q - .42) / .58) ** 2.4, 0, 1)) * (.55 + .45 * np.minimum(q / .3, 1)); out = r - .9 + 1.5 * np.sin(q * 1.9) + .55 * q ** 4 - .45 * u ** 2; side = u * wid; P = np.stack([out * np.cos(a) - side * np.sin(a), out * np.sin(a) + side * np.cos(a), y + .2 + h * q + .1 * u ** 2], -1); n_ = np.array([np.cos(a), np.sin(a), 0]); B = P - n_ * .28 * (1 - .6 * q[..., None]); L = np.concatenate([P, B[:, ::-1]], 1); L = np.concatenate([L, L[:, :1]], 1); uv = np.stack(np.broadcast_arrays(np.arange(L.shape[1])[None] / 22, q[:, :1] * h / 12), -1); add('flag_gilt', at(L.reshape(-1, 3)), grid(L), uv.reshape(-1, 2), 'gold', .2)
    c = y + 7.6; t = np.linspace(0, np.pi, 25); turned('flag_gilt', np.c_[3.5 * np.sin(t), c - 3.5 * np.cos(t)], 'gold', 48)
    for i in range(4):                                                                      # four flames that rise round it and close above
        a0 = i * np.pi / 2 + .5; k = np.linspace(0, 1, 34); ang = a0 + .5 * np.sin(k * 5.2) * (1 - .4 * k); rr = 3.9 * np.sin(np.clip(.55 + k * 2.75, 0, np.pi)) ** .8 + .45; yy = c - 3.1 * np.cos(np.clip(.55 + k * 2.6, 0, np.pi)) + 6.2 * k ** 2.6; C = np.stack([rr * np.cos(ang), rr * np.sin(ang), yy], 1); wd = np.maximum(1.25 * np.sin(np.clip(k * 1.05 + .10, 0, 1) * np.pi) ** .8 * (1 - .45 * k), .05); v, f, uv, _ = sweep(C, np.c_[wd * .30, wd], k=12, up=(np.cos(a0), np.sin(a0), .01)); add('flag_gilt', at(v), f, uv, 'gold', .3)
        for k0, l, s in ((.42, 3.2, 1), (.62, 2.7, -1)):                                      # each with two smaller tongues
            j = int(k0 * 33); d = np.linspace(0, 1, 14); o = C[j]; tan = np.array([-np.sin(ang[j]), np.cos(ang[j]), 0]); E_ = o + tan * s * (l * .75 * d ** .8)[:, None] + np.array([np.cos(ang[j]), np.sin(ang[j]), 0]) * (.35 * d)[:, None] + np.array([0, 0, 1.]) * (l * d ** 1.6)[:, None]; w2 = np.maximum(.62 * (1 - d) ** .7, .04); v, f, uv, _ = sweep(E_, np.c_[w2 * .4, w2], k=8, up=(np.cos(ang[j]), np.sin(ang[j]), .01)); add('flag_gilt', at(v), f, uv, 'gold', .3)


def silk():
    """the mesh of the cloth in its own flat axes, then every point in every frame"""
    pts, tri, n = [], [], 0
    def patch(P, flip=False):
        nonlocal n; h, w = P.shape[:2]; i = n + np.arange(h * w).reshape(h, w); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); pts.append(P.reshape(-1, 2)); n += h * w; tri.extend([*q[:, [0, 1, 2]], *q[:, [0, 2, 3]]])
    def knots(a, b, m, k): f = np.concatenate([(i + np.r_[np.linspace(0, .74, k + 1)[:-1], np.linspace(.74, 1, k // 2 + 1)[:-1]]) / m for i in range(m)] + [[1.]]); return a + (b - a) * f          # columns on the tips and between the tongues
    s, t = knots(0, END, 8, 10), knots(LO, HI, 6, 8); g = np.meshgrid(s, t); patch(np.stack(g, -1)); lo, hi = edge(np.minimum(s, END - 1e-6)); lo[-1] = LO; hi[-1] = HI; k = np.linspace(0, 1, 9)[:, None]
    patch(np.stack([np.tile(s, (9, 1)), lo * (1 - k) + LO * k], -1)); patch(np.stack([np.tile(s, (9, 1)), HI * (1 - k) + hi * k], -1)); f = fly(np.minimum(t, HI - 1e-6)); f[-1] = END; patch(np.stack([END * (1 - k.T) + f[:, None] * k.T, np.tile(t[:, None], (1, 9))], -1))
    P = np.concatenate(pts); T_ = np.array(tri); key, first, own = np.unique(np.round(P * 500).astype(int), axis=0, return_index=True, return_inverse=True); P, T_ = P[first], own.ravel()[T_]; e = np.linalg.norm(np.cross(np.c_[P[T_[:, 1]] - P[T_[:, 0]], 0 * T_[:, :1]], np.c_[P[T_[:, 2]] - P[T_[:, 0]], 0 * T_[:, :1]]), axis=1); T_ = T_[e > 1e-4]
    from scipy.ndimage import map_coordinates, distance_transform_edt
    W = np.load(O / 'flag_wind.npz'); SS, TT = np.meshgrid(np.linspace(0, LONG, NS), np.linspace(0, HIGH, NT)); ok = inside(SS, TT, 2.2); _, (I, J) = distance_transform_edt(~ok, return_indices=True); rest = np.stack([SS, 0 * SS, -TT], -1); c = np.array([P[:, 1] / HIGH * (NT - 1), P[:, 0] / LONG * (NS - 1)]); L = []
    for n_ in ('breeze', 'racing'):
        X = W[n_].astype(float) - rest; X = np.where(ok[None, ..., None], X, X[:, I, J]); L.append(np.array([[map_coordinates(x[..., a], c, order=3, mode='nearest') for a in range(3)] for x in X]).transpose(0, 2, 1) + np.c_[P[:, 0], 0 * P[:, 0], -P[:, 1]])
    X = np.concatenate(L); X[:, P[:, 0] < 1e-6, :2] = 0; m = len(P)
    th, tt = np.linspace(0, 2 * np.pi, 33), np.linspace(LO, HI, 45); A_, B = np.meshgrid(th, tt); wob = np.sin(A_ / 2) ** .5; rr = RAD + wob * (.10 + .10 * np.sin(A_ * 4 + B / 2.1) + .07 * np.sin(A_ * 7 - B / 1.3)); sl = np.stack([rr * np.cos(A_) - RAD, rr * np.sin(A_), -B], -1); i = m + np.arange(A_.size).reshape(A_.shape); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)          # the sleeve round the pole
    X = np.concatenate([X, np.broadcast_to(sl.reshape(1, -1, 3), (len(X), A_.size, 3))], 1); flat = np.r_[P, np.stack([1.6 - 1.4 * np.cos(A_), B], -1).reshape(-1, 2)]; T_ = np.r_[T_, q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    X = np.stack([PX - RAD - X[..., 0], TOP + X[..., 2], X[..., 1]], -1); fn = np.cross(X[:, T_[:, 1]] - X[:, T_[:, 0]], X[:, T_[:, 2]] - X[:, T_[:, 0]]); N_ = np.zeros_like(X)
    for a in range(3): np.add.at(N_, (slice(None), T_[:, a]), fn)
    N_ /= np.linalg.norm(N_, axis=-1, keepdims=True) + 1e-12
    if N_[:, :m, 2].mean() > 0: N_ = -N_; T_ = T_[:, ::-1]; print('turned the front to port')
    return flat, T_, X, N_, m


def bake(flat, tri, X, N_):
    import OpenImageIO as oiio
    count, blocks = len(flat), -(-len(flat) // WIDE); mean = X.mean(0); eng = lambda q: q[..., [0, 2, 1]]; big, small = np.zeros((len(X) * blocks, WIDE, 4), np.float32), np.zeros((len(X) * blocks, WIDE, 3), np.uint8); i = np.arange(count); x, b = i % WIDE, i // WIDE          # engine axes: x, starboard, up; first all blocks of the breeze, then of the race
    for k in range(len(X)): y = (k // FRAMES * blocks + b) * FRAMES + k % FRAMES; big[y, x, :3] = eng(X[k] - mean); big[y, x, 3] = 1; small[y, x] = np.round((eng(N_[k]) * .5 + .5) * 255)
    for f, a, kind in (('flag_cloth_pos.exr', big, 'half'), ('flag_cloth_nor.png', small, 'uint8')): s = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], kind); s.attribute('oiio:ColorSpace', 'Linear') if kind == 'half' else None; q = oiio.ImageOutput.create(str(O / f)); q.open(str(O / f), s); q.write_image(np.ascontiguousarray(a)); q.close()
    (O / 'flag_cloth.json').write_text(json.dumps(dict(frames=FRAMES, wide=WIDE, blocks=blocks, points=count, loops=['breeze', 'racing'], reach=np.abs(X - mean).max((0, 1))[[0, 2, 1]].round(1).tolist()))); return mean, np.c_[(x + .5) / WIDE, 1 - (b + .5) / blocks]
def sheet(name, P, flat, tri, spot=None):
    m = bpy.data.meshes.new(name); m.from_pydata((np.c_[P[:, 0], -P[:, 2], P[:, 1]] / 100).tolist(), [], tri.tolist()); m.polygons.foreach_set('use_smooth', np.ones(len(tri), bool)); m.uv_layers.new(name='cloth').data.foreach_set('uv', (np.c_[flat[:, 0] / LONG, 1 - flat[:, 1] / HIGH / 2])[tri].astype(np.float32).ravel())
    if spot is not None: m.uv_layers.new(name='spot').data.foreach_set('uv', spot[tri].astype(np.float32).ravel())
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o


def build():
    global X, flat, tri
    bpy.ops.wm.read_factory_settings(use_empty=True); pole(); pearl(); code = src[src.index('\ndef build():'):src.index('\ndef pictures():')].replace('fork(); beam(); ropes();', '').replace('crutch', 'flag'); g = {**globals()}; exec(compile(code, 'crutch.py', 'exec'), g); g['build']()
    flat, tri, X, N_, m = silk(); mean, spot = bake(flat, tri, X, N_); d = np.linalg.norm(X[:, tri[:, 1]] - X[:, tri[:, 0]], axis=-1) / np.maximum(np.linalg.norm(flat[tri[:, 1]] - flat[tri[:, 0]], axis=1), .2); k = (tri < m).all(1); print('silk', len(tri), 'triangles', len(flat), 'points; threads', np.percentile(d[:, k], [.5, 50, 99.5]).round(2), '; reach', np.abs(X - mean).max((0, 1)).round(1))
    o = sheet('flag_cloth', mean, flat, tri, spot); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=str(O / 'flag_cloth.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, use_tspace=False); bpy.data.objects.remove(o)


def pictures(team='red'):
    with bpy.data.libraries.load(str(O / 'hull.blend')) as (a, b): b.objects = [x for x in a.objects if x in ('hull_outside', 'hull_inside', 'rail', 'hull_ends')]
    [bpy.context.scene.collection.objects.link(o) for o in b.objects]; Z = np.load(O / 'dragon_mesh.npz'); m = bpy.data.meshes.new('tail'); v = Z['tail_v']; m.from_pydata((np.c_[v[:, 0], -v[:, 2], v[:, 1]] / 100).tolist(), [], Z['tail_t'][::1].tolist()); m.materials.append(material('gold')); bpy.context.scene.collection.objects.link(bpy.data.objects.new('tail', m))
    mt = bpy.data.materials.new('silk'); mt.use_nodes = True; n, l = mt.node_tree.nodes, mt.node_tree.links; b = n['Principled BSDF']; uv, geo, sep, sub, com = (n.new('ShaderNode' + k) for k in ('UVMap', 'NewGeometry', 'SeparateXYZ', 'Math', 'CombineXYZ')); uv.uv_map = 'cloth'; sub.operation = 'MULTIPLY_ADD'; sub.inputs[1].default_value = -.5; l.new(uv.outputs[0], sep.inputs[0]); l.new(geo.outputs['Backfacing'], sub.inputs[0]); l.new(sep.outputs[1], sub.inputs[2]); l.new(sep.outputs[0], com.inputs[0]); l.new(sub.outputs[0], com.inputs[1])
    for k in ('colour', 'orm', 'normal'):
        q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(T / f'flag/flag_{team}_{k}.png')); l.new(com.outputs[0], q.inputs[0])
        if k == 'colour': l.new(q.outputs[0], b.inputs['Base Color']); continue
        q.image.colorspace_settings.name = 'Non-Color'
        if k == 'orm': w = n.new('ShaderNodeSeparateColor'); l.new(q.outputs[0], w.inputs[0]); l.new(w.outputs[1], b.inputs['Roughness']); l.new(w.outputs[2], b.inputs['Metallic'])
        else: w = n.new('ShaderNodeNormalMap'); w.uv_map = 'cloth'; l.new(q.outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal'])
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(arg('--samples', 32)); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.32, .36, .42, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .8
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; px = int(arg('--px', 1000)); sc.render.resolution_x, sc.render.resolution_y = px, int(px * .8); mid = Vector((-5.8, 0, 2.6))
    for e, p, z in ((420, (-1.5, 4, 3.5), 2), (300, (2, -4, 3), 2)): q = bpy.data.lights.new('a', 'AREA'); q.energy, q.size = e, z; o = bpy.data.objects.new('a', q); o.location = mid + Vector(p); o.rotation_euler = (-Vector(p)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    V = dict(racing=(FRAMES + 20, (-.4, 5.2, .3), (0, 0, -.35), 55), back=(FRAMES + 50, (-.4, -5.2, .6), (0, 0, -.35), 55), breeze=(30, (-.4, 5.2, .3), (0, 0, -.35), 55), cloth=(FRAMES + 20, (-.2, 2.6, .1), (0, 0, .2), 50), top=(FRAMES + 20, (1.0, 1.0, .75), (.45, 0, .62), 70), foot=(FRAMES + 20, (1.6, 1.6, .0), (.5, 0, -1.7), 45))
    for k in arg('--shots', 'racing,back,breeze,top').split(','):
        fr, p, t, lens = V[k]; o = sheet('cloth', X[fr], flat, tri); o.data.materials.append(mt); c.location = mid + Vector(p); c.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens; sc.render.filepath = str(O / f'flag_{k}.png'); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o)


build(); '--no-pictures' in A or pictures()
