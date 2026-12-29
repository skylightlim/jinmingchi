# stage.py: what the game needs from the approved models: the map /Game/Game/Lake (lake, plants, stalls, bridge, night light: what stands still; posts and chimes depend on the number of boats, the game places them) and Content/Data/cast.json (which model, material, clip and place everything that moves has; read by game/unreal/.../JmcScreen.cpp). First jobs/lake.py, and on this machine /Game/Boat, Track, Water, Moving, Crew, Built.
# out/stage.json {"make": true (materials M_LakeLive, M_Spark, town at night), "map": true, "add": true (only the lanterns at bridge and pavilions, in the saved map; "ground": true: the ground's materials first), "flame": 120, "moon": .22, "sky": .075, "bias": 0, "shots": as in lake.json, "set": [...]}: pictures out/stage_<name>.png
import json, math
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'water.py')).read().split('\ndef work():')[0], 'water.py', 'exec'), _g)
exec(compile(open(os.path.join(HERE, 'jobs', 'lake.py')).read().split('\ndef work():')[0], 'lake.py', 'exec'), dict_ := dict(_g)); GAME = '/Game/Game'; DATA = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Data')
BODY = dict(Kelvin=('Kelvin', 'MixC', 'MixA', 'MixB'), Bo=('Bo', 'MixD')); FLEET = (('Kelvin', 'Bo', 'MixD', 'MixC', 'MixA', 'MixB'), ('MixC', 'MixD', 'Bo', 'MixA', 'Kelvin', 'MixB'), ('MixA', 'Bo', 'MixD', 'Kelvin', 'MixC', 'MixB'))          # faces for seat 0..3, drummer, steersman; the first line is the approved crew, every face stays on the body it was made for
ten = lambda t: [round(v, 5) for v in (*t.translation.to_tuple(), t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)]
full = lambda a: a.get_path_name()
turned = _g['quat']          # the chime's matrices, in the engine's axes
def still(folder): return [x for x in (unreal.load_asset(p) for p in LIB.list_assets(folder)) if isinstance(x, unreal.StaticMesh)]
def cast():
    ML = unreal.MathLibrary; Q = json.load(open(os.path.join(BO, 'spec.json'))); own = lambda x, at=V(0, 0, 0): dict(mesh=full(x), at=ten(unreal.Transform(at, Rt(0, 0, 0), V(1, 1, 1))), bends=dict(dragon_head=f'{BOATS}/M_LacquerHead.M_LacquerHead', dragon_eye=f'{BOATS}/M_DragonEyeHead.M_DragonEyeHead').get(x.get_name(), '')); B = still(BOATS); of = lambda *n: [x for x in B if any(x.get_path_name().split('/')[3].startswith(q) for q in n)]
    boat = [own(x) for x in of('Hull_', 'Dragon_', 'Flag_', 'Crutch_')] + [own(x, V(Q['drum']['centre_x'], Q['drum']['centre_z'], 4)) for x in of('Drum_') if not x.get_name().startswith('stick')]; cloth = next(x for x in of('Flagcloth') if x.get_name() == 'flag_cloth'); paddle, oar = of('Paddle_')[0], of('Oar_'); C = Q['crew']; REST = {w: json.load(open(os.path.join(OUT, f'{w}_Row_Hat_bones.json')))['rest']['head'] for w in ('Kelvin', 'Bo')}; dirs = sorted({os.path.dirname(p) for p in LIB.list_assets('/Game/Clothes')}); men = []
    for i, (run, face) in enumerate(CREW):
        q = (C['rowers'] + [C['drummer'], C['steersman']])[i]; L, clip = clip_of(run); who = L['who']; hat = next(x for d in dirs if (n := d.split('/')[-1].split('_'))[0] == 'C3' and n[1:-1] == ([] if who == 'Kelvin' else [who]) for x in still(d))
        way = lambda W: [ten(unreal.Transform(V(*p), ML.make_rot_from_zx(V(*vz), V(*vx)), V(1, 1, 1))) for p, vx, vz in W]; tools = [(paddle, '')] if i < 4 else [(next(x for x in still(f'/Game/Moving/{run}') if 'stand_paddle' in x.get_name()), f'{BOATS}/M_DrumStick.M_DrumStick')] * 2 if i == 4 else [(x, '') for x in oar]
        men.append(dict(person=face, body=f'/Game/Crew/{who}_Dressed.{who}_Dressed', robe=f'/Game/Moving/{run}/{run}.{run}', hat=full(hat), hatoff=ten(unreal.Transform(V(*REST[who][:3]), unreal.Quat(*REST[who][3:]).rotator(), V(1, 1, 1)).inverse()), clip=full(unreal.load_asset(clip)), place=ten(unreal.Transform(V(q['x'], q['z'], q['y']), Rt(roll=0, pitch=0, yaw=90 if i == 4 else -90), V(1, 1, 1))), tools=[dict(mesh=full(m), material=s, way=way(L['tools'][j if i == 4 else 0])) for j, (m, s) in enumerate(tools)]))
        new = run.replace('Loop', 'Cheer'); parts = os.path.join(HERE, f'../clothes/out/row/{new}_parts.json')
        if os.path.exists(parts) and LIB.does_asset_exist(f'/Game/Moving/{new}/{new}'):          # the joy after a win (clothes/cheers.py): it begins and ends in one picture of the stroke
            C_, joy = clip_of(new); men[-1]['joy'] = dict(json.load(open(parts)), robe=f'/Game/Moving/{new}/{new}.{new}', clip=full(unreal.load_asset(joy)), ways=[way(C_['tools'][j if i == 4 else 0]) for j in range(len(tools))]); men[-1]['joy']['catch'] /= L['frames']; assert C_['frames'] == sum(men[-1]['joy'][k] for k in ('up', 'loop', 'down')); say('joy', new)
    people = {}
    for n in sum(BODY.values(), ()): p = next((x.split('.')[0] for x in LIB.list_assets(f'/Game/Built/{n}') if x.split('/')[-1].startswith('BP_')), None) if LIB.does_directory_exist(f'/Game/Built/{n}') else None; people[n] = f"{p}.{p.split('/')[-1]}_C" if p else ''
    net = next(x for x in still(WATER)); J = dict(boat=boat, flag=dict(mesh=full(cloth), skins=[f'{BOATS}/MI_Flag_{t}.MI_Flag_{t}' for t in ('red', 'green', 'gold')]), men=men, people=people, faces=[list(f) for f in FLEET], water=dict(near=full(net), material=f'{WATER}/M_LakeLive.M_LakeLive'), drop=f'{WATER}/M_Drop.M_Drop', spark=f'{GAME}/M_Spark.M_Spark')
    T = {x.get_name(): x for x in still(TRACK)}; J['track'] = dict(hook=POST['hook'], arm=POST['arm'], water=POST['water'], knot=PART['knot'], middle=PART['middle'], flame=120., feet=[full(T[n]) for n in ('trackpost_wood', 'trackpost_gilt', 'lotus')], lantern=full(T['lantern_body']), tassel=full(T['lantern_tassel'])); D = {x.get_name(): x for x in still(CHIMES)}; J['breath'] = [full(D[n]) for n in ('breath_mist', 'breath_stream')]
    many_ = {(i if isinstance(i, unreal.Material) else i.get_base_material()) for x in T.values() for i in [s.get_editor_property('material_interface') for s in x.get_editor_property('static_materials')] if i}; [(MEL.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), MEL.recompile_material(m), LIB.save_loaded_asset(m, False)) for m in many_ if not m.get_editor_property('used_with_instanced_static_meshes')]; say('drawn as many copies', sorted(m.get_name() for m in many_))          # the lantern posts: saved, or the game shows them white
    os.makedirs(DATA, exist_ok=True); S = json.load(open(os.path.join(CH, 'out/swing.json'))); json.dump(dict(hook=CHY, turn=48, meshes=[full(D[n]) for n in S['meshes']], post=[full(x) for n, x in D.items() if n.startswith('post_')], frames=[dict(parts=[[*(round(v, 3) for v in (p[0], -p[1], p[2])), *(round(v, 5) for v in (lambda q: (q.x, q.y, q.z, q.w))(turned(m)))] for p, m in zip(f['at'], f['turn'])], tassel=[f['bend'][0], -f['bend'][1], i / S['fps'], f['wind']]) for i, f in enumerate(S['frames'])]), open(os.path.join(DATA, 'chime.json'), 'w'))
    if LIB.does_asset_exist('/Game/Bank/Lady_Bank/Lady_Bank'):          # the women on the bank (jobs/bank.py); who stands where: game Core/JmcBank.cpp
        bp = lambda n: next((x for x in LIB.list_assets(f'/Game/Built/{n}') if x.split('/')[-1].startswith('BP_')), '').split('.')[0]; one = '/Game/Bank/Lady_Bank/MI_coat_'
        own = lambda w: f'Lady_Dressed_{w}' if LIB.does_asset_exist(f'/Game/Bank/Lady_Dressed_{w}') else 'Lady_Dressed'; who = [w for w in ('Face3', 'Face4', 'Lady2') if bp(w)]; J['women'] = dict(bodies=[f'/Game/Bank/{own(w)}.{own(w)}' for w in who], robe='/Game/Bank/Lady_Bank/Lady_Bank.Lady_Bank', frames=pictures(), clip='/Game/Bank/Lady_Clip.Lady_Clip', kinds=[f"{p}.{p.split('/')[-1]}_C" for p in map(bp, who)], coats=[[], *[[dict(slot='luo_blue', material=f'{one}{c}.MI_coat_{c}')] for c in ('celadon', 'lotus', 'indigo', 'tea') if LIB.does_asset_exist(f'{one}{c}')]]); say('women', J['women']['kinds'])
    json.dump(J, open(os.path.join(DATA, 'cast.json'), 'w'), ensure_ascii=False); lost = [p for p in ([b['mesh'] for b in boat] + [m[k] for m in men for k in ('body', 'robe', 'hat', 'clip')] + list(people.values()) + [J['water']['near'], J['water']['material'], J['drop'], J['spark']]) if not p or not LIB.does_asset_exist(p.removesuffix('_C'))]; say('cast.json', len(boat), 'boat parts', len(men), 'men; missing', lost)
