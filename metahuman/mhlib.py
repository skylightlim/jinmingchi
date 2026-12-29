# mhlib.py: shared pieces for the MetaHuman scripts: an empty room with portrait light, opening a person, hair, pictures, and a step-by-step runner.
import math, os, time, traceback, unreal
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); T0 = time.time(); V, Rt = unreal.Vector, unreal.Rotator
S = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem); A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem); LIB = unreal.EditorAssetLibrary
MH = '/MetaHumanCharacter/Optional'
def say(*a): unreal.log_warning(f'[mh {time.time()-T0:6.1f}s] ' + ' '.join(str(x) for x in a))
def light(kind, at, look, power, size=60, color=(1, 1, 1)):
    l = A.spawn_actor_from_class(kind, at, unreal.MathLibrary.find_look_at_rotation(at, look)); c = l.get_component_by_class(unreal.LightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property('intensity_units', unreal.LightUnits.CANDELAS); c.set_intensity(power); c.set_light_color(unreal.LinearColor(*color)); c.set_editor_property('attenuation_radius', 1500)
    if kind is unreal.RectLight: c.set_editor_property('source_width', size); c.set_editor_property('source_height', size)
    return l
def room(ev=0.0, gray=.62):
    """a pale photo studio with soft, even light, like the light in references/face"""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level('/Game/Room'); face = V(0, 0, 160)
    light(unreal.RectLight, V(-90, 165, 215), face, 6.0, 150, (1, .97, .93)); light(unreal.RectLight, V(110, 160, 170), face, 3.6, 170, (.95, .97, 1)); light(unreal.RectLight, V(70, -130, 235), face, 2.5, 80); light(unreal.PointLight, V(0, -110, 40), V(0, -230, 150), 3.0, 0)
    sky = A.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 300)); c = sky.get_component_by_class(unreal.SkyLightComponent); c.set_mobility(unreal.ComponentMobility.MOVABLE); cube = unreal.load_asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap')
    if cube: c.set_editor_property('source_type', unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP); c.set_editor_property('cubemap', cube)
    c.set_intensity(.45); pp = A.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)); pp.set_editor_property('unbound', True); s = pp.get_editor_property('settings')
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=ev, vignette_intensity=0.0, bloom_intensity=0.0).items(): s.set_editor_property('override_' + k, True); s.set_editor_property(k, v)
    pp.set_editor_property('settings', s); plane = unreal.load_asset('/Engine/BasicShapes/Plane'); mat = unreal.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
    walls = [(V(-260 * math.sin(t), -260 * math.cos(t), 150), V(math.sin(t), math.cos(t), 0)) for t in (math.radians(10 * i) for i in range(36))]                     # all round, so every view has the same background
    for at, out, size in [(p, n, 3.2) for p, n in walls] + [(V(0, 0, -.2), V(0, 0, 1), 12)]:
        w = A.spawn_actor_from_object(plane, at, unreal.MathLibrary.make_rot_from_z(out)); w.set_actor_scale3d(V(size, size, 1)); m = w.static_mesh_component.create_dynamic_material_instance(0, mat); m.set_vector_parameter_value('Color', unreal.LinearColor(gray, gray, gray))
def frame(at, dist, turn, up=0.0, fov=22.0):
    a = math.radians(turn); eye = at + V(math.sin(a) * dist, math.cos(a) * dist, up); c = A.spawn_actor_from_class(unreal.CameraActor, eye, unreal.MathLibrary.find_look_at_rotation(eye, at)); k = c.camera_component; k.set_field_of_view(fov); k.set_editor_property('constrain_aspect_ratio', False); return c
def picture(at, dist, turn, name, up=0.0, fov=22.0, w=600, h=750, settle=8):
    cam = frame(at, dist, turn, up, fov); yield settle; unreal.AutomationLibrary.finish_loading_before_screenshot(); t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, os.path.join(OUT, name), cam); k = 0
    while t and not t.is_task_done() and k < 900: k += 1; yield 1
    say('picture', name, 'ok' if not t or t.is_task_done() else 'NOT finished'); yield 2; A.destroy_actor(cam)
def open_person(src, dst=None):
    dst = dst or '/Game/Look/' + src.replace('-', '_'); c = unreal.load_asset(dst) if LIB.does_asset_exist(dst) else LIB.duplicate_asset(f'{MH}/Presets/{src}' if '/' not in src else src, dst)
    if not S.try_add_object_to_edit(c): raise RuntimeError(f'{src} could not be opened')
    return c
def close_person(c, forget=False):
    if S.is_object_added_for_editing(c): S.remove_object_to_edit(c)
    if forget: p = c.get_outermost(); del c; unreal.SystemLibrary.collect_garbage(); unreal.EditorLoadingAndSavingUtils.unload_packages([p])
def tidy():
    unreal.SystemLibrary.collect_garbage(); return 3
