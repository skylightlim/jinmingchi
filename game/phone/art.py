"""art.py: the approved models as cut-out pictures for the phone page, all in the same lantern light: warm from the upper left, night blue from behind.
Run: blender -b --factory-startup -t 6 -P game/phone/art.py -- <folder> [paddle drum bell canopy heart red green gold] [--scale 1] [--samples 96]     then game/phone/art.sh <folder>
Every camera is parallel and straight on, so the parts of the chime fit together again: what a picture covers (metres) is written to <folder>/sizes.json, with the place of the hinge."""
import bpy, json, math, sys
import numpy as np
from pathlib import Path
from mathutils import Vector
R = Path(__file__).resolve().parents[2]; A = sys.argv[sys.argv.index('--') + 1:]; OUT = Path(A[0]).resolve(); opt = lambda k, d: float(A[A.index(k) + 1]) if k in A else d
WANT = [a for a in A[1:] if a.isalpha()] or 'paddle drum bell canopy heart pole red green gold'.split(); SCALE, SAMPLES = opt('--scale', 1), int(opt('--samples', 96)); sizes = {}


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(blend, names):
    with bpy.data.libraries.load(str(R / blend)) as (a, b): b.objects = [x for x in a.objects if any(x.startswith(n) for n in names)]
    [bpy.context.scene.collection.objects.link(o) for o in b.objects]; return b.objects


def picture(name, look, up, box, px, hinge=(0, 0), power=1., blue=1., side=1, sky=(.16, .22, .34)):
    """look: which way the camera looks; up: what is up in the picture; box: (left, right, bottom, top) in metres in the picture; px: pixels per metre"""
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True; sc.render.film_transparent = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    try: p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'CUDA'; p.get_devices(); [setattr(d, 'use', d.type == 'CUDA') for d in p.devices]; sc.cycles.device = 'GPU'
    except Exception as e: print('no graphics card:', e)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs[0].default_value = (*sky, 1); b.inputs[1].default_value = .55
    f = Vector(look).normalized(); u = Vector(up).normalized(); r = f.cross(u); mid = r * (box[0] + box[1]) / 2 + u * (box[2] + box[3]) / 2; W, H = box[1] - box[0], box[3] - box[2]; big = max(W, H)
    def lamp(at, e, size, col): d = bpy.data.lights.new('l', 'AREA'); d.energy = e * power * big ** 2; d.size = size * big; d.color = col; o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); q = mid + (r * at[0] + u * at[1] - f * at[2]) * big; o.location = q; o.rotation_euler = (mid - q).to_track_quat('-Z', 'Y').to_euler()
    lamp((-1.1 * side, 1.0, 1.5), 95, .7, (1, .70, .40)); lamp((1.4 * side, .1, .9), 16 * blue, 1.2, (.45, .62, 1)); lamp((.7 * side, .9, -1.3), 60 * blue, .9, (.55, .72, 1)); lamp((-.5 * side, -1.2, .8), 12, .9, (1, .55, .25))
    c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = big; c.clip_end = 100; o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; o.location = mid - f * 10
    from mathutils import Matrix
    o.rotation_euler = Matrix((r, u, -f)).transposed().to_euler(); s = px * SCALE; sc.render.resolution_x, sc.render.resolution_y = round(W * s), round(H * s); sc.render.filepath = str(OUT / f'{name}.png'); bpy.ops.render.render(write_still=True)
    sizes[name] = dict(width=W, height=H, hinge=[(hinge[0] - box[0]) / W, (box[3] - hinge[1]) / H])


def chime(part):
    code = (R / 'chime/chime.py').read_text().split("\nif __name__ == '__main__':")[0]; g = {'__file__': str(R / 'chime/chime.py'), '__name__': 'chime'}; sys.path.insert(0, str(R / 'chime')); exec(compile(code, 'chime.py', 'exec'), g)
    if part == 'bell': g['bell'](); g['ball']()
    elif part == 'canopy': g['hang'](); g['canopy']()
    else: g['shaft'](); g['tablet'](); g['tassel']()
    M = g['objects'](); L = {n: (m, up, p, t) for n, m, up, p, t in g['layout']()}
    def at(n): m, up, p, t = L[n]; return (at(up) if up else Vector()) + Vector(p) / 100
    base = dict(bell='bell0', canopy='canopy', heart='rod')[part]; zero = at(base); used = dict(bell=['bell0', 'ball0'], canopy=['hang', 'canopy'], heart=['rod', 'tablet', 'tassel'])[part]
    for n in used: o = M[L[n][0]]; o.location = at(n) - zero; o.rotation_euler[2] = math.radians(14 if part == 'canopy' else 0)
    return zero


