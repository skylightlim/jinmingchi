# bank.py: the women on the bank for the game, on the 5060 (on5060.sh bank), after assemble.py (Face3, Face4, Lady2) and clothes/bank.py loop: /Game/Bank/Lady_Bank (coat, bodice, skirt, slippers as one moving mesh), its materials, /Game/Bank/Lady_Dressed (body with only the skin that shows), /Game/Bank/Lady_Clip (watching and waving one after the other, same places as the clothes' pictures).
# out/bank.json: {"make": ["clothes", "body", "clip"], "look": {"who": ["Face3"], "at": [0, 6, 25, 30], "shots": {name: [x, y, z, distance, turn, up, fov, w, h]}}}. Cloth and movement work as in jobs/moving.py; what differs is said in the replacements below. The crew's materials are not touched.
import json
_g = globals(); BK = '/Game/Bank'; RUN = 'Lady_Bank'; ROOT = os.path.abspath(os.path.join(HERE, '..')); FAB = json.load(open(os.path.join(OUT, 'bank_cloth.json')))['fabrics']; [f.update({k: os.path.join(ROOT, f[k]) for k in ('folder', 'diff', 'nor') if k in f}) for f in FAB.values()]
text = open(os.path.join(HERE, 'jobs', 'moving.py')).read().split('\nSHARED = {}')[0]
for a, b in (("GO = '/Game/Moving'", f"AT = '{BK}/Cloth'; GO = '{BK}'"), ("RELIEF['gold_chest']", "RELIEF['gold_scroll']"), ('max(q.x, q.y) < .5', 'q.y < .5'), ('(P.MP_METALLIC, .35, 2100)', '(P.MP_METALLIC, 0.0, 2100)'), ('(P.MP_ROUGHNESS, .56, 1900)', '(P.MP_ROUGHNESS, .62, 1900)')):          # own folder; the painted strip repeats along its length and is no metal
    if text.count(a) != 1: raise RuntimeError(f'moving.py has changed: {a}')
    text = text.replace(a, b)
exec(compile(text, 'moving.py', 'exec'), _g); RELIEF.update({n: f for n, f in FAB.items() if 'kind' in f}); RELIEF['gold_chest'] = RELIEF['gold_scroll']
ROW = os.path.join(ROOT, 'clothes/out/row'); R = json.load(open(f'{ROW}/{RUN}.json'))
COATS = dict(celadon=(.305, .456, .305), lotus=(.515, .305, .376), indigo=(.085, .110, .190), tea=(.270, .165, .095))          # besides the approved blue: grey-green and lotus pink of Song pictures, a proposal; indigo and tea brown for the sellers (29 Dec)
def fresh(p): LIB.does_asset_exist(p) and LIB.delete_asset(p)
def clothes():
    global PLACES, NORMALS
    [fabric(n, f) for n, f in FAB.items() if 'kind' not in f]; yield 3; at = f'{BK}/{RUN}'; LIB.does_directory_exist(at) and LIB.delete_directory(at); yield 3; C = unreal.TextureCompressionSettings; PLACES, NORMALS = picture_of_points(f'{ROW}/{RUN}_pos.exr', at, C.TC_HDR), picture_of_points(f'{ROW}/{RUN}_nor.png', at, C.TC_VECTOR_DISPLACEMENTMAP); yield 3
    masters = dict(M_Cloth=master('M_Cloth', True)); yield 3; M = {s: instance(RUN, s, masters, R) for s in R['slots']}; key = lambda n: ''.join(c for c in n if c.isalnum()); by = {key(n): x for n, x in M.items()}; E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); yield 3
    x = next(x for x in bring(f'{ROW}/{RUN}.fbx', at) if isinstance(x, unreal.StaticMesh)); q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True); full = dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False)
    b = E.get_lod_build_settings(x, 0); [b.set_editor_property(k, v) for k, v in full.items()]; E.set_lod_build_settings(x, 0, b); big = V(*[r + 5 for r in R['reach']]); x.set_editor_property('positive_bounds_extension', big); x.set_editor_property('negative_bounds_extension', big)
    for k, s in enumerate(x.get_editor_property('static_materials')): m = by.get(key(str(s.get_editor_property('material_slot_name')))); x.set_material(k, m) if m else say('no material for slot', s.get_editor_property('material_slot_name'))
    for name, tint in COATS.items(): p = f'{at}/MI_coat_{name}'; q = LIB.duplicate_asset(M['luo_blue'].get_path_name().split('.')[0], p); say('coat', name, MEL.set_material_instance_vector_parameter_value(q, 'Tint', unreal.LinearColor(*tint, 1))); MEL.update_material_instance(q); LIB.save_loaded_asset(q)
    yield from coats()
    mats = [x.get_material(i) for i in range(len(x.get_editor_property('static_materials')))]
    for l in (1, 2, 3):
        f = f'{ROW}/{RUN}_lod{l}.fbx'
        if os.path.exists(f): got = E.import_lod(x, l, f); b = E.get_lod_build_settings(x, l); [b.set_editor_property(k, v) for k, v in full.items()]; E.set_lod_build_settings(x, l, b); yield 2; got == l or say('version', l, 'was not taken', got)
    [x.set_material(i, m) for i, m in enumerate(mats) if x.get_material(i) != m]; x.get_num_lods() > 1 and E.set_lod_screen_sizes(x, [1.0, .55, .28, .12][:x.get_num_lods()]); LIB.save_loaded_asset(x); say(x.get_path_name(), 'triangles', [x.get_num_triangles(l) for l in range(x.get_num_lods())], 'uv sets', E.get_num_uv_channels(x, 0), 'slots', R['slots'], memory()); yield tidy()
