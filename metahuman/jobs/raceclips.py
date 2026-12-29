# raceclips.py: the red boat's four rowers in the recorded race (water/out/race.json) as clips, /Game/Motion/Race/Seat0..3: each picture mixes two places of the approved stroke in the shares the game gives. For films only; the game mixes them itself. Runs without graphics.
import json
CREW = (('Kelvin_Loop', 'Kelvin'), ('Bo_PortLoop', 'Bo'), ('Bo_Loop', 'MixD'), ('Kelvin_PortLoop', 'MixC'), ('Kelvin_DrumLoop', 'MixA'), ('Kelvin_SteerLoop', 'MixB'))          # Seat0..3, drummer, steersman: outfit, face
def share(r): ta, tb, wa, wb = r; return ta % 1, tb % 1, wb / max(wa + wb, 1e-6)
def clip_of(run): L = json.load(open(os.path.join(HERE, f'../clothes/out/row/{run}.json'))); return L, next(x.split('.')[0] for x in LIB.list_assets(f"/Game/Motion/On_{L['who']}") if x.split('.')[0].endswith('_' + L.get('clip', 'Row_Hat')))
def work():
    P = [q['boats'][0]['row'] for q in json.load(open(os.path.join(HERE, '../water/out/race.json')))['pictures']]; X, G, M = unreal.AnimPoseExtensions, unreal.AnimationLibrary, unreal.MathLibrary; LOC = unreal.AnimPoseSpaces.LOCAL
    for seat in range(4):
        L, src = clip_of(CREW[seat][0]); a = unreal.load_asset(src); dst = f'/Game/Motion/Race/Seat{seat}'; LIB.does_asset_exist(dst) and LIB.delete_asset(dst); o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', unreal.load_asset(f"/Game/Motion/Body/{L['who']}")); o.set_editor_property('evaluation_type', unreal.AnimDataEvalType.RAW)
        n = G.get_num_keys(a) - 1; bones = [str(b) for b in G.get_animation_track_names(a)]; ten = lambda t: (*t.translation.to_tuple(), t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w); K = []
        for i in range(n + 1): p = X.get_anim_pose_at_frame(a, i, o); K.append([ten(X.get_bone_pose(p, b, LOC)) for b in bones])
        def mixed(u, v, g): d = 1 if sum(x * y for x, y in zip(u[3:], v[3:])) >= 0 else -1; q = [x + (y - x) * g for x, y in zip(u[:3], v[:3])] + [x + (d * y - x) * g for x, y in zip(u[3:], v[3:])]; l = math.sqrt(sum(x * x for x in q[3:])); return q[:3] + [x / l for x in q[3:]]
        def at(t): f = t * n; i = min(int(f), n - 1); return [mixed(u, v, f - i) for u, v in zip(K[i], K[i + 1])]
        R = []
        for q in P: ta, tb, g = share(q[seat]); A_ = at(ta); R.append(A_ if g < 1e-3 else [mixed(u, v, g) for u, v in zip(A_, at(tb))])
        q = LIB.duplicate_asset(src, dst); c = q.controller; c.open_bracket('race', False); c.set_frame_rate(unreal.FrameRate(24, 1), False); c.set_number_of_frames(unreal.FrameNumber(len(P) - 1), False); no = [b for j, b in enumerate(bones) if not c.set_bone_track_keys(b, [V(*r[j][:3]) for r in R], [unreal.Quat(*r[j][3:]) for r in R], [V(1, 1, 1)] * len(R), False)]; c.close_bracket(False); LIB.save_asset(dst, False); far = 0
        for i in range(0, len(P), 40):          # CHECK: hands of the finished clip against the mixed keys
            p = X.get_anim_pose_at_frame(q, i, o); far = max([far] + [math.dist(X.get_bone_pose(p, b, LOC).translation.to_tuple(), R[i][j][:3]) for j, b in enumerate(bones)])
        say(dst, 'from', src.split('/')[-1], n, 'frames ->', G.get_num_keys(q), 'keys,', round(q.get_play_length(), 3), 's,', len(bones), 'bones, refused', no, 'off by', round(far, 4), 'cm'); yield 2
        if no or far > .02: raise RuntimeError(f'Seat{seat}: the clip is not what was mixed')
    say('race clips done', memory())
