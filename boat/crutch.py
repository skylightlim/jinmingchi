"""crutch.py: what the steering oar rests in: a beam through both planks at the stern, a forked post on its starboard end, rope -> boat/out/crutch.fbx, crutch_*.png
The oar goes through one point that never moves (spec steering_oar.pivot; in the clip it stays within .02 cm); the bottom of the fork lies just under the rope sleeve there and is worn to the oar's slope. Wood in the rail's lacquer (first uv set 1 m to a tile, point colour R worn, G damp), rope from the oar's own texture.
Run: blender -b --factory-startup -t 6 -P boat/crutch.py -- [--shots aft,near,above] [--px 1000] [--samples 48]          axes as in hull.py"""
import sys; from pathlib import Path
H_ = Path(__file__).resolve().parent; sys.path.insert(0, str(H_)); exec(compile((H_ / 'hull.py').read_text().split('\ndef build():')[0], 'hull.py', 'exec'))
from paddle_form import Tool
OAR, Q = Tool('oar'), S['steering_oar']; PIV = np.array(Q['pivot'], float); TIP, END = np.array(Q['tip'], float), np.array(Q['handle_end'], float); D = (TIP - END) / np.linalg.norm(TIP - END); AFT = D * [1, 0, 1]; SLOPE = -D[1] / np.linalg.norm(AFT); AFT /= np.linalg.norm(AFT); ACROSS = np.cross([0, 1., 0], AFT); BY = 39.5          # where the oar runs, its fall per cm, level and square to it; middle height of the beam
W_, H2 = Q['crutch']['outrigger_section'][0] / 2, Q['crutch']['outrigger_section'][1] / 2; half = lambda x, y: (lambda s: float(np.interp(y, s[1][0], s[0][0])))(section(np.array([float(x)]), np.linspace(.3, 1, 200)))          # half breadth of the hull at x and height y
place = lambda s, y, q: PIV * [1, 0, 1] + np.asarray(s)[..., None] * ACROSS + np.asarray(q)[..., None] * AFT + np.asarray(y)[..., None] * [0, 1., 0]          # s across the fork, y up, q along the oar