def own_body(n='Face3'): return next(x for x in (unreal.load_asset(p.split('.')[0]) for p in LIB.list_assets(f'/Game/Built/{n}')) if isinstance(x, unreal.SkeletalMesh) and x.get_name().endswith('_BodyMesh'))
def body():
    """hands with forearms and the skin above the bodice; everything else is under cloth. Face4 has a body of her own (Creator's measures do not make two bodies the same): she wears the shared one with the chest of her own, or a crack shows where it meets her neck"""
    P1 = lambda r, k: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, k)); GL = unreal.GeometryScript_List; Q = unreal.GeometryScript_MeshQueries; AU = unreal.GeometryScript_AssetUtils; BW = unreal.GeometryScript_BoneWeights; ML = unreal.MathLibrary
    W = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem); J = json.load(open(os.path.join(OUT, 'body_joints.json')))['joints']; src = own_body().get_path_name().split('.')[0]
    def read(m): d = unreal.DynamicMesh(); AU.copy_mesh_from_skeletal_mesh(m, d, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD()); return d, GL.convert_vector_list_to_array(P1(Q.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList))
    rest = lambda d: {int(x.index): (str(x.name), x.world_transform) for x in P1(BW.get_all_bones_info(d), unreal.Array)}
    for who, name in ((None, 'Lady_Dressed'), ('Face4', 'Lady_Dressed_Face4')):
        dst = f'{BK}/{name}'; whole = unreal.load_asset(src); m = unreal.load_asset(dst) if LIB.does_asset_exist(dst) else LIB.duplicate_asset(src, dst); yield 20; n = W.get_lod_count(m); d, p = read(whole); t = GL.convert_triangle_list_to_array(P1(Q.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList))
        if not p: raise RuntimeError('her body has no points: ' + src)
        keep = [q.z > 120.5 and abs(q.x) < 12.5 and q.y > 0 for q in p]
        for s in 'lr':
            e, h = J['lowerarm_' + s]['at'], J['hand_' + s]['at']; w = [b - a for a, b in zip(e, h)]; L = math.sqrt(sum(x * x for x in w)); w = [x / L for x in w]
            for i, q in enumerate(p):
                if q.x * h[0] > 0 and abs(q.x) > 24 and (q.x - e[0]) * w[0] + (q.y - e[1]) * w[1] + (q.z - e[2]) * w[2] > (-2 if s == 'r' else L * .45): keep[i] = True
        if who:          # her own chest, bent back from her bones' rest to the shared body's
            d2, p2 = read(own_body(who)); a, b = rest(d), {n_: x for n_, x in rest(d2).values()}; most = 0.0; moved = 0
            if len(p2) != len(p): raise RuntimeError('two bodies with other points')
            for i, q in enumerate(p):
                if not (q.z > 121.5 and abs(q.x) < 17 and q.y > 0): continue
                L_ = P1(BW.get_vertex_bone_weights(d, i), unreal.Array); at = V(0, 0, 0); sum_ = 0.0
                for x in L_: n_, r_ = a[int(x.bone_index)]; at += ML.transform_location(r_, ML.inverse_transform_location(b[n_], p2[i])) * float(x.weight); sum_ += float(x.weight)
                u_ = min(1, (q.z - 121.5) / 7); c_ = min(1, max(0, (abs(q.x) - 8.8) / 2)); c_ = c_ * c_ * (3 - 2 * c_); at = q + (at / sum_ - q) * (u_ * u_ * (3 - 2 * u_) * (1 - c_)) - V(0, .6 * c_ * u_, 0); most = max(most, (at - q).length()); moved += 1;          # her neck's skin begins at 129.5; the bodice is cut for the shared body; from 8.8 cm off the middle the collar lies on it: there the shared chest again, a little deeper, or hers looked through the collar
                unreal.GeometryScript_MeshEdits.set_vertex_position(d, i, at)
                if moved % 1500 == 0: yield 1
            say(who, 'chest of her own:', moved, 'points, moved by at most', round(most, 2), 'cm')
        gone = [i for i, q in enumerate(t) if not (keep[q.x] and keep[q.y] and keep[q.z])]; r = GL.convert_array_to_index_list(gone, unreal.GeometryScriptIndexType.TRIANGLE); unreal.GeometryScript_MeshEdits.delete_triangles_from_mesh(d, P1(r, unreal.GeometryScriptIndexList)); o = unreal.GeometryScriptCopyMeshToAssetOptions(); o.set_editor_property('enable_recompute_normals', False); o.set_editor_property('enable_recompute_tangents', False); AU.copy_mesh_to_skeletal_mesh(d, m, o, unreal.GeometryScriptMeshWriteLOD())
        m.set_editor_property('post_process_anim_blueprint', None)          # Epic's helpers are off in the game: what they do is in the keys already (real), and every woman costs less
        n > 1 and say('far versions of the body taken away', W.remove_lods(m, list(range(1, n)))); LIB.save_asset(dst, False); say(name, 'skin left', len(t) - len(gone), 'of', len(t), 'triangles, height', round(max(q.z for q in p), 1), 'far versions', W.get_lod_count(m)); yield 2
