# kit.py: the few helpers every scene job needs, without the boat: import, textures, materials written as code, pictures. exec it at the top of a job. on(<unreal folder>, <folder on disk>) first.
import hashlib, json, math
MEL = unreal.MaterialEditingLibrary; TOOLS = unreal.AssetToolsHelpers.get_asset_tools(); MP = unreal.MaterialProperty; AT = SRC = ''
def on(at, folder): global AT, SRC; AT, SRC = at, folder
def bring(path, at, name=None, options=None):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=at, automated=True, replace_existing=True, save=False, **({'destination_name': name} if name else {}), **({'options': options} if options else {})).items(): t.set_editor_property(k, v)
    TOOLS.import_asset_tasks([t]); return [unreal.load_asset(p) for p in t.get_editor_property('imported_object_paths')]
def tag(path): return hashlib.md5(open(path, 'rb').read()).hexdigest()[:6]
def texture(path, colour=False, normal=False, green=False):          # green: a normal picture in OpenGL style (nor_gl)
    n = 'T_' + os.path.splitext('_'.join(path.replace('\\', '/').split('/')[-2:]))[0] + '_' + tag(path); p = f'{AT}/Textures/{n}'; C = unreal.TextureCompressionSettings
    if LIB.does_asset_exist(p): return unreal.load_asset(p)
    t = bring(path, f'{AT}/Textures', n)[0]; [t.set_editor_property(k, v) for k, v in dict(compression_settings=C.TC_NORMALMAP if normal else C.TC_DEFAULT if colour else C.TC_MASKS, srgb=colour, flip_green_channel=normal and green).items()]; LIB.save_loaded_asset(t); return t
def meshes(name, nanite=True):          # out/<name>.fbx, one mesh for each object in it; made again only when the file changed
    src = os.path.join(SRC, f'out/{name}.fbx'); at = f'{AT}/{name.capitalize()}_{tag(src)}'
    if not LIB.does_directory_exist(at):
        [LIB.delete_directory(d) for d in {os.path.dirname(x.split('.')[0]) for x in LIB.list_assets(AT)} if f'/{name.capitalize()}_' in d]; o = unreal.FbxImportUI(); [o.set_editor_property(k, v) for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items()]
        d = o.get_editor_property('static_mesh_import_data'); [d.set_editor_property(k, v) for k, v in dict(combine_meshes=False, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, build_nanite=nanite, generate_lightmap_u_vs=False, auto_generate_collision=False, remove_degenerates=False).items()]; bring(src, at, options=o)
    L = [x for x in (unreal.load_asset(p) for p in LIB.list_assets(at)) if isinstance(x, unreal.StaticMesh)]; return sorted(L, key=lambda x: x.get_name())
def fresh(name, **k): p = f'{AT}/{name}'; LIB.does_asset_exist(p) and LIB.delete_asset(p); m = TOOLS.create_asset(name, AT, unreal.Material, unreal.MaterialFactoryNew()); [m.set_editor_property(a, b) for a, b in k.items()]; return m
def node(m, c, x=0, y=0, **k): e = MEL.create_material_expression(m, getattr(unreal, 'MaterialExpression' + c), x, y); [e.set_editor_property(a, b) for a, b in k.items()]; return e
def custom(m, text, src, kind='CMOT_FLOAT3', x=-600, y=0):          # src: name -> node or (node, output)
    I = []
    for n in src: i = unreal.CustomInput(); i.set_editor_property('input_name', n); I.append(i)
    c = node(m, 'Custom', x, y, code=text, output_type=getattr(unreal.CustomMaterialOutputType, kind), inputs=I); [MEL.connect_material_expressions(*(e if isinstance(e, tuple) else (e, '')), c, n) or say('NOT joined', n) for n, e in src.items()]; return c
def pic(m, t, uv=None, kind='COLOR', x=-1400, y=0):          # one shared sampler, so a material may have more than 16 pictures
    s = node(m, 'TextureSample', x, y, texture=t, sampler_type=getattr(unreal.MaterialSamplerType, 'SAMPLERTYPE_' + kind), sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS); uv and MEL.connect_material_expressions(*(uv if isinstance(uv, tuple) else (uv, '')), s, 'UVs'); return s
def out(m, **k): [MEL.connect_material_property(*(e if isinstance(e, tuple) else (e, '')), getattr(MP, 'MP_' + p)) or say('NOT joined', p) for p, e in k.items()]; say(m.get_name(), MEL.recompile_material(m)); LIB.save_loaded_asset(m); return m
def shoot(cam, w, h, path):
    t = unreal.AutomationLibrary.take_high_res_screenshot(w, h, path, cam); q = 0
    while t and not t.is_task_done() and q < 600: q += 1; yield 1
def camera(eye, look, fov): c = A.spawn_actor_from_class(unreal.CameraActor, eye, unreal.MathLibrary.find_look_at_rotation(eye, look)); k = c.camera_component; k.set_field_of_view(fov); k.set_editor_property('constrain_aspect_ratio', False); return c
def many(kinds, path, scale=1., lift=0., shadow=True):          # thousands of the same thing from a .bin of land.py: x, y, z (cm), turn, size, tilt x, tilt y, kind
    import array; a = array.array('f'); a.frombytes(open(path, 'rb').read()); ML = unreal.MathLibrary; by = {}
    for i in range(0, len(a), 8): x, y, z, t, s, tx, ty, k = a[i:i + 8]; r = math.radians(t); by.setdefault(int(k), []).append(unreal.Transform(V(x, y, z + lift), ML.make_rot_from_zx(V(-tx, -ty, 1), V(math.cos(r), math.sin(r), 0)), V(s * scale, s * scale, s * scale)))
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for k, T in by.items(): h = A.spawn_actor_from_class(unreal.Actor, V(0, 0, 0)); sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=sub.k2_gather_subobject_data_for_instance(h)[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent)); c = h.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent); c.set_static_mesh(kinds[k % len(kinds)]); c.set_cast_shadow(shadow); c.add_instances(T, False, True); say('  many', kinds[k % len(kinds)].get_name(), len(T))
