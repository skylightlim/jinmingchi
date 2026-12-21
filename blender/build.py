# 用法：blender -b --factory-startup -P blender/build.py -- [boat figures env crowd] [--preview]
# 每个资源：清空场景 → 建模 → 存 models/src/<名>.blend（可在 Blender 里打开改）→ 导出 models/<名>.glb
import bpy, sys, os, math
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE); OUT = os.path.join(ROOT, 'models'); SRC = os.path.join(OUT, 'src'); PRE = os.path.join(OUT, 'preview')
for d in (OUT, SRC, PRE): os.makedirs(d, exist_ok=True)
import importlib, lib, human, anatomy, realhuman, boat, figures, sky, detail, env, crowd
for m in (lib, human, anatomy, realhuman, boat, figures, sky, detail, env, crowd): importlib.reload(m)

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
want = [a for a in args if not a.startswith('--')] or ['boat', 'figures', 'env', 'crowd']
PREVIEW = '--preview' in args

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'

def cap_images(maxpx=1024):
    """导出前：照片贴图（JPEG）缩到 maxpx 以内、按用途重存（颜色 q85，法线 q90），缓存在 tex/cache/out/；
    生成的贴图（色板、旗面）不动。导出器对没改过的 JPEG 原样拷字节，所以这里存成什么样，GLB 里就是什么样。"""
    out_dir = os.path.join(HERE, 'tex', 'cache', 'out'); os.makedirs(out_dir, exist_ok=True)
    for im in list(bpy.data.images):
        if im.source != 'FILE' or im.packed_file or not im.users: continue
        path = os.path.normpath(bpy.path.abspath(im.filepath))
        if os.path.dirname(path) == out_dir: continue
        if not path.lower().endswith(('.jpg', '.jpeg')) and not (path.lower().endswith('.png') and im.colorspace_settings.name == 'Non-Color'): continue   # 法线 PNG 也转 JPEG；带透明的颜色 PNG 不动
        w, h = im.size; k = maxpx / max(w, h) if max(w, h) > maxpx * 1.1 else 1.0; w2, h2 = max(1, round(w * k)), max(1, round(h * k))   # 1026 这种差一点的不缩（缩 0.2% 只会糊）
        q = 90 if im.colorspace_settings.name == 'Non-Color' else 85
        out = os.path.join(out_dir, f'{os.path.splitext(os.path.basename(path))[0]}_{w2}q{q}.jpg')
        if not os.path.exists(out):
            import numpy as np
            src = bpy.data.images.load(path); px = np.empty(w * h * 4, np.float32); src.pixels.foreach_get(px)   # 读一遍像素才真正载入
            tmp = bpy.data.images.new('tmp_cap', w, h); tmp.pixels.foreach_set(px)
            if (w2, h2) != (w, h): tmp.scale(w2, h2)
            tmp.filepath_raw = out; tmp.file_format = 'JPEG'; tmp.save(quality=q)
            bpy.data.images.remove(tmp); bpy.data.images.remove(src)
        im.filepath = out; im.reload()
        print(f'TEX {os.path.basename(path)} {w}x{h} -> {w2}x{h2} q{q}: {os.path.getsize(path) // 1024} -> {os.path.getsize(out) // 1024} KB')

def export(name, extras=False, points=False):
    # 从其他 .blend 追加骨架时，Blender 会清除独立文本的假用户标记。
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and (ref := bpy.data.texts.get('anat_' + ob.name)):
            ref.use_fake_user = True
    cap_images()
    if points:   # 导出散点（星星）：别的网格里不能有散点
        n = sum(lib.purge_loose(o) for o in bpy.data.objects if o.type == 'MESH' and not o.get('points'))
        if n: print('LOOSE removed', n)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, name + '.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', export_yup=True, export_apply=True,
                              export_cameras=False, export_lights=False, export_extras=extras, export_image_format='AUTO', use_selection=False,
                              export_all_vertex_colors=False, use_mesh_vertices=points,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
    print('EXPORTED', name, os.path.getsize(os.path.join(OUT, name + '.glb')) // 1024, 'KB')

def preview(name, shots, setup=None):
    sc = bpy.context.scene
    eng = [e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'BLENDER_WORKBENCH') if e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys()]
    sc.render.engine = eng[0]; sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.render.film_transparent = False
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.05, 0.08, 0.15, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 3.0; sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    fill = bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'SUN')); sc.collection.objects.link(fill); fill.data.energy = 1.0; fill.rotation_euler = (math.radians(70), 0, math.radians(200)); fill.data.color = (0.6, 0.7, 1.0)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
    for i, (loc, target, lens) in enumerate(shots):
        if setup: setup(i)
        cam.location = loc; cam.data.lens = lens
        d = Vector(target) - cam.location
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(PRE, f'{name}-{i}.png'); bpy.ops.render.render(write_still=True)
    for o in (sun, fill, cam): bpy.data.objects.remove(o)

if 'boat' in want:
    reset(); boat.build(); export('boat')
    if PREVIEW: preview('boat', [((10, -9, 5), (0.5, 0, 0.8), 35), ((9.5, -3.2, 3.0), (6.9, 0, 2.2), 50), ((2, -3.5, 4.5), (2, 0, 0.3), 30)])
if 'figures' in want:
    reset(); figures.build(); export('figures')
    if PREVIEW:
        figures.preview_scene()
        P = figures.PREVIEW_POSES
        def setup(i): figures.set_pose(*P[i % len(P)])
        side = lambda off: ((0.35, -3.6 + off, 0.5), (0.35, off, 0.4), 45)
        three = lambda off: ((1.9, -1.6 + off, 0.95), (0.2, off, 0.4), 45)
        shots = [side(0) for _ in range(7)] + [three(0), three(0), three(1.6), three(1.6), ((-0.4, -3.4, 1.7), (-2.3, 0.4, 0.6), 35)]
        shots += [three(0) for _ in range(7)]
        preview('figures', shots, lambda i: setup(i if i < 12 else i - 12))
if 'env' in want:
    reset(); env.build(); export('env', points=True)
    if PREVIEW: preview('env', [((40, -40, 14), (100, 12, 2), 30), ((108, -18, 5), (130, 2, 5), 32), ((70, -26, 3), (100, 0, 3.5), 40)])
if 'crowd' in want:   # 候场时远岸的写实人群和小吃摊（开赛后网页整个藏起来）
    reset(); crowd.build(); export('crowd_test' if os.environ.get('CROWD_KINDS') else 'crowd', extras=True, points=True)
    if PREVIEW: preview('crowd', [((3, -6, 1.6), (3, 0, 1.0), 35), ((14, 6, 2.2), (14, 12, 1.2), 30), ((5, 7, 1.8), (5, 12, 1.0), 35)])
