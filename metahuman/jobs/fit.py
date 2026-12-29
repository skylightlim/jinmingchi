# fit.py: fit a new MetaHuman to any head mesh (Epic's From Custom Mesh, head only) and save it. Start the editor with: ./run.sh live.py -nullrhi (no graphics: with shaders compiling at the same time it ran out of memory, 26 Dec)
# Then look.py in an editor with graphics takes the pictures.
# out/fit.json: {"name", "mesh": file from Tools (counts, float32 points, int32 triangles; Unreal axes, cm, face to +Y), "portrait", "cam": [x,y,z], "yaw", "fov", "skin": [u,v,texture] or null}
import array, json, struct
def load(path):
    b = open(path, 'rb').read(); n, m = struct.unpack('<ii', b[:8]); v = array.array('f'); v.frombytes(b[8:8 + 12 * n]); f = array.array('i'); f.frombytes(b[8 + 12 * n:8 + 12 * n + 12 * m])
    f = f.tolist(); P = [v[i:i + 3] for i in range(0, len(v), 3)]; mid = [sum(q[k] for q in P) / n for k in range(3)]; vol = 0.
    for i in range(0, len(f), 3): a, b, c = ([P[j][k] - mid[k] for k in range(3)] for j in f[i:i + 3]); vol += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    if vol > 0: f[1::3], f[2::3] = f[2::3], f[1::3]; say('triangles turned to Unreal order')         # the solver reads the surface direction from the triangle order; the wrong way round it fits only the 2D points and mouth and nose slide
    return [unreal.Vector3f(*q) for q in P], f
def work():
    J = json.load(open(os.path.join(OUT, 'fit.json'))); n = J['name']; dst = f'/Game/Face/{n}'
    if LIB.does_asset_exist(dst): LIB.delete_asset(dst)
    c = unreal.AssetToolsHelpers.get_asset_tools().create_asset(n, '/Game/Face', unreal.MetaHumanCharacter, unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open the new person')
    say('new person open |', memory()); yield 2
    size, px = unreal.PromotedFrameUtils.get_promoted_frame_as_pixel_array_from_disk(J['portrait']); say('portrait', size.x, size.y)
    r = S.track_face_landmarks_from_image(px, size.x, size.y); r = r[0] if isinstance(r, tuple) else r
    if not r: raise RuntimeError('no face found in the portrait')
    say('curves', len(r), sorted(str(k) for k in r)); json.dump({str(k): [[q.x, q.y] for q in v.tracking_points] for k, v in r.items()}, open(os.path.join(OUT, n + '_curves.json'), 'w')); yield 2
    if J.get('curves'):                                                       # better than the tracker's own result on plain clay: the photo's eye and lip lines, already in this picture's pixels
        for k, q in json.load(open(J['curves'])).items():
            if k in r: z = unreal.TrackingPoints(); z.tracking_points = [unreal.Vector2D(*xy) for xy in q]; r[k] = z
        say('photo lines used', len(r))
    v, f = load(J['mesh']); say('mesh', len(v), len(f) // 3); p = unreal.ConformTargetParams(); t = p.conform_target_mesh; t.target_parts_type = unreal.TargetPartsType.HEAD_ONLY; t.head_vertices = v; t.head_vertex_indices = f; p.conform_target_mesh = t
    if J.get('pins'): p.key_point_targets = {int(k): unreal.Vector3f(*q) for k, q in json.load(open(J['pins'])).items()}; say('pins', len(p.key_point_targets))      # vertex -> place on the head: face/pin.py
    p.auto_solve = True; s = p.body_conform_solve_settings; s.pipeline_name = 'head_only'; p.body_conform_solve_settings = s; p.curve_tracking_points = r; p.image_size = size
    w = unreal.MinimalViewInfo(); w.location = V(*J['cam']); w.rotation = Rt(0, 0, J['yaw']); w.fov = J['fov']; w.aspect_ratio = size.x / size.y; w.projection_mode = unreal.CameraProjectionMode.PERSPECTIVE; p.camera_view_info = w
    key = unreal.MetaHumanCharacterTargetMeshKey(); key.head_mesh = unreal.load_asset('/Engine/BasicShapes/Sphere'); t0 = time.time(); unreal.SystemLibrary.execute_console_command(None, 'mh.Character.FromCustomMeshImportShowIterations 0')
    ok = S.conform_to_target_meshes(c, key, p); say('fit', ok, f'{time.time()-t0:.0f} s |', memory())
    if not ok: raise RuntimeError('the fit failed')
    S.commit_posed_state_as_a_pose(c, key)
    if J.get('skin'): s = c.skin_settings; k = s.skin; k.u, k.v, k.face_texture_index = J['skin']; s.skin = k; S.commit_skin_settings(c, s)
    LIB.save_asset(dst, False); close_person(c); yield tidy(); say('saved', dst, memory())