def sizes():
    """how long her bones are at rest: in the assembled bodies, in the dressed copy, in the shared skeleton"""
    X = unreal.AnimPoseExtensions; J = json.load(open(os.path.join(OUT, 'body_joints.json')))['joints']; say('forearm and height of the neck she was cut for', round(math.dist(J['lowerarm_r']['at'], J['hand_r']['at']), 2), round(J['neck_01']['at'][2], 2))
    for path in [own_body(w).get_path_name().split('.')[0] for w in ('Face3', 'Face4', 'Lady2', 'Kelvin')] + [f'{BK}/Lady_Dressed']:
        if not LIB.does_asset_exist(path): continue
        m = unreal.load_asset(path); a = A.spawn_actor_from_object(m, V(0, 0, 0)); yield 6; k = a.get_component_by_class(unreal.SkeletalMeshComponent); g = lambda b: k.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_COMPONENT).translation; sk = m.get_editor_property('skeleton'); r = X.get_reference_pose(sk); h = lambda b: X.get_bone_pose(r, b, unreal.AnimPoseSpaces.WORLD).translation; e = m.get_bounds()
        say(path, 'forearm', round((g('lowerarm_r') - g('hand_r')).length(), 2), 'neck at', round(g('neck_01').z, 2), 'top of the skin', round(e.origin.z + e.box_extent.z, 1), '| its skeleton', sk.get_path_name(), 'forearm', round((h('lowerarm_r') - h('hand_r')).length(), 2), 'neck', round(h('neck_01').z, 2)); A.destroy_actor(a)
