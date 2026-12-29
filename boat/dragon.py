"""dragon.py: paints, photographs and exports the dragon's head and tail (shapes: dragon_form.py) -> boat/out/dragon_*.png, dragon.fbx, dragon_unreal.json
Run: blender -b --factory-startup -t 8 -P boat/dragon.py -- [--shots head,front,...] [--px 1300] [--samples 64] [--no-hull] [--export] [--plain]"""
import bpy, json, math, sys
import numpy as np
from pathlib import Path
from mathutils import Vector
H = Path(__file__).resolve().parent; O = H / 'out'; T = H / 'textures'; A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; arg = lambda n, d: A[A.index(n) + 1] if n in A else d
M = np.load(O / 'dragon_mesh.npz'); bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name):
    """glaze colours from the points ("paint": rgb, a = gold); "extra": r wear, g how open the point lies"""
    m = bpy.data.materials.new('dragon_' + name); m.use_nodes = True; t = m.node_tree; n, l = t.nodes, t.links; b = n['Principled BSDF']; HL = T / 'hull'
    def put(s, v): l.new(v, s) if isinstance(v, bpy.types.NodeSocket) else setattr(s, 'default_value', (*v, 1) if s.type == 'RGBA' and np.ndim(v) and len(v) == 3 else v)
    def op(k, *v, clamp=False): q = n.new('ShaderNodeMath'); q.operation = k; q.use_clamp = clamp; [put(q.inputs[i], a) for i, a in enumerate(v)]; return q.outputs[0]
    def mix(a, c, f): q = n.new('ShaderNodeMix'); q.data_type = 'RGBA'; q.clamp_factor = True; put(q.inputs[0], f); put(q.inputs[6], a); put(q.inputs[7], c); return q.outputs[2]
    def vec(k, a, c): q = n.new('ShaderNodeVectorMath'); q.operation = k; put(q.inputs[0], a); put(q.inputs[3 if k == 'SCALE' else 1], c); return q.outputs[0]
    def uv(k): q = n.new('ShaderNodeUVMap'); q.uv_map = 'uv'; return vec('SCALE', q.outputs[0], k)
    def tex(p, u, data=True): q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(p), check_existing=True); q.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; l.new(u, q.inputs[0]); return q.outputs[0]
    def rgb(c): q = n.new('ShaderNodeSeparateColor'); l.new(c, q.inputs[0]); return q.outputs[0], q.outputs[1], q.outputs[2]
    def nor(c, k): q = n.new('ShaderNodeNormalMap'); q.uv_map = 'uv'; put(q.inputs['Strength'], k); l.new(c, q.inputs['Color']); return q.outputs[0]
    at = n.new('ShaderNodeAttribute'); at.attribute_name = 'paint'; col, gild = at.outputs['Color'], at.outputs['Alpha']; ex = n.new('ShaderNodeAttribute'); ex.attribute_name = 'extra'; wear, shade, _ = rgb(ex.outputs['Color'])
    if name == 'eye': l.new(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .12; b.inputs['Coat Weight'].default_value = 1.; b.inputs['Coat Roughness'].default_value = .03; return m
    # fired glaze over clay (textures: paint_glaze.py): thick in the hollows, thin and pale on the edges, crackled; gold lustre rubbed off to the red ground; chips down to the clay; dirt in the hollows, dust and rain on top. Same formulas as GLAZE in metahuman/jobs/boat.py
    GL = T / 'dragon'; u = uv(1 / .40); ma = lambda a, b, c, k=False: op('MULTIPLY_ADD', a, b, c, clamp=k); mu = lambda a, b, k=False: op('MULTIPLY', a, b, clamp=k); inv = lambda a: op('SUBTRACT', 1., a)
    net, pool, order = rgb(tex(GL / 'glaze_mask.png', u)); pit, soot, run = rgb(tex(GL / 'glaze_wear.png', u)); tone, _, grime = rgb(tex(HL / 'stain_mask.png', uv(.5))); clay = tex(GL / 'clay_colour.png', u, False); nz = n.new('ShaderNodeSeparateXYZ'); l.new(n.new('ShaderNodeNewGeometry').outputs['Normal'], nz.inputs[0]); hollow = op('POWER', inv(shade), .7); far, _, order2 = rgb(tex(GL / 'glaze_mask.png', uv(.83))); net = op('MAXIMUM', net, mu(far, .85)); bright = rgb(col)[0]
    thick = op('ADD', ma(pool, .55, .25), op('SUBTRACT', mu(hollow, .5), mu(wear, .6)), clamp=True); c = mix(mix(vec('SCALE', col, 1.25), (.62, .50, .36), mu(wear, .20)), vec('SCALE', col, .55), thick); aged = op('SUBTRACT', ma(soot, .7, mu(tone, .8)), .45, clamp=True); c = vec('MULTIPLY', c, mix((1., 1., 1.), (.66, .52, .36), mu(aged, .9))); c = mix(c, (.030, .018, .010), mu(net, ma(tone, .35, .50)))
    rub = ma(op('SUBTRACT', op('ADD', mu(wear, .9), ma(tone, .25, -.18)), order), 8., .2, True); leaf = mu(gild, inv(rub)); dull = mu(op('SUBTRACT', soot, .5, clamp=True), 1.5); gold = mix(vec('SCALE', (.95, .44, .075), ma(bright, .94, .42)), (.30, .11, .028), dull); gold = mix(gold, (.060, .022, .010), mu(net, .5)); c = mix(c, (.20, .060, .022), mu(gild, rub)); c = mix(c, gold, leaf)
    worn = ma(op('POWER', wear, 1.5), ma(tone, .95, .14), -.022); gap = op('SUBTRACT', worn, order); wide = op('SUBTRACT', worn, order2); chip = op('MAXIMUM', ma(gap, 22., .1, True), ma(wide, 30., .1, True)); halo = op('SUBTRACT', op('MAXIMUM', ma(gap, 40., 1.0, True), ma(wide, 60., 1.6, True)), chip, clamp=True); c = mix(c, (.50, .42, .31), mu(halo, .8)); c = mix(c, clay, chip); solid = inv(chip)
    dirt = mu(hollow, ma(grime, .6, .80), True); film = mu(ma(nz.outputs[2], 1.1, -.3, True), mu(ma(grime, .8, .2), ma(soot, .5, .5))); c = vec('SCALE', c, inv(mu(run, ma(tone, .5, .15)))); c = mix(c, (.026, .017, .010), mu(dirt, .90)); c = mix(c, (.34, .30, .24), mu(film, .50)); l.new(c, b.inputs['Base Color'])
    r = ma(pool, .07, .09)
    for a, k in ((pit, .3), (chip, .6), (dirt, .45), (film, .40), (net, .12), (leaf, .10), (mu(dull, leaf), .20), (aged, .28), (run, .15)): r = ma(a, k, r)
    l.new(op('MINIMUM', r, .95), b.inputs['Roughness']); l.new(mu(mu(leaf, solid), ma(dirt, -.6, .92)), b.inputs['Metallic'])
    nn = nor(tex(GL / 'glaze_normal.png', u), 1.); bu = n.new('ShaderNodeBump'); bu.inputs['Distance'].default_value = .0012; l.new(solid, bu.inputs['Height']); l.new(nn, bu.inputs['Normal']); l.new(bu.outputs[0], b.inputs['Normal']); return m


def build():
    made = []
    for g in ('head', 'tail', 'eye'):
        v, t = M[g + '_v'], M[g + '_t']; me = bpy.data.meshes.new('dragon_' + g); me.vertices.add(len(v)); me.vertices.foreach_set('co', (np.c_[v[:, 0], -v[:, 2], v[:, 1]] / 100).astype(np.float32).ravel()); me.loops.add(t.size); me.loops.foreach_set('vertex_index', t[:, ::1].ravel()); me.polygons.add(len(t)); me.polygons.foreach_set('loop_start', np.arange(0, t.size, 3)); me.update(calc_edges=True); L = t.ravel(); me.uv_layers.new(name='uv').data.foreach_set('uv', M[g + '_uv'][L].ravel())
        me.color_attributes.new('paint', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[M[g + '_col'], M[g + '_gild']].astype(np.float32).ravel()); me.color_attributes.new('extra', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[M[g + '_wear'], np.ones(len(v)), np.zeros(len(v)), np.ones(len(v))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(t), bool)); me.validate(); o = bpy.data.objects.new('dragon_' + g, me); bpy.context.scene.collection.objects.link(o); me.materials.append(material('eye' if g == 'eye' else 'paint')); made.append(o)
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    return made


def shade(objs):
    """how open each point lies (0 hollow .. 1 free), measured by Cycles within 9 cm (1 minute) and kept until the shape changes: dirt gathers in the hollows"""
    p = O / 'dragon_shade.npz'; key = np.array([len(M['head_v']), len(M['tail_v']), M['head_v'].sum(), M['tail_v'].sum()], float); D = dict(np.load(p)) if p.exists() else {}; fresh = not (len(D) and np.allclose(D['key'], key, rtol=1e-9))
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 12; sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = .09
    for o in objs:
        me = o.data; n = len(me.vertices); a = me.color_attributes['extra'].data; c = np.empty(n * 4, np.float32); a.foreach_get('color', c); c = c.reshape(-1, 4)
        if not fresh: c[:, 1] = D[o.name]; a.foreach_set('color', c.ravel()); continue
        me.color_attributes.new('shade', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = me.color_attributes['shade']; bpy.context.view_layer.objects.active = o; [x.select_set(x is o) for x in objs]; bpy.ops.object.bake(type='AO', target='VERTEX_COLORS'); g = np.empty(n * 4, np.float32); me.color_attributes['shade'].data.foreach_get('color', g); g = g.reshape(-1, 4); D[o.name] = c[:, 1] = np.clip((g[:, 0] - .12) / .62, 0, 1); a = me.color_attributes['extra'].data; a.foreach_set('color', c.ravel()); print(o.name, 'open', c[:, 1].mean().round(2)); me.color_attributes.remove(me.color_attributes['shade'])
    fresh and np.savez(p, **(D | dict(key=key)))


def pictures():
    sc = bpy.context.scene; bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -.205)); fl = bpy.data.materials.new('floor'); fl.use_nodes = True; fl.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .31, 1); bpy.context.object.data.materials.append(fl); w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55
    for loc, e, size, col in (((5, -7, 6), 760, 3., (1, .95, .88)), ((10, 5, 5), 420, 3., (.88, .94, 1)), ((12, -4, 4), 260, 2.5, (1, .97, .93)), ((-11, -5, 5), 420, 3., (1, .97, .92)), ((-9, 6, 5), 260, 3., (.88, .94, 1))): l = bpy.data.lights.new('a', 'AREA'); l.energy, l.size, l.color = e, size, col; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = (Vector((6 * np.sign(loc[0]), 0, 1.5)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co; r, cy = sc.render, sc.cycles; r.engine, cy.device, cy.samples, cy.use_denoising = 'CYCLES', 'CPU', int(arg('--samples', 64)), True; cy.max_bounces = 5; sc.view_settings.view_transform = 'Khronos PBR Neutral'; px = int(arg('--px', 1300))
    shots = dict(like_side=((6.844, 0, 2.156), (6.844, -9, 2.156), -2.477, .75), like_front=((6.7, 0, 2.18), (14, 0, 2.18), -1.9, 1.3), like_tail=((-6.45, 0, 1.25), (-6.45, -9, 1.25), -2.4, .8), head=((6.75, 0, 2.15), (9.3, -4.3, 2.55), 50, .9), side=((6.6, 0, 1.95), (6.7, -6.5, 2.2), 52, .95), front=((6.9, 0, 2.05), (12.3, -.9, 2.3), 60, 1.1), back=((6.5, 0, 1.95), (3.4, -4.4, 3.0), 48, .95), face=((7.25, -.12, 2.28), (8.7, -1.75, 2.55), 52, .8), scales=((6.12, -.1, 1.45), (6.6, -1.75, 1.7), 50, .8), foot=((5.7, 0, .85), (7.6, -2.9, 1.7), 45, .75), tail=((-6.1, 0, 1.45), (-8.3, -4.3, 2.1), 50, .95), tail_side=((-6.05, 0, 1.35), (-6.0, -6.2, 1.7), 50, .95), boat=((0, 0, 1.0), (7.5, -17.0, 3.6), 38, .42)); only = arg('--shots', ','.join(k for k in shots if not k.startswith('like'))).split(',')
    for k in only: at, frm, lens, asp = shots[k]; cam.type = 'ORTHO' if lens < 0 else 'PERSP'; cam.ortho_scale = abs(lens) * max(1, asp if lens < 0 else 1); cam.lens, co.location = max(lens, 1), frm; co.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler(); r.resolution_x, r.resolution_y = px, int(px * asp); r.filepath = str(O / f'dragon_{k}.png'); bpy.ops.render.render(write_still=True); print('picture', r.filepath, flush=True)


objs = build(); '--plain' in A or shade(objs)
if '--no-hull' not in A:
    with bpy.data.libraries.load(str(O / 'hull.blend')) as (a, b): b.objects = [x for x in a.objects if x.startswith('hull') or x in ('rail', 'frames', 'floors', 'floor_boards', 'seats', 'foot_blocks', 'beads')]
    for o in b.objects: o is not None and o.type == 'MESH' and bpy.context.scene.collection.objects.link(o)
    print('hull parts', [o.name for o in b.objects if o])
if '--export' in A:                                                                               # Unreal keeps one set of point colours in 8 bits: colour ^ (1 / 2.2), a = gold leaf; wear and shade go into a second uv set
    for o in objs:
        me = o.data; n = len(me.vertices); L = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', L); p, x = np.empty(n * 4, np.float32), np.empty(n * 4, np.float32); me.color_attributes['paint'].data.foreach_get('color', p); me.color_attributes['extra'].data.foreach_get('color', x); p, x = p.reshape(-1, 4), x.reshape(-1, 4); me.uv_layers.new(name='wear_shade').data.foreach_set('uv', x[L, :2].astype(np.float32).ravel()); p[:, :3] = np.clip(p[:, :3], 0, 1) ** (1 / 2.2); me.color_attributes['paint'].data.foreach_set('color', p.ravel()); me.color_attributes.remove(me.color_attributes['extra'])
    [o.select_set(o in objs) for o in bpy.context.scene.objects]; bpy.ops.export_scene.fbx(filepath=str(O / 'dragon.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR')
'--no-pictures' in A or pictures()
