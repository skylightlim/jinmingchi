# moving.py: brings a moving outfit of clothes/row_loop.py into Unreal: /Game/Moving/<run>/SM_<run> with its materials. Runs without graphics. Cloth materials come from jobs/dress.py (run clothes/dress_job.py C <who> first).
# out/moving.json: {"runs": ["Kelvin_Loop", ...]}. How it moves: one picture holds where every point is in each frame, one its normal; the material reads both on the graphics card (world position offset). Each person has two numbers, custom primitive data 0 = place in the stroke now (0..1, any size), 1 = the same one picture earlier (for sharp motion). While he goes over from one movement to another: 2 = place in the other, 3 = its share (0..1), 4 and 5 = the same one picture earlier. "again": [runs] only makes the materials anew.
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'dress.py')).read().split('\ndef work():')[0], 'dress.py', 'exec'), _g)
GO = '/Game/Moving'; EX = {k: getattr(unreal, 'MaterialExpression' + k) for k in ('TextureCoordinate', 'ScalarParameter', 'TextureObjectParameter', 'Custom', 'PreviousFrameSwitch', 'Transform', 'VertexInterpolator', 'WorldPosition', 'TextureSampleParameter2D', 'LinearInterpolate')}
FETCH = """int F = (int)Frames; int2 at = int2((int)(Spot.x * Wide), (int)(Spot.y * Blocks) * F); float3 o[2] = {float3(0, 0, 0), float3(0, 0, 0)};
[unroll] for (int k = 0; k < 2; k++) { float f = frac(k ? Phase.y : Phase.x) * F; int a = min((int)f, F - 1), b = (a + 1) % F; if (k == 0 || Phase.z > .001) o[k] = lerp(Tex.Load(int3(at.x, at.y + a, 0)).xyz, Tex.Load(int3(at.x, at.y + b, 0)).xyz, f - a); }
return lerp(o[0], o[1], Phase.z)"""          # straight from picture to picture: measured, the engine's own in-between poses lie nearer to that (hands .3 cm on average, 1 at most) than to a curve through four pictures
TURN = """float s = Parameters.TwoSidedSign; float3 n = normalize(N), p1 = ddx(P), p2 = ddy(P), q1 = cross(p2, n), q2 = cross(n, p1); float d = dot(p1, q1) < 0 ? -1 : 1;
float2 a = ddx(UV), b = ddy(UV); float3 T = (q1 * a.x + q2 * b.x) * d, B = (q1 * a.y + q2 * b.y) * d; float k = rsqrt(max(max(dot(T, T), dot(B, B)), 1e-20)); float3 r = T * k * Bump.x + B * k * Bump.y + n * max(Bump.z, .2);
#if HASGOLD
a = ddx(GUV); b = ddy(GUV); T = (q1 * a.x + q2 * b.x) * d; B = (q1 * a.y + q2 * b.y) * d; k = rsqrt(max(max(dot(T, T), dot(B, B)), 1e-20)); r = lerp(r, T * k * GBump.x + B * k * GBump.y + n * max(GBump.z, .2), Cover);
#endif
return normalize(r) * s"""
def master(src, embroidered):
    """a copy of one of our cloth materials that moves; embroidered: with the gold painted on through the second uv set"""
    p = f'{GO}/{src}_Moving'; LIB.does_asset_exist(p) and LIB.delete_asset(p); m = LIB.duplicate_asset(f'{AT}/{src}', p); P = unreal.MaterialProperty; J = lambda a, o, b, i: MEL.connect_material_expressions(a, o, b, i) or say('NOT joined', src, o, i)
    E = lambda c, x, y, **k: (lambda e: ([e.set_editor_property(a, b) for a, b in k.items()], e)[1])(MEL.create_material_expression(m, EX[c], x, y)); num = lambda n, v, y, **k: E('ScalarParameter', -2200, y, parameter_name=n, default_value=v, **k)
    def code(text, kind, x, y, names, **k):
        L = []
        for n in names: i = unreal.CustomInput(); i.set_editor_property('input_name', n); L.append(i)
        return E('Custom', x, y, code=text, output_type=kind, inputs=L, **k)
    C3, C1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1; ST = unreal.MaterialSamplerType
    own = lambda n, i: num(n, 0, -80 * i, use_custom_primitive_data=True, primitive_data_index=i); now, was = (code('return float3(A, B, C);', C3, -2050, y, ('A', 'B', 'C')) for y in (0, 80)); [J(own(n, i), '', c, q) for c, L in ((now, (('Phase', 0), ('Other', 2), ('Share', 3))), (was, (('PhaseBefore', 1), ('OtherBefore', 4), ('ShareBefore', 5)))) for q, (n, i) in zip('ABC', L)]; sw = E('PreviousFrameSwitch', -1950, 0); names = [str(x) for x in MEL.get_material_expression_input_names(sw)]; J(now, '', sw, names[0]); J(was, '', sw, names[1]); spot = E('TextureCoordinate', -2200, 200, coordinate_index=2); size = [num(n, v, 300 + 80 * i) for i, (n, v) in enumerate((('Frames', 24), ('Blocks', 30), ('Wide', 4096)))]
    def place(tex, default, kind, y):
        t = E('TextureObjectParameter', -2200, y, parameter_name=tex, texture=default, sampler_type=kind); c = code(FETCH + (';' if tex == 'Places' else ' * 2 - 1;'), C3, -1700, y, ('Tex', 'Phase', 'Spot', 'Frames', 'Blocks', 'Wide')); J(t, '', c, 'Tex'); J(sw, '', c, 'Phase'); J(spot, '', c, 'Spot'); [J(s, '', c, n) for s, n in zip(size, ('Frames', 'Blocks', 'Wide'))]
        w = E('Transform', -1400, y, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); J(c, '', w, ''); return w
    MEL.connect_material_property(place('Places', PLACES, ST.SAMPLERTYPE_LINEAR_COLOR, 600), '', P.MP_WORLD_POSITION_OFFSET); v = E('VertexInterpolator', -1100, 800); J(place('Normals', NORMALS, ST.SAMPLERTYPE_LINEAR_COLOR, 900), '', v, '')
    old = {q: (MEL.get_material_property_input_node(m, q), MEL.get_material_property_input_node_output_name(m, q)) for q in (P.MP_NORMAL, P.MP_BASE_COLOR, P.MP_ROUGHNESS, P.MP_SPECULAR)}; wp = E('WorldPosition', -1100, 1000, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE); uv = E('TextureCoordinate', -1100, 1100)
    turn = code(('#define HASGOLD 1\n' if embroidered else '#define HASGOLD 0\n') + TURN + ';\n#undef HASGOLD\n', C3, -600, 900, ('N', 'P', 'UV', 'Bump') + (('GUV', 'GBump', 'Cover') if embroidered else ())); J(v, '', turn, 'N'); J(wp, '', turn, 'P'); J(uv, '', turn, 'UV'); J(*old[P.MP_NORMAL], turn, 'Bump')
    if embroidered:
        g = E('TextureCoordinate', -1400, 1300, coordinate_index=1); d, n = (E('TextureSampleParameter2D', -1100, y, parameter_name=k, texture=picture_file(RELIEF['gold_chest'][f], c, not c), sampler_type=t) for k, f, c, t, y in (('GoldDiff', 'diff', True, ST.SAMPLERTYPE_COLOR, 1300), ('GoldNor', 'nor', False, ST.SAMPLERTYPE_NORMAL, 1550))); J(g, '', d, 'UVs'); J(g, '', n, 'UVs')
        cover = code('float2 q = abs(UV - .5); return max(q.x, q.y) < .5 && Parameters.TwoSidedSign > 0 ? saturate((A - .45) / max(fwidth(A), .05) + .5) * Gold : 0;', C1, -800, 1300, ('UV', 'A', 'Gold')); J(g, '', cover, 'UV'); J(d, 'A', cover, 'A'); J(num('Gold', 0, 1700), '', cover, 'Gold'); J(g, '', turn, 'GUV'); J(n, 'RGB', turn, 'GBump'); J(cover, '', turn, 'Cover')
        for q, a, y in ((P.MP_BASE_COLOR, (d, 'RGB'), 1800), (P.MP_ROUGHNESS, .56, 1900), (P.MP_SPECULAR, .5, 2000), (P.MP_METALLIC, .35, 2100)):
            l = E('LinearInterpolate', -300, y); J(cover, '', l, 'Alpha'); J(*old[q], l, 'A') if q in old else l.set_editor_property('const_a', 0.0); J(*a, l, 'B') if isinstance(a, tuple) else l.set_editor_property('const_b', a); MEL.connect_material_property(l, '', q)
        m.set_editor_property('two_sided', True)
    m.set_editor_property('tangent_space_normal', False); MEL.connect_material_property(turn, '', P.MP_NORMAL); say(p, 'made', MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def instance(run, slot, masters, R):
    """the values of the still material of the same name, with the pictures of this run"""
    base, _, gold = slot.partition('+'); old = unreal.load_asset(f'{AT}/MI_{base}'); src = old.get_editor_property('parent'); m = masters[src.get_name()]; n = f'MI_{run}_{slot.replace("+", "_")}'; p = f'{GO}/{run}/{n}'; i = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset(n, f'{GO}/{run}', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); MEL.set_material_instance_parent(i, m)
    for k in MEL.get_scalar_parameter_names(src): MEL.set_material_instance_scalar_parameter_value(i, k, MEL.get_material_instance_scalar_parameter_value(old, k))
    for k in MEL.get_vector_parameter_names(src): MEL.set_material_instance_vector_parameter_value(i, k, MEL.get_material_instance_vector_parameter_value(old, k))
    for k in MEL.get_texture_parameter_names(src): MEL.set_material_instance_texture_parameter_value(i, k, MEL.get_material_instance_texture_parameter_value(old, k))
    [MEL.set_material_instance_texture_parameter_value(i, k, t) for k, t in (('Places', PLACES), ('Normals', NORMALS))]; [MEL.set_material_instance_scalar_parameter_value(i, k, float(R[q])) for k, q in (('Frames', 'frames'), ('Blocks', 'blocks'), ('Wide', 'wide'))]
    if gold: f = RELIEF[gold]; MEL.set_material_instance_texture_parameter_value(i, 'GoldDiff', picture_file(f['diff'], True)); MEL.set_material_instance_texture_parameter_value(i, 'GoldNor', picture_file(f['nor'], False, True)); MEL.set_material_instance_scalar_parameter_value(i, 'Gold', 1.0)
    MEL.update_material_instance(i); LIB.save_loaded_asset(i); return i
def picture_of_points(path, at, kind):
    t = bring(path, at)[0]; [t.set_editor_property(k, v) for k, v in dict(compression_settings=kind, srgb=False, filter=unreal.TextureFilter.TF_NEAREST, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, power_of_two_mode=unreal.TexturePowerOfTwoSetting.NONE, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D).items()]; LIB.save_loaded_asset(t); say(t.get_name(), t.blueprint_get_size_x(), 'x', t.blueprint_get_size_y()); return t
SHARED = {}          # the two moving materials, made once per session: making them again would recompile every outfit that uses them (3 minutes)
def work():
    J = json.load(open(os.path.join(OUT, 'moving.json')))
    if J.get('again'): yield from again(J['again'])
    for run in J.get('runs', ()): yield from outfit(run)
def again(runs):
    """makes the two moving materials anew and hands them to outfits that are already here"""
    global PLACES, NORMALS
    def of(run): T = [x for x in (unreal.load_asset(p) for p in LIB.list_assets(f'{GO}/{run}')) if isinstance(x, unreal.Texture2D)]; return [next(x for x in T if x.get_name().endswith(e)) for e in ('_pos', '_nor')]
    RELIEF.update({n: f for n, f in json.load(open(os.path.join(OUT, 'dress.json')))['fabrics'].items() if 'kind' in f}); PLACES, NORMALS = of(runs[0]); SHARED.update({s: master(s, s == 'M_Cloth') for s in ('M_Cloth', 'M_solid')}); yield 3
    for run in runs: R = json.load(open(os.path.join(HERE, '../clothes/out/row', run + '.json'))); PLACES, NORMALS = of(run); M = [instance(run, s, SHARED, R) for s in R['slots']]; m = unreal.load_asset(f'{GO}/{run}/{run}'); have = [m.get_material(i) for i in range(len(m.get_editor_property('static_materials')))]; say(run, 'materials', len(M), 'in use', sum(x in M for x in have), 'of', len(have), memory()); yield tidy()
def outfit(run):
    global PLACES, NORMALS
    D = os.path.join(HERE, '../clothes/out/row'); R = json.load(open(f'{D}/{run}.json')); RELIEF.update({n: f for n, f in json.load(open(os.path.join(OUT, 'dress.json')))['fabrics'].items() if 'kind' in f}); at = f'{GO}/{run}'
    if LIB.does_directory_exist(at): LIB.delete_directory(at)
    yield 3; C = unreal.TextureCompressionSettings; PLACES, NORMALS = picture_of_points(f'{D}/{run}_pos.exr', at, C.TC_HDR), picture_of_points(f'{D}/{run}_nor.png', at, C.TC_VECTOR_DISPLACEMENTMAP); yield 3
    masters = SHARED; masters or masters.update({s: master(s, s == 'M_Cloth') for s in ('M_Cloth', 'M_solid')}); yield 3; M = {s: instance(run, s, masters, R) for s in R['slots']}; key = lambda n: ''.join(c for c in n if c.isalnum()); by = {key(n): x for n, x in M.items()}; yield 3
    for f in (run, run + '_stand'):
        for x in bring(f'{D}/{f}.fbx', at):
            if not isinstance(x, unreal.StaticMesh): continue
            E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); q = x.get_editor_property('nanite_settings'); q.set_editor_property('enabled', False); E.set_nanite_settings(x, q, True)
            if f == run:
                b = E.get_lod_build_settings(x, 0); [b.set_editor_property(k, v) for k, v in dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False).items()]; E.set_lod_build_settings(x, 0, b); big = V(*[r + 5 for r in R['reach']]); x.set_editor_property('positive_bounds_extension', big); x.set_editor_property('negative_bounds_extension', big)
                for k, s in enumerate(x.get_editor_property('static_materials')): n = key(str(s.get_editor_property('material_slot_name'))); m = by.get(n); x.set_material(k, m) if m else say('no material for slot', n)
            LIB.save_loaded_asset(x); say(x.get_path_name(), 'triangles', x.get_num_triangles(0), 'uv sets', E.get_num_uv_channels(x, 0), 'slots', len(x.get_editor_property('static_materials'))); yield 3
    say('moving outfit ready', run, memory()); yield tidy()