def clip(name='Lady_Clip', keys='keys'):
    # 30 a second because Unreal takes only rates that fit its own 30; the game asks for a share of the length, so the speed is its own
    K = json.load(open(os.path.join(OUT, f'{RUN}_{keys}.json'))); mesh = unreal.load_asset(f'{BK}/Lady_Dressed'); dst = f'{BK}/{name}'; fresh(dst); f = unreal.AnimSequenceFactory(); f.set_editor_property('target_skeleton', mesh.get_editor_property('skeleton')); q = TOOLS.create_asset(name, BK, unreal.AnimSequence, f); n = len(K['frames']); c = q.controller; c.open_bracket('bank', False); c.set_frame_rate(unreal.FrameRate(30, 1), False); c.set_number_of_frames(unreal.FrameNumber(n - 1), False); no = []
    for b, k in K['keys'].items():
        c.add_bone_curve(b, False); c.set_bone_track_keys(b, [V(*p) for p in k['at']], [unreal.Quat(*t) for t in k['turn']], [V(*z) for z in k['size']] if 'size' in k else [V(1, 1, 1)] * n, False) or no.append(b)
    c.close_bracket(False); q.set_editor_property('retarget_source_asset', mesh); LIB.save_asset(dst, False); X = unreal.AnimPoseExtensions;          # made on her body: without this Unreal takes its standard skeleton for the source and adds the difference to her a second time, she grew 5 cm out of her coat (28 Dec)
    o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', mesh); o.set_editor_property('evaluation_type', unreal.AnimDataEvalType.RAW); far = {}
    for i in range(0, n, 3):
        p = X.get_anim_pose_at_frame(q, i, o)
        for b, at in K['frames'][i].items(): far[b] = max(far.get(b, 0), (X.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation - V(*at)).length())
    w = sorted(far, key=far.get)[-4:]; say('clip', n, 'keys,', len(K['keys']), 'bones move, refused', no, '; farthest from the plan, cm:', {b: round(far[b], 3) for b in w}, 'length', round(q.get_play_length(), 3)); yield 2
    if far[w[-1]] > .1:
        raise RuntimeError('the clip is not what bank.py worked out')
def real():
    """her bones as Epic's helpers really bend them (twist of the forearm, swelling elbow): Epic's own body plays the plan, every bone is read back -> out/Lady_Bank_real.json. clothes/bank.py loop lays the coat over that body and writes these bones as the keys; in the game the helpers are off"""
    yield from clip('Lady_Plan', 'plan'); seq = unreal.load_asset(f'{BK}/Lady_Plan'); T = seq.get_play_length(); N = R['frames']; m = own_body(); a = A.spawn_actor_from_object(m, V(0, 0, 0)); k = a.get_component_by_class(unreal.SkeletalMeshComponent); k.set_update_animation_in_editor(True); k.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES); k = a.get_component_by_class(unreal.SkeletalMeshComponent); yield 10
    W = unreal.RelativeTransformSpace.RTS_COMPONENT; names = [str(k.get_bone_name(i)) for i in range(k.get_num_bones())]; F, H = [], []; big = 0.0; ten = lambda x: [round(c, 6) for c in (x.translation.x, x.translation.y, x.translation.z, x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w, x.scale3d.x, x.scale3d.y, x.scale3d.z)]
    say('helpers of', m.get_name(), ':', m.get_editor_property('post_process_anim_blueprint'), 'off?', k.get_editor_property('disable_post_process_blueprint'))
    for i in [0, *range(N)]:
        k.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT); k.override_animation_data(seq, False, False, T * i / N, 1.0); yield 8; t = [k.get_socket_transform(n, W) for n in names]; big = max(big, *(abs(c - 1) for x in t for c in (x.scale3d.x, x.scale3d.y, x.scale3d.z))); F.append({n: ten(x) for n, x in zip(names, t)}); H.append({n: ten(k.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_PARENT_BONE_SPACE)) for n in names})
    F, H = F[1:], H[1:]; plan = json.load(open(os.path.join(OUT, f'{RUN}_plan.json')))['frames']; far = {n: max(math.dist(F[i][n][:3], plan[i][n]) for i in range(N)) for n in names if n in plan[0]}; w = sorted(far, key=far.get)[-12:]; say('bones the helpers move, cm:', {n: round(far[n], 2) for n in w}, '| hand', round(far['hand_r'], 3), '| sizes off 1 by at most', round(big, 4))
    if far['hand_r'] > .1: raise RuntimeError('she did not follow the plan')
    json.dump(dict(names=names, parent={n: str(k.get_parent_bone(n)) for n in names}, frames=F, own=H), open(os.path.join(OUT, f'{RUN}_real.json'), 'w')); A.destroy_actor(a); yield 3; fresh(f'{BK}/Lady_Plan'); yield tidy()
