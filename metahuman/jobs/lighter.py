# lighter.py: gives the moving outfits (jobs/moving.py) their lighter versions for men who are farther away (clothes/row_lods.py, row_lods_fbx.py), and photographs them side by side. With graphics.
# out/lighter.json: {"runs": ["Kelvin_Loop", ...], "make": true, "look": ["Kelvin_Loop", phase, [distance, ...]]}: pictures out/lighter_<run>_<distance>_<version>.png
import json
GO = '/Game/Moving'; SIZES = [1.0, .80, .40, .16]          # part of the screen's height the outfit's sphere fills: about 5, 10 and 25 m away with a 60 degree lens; there a version is off by about one pixel
def mesh(run): return unreal.load_asset(f'{GO}/{run}/{run}')
def work():
    J = json.load(open(os.path.join(OUT, 'lighter.json'))); E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); D = os.path.abspath(os.path.join(HERE, '../clothes/out/row'))
    for run in J['runs'] if J.get('make', True) else ():
        m = mesh(run); slots = [str(s.get_editor_property('material_slot_name')) for s in m.get_editor_property('static_materials')]; mats = [m.get_material(i) for i in range(len(slots))]
        for l in (1, 2, 3):
            got = E.import_lod(m, l, f'{D}/{run}_lod{l}.fbx'); b = E.get_lod_build_settings(m, l); [b.set_editor_property(k, v) for k, v in dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False).items()]; E.set_lod_build_settings(m, l, b); yield 2
            if got != l: raise RuntimeError(f'{run}: version {l} was not taken ({got})')
        after = m.get_editor_property('static_materials')
        if [str(s.get_editor_property('material_slot_name')) for s in after][:len(slots)] != slots or len(after) != len(slots): say('NOT the same slots', run, len(slots), len(after))
        [m.set_material(i, x) for i, x in enumerate(mats) if m.get_material(i) != x]; E.set_lod_screen_sizes(m, SIZES); LIB.save_loaded_asset(m); say(run, 'triangles', [m.get_num_triangles(l) for l in range(m.get_num_lods())], 'uv sets', [E.get_num_uv_channels(m, l) for l in range(m.get_num_lods())], 'sizes', [round(s, 2) for s in E.get_lod_screen_sizes(m)], memory()); yield tidy()
    if J.get('look'):
        run, p, far = J['look']; m = mesh(run); [say('version', l, {k: E.get_lod_build_settings(m, l).get_editor_property(k) for k in ('use_full_precision_u_vs', 'recompute_normals', 'remove_degenerates', 'generate_lightmap_u_vs')}) for l in range(m.get_num_lods())]; a = A.spawn_actor_from_object(m, V(0, 0, 40)); c = a.static_mesh_component; c.set_mobility(unreal.ComponentMobility.MOVABLE); [c.set_custom_primitive_data_float(i, p) for i in (0, 1)]          # one after the other in the same place, the same view
        for d in far:
            for l in range(m.get_num_lods()): c.set_forced_lod_model(l + 1); yield from picture(V(0, 25, 85), d, 25, f'lighter_{run}_{d}_{l}.png', 60, 2 * math.degrees(math.atan(85 / d)), 1000, 1000, 12)
        A.destroy_actor(a)
    say('lighter done', memory())
