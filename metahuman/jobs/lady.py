# four women mixed from regions of three faces; PICK says which ones to do now
import json, random
PICK = 'PICKED'.split(',')
WHO = {
 'L1': dict(recipe={'*': dict(Aera=.7, Tuya=.3), 'eyes': dict(Aera=1), 'undereye': dict(Aera=1), 'nose': dict(Tuya=.6, Etta=.4), 'mouth': dict(Aera=.5, Etta=.5), 'jaw': dict(Tuya=.7, Aera=.3), 'chin': dict(Tuya=.7, Aera=.3)}, seed=0, noise=0, hair='Hair/WI_Hair_S_UpdoBuns', skin=(.27, .10, 34)),
 'L2': dict(recipe={'*': dict(Tuya=.65, Aera=.35), 'eyes': dict(Tuya=.8, Aera=.2), 'nose': dict(Aera=1), 'mouth': dict(Tuya=.7, Aera=.3), 'jaw': dict(Aera=.6, Tuya=.4)}, seed=0, noise=0, hair='Hair/WI_Hair_S_UpdoBuns', skin=(.24, .06, 34)),
 'L3': dict(recipe={'*': dict(Etta=.45, Aera=.55), 'eyes': dict(Aera=.6, Tuya=.4), 'undereye': dict(Aera=1), 'nose': dict(Etta=.7, Tuya=.3), 'mouth': dict(Aera=.8, Tuya=.2), 'jaw': dict(Etta=.6, Tuya=.4)}, seed=0, noise=0, hair='Hair/WI_Hair_S_UpdoBuns', skin=(.30, .15, 34)),
 'L4': dict(recipe={'*': dict(Aera=.5, Tuya=.25, Etta=.25), 'eyes': dict(Aera=.5, Tuya=.5)}, seed=7, noise=.45, hair='Hair/WI_Hair_S_UpdoBuns', skin=(.21, .12, 34)),
}
def black(c):
    # black hair and brows: the colour is a setting of each hair piece
    inst = S.get_preview_collection(c).default_instance
    for sel in inst.get_slot_selection_data():
        s = sel.selection; slot = str(s.slot_name)
        if slot not in ('Hair', 'Eyebrows', 'Eyelashes'): continue
        P = {str(p.name): p for p in inst.get_instance_parameters(item_path=unreal.MetaHumanPaletteItemPath(item_key=s.selected_item))}
        if FIRST: say(slot, sorted(P))
        for k, v in (('Melanin', 1.0 if slot == 'Hair' else .9), ('Redness', 0.0)):
            if k in P: P[k].set_float(value=v)
    FIRST.clear()
FIRST = [1]
def work():
    D = json.load(open(os.path.join(OUT, 'faces.json'))); c = open_person('Aera', '/Game/Lady/Lady')
    for n in PICK:
        w = WHO[n]; v = mix(D, w['recipe']); r = random.Random(w['seed']); P = split(v)
        for k, (h, q) in enumerate(P):
            if w['noise']:                                                   # small personal differences, the same on both sides of the face
                twin = {2: 1, 6: 5, 8: 7, 10: 9, 12: 11, 15: 14, 21: 20}.get(k)
                if twin is None: q[:] = [x + r.gauss(0, w['noise']) for x in q]
        S.set_face_model_coefficients(c, joined(P)); S.commit_face_state(c); s = c.skin_settings; k = s.skin; k.u, k.v, k.face_texture_index = w['skin']; s.skin = k; S.commit_skin_settings(c, s)
        wear(c, 'Hair', w['hair']); S.assemble_for_preview(c); yield 10; black(c); a = S.spawn_meta_human_actor(c); yield 60; at = face_of(a); say(n, 'strength', [round(rms(q), 2) for h, q in split(S.get_face_model_coefficients(c))][:8], memory())
        yield from picture(at, 88, 20, 'warmup.png', settle=40)
        for tag, turn in (('front', 0), ('three', 40)): yield from picture(at, 88, turn, f'{n}_{tag}.png', settle=25, fov=19.5)
        A.destroy_actor(a) if unreal.SystemLibrary.is_valid(a) else None; a = None; yield 5; yield tidy(); say(n, 'tidied', memory())
    close_person(c)
