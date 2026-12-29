# look.py: pictures of a saved person and the points of its face. out/look.json: {"name", "tag": added to the file names, "delta": 0..1 how much of the scan's fine surface to keep, "wear": {slot: item} or "bare": true to change what is worn, "skin": [u, v, texture]}
import array, json, struct, math
def face_points(actor, path):
    k = next(k for k in actor.get_components_by_class(unreal.SkeletalMeshComponent) if 'face' in k.get_name().lower()); d = unreal.DynamicMesh()
    o = unreal.GeometryScriptCopyMeshFromComponentOptions(); r = unreal.GeometryScript_SceneUtils.copy_mesh_from_component(k, d, o, True)
    pick = lambda r, kind: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, kind)); p = pick(unreal.GeometryScript_MeshQueries.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList); p = unreal.GeometryScript_List.convert_vector_list_to_array(p); t = pick(unreal.GeometryScript_MeshQueries.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList); t = unreal.GeometryScript_List.convert_triangle_list_to_array(t)
    with open(path, 'wb') as f: f.write(struct.pack('<ii', len(p), len(t))); f.write(array.array('f', [c for q in p for c in (q.x, q.y, q.z)]).tobytes()); f.write(array.array('i', [c for q in t for c in (q.x, q.y, q.z)]).tobytes())
    say('points written', len(p), len(t))
def work():
    J = json.load(open(os.path.join(OUT, 'look.json'))); n = J['name']; c = unreal.load_asset(f'/Game/Face/{n}'); tag0 = n + J.get('tag', '')
    for x in A.get_all_level_actors():                                       # left over from a job that failed
        if x.get_components_by_class(unreal.SkeletalMeshComponent): A.destroy_actor(x)
    for x in A.get_all_level_actors():
        if isinstance(x, unreal.PostProcessVolume): q = x.get_editor_property('settings'); q.set_editor_property('auto_exposure_bias', J.get('ev', .75)); x.set_editor_property('settings', q)
    if J.get('delta') is not None:                                            # read when the person is opened
        close_person(c); e = c.face_evaluation_settings; e.global_delta = J['delta']; e.high_frequency_delta = J['delta']; c.set_editor_property('face_evaluation_settings', e)
    if not S.is_object_added_for_editing(c) and not S.try_add_object_to_edit(c): raise RuntimeError('could not open the person')
    if J.get('skin'): q = c.skin_settings; k = q.skin; k.u, k.v, k.face_texture_index = J['skin']; q.skin = k; S.commit_skin_settings(c, q)
    if J.get('bare') or J.get('wear'): bare(c); [wear(c, x, y) for x, y in (J.get('wear') or {}).items()]      # otherwise as saved by match.py
    S.assemble_for_preview(c); yield 10
    a = S.spawn_meta_human_actor(c); yield 60; at = face_of(a); say('head at', at.x, at.y, at.z, memory()); face_points(a, os.path.join(OUT, tag0 + '_points.bin')); yield 5
    yield from picture(at, 88, 20, 'warmup.png', settle=40)
    for tag, turn in (('front', 0), ('three', -40), ('side', -72)): yield from picture(at, 160, turn, f'{tag0}_{tag}.png', settle=25, up=160 * math.tan(math.radians(J.get('tilt', 0))), fov=J.get('fov', 13), w=J.get('w', 800), h=J.get('w', 800) * 5 // 4)      # 160 cm: as far as the photos were taken
    A.destroy_actor(a); yield 5; close_person(c); yield tidy(); say('closed', memory())
