# rowdress.py: a crew member paddles in the red outfit: moments of the stroke made by clothes/row_dress.py, photographed in the neutral studio. Uses the cloth materials of jobs/dress.py (run clothes/dress_job.py C <who> first).
# out/rowdress.json: {"run": "Kelvin_Row", "moments": [4, 13, 21], "shots": {name: [x, y, z, distance, turn, up, fov, w, h]}}. Writes out/row_<moment>_<shot>.png and once /Game/Motion/On_<who>/MH_..Row_Hat, the clip with the head tilted clear of the hat.
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'dress.py')).read().split('\ndef work():')[0], 'dress.py', 'exec'), _g)
def hat_clip(who):
    at = f'/Game/Motion/On_{who}'; src = next(x.split('.')[0] for x in LIB.list_assets(at) if x.split('.')[0].lower().endswith('row')); dst = src + '_Hat'; K = json.load(open(os.path.join(OUT, f'{who}_Row_hat.json')))
    if LIB.does_asset_exist(dst): LIB.delete_asset(dst)
    q = LIB.duplicate_asset(src, dst); c = q.controller; c.open_bracket('hat', False)
    for b, k in K.items(): ok = c.set_bone_track_keys(b, [V(*p) for p in k['at']], [unreal.Quat(*t) for t in k['turn']], [V(1, 1, 1)] * len(k['at']), False); say('track', b, ok)
    c.close_bracket(False); LIB.save_asset(dst, False); return q
