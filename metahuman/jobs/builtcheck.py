# builtcheck.py: why the assembled men (/Game/Built) look softer than the approved ones (28 Dec: grey flat eyebrows, blurred pores): prints the settings of the eyebrow, beard and hair materials and the sizes of the face's pictures, photographs one man with every picture fully loaded. out/builtcheck.json {"who": "MixC", "try": [{"name": "dense", "set": {"OpacityNear": 2}, "hide": false}]} (brow settings, not saved)
import json
def work():
    J = json.load(open(os.path.join(OUT, 'builtcheck.json'))); n = J['who']; L = unreal.MaterialEditingLibrary
    for p in sorted(LIB.list_assets(f'/Game/Built/{n}')):
        a = unreal.load_asset(p.split('.')[0])
        if isinstance(a, unreal.MaterialInstanceConstant) and any(q in a.get_name() for q in ('Eyebrow', 'Hair', 'Beard', 'Goatee', 'Mustache')):
            say('MATERIAL', a.get_name(), 'from', a.get_editor_property('parent').get_name()); say('   numbers', {str(k): round(L.get_material_instance_scalar_parameter_value(a, k), 3) for k in L.get_scalar_parameter_names(a)}); say('   colours', {str(k): [round(c, 3) for c in L.get_material_instance_vector_parameter_value(a, k).to_tuple()] for k in L.get_vector_parameter_names(a)}); say('   switches', {str(k): L.get_material_instance_static_switch_parameter_value(a, k) for k in L.get_static_switch_parameter_names(a)}); say('   pictures', {str(k): getattr(L.get_material_instance_texture_parameter_value(a, k), 'get_name', lambda: None)() for k in L.get_texture_parameter_names(a)})
        elif isinstance(a, unreal.GroomAsset):
            say('GROOM', a.get_name(), 'versions', [str(q.get_editor_property('lo_ds'))[:600] for q in a.get_editor_property('hair_groups_lod')][:1])
        elif isinstance(a, unreal.Texture2D): say('PICTURE', a.get_name(), a.blueprint_get_size_x(), 'limit', a.get_editor_property('max_texture_size'), 'smaller by', a.get_editor_property('lod_bias'), a.get_editor_property('lod_group'))
    bp = next(p for p in LIB.list_assets(f'/Game/Built/{n}') if p.split('/')[-1].startswith('BP_')); a = A.spawn_actor_from_class(LIB.load_blueprint_class(bp.split('.')[0]), V(0, 0, 0), Rt(0, 0, 0)); yield 60
    for c in a.get_components_by_class(unreal.ActorComponent):
        if 'LODSync' in c.get_class().get_name(): c.set_editor_property('forced_lod', 0)
    [unreal.SystemLibrary.execute_console_command(None, q) for q in ('r.TextureStreaming 0', 'r.Streaming.PoolSize 4000')]; yield 200          # else the skin's pictures arrive late and the pores look blurred
    M = [x for x in (unreal.load_asset(p.split('.')[0]) for p in LIB.list_assets(f'/Game/Built/{n}')) if isinstance(x, unreal.MaterialInstanceConstant) and 'Eyebrows' in x.get_name()]; G = [c for c in a.get_components_by_class(unreal.GroomComponent)]; say('hair parts', [(c.get_name(), [getattr(m, 'get_name', lambda: None)() for m in c.get_materials()]) for c in G])
    if J.get('face'):          # the skin's saved materials (in the level they are runtime copies without a readable parent) and the skin picture itself: the patch under the eyebrows, 28 Dec pale grey instead of dark brown
        for p in sorted(LIB.list_assets(f'/Game/Built/{n}')):
            m = unreal.load_asset(p.split('.')[0])
            if isinstance(m, unreal.MaterialInstanceConstant) and 'Face_Skin' in m.get_name():
                say('SKIN', m.get_name(), 'from', m.get_editor_property('parent').get_path_name()); say('   numbers', {str(k): round(L.get_material_instance_scalar_parameter_value(m, k), 3) for k in L.get_scalar_parameter_names(m)}); say('   colours', {str(k): [round(v, 3) for v in L.get_material_instance_vector_parameter_value(m, k).to_tuple()] for k in L.get_vector_parameter_names(m)})
                say('   pictures', {str(k): getattr(L.get_material_instance_texture_parameter_value(m, k), 'get_name', lambda: None)() for k in L.get_texture_parameter_names(m)}); say('   switches', {str(k): L.get_material_instance_static_switch_parameter_value(m, k) for k in L.get_static_switch_parameter_names(m)})
            elif isinstance(m, unreal.Texture2D) and m.get_name() in ('T_Head_LOD1_BC', 'T_Head_LOD3_BC'):
                t = unreal.AssetExportTask(); [t.set_editor_property(k, v) for k, v in dict(object=m, filename=os.path.join(OUT, f'check_{n}_{m.get_name()}.png'), automated=True, prompt=False, replace_identical=True, exporter=unreal.TextureExporterPNG()).items()]; say('PICTURE', m.get_name(), 'saved', unreal.Exporter.run_asset_export_task(t), list(t.errors))
    for t in J.get('try', ()):          # nothing is saved
        for m in M: [L.set_material_instance_scalar_parameter_value(m, k, v) for k, v in t.get('set', {}).items()]; L.update_material_instance(m)
        for c in G:
            if 'brow' in c.get_name().lower(): c.set_visibility(not t.get('hide', False))
        yield 150; yield from picture(face_of(a), t.get('dist', 60), 38, f"check_{n}_{t['name']}.png", 4, t.get('fov', 22), 900, 1125, 60)
    say('check done', memory())
