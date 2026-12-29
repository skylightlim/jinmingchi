# dressed.py: writes /Game/Crew/<who>_Dressed, his body with only the skin the red outfit leaves free (hands, neck). Runs without graphics. Reads out/crew.json for the name.
import json
def bare_parts(who):
    """his body without the skin that clothes cover: hands and neck stay. Epic's skin, weights and material are kept; clothes this thin would let elbows and shoulders through"""
    src, dst = f'/Game/Motion/Body/{who}', f'/Game/Crew/{who}_Dressed'; J = json.load(open(os.path.join(OUT, f'{who}_joints.json')))['joints']
    if LIB.does_asset_exist(dst): LIB.delete_asset(dst)
    m = LIB.duplicate_asset(src, dst); P1 = lambda r, k: next(x for x in (r if isinstance(r, tuple) else (r,)) if isinstance(x, k)); GL = unreal.GeometryScript_List; Q = unreal.GeometryScript_MeshQueries; AU = unreal.GeometryScript_AssetUtils; d = unreal.DynamicMesh(); lod = unreal.GeometryScriptMeshReadLOD(); AU.copy_mesh_from_skeletal_mesh(m, d, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod)
    p = GL.convert_vector_list_to_array(P1(Q.get_all_vertex_positions(d, False), unreal.GeometryScriptVectorList)); t = GL.convert_triangle_list_to_array(P1(Q.get_all_triangle_indices(d, False), unreal.GeometryScriptTriangleList)); keep = [q.z > 139 and abs(q.x) < 15 for q in p]
    for s in 'lr':
        e, h = J['lowerarm_' + s]['at'], J['hand_' + s]['at']; w = [b - a for a, b in zip(e, h)]; L = math.sqrt(sum(x * x for x in w)); w = [x / L for x in w]
        for i, q in enumerate(p):
            if q.x * h[0] > 0 and abs(q.x) > 25 and (q.x - e[0]) * w[0] + (q.y - e[1]) * w[1] + (q.z - e[2]) * w[2] > L - 4.5: keep[i] = True
    gone = [i for i, q in enumerate(t) if not (keep[q.x] and keep[q.y] and keep[q.z])]; r = GL.convert_array_to_index_list(gone, unreal.GeometryScriptIndexType.TRIANGLE); unreal.GeometryScript_MeshEdits.delete_triangles_from_mesh(d, P1(r, unreal.GeometryScriptIndexList)); o = unreal.GeometryScriptCopyMeshToAssetOptions(); o.set_editor_property('enable_recompute_normals', False); o.set_editor_property('enable_recompute_tangents', False); AU.copy_mesh_to_skeletal_mesh(d, m, o, unreal.GeometryScriptMeshWriteLOD()); LIB.save_asset(dst, False); say('skin left', len(t) - len(gone), 'of', len(t), 'triangles'); return m
def work():
    who = json.load(open(os.path.join(OUT, 'crew.json')))['who']; yield 2; m = bare_parts(who); yield 2; say('written', m.get_path_name(), memory())
