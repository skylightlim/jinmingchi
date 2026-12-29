# basis.py: how each number of Epic's face model moves the skin, so that face/natural.py can fit a photo outside Unreal. ./job.sh jobs/basis.py 600 in live.py -nullrhi; about 4 minutes.
# -> face/work/basis/ base.bin (points, triangles, as look.py writes them), moves.f32 (one block of points per number), list.json. The readable mesh follows only after commit_face_state; the person is a copy that is never saved.
import array, json, struct
OUTB = os.path.join(HERE, 'face', 'work', 'basis'); SKIP = {0, 1, 2, 3, 11, 12, 19}                 # skull, ears, neck stay as they are
def pts(k, d):
    o = unreal.GeometryScriptCopyMeshFromComponentOptions(); o.want_normals = o.want_tangents = False
    unreal.GeometryScript_SceneUtils.copy_mesh_from_component(k, d, o, True); r = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(d, False)
    r = next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, unreal.GeometryScriptVectorList)); return array.array('f', [c for q in unreal.GeometryScript_List.convert_vector_list_to_array(r) for c in (q.x, q.y, q.z)])
def work():
    c = open_person('Aera', '/Game/Tmp/Aera'); S.assemble_for_preview(c); yield 5; a = S.spawn_meta_human_actor(c); yield 10
    k = next(k for k in a.get_components_by_class(unreal.SkeletalMeshComponent) if 'face' in k.get_name().lower()); d = unreal.DynamicMesh(); co = list(S.get_face_model_coefficients(c)); S.set_face_model_coefficients(c, co); S.commit_face_state(c); p0 = pts(k, d)
    t = unreal.GeometryScript_MeshQueries.get_all_triangle_indices(d, False); t = next(x for x in (t if isinstance(t, tuple) else (t,)) if isinstance(x, unreal.GeometryScriptTriangleList)); t = unreal.GeometryScript_List.convert_triangle_list_to_array(t)
    with open(os.path.join(OUTB, 'base.bin'), 'wb') as f: f.write(struct.pack('<ii', len(p0) // 3, len(t))); f.write(p0.tobytes()); f.write(array.array('i', [x for q in t for x in (q.x, q.y, q.z)]).tobytes())
    todo, i = [], 1
    for r in range(int(co[0])):
        n = int(round(co[i + 8]))
        if r not in SKIP: todo += [(i + 5 + x, .1, r, 'place') for x in range(3)] + [(i + 9 + x, 1.0, r, 'shape') for x in range(n)]
        i += 9 + n
    if 'TEST' == 'YES': todo = todo[:6]
    say('numbers to try', len(todo), 'points', len(p0) // 3); t0 = time.time()
    with open(os.path.join(OUTB, 'moves.f32'), 'wb') as f:
        for n, (j, h, r, what) in enumerate(todo):
            q = list(co); q[j] += h; S.set_face_model_coefficients(c, q); S.commit_face_state(c); f.write(pts(k, d).tobytes())
            if n % 5 == 4: yield 0
            if n % 100 == 5: say(n + 1, 'done', round(time.time() - t0), 's', memory())
            if n % 60 == 59: unreal.SystemLibrary.collect_garbage()
    json.dump(dict(coef=co, moves=todo, marks=[[p.x, p.y, p.z] for p in S.get_face_landmarks(c)]), open(os.path.join(OUTB, 'list.json'), 'w'))
    S.set_face_model_coefficients(c, co); A.destroy_actor(a); close_person(c); yield tidy()
