# finish.py: the end of the race: the dragon draws back, lifts its head, opens its mouth and blows, and the bell chime rings. Makes M_LacquerHead and M_DragonEyeHead (the dragon's glaze with a neck and jaw that move), M_Breath, /Game/Chime/Breath_<hash>; films it. With graphics; first jobs/boat.py and jobs/chime.py.
# Everything runs on the graphics card from a few numbers (custom primitive data): dragon 0 = lift of the head (radians, up +), 1 = jaw (radians, open +); breath 0 = seconds since it began, 1, 2 = mouth (x, height), 3, 4 = middle of the chime (x, height), all in the boat's own cm.
# out/finish.json {"make": true, "settle": 5, "film": {"finish": [[boat x, height, distance, turn, camera height, angle, width, height], [step, ...] or number of pictures]}}: pictures out/film/Finish/<name>_<step>.png
import json, math
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'chime.py')).read().split('\ndef work():')[0], 'chime.py', 'exec'), _g)
BO, CH, BOATS, CHIMES = os.path.join(HERE, '..', 'boat'), BOAT, '/Game/Boat', AT; K = .4; MID = 850; CHX, CHY = 1040, 670; START, HOLD = 1.05, 2.7
def on(at, folder): _g['AT'], _g['BOAT'] = at, folder
SM = '#define SM(a, b, x) (saturate(((x) - (a)) / ((b) - (a))) * saturate(((x) - (a)) / ((b) - (a))) * (3 - 2 * saturate(((x) - (a)) / ((b) - (a)))))\n'
BEND = SM + '''float2 h = float2(683, 203), d = P.xz - h; float g = atan2(d.y, d.x), wj = SM(0, -.45, g) * (1 - SM(-1.25, -2.0, g)), s, c; sincos(-Jaw * wj, s, c); float2 q = h + float2(c * d.x - s * d.y, s * d.x + c * d.y);
float n = dot(P.xz - float2(585, 115), float2(.47, .88)), w = max(SM(38, 92, n), SM(645, 668, P.x)); float2 o = float2(608, 168); d = q - o; sincos(Lift * w, s, c); q = o + float2(c * d.x - s * d.y, s * d.x + c * d.y); return float3(q.x - P.x, 0, q.y - P.z);'''
WAY = '''struct F { float2 B(float2 a, float2 e, float u) { float2 b = a + float2(120, 14), c = e - float2(62, 175); float v = 1 - u; return v * v * v * a + 3 * v * v * u * b + 3 * v * u * u * c + u * u * u * e; }
 float3 At(float2 a, float2 e, float u, float r, float g) { float2 p = B(a, e, u), t = normalize(B(a, e, u + .02) - p); float s, c; sincos(g, s, c); return float3(p.x - t.y * r * c, r * s * .9, p.y + t.x * r * c); } }; F f; float2 M = float2(Mx, Mz), E = float2(Ex, Ez); bool line_ = W.a > .5;
float life = line_ ? 1.05 + .4 * Seed.y : 1.1 + .75 * Seed.y, a = saturate((T - Seed.x * Dur) / life); float on_ = (a > 0 && a < 1) ? 1 : 0; '''
FLY = WAY + '''float3 R = ResolvedView.ViewRight, Up = ResolvedView.ViewUp; float k = length(TransformLocalVectorToWorld(Parameters, float3(1, 0, 0)));
if (line_) { float u = 1.32 * (1 - pow(1 - a, 1.5)) - (.32 + .3 * W.b) * (1 - Uv.x); u = max(u, 0); float r = (3 + 56 * pow(u, .9)) * sqrt(.12 + .88 * W.r), g = W.g * 6.283 + u * (4 + 4 * W.b) * (Seed.y > .5 ? 1 : -1); float3 p = f.At(M, E, u, r, g), q = f.At(M, E, u + .015, (3 + 56 * pow(u + .015, .9)) * sqrt(.12 + .88 * W.r), g + .015 * (4 + 4 * W.b) * (Seed.y > .5 ? 1 : -1)); float3 t = normalize(TransformLocalVectorToWorld(Parameters, q - p) + 1e-5), side = normalize(cross(t, ResolvedView.ViewForward) + 1e-5);
 return TransformLocalVectorToWorld(Parameters, p - P) + side * k * (Uv.y - .5) * (1.2 + 3.0 * W.r * W.r) * on_; }
float u = 1.2 * (1 - pow(1 - a, 1.7)); float3 p = f.At(M, E, u, (4 + 60 * pow(saturate(u), .9)) * sqrt(W.r), W.g * 6.283 + u * 2.6); p.z += 30 * a * a * W.b; float s, c; sincos(W.r * 6.283 + a * (W.g - .5) * 1.8, s, c); float2 q = Uv - .5; q = float2(c * q.x - s * q.y, s * q.x + c * q.y) * lerp(17, 125, pow(a, .75)) * (.75 + .5 * W.b) * on_;
return TransformLocalVectorToWorld(Parameters, p - P) + k * (R * q.x + Up * q.y);'''
SEEN = WAY + '''if (line_) { float u = 1.32 * (1 - pow(1 - a, 1.5)) - (.32 + .3 * W.b) * (1 - Uv.x); float e = 1 - abs(Uv.y * 2 - 1); return e * e * pow(saturate(sin(3.14159 * Uv.x)), .8) * saturate(a * 7) * pow(1 - a, .7) * on_ * saturate(u * 12) * Line; }
float2 cell = float2(fmod(floor(W.r * 4), 2), fmod(floor(W.g * 7), 2)); float2 x = Texture2DSample(Tex, TexSampler, (Uv * .98 + .01 + cell) * .5).rg; return x.r * saturate(1.45 - a * 1.35 + (x.g - .5) * 1.5) * saturate(a * 10) * pow(1 - a, 1.05) * on_ * Mist;'''
def fresh(path, name): p = f'{path}/{name}'; LIB.does_asset_exist(p) and LIB.delete_asset(p); return TOOLS.create_asset(name, path, unreal.Material, unreal.MaterialFactoryNew())
def node(m, c, x, y, **k): e = MEL.create_material_expression(m, getattr(unreal, 'MaterialExpression' + c), x, y); [e.set_editor_property(a, b) for a, b in k.items()]; return e
def custom(m, text, x, y, src, kind='CMOT_FLOAT3'):
    I = []
    for n in src: i = unreal.CustomInput(); i.set_editor_property('input_name', n); I.append(i)
    c = node(m, 'Custom', x, y, code=text, output_type=getattr(unreal.CustomMaterialOutputType, kind), inputs=I); [MEL.connect_material_expressions(e, o, c, n) or say('NOT joined', n) for n, (e, o) in src.items()]; return c
