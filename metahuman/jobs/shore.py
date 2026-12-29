# shore.py: life at the water's edge and light in the shops (29 Dec, evening): reeds, lotus, more stones (lake/shore.py) as actors with the tag 'Shore' in the saved map /Game/Game/Lake, and candlelit paper windows (M_Window instead of the slot M_Paper of every shop and stall). Everything else in the map stays. A second run replaces the first.
# out/shore.json {"make": true (materials and meshes), "map": true, "windows": true, "test": [[name, eye x, y, z, look x, y, z, angle], ...] (an empty night with a few of each and one shop, pictures out/shore_<name>.png; the map is not touched)}. With graphics; the meshes: metahuman/on5060.sh files lake/out/{reeds,lotus}.fbx lake/out/{reeds,lotuses,edge}.bin
exec(compile(open(os.path.join(HERE, 'jobs', 'stage.py')).read().split('\ndef work():')[0], 'stage.py', 'exec'), globals())
K_ = dict_
# Lamps stand at places of their own inside, one about every 2.3 m, some out, some weak; the paper is bright beside them and goes dark further away. Now and then somebody stands between lamp and paper. Windows: 2.2 to 3.9 m over the shop's own ground downstairs, 5.5 to 7.4 m upstairs.
WINDOW = '''float up = step(480, P.z), h = P.z - (up > .5 ? 510 : 160), id = frac(sin(dot(floor(O.xy / 100), float2(12.99, 78.23))) * 437.5), side = abs(Nl.x) > .7 ? P.y : P.x, C = 230, c0 = floor(side / C), sum = 0, dark = 1;
#define H(a, b) frac(sin(dot(float3(a, b, id * 91.7), float3(127.1, 311.7, 74.7))) * 4375.85)
for (int k = -1; k < 2; k++) { float i = c0 + k, on = H(i, up * 7 + 1), x = (i + .5 + (H(i, up * 7 + 2) - .5) * .5) * C, w = on < .24 ? .05 : on < .52 ? .42 : 1; w *= 1 + .05 * sin(T * (2.1 + 3 * on) + on * 40) + .035 * sin(T * 11.3 + on * 90); float2 d = float2(side - x, (h - 95) * .8); sum += w / pow(1 + dot(d, d) / 5200, 1.35);
 [branch] if (w > .3 && H(i, up * 7 + 3) < .50) { float px = x + (H(i, up * 7 + 4) - .5) * 90 + 9 * sin(T * .23 + on * 20) + 4 * sin(T * .61 + on * 9), nod = 2 * sin(T * .9 + on * 30), a = side - px, r = length(float2(a / 10.5, (h - 158 - nod) / 13)), bun = length(float2(a / 5.5, (h - 176 - nod) / 6)); float body = abs(a) - lerp(26, 6, saturate((h - 112) / 34)) - (h < 112 ? (112 - h) * .03 : 0);
  float m = max(max(1 - smoothstep(.75, 1.25, r), 1 - smoothstep(.6, 1.3, bun)), (1 - smoothstep(-4, 5, body)) * (1 - smoothstep(136, 146, h))); dark = min(dark, 1 - .82 * m); } }
return lerp(float3(1, .26, .040), float3(1, .50, .15), saturate(sum * 1.05)) * sum * dark * lerp(.75, 1.2, Paper) * Power;'''
def window():
    m = K_['fresh']('M_Window', two_sided=True); [MEL.set_material_usage(m, u) for u in (unreal.MaterialUsage.MATUSAGE_NANITE, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)]; n_, cu = K_['node'], K_['custom']; f = os.path.join(K_['TEX'], 'rough_linen', 'Diffuse.jpg'); src = dict(P=n_(m, 'LocalPosition', -1200, 0), O=n_(m, 'ObjectPositionWS', -1200, 100), T=n_(m, 'Time', -1200, 200), Power=n_(m, 'ScalarParameter', -1200, 300, parameter_name='Power', default_value=3.0)); t = n_(m, 'Transform', -900, 400, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL); MEL.connect_material_expressions(n_(m, 'VertexNormalWS', -1200, 400), '', t, ''); src['Nl'] = t
    if os.path.exists(f): p = K_['pic'](m, K_['texture'](f, colour=True), cu(m, 'return U / .5;', dict(U=n_(m, 'TextureCoordinate', -1900, 600)), 'CMOT_FLOAT2', -1700, 600), y=600); src['Paper'] = (p, 'R')
    else: src['Paper'] = n_(m, 'Constant', -1200, 600, r=.5)
    return K_['out'](m, BASE_COLOR=n_(m, 'Constant3Vector', -300, 0, constant=unreal.LinearColor(.055, .040, .024, 1)), EMISSIVE_COLOR=cu(m, WINDOW, src), ROUGHNESS=n_(m, 'Constant', -300, 300, r=.9), SPECULAR=n_(m, 'Constant', -300, 400, r=.05))
