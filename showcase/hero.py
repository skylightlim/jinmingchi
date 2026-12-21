# 展示镜头用的「近景主角」：同一套 realhuman 管线，但不减面、零件不合并，上衣是单层布（留给布料模拟），存 showcase/hero.blend。
# 用法（在项目根目录）：blender -b --factory-startup -P showcase/hero.py
import bpy, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'blender'))
import realhuman as H, figures as F

F.DECIMATE = 1.0
F.lods = lambda rig, parts, name: []
H.keep_face_loops = lambda *a, **k: 0
_shell = H.shell
def shell(body, keep, name, offset, mats, thick=0.003, **kw):
    return _shell(body, keep, name, offset, mats, thick=0 if name == 'Tunic' else thick, **kw)   # 上衣不加厚：模拟完再加
H.shell = shell
def finish(rig, parts, name, ratio=1.0):
    for o in parts:
        mw = o.matrix_world.copy(); o.parent = rig; o.matrix_world = mw
        if o.type == 'MESH' and not any(m.type == 'ARMATURE' for m in o.modifiers):
            md = o.modifiers.new('rig', 'ARMATURE'); md.object = rig
        o['figure'] = name; o.name = f'{name}.{o.name}'   # 改名：下一个人物再载入素材时，素材里的同名物体才不会变成 .001
    return max((o for o in parts if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
H.finish = finish

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.fps = F.FPS
M = H.materials()
r = F.rower(M); d = F.drummer(M); d.location = (0, 1.6, 0)
for o in bpy.data.objects:
    if o.type == 'MESH': print('PART', o.get('figure'), o.name, len(o.data.vertices), [m.name for m in o.data.materials][:3], [m.type for m in o.modifiers])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'showcase', 'hero.blend'))
print('SAVED hero.blend')