def needs():          # every file the game's models depend on, out/needs.txt: what another machine must get
    R = unreal.AssetRegistryHelpers.get_asset_registry(); o = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True, include_searchable_names=False, include_soft_management_references=False, include_hard_management_references=False); text = open(os.path.join(DATA, 'cast.json')).read(); import re
    todo = {p.split('.')[0] for p in re.findall(r'"(/Game/[^"]+)"', text)} | {p.split('.')[0] for d in (TRACK, '/Game/Chime', WATER) for p in LIB.list_assets(d) if '/Textures/' not in p} | {f'{BOATS}/{n}' for n in ('M_DrumStick',)}; seen = set()
    while todo:
        p = todo.pop()
        if p in seen: continue
        seen.add(p); todo |= {str(d) for d in (R.get_dependencies(p, o) or [])  if str(d).startswith('/Game/')} - seen
    root = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()); F = sorted(p[6:] + '.uasset' for p in seen if os.path.exists(os.path.join(root, p[6:] + '.uasset'))); open(os.path.join(OUT, 'needs.txt'), 'w').write('\n'.join(F) + '\n'); say('needs', len(F), 'files', round(sum(os.path.getsize(os.path.join(root, f)) for f in F) / 1e6), 'MB')
def spark():
    m = fresh(GAME, 'M_Spark'); P = unreal.MaterialProperty; m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT); m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_ADDITIVE); MEL.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES); own = [(node(m, 'PerInstanceCustomData', -900, 100 * i, data_index=i), '') for i in range(4)]
    c = custom(m, 'return float3(R, G, B) * A_;', -500, 0, dict(R=own[0], G=own[1], B=own[2], A_=own[3])); MEL.connect_material_property(c, '', P.MP_EMISSIVE_COLOR); say('M_Spark', MEL.recompile_material(m)); LIB.save_loaded_asset(m)
