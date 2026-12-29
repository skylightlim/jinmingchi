# rowbody.py: writes a crew member's body for every frame of his clips, for the cloth (clothes/row_sim.py). After crew.py and retarget.py, without graphics, about a minute.
# out/crew.json: {"who", "clips"} -> out/<who>_skin.bin (points, triangles, the eight strongest bones of each point), out/<who>_<first clip>_first.bin (the engine's own body in frame 0, a check for ours) and out/<who>_<clip>_bones.json (place and turn of every bone, component space, cm, z up, faces +y)
import array, json, struct
P1 = lambda r, k: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, k))
def points(d): return [c for q in unreal.GeometryScript_List.convert_vector_list_to_array(P1(unreal.GeometryScript_MeshQueries.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList)) for c in (q.x, q.y, q.z)]
def triangles(d): return [c for q in unreal.GeometryScript_List.convert_triangle_list_to_array(P1(unreal.GeometryScript_MeshQueries.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList)) for c in (q.x, q.y, q.z)]
def posed(k): d = unreal.DynamicMesh(); unreal.GeometryScript_SceneUtils.copy_mesh_from_component(k, d, unreal.GeometryScriptCopyMeshFromComponentOptions(), False); return d
def work():
    J = json.load(open(os.path.join(OUT, 'crew.json'))); n = J['who']; mesh = unreal.load_asset(f'/Game/Motion/Body/{n}'); a = A.spawn_actor_from_object(mesh, V(0, 0, 0), Rt(0, 0, 0)); k = a.get_component_by_class(unreal.SkeletalMeshComponent); k.set_update_animation_in_editor(True); k.set_editor_property('disable_post_process_blueprint', True); yield 5; W = unreal.RelativeTransformSpace.RTS_COMPONENT; bones = [str(k.get_bone_name(i)) for i in range(k.get_num_bones())]
    d = posed(k); p, t = points(d), triangles(d); say('rest', len(p) // 3, 'points', len(t) // 3, 'triangles, bones', len(bones)); w = []
    s = unreal.DynamicMesh(); o = unreal.GeometryScriptCopyMeshFromAssetOptions(); l = unreal.GeometryScriptMeshReadLOD(); unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, s, o, l); q = points(s); say('weights of', len(q) // 3, 'points')
    for i in range(len(q) // 3):
        r = unreal.GeometryScript_BoneWeights.get_vertex_bone_weights(s, i); L = next((x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, unreal.Array)), []); L = sorted(((float(x.weight), int(x.bone_index)) for x in L), reverse=True)[:8]; L += [(0.0, 0)] * (8 - len(L)); w += L
        if i % 6000 == 5999: yield 1
    with open(os.path.join(OUT, f'{n}_skin.bin'), 'wb') as f: f.write(struct.pack('<iii', len(p) // 3, len(t) // 3, len(q) // 3)); [f.write(array.array(c, x).tobytes()) for c, x in (('f', p), ('i', t), ('f', q), ('f', [x[0] for x in w]), ('i', [x[1] for x in w]))]
    I = P1(unreal.GeometryScript_BoneWeights.get_all_bones_info(s), unreal.Array); json.dump({int(x.index): str(x.name) for x in I}, open(os.path.join(OUT, f'{n}_skin_bones.json'), 'w')); say('named bones', len(I)); yield 2
    X = unreal.AnimPoseExtensions; o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', mesh); o.set_editor_property('evaluation_type', unreal.AnimDataEvalType.RAW); ten = lambda x: [round(c, 5) for c in (x.translation.x, x.translation.y, x.translation.z, x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w)]
    for clip in J['clips']:
        at = f'/Game/Motion/On_{n}'; seq = next(unreal.load_asset(x) for x in LIB.list_assets(at) if x.split('.')[0].lower().endswith(clip.lower())); N = unreal.AnimationLibrary.get_num_keys(seq); T = seq.get_play_length(); B = []
        for i in range(N): p = X.get_anim_pose_at_frame(seq, i, o); B.append({b: ten(X.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD)) for b in bones})
        json.dump(dict(fps=(N - 1) / T, parent={b: str(k.get_parent_bone(b)) for b in bones}, rest={b: ten(X.get_ref_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD)) for b in bones}, frames=B), open(os.path.join(OUT, f'{n}_{clip}_bones.json'), 'w')); say(clip, N, 'frames, head at', B[0]['head'][:3], '->', B[N // 2]['head'][:3], memory()); yield 2
        if clip == J['clips'][0]:          # one posed body from the engine itself, to test ours against
            k.override_animation_data(seq, False, False, 0.0, 1.0); yield 5
            with open(os.path.join(OUT, f'{n}_{clip}_first.bin'), 'wb') as f: f.write(array.array('f', points(posed(k))).tobytes())
    A.destroy_actor(a); yield tidy()
