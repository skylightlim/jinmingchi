# rowfilm.py: films a crew member paddling or drumming in the moving outfit of jobs/moving.py, in the neutral studio. The graphics card moves the clothes, the skeleton moves the man, one number (place in the stroke) drives both.
# out/rowfilm.json: {"runs": ["Kelvin_Loop", ...], "steps": 48, "only": null or [step, ...], "shots": {name: [x, y, z, distance, turn, up, fov, w, h]}}. "faces": {run: "MixA"} puts another man of /Game/Crew on that body. A port paddler is filmed from the mirrored side. Writes out/film/<run>/<shot>_<step>.png; steps between two frames of the clip test the blending. Paddle, oar and fork are the real ones of jobs/paddle.py.
import json
mix = lambda a, b, t: V(*[p + (q - p) * t for p, q in zip(a[:3], b[:3])])
def turned(v): return unreal.Transform(V(*v[:3]), unreal.Quat(*v[3:]).rotator(), V(1, 1, 1))
def work():
    R = json.load(open(os.path.join(OUT, 'rowfilm.json')))
    [w.get_component_by_class(unreal.LightComponent).set_intensity(0) for w in A.get_all_level_actors() if isinstance(w, unreal.PointLight)]          # the lamp close behind him: it burned white streaks into silk seen edge on
    for run in R['runs']: yield from film(R, run)
