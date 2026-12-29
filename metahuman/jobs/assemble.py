# assemble.py: Epic's own last step for the people: full rig and high-resolution skin from Epic's service, then the light game versions (/Game/Built/<name>). Without them a man exists only as an open preview, 1 to 3 GB each.
# NEEDS THE OWNER: Epic's sign-in opens in the browser the first time, the owner signs in (15 minutes of time, run.sh). The service receives the points of head, eyes and teeth and some settings, for the skin only the number of its pattern; no photo.
# The owner's yes covers the six crew men (27 Dec) and Face3, Face4, Lady2 (28 Dec). Any other head: ask first, never add it here without it. The women get the body the coat was cut on (out/body.json).
# out/assemble.json: {"who": ["Kelvin", ...], "quality": "HIGH", "dry": true, "again": true}: dry sends nothing, it only opens each man and tries Epic's commands and settings. Skips men who are assembled (again: does them anew) and the steps a man already has.
import json
ALLOWED = ('Kelvin', 'Bo', 'MixA', 'MixB', 'MixC', 'MixD', 'Face3', 'Face4', 'Lady2'); WHERE = dict(Face3='/Game/Face/Face3', Face4='/Game/Face/Face4', Lady2='/Game/Lady/Lady2'); BODY = dict(Height=165, Chest=84, Underbust=73, Waist=66, Hip=91)
def since(start):
    with open(os.path.join(OUT, 'live.log'), 'rb') as f: f.seek(start); return f.read().decode('utf8', 'replace').splitlines()
def size(): return os.path.getsize(os.path.join(OUT, 'live.log'))
class Rigged:              # a script cannot ask whether the face has its rig; Epic's own reason why a man cannot be assembled yet tells it: 'not rigged', then 'missing textures'
    def __init__(self, c): self.c = c; self.at = size(); self.t = 0; self.yes = False
    def __call__(self):
        why = [l for l in since(self.at) if 'Failed to build MetaHuman' in l]
        if why: self.yes = 'missing textures' in why[-1]
        if time.time() - self.t > 3: self.at = size(); self.t = time.time(); self.yes = S.can_build_meta_human(self.c, True) or self.yes
        return self.yes
def failed(start):          # Epic's commands tell a script nothing about a failure, only the log does
    bad = [l[l.index('LogMetaHuman'):][:200] for l in since(start) if 'LogMetaHuman' in l and 'Error:' in l and 'Failed to build MetaHuman' not in l]
    return [l for l in bad if any(w in l.lower().split('error:', 1)[1] for w in ('failed', 'error', 'not logged in', 'unable', 'invalid'))]
def wait(what, ask, done, most=600, tries=4):          # asks, waits, asks again after a failure (27 Dec: pictures from the USA did not connect in 30 s; the limit is 240 s now, run.sh)
    for k in range(tries):
        log = size(); ask(); t = time.time(); told = 0; bad = []
        while time.time() - t < most:
            if done(): say(what, 'there after', round(time.time() - t), 's, try', k + 1, memory()); return
            bad = failed(log)
            if bad: break
            if time.time() - t > told + 60: told += 60; say(what, 'waiting', told, 's')
            yield 20
        say(what, 'try', k + 1, 'failed:', bad[:2] or f'nothing after {most} s'); yield 200
    raise RuntimeError(f'{what}: failed {tries} times')
def paint(c):
    """Epic's own painting of brows, moustache and beard on the skin under the hair cards, from close up on. Epic starts it only at the far version 5 (GroomTextureMinLOD): then the thin cards stand on bare pale skin and the brows look grey (28 Dec). Only in memory, Epic's files stay as they are"""
    done = {}; there = [p.split('.')[0] for k in ('Eyebrows', 'Beards', 'Mustaches') for p in LIB.list_assets(f'{MH}/Grooms/Bindings/{k}') if '/WI_' in p]
    for sel in S.get_preview_collection(c).default_instance.get_slot_selection_data():
        q = sel.selection
        if str(q.slot_name) not in ('Eyebrows', 'Beard', 'Mustache'): continue
        key = q.selected_item.export_text(); p = next((p for p in there if p.split('/')[-1] + '.' in key or p.split('/')[-1] + '"' in key), None)
        if not p: done[str(q.slot_name)] = key[:160]; continue
        w = unreal.load_asset(p).get_pipeline(); was = w.get_editor_property('groom_texture_min_lod'); w.set_editor_property('groom_texture_min_lod', 0); done[str(q.slot_name)] = (p.split('/')[-1], 'painted from', was, '->', w.get_editor_property('groom_texture_min_lod'), str(w.get_editor_property('baked_groom_texture'))[-60:], str(w.get_editor_property('lod_transition')))
    say('painted hair', done)