def flag(team):
    """the cloth of flag.py in a light breeze, alone: the pole is drawn by the page"""
    code = (R / 'boat/flag.py').read_text().split("\nbuild(); '--no-pictures'")[0]; g = {'__file__': str(R / 'boat/flag.py'), '__name__': 'flag'}; old = sys.argv; sys.argv = ['x']; sys.path.insert(0, str(R / 'boat')); exec(compile(code, 'flag.py', 'exec'), g); sys.argv = old
    flat, tri, X, N_, m = g['silk'](); fresh(); frame = g['FRAMES'] + 20; o = g['sheet']('cloth', X[frame], flat, tri); mt = bpy.data.materials.new('silk'); mt.use_nodes = True; n, l = mt.node_tree.nodes, mt.node_tree.links; b = n['Principled BSDF']; T = g['T']
    uv, geo, sep, sub, com = (n.new('ShaderNode' + k) for k in ('UVMap', 'NewGeometry', 'SeparateXYZ', 'Math', 'CombineXYZ')); uv.uv_map = 'cloth'; sub.operation = 'MULTIPLY_ADD'; sub.inputs[1].default_value = -.5; l.new(uv.outputs[0], sep.inputs[0]); l.new(geo.outputs['Backfacing'], sub.inputs[0]); l.new(sep.outputs[1], sub.inputs[2]); l.new(sep.outputs[0], com.inputs[0]); l.new(sub.outputs[0], com.inputs[1])
    for k in ('colour', 'orm', 'normal'):
        q = n.new('ShaderNodeTexImage'); q.image = bpy.data.images.load(str(T / f'flag/flag_{team}_{k}.png')); l.new(com.outputs[0], q.inputs[0])
        if k == 'colour': l.new(q.outputs[0], b.inputs['Base Color']); continue
        q.image.colorspace_settings.name = 'Non-Color'
        if k == 'orm': w = n.new('ShaderNodeSeparateColor'); l.new(q.outputs[0], w.inputs[0]); l.new(w.outputs[1], b.inputs['Roughness']); l.new(w.outputs[2], b.inputs['Metallic'])
        else: w = n.new('ShaderNodeNormalMap'); w.uv_map = 'cloth'; l.new(q.outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal'])
    b.inputs['Transmission Weight'].default_value = 0; o.data.materials.append(mt); v = np.array([o.matrix_world @ q.co for q in o.data.vertices]); return v.min(0), v.max(0)


for k in WANT:
    fresh()
    if k == 'paddle': load('boat/out/paddle.blend', ['paddle']); picture(k, (0, 1, 0), (0, 0, -1), (-.105, .105, -1.185, .03), 1350, blue=.12, sky=(.24, .2, .17))
    elif k == 'drum': load('boat/out/drum.blend', ['drum_body', 'drum_nails', 'drum_plates', 'drum_rings', 'drum_skin_top']); picture(k, (0, 0, -1), (0, 1, 0), (-.335, .335, -.335, .335), 1450, power=.72, blue=.1, sky=(.24, .2, .17))
    elif k == 'pole': load('boat/out/flag.blend', ['flag_']); picture(k, (0, -1, 0), (0, 0, 1), (5.22, 5.38, 1.9, 3.43), 560, side=-1, power=1.2)          # its lower end is stretched down by the page
    elif k in ('bell', 'canopy', 'heart'): chime(k); lo, hi = (np.array([[f(c[i] for o in bpy.data.objects if o.type == 'MESH' for c in [o.matrix_world @ Vector(q) for q in o.bound_box]) for i in range(3)] for f in (min, max)]) if not bpy.context.view_layer.update() else 0); picture(k, (0, 1, 0), (0, 0, 1), (lo[0] - .01, hi[0] + .01, lo[2] - .01, hi[2] + .01), 700, power=1.1)
    else: lo, hi = flag(k); picture(k, (0, -1, 0), (0, 0, 1), (-hi[0] - .01, -lo[0] + .01, lo[2] - .01, hi[2] + .01), 830, power=.75, side=-1)
f = OUT / 'sizes.json'; f.write_text(json.dumps({**(json.loads(f.read_text()) if f.exists() else {}), **sizes}, indent=1, default=float)); print(json.dumps(sizes, default=float))
