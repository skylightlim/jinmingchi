# lods.py: simpler versions of the many-sided things that Nanite does not draw (they bend in the wind), for far away only (30 Dec): one lantern has 37,000 triangles and there are more than a hundred. Close up nothing changes: version 0 stays as it is. The game lets the graphics card choose lantern by lantern (JmcScreen.cpp, bUseGpuLodSelection).
# out/lods.json {"look": true}: only count. Run again after `track`, `glow` or `chime` made a mesh new. No graphics needed.
PLAN = {          # part of the triangles, from this size in the picture on (1 = as high as the picture): 0.12 is a lantern 16 m away
    '/Game/Track': {'lantern_body': ((.25, .12), (.07, .05), (.02, .022)), 'lantern_tassel': ((.25, .10), (.07, .04), (.02, .016))},
    '/Game/Chime': {'chime_tassel': ((.25, .30), (.06, .10))},
    '/Game/Boat': {'flag_cloth': ((.25, .16), (.06, .06)), 'flag_gilt': ((.25, .18), (.06, .07)), 'flag_pole': ((.25, .2), (.06, .08)), 'flag_cord': ((.25, .06), (.06, .02))}}
def work():
    f = os.path.join(OUT, 'lods.json'); look = os.path.exists(f) and json.load(open(f)).get('look'); E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); LIB_ = unreal.EditorAssetLibrary
    for folder, by in PLAN.items():
        for p in LIB_.list_assets(folder):
            n = p.split('/')[-1].split('.')[0]
            if n not in by: continue
            x = unreal.load_asset(p)
            if not isinstance(x, unreal.StaticMesh): continue
            if not look:
                s = [unreal.StaticMeshReductionSettings(percent_triangles=1., screen_size=1.)] + [unreal.StaticMeshReductionSettings(percent_triangles=a, screen_size=b) for a, b in by[n]]
                E.set_lods(x, unreal.StaticMeshReductionOptions(auto_compute_lod_screen_size=False, reduction_settings=s)); yield 5; LIB_.save_loaded_asset(x)
            k = x.get_num_lods(); say('versions', p.split('.')[0], [x.get_num_triangles(i) for i in range(k)], [round(v, 3) for v in E.get_lod_screen_sizes(x)], [x.get_num_sections(i) for i in range(k)]); yield 2
    for d in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_paths(['/Game/Lake'], True):
        if str(d.asset_class_path.asset_name) == 'StaticMesh':
            x = d.get_asset(); t = x.get_num_triangles(0)
            if t > 3000 and not x.get_editor_property('nanite_settings').get_editor_property('enabled'): say('no Nanite', str(d.package_name), t, 'versions', x.get_num_lods())
    say('lods done', memory())
