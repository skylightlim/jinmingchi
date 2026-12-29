# samebody.py: can Face4 get exactly the body of Lady2? Sets ALL of Creator's body measures to hers (not only the five of assemble.py) and compares bones and skin with out/body_joints.json, out/body_rest.bin. out/samebody.json: {"save": false}
import array, json, math, struct
exec(open(os.path.join(HERE, 'jobs', 'body.py')).read().split('def work():')[0], globals())
def work():
    J = json.load(open(os.path.join(OUT, 'samebody.json'))); a = unreal.load_asset('/Game/Lady/Lady2')
    if not S.try_add_object_to_edit(a): raise RuntimeError('could not open Lady2')
    resize(a, {'Height': 165, 'Chest': 84, 'Underbust': 73, 'Waist': 66, 'Hip': 91}); yield 5; hers = {str(x.name): float(x.target_measurement) for x in S.get_body_constraints(a)}; say('measures', {k: round(v, 1) for k, v in hers.items()}); close_person(a); yield tidy()
    path = '/Game/Face/Face4'; c = unreal.load_asset(path)
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open Face4')
    say('Face4 before', {str(x.name): round(float(x.target_measurement), 1) for x in S.get_body_constraints(c)}); want = json.load(open(os.path.join(OUT, 'body_joints.json')))['joints']; raw = open(os.path.join(OUT, 'body_rest.bin'), 'rb').read(); n = struct.unpack('<ii', raw[:8])[0]; skin = array.array('f', raw[8:8 + 12 * n]); bare(c); yield 3
    for turn in range(4):          # the measures pull at each other: a few rounds
        resize(c, hers); yield 5; S.assemble_for_preview(c); yield 8; g = S.spawn_meta_human_actor(c); yield 20; k = next(k for k in g.get_components_by_class(unreal.SkeletalMeshComponent) if 'body' in k.get_name().lower()); far = {b: math.dist(j['at'], (lambda t: (t.x, t.y, t.z))(k.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_COMPONENT).translation)) for b, j in want.items()}; w = sorted(far, key=far.get)[-5:]
        surface(k, os.path.join(OUT, 'same_rest.bin')); r = open(os.path.join(OUT, 'same_rest.bin'), 'rb').read(); m = struct.unpack('<ii', r[:8])[0]; own = array.array('f', r[8:8 + 12 * m]); d = sorted(math.dist(own[i:i + 3], skin[i:i + 3]) for i in range(0, 3 * n, 3)) if m == n else [-1]; say('round', turn, 'bones off by', {b: round(far[b], 2) for b in w}, '| skin points', m, n, 'off: half', round(d[len(d) // 2], 3), 'most', round(d[-1], 3)); A.destroy_actor(g); yield 5
    if J.get('save'): say('saved', LIB.save_asset(path, False))
    close_person(c); yield tidy()
