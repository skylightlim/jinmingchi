# match.py: Epic's own skin, eyes, lashes, brows and hair set to look like the woman in references/face (sheet.jpeg). Only Creator settings; the head shape comes from fit.py. out/look.json: {"name"}
# Then look.py takes the pictures; leave "skin" out of its look.json, or it replaces the skin below.
import json
SKIN = dict(u=.17, v=.23, face_texture_index=45, body_texture_index=1, roughness=1.0)       # u 0 light..1 dark, v 0 yellow..1 pink. 45: young, clean, even; picked from a sheet of nine (try.py)
ACCENT = dict(under_eye=dict(lightness=.6))                                                  # .5 = leave the texture as it is
HAIR, BROWS = 'Hair/WI_Hair_S_LowPonytail', 'Eyebrows/WI_Eyebrows_M_Thick'                    # else Hair/WI_Hair_M_BobSlick, Hair/WI_Hair_L_Straight; Eyebrows/WI_Eyebrows_M_Messy, WI_Eyebrows_M_Natural
COLOUR = dict(Hair=dict(Melanin=.98, Redness=.05), Eyebrows=dict(Melanin=.97, Redness=.03), Eyelashes=dict(Melanin=.95, Redness=0.0))
def put(o, **kw):
    for k, v in kw.items():
        if not hasattr(o, k): raise AttributeError(f'{type(o).__name__} has no {k}')
        setattr(o, k, v)
    return o
def skin(c):
    q = c.skin_settings; q.skin = put(q.skin, **SKIN); q.freckles = put(q.freckles, mask=unreal.MetaHumanCharacterFrecklesMask.NONE)
    q.accents = put(unreal.MetaHumanCharacterAccentRegions(), **{k: put(unreal.MetaHumanCharacterAccentRegionProperties(), **v) for k, v in ACCENT.items()}); S.commit_skin_settings(c, q)
    m = c.makeup_settings; m.foundation = put(m.foundation, apply_foundation=False); m.eyes = put(m.eyes, type=unreal.MetaHumanCharacterEyeMakeupType.NONE); m.blush = put(m.blush, type=unreal.MetaHumanCharacterBlushMakeupType.NONE)
    m.lips = put(m.lips, type=unreal.MetaHumanCharacterLipsMakeupType.NATURAL, color=unreal.LinearColor(.44, .10, .08, 1), opacity=.55, roughness=.4, metalness=0.0); S.commit_makeup_settings(c, m)      # coral; metalness is 1 by default
def eyes(c):
    # dark brown: the iris of Epic's Etta, a little larger, with a clean light sclera
    L = lambda *a: unreal.LinearColor(*a)
    iris = put(unreal.MetaHumanCharacterEyeIrisProperties(), pattern=unreal.MetaHumanCharacterEyesIrisPattern.IRIS006, primary_color_u=.9617, primary_color_v=.6328, secondary_color_u=.98, secondary_color_v=.4, color_blend=.6, color_blend_softness=.3,
               shadow_details=.75, limbal_ring_size=.7965, limbal_ring_softness=.1, limbal_ring_color=L(.5813, .5813, .5813, 1), global_saturation=1.0, global_tint=L(.42, .25, .17, 1))
    pupil = put(unreal.MetaHumanCharacterEyePupilProperties(), dilation=.97, feather=.68); cornea = put(unreal.MetaHumanCharacterEyeCorneaProperties(), size=.17, limbus_softness=.06, limbus_color=L(.85, .8925, 1, 1))
    sclera = put(unreal.MetaHumanCharacterEyeScleraProperties(), rotation=.5, use_custom_tint=True, tint=L(.93, .88, .87, 1), transmission_spread=.12, transmission_color=L(.5406, .4881, .4826, 1), vascularity_intensity=.35, vascularity_coverage=.18)
    one = lambda: put(unreal.MetaHumanCharacterEyeProperties(), iris=iris, pupil=pupil, cornea=cornea, sclera=sclera); S.commit_eyes_settings(c, put(unreal.MetaHumanCharacterEyesSettings(), eye_left=one(), eye_right=one()))
def lashes(c):
    # the type also puts on Epic's matching strand lashes (WI_Eyelashes_S_Fine)
    h = c.head_model_settings; h.eyelashes = put(h.eyelashes, type=unreal.MetaHumanCharacterEyelashesType.SHORT_FINE, melanin=COLOUR['Eyelashes']['Melanin'], redness=COLOUR['Eyelashes']['Redness'], salt_and_pepper=0.0, enable_grooms=True); S.commit_head_model_settings(c, h)
def colour(c):
    # each hair piece has its own colour settings; they exist only after assemble_for_preview and are saved only by on_edit_preview_collection
    inst = S.get_preview_collection(c).default_instance; seen = set()
    for sel in inst.get_slot_selection_data():
        s = sel.selection; slot = str(s.slot_name)
        if slot not in COLOUR: continue
        P = {str(p.name): p for p in inst.get_instance_parameters(item_path=unreal.MetaHumanPaletteItemPath(item_key=s.selected_item))}
        for k, v in COLOUR[slot].items():
            if k in P: P[k].set_float(value=v); seen.add(slot)
            else: say('no', k, 'on', slot, sorted(P))
        say(slot, s.selected_item.to_asset_name_string(), {k: P[k].get_float() for k in COLOUR[slot] if k in P})
    S.on_edit_preview_collection(c)
    if set(COLOUR) - seen: say('NOT coloured:', *sorted(set(COLOUR) - seen))
def match_face(c):
    """everything except the head shape, on an open character; it does not save"""
    c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE           # a new character shows Epic's coloured topology map instead of skin; this is read only when it is opened, see work()
    skin(c); eyes(c); bare(c); wear(c, 'Hair', HAIR); wear(c, 'Eyebrows', BROWS); lashes(c); S.assemble_for_preview(c); colour(c)
def work():
    n = json.load(open(os.path.join(OUT, 'look.json')))['name']; dst = f'/Game/Face/{n}'; c = unreal.load_asset(dst)
    if not c: raise RuntimeError(f'no {dst}')
    close_person(c); c.preview_material_type = unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    if not S.try_add_object_to_edit(c): raise RuntimeError('could not open the person')
    say('open', dst, memory()); yield 10
    match_face(c); yield 30; k = c.skin_settings.skin; say('skin', round(k.u, 3), round(k.v, 3), k.face_texture_index, '| lashes', c.head_model_settings.eyelashes.type, '| iris', c.eyes_settings.eye_left.iris.pattern)
    if not LIB.save_asset(dst, False): raise RuntimeError('not saved')
    close_person(c); yield tidy(); say('saved', dst, memory())
