# chime.py: brings the bell chime (chime/chime.py) into Unreal: /Game/Chime/Chime_<hash> (seven meshes), M_Chime with instances for panel, plate, plaque, bronze, and M_ChimeSilk; films it swinging as chime/swing.py worked it out. With graphics.
# The hinges are the actors' origins; swing.json gives every part's place and turn for each picture (chime axes x, y, z = engine x, -y, z). The tassel's threads bend on the graphics card: custom primitive data 0, 1 = how far its end lags behind (engine x, y), 2 = seconds, 3 = flutter 0..1.
# out/chime.json {"make": true, "settle": 5, "film": {"front": [[x, height, distance, turn, camera height, angle, width, height], [step, ...] or true]}}: pictures out/film/Chime/<name>_<step>.png; x and height in cm from the hook at the chime's true size
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'boat.py')).read().split('\ndef work():')[0], 'boat.py', 'exec'), _g)
AT = '/Game/Chime'; BOAT = os.path.join(HERE, '..', 'chime'); K = .5; HOOK = 216.
WORN = '''float rub = Worn * saturate(W.r), dark = Worn * saturate(W.g); float3 c = lerp(Colour, float3(.72, .55, .30), rub * .5) * lerp(float3(1, 1, 1), float3(.20, .20, .17), dark);
Rough = saturate(Orm.g - rub * .06 + dark * .22); Metal = Orm.b * (1 - dark * .25); return c;'''
SWAY = '''float t = saturate((-P.z - 19) / 73); float2 b = float2(Bx, By); float m = length(b), A = m * 1.25; float2 e = m > .001 ? b / m : float2(1, 0); float f = A * t, L = 73, x = A > .001 ? L / A * (1 - cos(f)) : 0, z = A > .001 ? L * t - L / A * sin(f) : 0, r = dot(P.xy, e);
float2 d = e * (x + r * (cos(f) - 1)); z += r * sin(f); d += float2(sin(T * 7.3 + W.b * 6.28 + t * 3), cos(T * 5.9 + W.b * 11.0 + t * 2.4)) * (Fl * 2.4 + .10) * t * t; return float3(d, z);'''
def make(name, slots):
    p = f'{AT}/{name}'; LIB.does_asset_exist(p) and LIB.delete_asset(p); m = TOOLS.create_asset(name, AT, unreal.Material, unreal.MaterialFactoryNew()); P = unreal.MaterialProperty; ST = unreal.MaterialSamplerType; T3, T1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1; silk = name.endswith('Silk'); sways = name != 'M_Chime'
    E = lambda c, x, y, **k: (lambda e: ([e.set_editor_property(a, b) for a, b in k.items()], e)[1])(MEL.create_material_expression(m, getattr(unreal, 'MaterialExpression' + c), x, y)); J = lambda a, o, b, i: MEL.connect_material_expressions(a, o, b, i) or say('NOT joined', o, i)
    def code(text, x, y, src, more=()):
        I = [];
        for n in src: i = unreal.CustomInput(); i.set_editor_property('input_name', n); I.append(i)
        Q = []
        for n in more: o = unreal.CustomOutput(); o.set_editor_property('output_name', n); o.set_editor_property('output_type', T1); Q.append(o)
        c = E('Custom', x, y, code=text, output_type=T3, inputs=I, additional_outputs=Q); [J(e, o, c, n) for n, (e, o) in src.items()]; return c
    S = {}
    for i, (n, t, k) in enumerate(zip(('Colour', 'Orm', 'Relief'), pics(slots), (ST.SAMPLERTYPE_COLOR, ST.SAMPLERTYPE_MASKS, ST.SAMPLERTYPE_NORMAL))): S[n] = E('TextureSampleParameter2D', -1100, 260 * i, parameter_name=n, texture=t, sampler_type=k)
    v = E('VertexColor', -1100, -300)
    if silk:
        c = code('Rough = .52 + (1 - Orm.r) * .2; Metal = 0; return Colour * (saturate(W.r) + .5) * lerp(.25, .47, Orm.r);', -600, 0, dict(Colour=(S['Colour'], 'RGB'), Orm=(S['Orm'], 'RGB'), W=(v, '')), ('Rough', 'Metal')); s = E('ScalarParameter', -600, 400, parameter_name='Shine', default_value=.3); MEL.connect_material_property(s, '', P.MP_SPECULAR)
    else: c = code(WORN, -600, 0, dict(Colour=(S['Colour'], 'RGB'), Orm=(S['Orm'], 'RGB'), W=(v, ''), Worn=(E('ScalarParameter', -1100, -420, parameter_name='Worn', default_value=float(sways)), '')), ('Rough', 'Metal')); m.set_editor_property('used_with_nanite', not sways)
    if sways:
        N = [E('ScalarParameter', -1500, 900 + 90 * i, parameter_name=n, default_value=0., use_custom_primitive_data=True, primitive_data_index=i) for i, n in enumerate(('Bx', 'By', 'T', 'Fl'))]
        w = code(SWAY, -1000, 900, dict(W=(v, ''), P=(E('LocalPosition', -1500, 800), ''), **{n: (e, '') for n, e in zip(('Bx', 'By', 'T', 'Fl'), N)})); t = E('Transform', -700, 900, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); J(w, '', t, ''); MEL.connect_material_property(t, '', P.MP_WORLD_POSITION_OFFSET)
    [MEL.connect_material_property(c, o, q) or say('NOT joined', o) for o, q in (('return', P.MP_BASE_COLOR), ('Rough', P.MP_ROUGHNESS), ('Metal', P.MP_METALLIC)) if o != 'return' or not MEL.connect_material_property(c, '', q)]; soft = code('return normalize(float3(N.xy * .35, 1));', -600, 600, dict(N=(S['Relief'], 'RGB'))) if silk else None; MEL.connect_material_property(soft or S['Relief'], '' if silk else 'RGB', P.MP_NORMAL); MEL.connect_material_property(S['Orm'], 'R', P.MP_AMBIENT_OCCLUSION); say(name, MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def pics(n): return [texture(os.path.join(BOAT, 'textures', f'{n}_{k}.png'), k == 'colour', k == 'normal') for k in ('colour', 'orm', 'normal')]
def instance(m, n):
    p = f'{AT}/MI_Chime_{n}'; i = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset(f'MI_Chime_{n}', AT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); MEL.set_material_instance_parent(i, m); [MEL.set_material_instance_texture_parameter_value(i, k, t) for k, t in zip(('Colour', 'Orm', 'Relief'), pics(n))]; MEL.set_material_instance_scalar_parameter_value(i, 'Worn', float(n == 'bronze')); MEL.update_material_instance(i); LIB.save_loaded_asset(i); return i
def build():
    M = make('M_Chime', 'panel'); yield 5
    by = {n: instance(M, n) for n in ('panel', 'plate', 'plaque', 'bronze')}; by['silk'] = make('M_ChimeSilk', 'silk'); yield 5; bead = make('M_ChimeBead', 'bronze'); yield 5; E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for x in meshes('chime'):
        for i, s in enumerate(x.get_editor_property('static_materials')): n = str(s.get_editor_property('material_slot_name')); x.set_material(i, bead if n == 'bronze' and x.get_name() == 'chime_tassel' else by[n])
        if x.get_name() == 'chime_tassel': q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True); [x.set_editor_property(k, V(60, 60, 30)) for k in ('positive_bounds_extension', 'negative_bounds_extension')]
        LIB.save_loaded_asset(x); b = x.get_bounding_box(); say(x.get_name(), [round(v, 1) for v in b.min.to_tuple()], [round(v, 1) for v in b.max.to_tuple()]); yield 3
