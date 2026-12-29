# cheer.py: the crew's joy after a win, each man his own (clothes/cheers.py, row_sim.py --win, row_loop.py <run>_Win <run>Cheer, row_lods.py, row_lods_fbx.py) into Unreal, on the 5060 (on5060.sh cheer). Robe /Game/Moving/<who>_Cheer with its lighter versions and the materials of the approved stroke's robe, and the clip Row_Cheer as a copy of the stroke's clip with other keys.
# out/cheer.json: {"runs": ["Kelvin_Cheer", "Kelvin_PortCheer", "Bo_Cheer", "Bo_PortCheer"], "clips": true}. An asset that is there already is written over in its place: cast.json and the editor hold on to it.
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'dress.py')).read().split('\ndef work():')[0], 'dress.py', 'exec'), _g)
GO = '/Game/Moving'; ROW = os.path.abspath(os.path.join(HERE, '../clothes/out/row')); SIZES = [1.0, .80, .40, .16]; FULL = dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False); key = lambda n: ''.join(c for c in n if c.isalnum())
def pictures(path, at, kind):
    t = bring(path, at)[0]; [t.set_editor_property(k, v) for k, v in dict(compression_settings=kind, srgb=False, filter=unreal.TextureFilter.TF_NEAREST, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, power_of_two_mode=unreal.TexturePowerOfTwoSetting.NONE, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D).items()]; LIB.save_loaded_asset(t); say(t.get_name(), t.blueprint_get_size_x(), 'x', t.blueprint_get_size_y()); return t
def outfit(run):
    R = json.load(open(f'{ROW}/{run}.json')); at = f'{GO}/{run}'; base = run.replace('Cheer', 'Loop'); C = unreal.TextureCompressionSettings; E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); pos = pictures(f'{ROW}/{run}_pos.exr', at, C.TC_HDR); nor = pictures(f'{ROW}/{run}_nor.png', at, C.TC_VECTOR_DISPLACEMENTMAP); yield 3; M = {}
    for s in R['slots']:
        n = s.replace('+', '_'); p, src = f'{at}/MI_{run}_{n}', f'{GO}/{base}/MI_{base}_{n}'
        if not LIB.does_asset_exist(src): raise RuntimeError('the approved robe has no ' + src)
        i = unreal.load_asset(p) if LIB.does_asset_exist(p) else LIB.duplicate_asset(src, p); [MEL.set_material_instance_texture_parameter_value(i, k, t) for k, t in (('Places', pos), ('Normals', nor))]; [MEL.set_material_instance_scalar_parameter_value(i, k, float(R[q])) for k, q in (('Frames', 'frames'), ('Blocks', 'blocks'), ('Wide', 'wide'))]; MEL.update_material_instance(i); LIB.save_loaded_asset(i); M[key(s)] = i
    yield 3; x = next(x for x in bring(f'{ROW}/{run}.fbx', at) if isinstance(x, unreal.StaticMesh)); q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True); b = E.get_lod_build_settings(x, 0); [b.set_editor_property(k, v) for k, v in FULL.items()]; E.set_lod_build_settings(x, 0, b); big = V(*[r + 5 for r in R['reach']]); x.set_editor_property('positive_bounds_extension', big); x.set_editor_property('negative_bounds_extension', big)
    names = [str(s.get_editor_property('material_slot_name')) for s in x.get_editor_property('static_materials')]; mats = [M[key(n)] for n in names]; [x.set_material(k, m) for k, m in enumerate(mats)]; yield 2
    thin = R.get('lods', 4) == 3; E.remove_lods(x)          # a thin robe (clothes/thin.py) is its own first lighter version
    for l in (1, 2) if thin else (1, 2, 3):
        got = E.import_lod(x, l, f'{ROW}/{run}_lod{l}.fbx'); b = E.get_lod_build_settings(x, l); [b.set_editor_property(k, v) for k, v in FULL.items()]; E.set_lod_build_settings(x, l, b); yield 2
        if got != l: raise RuntimeError(f'{run}: version {l} was not taken ({got})')
    after = [str(s.get_editor_property('material_slot_name')) for s in x.get_editor_property('static_materials')]; [x.set_material(i, m) for i, m in enumerate(mats) if x.get_material(i) != m]; E.set_lod_screen_sizes(x, [1.0, .40, .16] if thin else SIZES); LIB.save_loaded_asset(x)
    if after != names: raise RuntimeError(f'{run}: other slots {after}')
    say(x.get_path_name(), 'triangles', [x.get_num_triangles(l) for l in range(x.get_num_lods())], 'uv sets', E.get_num_uv_channels(x, 0), len(names), 'slots', memory()); yield tidy()
def clip(run):
    L = json.load(open(f'{ROW}/{run}.json')); who, new = L['who'], L['clip']; at = f'/Game/Motion/On_{who}'; stem = new.split('_')[0] + '_Hat'; src = next(x.split('.')[0] for x in LIB.list_assets(at) if x.split('.')[0].endswith('_' + stem)); dst = src[:-len(stem)] + new; K = json.load(open(os.path.join(OUT, f'{who}_{new}_keys.json'))); n = len(next(iter(K.values()))['at'])
    q = unreal.load_asset(dst) if LIB.does_asset_exist(dst) else LIB.duplicate_asset(src, dst); has = {str(x).lower(): str(x) for x in unreal.AnimationLibrary.get_animation_track_names(q)}; lost = [b for b, k in K.items() if b.lower() not in has and not k['still']]
    if lost: raise RuntimeError(f'these bones move but have no track: {lost}')
    c = q.controller; c.open_bracket('cheer', False); c.set_frame_rate(unreal.FrameRate(24, 1), False); c.set_number_of_frames(unreal.FrameNumber(n - 1), False); no = [b for b, k in K.items() if b.lower() in has and not c.set_bone_track_keys(has[b.lower()], [V(*p) for p in k['at']], [unreal.Quat(*t) for t in k['turn']], [V(1, 1, 1)] * n, False)]; c.close_bracket(False); q.set_editor_property('retarget_source_asset', unreal.load_asset(f'/Game/Crew/{who}_Dressed')); LIB.save_asset(dst, False); yield 2          # the body it was made on: the copy does not keep it, then Unreal fits the clip to him a second time and he sits 6 to 24 cm out of his robe
    B = json.load(open(os.path.join(OUT, f'{who}_{new}_bones.json'))); X = unreal.AnimPoseExtensions; o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', unreal.load_asset(f'/Game/Crew/{who}_Dressed')); o.set_editor_property('evaluation_type', unreal.AnimDataEvalType.RAW); far = {}          # CHECK: the finished clip, bone by bone, against the bones the robe was made on
    for i in range(0, n, 3):
        p = X.get_anim_pose_at_frame(q, i, o)
        for b, a in B['frames'][i].items(): far[b] = max(far.get(b, 0), (X.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation - V(*a)).length())
    w = sorted(far, key=far.get)[-4:]; say('clip', dst, 'keys', unreal.AnimationLibrary.get_num_keys(q), 'long', round(q.get_play_length(), 3), 'refused', no, '| farthest from the robe\'s bones, cm:', {b: round(far[b], 3) for b in w})
    if no or far[w[-1]] > .05 or n != L['frames'] + 1: raise RuntimeError(f'{who} {new}: the clip is not what the robe was made on')
def work():
    J = json.load(open(os.path.join(OUT, 'cheer.json')))
    for run in J['runs']:
        if run not in J.get('robes_done', []): yield from outfit(run)
        if J.get('clips', True): yield from clip(run)
    say('cheer done', memory())