def plants():
    use = lambda m: [MEL.set_material_usage(m, u) for u in (unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, unreal.MaterialUsage.MATUSAGE_NANITE)]; k = lambda m, v, y: K_['node'](m, 'Constant', -300, y, r=v); cu, vc = K_['custom'], lambda m: K_['node'](m, 'VertexColor', -1000, 0); green = dict(two_sided=True, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE); through = lambda m, c, t: cu(m, f'return B * float3{t};', dict(B=c), x=-300, y=300)
    m = K_['fresh']('M_Reed', **green); use(m); c = cu(m, 'float3 a = lerp(float3(.050, .098, .022), float3(.115, .165, .040), C.r); a = lerp(a, float3(.20, .17, .07), saturate(C.g - .72) * 1.6); a = lerp(a, float3(.33, .25, .11), saturate(C.b * 2) * .8); a = lerp(a, float3(.085, .036, .014) * lerp(.8, 1.2, C.r), step(.8, C.b)); return a * lerp(.5, 1.6, saturate(C.g * 2.2));', dict(C=vc(m))); K_['out'](m, BASE_COLOR=c, SUBSURFACE_COLOR=through(m, c, (.75, .85, .30)), ROUGHNESS=k(m, .62, 500), SPECULAR=k(m, .06, 600))
    m = K_['fresh']('M_Lotus', **green); use(m); c = cu(m, 'float3 leaf = lerp(float3(.030, .098, .040), float3(.075, .175, .062), C.r); leaf = lerp(leaf, float3(.21, .19, .06), smoothstep(.93, 1.02, C.g) * .55); leaf = lerp(leaf, float3(.12, .20, .085), (1 - smoothstep(.0, .14, C.g)) * .7); float3 petal = lerp(float3(.80, .56, .52), float3(.78, .13, .24), smoothstep(.25, 1, C.g) * lerp(.6, 1, C.r)); float3 stalk = float3(.085, .12, .045), pod = float3(.42, .40, .07); return (C.b > .8 ? petal : C.b > .4 ? stalk : C.b > .15 ? pod : leaf) * 1.25;', dict(C=vc(m))); K_['out'](m, BASE_COLOR=c, SUBSURFACE_COLOR=through(m, c, (.8, .8, .45)), ROUGHNESS=k(m, .55, 500), SPECULAR=k(m, .12, 600))
    R, L = K_['meshes']('reeds'), K_['meshes']('lotus')
    for S, n in ((R, 'M_Reed'), (L, 'M_Lotus')):
        for x in S: x.set_material(0, unreal.load_asset(f'/Game/Lake/{n}')); q = x.get_editor_property('nanite_settings'); q.set_editor_property('shape_preservation', unreal.NaniteShapePreservation.PRESERVE_AREA) if hasattr(unreal, 'NaniteShapePreservation') else q.set_editor_property('preserve_area', True); unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(x, q, True); LIB.save_loaded_asset(x); yield 1
    say('plants', [x.get_name() for x in R + L])
def glaze(M=None):          # the paper of every shop and stall
    w = unreal.load_asset('/Game/Lake/M_Window'); n = 0
    for x in M or [x for x in (unreal.load_asset(p) for p in LIB.list_assets('/Game/Lake') if any(q in p for q in ('/Shops_', '/Stalls_'))) if isinstance(x, unreal.StaticMesh)]:
        for i, q in enumerate(x.get_editor_property('static_materials')):
            if str(q.get_editor_property('material_slot_name')).split('.')[0] == 'M_Paper': x.set_material(i, w); n += 1; LIB.save_loaded_asset(x)
    say('paper windows', n); return n
