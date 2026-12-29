# old.py (blender -b -P lake/old.py -- stalls|shops): stalls and shops of the old game (../jinmingchi/unreal/Import/Mesh/*.glb, copied to lake/old on the 5060) as out/stalls.fbx, out/shops.fbx: one object each, material slots keep their names (M_Wood, M_SilkRed ...), UVs in metres where a model has none.
import bpy, glob, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from net import save; what = sys.argv[-1]; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; L = []
for f in sorted(glob.glob(os.path.join(os.environ.get('OLD', os.path.join(HERE, 'old')), {'stalls': 'Stall', 'shops': 'Shop'}[what] + '*.glb'))):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f); N = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in N: m = o.matrix_world.copy(); o.parent = None; o.data.transform(m); o.matrix_world.identity()
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in N]; bpy.context.view_layer.objects.active = N[0]; len(N) > 1 and bpy.ops.object.join(); o = N[0]; o.name = o.data.name = os.path.basename(f)[:-4]
    for m in o.data.materials: m.name = m.name.split('.')[0]
    if not o.data.uv_layers: print('no uv', o.name)
    L.append(o)
for i in range(len(L)):          # the same material came in once for every file
    for s in L[i].material_slots: b = s.material.name.split('.')[0]; s.material = bpy.data.materials.get(b) or s.material
save(os.path.join(HERE, 'out', what + '.fbx'), L)
