# ground.py: new ground and grass (lake/out/land.fbx, country.fbx, grass.bin) into the saved map /Game/Game/Lake, everything else stays: a minute or two instead of the ten of stage.py's "map".
# out/ground.json {"only": "colour"}: only the two materials again, the map stays. {"only": "leaves"}: only how much the leaves shine (GLINT in lake.py), nothing is built again. {"moved": [[x, z, by], ...]}: houses and stalls that go up or down with the ground (game metres; from places.json before and after)
exec(compile(open(os.path.join(HERE, 'jobs', 'stage.py')).read().split('\ndef work():')[0], 'stage.py', 'exec'), globals())
def work():
    J = json.load(open(os.path.join(OUT, 'ground.json')))
    if J.get('only') == 'leaves':
        for n in ('M_TreeLeaf', 'M_SmallLeaf', 'M_BushLeaf', 'M_Fern', 'M_PalmLeaf', 'M_BambooLeaf'):
            m = unreal.load_asset(f'/Game/Lake/{n}'); P = unreal.MaterialProperty.MP_SPECULAR
            if m is None: raise RuntimeError('no material ' + n)
            e = MEL.get_material_property_input_node(m, P); was = e.get_editor_property('r') if isinstance(e, unreal.MaterialExpressionConstant) else None
            if e is not None and was is None: raise RuntimeError(f'{n}: its shine is no plain number')
            e = e or MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 800); e.set_editor_property('r', dict_['GLINT']); ok = MEL.connect_material_property(e, '', P); MEL.recompile_material(m); say(n, 'shine', was, '->', dict_['GLINT'], ok, LIB.save_loaded_asset(m)); yield 5
        say('ground done'); return
    if J.get('only') == 'colour': dict_['on']('/Game/Lake', dict_['LK']); dict_['land'](); yield 5; dict_['lawn'](); yield 5; say('ground done'); return
    ED = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); lk = dict_; ok = ED.load_level(f'{GAME}/Lake'); w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name(); say('map open', ok, w)
    if not ok or not w.startswith(f'{GAME}/Lake'): raise RuntimeError('the map is not open')
    yield 30; lk['on']('/Game/Lake', lk['LK']); G = lk['meshes']('land') + lk['meshes']('country'); P = lk['meshes']('grass'); say('meshes', [x.get_path_name() for x in G], len(P))
    if len(G) != 2 or len(P) != 5: raise RuntimeError('meshes are missing')
    [(x.set_material(0, unreal.load_asset(f'/Game/Lake/{n}')), LIB.save_loaded_asset(x)) for L, n in ((G, 'M_Land'), (P, 'M_Lawn')) for x in L if x.get_material(0) is None or x.get_material(0).get_name() != n]; ground, lawn_, moved, all_ = [], [], 0, A.get_all_level_actors()
    for a in all_:
        C = a.get_components_by_class(unreal.StaticMeshComponent); M = [c.static_mesh.get_path_name() if c.static_mesh else '' for c in C]
        if isinstance(a, unreal.StaticMeshActor) and (M == [''] or any(q in M[0] for q in ('/Land_', '/Country_'))): ground.append(a)
        elif any('/Grass_' in m for m in M): lawn_.append(a)
        elif any(q in m for m in M for q in ('/Stalls_', '/Shops_')):
            v = a.get_actor_location()
            for x, z, by in J.get('moved', []):
                if abs(v.x - x * 100) < 2 and abs(v.y - z * 100) < 2: a.set_actor_location(V(v.x, v.y, v.z + by * 100), False, False); moved += 1; break
    say('actors', len(all_), 'old ground', len(ground), 'old lawn', len(lawn_), 'moved', moved)
    if len(ground) != 2 or not lawn_: raise RuntimeError('this is not what the map should hold; nothing changed')
    [A.destroy_actor(a) for a in ground + lawn_]; [A.spawn_actor_from_object(x, V(0, 0, 0)) for x in G]; lk['many'](P, os.path.join(lk['LK'], 'out/grass.bin'), shadow=False); yield 10; say('map saved', keep_map(), 'actors', len(A.get_all_level_actors())); yield 5; say('ground done')
