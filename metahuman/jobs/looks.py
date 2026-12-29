# looks.py: many skins, brows or hair styles on one saved person in the light and camera of review.py, for a contact sheet. Nothing is saved to the person.
# out/looks.json: [{"tag", "skin": {..}, "wear": {slot: item}, "colour": {slot: {Melanin..}}, "lips": [r, g, b, opacity], "view": "front"}] -> out/look_<tag>_<view>.png. ./job.sh jobs/looks.py 600 with a graphics editor
import json
exec(open(os.path.join(HERE, 'jobs', 'match.py')).read().split('def work():')[0], globals()); exec(open(os.path.join(HERE, 'jobs', 'review.py')).read().split('def work():')[0], globals())
def work():
    global NAME
    L = json.load(open(os.path.join(OUT, 'looks.json'))); bounce = studio(); c = unreal.load_asset('/Game/Face/' + J['name']); base = {k: dict(v) for k, v in COLOUR.items()}
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open the person')
    for k in L:
        if k.get('skin'): q = c.skin_settings; q.skin = put(q.skin, **{**SKIN, **k['skin']}); S.commit_skin_settings(c, q)
        if k.get('lips'): m = c.makeup_settings; m.lips = put(m.lips, type=unreal.MetaHumanCharacterLipsMakeupType.NATURAL, color=unreal.LinearColor(*k['lips'][:3], 1), opacity=k['lips'][3], roughness=.4, metalness=0.0); S.commit_makeup_settings(c, m)
        if k.get('face'):                                            # foundation, blush: {"foundation": {"intensity"..}, "blush": {..}}
            m = c.makeup_settings; G = k['face']; col = lambda v: unreal.LinearColor(*v, 1)
            if 'foundation' in G: g = dict(G['foundation']); g['color'] = col(g['color']); m.foundation = put(m.foundation, apply_foundation=True, **g)
            if 'blush' in G: g = dict(G['blush']); g['color'] = col(g['color']); g['type'] = getattr(unreal.MetaHumanCharacterBlushMakeupType, g['type']); m.blush = put(m.blush, **g)
            S.commit_makeup_settings(c, m)
        if k.get('iris'):
            e = c.eyes_settings
            for q in ('eye_left', 'eye_right'): y = getattr(e, q); y.cornea = put(y.cornea, size=k['iris']); setattr(e, q, y)
            S.commit_eyes_settings(c, e)
        if k.get('lash'): h = c.head_model_settings; h.eyelashes = put(h.eyelashes, type=getattr(unreal.MetaHumanCharacterEyelashesType, k['lash'])); S.commit_head_model_settings(c, h)
        for slot, item in k.get('wear', {}).items(): wear(c, slot, item)
        for slot, v in k.get('colour', {}).items(): COLOUR[slot] = {**base[slot], **v}
        S.assemble_for_preview(c); colour(c); yield 6; a = S.spawn_meta_human_actor(c); yield 20; NAME = 'look_' + k['tag']
        yield from shoot(k.get('view', 'front'), J['cams'][k.get('view', 'front')], k.get('width', 560)); A.destroy_actor(a); yield 3
    close_person(c, forget=True); A.destroy_actor(bounce); yield tidy()
