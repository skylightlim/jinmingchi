# men.py: photographs Epic's ready-made people as they come (no T-shirt), and prints their body sizes. out/men.json: {"names": [..], "turn": 20} -> out/men_<name>.png. Nothing is saved.
import json
def work():
    J = json.load(open(os.path.join(OUT, 'men.json')))
    for k, n in enumerate(J['names']):
        c = open_person(n); bare(c); S.assemble_for_preview(c); yield 6; b = {str(x.name): round(float(x.target_measurement), 1) for x in S.get_body_constraints(c)}; say(n, {q: b.get(q) for q in ('Height', 'Chest', 'Waist', 'Hip', 'Masculine/Feminine', 'Fat', 'Muscularity')})
        a = S.spawn_meta_human_actor(c); yield 40; at = face_of(a)
        if k == 0: yield from picture(at, 160, 20, 'warmup.png', settle=60)
        yield from picture(at, 160, J.get('turn', 20), f'men_{n}.png', fov=11.5, w=480, h=600, settle=25); A.destroy_actor(a); a = None; yield 3; close_person(c, forget=True); yield tidy()
    say('men done', memory())