def lamps():          # the light in each stall hung over the seller's head and burnt her white: now over the front of the counter, well below the awning (nearer to it, it burnt a white spot into the cloth). stage.py has the same place
    P = [p for p in json.load(open(os.path.join(HERE, '../lake/out/places.json'))) if p['name'].startswith('Stall')]; spot = lambda p, o, u: (lambda t, x, z, y: V((x - math.sin(t) * o) * 100, (z + math.cos(t) * o) * 100, (y + u) * 100))(math.radians(p['turn']), p['at'][0], p['at'][1], p['at'][2]); n = 0
    for a in A.get_all_level_actors():
        if not isinstance(a, unreal.PointLight): continue
        q = next((p for p in P for o, u in ((.6, 2.2), (1.75, 2.35), (1.5, 1.8)) if (a.get_actor_location() - spot(p, o, u)).length() < 12), None)
        if q: a.set_actor_location(spot(q, 1.5, 1.8), False, False); a.get_component_by_class(unreal.PointLightComponent).set_intensity(18.); n += 1
    say('stall lamps moved', n, 'of', len(P))
def lay():
    old = {a.get_path_name() for a in A.get_all_level_actors()}; pth = lambda f: os.path.join(K_['LK'], 'out', f); K_['many'](K_['meshes']('reeds'), pth('reeds.bin'), shadow=False); K_['many'](K_['meshes']('lotus'), pth('lotuses.bin'), shadow=False)
    if os.path.exists(pth('stones.fbx')): K_['many'](K_['meshes']('stones'), pth('edge.bin'), shadow=False)
    new = [a for a in A.get_all_level_actors() if a.get_path_name() not in old]; [a.set_editor_property('tags', ['Shore']) for a in new]; say('laid', len(new), 'actors'); return new
def work():
    f = os.path.join(OUT, 'shore.json'); J = json.load(open(f)) if os.path.exists(f) else {}; K_['on']('/Game/Lake', K_['LK'])
    if J.get('make', True): window(); yield 5; yield from plants(); yield tidy()
    if J.get('test'):
        unreal.EditorLoadingAndSavingUtils.new_blank_map(False); yield 10; night_sky(J); lay(); w = A.spawn_actor_from_object(unreal.load_asset('/Engine/BasicShapes/Plane'), V(10000, 0, 0)); w.set_actor_scale3d(V(420, 200, 1)); w.static_mesh_component.set_material(0, unreal.load_asset(f'{TRACK}/M_NightWater'))
        S = K_['meshes']('shops_test') if os.path.exists(os.path.join(K_['LK'], 'out/shops_test.fbx')) else []; glaze(S) if S else 0; [A.spawn_actor_from_object(x, V(i * 1300, -90000, 0)) for i, x in enumerate(S)]
        for name, *q in J['test']: lamp(V(q[3], q[4], q[5] + 260), 120., 1700.)
        yield 60
        for name, *q in J['test']: c = K_['camera'](V(*q[:3]), V(*q[3:6]), q[6]); yield 60; yield from K_['shoot'](c, 1600, 900, os.path.join(OUT, f'shore_{name}.png')); A.destroy_actor(c)
        say('shore done'); return
    if J.get('windows', True): glaze(); yield 5
    if J.get('map', True):
        ED = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); ok = ED.load_level(f'{GAME}/Lake'); w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name(); say('map open', ok, w)
        if not ok or not w.startswith(f'{GAME}/Lake'): raise RuntimeError('the map is not open')
        yield 30; old = [a for a in A.get_all_level_actors() if a.actor_has_tag('Shore')]; say('old ones away', len(old)); [A.destroy_actor(a) for a in old]; lamps(); lay(); yield 10; say('map saved', keep_map(), 'actors', len(A.get_all_level_actors()), memory())
    say('shore done')
