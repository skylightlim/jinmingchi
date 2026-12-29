# dress.py: puts finished clothes (clothes/out/<id>.fbx) on one of Epic's people or one of ours and photographs him or her. The person is not changed or saved.
# out/dress.json: {"who": "Kelvin", "wears": ["B2", ...], "shots": {name: [x, y, z, distance, turn, up, fov, w, h]}, "fabrics": {name: {"folder", "tint", "gain"}}, "hair": null keeps it, "tag": "rower"}
# clothes/dress_job.py writes that file. Cloth materials: /Game/Clothes/M_Cloth and one instance per fabric; UV0 counts fabric tiles, so the weave has its true size.
import hashlib, json
AT = '/Game/Clothes'; MEL = unreal.MaterialEditingLibrary; TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
def bring(path, at, name=None):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=at, automated=True, replace_existing=True, save=False, **({'destination_name': name} if name else {})).items(): t.set_editor_property(k, v)
    TOOLS.import_asset_tasks([t]); return [unreal.load_asset(p) for p in t.get_editor_property('imported_object_paths')]
def picture_file(path, colour, normal=False):
    n = 'T_' + os.path.splitext(os.path.basename(path))[0] + '_' + hashlib.md5(open(path, 'rb').read()).hexdigest()[:6]; p = f'{AT}/Fabric/{n}'
    C = unreal.TextureCompressionSettings; kind = C.TC_NORMALMAP if normal else C.TC_DEFAULT if colour else C.TC_MASKS
    if LIB.does_asset_exist(p):
        t = unreal.load_asset(p)
        if t.get_editor_property('compression_settings') == kind: return t
    else: t = bring(path, f'{AT}/Fabric', n)[0]
    for k, v in dict(compression_settings=kind, srgb=colour, flip_green_channel=normal).items(): t.set_editor_property(k, v)      # the importer takes the pale linen photo for a normal map
    LIB.save_loaded_asset(t); return t
