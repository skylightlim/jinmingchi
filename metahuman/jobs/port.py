# port.py: writes a changed clip: a copy of <from> whose bones take the keys of clothes/rowbody.py. "Row_Hat" -> "Row_Port": the stroke on the port side (rowbody.py <who> Row port). "Drum" -> "Drum_Hat": the hands closed round the sticks (clothes/grip.py) and the head tilted for the hat (rowbody.py <who> Drum hat). Runs without graphics.
# out/port.json: {"make": [["Kelvin", "Row_Hat", "Row_Port"], ...]}
import json
def work():
    for who, a, b_ in json.load(open(os.path.join(OUT, 'port.json')))['make']:
        at = f'/Game/Motion/On_{who}'; src = next(x.split('.')[0] for x in LIB.list_assets(at) if x.split('.')[0].endswith('_' + a)); dst = src[:-len(a)] + b_; K = json.load(open(os.path.join(OUT, f'{who}_{b_}_keys.json')))
        if LIB.does_asset_exist(dst): LIB.delete_asset(dst)
        q = LIB.duplicate_asset(src, dst); has = {str(x) for x in unreal.AnimationLibrary.get_animation_track_names(q)}; lost = [b for b, k in K.items() if b.lower() not in {x.lower() for x in has} and not k['still']]; c = q.controller; c.open_bracket('port', False); no = []; m_ = max(len(k['at']) for k in K.values()); m_ == unreal.AnimationLibrary.get_num_keys(q) or c.set_number_of_frames(unreal.FrameNumber(m_ - 1), False); real = {x.lower(): x for x in has}
        if lost: raise RuntimeError(f'these bones move but have no track: {lost}')
        for b, k in K.items():
            if b.lower() in real: ok = c.set_bone_track_keys(real[b.lower()], [V(*p) for p in k['at']], [unreal.Quat(*t) for t in k['turn']], [V(1, 1, 1)] * len(k['at']), False); ok or no.append(b)
        c.close_bracket(False); LIB.save_asset(dst, False); say('clip', dst, len(has), 'tracks, refused', no); yield 2
        # CHECK: the finished clip, bone by bone, against the mirrored bones
        J = json.load(open(os.path.join(OUT, f'{who}_{b_}_bones.json'))); X = unreal.AnimPoseExtensions; o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', unreal.load_asset(f'/Game/Motion/Body/{who}')); o.set_editor_property('evaluation_type', unreal.AnimDataEvalType.RAW); far = {}
        for i in range(0, len(J['frames']), 3):
            p = X.get_anim_pose_at_frame(q, i, o)
            for b, at_ in J['frames'][i].items(): far[b] = max(far.get(b, 0), (X.get_bone_pose(p, b, unreal.AnimPoseSpaces.WORLD).translation - V(*at_)).length())
        w = sorted(far, key=far.get)[-5:]; say('farthest from the mirrored bones, cm:', {b: round(far[b], 3) for b in w})
        if far[w[-1]] > .05: raise RuntimeError(f'{who}: {b_} is not what rowbody.py worked out')
