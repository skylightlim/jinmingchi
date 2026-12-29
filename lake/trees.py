# trees.py (PLANTS=<folder with the glTF files> blender -b -P lake/trees.py -- <group>): the free trees of Poly Haven (CC0) made light enough: out/tree_big.fbx (jacaranda, 17 m, stands for the rain trees at the lake; 3.9 million triangles made about .7), out/tree_small.fbx, out/bush.fbx (seven sizes), out/fern.fbx. Material slots keep Poly Haven's names; their pictures (cut-out in *_alpha_2k.png) lie in plants/<name>/textures.
import bpy, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True); FROM = os.environ.get('PLANTS', os.path.join(HERE, 'plants')); T0 = time.time()
GROUP = dict(tree_big=('jacaranda_tree', dict(leaves=.22, branches=.13, trunk=.12)), tree_small=('tree_small_02', dict(leaves=.16, branches=.35, trunk=.5)), bush=('searsia_lucida', {}), fern=('fern_02', {}))
for name in sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else GROUP:
    n, less = GROUP[name]; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; bpy.ops.import_scene.gltf(filepath=os.path.join(FROM, n, n + '.gltf')); L = [o for o in bpy.data.objects if o.type == 'MESH']; bpy.ops.object.select_all(action='DESELECT')
    for o in L: o.data.transform(o.matrix_world); o.parent = None; o.matrix_world.identity(); [o.data.color_attributes.remove(c) for c in list(o.data.color_attributes)]
    if less:
        o = L[0]; o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.mesh.separate(type='MATERIAL'); P = list(bpy.context.selected_objects)
        for p in P: m = p.data.materials[0].name; k = next(v for q, v in less.items() if q in m); d = p.modifiers.new('less', 'DECIMATE'); d.ratio = k; bpy.context.view_layer.objects.active = p; a = len(p.data.polygons); bpy.ops.object.modifier_apply(modifier='less'); print(m, a, '->', len(p.data.polygons), f'{time.time() - T0:.0f} s')
        bpy.context.view_layer.objects.active = P[0]; bpy.ops.object.join(); L = [P[0]]
    L.sort(key=lambda o: -len(o.data.polygons)); bpy.ops.object.select_all(action='DESELECT')
    for i, o in enumerate(L): o.name = o.data.name = f'{name}_{i}'; o.select_set(True); lo = min(v[2] for v in o.bound_box); x, y = (sum(v[i] for v in o.bound_box) / 8 for i in (0, 1)); not less and o.data.transform(__import__('mathutils').Matrix.Translation((-x, -y, 0)))
    bpy.context.view_layer.objects.active = L[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False); print(name, [(o.name, len(o.data.polygons), [round(v, 1) for v in o.dimensions], [m.name for m in o.data.materials]) for o in L], f'{time.time() - T0:.0f} s')
