# moon.py: /Game/Game/M_MoonSky, the night sky with a moon that shines (the owner, 28 Dec), its halo, faint clouds that drift past it and stars. The approved M_NightSky stays as it is; the game changes to this one with jmc.Moon (JmcScreen.cpp, UpdateNight), which also turns the moon's light the same way.
# Parameters: Moon (direction to the moon, Unreal axes), Bright, Clouds, Stars, City (the glow of Kuala Lumpur over the trees, strongest towards the towers in the east; 0 unless the game shows the city). The sky is drawn from the camera, so the sphere's size does not matter.
# out/moon.json {"nanite": [materials to mark for Nanite], "probe": [[x, z], ...]}: also says what lies at these places of the game's map (game metres), from the top down
# The clouds' random numbers are whole-number arithmetic since 30 Dec: with fractions the two sides of a cell differed in the last digits, and faint straight lines stood in the clouds.
exec(compile(open(os.path.join(HERE, 'jobs', 'kit.py')).read(), 'kit.py', 'exec'), globals())
SKY = '''struct Q { float h(float2 p) { p = frac(p * float2(123.34, 345.45)); p += dot(p, p + 34.345); return frac(p.x * p.y); }
 float k(int2 i) { uint n = uint(i.x) * 1597334677u ^ uint(i.y) * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; n ^= n >> 13; return float(n & 0xffffffu) / 16777216.; }
 float n(float2 p) { float2 g = floor(p), f = frac(p); int2 i = int2(g); f = f * f * (3 - 2 * f); return lerp(lerp(k(i), k(i + int2(1, 0)), f.x), lerp(k(i + int2(0, 1)), k(i + int2(1, 1)), f.x), f.y); }
 float f(float2 p) { float a = .5, s = 0; for (int i = 0; i < 5; i++) { s += a * n(p); p = mul(float2x2(.8, .6, -.6, .8), p) * 2.07 + 3.1; a *= .5; } return s; } } q;
float3 d = normalize(WP - Eye), M = normalize(Moon); float up = saturate(d.z), ang = acos(clamp(dot(d, M), -1, 1)); float R = .0145;
float3 sky = lerp(float3(.020, .034, .058), float3(.0025, .006, .017), pow(up, .45));
float3 X = normalize(cross(M, float3(0, 0, 1))), Y = cross(X, M); float2 s = float2(dot(d, X), dot(d, Y)) / R;
float2 c = d.xy / (d.z + .16); float w = q.f(c * 1.5 + float2(T * .0035, T * .0012)), v = q.f(c * 3.7 + 7.3 + float2(T * .005, 0)); float cloud = smoothstep(.46, .80, w * .72 + v * .30) * smoothstep(.015, .16, d.z) * Clouds;
float2 g = float2(atan2(d.y, d.x) * 95 * sqrt(saturate(1 - d.z * d.z)), d.z * 95); float2 id = floor(g); float r = q.h(id + 11.7); float2 o = (float2(q.h(id + 3.1), q.h(id + 8.6)) - .5) * .6; float st = smoothstep(.11, .0, length(frac(g) - .5 - o)) * step(.93, r) * (.25 + 1.6 * pow(q.h(id + 1.9), 5)) * (.82 + .18 * sin(T * (2 + 3 * r) + r * 90));
sky += float3(.75, .84, 1) * st * .30 * smoothstep(.03, .30, d.z) * (1 - cloud) * saturate(ang * 5 - .25) * Stars;
float glow = .085 * exp(-ang * 26) + .026 * exp(-ang * 7) + .006 * exp(-ang * 2.2); sky += float3(.62, .76, 1) * glow * Bright;
sky = lerp(sky, float3(.010, .016, .027) + float3(.62, .74, .95) * (.012 + .16 * exp(-ang * 9)) * Bright, cloud * .62);
float town = City * exp(-max(d.z, 0) * 6.5) * (.30 + .70 * pow(saturate(dot(normalize(d.xy + 1e-5), normalize(float2(-1, .12))) * .5 + .5), 2.2)); sky += float3(.040, .030, .024) * town * (1 + 1.1 * cloud);
float disc = 1 - smoothstep(.95, 1.02, length(s)); disc *= step(0, dot(d, M)); float sea = smoothstep(.40, .66, q.f(s * 1.35 + 4.2)); float limb = sqrt(saturate(1 - dot(s, s) * .55));
return lerp(sky, float3(1, .965, .88) * lerp(1, .60, sea) * limb * 2.6 * Bright, disc * (1 - cloud * .55));'''
def work():
    on('/Game/Game', HERE); m = fresh('M_MoonSky', shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    par = lambda n, v, y: node(m, 'ScalarParameter', -900, y, parameter_name=n, default_value=v)
    c = custom(m, SKY, dict(WP=node(m, 'WorldPosition', -900, 0), Eye=node(m, 'CameraPositionWS', -900, 120), Moon=(node(m, 'VectorParameter', -900, 240, parameter_name='Moon', default_value=unreal.LinearColor(-.57, -.77, .29, 0)), ''), T=node(m, 'Time', -900, 420), Bright=par('Bright', 1., 520), Clouds=par('Clouds', 1., 620), Stars=par('Stars', 1., 720), City=par('City', 0., 820)))
    out(m, EMISSIVE_COLOR=c); e = MEL.get_material_errors(m) if hasattr(MEL, 'get_material_errors') else ''; say('moon done', LIB.does_asset_exist('/Game/Game/M_MoonSky'), e); yield 1
    p = os.path.join(OUT, 'moon.json')
    for n in json.load(open(p)).get('nanite', []) if os.path.exists(p) else []: x = unreal.load_asset(n); say('nanite', n, MEL.set_material_usage(x, unreal.MaterialUsage.MATUSAGE_NANITE), MEL.recompile_material(x), LIB.save_loaded_asset(x, False)); yield 5
    probe = json.load(open(p)).get('probe', []) if os.path.exists(p) else []
    if probe:
        say('map', unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/Game/Lake')); yield 30; L = [a for a in A.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor)]
        for x, z in probe:
            for a in L:
                o, e = a.get_actor_bounds(False); c = a.static_mesh_component; n = c.static_mesh.get_name() if c.static_mesh else '-'
                if abs(o.x - x * 100) <= e.x and abs(o.y - z * 100) <= e.y and o.z + e.z > 200: say('at', x, z, n, 'from', round(o.z - e.z), 'to', round(o.z + e.z), 'actor at', [round(v, 1) for v in a.get_actor_location().to_tuple()], 'scale', [round(v, 2) for v in a.get_actor_scale3d().to_tuple()], 'material', c.get_material(0).get_name() if c.get_material(0) else None)
            w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); h = unreal.SystemLibrary.line_trace_multi(w, V(x * 100, z * 100, 420), V(x * 100, z * 100, 100), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True); say('ray', x, z, [(q.to_tuple()[9].get_name() if q.to_tuple()[9] else None, round(q.to_tuple()[4].z, 1)) for q in (h or [])]); yield 1
        say('probe done')
