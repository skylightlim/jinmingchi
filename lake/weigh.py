# weigh.py: how heavy the free trees are, by material, and how many separate leaves they have
import bpy, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
for n in ('jacaranda_tree', 'tree_small_02', 'searsia_lucida'):
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, 'plants', n, n + '.gltf'))
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        me = o.data; mi = np.empty(len(me.polygons), 'i'); me.polygons.foreach_get('material_index', mi); k = np.empty(len(me.loops), 'i'); me.loops.foreach_get('vertex_index', k); t = k.reshape(-1, 3); print(n, o.name, [round(v, 1) for v in o.dimensions], [(m.name, int((mi == i).sum()), int(len(np.unique(t[mi == i])))) for i, m in enumerate(me.materials)], 'uv', [u.name for u in me.uv_layers], 'root', [round(v, 2) for v in o.location])
