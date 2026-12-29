# face3.py: build /Game/Face/Face3 from Epic's own Aera: head shape from face/natural.py (out/natural.json), skin and eyes from match.py, bun, a young woman's body (out/body.json). Runs without graphics; look with jobs/review.py.
# It refuses to replace a Face3 that exists, unless out/face3.json says {"again": true}.
import json
exec(open(os.path.join(HERE, 'jobs', 'match.py')).read().split('def work():')[0], globals()); exec(open(os.path.join(HERE, 'jobs', 'body.py')).read().split('def work():')[0], globals())
IRIS = .165
HAIR, BROWS = 'Hair/WI_Hair_S_UpdoBuns', 'Eyebrows/WI_Eyebrows_L_Shaded'
# picked with jobs/looks.py from 56 skins, 13 brows and 4 lashes. 36: young, clean, smooth neck, no moles (45 has moles, 81 neck creases); its yellow patches beside the nose go under a light foundation
SKIN.update(face_texture_index=36, u=.17, v=.33, roughness=.85); COLOUR['Eyebrows'] = dict(Melanin=1.0, Redness=0.0); ACCENT = dict(under_eye=dict(lightness=.54))
def finish(c):
    col = lambda *v: unreal.LinearColor(*v, 1); m = c.makeup_settings
    m.foundation = put(m.foundation, apply_foundation=True, color=col(.56, .325, .23), intensity=.20, roughness=.45, concealer=.30)            # warm and thin: a paler one made a mask against ears and neck
    m.blush = put(m.blush, type=unreal.MetaHumanCharacterBlushMakeupType.APPLE, color=col(.55, .14, .10), intensity=.16, roughness=.4)
    m.lips = put(m.lips, type=unreal.MetaHumanCharacterLipsMakeupType.NATURAL, color=col(.32, .070, .055), opacity=.62, roughness=.34, metalness=0.0); S.commit_makeup_settings(c, m)
    e = c.eyes_settings                                                                      # iris .42 of the eye's width, as in the photo (.205 made it .55); a lighter brown, or it reads as black
    for q in ('eye_left', 'eye_right'): y = getattr(e, q); y.cornea = put(y.cornea, size=IRIS); y.iris = put(y.iris, global_tint=unreal.LinearColor(.58, .35, .24, 1)); setattr(e, q, y)
    S.commit_eyes_settings(c, e); h = c.head_model_settings; h.eyelashes = put(h.eyelashes, type=unreal.MetaHumanCharacterEyelashesType.LONG_SLIGHT_CURL); S.commit_head_model_settings(c, h)
def work():
    dst = '/Game/Face/Face3'; J = os.path.join(OUT, 'face3.json'); again = os.path.exists(J) and json.load(open(J)).get('again')
    if LIB.does_asset_exist(dst) and not again: raise RuntimeError('Face3 exists; not replaced')
    c = unreal.load_asset(dst) if LIB.does_asset_exist(dst) else LIB.duplicate_asset(f'{MH}/Presets/Aera', dst)            # changed in place: deleting and making it again in one session gives nothing
    if not c: raise RuntimeError('no person; start a fresh editor')
    close_person(c); c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open the new person')
    yield 2; want = json.load(open(os.path.join(OUT, 'natural.json')))['coef']; S.set_face_model_coefficients(c, want); S.commit_face_state(c); got = list(S.get_face_model_coefficients(c)); say('shape set, largest difference', round(max(abs(a - b) for a, b in zip(want, got)), 4), memory()); yield 2
    bare(c); yield 2                                                           # first: changing the body would refit the preset's T-shirt, which takes many GB
    say('body', resize(c, json.load(open(os.path.join(OUT, 'body.json')))['size'])); yield 2
    match_face(c); finish(c); S.assemble_for_preview(c); colour(c); yield 10; json.dump([[p.x, p.y, p.z] for p in S.get_face_landmarks(c)], open(os.path.join(OUT, 'Face3_landmarks.json'), 'w'))
    if not LIB.save_asset(dst, False): raise RuntimeError('not saved')
    close_person(c); yield tidy(); say('saved', dst, memory())
