# probe.py: what Creator's body sliders are called and allow, and how far each face lies from Epic's average face, region by region. Changes nothing. -> out/probe.json
import json
def work():
    R = {}
    for path in ('/Game/Face/Face1', '/Game/Face/Face2', '/Game/Lady/Lady2', f'{MH}/Presets/Aoi', f'{MH}/Presets/Sook-ja', f'{MH}/Presets/Aera', f'{MH}/Presets/Tuya', f'{MH}/Presets/Vivian', f'{MH}/Presets/Etta'):
        c = unreal.load_asset(path) if path.startswith('/Game') else open_person(path.split('/')[-1], '/Game/Tmp/' + path.split('/')[-1].replace('-', '_'))
        if path.startswith('/Game') and not S.try_add_object_to_edit(c): say('cannot open', path); continue
        yield 1; co = list(S.get_face_model_coefficients(c)); t0 = time.time(); S.set_face_model_coefficients(c, co); a = time.time() - t0; m = [[p.x, p.y, p.z] for p in S.get_face_landmarks(c)]
        R[path] = dict(coef=co, marks=m, body=[{k: (str(getattr(b, k)) if k == 'name' else float(getattr(b, k))) for k in ('name', 'is_active', 'target_measurement', 'min_measurement', 'max_measurement')} for b in S.get_body_constraints(c)])
        say(path, 'set in', round(a, 3), 's; strength', {r: round(max(rms(split(co)[k][1]) for k in ks), 2) for r, ks in REGION.items()}); close_person(c); yield 1
    json.dump(R, open(os.path.join(OUT, 'probe.json'), 'w'))