def lamp(at, power, radius, shadow=False, size=24.): a = A.spawn_actor_from_class(unreal.PointLight, at); c = a.get_component_by_class(unreal.PointLightComponent); [c.set_editor_property(k, v) for k, v in dict(mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=power, attenuation_radius=radius, source_radius=size, cast_shadows=shadow, specular_scale=.35).items()]; c.set_light_color(unreal.LinearColor(1, .56, .25, 1)); a.set_editor_property('tags', ['Flame']); return a
def pictures():
    """how many pictures the women's coat in the project has (59; 87 with the clapping): the game reads the same number"""
    m = next((unreal.load_asset(p) for p in LIB.list_assets('/Game/Bank/Lady_Bank') if p.split('/')[-1].startswith('MI_') and 'luo_blue' in p), None); return round(MEL.get_material_instance_scalar_parameter_value(m, 'Frames')) if m else 59
def night_sky(J):          # the light of the approved night films (jobs/track.py night(), mhlib.py room)
    m = A.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 3000), Rt(0, -52, -125)); c = m.get_component_by_class(unreal.DirectionalLightComponent); [c.set_editor_property(k, v) for k, v in dict(mobility=unreal.ComponentMobility.MOVABLE, intensity=J.get('moon', .22), atmosphere_sun_light=False).items()]; c.set_light_color(unreal.LinearColor(.50, .68, 1., 1))
    d = A.spawn_actor_from_object(unreal.load_asset('/Engine/BasicShapes/Sphere'), V(10000, 0, 0)); d.set_actor_scale3d(V(3000, 3000, 3000)); d.static_mesh_component.set_material(0, unreal.load_asset(f'{TRACK}/M_NightSky')); d.static_mesh_component.set_cast_shadow(False); k = A.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 3000)).get_component_by_class(unreal.SkyLightComponent); [k.set_editor_property(a, b) for a, b in dict(mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=unreal.load_asset('/Engine/MapTemplates/Sky/DaylightAmbientCubemap'), intensity=J.get('sky', .075)).items()]; k.set_light_color(unreal.LinearColor(.45, .62, 1., 1))
    pp = A.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)); pp.set_editor_property('unbound', True); s = pp.get_editor_property('settings'); [(s.set_editor_property('override_' + a, True), s.set_editor_property(a, b)) for a, b in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=J.get('bias', 0.), vignette_intensity=0., bloom_intensity=.55).items()]; pp.set_editor_property('settings', s)