def quat(M):
    """the turn from the chime's axes to the engine's (y the other way round)"""
    a = [[M[i][j] * (-1 if (i == 1) != (j == 1) else 1) for j in range(3)] for i in range(3)]; t = a[0][0] + a[1][1] + a[2][2]
    if t > 0: s = (t + 1) ** .5 * 2; q = ((a[2][1] - a[1][2]) / s, (a[0][2] - a[2][0]) / s, (a[1][0] - a[0][1]) / s, s / 4)
    else: i = max(range(3), key=lambda k: a[k][k]); j, k = (i + 1) % 3, (i + 2) % 3; s = (1 + a[i][i] - a[j][j] - a[k][k]) ** .5 * 2; q = [0] * 4; q[i] = s / 4; q[j] = (a[j][i] + a[i][j]) / s; q[k] = (a[k][i] + a[i][k]) / s; q[3] = (a[k][j] - a[j][k]) / s
    return unreal.Quat(*q)
class Chime:
    def __init__(s, hook, k): s.S = json.load(open(os.path.join(BOAT, 'out', 'swing.json'))); s.hook, s.k = hook, k; L = {p.rsplit('.', 1)[-1]: p for p in LIB.list_assets('/Game/Chime')}; s.A = [A.spawn_actor_from_object(unreal.load_asset(L[m]), hook) for m in s.S['meshes']]; [(a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE), a.set_actor_scale3d(V(k, k, k))) for a in s.A]
    def pose(s, i):
        f = s.S['frames'][i % len(s.S['frames'])]
        for a, p, m, n in zip(s.A, f['at'], f['turn'], s.S['names']):
            a.set_actor_transform(unreal.Transform(s.hook + V(p[0], -p[1], p[2]) * s.k, quat(m).rotator(), V(s.k, s.k, s.k)), False, True)
            if n == 'tassel': [a.static_mesh_component.set_custom_primitive_data_float(j, float(v)) for j, v in enumerate((f['bend'][0], -f['bend'][1], i / s.S['fps'], f['wind']))]
    def gone(s): [A.destroy_actor(a) for a in s.A]; s.A = []
