# body.py: give a person a woman's body with Creator's own measurements and write it out for clothes/sew.py. ./job.sh jobs/body.py 200 (works without graphics)
# out/body_export.json: {"name", "source": saved person or null = a copy that is not kept, "size": {slider: cm}} -> out/body_rest.bin, out/body_joints.json
# with "preset": "Kelvin", "tag": "Kelvin": one of Epic's own people as he comes -> out/Kelvin_rest.bin, Kelvin_joints.json, Kelvin_head.bin
import array, json, struct
def surface(k, path):
    d = unreal.DynamicMesh(); o = unreal.GeometryScriptCopyMeshFromComponentOptions(); unreal.GeometryScript_SceneUtils.copy_mesh_from_component(k, d, o, False)
    pick = lambda r, kind: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, kind))
    p = unreal.GeometryScript_List.convert_vector_list_to_array(pick(unreal.GeometryScript_MeshQueries.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList)); t = unreal.GeometryScript_List.convert_triangle_list_to_array(pick(unreal.GeometryScript_MeshQueries.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList))
    with open(path, 'wb') as f: f.write(struct.pack('<ii', len(p), len(t))); f.write(array.array('f', [c for q in p for c in (q.x, q.y, q.z)]).tobytes()); f.write(array.array('i', [c for q in t for c in (q.x, q.y, q.z)]).tobytes())
    return len(p), len(t)
def resize(c, size):
    b = list(S.get_body_constraints(c)); names = {str(x.name): x for x in b}
    for n, v in size.items():
        if n not in names: raise RuntimeError(f'no slider {n}: {sorted(names)}')
        names[n].is_active = True; names[n].target_measurement = v
    S.set_body_constraints(c, b); S.commit_body_state(c); return {str(x.name): round(float(x.target_measurement), 1) for x in S.get_body_constraints(c)}
def work():
    J = json.load(open(os.path.join(OUT, 'body_export.json'))); src = J.get('source'); pre = J.get('preset', 'Aera'); tag = J.get('tag', 'body'); c = unreal.load_asset(src) if src else open_person(pre, '/Game/Tmp/Body' + ('' if pre == 'Aera' else pre))
    if src and not S.try_add_object_to_edit(c): raise RuntimeError('could not open ' + src)
    bare(c); yield 2; say('body before', {str(x.name): round(float(x.target_measurement), 1) for x in S.get_body_constraints(c)}); say('body now', resize(c, J['size']) if J.get('size') else 'as it is'); yield 5
    if src and J.get('size') and not LIB.save_asset(src, False): raise RuntimeError('not saved')
    S.assemble_for_preview(c); yield 5; a = S.spawn_meta_human_actor(c); yield 20; ks = a.get_components_by_class(unreal.SkeletalMeshComponent); say('parts', [k.get_name() for k in ks]); k = next(k for k in ks if 'body' in k.get_name().lower())
    say('points, triangles', surface(k, os.path.join(OUT, tag + '_rest.bin')))
    if tag != 'body': f = next(q for q in ks if 'face' in q.get_name().lower()); say('head points, triangles', surface(f, os.path.join(OUT, tag + '_head.bin')))
    W = unreal.RelativeTransformSpace.RTS_COMPONENT; js = {}
    for i in range(k.get_num_bones()):
        n = k.get_bone_name(i); t = k.get_socket_transform(n, W); q = t.rotation; js[str(n)] = dict(parent=str(k.get_parent_bone(n)), at=[round(x, 5) for x in (t.translation.x, t.translation.y, t.translation.z)], turn=[round(x, 7) for x in (q.x, q.y, q.z, q.w)], scale=[1.0, 1.0, 1.0])
    json.dump(dict(about='component space, cm, z up, faces +y, her left is +x; ' + json.dumps(J), joints=js), open(os.path.join(OUT, tag + '_joints.json'), 'w')); say('joints', len(js), 'height of the head joint', js['head']['at'][2])
    A.destroy_actor(a); close_person(c); yield tidy()