def extras(J):          # the approved lanterns where the finish end was black: one in every pavilion, two on each of the bridge's four tall posts, a row along the bridge's side towards the race. Tagged, so that a second run replaces them
    T = {x.get_name(): x for x in still(TRACK)}; [A.destroy_actor(x) for x in A.get_all_level_actors() if x.actor_has_tag('Extra')]; n = 0; P = json.load(open(os.path.join(HERE, '../lake/out/places.json')))
    def mark(x): x.set_editor_property('tags', [*x.get_editor_property('tags'), 'Extra']); return x
    def hang(x, z, y):          # the hook, game metres
        for m, down in (('lantern_body', 0), ('lantern_tassel', PART['knot'])):
            k = mark(A.spawn_actor_from_object(T[m], V(x * 100, z * 100, y * 100 + down))).static_mesh_component; k.set_cast_shadow(False)
            if m == 'lantern_body': k.set_default_custom_primitive_data_float(0, 1.0)          # the flame inside the silk: without it the lantern is dark on the side away from the light (28 Dec)
    light = lambda x, z, y, k, r: mark(lamp(V(x * 100, z * 100, y * 100), J.get('flame', 120.) * k, r))
    for p in P:
        x, z, y = p['at']
        if p['name'] == 'pavilion': hang(x, z, y + 3.05); light(x, z, y + 2.45, .8, 1100.); n += 1
        if p['name'] == 'lantern':          # the track's post without its lotus foot, on the bank
            [mark(A.spawn_actor_from_object(T[m], V(x * 100, z * 100, y * 100 - 4))) for m in ('trackpost_wood', 'trackpost_gilt')]; [hang(x, z + s * POST['arm'] / 100, y + POST['hook'] / 100 - .04) for s in (1, -1)]; light(x, z, y + (POST['hook'] + PART['middle']) / 100, 1., 1400.); n += 2
        if p['name'] == 'bridge':          # turned by 90 degrees: along the bridge is z, across is x (lake/bridge.py: posts at 13.1 and 3.05 m, arm 7.54 m up)
            top = lambda q: 2.1 + 3.0 * (1 - min(1, abs(q) / 13.5) ** 2) ** 1.25
            for sx in (-1, 1):
                for sz in (-1, 1): [hang(x + sx * 3.05, z + sz * 13.1 + e, y + 7.44) for e in (-.5, .5)]; light(x + sx * 3.05, z + sz * 13.1, y + 6.9, 1., 1500.); n += 2
            for q in (-9, -6, -3, 0, 3, 6, 9): hang(x - 3.05, z + q, y + top(q) - .42); n += 1
            [light(x - 3.6, z + q, y + top(q) - .95, 1., 1500.) for q in (-7.5, 0, 7.5)]
    say('lanterns at the bridge, pavilions and road', n)