def settings(cls, **k): p = cls(); [p.set_editor_property(a, b) for a, b in k.items()]; return p
def work():
    J = json.load(open(os.path.join(OUT, 'assemble.json'))); wrong = [n for n in J['who'] if n not in ALLOWED]
    if wrong: raise RuntimeError(f'the owner has not allowed these: {wrong}')
    skin_ = settings(unreal.MetaHumanCharacterTextureRequestParams, report_progress=False, blocking=False); rig_ = settings(unreal.MetaHumanCharacterAutoRiggingRequestParams, report_progress=False, blocking=False, rig_type=unreal.MetaHumanRigType.JOINTS_ONLY)
    for n in J['who']:
        if LIB.does_asset_exist(f'/Game/Built/{n}/BP_{n}') and not J.get('again'): say(n, 'is assembled already'); continue
        path = WHERE.get(n, f'/Game/Crew/{n}')
        if n in WHERE:          # Epic paints a grey undershirt on the skin, it shows above her bodice. Switched off before she is opened: commit_skin_settings would throw her detailed skin away
            c = unreal.load_asset(path); q = c.skin_settings; k = q.skin; was = k.get_editor_property('show_top_underwear'); k.set_editor_property('show_top_underwear', False); now = c.skin_settings.skin.get_editor_property('show_top_underwear'); say(n, 'undershirt', was, '->', now)
            if now: raise RuntimeError(f'{n}: the undershirt stays on')
        c = open_person(path, path); yield 10
        if n in WHERE: say(n, 'body', resize(c, BODY)); yield 5
        skin = lambda: c.get_editor_property('has_high_resolution_textures'); ready = lambda: S.can_build_meta_human(c, False)
        b = settings(unreal.MetaHumanCharacterEditorBuildParameters, pipeline_type=unreal.MetaHumanDefaultPipelineType.OPTIMIZED, pipeline_quality=getattr(unreal.MetaHumanQualityLevel, J.get('quality', 'HIGH')), absolute_build_path='/Game/Built', common_folder_path='/Game/Built/Common', name_override=n); say(n, 'open; skin', skin(), 'ready to assemble', ready(), memory())
        if not J.get('dry'):
            rigged = Rigged(c); rigged(); yield 200; rigged()          # the rig first: only this request opens Epic's sign-in page, the one for the skin just gives up (27 Dec)
            if not rigged(): say(n, 'asking for the rig; the owner may have to sign in at Epic in the browser now'); yield from wait(f'{n}: rig', lambda: S.request_auto_rigging(c, rig_), rigged, 1000); LIB.save_loaded_asset(c)
            if not skin(): yield from wait(f'{n}: skin', lambda: S.request_texture_sources(c, skin_), skin); LIB.save_loaded_asset(c)
            t = time.time()          # the last request needs some moments to close
            while not ready() and time.time() - t < 90: yield 60
            if not S.can_build_meta_human(c, True): yield 60; raise RuntimeError(f"{n}: rig and skin are there, but Epic still refuses: {[l[-160:] for l in since(0) if 'Failed to build MetaHuman' in l][-1:]}")
            bare(c); yield 6; paint(c); yield 6; log = size(); t = time.time()
            try: S.build_meta_human(c, b)
            except RuntimeError as e: say(n, 'Unreal complained during the assembly:', str(e)[:230])          # Python turns every error line of that time into a failure, also one about a loose wire in Epic's own Face_ControlBoard_CtrlRig; the log below says whether the assembly itself went well
            yield 10; good = any('MetaHuman Character assembly succeeded' in l for l in since(log)); say(n, 'assembly', 'succeeded' if good else 'FAILED', 'after', round(time.time() - t), 's')
            if not good: raise RuntimeError(f'{n}: the assembly did not succeed; look for LogMetaHuman in out/live.log')
            saved = LIB.save_directory('/Game/Built', only_if_is_dirty=True, recursive=True); yield 60; got = LIB.list_assets(f'/Game/Built/{n}'); disk = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Built', n); files = sum(len(q) for _, _, q in os.walk(disk)); say(n, 'saved', saved, 'assets', len(got), 'files on disk', files, memory())
            if not files: raise RuntimeError(f'{n}: Epic made no files; look for LogMetaHuman in out/live.log')
        close_person(c, forget=True); c = None; yield tidy()
    say('assembly done', memory())