def film(R, run):
    lamps = [light(unreal.RectLight, V(*q[:3]), V(*q[3:6]), *q[6:8]) for q in R.get('lamps', [])]          # [x, y, z, looks at x, y, z, strength, size]
    L = json.load(open(os.path.join(HERE, f'../clothes/out/row/{run}.json'))); who, clip = L['who'], L.get('clip', 'Row_Hat'); port = clip == 'Row_Port'; seq = unreal.load_asset(next(x for x in LIB.list_assets(f'/Game/Motion/On_{who}') if x.split('.')[0].endswith('_' + clip))); T = seq.get_play_length(); at = f'/Game/Moving/{run}'; UP = R.get('up', 40.0); os.makedirs(os.path.join(OUT, 'film', run), exist_ok=True); bones = json.load(open(os.path.join(OUT, f"{who}_{clip}_bones.json")))
    n = R.get('faces', {}).get(run); c = open_person(f'/Game/Crew/{n}', f'/Game/Look/{n}') if n else open_person(who); bare(c); S.assemble_for_preview(c); yield 6; a = S.spawn_meta_human_actor(c); yield 30; ks = a.get_components_by_class(unreal.SkeletalMeshComponent); body, face = (next(k for k in ks if n in k.get_name().lower()) for n in ('body', 'face')); a.add_actor_world_offset(V(0, 0, UP), False, False)
    for k in ks: k.set_update_animation_in_editor(True); k.set_editor_property('visibility_based_anim_tick_option', unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    skin = [body.get_material(i) for i in range(body.get_num_materials())]; body.set_skeletal_mesh_asset(unreal.load_asset(f'/Game/Crew/{who}_Dressed')); [body.set_material(i, x) for i, x in enumerate(skin)]; face.set_leader_pose_component(body, True); yield 10
    find = lambda d, n: next(x for x in (unreal.load_asset(p) for p in LIB.list_assets(d)) if isinstance(x, unreal.StaticMesh) and n in x.get_name()); import_ = lambda d: d.split('/')[-1].split('_'); hats = sorted(d for d in {os.path.dirname(p) for p in LIB.list_assets('/Game/Clothes')} if import_(d)[0] == 'C3' and import_(d)[1:-1] == ([] if who == 'Kelvin' else [who]))          # C3_<hash> is Kelvin's, C3_Bo_<hash> Bo's
    W = L.get('tools') or [L['paddle']]; real = next((x for x in (unreal.load_asset(p) for p in LIB.list_assets('/Game/Boat') if ('/Paddle_' if clip.startswith('Row') else '/Oar_' if clip.startswith('Steer') else '?') in p) if isinstance(x, unreal.StaticMesh)), None); say('paddle', real and real.get_path_name())
    robe, boat, hat, *tools = (A.spawn_actor_from_object(x, V(0, 0, UP)) for x in (find(at, run), find(at, 'stand_boat'), find(hats[0], 'C3'), *[real or find(at, 'stand_paddle')] * len(W))); wood = None if real else unreal.load_asset('/Game/Boat/M_DrumStick'); wood and [q.static_mesh_component.set_material(0, wood) for q in tools]; boat.static_mesh_component.set_material(0, unreal.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    fork = [A.spawn_actor_from_object(x, V(0, 470, UP - 15), Rt(roll=0, pitch=0, yaw=90)) for x in (unreal.load_asset(p) for p in LIB.list_assets('/Game/Boat') if real and clip.startswith('Steer') and '/Crutch_' in p) if isinstance(x, unreal.StaticMesh)]          # the oar's fork in its place on the boat; he stands at x -470, y 15 of spec.json
    for q in (robe, hat, *tools): q.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    cloth = robe.static_mesh_component; cloth.set_editor_property('affect_distance_field_lighting', False)          # that shape does not move with the material
    off = turned(bones['rest']['head']).inverse(); N = len(W[0]); K = bones['frames']; miss = [0, 0]; ML = unreal.MathLibrary; body.override_animation_data(seq, False, False, 0, 1.0); say('parts', [k.get_name() for k in ks], 'hat', hats, 'clip', T, 's', N, 'frames', memory())
    def pose(step):
        p = (step % R['steps']) / R['steps']; unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_viewport_realtime(True); body.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT); body.override_animation_data(seq, False, False, T * p, 1.0); cloth.set_custom_primitive_data_float(0, p); cloth.set_custom_primitive_data_float(1, p); f = p * N; i = int(f)
        for x, t in zip(tools, W): q, w = t[i], t[(i + 1) % N]; x.set_actor_location_and_rotation(mix(q[0], w[0], f - i) + V(0, 0, UP), ML.make_rot_from_zx(mix(q[2], w[2], f - i), mix(q[1], w[1], f - i)), False, True)
    def check(step):
        f = (step % R['steps']) / R['steps'] * N
        for b in ('hand_r', 'hand_l'): e = mix(K[int(f)][b], K[(int(f) + 1) % N][b], f - int(f)); d = body.get_socket_location(b) - e - V(0, 0, UP); on = abs(f - round(f)) < 1e-6; miss[on] = max(miss[on], d.length())          # on the clip's own frames he must be exact; between them the engine swings the arms on small arcs, the clothes go straight
        if miss[1] > .1 or miss[0] > 1.5: raise RuntimeError(f'the man does not follow the clip: hand off by {miss[1]:.2f} cm on frames, {miss[0]:.2f} between them, at step {step}')
    def hatted(): hat.set_actor_transform(ML.compose_transforms(off, body.get_socket_transform('head', unreal.RelativeTransformSpace.RTS_WORLD)), False, True)
    steps = R.get('only') or range(R['steps'])
    for n, (x, y, z, dist, turn, up, fov, w, h, *on) in R['shots'].items():          # a tenth number: x, y, z count from that place on the first tool (cm from its grip) and the camera goes with it
        if port: x, turn = -x, -turn
        cam = frame(V(x, y, z), dist, turn, up, fov); home = cam.get_actor_location(); ride = lambda: on and cam.set_actor_location(home + tools[0].get_actor_location() + tools[0].get_actor_up_vector() * on[0], False, True); pose(steps[0]); ride(); yield 20; hatted(); yield 30; unreal.AutomationLibrary.finish_loading_before_screenshot(); t0 = time.time()
        for k in [steps[0], *steps]:                  # the first one twice: the lens settles
            pose(k); ride(); yield 3; hatted(); yield R.get('settle', 7); check(k); t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, os.path.join(OUT, 'film', run, f'{n}_{k:02d}.png'), cam); q = 0
            while t and not t.is_task_done() and q < 600: q += 1; yield 1
        say('filmed', run, n, len(steps), 'pictures, hands off by', round(miss[1], 3), 'cm on frames,', round(miss[0], 2), 'between them,', round(time.time() - t0, 1), 's', memory()); A.destroy_actor(cam)
    for q in (robe, *tools, *fork, *lamps, boat, hat, a): A.destroy_actor(q)
    robe = lamps = fork = tools = boat = hat = a = cloth = None; yield 3; close_person(c, forget=True); yield tidy()
