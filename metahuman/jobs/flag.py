# flag.py: brings the team flag (boat/flag.py) into Unreal: /Game/Boat/Flag_<hash> (pole, gilding, cords), /Game/Boat/Flagcloth/flag_cloth (the silk) and M_Flag with one instance for each team, and films it at the stern. With graphics; the hull and the dragon come from jobs/boat.py.
# The silk moves on the graphics card like the robes (jobs/moving.py). Custom primitive data: 0 = place in the 4 s loop, 1 = the same one picture earlier, 2 = wind (0 breeze, 1 racing).
# out/flag.json {"teams": ["red"], "make": true, "film": {"racing": [team, wind, [middle x, height, distance, turn, camera height, angle, width, height], [step, ...] or steps]}}: pictures out/film/Flag/<name>_<step>.png
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'boat.py')).read().split('\ndef work():')[0], 'boat.py', 'exec'), _g)
EX = {k: getattr(unreal, 'MaterialExpression' + k) for k in ('TextureCoordinate', 'ScalarParameter', 'TextureObjectParameter', 'Custom', 'PreviousFrameSwitch', 'Transform', 'VertexInterpolator', 'WorldPosition', 'TextureSampleParameter2D', 'TwoSidedSign')}
MOVE = open(os.path.join(HERE, 'jobs', 'moving.py')).read(); TURN = MOVE.split('TURN = """')[1].split('"""')[0].split('#if HASGOLD')[0] + 'return normalize(r) * s;'
FETCH = """int F = (int)Frames, B = (int)Blocks; float f = frac(Phase) * F; int a = min((int)f, F - 1), b = (a + 1) % F, x = (int)(Spot.x * Wide), y = (int)(Spot.y * B) * F; f -= a;
float3 p = lerp(Tex.Load(int3(x, y + a, 0)).xyz, Tex.Load(int3(x, y + b, 0)).xyz, f), q = lerp(Tex.Load(int3(x, y + B * F + a, 0)).xyz, Tex.Load(int3(x, y + B * F + b, 0)).xyz, f); return lerp(p, q, saturate(Wind))"""
def points(path, at, kind):
    t = bring(path, at)[0]; [t.set_editor_property(k, v) for k, v in dict(compression_settings=kind, srgb=False, filter=unreal.TextureFilter.TF_NEAREST, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, power_of_two_mode=unreal.TexturePowerOfTwoSetting.NONE, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D).items()]; LIB.save_loaded_asset(t); return t
