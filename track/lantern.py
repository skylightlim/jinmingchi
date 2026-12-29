"""lantern.py: the standard red lantern (大红灯笼) of track, bank and bridge -> track/out/lantern.fbx (lantern_body: silk, gold bands, chain; lantern_tassel: the ring of gold fringe; both with the hinge at their origin, cm, z up), lantern.json, lantern_*.png
A round ball of silk 64 cm wide between 24 wires, 65 cm high with its two gold bands, fringe 24 cm; uv = once round, top to bottom. Shape in lantern_form.py; the numbers here are for a small lantern (20 units wide), everything is multiplied by BIG. First track/paint_lantern.py.
Run: metahuman/on5060.sh blender track/lantern.py [-- --shots near,lit,low] (sends the .py only: textures first with `files track/textures`)"""
import sys, json; from pathlib import Path
import bpy, numpy as np
B = Path(__file__).resolve().parent; sys.path[:0] = [str(B), str(B.parent / 'boat'), str(B.parent / 'chime')]; import chime as C, lantern_form as F; from shapes import sweep
BIG, MID = 3.2, -17.3; pi = np.pi; BAND = 2.7; LOW = MID - F.EDGE - BAND; T = B / 'textures'
C.SLOTS = ('silk_track', 'gilt', 'bronze', 'thread')
def body():
    p = 'lantern_body'; a, q = np.linspace(0, 1, F.RIBS * 8 + 1), np.linspace(0, 1, 44); A_, Q_ = np.meshgrid(a, q); s = np.abs(((A_ * F.RIBS) % 1) - .5) * 2; r, z = F.outline(Q_); r = r - .30 * np.sin(Q_ * pi) ** .6 * (1 - s ** 2.2); th = A_ * 2 * pi; way = np.interp(q, np.linspace(0, 1, 2001), F.along() / F.LONG); v = 1 - way[:, None] + 0 * A_
    C.add(p, np.stack([r * np.cos(th), r * np.sin(th), MID + z], -1).reshape(-1, 3), C.grid(len(q), len(a), flip=True), np.stack([A_, v], -1).reshape(-1, 2), 'silk_track')
    lid = [(0, 3.75), (.9, 3.7), (.95, 3.5), (1.3, 3.36), (2.7, 3.1), (4.2, 2.78)]; well = [(0, 1.3), (3.9, 1.3), (4.12, 1.5), (4.15, 2.45), (4.3, 2.66)]
    wall = [(4.62, 2.72), (4.98, 2.64), (5.08, 2.46), (4.98, 2.28), (4.62, 2.18), (4.5, 2.08), (4.5, .62), (4.62, .52), (4.95, .44), (5.36, .30), (5.46, .08), (5.3, -.12), (4.8, -.2), (4.25, -.2)]
    for up, top in ((1, lid), (-1, well)):
        P = [(r_, MID + up * (F.EDGE + y_)) for r_, y_ in top + wall]; C.turn(p, P[::up], 48, 'gilt', dark=lambda r, z: np.clip((4.75 - r) * .8, 0, .35))
        for i in range(12):          # cloud scrolls round the band
            g = (i + .5) / 12 * 2 * pi; k = np.linspace(0, 1, 18); t = 1.25 * 2 * pi * k; w = .60 * (1 - .74 * k); f = g + (w * np.cos(t)) / 4.5 * (1 if i % 2 else -1); h = MID + up * (F.EDGE + 1.35 + w * np.sin(t)); C.rod(p, np.stack([4.55 * np.cos(f), 4.55 * np.sin(f), h], 1), .095, 5, 'gilt')
    y = MID + F.EDGE + 4.25; C.ring(p, (0, 0, y), .75, .20, 0, 18, 6, rub=.5, dark=.1); C.chain(p, -.15, y + .55, 1.15, .52, .17, 0, k=6, n=14); return LOW + .15
