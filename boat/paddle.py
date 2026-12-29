"""paddle.py: the rowers' paddle in real shapes: grip bar with its peg, shaft running out as a ridge in the blade, dented edge, two hemp bindings -> boat/out/paddle.fbx, paddle.blend, paddle_*.png
Form in paddle_form.py, texture first: paint_paddle.py. Run: blender -b --factory-startup -t 6 -P boat/paddle.py -- [--tool oar] [--shots whole,blade,grip,throat,edge,rest] [--px 900] [--samples 48]
Axes as the clips hold it: origin in the middle of the grip, x across the blade, y through it, z to the tip."""
import bpy, json, math, sys
import numpy as np
from pathlib import Path
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent)); from paddle_form import Tool, TAU, step
H = Path(__file__).resolve().parent; O = H / 'out'; A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; arg = lambda n, d: A[A.index(n) + 1] if n in A else d
NAME = arg('--tool', 'paddle'); T = Tool(NAME); parts = []          # name, points, faces, uv per face corner


def board(m=112):
    """shaft and blade in one piece"""
    end = [] if T.bar else 1.1 * (1 - np.cos(np.linspace(.12, np.pi / 2, 9))); z = np.unique(np.r_[np.linspace(0 if T.bar else 1.6, T.sh - 9, 40 if T.bar else 90), end, [T.long * k for k in range(1, T.cols)], np.linspace(T.sh - 9, T.tip - 1.2, 190), T.tip - 1.2 * (1 - np.sin(np.linspace(0, np.pi / 2, 9)))]); n = len(z); t = np.arange(m) / m * TAU; c = np.cos(t); up = np.sign(np.sin(t)) * (np.abs(np.sin(t)) > 1e-9); X = T.width(z)
    r = np.random.default_rng(3); bump = lambda s: sum(a * np.exp(-((z - z0) / w) ** 2) for z0, w, a in ((T.tip - r.gamma(2, 9), .25 + .5 * r.random(), (.06 + .22 * r.random() ** 2)) for _ in range(s)))          # knocks in the edge, more towards the tip
    dent = np.where(c[None] > 0, bump(9)[:, None], bump(9)[:, None]) * (np.abs(c)[None] ** 30); on = step(T.sh - 6, T.sh + 6, z)[:, None]; k = c * (1 - .42 * on * (1 - c ** 2)); x = X[:, None] * k - np.sign(c) * dent * on; zz = np.broadcast_to(z[:, None], x.shape); y = up * T.thick(X[:, None] * k, zz)
    y = y * np.sqrt(np.clip(1 - np.clip((zz - T.tip + .35) / .36, 0, 1) ** 2, 0, 1)); x = x * (1 + .004 * np.sin(z * .31 + 1))[:, None]; y = y * (1 + .008 * np.sin(z * .23))[:, None]          # hand-made: never quite straight
    s0 = np.ones(n) if T.bar else np.sqrt(np.clip(1 - np.clip(1 - z / 1.1, 0, 1) ** 2, 0, 1)); x, y = x * s0[:, None], y * s0[:, None]          # the oar's handle ends round
    P = np.stack([x, y, zz], -1).reshape(-1, 3); i = np.arange(n * m).reshape(n, m); a, b, d, e = i[:-1], np.roll(i, -1, 1)[:-1], np.roll(i, -1, 1)[1:], i[1:]; F = np.stack([a, b, d, e], -1).reshape(-1, 4); row, col = np.divmod(np.arange(len(F)), m); mid = P[F].mean(1); blade = mid[:, 2] > T.sh; uv = np.zeros((len(F), 4, 2)); Q = P[F]
    turn = np.stack([col, col + 1, col + 1, col], 1) / m; uv[~blade] = T.uv('shaft', turn, Q[..., 2])[~blade]; front = np.sin((col + .5) / m * TAU) > 0
    for k, side, s in ((blade & front, 'front', 1), (blade & ~front, 'back', -1)): uv[k] = T.uv(side, s * Q[..., 0], Q[..., 2])[k]
    E = [(i[-1, j], i[-1, (j + 1) % m], i[-1, (m - j - 1) % m], i[-1, (m - j) % m]) for j in range(1, m // 2 - 1)]; ue = T.uv('front', P[np.array(E)][..., 0], P[np.array(E)][..., 2] - .1)
    if not T.bar: E0 = [(i[0, (m - j) % m], i[0, (m - j - 1) % m], i[0, j + 1], i[0, j]) for j in range(1, m // 2 - 1)]; q = P[np.array(E0)]; ue = np.r_[ue, T.uv('shaft', .3 + q[..., 0] / 20, q[..., 1] + 3.)]; E += E0
    parts.append((NAME, P, np.r_[F, E], np.r_[uv, ue]))


def around(prof, axis, at, m=40, part='bar', scale=1.):
    """a turned piece: prof (place along the axis, radius); axis 0 = across the blade, 1 = through it"""
    prof = np.asarray(prof, float); n = len(prof); t = np.arange(m) / m * TAU; o = [q for q in range(3) if q != axis]; P = np.zeros((n, m, 3)); P[..., axis] = prof[:, :1]; P[..., o[0]] = prof[:, 1:] * np.cos(t); P[..., o[1]] = prof[:, 1:] * np.sin(t); P = P.reshape(-1, 3); i = np.arange(n * m).reshape(n, m); F = np.stack([i[:-1], np.roll(i, -1, 1)[:-1], np.roll(i, -1, 1)[1:], i[1:]], -1).reshape(-1, 4); c = np.tile(np.arange(m), n - 1); turn = np.stack([c, c + 1, c + 1, c], 1) / m
    return P + at, F, T.uv(part, P[F][..., axis] * scale, turn)


def grip():
    w, r = T.bar; h = w / 2; a = np.linspace(0, np.pi / 2, 9); ends = [(h - .75 + .75 * np.sin(q), (r - .22) * (.42 + .58 * np.cos(q) ** .6)) for q in a]; mid = [(x, r - .22 * (x / (h - .75)) ** 4) for x in np.linspace(-h + .75, h - .75, 34)]; prof = [(-x, q) for x, q in ends[::-1]] + mid[1:-1] + ends; prof = [(-h, .001)] + prof + [(h, .001)]; P, F, U = around(prof, 0, 0, 56); P[:, 1] *= .97
    parts.append(('grip', P, F, U)); P, F, U = around([(-r - .035, .001), (-r - .035, .24), (-r + .02, .31), (r - .02, .31), (r + .035, .24), (r + .035, .001)], 1, [0, 0, .15], 18, scale=.5); parts.append(('peg', P, F, U))


def binding(a, b, rad=.155, k=8, m=44):
    """one cord wound close round shaft or throat, its two ends tucked under"""
    pitch = rad * 1.94; n = int((b - a) / pitch * m); f = np.arange(n + 1) / m * TAU; z = a + np.arange(n + 1) / m * pitch; r = np.random.default_rng(int(a * 10)); X = T.width(z); c, s = np.cos(f), np.sin(f); q = 1.0; Y = T.thick(np.zeros(n + 1), z)
    X, Y = X + rad * .8, Y + rad * .8; g = 1 / ((np.abs(c) ** 2.2 + np.abs(s) ** 2.2) ** (1 / 2.2)); slack = .02 * np.sin(f * .37 + 1) + .015 * np.sin(f * 1.7); end = np.minimum(np.arange(n + 1), np.arange(n + 1)[::-1]) / 10.; sink = .30 * np.clip(1 - end, 0, 1); C = np.stack([(X * g + slack - sink) * c, (Y * g + slack - sink) * s, z + .02 * np.sin(f * .9)], -1)
    t = np.gradient(C, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; w = np.stack([0 * z, 0 * z, 1 + 0 * z], -1); w -= t * (w * t).sum(1)[:, None]; w /= np.linalg.norm(w, axis=1)[:, None]; o = np.cross(t, w); h = np.arange(k) / k * TAU; P = (C[:, None] + rad * (np.cos(h)[None, :, None] * w[:, None] + np.sin(h)[None, :, None] * o[:, None])).reshape(-1, 3); i = np.arange((n + 1) * k).reshape(n + 1, k); F = np.stack([i[:-1], np.roll(i, -1, 1)[:-1], np.roll(i, -1, 1)[1:], i[1:]], -1).reshape(-1, 4)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))] / 12.; saw = lambda x: np.abs((x % 2) - 1); j, c_ = np.divmod(np.arange(len(F)), k); U = T.uv('cord', saw(np.stack([L[j], L[j], L[j + 1], L[j + 1]], 1)), np.stack([c_, c_ + 1, c_ + 1, c_], 1) / k); parts.append((f'cord_{int(a)}', P, F, U))


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); board(); T.bar and grip(); [binding(*c) for c in T.cords]; m = bpy.data.materials.new(NAME); m.use_nodes = True; t = m.node_tree; n, l = t.nodes, t.links; p = n['Principled BSDF']; tri = 0
    def img(k, data): q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(H / f'textures/{NAME}/{NAME}_{k}.png')); data and setattr(q.image.colorspace_settings, 'name', 'Non-Color'); return q
    c, o, k = img('colour', False), img('orm', True), img('normal', True); s, q = n.new('ShaderNodeSeparateColor'), n.new('ShaderNodeNormalMap'); l.new(c.outputs[0], p.inputs['Base Color']); l.new(o.outputs[0], s.inputs[0]); l.new(s.outputs['Green'], p.inputs['Roughness']); l.new(s.outputs['Blue'], p.inputs['Metallic']); l.new(k.outputs[0], q.inputs['Color']); l.new(q.outputs[0], p.inputs['Normal']); obs = []
    import bmesh
    for name, P, F, U in parts:
        me = bpy.data.meshes.new(name); me.from_pydata((P / 100).tolist(), [], [tuple(int(x) for x in f) for f in F]); me.uv_layers.new(name='uv').data.foreach_set('uv', U.reshape(-1).astype(np.float32)); b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free(); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.materials.append(m); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); obs.append(ob); tri += sum(len(f.vertices) - 2 for f in me.polygons)
    bpy.ops.object.select_all(action='DESELECT'); [x.select_set(True) for x in obs]; bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join(); ob = obs[0]; ob.name = ob.data.name = NAME; v = np.array([x.co[:] for x in ob.data.vertices]) * 100; print(NAME, tri, 'triangles, from', v.min(0).round(2), 'to', v.max(0).round(2), 'cm')
    bpy.ops.export_scene.fbx(filepath=str(O / f'{NAME}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, use_tspace=False); bpy.ops.wm.save_as_mainfile(filepath=str(O / f'{NAME}.blend'), compress=True); return ob


def pictures(ob):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(arg('--samples', 48)); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.42, .45, .50, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55
    for at, e, size in (((-1.3, -1.7, 1.6), 55, .5), ((1.6, -.9, .3), 14, 1.), ((.6, 1.9, 1.2), 50, .6)): q = bpy.data.lights.new('a', 'AREA'); q.energy, q.size = e, size; o = bpy.data.objects.new('a', q); o.location = at; o.rotation_euler = (Vector((0, 0, .6)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; px = int(arg('--px', 900)); ob.rotation_euler = (math.pi, 0, 0); ob.location = (0, 0, T.tip / 100)          # stands on its head for the picture: the grip up
    top = T.tip / 100; V = dict(whole=((-.9, -3.6, .75), (0, 0, top / 2), 62, .42), blade=((-.45, -1.35, .42), (0, 0, .235), 72, .62), back=((.45, 1.35, .42), (0, 0, .235), 72, .62), grip=((-.28, -.62, top + .16), (0, 0, top - .03), 70, 1.3), throat=((-.25, -.62, .60), (0, 0, .46), 70, 1.1), edge=((-.40, -.50, .10), (-.02, 0, .10), 80, 1.3))
    if NAME == 'oar': r_ = top - T.cords[0][0] / 100 - .085; V = dict(V, whole=((-2.2, -8.6, 1.9), (0, 0, top / 2), 66, .34), blade=((-.72, -2.15, .60), (0, 0, .375), 72, .62), back=((.72, 2.15, .60), (0, 0, .375), 72, .62), throat=((-.25, -.72, .92), (0, 0, .75), 70, 1.1), rest=((-.28, -.72, r_ + .16), (0, 0, r_), 70, 1.1))
    for k in arg('--shots', 'whole,blade,grip,throat,edge').split(','): at, to, lens, r = V[k]; cam.location = at; cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; sc.render.resolution_x, sc.render.resolution_y = int(px * min(r, 1)), int(px / max(r, 1)); sc.render.filepath = str(O / f'{NAME}_{k}.png'); bpy.ops.render.render(write_still=True)


if __name__ == '__main__': pictures(build())