def posts(J, lanes=(-1000., 0., 1000.), first=0, count=18):          # only for this job's pictures (the game places them itself, by the number of boats): the approved lantern posts, 8 m apart beside and between the lanes; the approved scene had the water 10 cm up, here it is at 0
    T = {x.get_name(): x for d in ('Trackpost', 'Lantern', 'Lotus') for x in still(TRACK) if f'/{d}_' in x.get_path_name()}; low = -POST['water']; n = 0
    for i in range(first, first + count):
        for y in lanes: x = (i + .5) * GAP; [A.spawn_actor_from_object(T[m], V(x, y, low)) for m in ('trackpost_wood', 'trackpost_gilt', 'lotus')]; [[A.spawn_actor_from_object(T[m], V(x, y + s * POST['arm'], low + POST['hook'] + down)).static_mesh_component.set_cast_shadow(False) for m, down in (('lantern_body', 0), ('lantern_tassel', PART['knot']))] for s in (1, -1)]; lamp(V(x, y, low + POST['hook'] + PART['middle']), J.get('flame', 120.), 1700.); n += 1
    say('posts', n, sorted(T))
def keep_map():          # the open world as the game's map, and only there: the file on disk must be new
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); f = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Game', 'Lake.umap'); t = time.time(); ok = unreal.EditorLoadingAndSavingUtils.save_map(w, f'{GAME}/Lake'); new = os.path.exists(f) and os.path.getmtime(f) > t - 5
    if not (ok and new): raise RuntimeError(f'the map was not saved: {ok} {new} {w.get_path_name()}')
    return True
def work():
    J = json.load(open(os.path.join(OUT, 'stage.json'))); lk = dict_; ED = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if J.get('make', True): on(WATER, WAT); field = unreal.load_asset(f'{WATER}/field'); foam = texture(os.path.join(WAT, 'textures/foam.png')); lake(field, foam, live=True); spark(); yield 10
    cast(); yield 5
    if J.get('needs'): needs()
    if J.get('add'):          # only the lanterns again, in the saved map
        J['ground'] and (lk['on']('/Game/Lake', lk['LK']), lk['land'](), lk['lawn']()); yield 5; say('map open', ED.load_level(f'{GAME}/Lake')); yield 30; extras(J); yield 10; say('map saved', keep_map(), memory()); yield 10
        if J.get('shots'): posts(J); w = A.spawn_actor_from_object(unreal.load_asset('/Engine/BasicShapes/Plane'), V(10000, 0, 0)); w.set_actor_scale3d(V(420, 200, 1)); w.static_mesh_component.set_material(0, unreal.load_asset('/Game/Lake/M_Pond')); yield from lk['shots'](J, 'stage')
        say('stage done'); return
    if not J.get('map', True): say('stage done'); return
    # an empty map without a name, saved over the old one at the end. (28 Dec, 23:31: the old map could not be deleted, new_level refused, and the whole lake was saved into the engine's own start map /Engine/Maps/Entry)
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False); yield 10; night_sky(J); yield from lk['scene']({'make': False}, night=True, water=False); n = 0
    for p in json.load(open(os.path.join(HERE, '../lake/out/places.json'))):          # a warm light in every stall and before every second shop
        x, z, y = p['at']; t = math.radians(p['turn']); out_, up = (1.5, 1.8) if p['name'].startswith('Stall') else (3.4, 4.0) if p['name'].startswith('Shop') else (0, 0)
        if up: lamp(V((x - math.sin(t) * out_) * 100, (z + math.cos(t) * out_) * 100, (y + up) * 100), J.get('stall', 60.) * (.3 if up < 3 else 1.6), 900. if up < 3 else 1500.); n += 1
    say('stall and shop lights', n); extras(J); yield 10; say('map saved', keep_map(), memory())
    if J.get('shots'): posts(J); w = A.spawn_actor_from_object(unreal.load_asset('/Engine/BasicShapes/Plane'), V(10000, 0, 0)); w.set_actor_scale3d(V(420, 200, 1)); w.static_mesh_component.set_material(0, unreal.load_asset('/Game/Lake/M_Pond')); yield from lk['shots'](J, 'stage')          # the lake itself comes from the game; here a stand-in, not saved
    say('stage done')
