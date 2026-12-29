"""./job.sh jobs/revise.py in live.py -nullrhi. Build Face2 from Face1 once.

All distances are Creator manipulator deltas in cm. They are deliberately
applied as a series of small drags because nearby landmarks act together.
Open the saved asset in a fresh editor for jobs/review.py.
"""
import json
import os

SOURCE = '/Game/Face/Face1'
TARGET = '/Game/Face/Face2'


def landmarks(c):
    return [[p.x, p.y, p.z] for p in S.get_face_landmarks(c)]


def sculpt(c):
    with open(os.path.join(HERE, 'face', 'sculpt.json')) as f:
        spec = json.load(f)
    with open(os.path.join(OUT, 'Face1_landmarks.json')) as f:
        baseline = json.load(f)
    initial = landmarks(c)
    if len(initial) != len(baseline) or any(
        abs(x - y) > .001 for a, b in zip(initial, baseline) for x, y in zip(a, b)
    ):
        raise ValueError('Face1 has changed. Recheck its landmarks before applying this sculpt.')
    moves = spec['moves_cm']
    ids = [int(i) for i in moves]
    drags = [V(*d) for d in moves.values()]
    for _ in range(spec['steps']):
        S.translate_face_landmarks(c, ids, drags)
    S.commit_face_state(c)
    final = landmarks(c)
    with open(os.path.join(OUT, 'Face2_landmarks.json'), 'w') as f:
        json.dump(final, f)
    for l, r in [(2, 29), (63, 43), (3, 30), (48, 32)]:
        width = lambda pts: (pts[r][0] - pts[l][0]) * 10
        say('width mm', l, r, round(width(initial), 2), 'to', round(width(final), 2))


def styling(c):
    # Start from the ponytail, iris and lashes already in Face1.
    wear(c, 'Eyebrows', 'Eyebrows/WI_Eyebrows_M_Swept')
    skin = c.skin_settings
    base = skin.skin
    base.roughness = .94
    skin.skin = base
    accents = skin.accents
    lips = accents.lips
    lips.lightness = .41
    lips.saturation = .56
    accents.lips = lips
    skin.accents = accents
    S.commit_skin_settings(c, skin)
    makeup = c.makeup_settings
    lips = makeup.lips
    lips.color = unreal.LinearColor(.33, .057, .056, 1)
    lips.opacity = .32
    lips.roughness = .2
    makeup.lips = lips
    eye = makeup.eyes
    eye.type = unreal.MetaHumanCharacterEyeMakeupType.THIN_LINER
    eye.primary_color = unreal.LinearColor(.042, .019, .012, 1)
    eye.opacity = .60
    makeup.eyes = eye
    S.commit_makeup_settings(c, makeup)
    S.assemble_for_preview(c)
    inst = S.get_preview_collection(c).default_instance
    for item in inst.get_slot_selection_data():
        sel = item.selection
        if str(sel.slot_name) != 'Eyebrows':
            continue
        path = unreal.MetaHumanPaletteItemPath(item_key=sel.selected_item)
        params = {str(p.name): p for p in inst.get_instance_parameters(item_path=path)}
        params['Melanin'].set_float(value=.75)
        params['Redness'].set_float(value=.04)
        say('brows', sel.selected_item.to_asset_name_string())
    S.on_edit_preview_collection(c)


def work():
    if LIB.does_asset_exist(TARGET):
        raise RuntimeError('Face2 already exists. Refusing to replace an edited character.')
    c = LIB.duplicate_asset(SOURCE, TARGET)
    if not c or not S.try_add_object_to_edit(c):
        raise RuntimeError('Could not open a new copy of Face1')
    try:
        yield 2
        sculpt(c)
        styling(c)
        yield 5
        if not LIB.save_asset(TARGET, False):
            raise RuntimeError('Could not save Face2')
        say('saved', TARGET, memory())
    finally:
        close_person(c)
    yield tidy()