def necks():
    """neck and chest of each woman's head model and the bones they hang on -> out/<who>_headskin.json. The body model has a hole there; clothes/bank.py keeps the coat above them"""
    P1 = lambda r, k: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, k)); GL = unreal.GeometryScript_List; Q = unreal.GeometryScript_MeshQueries; ten = lambda x: [round(c, 5) for c in (x.translation.x, x.translation.y, x.translation.z, x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w)]
    for who in ('Face3', 'Face4', 'Lady2'):
        m = next(unreal.load_asset(x) for x in LIB.list_assets(f'/Game/Built/{who}/Face') if x.split('.')[0].endswith('_FaceMesh')); d = unreal.DynamicMesh(); unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(m, d, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        p = [(q.x, q.y, q.z) for q in GL.convert_vector_list_to_array(P1(Q.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList))]; t = [(q.x, q.y, q.z) for q in GL.convert_triangle_list_to_array(P1(Q.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList))]; low = [i for i, q in enumerate(p) if q[2] < 146]; new = {i: k for k, i in enumerate(low)}; W = []
        for k, i in enumerate(low):
            r = unreal.GeometryScript_BoneWeights.get_vertex_bone_weights(d, i); L = next((x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, unreal.Array)), []); W.append(sorted(((round(float(x.weight), 5), int(x.bone_index)) for x in L), reverse=True)[:8])
            if k % 4000 == 3999: yield 1
        I = P1(unreal.GeometryScript_BoneWeights.get_all_bones_info(d), unreal.Array); json.dump(dict(points=[p[i] for i in low], triangles=[[new[c] for c in q] for q in t if all(c in new for c in q)], weights=W, bones=[dict(i=int(x.index), name=str(x.name), parent=int(x.parent_index), rest=ten(x.world_transform)) for x in I]), open(os.path.join(OUT, f'{who}_headskin.json'), 'w')); say(who, 'neck', len(low), 'of', len(p), 'points, lowest', round(min(q[2] for q in p), 1), 'bones', len(I)); yield tidy()