def work():
    R = json.load(open(os.path.join(OUT, 'rowdress.json'))); J = json.load(open(os.path.join(OUT, 'dress.json'))); P = json.load(open(os.path.join(HERE, '../clothes/out/row', R['run'] + '_pose.json'))); who = P['who']; seq = hat_clip(who); yield 3; T = seq.get_play_length(); N = unreal.AnimationLibrary.get_num_keys(seq) - 1
    RELIEF.update({n: f for n, f in J['fabrics'].items() if 'kind' in f}); M = {n: fabric(n, f) for n, f in J['fabrics'].items()}; yield 3
    plain = unreal.load_asset('/Engine/BasicShapes/BasicShapeMaterial'); wood = unreal.load_asset('/Game/Clothes/MI_leather_brown'); c = open_person(who); bare(c); S.assemble_for_preview(c); yield 6; a = S.spawn_meta_human_actor(c); yield 30; ks = a.get_components_by_class(unreal.SkeletalMeshComponent); body = next(k for k in ks if 'body' in k.get_name().lower()); say('parts', [k.get_name() for k in ks], memory())
    [unreal.SystemLibrary.execute_console_command(None, x) for x in ('r.Nanite.Streaming.QualityScale.MinQuality 1', 'r.Nanite.MaxPixelsPerEdge .7')]; UP = 40.0; a.add_actor_world_offset(V(0, 0, UP), False, False)
    for k in ks: k.set_update_animation_in_editor(True); k.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    face = next(k for k in ks if 'face' in k.get_name().lower()); skin = [body.get_material(i) for i in range(body.get_num_materials())]; slim = unreal.load_asset(f'/Game/Crew/{who}_Dressed'); assert slim, 'run jobs/dressed.py first'; body.set_skeletal_mesh_asset(slim); [body.set_material(i, x) for i, x in enumerate(skin)]; face.set_leader_pose_component(body, True); yield 10
    if R.get('head'):                                 # {"head": true, "moments": []}: writes how neck and chest of Epic's head hang on the bones (it follows the body: bones of the same name, the rest go with their parent), out/<who>_headskin.json; row_dress.py lays shirt, collar and robe over them
        P1 = lambda r, k: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, k)); GL = unreal.GeometryScript_List; Q = unreal.GeometryScript_MeshQueries; d = unreal.DynamicMesh(); unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(face.get_skeletal_mesh_asset(), d, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        p = [(q.x, q.y, q.z) for q in GL.convert_vector_list_to_array(P1(Q.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList))]; t = [(q.x, q.y, q.z) for q in GL.convert_triangle_list_to_array(P1(Q.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList))]; low = [i for i, q in enumerate(p) if q[2] < 158]; say('head', len(p), 'points,', len(low), 'low ones, lowest', min(q[2] for q in p)); new = {i: k for k, i in enumerate(low)}; W = []
        for k, i in enumerate(low):
            r = unreal.GeometryScript_BoneWeights.get_vertex_bone_weights(d, i); L = next((x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, unreal.Array)), []); W.append(sorted(((round(float(x.weight), 5), int(x.bone_index)) for x in L), reverse=True)[:8])
            if k % 4000 == 3999: yield 1
        ten = lambda x: [round(c, 5) for c in (x.translation.x, x.translation.y, x.translation.z, x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w)]; I = P1(unreal.GeometryScript_BoneWeights.get_all_bones_info(d), unreal.Array)
        json.dump(dict(points=[p[i] for i in low], triangles=[[new[c] for c in q] for q in t if all(c in new for c in q)], weights=W, bones=[dict(i=int(x.index), name=str(x.name), parent=int(x.parent_index), rest=ten(x.world_transform)) for x in I]), open(os.path.join(OUT, f'{who}_headskin.json'), 'w')); say('head written, bones', len(I))
    for m in R['moments']:
        src = os.path.join(HERE, '../clothes/out/row', f"{R['run']}_{m:02d}.fbx"); at = f"{AT}/Row/{R['run']}_{m:02d}_{hashlib.md5(open(src, 'rb').read()).hexdigest()[:6]}"; made = []
        if not LIB.does_directory_exist(at): bring(src, at); yield 3
        for d in {os.path.dirname(x) for x in LIB.list_assets(AT + '/Row')}:
            if f"/{R['run']}_{m:02d}_" in d and d != at: LIB.delete_directory(d)
        for x in (unreal.load_asset(p) for p in LIB.list_assets(at)):
            if not isinstance(x, unreal.StaticMesh): continue
            if x.get_name().split('_')[0] in ('C3', 'C4', 'C5', 'C7'):
                q = x.get_editor_property('nanite_settings')
                if q.get_editor_property('enabled'): q.set_editor_property('enabled', False); unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(x, q, True); yield 3
            for k, s in enumerate(x.get_editor_property('static_materials')):
                n = str(s.get_editor_property('material_slot_name')).split('.')[0]; t = (unreal.load_asset('/Game/Boat/M_DrumStick') if n == 'wood_paddle' and LIB.does_asset_exist('/Game/Boat/M_DrumStick') else None) or M.get(n) or M.get(next((q for q in M if n.startswith(q)), '')); x.set_material(k, t or (wood if 'wood' in n else plain)); t or say(x.get_name(), 'no material for slot', n)
            LIB.save_loaded_asset(x); made.append(x)
        fr = P['moments'][str(m)]; body.override_animation_data(seq, False, False, T * fr / N, 1.0); yield 25; h = body.get_socket_location('head'); say('moment', m, 'clip frame', fr, 'pieces', len(made), 'head', h.to_tuple(), 'hand', body.get_socket_location('hand_r').to_tuple(), memory()); D = [A.spawn_actor_from_object(x, V(0, 0, UP)) for x in made]; yield 20
        for k, (n, (x, y, z, dist, turn, up, fov, w, hh)) in enumerate(R['shots'].items()):
            if k == 0: yield from picture(V(x, y, z), dist, turn, 'warmup.png', up, fov, settle=50)
            yield from picture(V(x, y, z), dist, turn, f'row_{m:02d}_{n}.png', up, fov, w, hh, settle=40)
        for q in D: A.destroy_actor(q)
        D = made = None; yield tidy()
    A.destroy_actor(a); a = None; yield 3; close_person(c, forget=True); yield tidy(); say('done', memory())