def memory():
    if os.name == 'nt':          # the 5060 (on5060.sh)
        import ctypes as C; M = type('M', (C.Structure,), {'_fields_': [('n', C.c_ulong), ('load', C.c_ulong)] + [(k, C.c_ulonglong) for k in ('all', 'free', 'pall', 'pfree', 'vall', 'vfree', 'x')]}); m = M(); m.n = C.sizeof(M); C.windll.kernel32.GlobalMemoryStatusEx(C.byref(m)); return f'free {m.free / 2**30:.1f} GB, with page file {m.pfree / 2**30:.1f} GB'
    m = dict(l.split(':', 1) for l in open('/proc/meminfo')); me = dict(l.split(':', 1) for l in open('/proc/self/status') if ':' in l); g = lambda d, k: int(d[k].split()[0]) / 1048576
    return f'editor {g(me, "VmRSS") + g(me, "VmSwap"):.1f} GB, free {g(m, "MemAvailable"):.1f} GB, swap left {g(m, "SwapFree"):.1f} GB'
def wear(c, slot, item):
    """slot 'Hair', 'Eyebrows', ...; item: name of a wardrobe item (Hair/WI_Hair_S_Updo), or None to take it off"""
    live = S.is_object_added_for_editing(c); col = S.get_preview_collection(c) if live else c.internal_collection; inst = col.default_instance      # an open person shows the preview's choices
    if item is None: inst.set_single_slot_selection(slot, unreal.MetaHumanPaletteItemKey())
    else:
        w = unreal.load_asset(f'{MH}/Grooms/Bindings/{item}')
        if not w: say('no such item', item); return
        inst.set_single_slot_selection(slot, col.try_add_item_from_wardrobe_item(slot, w))
    if live: S.on_edit_preview_collection(c)
def bare(c):
    """no T-shirt (its pictures need several GB to prepare), no face fuzz"""
    for slot in ('Outfits', 'Top Garment', 'Bottom Garment', 'Peachfuzz'):
        try: wear(c, slot, None)
        except Exception as e: say('slot', slot, str(e)[:120])
def resize(c, size):
    b = list(S.get_body_constraints(c)); names = {str(x.name): x for x in b}
    for n, v in size.items(): names[n].is_active = True; names[n].target_measurement = v
    S.set_body_constraints(c, b); S.commit_body_state(c); return {str(x.name): round(float(x.target_measurement), 1) for x in S.get_body_constraints(c) if str(x.name) in size}
REGION = dict(skull=(0, 1, 2, 3), forehead=(4,), brows=(5, 6), eyes=(7, 8), undereye=(9, 10), ears=(11, 12), nose=(13,), cheeks=(14, 15), mouth=(16,), chin=(17, 18), neck=(19,), jaw=(20, 21))
def split(c):
    P = []; i = 1
    for k in range(int(round(c[0]))): n = int(round(c[i + 8])); P.append((list(c[i:i + 8]), list(c[i + 9:i + 9 + n]))); i += 9 + n
    return P
def joined(P): return [float(len(P))] + [x for h, v in P for x in (*h, float(len(v)), *v)]
def rms(v): return math.sqrt(sum(x * x for x in v) / len(v))
def mix(D, recipe, character=1.0):
    """recipe: {region or '*': {person: share}}. 0 is the average face, so mixing makes faces dull; every region is pushed back out to the strength its sources had (times character)."""
    Q = {n: split(D[n]['coef']) for n in {p for r in recipe.values() for p in r}}; where = {k: r for r, ks in REGION.items() for k in ks}; out = []
    for k in range(22):
        w = recipe.get(where[k], recipe['*']); t = sum(w.values()); h = [sum(Q[n][k][0][i] * x for n, x in w.items()) / t for i in range(8)]; v = [sum(Q[n][k][1][i] * x for n, x in w.items()) / t for i in range(len(Q[next(iter(w))][k][1]))]
        q = math.sqrt(sum(x * x for x in h[1:5])); h[1:5] = [x / q for x in h[1:5]]; want = sum(rms(Q[n][k][1]) * x for n, x in w.items()) / t * character; f = want / max(1e-6, rms(v)); out.append((h, [x * f for x in v]))
    return joined(out)
def face_of(a):
    ks = a.get_components_by_class(unreal.SkeletalMeshComponent); f = next((k for k in ks if 'face' in k.get_name().lower()), ks[0]); h = f.get_socket_location('head'); return V(h.x, h.y + 6, h.z + 6.5)
def live():
    """stay open and carry out out/job.py whenever it appears; it must define work() like the other scripts. out/job.done says how it ended. 'quit' in it closes the editor."""
    job, done = os.path.join(OUT, 'job.py'), os.path.join(OUT, 'job.done'); room(); yield 5; say('waiting for jobs |', memory())
    while True:
        if not os.path.exists(job): yield 5; continue
        src = open(job).read(); os.remove(job); say('job starts |', memory())
        if src.strip() == 'quit': return
        try: g = dict(globals()); exec(compile(src, 'job.py', 'exec'), g); yield from g['work'](); r = 'ok'
        except Exception: r = traceback.format_exc(); unreal.log_error('[mh] ' + r)
        open(done, 'w').write(r); say('job ended |', memory())
def run(gen):
    st = dict(w=0, h=None)
    def end(): unreal.unregister_slate_post_tick_callback(st['h']); unreal.SystemLibrary.quit_editor()
    def tick(dt):
        if st['w'] > 0: st['w'] -= 1; return
        try: st['w'] = next(gen) or 0
        except StopIteration: say('ALL DONE'); end()
        except Exception: unreal.log_error('[mh] ' + traceback.format_exc()); end()
    st['h'] = unreal.register_slate_post_tick_callback(tick)