def fork():
    """one piece of wood: post below, two arms above, the bottom between them hollowed by the oar"""
    r, y0 = Q['crutch']['fork_inner_width'] / 2, PIV[1]; low = BY - H2 - 4.2; a = np.linspace(0, np.pi, 41); smooth = lambda L, k: np.stack([np.interp(np.linspace(0, len(L) - 1, k), range(len(L)), np.array(L)[:, i]) for i in (0, 1)], 1)
    from scipy.interpolate import PchipInterpolator; yy = np.linspace(low, y0 + 9.4, 60); w = PchipInterpolator([low, BY - H2 - 1, BY + H2, BY + H2 + 2.5, y0 - 7, y0 - 2.5, y0 + 3, y0 + 7.6, y0 + 9.4], [2.1, 2.45, 2.5, 2.5, 4.4, 6.15, 6.2, 6.55, 6.1])(yy)
    tip = [(6.1 - (6.1 - r - .15) * (.5 - .5 * np.cos(t)), y0 + 9.4 + .9 * np.sin(t)) for t in np.linspace(0, np.pi, 9)[1:-1]]; inside = [(r + .15 * (y - y0) / 9.4, y) for y in np.linspace(y0 + 9.4, y0, 16)[:-1]]
    right = np.array([*zip(w, yy), *tip, *inside]); groove = np.stack([r * np.cos(a), y0 - r * np.sin(a)], 1); L = np.r_[right, groove, (right * [-1, 1])[::-1]]; n = len(L); hollow = np.zeros(n); hollow[len(right):len(right) + 41] = np.sin(a)
    t = np.roll(L, -1, 0) - np.roll(L, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; out = np.stack([t[:, 1], -t[:, 0]], 1); T_ = 2.15; ring = [(-T_, .42), (-T_ + .12, .16), (-T_ + .42, 0), *((q, 0) for q in np.linspace(-T_ + .9, T_ - .9, 5)), (T_ - .42, 0), (T_ - .12, .16), (T_, .42)]; P = []
    for q, inset in ring: p = L - out * inset; p[:, 1] -= hollow * (SLOPE * q + .05); P.append(place(p[:, 0], p[:, 1], np.full(n, q)))
    P = np.array(P); per = np.r_[0, np.cumsum(np.linalg.norm(np.roll(L, -1, 0) - L, axis=1))]; P2 = np.concatenate([P, P[:, :1]], 1); uv = np.stack(np.broadcast_arrays(per[None] / 100, np.array([q for q, _ in ring])[:, None] / 100 + .37), -1); m = n + 1; v = P2.reshape(-1, 3); f = grid(P2); rub = np.exp(-((L[:, 1] - y0) / 3.2) ** 2) * (np.hypot(L[:, 0], L[:, 1] - y0) < r + .4); edge = np.array([.75, .8, .35, *[0] * 5, .35, .8, .75]); wear = np.clip(edge[:, None] + np.r_[rub, rub[:1]][None] * 1.0 + .10, 0, 1); damp = np.broadcast_to(np.clip((np.r_[L[:, 1], L[0, 1]] - 44) / -8, 0, .5), wear.shape)
    k = len(v); v = np.r_[v, P[0], P[-1]]; uv = np.r_[uv.reshape(-1, 2), L[:, ::-1] / 100 + .11, L[:, ::-1] / 100 + .61]; f += [tuple(range(k, k + n))[::-1], tuple(range(k + n, k + 2 * n))]; add('crutch', v, f, uv, 'rail', np.r_[wear.ravel(), wear[0, :-1] * .7, wear[-1, :-1] * .7], np.r_[damp.ravel(), damp[0, :-1], damp[-1, :-1]])


def beam():
    x = PIV[0]; z1 = PIV[2] + 5.6; port = -half(x, BY) - 5.; M = [box(port, z1, BY - H2, BY + H2, x - W_, x + W_, r=.55, nx=40)]; v, f, u, w = M[0]; v = v[:, [2, 1, 0]]; f = [q[::-1] for q in f]; nick = np.exp(-((v[:, 2] - PIV[2]) / 5) ** 2) * .3; ends = np.maximum(step_(z1 - 2.5, z1, v[:, 2]), step_(port + 2.5, port, v[:, 2])); add('crutch', v, f, u, 'rail', np.clip(w + nick + .5 * ends, 0, 1), np.where(np.abs(v[:, 2]) > 30, .35, .15))
    for s in (1, -1):                                  # a board round each hole, lying on the plank
        z0, z2 = half(x - 6, BY), half(x + 6, BY); g = np.array([12., 0, z2 - z0]); g /= np.linalg.norm(g); o = np.array([-g[2], 0, g[0]]); a_, b_ = half(x, BY - 3), half(x, BY + 3); up = np.array([0, 6., b_ - a_]); up /= np.linalg.norm(up); c = np.array([x, BY, half(x, BY)]); v, f, u, w = box(-6.2, 6.2, -5.4, 5.4, -.5, 1.25, r=.3, nx=8); v = c + v[:, :1] * g + v[:, 1:2] * up + v[:, 2:] * o; v = v * [1, 1, s]; add('crutch', v, [q[::-1] for q in f] if s < 0 else f, u, 'rail', np.clip(w * .9 + .05, 0, 1), .3)
        for i, j in ((-5.2, -4.4), (5.2, -4.4), (-5.2, 4.4), (5.2, 4.4)): k = np.linspace(0, 2 * np.pi, 13); pr = np.array([[.55, -.1], [.52, .12], [.34, .24], [0, .28]]); P = np.stack([(c + g * i + up * j + o * 1.25) + p0 * (np.cos(k)[:, None] * g + np.sin(k)[:, None] * up) + p1 * o for p0, p1 in pr]) * [1, 1, s]; add('crutch_nails', P.reshape(-1, 3), grid(P, flip=s < 0), P.reshape(-1, 3)[:, :2] / 12, 'iron')
    a = place(-4.3, BY - H2 - 2.0, 0.); b = place(4.3, BY - H2 - 2.0, 0.); C = a + (b - a) * np.linspace(0, 1, 9)[:, None]; v, f, u, w = sweep(C, np.linspace(.62, .85, 9), k=14, uvs=1 / 100.); add('crutch', v, f, u, 'rail', .55, .4)          # the wedge that holds the post in the beam
step_ = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def rope(C, rad, closed=False):
    """a rope along points C, with the picture of the oar's binding on it"""
    C = np.asarray(C, float); v, f, u, _ = sweep(C, rad, k=10, up=(.13, .97, .2), closed=closed); L = u[:, 1] * 12 * (.155 / rad); saw = np.abs(((L / 12) % 2) - 1); a = (u[:, 0] - u[:, 0].min()) / max(np.ptp(u[:, 0]), 1e-9); add('crutch_rope', v, f, OAR.uv('cord', saw, a), 'rope')
def coil(ax, ay, turns, rad, corner=1.0, n=52):
    """close turns round a rounded box of half sizes ax, ay: (first, second, place along)"""
    t = np.linspace(0, turns, int(turns * n) + 1) * 2 * np.pi; c, s = np.cos(t), np.sin(t); p = 2 + 5 / corner; q = (np.abs(c) ** p + np.abs(s) ** p) ** (-1 / p); return (ax + rad) * q * c, (ay + rad) * q * s, (t / (2 * np.pi) - turns / 2) * rad * 2.03
def ropes():
    r = .42; a, b, h = coil(6.5, 2.15, 3, r); wob = .12 * np.sin(a * .6 + b); rope(place(a, PIV[1] + 5.95 + h + wob - .02 * a, b), r)          # round both arms above the oar, so that it cannot jump out
    a, b, h = coil(2.15 + r, 1.35, 4, .30, corner=2.); rope(place(h * 1.02 + .2, PIV[1] + 5.95 + b, a), .30)                                  # and drawn together in the middle
    a, b, h = coil(2.5, 2.15, 4, .36); rope(place(a, BY + H2 + 1.55 + h, b), .36)                                                             # round the foot of the post
    for s in (-1, 1): a, b, h = coil(W_, H2, 4, .36); rope(np.stack([PIV[0] + a, BY + b, PIV[2] + s * 4.35 + h], 1), .36)                     # round the beam on both sides of it


_material = material
def material(name):
    if name != 'rope': return _material(name)
    m = bpy.data.materials.new('rope'); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']
    for k, i in (('colour', 'Base Color'), ('normal', None)):
        q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(T / f'oar/oar_{k}.png'))
        if i: l.new(q.outputs[0], b.inputs[i])
        else: q.image.colorspace_settings.name = 'Non-Color'; w = n.new('ShaderNodeNormalMap'); l.new(q.outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = .8; return m


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); fork(); beam(); ropes(); mats, by, tri = {}, {}, 0
    for name, v, f, uv, mat, wear, dirt in parts:
        me = bpy.data.meshes.new(name); me.from_pydata((np.c_[v[:, 0], -v[:, 2], v[:, 1]] / 100).tolist(), [], f); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); L = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', L); me.uv_layers.new(name='uv').data.foreach_set('uv', uv[L].astype(np.float32).ravel()); c = me.color_attributes.new('wear', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.c_[wear, dirt, 0 * wear, np.ones(len(wear))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.validate()
        import bmesh; b = bmesh.new(); b.from_mesh(me); bmesh.ops.triangulate(b, faces=[q for q in b.faces if len(q.verts) > 4], ngon_method='EAR_CLIP'); b.to_mesh(me); b.free(); vol = sum(p.area * p.normal.dot(p.center - Vector((np.c_[v[:, 0], -v[:, 2], v[:, 1]] / 100).mean(0))) for p in me.polygons)
        if vol < 0: me.flip_normals()
        if mat not in mats: mats[mat] = material(mat)
        me.materials.append(mats[mat]); tri += sum(len(p.vertices) - 2 for p in me.polygons); by.setdefault(name, []).append(o)
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    for name, L in by.items():
        bpy.ops.object.select_all(action='DESELECT'); [x.select_set(True) for x in L]; bpy.context.view_layer.objects.active = L[0]; len(L) > 1 and bpy.ops.object.join(); L[0].name = L[0].data.name = name
    a = np.concatenate([p[1] for p in parts]); print('crutch', tri, 'triangles; spans', a.min(0).round(1), a.max(0).round(1)); bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=str(O / 'crutch.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); bpy.ops.wm.save_as_mainfile(filepath=str(O / 'crutch.blend'), compress=True)


def pictures():
    """with the oar in it and the hull behind it"""
    for f, n in (('hull', ('hull_outside', 'hull_inside', 'rail', 'frames', 'hull_ends')), ('oar', ('oar',))):
        with bpy.data.libraries.load(str(O / f'{f}.blend')) as (a, b): b.objects = [x for x in a.objects if x in n]
        for o in b.objects:
            bpy.context.scene.collection.objects.link(o)
            if f == 'oar': d = Vector((D[0], -D[2], D[1])); o.matrix_world = (lambda z, x: __import__('mathutils').Matrix((x, z.cross(x), z)).transposed().to_4x4())(d, (Vector((0, 0, 1)) - d * d.z).normalized()); o.location = (END[0] / 100, -END[2] / 100, END[1] / 100)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(arg('--samples', 48)); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .54, .6, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .8
    at = Vector((PIV[0], -PIV[2], PIV[1])) / 100; cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; px = int(arg('--px', 1000)); sc.render.resolution_x, sc.render.resolution_y = px, int(px * .8)
    for e, p, z in ((90, (-1.6, -1.8, 1.8), .8), (30, (1.8, -1.2, .8), 1.2)): q = bpy.data.lights.new('a', 'AREA'); q.energy, q.size = e, z; o = bpy.data.objects.new('a', q); o.location = at + Vector(p); o.rotation_euler = (-Vector(p)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    V = dict(aft=((-1.5, -1.5, .75), (0, 0, -.05), 50), near=((-.55, -.75, .32), (0, 0, -.02), 60), above=((.45, -.65, .75), (0, 0, 0), 55), side=((.1, -1.1, .05), (0, 0, -.06), 70))
    for k in arg('--shots', 'aft,near,above').split(','): p, t, lens = V[k]; cam.location = at + Vector(p); cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; sc.render.filepath = str(O / f'crutch_{k}.png'); bpy.ops.render.render(write_still=True)


build(); '--no-pictures' in A or pictures()
