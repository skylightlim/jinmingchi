# mixmen.py: more men for the boat, mixed from Epic's own people inside Epic's face model (Epic has only two East Asian men, Kelvin and Bo). Skin, eyes, hair and beards stay Epic's.
# Skull, ears and neck stay those of the man whose body he has, so that man's robe and hat fit him. out/mixmen.json: {"who": ["A", ...], "save": false} -> out/mix_<name>_<front|three>.png; "save": true keeps him as /Game/Crew/Mix<name>, without pictures
import json
WHO = {
 'A': dict(body='Kelvin', recipe={'*': dict(Bo=.55, Kelvin=.45), 'eyes': dict(Bo=1), 'undereye': dict(Bo=1), 'nose': dict(Bo=.5, Kelvin=.5), 'mouth': dict(Bo=.7, Kelvin=.3), 'jaw': dict(Kelvin=.6, Bo=.4)}, skin=('Bo', 'Bo'), wear={'Mustache': 'Mustaches/WI_Mustache_S_Uneven', 'Beard': 'Beards/WI_Goatee_M_Soulpatch'}, grey=0),
 'B': dict(body='Kelvin', recipe={'*': dict(Kelvin=.6, Bo=.4), 'eyes': dict(Kelvin=.5, Bo=.5), 'mouth': dict(Bo=.6, Tuya=.4), 'cheeks': dict(Walter=.5, Kelvin=.5), 'undereye': dict(Walter=.5, Bo=.5)}, skin=('Kelvin', 'Walter'), wear={'Mustache': 'Mustaches/WI_Mustache_L_Scraggly', 'Beard': 'Beards/WI_Goatee_L_Wavy'}, grey=.85),
 'C': dict(body='Kelvin', recipe={'*': dict(Kelvin=.5, Tuya=.5), 'eyes': dict(Tuya=.7, Kelvin=.3), 'brows': dict(Kelvin=1), 'jaw': dict(Kelvin=.8, Tuya=.2), 'chin': dict(Kelvin=.8, Tuya=.2)}, skin=('Kelvin', 'Kelvin'), wear={'Mustache': None, 'Beard': None}, grey=0),
 'D': dict(body='Bo', recipe={'*': dict(Bo=.5, Kelvin=.5), 'eyes': dict(Kelvin=1), 'undereye': dict(Kelvin=1), 'nose': dict(Kelvin=.7, Bo=.3), 'jaw': dict(Bo=.8, Kelvin=.2)}, skin=('Kelvin', 'Bo'), wear={'Mustache': 'Mustaches/WI_Mustache_S_Full', 'Beard': 'Beards/WI_Beard_S_Full'}, grey=0),
}
def hairs(c, grey):
    """black hair and beard, or grey: the colour is a setting of each hair piece"""
    inst = S.get_preview_collection(c).default_instance; seen = {}
    for sel in inst.get_slot_selection_data():
        s = sel.selection; slot = str(s.slot_name); P = {str(p.name): p for p in inst.get_instance_parameters(item_path=unreal.MetaHumanPaletteItemPath(item_key=s.selected_item))}; seen[slot] = sorted(P)
        if slot not in ('Hair', 'Eyebrows', 'Beard', 'Mustache'): continue
        for k, v in (('Melanin', 1.0), ('Redness', 0.0), ('Whiteness', grey if slot != 'Eyebrows' else grey * .7)):
            q = next((P[x] for x in P if x.replace(' ', '').lower() == k.lower()), None)
            if q: q.set_float(value=v)
    return seen
def work():
    J = json.load(open(os.path.join(OUT, 'mixmen.json'))); D = json.load(open(os.path.join(OUT, 'faces.json'))); skin = {}
    for n in ('Kelvin', 'Bo', 'Walter'):
        c = open_person(n); k = c.skin_settings.skin; D[n] = dict(coef=list(S.get_face_model_coefficients(c))); skin[n] = (k.u, k.v, k.face_texture_index); close_person(c, forget=True); c = None; yield tidy()
    say('skins', skin, memory())
    for i, n in enumerate(J['who']):
        w = WHO[n]; R = dict(w['recipe']); R.update({r: {w['body']: 1} for r in ('skull', 'ears', 'neck')}); at_ = f'/Game/Crew/Mix{n}' if J.get('save') else f'/Game/Tmp/Mix{n}'; c = open_person(w['body'], at_)
        if J.get('save'): close_person(c); c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE; S.try_add_object_to_edit(c); yield 2
        S.set_face_model_coefficients(c, mix(D, R)); S.commit_face_state(c); s = c.skin_settings; k = s.skin; k.u, k.v = skin[w['skin'][0]][:2]; k.face_texture_index = skin[w['skin'][1]][2]; s.skin = k; S.commit_skin_settings(c, s)
        bare(c); [wear(c, a, b) for a, b in w['wear'].items()]; S.assemble_for_preview(c); yield 10; seen = hairs(c, w['grey']); i or say('hair pieces', sorted(seen))
        if J.get('save'): S.on_edit_preview_collection(c); say(at_, 'saved', LIB.save_asset(at_, False), memory()); yield 2; close_person(c); c = None; yield tidy(); continue
        a = S.spawn_meta_human_actor(c); yield 50; at = face_of(a); say(n, 'strength', [round(rms(q), 2) for h, q in split(S.get_face_model_coefficients(c))], memory())
        if i == 0: yield from picture(at, 160, 20, 'warmup.png', settle=60)
        for tag, turn in (('three', 20), ('front', 0)): yield from picture(at, 160, turn, f'mix_{n}_{tag}.png', fov=11.5, w=640, h=800, settle=25)
        A.destroy_actor(a); a = None; yield 3; close_person(c, forget=True); c = None; yield tidy()
    say('mixed men done', memory())
