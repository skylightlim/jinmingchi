# 单独调候场长袍、长裙的布料参数（crowd.py 的 CLOTH），不用每次整个重建（整个看客重建约半小时）：
#   1. 存下烘布料之前的场景（只做这两种人，导出 models/crowd_test.glb，不动 crowd.glb）：
#        CLOTH_SAVE=/tmp/jmc-cloth/pre CROWD_KINDS=Scholar,Lady blender -b -noaudio --factory-startup --python-exit-code 1 -P blender/build.py -- crowd
#   2. 换参数烘几个动作，打印布钻进腿里最深多少，再从侧面、正面各渲 4 帧（PNG 存在 .blend 旁边）：
#        blender -b /tmp/jmc-cloth/pre.Lady.blend -noaudio --python-exit-code 1 -P blender/cloth_debug.py -- Lady Walk,Pose tension=60 bend=20.0
#   参数名见 crowd.py 的 CLOTH；带小数点的按小数读。满意了把数改进 CLOTH，再 npm run models -- -- crowd
import bpy, sys, os, pickle, math, time
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crowd
argv = sys.argv[sys.argv.index('--') + 1:]
kind, clips = argv[0], argv[1].split(',')
for kv in argv[2:]:
    k, v = kv.split('='); crowd.CLOTH[k] = float(v) if '.' in v else int(v)
base = os.path.splitext(bpy.data.filepath)[0]   # …/pre.Lady
crowd.SKIRT[kind] = pickle.load(open(base + '.pkl', 'rb'))
rig = bpy.data.objects[kind + 'Rig']; S = crowd.SKIRT[kind]
stats = {}
def probe(name, f, co, Mw):
    # 布的顶点钻进腿碰撞体多深（腿按当前姿势的骨头算锥台）
    P = np.array([tuple(Mw @ Vector(c)) for c in co]); worst = 0.0
    for n, (r0, r1) in S['legs'].items():
        pb = rig.pose.bones[n]; h = np.array(rig.matrix_world @ pb.head); t = np.array(rig.matrix_world @ pb.tail); d = t - h; L = np.linalg.norm(d); d /= L
        tt = np.clip((P - h) @ d / L, 0, 1); q = h + np.outer(tt * L, d); dist = np.linalg.norm(P - q, axis=1); r = r0 + (r1 - r0) * tt
        worst = max(worst, float((r - dist).max()))
    s = stats.setdefault(name, [0.0, 0]); s[0] = max(s[0], worst); s[1] += 1
t0 = time.time()
crowd.cloth_bake(kind, rig, [f'{kind}.{c}' for c in clips], probe=probe)
print('PENETRATION', {k: f'{v[0]*100:.1f} cm over {v[1]} frames' for k, v in stats.items()}, f'{time.time()-t0:.0f}s', crowd.CLOTH, flush=True)
# 渲染：侧面、正面，各取 4 帧
sc = bpy.context.scene; ad = rig.animation_data
for o in bpy.data.objects:
    if o.type == 'MESH': o.hide_render = o.name != kind
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.0
sc.render.engine = 'BLENDER_WORKBENCH'; sc.render.resolution_x = sc.render.resolution_y = 480; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
tag = argv[2:] and '_'.join(a.replace('=', '') for a in argv[2:]) or 'base'
for c in clips:
    act = bpy.data.actions[f'{kind}.{c}']
    for tr in ad.nla_tracks: tr.mute = True
    ad.action = act; N = int(act.frame_range[1])
    for view, loc, rot in (('side', (0, -4, 0.9), (math.pi / 2, 0, 0)), ('front', (4, 0, 0.9), (math.pi / 2, 0, math.pi / 2))):
        cam.location = loc; cam.rotation_euler = rot
        for i in range(4):
            sc.frame_set(int(N * i / 4)); sc.render.filepath = f'{base}_{c}_{view}_{i}_{tag}.png'; bpy.ops.render.render(write_still=True)
    ad.action = None
print('RENDERED', os.path.dirname(base), flush=True)