def number(m, n, i, v=0.): return (node(m, 'ScalarParameter', -2600, 1500 + 90 * i, parameter_name=n, default_value=v, use_custom_primitive_data=True, primitive_data_index=i), '')
def four(m): v, a = node(m, 'VertexColor', -2900, 200), node(m, 'AppendVector', -2700, 200); MEL.connect_material_expressions(v, '', a, 'A'); MEL.connect_material_expressions(v, 'A', a, 'B'); return a
def bends(m):
    c = custom(m, BEND, -2100, 1500, dict(P=(node(m, 'LocalPosition', -2600, 1400), ''), Lift=number(m, 'Lift', 0), Jaw=number(m, 'Jaw', 1))); t = node(m, 'Transform', -1800, 1500, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); MEL.connect_material_expressions(c, '', t, ''); MEL.connect_material_property(t, '', unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET); m.set_editor_property('max_world_position_offset_displacement', 70.); say(m.get_name(), MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def breath():
    m = fresh(CHIMES, 'M_Breath'); P = unreal.MaterialProperty; [m.set_editor_property(k, v) for k, v in dict(blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL).items()]
    src = lambda: dict(Uv=(node(m, 'TextureCoordinate', -2600, 0), ''), Seed=(node(m, 'TextureCoordinate', -2600, 100, coordinate_index=1), ''), W=(four(m), ''), T=number(m, 'T', 0, -1.), Mx=number(m, 'Mx', 1, 745.), Mz=number(m, 'Mz', 2, 195.), Ex=number(m, 'Ex', 3, float(CHX)), Ez=number(m, 'Ez', 4, 520.), Dur=(node(m, 'ScalarParameter', -2600, 2400, parameter_name='Dur', default_value=HOLD), ''))
    c = custom(m, FLY, -1900, 900, {**src(), 'P': (node(m, 'LocalPosition', -2600, 1400), '')}); MEL.connect_material_property(c, '', P.MP_WORLD_POSITION_OFFSET); t = node(m, 'TextureObjectParameter', -2600, 400, parameter_name='Tex', texture=texture(os.path.join(CH, 'textures/puff.png')), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    o = custom(m, SEEN, -1900, 200, {**src(), 'Tex': (t, ''), 'Mist': (node(m, 'ScalarParameter', -2600, 2500, parameter_name='Mist', default_value=.115), ''), 'Line': (node(m, 'ScalarParameter', -2600, 2600, parameter_name='Line', default_value=.62), '')}, 'CMOT_FLOAT1'); d = node(m, 'DepthFade', -1500, 200, fade_distance_default=14.); MEL.connect_material_expressions(o, '', d, 'Opacity') or MEL.connect_material_expressions(o, '', d, 'InOpacity') or say('NOT joined depth'); MEL.connect_material_property(d, '', P.MP_OPACITY)
    w = node(m, 'Constant3Vector', -1500, 0, constant=unreal.LinearColor(.93, .96, 1., 1)); MEL.connect_material_property(w, '', P.MP_BASE_COLOR); g = node(m, 'ScalarParameter', -1500, 500, parameter_name='Glow', default_value=.12); MEL.connect_material_property(g, '', P.MP_EMISSIVE_COLOR); r = node(m, 'Constant', -1500, 600, r=1.); MEL.connect_material_property(r, '', P.MP_ROUGHNESS); say('M_Breath', MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def make():
    on(BOATS, BO); bends(layered('LacquerHead', 'dragon')); yield 5
    e = eye(); p = f'{BOATS}/M_DragonEyeHead'; LIB.does_asset_exist(p) and LIB.delete_asset(p); bends(LIB.duplicate_asset(f'{BOATS}/M_DragonEye', p)); yield 5
    on(CHIMES, CH); b = breath(); yield 5
    for x in meshes('post'): w = x.get_name() == 'post_wood'; [x.set_material(i, unreal.load_asset(f"{BOATS}/{'M_HullRail' if w else 'M_Brass'}")) for i in range(len(x.get_editor_property('static_materials')))]; LIB.save_loaded_asset(x); yield 2
    for x in meshes('breath'): x.set_material(0, b); q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(x, q, True); [x.set_editor_property(k, V(480, 160, 560)) for k in ('positive_bounds_extension', 'negative_bounds_extension')]; LIB.save_loaded_asset(x); say(x.get_name(), 'uv sets', unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_num_uv_channels(x, 0)); yield 3
S01 = lambda a, b, t: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., (t - a) / (b - a))))
def nod(t):
    """lift of the head and jaw (degrees) at t seconds: a breath in, the blow, a slow way back"""
    back, up, down = S01(.30, .95, t), S01(.98, 1.32, t), S01(START + HOLD - .3, START + HOLD + 2.2, t); live = math.sin(t * 1.7) * .7; blow = up * (1 - S01(START + HOLD - .2, START + HOLD + .5, t)); tremble = blow * (math.sin(t * 31) * .22 + math.sin(t * 19 + 1) * .3)
    return live + -7.5 * back * (1 - up) + 18 * up * (1 - down) + tremble, -9 * back * (1 - up) + 8 * blow + 1.2 * math.sin(t * 1.3) * (1 - back)
