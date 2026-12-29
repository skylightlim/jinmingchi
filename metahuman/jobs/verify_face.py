"""./job.sh jobs/verify_face.py from a fresh live.py -nullrhi session."""
import json
import os


def work():
    c = unreal.load_asset('/Game/Face/Face2')
    if not c or not S.try_add_object_to_edit(c):
        raise RuntimeError('Could not open Face2')
    try:
        with open(os.path.join(OUT, 'Face2_landmarks.json')) as f:
            saved = json.load(f)
        current = [[v.x, v.y, v.z] for v in S.get_face_landmarks(c)]
        assert len(current) == len(saved) == 79
        drift = max(abs(x-y) for a,b in zip(saved,current) for x,y in zip(a,b))
        say('reloaded landmark drift, mm', 10*drift)
        if drift > .001:
            raise ValueError('Sculpt changed on reload')
        say('skin', c.skin_settings.skin.face_texture_index, 'eye', c.makeup_settings.eyes.type,
            'lips', c.makeup_settings.lips.color, 'roughness', c.skin_settings.skin.roughness)
        S.assemble_for_preview(c)
        yield 3
        for item in S.get_preview_collection(c).default_instance.get_slot_selection_data():
            sel = item.selection
            if str(sel.slot_name) in ('Hair','Eyebrows','Eyelashes'):
                say(sel.slot_name, sel.selected_item.to_asset_name_string())
        actor = S.spawn_meta_human_actor(c)
        try:
            yield 4
            with open(os.path.join(HERE,'jobs','look.py')) as f:
                exec(f.read().split('def work():')[0], globals())
            face_points(actor, os.path.join(OUT,'Face2_pony_points.bin'))
            say('pivot',face_of(actor))
        finally:
            A.destroy_actor(actor)
    finally:
        close_person(c)
    yield tidy()