def cloth(tex):
    """tint x scan, with the contrast between the threads raised as in Blender"""
    p = f'{AT}/M_Cloth'
    m = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset('M_Cloth', AT, unreal.Material, unreal.MaterialFactoryNew()); MEL.delete_all_material_expressions(m); E = lambda c, x, y: MEL.create_material_expression(m, c, x, y); J = MEL.connect_material_expressions; P = unreal.MaterialProperty
    def sample(n, t, y, kind):
        s = E(unreal.MaterialExpressionTextureSampleParameter2D, -900, y); s.set_editor_property('parameter_name', n); s.set_editor_property('texture', t); s.set_editor_property('sampler_type', kind); return s
    d, n, r = sample('Diff', tex[0], -200, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), sample('Nor', tex[1], 200, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL), sample('Rough', tex[2], 500, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    tint, gain, weave = E(unreal.MaterialExpressionVectorParameter, -900, -600), E(unreal.MaterialExpressionVectorParameter, -900, -420), E(unreal.MaterialExpressionScalarParameter, -500, 0)
    for e, k, v in ((tint, 'Tint', unreal.LinearColor(.1, .1, .1, 1)), (gain, 'Gain', unreal.LinearColor(1, 1, 1, 1)), (weave, 'Weave', 2.0)): e.set_editor_property('parameter_name', k); e.set_editor_property('default_value', v)
    mul, mix, sat = E(unreal.MaterialExpressionMultiply, -600, -300), E(unreal.MaterialExpressionLinearInterpolate, -350, -300), E(unreal.MaterialExpressionMax, -150, -300); sat.set_editor_property('const_b', .001)
    gr = E(unreal.MaterialExpressionDesaturation, -750, -200); one = E(unreal.MaterialExpressionConstant, -900, -60); one.set_editor_property('r', 1.0); J(d, 'RGB', gr, ''); J(one, '', gr, 'Fraction'); J(gr, '', mul, 'A'); J(gain, '', mul, 'B'); J(tint, '', mix, 'A'); J(mul, '', mix, 'B'); J(weave, '', mix, 'Alpha'); J(mix, '', sat, 'A')
    par = lambda n, v, x, y: (lambda e: (e.set_editor_property('parameter_name', n), e.set_editor_property('default_value', v), e)[2])(E(unreal.MaterialExpressionScalarParameter, x, y)); sp = par('Spec', .15, -150, 0)
    MEL.connect_material_property(sat, '', P.MP_BASE_COLOR); MEL.connect_material_property(n, 'RGB', P.MP_NORMAL); rl = E(unreal.MaterialExpressionLinearInterpolate, -350, 500); J(par('RoughLow', .78, -600, 620), '', rl, 'A'); J(par('RoughHigh', 1.0, -600, 700), '', rl, 'B'); J(r, 'R', rl, 'Alpha'); MEL.connect_material_property(rl, '', P.MP_ROUGHNESS); MEL.connect_material_property(sp, '', P.MP_SPECULAR)
    MEL.recompile_material(m); LIB.save_loaded_asset(m); return m
def relief(kind):
    """solid things and embroidery: a picture with its own relief; 'gold' and 'gauze' are cut out by a mask, 'solid' is not"""
    p = f'{AT}/M_{kind}'; m = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset('M_' + kind, AT, unreal.Material, unreal.MaterialFactoryNew()); MEL.delete_all_material_expressions(m); E = lambda c, x, y: MEL.create_material_expression(m, c, x, y); P = unreal.MaterialProperty; link = MEL.connect_material_property; ST = unreal.MaterialSamplerType
    m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_OPAQUE if kind == 'solid' else unreal.BlendMode.BLEND_TRANSLUCENT if kind == 'gauze' else unreal.BlendMode.BLEND_MASKED); m.set_editor_property('two_sided', kind == 'gauze'); m.set_editor_property('opacity_mask_clip_value', .45)
    def sample(n, path, y, t, colour=False, normal=False):
        e = E(unreal.MaterialExpressionTextureSampleParameter2D, -700, y); e.set_editor_property('parameter_name', n); e.set_editor_property('texture', picture_file(path, colour, normal)); e.set_editor_property('sampler_type', t); return e
    def number(n, v, y): e = E(unreal.MaterialExpressionScalarParameter, -400, y); e.set_editor_property('parameter_name', n); e.set_editor_property('default_value', v); return e
    f = next(x for x in RELIEF.values() if x['kind'] == kind); kind != 'gauze' and link(sample('Nor', f['nor'], 300, ST.SAMPLERTYPE_NORMAL, normal=True), 'RGB', P.MP_NORMAL); link(number('Rough', .4, 0), '', P.MP_ROUGHNESS); link(number('Metal', 0, 100), '', P.MP_METALLIC); t = E(unreal.MaterialExpressionVectorParameter, -700, -400); t.set_editor_property('parameter_name', 'Tint'); t.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
    if kind == 'gauze': 
        link(t, '', P.MP_BASE_COLOR); k = sample('Mask', f['mask'], 600, ST.SAMPLERTYPE_MASKS); l = E(unreal.MaterialExpressionLinearInterpolate, -450, 600); l.set_editor_property('const_a', .60); l.set_editor_property('const_b', .72); MEL.connect_material_expressions(k, 'R', l, 'Alpha')
        m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING); say('gauze', link(l, '', P.MP_OPACITY))      # a dither or a cut-out mask speckles at this distance
    else:
        d = sample('Diff', f['diff'], -200, ST.SAMPLERTYPE_COLOR, colour=True); x = E(unreal.MaterialExpressionMultiply, -300, -300); MEL.connect_material_expressions(d, 'RGB', x, 'A'); MEL.connect_material_expressions(t, '', x, 'B'); link(x, '', P.MP_BASE_COLOR)
        if kind == 'gold': link(d, 'A', P.MP_OPACITY_MASK)
    MEL.recompile_material(m); LIB.save_loaded_asset(m); return m