def mouth(lift, jaw):
    """where the breath leaves the mouth, boat x and height"""
    d = (742 - 608, 193 - 168); a = math.radians(lift); return 608 + math.cos(a) * d[0] - math.sin(a) * d[1], 168 + math.sin(a) * d[0] + math.cos(a) * d[1]
def work():
    J = json.load(open(os.path.join(OUT, 'finish.json')))
    if J.get('make', True): yield from make(); yield tidy()
    if not J.get('film'): return
    for w in A.get_all_level_actors():
        if isinstance(w, unreal.StaticMeshActor): p, k = w.get_actor_location(), w.get_actor_scale3d(); w.set_actor_location(V(p.x * 3.2, p.y * 3.2, p.z), False, False); w.set_actor_scale3d(V(k.x * 3.2, k.y * 3.2, k.z * 1.6))
    for a_, look, p in ((V(-420, 420, 430), V(-90, 0, 110), 60), (V(330, 460, 330), V(80, 0, 220), 30), (V(-250, -330, 420), V(-60, 0, 130), 36), (V(300, -380, 380), V(80, 0, 200), 24), (V(40, 380, 40), V(60, 0, 200), 12)): light(unreal.RectLight, a_, look, p, 260, (1, .98, .95))
    os.makedirs(os.path.join(OUT, 'film/Finish'), exist_ok=True); at = V(-MID * K, 0, 10); L = [unreal.load_asset(p) for p in LIB.list_assets(BOATS) if any(q in p for q in ('/Hull_', '/Dragon_'))]; L = [x for x in L if isinstance(x, unreal.StaticMesh)] + [x for x in (unreal.load_asset(p) for p in LIB.list_assets(CHIMES) if '/Breath_' in p) if isinstance(x, unreal.StaticMesh)]; P = {x.get_name(): A.spawn_actor_from_object(x, at) for x in L}; P.update({x.get_name(): A.spawn_actor_from_object(x, at + V(CHX * K, 0, (CHY - 670) * K), unreal.Rotator(0, 0, J.get('post', 48))) for x in (unreal.load_asset(p) for p in LIB.list_assets(CHIMES) if '/Post_' in p) if isinstance(x, unreal.StaticMesh)}); [q.set_actor_scale3d(V(K, K, K)) for q in P.values()]
    for n, m in (('dragon_head', 'M_LacquerHead'), ('dragon_eye', 'M_DragonEyeHead')): c = P[n].static_mesh_component; c.set_mobility(unreal.ComponentMobility.MOVABLE); [c.set_material(i, unreal.load_asset(f'{BOATS}/{m}')) for i in range(c.get_num_materials())]
    for n in ('breath_mist', 'breath_stream'): c = P[n].static_mesh_component; c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_cast_shadow(False)
    C = Chime(V((CHX - MID) * K, 0, 10 + CHY * K), K)
    def pose(i):
        t = i / 24; C.pose(i); lift, jaw = nod(t); [P[n].static_mesh_component.set_custom_primitive_data_float(j, math.radians(v)) for n in ('dragon_head', 'dragon_eye') for j, v in enumerate((lift, jaw))]; mx, mz = mouth(lift, jaw); [P[n].static_mesh_component.set_custom_primitive_data_float(j, float(v)) for n in ('breath_mist', 'breath_stream') for j, v in enumerate((t - START, mx, mz, CHX, CHY - 150))]
    for name, ((x, z, dist, turn, up, fov, w, h), steps) in J['film'].items():
        steps = steps if isinstance(steps, list) else range(steps); pose(steps[0]); cam = frame(V((x - MID) * K, 0, 10 + z * K), dist, turn, up, fov); yield 60; unreal.AutomationLibrary.finish_loading_before_screenshot(); t0 = time.time()
        for s in [steps[0], *steps]: pose(s); yield J.get('settle', 5); yield from shoot(cam, w, h, os.path.join(OUT, 'film/Finish', f'{name}_{s:03d}.png'))
        say('filmed', name, len(steps), 'pictures', round(time.time() - t0, 1), 's', memory()); A.destroy_actor(cam); yield tidy()
    say('finish done', memory())
