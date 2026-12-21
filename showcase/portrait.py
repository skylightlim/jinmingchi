# 正脸样张（量脸用）：blender -b showcase/hero.blend -P showcase/portrait.py -- <0|1 改脸> <输出.png> [figure]
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
import face
a = sys.argv[sys.argv.index('--') + 1:]
fig = a[2] if len(a) > 2 else 'Rower'
parts = [o for o in bpy.data.objects if o.get('figure') == fig]
for r in bpy.data.objects:
    if r.type == 'ARMATURE': r.data.pose_position = 'REST'
bpy.context.view_layer.update()
if a[0] == '1': face.reface(parts)
for o in bpy.data.objects:
    if o.type == 'MESH' and o not in parts: o.hide_render = True
eyes = [o for o in parts if '.eye.' in o.name]; c, w = face.frame(eyes)
sc = bpy.context.scene
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = c + Vector((0.75, 0, -0.035)); cam.rotation_euler = (Vector((-1, 0, 0.0))).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 100
li = bpy.data.objects.new('L', bpy.data.lights.new('L', 'AREA')); sc.collection.objects.link(li); li.data.size = 0.8; li.data.energy = 14
li.location = c + Vector((0.8, 0.25, 0.35)); li.rotation_euler = (c - li.location).to_track_quat('-Z', 'Y').to_euler()
wd = bpy.data.worlds.new('W'); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes['Background'].inputs[0].default_value = (0.22, 0.22, 0.23, 1)
for m in bpy.data.materials:
    if m.name.startswith('Skin') and m.node_tree:
        b = m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (0.79, 0.56, 0.44, 1); b.inputs['Subsurface Weight'].default_value = 1.0; b.inputs['Subsurface Scale'].default_value = 0.006
sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for d in pr.devices: d.use = d.type == 'OPTIX'
sc.cycles.device = 'GPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = 720; sc.render.filepath = os.path.abspath(a[1]); sc.view_settings.view_transform = 'Standard'
bpy.ops.render.render(write_still=True); print('PORTRAIT', a[1])