def shoot(cam, w, h, path):
    t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, path, cam); q = 0
    while t and not t.is_task_done() and q < 600: q += 1; yield 1
def work():
    J = json.load(open(os.path.join(OUT, 'chime.json')))
    if J.get('make', True): yield from build(); yield tidy()
    if not J.get('film'): return
    for w in A.get_all_level_actors():
        if isinstance(w, unreal.StaticMeshActor): p, k = w.get_actor_location(), w.get_actor_scale3d(); w.set_actor_location(V(p.x * 3.2, p.y * 3.2, p.z), False, False); w.set_actor_scale3d(V(k.x * 3.2, k.y * 3.2, k.z))
    for a_, look, p in ((V(-260, 330, 330), V(0, 0, 170), 44), (V(330, 220, 240), V(0, 0, 150), 24), (V(-220, -300, 330), V(0, 0, 170), 34), (V(60, 260, 20), V(0, 0, 170), 7)): light(unreal.RectLight, a_, look, p, 200, (1, .97, .93))
    os.makedirs(os.path.join(OUT, 'film/Chime'), exist_ok=True); C = Chime(V(0, 0, HOOK), K); n = len(C.S['frames'])
    for name, ((x, z, dist, turn, up, fov, w, h), steps) in J['film'].items():
        steps = steps if isinstance(steps, list) else range(n); C.pose(steps[0]); cam = frame(V(x * K, 0, HOOK + z * K), dist, turn, up, fov); yield 45; unreal.AutomationLibrary.finish_loading_before_screenshot(); t0 = time.time()
        for s in [steps[0], *steps]: C.pose(s); yield J.get('settle', 5); yield from shoot(cam, w, h, os.path.join(OUT, 'film/Chime', f'{name}_{s:03d}.png'))
        say('filmed', name, len(steps), 'pictures', round(time.time() - t0, 1), 's', memory()); A.destroy_actor(cam); yield tidy()
    C.gone(); say('chime done', memory())
