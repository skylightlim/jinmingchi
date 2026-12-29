"""row_lods_fbx.py: the lighter versions of row_lods.py as files for Unreal: clothes/out/row/<run>_lod1.fbx ... with the same three uv sets (weave, gold, the point's place in the pictures). Run: blender -b --factory-startup -t 4 -P clothes/row_lods_fbx.py -- Kelvin_Loop [...]"""
import bpy, sys; from pathlib import Path
import numpy as np
OUT = Path(__file__).resolve().parent / 'out/row'; WIDE = 4096
for run in sys.argv[sys.argv.index('--') + 1:]:
    pos = np.load(OUT / f'{run}_baked.npz')['pos']; Z = np.load(OUT / f'{run}_lods.npz'); mean = (pos.min(0) + pos.max(0)) / 2; count = len(mean); blocks = -(-count // WIDE); i = np.arange(count); spot = np.c_[(i % WIDE + .5) / WIDE, 1 - (i // WIDE + .5) / blocks]
    for l in range(1, sum(k.startswith('tri') for k in Z.files)):
        tri, name, uv, gold = (Z[f'{k}{l}'] for k in ('tri', 'name', 'uv', 'gold')); used, t = np.unique(tri, return_inverse=True); t = t.reshape(-1, 3); bpy.ops.wm.read_factory_settings(use_empty=True); n = f'{run}_lod{l}'; m = bpy.data.meshes.new(n); m.from_pydata((mean[used] / 100).tolist(), [], t.tolist()); assert len(m.polygons) == len(t); names = sorted(set(name.tolist())); [m.materials.append(bpy.data.materials.new(x)) for x in names]; m.polygons.foreach_set('material_index', np.searchsorted(np.array(names), name)); m.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
        for k, u in (('weave', uv), ('gold', gold), ('spot', spot[tri])): m.uv_layers.new(name=k).data.foreach_set('uv', u.astype(np.float32).ravel())
        o = bpy.data.objects.new(n, m); bpy.context.scene.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=str(OUT / f'{n}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False); print('LOD', n, len(t), 'triangles', len(used), 'points', len(names), 'slots')