def fringe(cords=150, long=7.6):
    """hinge in the middle of the lower band; point colour: R brightness, G not used, B its own rhythm"""
    p = 'lantern_tassel'; rng = np.random.default_rng(9); W = lambda z, k=1.: k * (3.95 + .55 * np.clip(-z / long, 0, 1) ** .8)
    def thread(P, r, br, ph): v, f, uv, _ = sweep(np.asarray(P, float), r, k=4, up=(.3, .93, .2), uvs=1.); u = np.tile(np.linspace(0, 1, 5), len(P)); C.add(p, v, f, np.c_[np.r_[u, np.zeros(len(v) - len(u))], uv[:, 1]], 'thread', br, 0., ph)
    z = np.linspace(.9, -long + 1.3, 9); C.turn(p, np.r_[np.c_[W(z, .95) - .5 * np.clip(-z / long, 0, 1) ** 2, z], [[0, -long + 2.2]]], 72, 'thread', .22, 0, 1.); C.parts[p][-1] = (*C.parts[p][-1][:5], C.parts[p][-1][5] * 0, C.parts[p][-1][6] * 0 + .5, None)
    for row, (n, k) in enumerate(((cords, 1.), (cords // 2, .97))):
        for i in range(n): g = (i + .5 * row + rng.normal() * .22) / n * 2 * pi; z = np.linspace(.8, -long - min(rng.exponential(.18), .7), 6); w = W(z, k * (1 + rng.normal() * .012)); g = g + np.sin(np.linspace(0, 2, 6) + rng.random() * 6) * .018; thread(np.c_[w * np.cos(g), w * np.sin(g), z], .105, .52 + rng.normal() * .09, rng.random())
def larger():
    for p in ('lantern_body', 'lantern_tassel'): C.parts[p] = [(q[0] * BIG, *q[1:]) for q in C.parts[p]]


def material(name):          # only for the pictures here; Unreal's own are in metahuman/jobs/track.py
    if bpy.data.materials.get(name): return bpy.data.materials[name]
    if name == 'bronze': return _mat(name)
    m = bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']; q = {}
    if name == 'gilt': b.inputs['Base Color'].default_value = (.80, .47, .12, 1); b.inputs['Metallic'].default_value = 1.; b.inputs['Roughness'].default_value = .30; return m
    pre = 'silk' if name == 'silk_track' else 'thread'
    for k in ('colour', 'orm', 'normal') + (('glow',) if pre == 'silk' else ()):
        t = q[k] = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(str(T / f'{pre}_{k}.png'))
        if k != 'colour': t.image.colorspace_settings.name = 'Non-Color'
    s = n.new('ShaderNodeSeparateColor'); l.new(q['orm'].outputs[0], s.inputs[0]); l.new(s.outputs[1], b.inputs['Roughness']); w = n.new('ShaderNodeNormalMap'); l.new(q['normal'].outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal']); l.new(q['colour'].outputs[0], b.inputs['Base Color'])
    if pre == 'silk': g = n.new('ShaderNodeSeparateColor'); l.new(q['glow'].outputs[0], g.inputs[0]); u = n.new('ShaderNodeMath'); u.operation = 'MULTIPLY'; u.inputs[1].default_value = 6.; u.name = 'lit'; l.new(g.outputs[0], u.inputs[0]); l.new(q['colour'].outputs[0], b.inputs['Emission Color']); l.new(u.outputs[0], b.inputs['Emission Strength'])
    return m
_mat = C.material; C.material = material


if __name__ == '__main__':
    A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; opt = lambda k, d: A[A.index(k) + 1] if k in A else d; bpy.ops.wm.read_factory_settings(use_empty=True); knot = body() * BIG; fringe(); larger(); C.parts = {('chime_' + k): v for k, v in C.parts.items()}
    for k, L in C.parts.items():          # Unreal shows only the side a face turns outwards: every closed piece must hold a positive volume
        for v, f, uv, mat, *_ in L:
            if mat == 'thread': continue
            t = np.array([(q[0], q[i], q[i + 1]) for q in f for i in range(1, len(q) - 1)]); vol = np.einsum('ij,ij->', v[t[:, 0]] - v.mean(0), np.cross(v[t[:, 1]] - v.mean(0), v[t[:, 2]] - v.mean(0))) / 6; assert vol > 0, (k, mat, vol)
    M = C.objects(); O = B / 'out'
    for k in list(M): M[k].name = M[k].data.name = k[6:]; M[k[6:]] = M.pop(k)
    (O / 'lantern.json').write_text(json.dumps(dict(knot=round(knot, 3), middle=round(MID * BIG, 3), radius=F.R * BIG, high=round((F.EDGE + BAND) * 2 * BIG, 2), tail=round(7.6 * BIG, 2)))); bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=str(O / 'lantern.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='OFF', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
    if opt('--shots', ''):
        from mathutils import Vector
        M['lantern_tassel'].location.z += knot / 100; sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = int(opt('--samples', 48)); sc.cycles.use_denoising = True; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.5, .55, .62, 1); d = bpy.data.lights.new('l', 'AREA'); d.size = 1.5; o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.location = (1.8, -2.6, 1.2); o.rotation_euler = (Vector((0, 0, -.6)) - o.location).to_track_quat('-Z', 'Y').to_euler(); c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; px = int(opt('--px', 1000)); c.data.sensor_fit = 'VERTICAL'; c.data.angle_y = np.radians(22)
        try: P_ = bpy.context.preferences.addons['cycles'].preferences; P_.compute_device_type = 'OPTIX'; P_.get_devices(); [setattr(x, 'use', x.type == 'OPTIX') for x in P_.devices]; sc.cycles.device = 'GPU'
        except Exception as e: print('no graphics card:', e)
        for n, (p, sky, sun, lit) in dict(near=((.6, -3.9, -.45), .8, 150, .15), lit=((-.5, 3.9, -.55), .03, 3, 2.2), low=((.9, -2.2, -2.3), .05, 5, 1.8)).items():
            if n in opt('--shots', '').split(','): bg.inputs[1].default_value = sky; d.energy = sun; bpy.data.materials['silk_track'].node_tree.nodes['lit'].inputs[1].default_value = lit; c.location = p; c.rotation_euler = (Vector((0, 0, -.62)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); sc.render.resolution_x, sc.render.resolution_y = int(px * .8), px; sc.render.filepath = str(O / f'lantern_{n}.png'); bpy.ops.render.render(write_still=True)