RELIEF, MASTER = {}, {}
def fabric(name, f):
    if 'kind' in f:
        k = f['kind']; p = f'{AT}/MI_{name}'; MASTER[k] = MASTER.get(k) or relief(k); i = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset('MI_' + name, AT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); MEL.set_material_instance_parent(i, MASTER[k])
        for n, key, colour, normal in (('Diff', 'diff', True, False), ('Nor', 'nor', False, True), ('Mask', 'mask', False, False)):
            if key in f: MEL.set_material_instance_texture_parameter_value(i, n, picture_file(f[key], colour, normal))
        MEL.set_material_instance_vector_parameter_value(i, 'Tint', unreal.LinearColor(*f['tint'], 1)); MEL.set_material_instance_scalar_parameter_value(i, 'Rough', f['rough']); MEL.set_material_instance_scalar_parameter_value(i, 'Metal', f['metal']); MEL.update_material_instance(i); LIB.save_loaded_asset(i); return i
    p = f'{AT}/MI_{name}'; g = lambda k: next(os.path.join(f['folder'], x) for x in sorted(os.listdir(f['folder'])) if k in x)
    tex = picture_file(g('_diff_'), True), picture_file(g('_nor_gl_'), False, True), picture_file(g('_rough_'), False); m = cloth(tex)
    i = unreal.load_asset(p) if LIB.does_asset_exist(p) else TOOLS.create_asset('MI_' + name, AT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); MEL.set_material_instance_parent(i, m)
    for k, t in zip(('Diff', 'Nor', 'Rough'), tex): MEL.set_material_instance_texture_parameter_value(i, k, t)
    MEL.set_material_instance_vector_parameter_value(i, 'Tint', unreal.LinearColor(*f['tint'], 1)); MEL.set_material_instance_vector_parameter_value(i, 'Gain', unreal.LinearColor(*f['gain'], 1)); MEL.set_material_instance_scalar_parameter_value(i, 'Weave', f.get('weave', 2.0)); [MEL.set_material_instance_scalar_parameter_value(i, n, v) for n, v in zip(('RoughLow', 'RoughHigh', 'Spec'), f.get('shine', (.78, 1.0, .15)))]
    MEL.update_material_instance(i); LIB.save_loaded_asset(i); return i
def work():
    J = json.load(open(os.path.join(OUT, 'dress.json'))); up = J.get('lift', 0); RELIEF.update({n: f for n, f in J['fabrics'].items() if 'kind' in f}); M = {n: fabric(n, f) for n, f in J['fabrics'].items()}; yield 3; made = []
    for g in J['wears']:
        src = os.path.join(HERE, '..', 'clothes', 'out', g + '.fbx'); at = f"{AT}/{g}_{hashlib.md5(open(src, 'rb').read()).hexdigest()[:6]}"      # each version in its own folder: importing over an old one left old stitches behind
        if not LIB.does_directory_exist(at): bring(src, at); yield 3
        have = LIB.list_assets(at); [LIB.delete_directory(d) for d in {os.path.dirname(x.split('.')[0]) for x in LIB.list_assets(AT)} if d.startswith(f'{AT}/{g}_') and len(d) == len(at) and d != at or d == f'{AT}/{g}']
        for x in (unreal.load_asset(p) for p in have):
            if not isinstance(x, unreal.StaticMesh) or x.get_name().endswith('_sim'): continue
            if g in J.get('solid', ()):          # small hard things in full: Nanite makes their outlines angular
                q = x.get_editor_property('nanite_settings')
                if q.get_editor_property('enabled'): q.set_editor_property('enabled', False); unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(x, q, True); yield 3
            for k, s in enumerate(x.get_editor_property('static_materials')):
                n = str(s.get_editor_property('material_slot_name')).split('.')[0]; m = M.get(n) or M.get(next((q for q in M if n.startswith(q)), ''))
                if m: x.set_material(k, m)
                else: say(g, 'no material for slot', n)
            LIB.save_loaded_asset(x); b = x.get_bounding_box(); say(g, x.get_name(), 'triangles', x.get_num_triangles(0), 'from', [round(q, 1) for q in b.min.to_tuple()], 'to', [round(q, 1) for q in b.max.to_tuple()]); made.append(x)
        yield tidy()
    c = open_person(J['who']); bare(c)
    if 'hair' in J: wear(c, 'Hair', J['hair'])
    [unreal.SystemLibrary.execute_console_command(None, x) for x in ('r.Nanite.Streaming.QualityScale.MinQuality 1', 'r.Nanite.MaxPixelsPerEdge .7')]      # otherwise small round things come out angular
    S.assemble_for_preview(c); yield 6; a = S.spawn_meta_human_actor(c); yield 40; a.add_actor_world_offset(V(0, 0, up), False, False); at = face_of(a); t = a.get_actor_transform().translation; say('he stands at', t.to_tuple(), 'face', at.to_tuple(), memory())
    P = [A.spawn_actor_from_object(x, V(0, 0, up)) for x in made]; yield 20
    for k, (n, (x, y, z, dist, turn, up, fov, w, h)) in enumerate(J['shots'].items()):
        if k == 0: yield from picture(V(x, y, z), dist, turn, 'warmup.png', up, fov, settle=60)
        yield from picture(V(x, y, z), dist, turn, f"{J['tag']}_{n}.png", up, fov, w, h, settle=45)
    for q in P + [a]: A.destroy_actor(q)
    P = made = a = None; yield 3; close_person(c, forget=True); yield tidy(); say('dressed', memory())