def look(J):
    [w.get_component_by_class(unreal.LightComponent).set_intensity(0) for w in A.get_all_level_actors() if isinstance(w, unreal.PointLight)]; seq = unreal.load_asset(f'{BK}/Lady_Clip'); T = seq.get_play_length(); N = R['frames']; cloth = unreal.load_asset(f'{BK}/{RUN}/{RUN}')
    PLAN = json.load(open(os.path.join(OUT, f'{RUN}_keys.json')))['frames']
    for who in J['who']:
        worst = 0; bp = next(p for p in LIB.list_assets(f'/Game/Built/{who}') if p.split('/')[-1].startswith('BP_')); a = A.spawn_actor_from_class(LIB.load_blueprint_class(bp.split('.')[0]), V(0, 0, 0), Rt(0, 0, 0)); yield 40; got = lambda: (lambda ks: [next(k for k in ks if n in k.get_name().lower()) for n in ('body', 'face')])(a.get_components_by_class(unreal.SkeletalMeshComponent))
        for c in a.get_components_by_class(unreal.ActorComponent):          # after every setting the editor builds her parts anew: ask for them again each time, or a part that is gone gets dressed (28 Dec)
            if 'LODSync' in c.get_class().get_name(): c.set_editor_property('forced_lod', 0)
        yield 3
        for n in (0, 1): got()[n].set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES); yield 3
        b, face = got(); [k.set_update_animation_in_editor(True) for k in (b, face)]
        skin = [b.get_material(i) for i in range(b.get_num_materials())]; b.set_skeletal_mesh_asset(unreal.load_asset(f'{BK}/Lady_Dressed_{who}' if LIB.does_asset_exist(f'{BK}/Lady_Dressed_{who}') else f'{BK}/Lady_Dressed')); [b.set_material(i, x) for i, x in enumerate(skin)]; face.set_leader_pose_component(b, True); s = A.spawn_actor_from_object(cloth, V(0, 0, 0)); sc = s.static_mesh_component; sc.set_mobility(unreal.ComponentMobility.MOVABLE); sc.set_editor_property('affect_distance_field_lighting', False); yield 20
        for name, (x, y, z, dist, turn, up, fov, w, h) in J['shots'].items():
            cam = frame(V(x, y, z), dist, turn, up, fov)
            for i in [J['at'][0], *J['at']]:
                p = i / N; b.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT); b.override_animation_data(seq, False, False, T * p, 1.0); [sc.set_custom_primitive_data_float(q, p) for q in (0, 1)]; yield 30; off = {n: round((b.get_socket_location(n) - V(*PLAN[i][n])).length(), 2) for n in ('pelvis', 'spine_05', 'hand_l', 'hand_r', 'thumb_03_r')}; worst = max(worst, *off.values()); got()[0] == b or say('her parts were built anew'); max(off.values()) > .3 and say(who, 'picture', i, 'joints off the plan, cm', off); unreal.AutomationLibrary.finish_loading_before_screenshot(); t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, os.path.join(OUT, f'bank_{who}_{name}_{i:02d}.png'), cam); q = 0
                while t and not t.is_task_done() and q < 600: q += 1; yield 1
            A.destroy_actor(cam)
        A.destroy_actor(s); A.destroy_actor(a); say(who, 'photographed; her joints lie off the plan by at most', worst, 'cm', memory()); yield tidy()
def coats():          # the sellers' colours; everything else stays. The cloth's colour is 2 x picture x Gain - Tint: a darker Tint alone makes it brighter (29 Dec), so Gain goes along. Celadon and lotus were approved with Tint alone and stay so
    at = f'{BK}/{RUN}'; blue = unreal.load_asset(f'{at}/MI_{RUN}_luo_blue'); g, t = (MEL.get_material_instance_vector_parameter_value(blue, k) for k in ('Gain', 'Tint'))
    for name in ('indigo', 'tea'):
        c, p = COATS[name], f'{at}/MI_coat_{name}'; q = unreal.load_asset(p) if LIB.does_asset_exist(p) else LIB.duplicate_asset(blue.get_path_name().split('.')[0], p); gain = [w * x / max(y, 1e-4) for w, x, y in zip((g.r, g.g, g.b), c, (t.r, t.g, t.b))]
        ok = [MEL.set_material_instance_vector_parameter_value(q, k, unreal.LinearColor(*v, 1)) for k, v in (('Tint', c), ('Gain', gain))]; MEL.update_material_instance(q); say('coat', name, [round(x, 3) for x in gain], ok, LIB.save_loaded_asset(q))
    yield 3
def work():
    J = json.load(open(os.path.join(OUT, 'bank.json')))
    for k in J.get('make', ()): yield from dict(clothes=clothes, body=body, sizes=sizes, clip=clip, real=real, necks=necks, coats=coats)[k]()
    if J.get('look'): yield from look(J['look'])
    say('bank done', memory())