def pics(team): return [texture(os.path.join(BOAT, f'textures/flag/flag_{team}_{k}.png'), k == 'colour', k == 'normal') for k in ('colour', 'orm', 'normal')]
def master(R, places, normals, first):
    p = f'{AT}/M_Flag'; LIB.does_asset_exist(p) and LIB.delete_asset(p); m = TOOLS.create_asset('M_Flag', AT, unreal.Material, unreal.MaterialFactoryNew()); P = unreal.MaterialProperty; J = lambda a, o, b, i: MEL.connect_material_expressions(a, o, b, i) or say('NOT joined', o, i); ST = unreal.MaterialSamplerType; C3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3; C2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
    m.set_editor_property('two_sided', True); m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); m.set_editor_property('tangent_space_normal', False)
    E = lambda c, x, y, **k: (lambda e: ([e.set_editor_property(a, b) for a, b in k.items()], e)[1])(MEL.create_material_expression(m, EX[c], x, y)); num = lambda n, v, y, **k: E('ScalarParameter', -2200, y, parameter_name=n, default_value=v, **k); own = lambda n, v, y, i: num(n, v, y, use_custom_primitive_data=True, primitive_data_index=i)
    def code(text, kind, x, y, names, **k):
        L = []
        for n in names: i = unreal.CustomInput(); i.set_editor_property('input_name', n); L.append(i)
        return E('Custom', x, y, code=text, output_type=kind, inputs=L, **k)
    sw = E('PreviousFrameSwitch', -1950, 0); J(own('Phase', 0, 0, 0), '', sw, 'Current Frame'); J(own('PhaseBefore', 0, 80, 1), '', sw, 'Previous Frame'); wind = own('Wind', 1, 160, 2); spot = E('TextureCoordinate', -2200, 240, coordinate_index=1); size = {k: num(k, float(R[q]), 300 + 60 * i) for i, (k, q) in enumerate((('Frames', 'frames'), ('Blocks', 'blocks'), ('Wide', 'wide')))}
    def place(name, tex, kind, y, end):
        t = E('TextureObjectParameter', -2200, y, parameter_name=name, texture=tex, sampler_type=kind); c = code(FETCH + end, C3, -1700, y, ('Tex', 'Phase', 'Spot', 'Frames', 'Blocks', 'Wide', 'Wind')); J(t, '', c, 'Tex'); J(sw, '', c, 'Phase'); J(spot, '', c, 'Spot'); J(wind, '', c, 'Wind'); [J(e, '', c, k) for k, e in size.items()]
        w = E('Transform', -1400, y, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); J(c, '', w, ''); return w
    MEL.connect_material_property(place('Places', places, ST.SAMPLERTYPE_LINEAR_COLOR, 600, ';'), '', P.MP_WORLD_POSITION_OFFSET); v = E('VertexInterpolator', -1100, 800); J(place('Normals', normals, ST.SAMPLERTYPE_LINEAR_COLOR, 900, ' * 2 - 1;'), '', v, '')
    uv = E('TextureCoordinate', -1700, 1300); side = E('TwoSidedSign', -1700, 1400); at = code('return float2(UV.x, UV.y + (Side < 0 ? .5 : 0));', C2, -1450, 1300, ('UV', 'Side')); J(uv, '', at, 'UV'); J(side, '', at, 'Side'); S_ = {}
    for i, (n, t, k) in enumerate(zip(('Colour', 'Orm', 'Relief'), first, (ST.SAMPLERTYPE_COLOR, ST.SAMPLERTYPE_MASKS, ST.SAMPLERTYPE_NORMAL))): S_[n] = E('TextureSampleParameter2D', -1100, 1200 + 260 * i, parameter_name=n, texture=t, sampler_type=k); J(at, '', S_[n], 'UVs')
    wp = E('WorldPosition', -1100, 1000, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_DEFAULT); turn = code(TURN, C3, -600, 900, ('N', 'P', 'UV', 'Bump')); J(v, '', turn, 'N'); J(wp, '', turn, 'P'); J(at, '', turn, 'UV'); J(S_['Relief'], 'RGB', turn, 'Bump'); MEL.connect_material_property(turn, '', P.MP_NORMAL)
    MEL.connect_material_property(S_['Colour'], 'RGB', P.MP_BASE_COLOR); [MEL.connect_material_property(S_['Orm'], o, q) for o, q in (('R', P.MP_AMBIENT_OCCLUSION), ('G', P.MP_ROUGHNESS), ('B', P.MP_METALLIC))]; thin = code('return Colour * Colour * .30 * (1 - Metal * 1.6);', C3, -600, 1500, ('Colour', 'Metal')); J(S_['Colour'], 'RGB', thin, 'Colour'); J(S_['Orm'], 'B', thin, 'Metal'); MEL.connect_material_property(thin, '', P.MP_SUBSURFACE_COLOR)
    dull = E('ScalarParameter', -600, 1700, parameter_name='Shine', default_value=.2); MEL.connect_material_property(dull, '', P.MP_SPECULAR); say('M_Flag', MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def instance(m, team):
    n = f'MI_Flag_{team}'; p = f'{AT}/{n}'; i = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset(n, AT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); MEL.set_material_instance_parent(i, m); [MEL.set_material_instance_texture_parameter_value(i, k, t) for k, t in zip(('Colour', 'Orm', 'Relief'), pics(team))]; MEL.update_material_instance(i); LIB.save_loaded_asset(i); return i
def work():
    J = json.load(open(os.path.join(OUT, 'flag.json'))); O_ = os.path.join(BOAT, 'out'); at = f'{AT}/Flagcloth'; E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); C = unreal.TextureCompressionSettings; by = dict(flag_pole='M_HullRail', flag_gilt='M_Brass', flag_cord='M_Oar')
    if J.get('make', True):
        for x in meshes('flag'):
            if x.get_name() == 'flag_cloth': continue
            [x.set_material(i, unreal.load_asset(f'{AT}/{by[x.get_name()]}')) for i in range(len(x.get_editor_property('static_materials')))]; q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True); LIB.save_loaded_asset(x); b = x.get_bounding_box(); say(x.get_path_name(), [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()]); yield 3
        R = json.load(open(os.path.join(O_, 'flag_cloth.json'))); LIB.does_directory_exist(at) and LIB.delete_directory(at); yield 3
        m = master(R, points(os.path.join(O_, 'flag_cloth_pos.exr'), at, C.TC_HDR), points(os.path.join(O_, 'flag_cloth_nor.png'), at, C.TC_VECTOR_DISPLACEMENTMAP), pics(J['teams'][0])); yield 5
        x = next(x for x in bring(os.path.join(O_, 'flag_cloth.fbx'), at) if isinstance(x, unreal.StaticMesh)); b = E.get_lod_build_settings(x, 0); [b.set_editor_property(k, v) for k, v in dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False).items()]; E.set_lod_build_settings(x, 0, b)
        q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True); far = [r + 5 for r in R['reach']]; [x.set_editor_property(k, V(*far)) for k in ('positive_bounds_extension', 'negative_bounds_extension')]
        x.set_material(0, instance(m, J['teams'][0])); LIB.save_loaded_asset(x); say(x.get_path_name(), 'triangles', x.get_num_triangles(0), 'uv sets', E.get_num_uv_channels(x, 0)); yield tidy()
    if not J.get('film'): return
    for w in A.get_all_level_actors():
        if isinstance(w, unreal.StaticMeshActor): p, k = w.get_actor_location(), w.get_actor_scale3d(); w.set_actor_location(V(p.x * 3.2, p.y * 3.2, p.z), False, False); w.set_actor_scale3d(V(k.x * 3.2, k.y * 3.2, k.z))
    for a_, look, p in ((V(-420, 420, 430), V(-150, 0, 120), 60), (V(430, 400, 420), V(120, 0, 120), 46), (V(-350, -330, 420), V(-120, 0, 130), 26), (V(330, -380, 430), V(100, 0, 130), 26)): light(unreal.RectLight, a_, look, p, 260, (1, .98, .95))
    os.makedirs(os.path.join(OUT, 'film/Flag'), exist_ok=True); k = .5; L = [unreal.load_asset(p) for p in LIB.list_assets(AT) if any(q in p for q in ('/Hull_', '/Dragon_', '/Flag_', '/Flagcloth/'))]; L = [x for x in L if isinstance(x, unreal.StaticMesh)]
    for n, (team, wind, (mx, mz, dist, turn, up, fov, w, h), steps) in J['film'].items():
        steps, N = (steps, 96) if isinstance(steps, list) else (range(steps), steps); P = [A.spawn_actor_from_object(x, V(-mx * k, 0, 150 - mz * k)) for x in L]; [q.set_actor_scale3d(V(k, k, k)) for q in P]; cloth = next(q for q in P if q.static_mesh_component.static_mesh.get_name() == 'flag_cloth').static_mesh_component; cloth.set_mobility(unreal.ComponentMobility.MOVABLE); cloth.set_editor_property('affect_distance_field_lighting', False); cloth.set_material(0, unreal.load_asset(f'{AT}/MI_Flag_{team}') if LIB.does_asset_exist(f'{AT}/MI_Flag_{team}') else instance(unreal.load_asset(f'{AT}/M_Flag'), team))
        cam = frame(V(0, 0, 150), dist, turn, up, fov); yield 40; unreal.AutomationLibrary.finish_loading_before_screenshot(); t0 = time.time()
        for s in [steps[0], *steps]:
            [cloth.set_custom_primitive_data_float(i, v) for i, v in enumerate((s / N, s / N, wind))]; yield J.get('settle', 6); t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, os.path.join(OUT, 'film/Flag', f'{n}_{s:02d}.png'), cam); q = 0
            while t and not t.is_task_done() and q < 600: q += 1; yield 1
        say('filmed', n, len(steps), 'pictures', round(time.time() - t0, 1), 's', memory()); A.destroy_actor(cam); [A.destroy_actor(q) for q in P]; P = cloth = None; yield tidy()
    say('flag done', memory())
