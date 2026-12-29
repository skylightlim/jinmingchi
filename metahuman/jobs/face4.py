# face4.py: /Game/Face/Face4 = Face2 with a longer face and both eyes equally open (face/longer.py -> out/longer.json). Skin, hair, brows, eyes and body stay those of Face2. Runs without graphics; look with jobs/review.py.
import json
def work():
    dst = '/Game/Face/Face4'; c = unreal.load_asset(dst) if LIB.does_asset_exist(dst) else LIB.duplicate_asset('/Game/Face/Face2', dst)      # changed in place when it exists
    if not c: raise RuntimeError('no person; start a fresh editor')
    close_person(c); c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open the new person')
    yield 2; want = json.load(open(os.path.join(OUT, 'longer.json')))['coef']; S.set_face_model_coefficients(c, want); S.commit_face_state(c); got = list(S.get_face_model_coefficients(c)); say('shape set, largest difference', round(max(abs(a - b) for a, b in zip(want, got)), 4), '| iris size', c.eyes_settings.eye_left.cornea.size, c.eyes_settings.eye_right.cornea.size, '| hair kept', memory()); yield 2
    json.dump([[p.x, p.y, p.z] for p in S.get_face_landmarks(c)], open(os.path.join(OUT, 'Face4_landmarks.json'), 'w'))
    if not LIB.save_asset(dst, False): raise RuntimeError('not saved')
    close_person(c); yield tidy(); say('saved', dst, memory())
