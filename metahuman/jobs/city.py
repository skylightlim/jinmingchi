# city.py: Kuala Lumpur as seen from the lake (the owner, 30 Dec): city/out/city.fbx (city/build.py, from the map) and /Game/City/M_City, its lights at night. The game puts it there itself (JmcScreen.cpp, jmc.City).
# The windows are painted by the material from metres along the wall and above the ground, so they stay sharp; where a window gets smaller than a pixel it fades into the mean of its floor instead of flickering.
# Parameters: Lights (all lights, times), Air (how much the far ones sink into the haze), Wake (how many windows are lit, times)
exec(compile(open(os.path.join(HERE, 'jobs', 'kit.py')).read(), 'kit.py', 'exec'), globals())
CITY = '''struct Q { float k(int2 i) { uint n = uint(i.x) * 1597334677u ^ uint(i.y) * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; n ^= n >> 13; return float(n & 0xffffffu) / 16777216.; } float h(float2 p) { return k(int2(round(p * 8))); } } q;
int k = (int)floor(What.x); float id = What.y, km = Far.x, top = Far.y, u = Wall.x, v = Wall.y; float3 night = float3(.0065, .0085, .0145), warm = float3(1, .66, .34), white = float3(1, .90, .74), cool = float3(.74, .88, 1);
float side = saturate(dot(N, normalize(float3(-.57, -.77, .25)))) * .55 + .45; float3 c = night * side * (k == 5 ? .8 : 1.25);
float2 cell = k == 1 ? float2(3.6, 3.2) : k == 3 ? float2(3.0, 4.2) : k == 7 ? float2(4.5, 4.3) : float2(2.7 + 1.6 * id, 3.9); float2 g = float2(u, v) / cell, w = max(fwidth(g), 1e-4), i = floor(g), f = frac(g); float s = floor(id * 971.);
if (k == 0 || k == 1 || k == 3 || k == 7) {
  float fl = q.h(float2(i.y + s, 3.7)), zone = q.h(float2(floor(i.x / (4 + 5 * id)) + s, i.y * 1.7)), one = q.h(i + s); float want = (k == 1 ? .36 : k == 3 ? .40 : k == 7 ? .46 : .30 + .25 * frac(id * 7.3)) * Wake;
  float lit = k == 1 ? step(one, want) : step(zone * .7 + one * .3, want) * step(.16, one) + step(fl, .07) * .8; lit = saturate(lit) * (.35 + .65 * q.h(i.yx + s + 5.1));
  float2 lo = k == 1 ? float2(.16, .30) : float2(.07, .26), hi = k == 1 ? float2(.80, .82) : float2(.93, .80); float2 a = smoothstep(lo - w, lo + w, f) * (1 - smoothstep(hi - w, hi + w, f)); float win = a.x * a.y;
  float2 blur = saturate(w * 1.5 - .45); float mean = want * .42 * .62; float shown = lerp(lerp(win * lit, lit * .55 * a.y, blur.x), mean * (.55 + .9 * zone), blur.y);
  float tone = q.h(i + s * .37 + 2.2); float3 t = k == 1 ? lerp(warm, white, step(.62, tone)) : lerp(lerp(warm, white, .55 + .45 * tone), cool, step(.55, frac(id * 5.1)) * .75); c += t * shown * (k == 1 ? .36 : .30) * (.75 + .5 * frac(id * 13.7));
  c += float3(.010, .013, .019) * (1 - win) * (k == 3 ? 1.6 : .5) * side;
  if (k == 7) c += cool * .10 * smoothstep(.55, 1, v / top) + white * .05 * smoothstep(.96, 1, frac(v / 43));
}
if (k == 2) { float band = lerp(smoothstep(.30, .42, f.y) * (1 - smoothstep(.80, .92, f.y)), .5, saturate(w.y * 1.6 - .4)), up = saturate(v / top); c += float3(1, .93, .80) * (.10 + .26 * pow(up, 1.6)) * (.45 + .75 * band) * (.72 + .28 * side); }
if (k == 4) c += lerp(white, cool, frac(id * 3.7)) * .40;
if (k == 9) { float2 e = float2(frac(u / 3.1), frac(v / 4.2)), r = max(fwidth(float2(u / 3.1, v / 4.2)), 1e-4); float rib = lerp(smoothstep(.05, .16, e.x) * smoothstep(.06, .20, e.y), .78, saturate(max(r.x, r.y) * 1.5 - .3)); c += lerp(white, cool, .55) * (.13 + .15 * q.h(float2(floor(v / 4.2) + s, 1.3))) * rib; }
if (k == 6) c += float3(1, .20, .08) * .16;
if (k == 8) c = float3(1, .06, .03) * (2.2 + 1.2 * sin(T * 1.6 + id * 40));
float haze = 1 - exp(-km * .085 * Air); float3 air = float3(.024, .022, .025) * (1 + 1.5 * exp(-v / 160)); return lerp(c * Lights, air, haze);'''
def work():
    on('/Game/City', os.path.join(HERE, '../city')); L = meshes('city', nanite=False); E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); o = L[0]; b = E.get_lod_build_settings(o, 0); [b.set_editor_property(k, v) for k, v in dict(use_full_precision_u_vs=True, generate_lightmap_u_vs=False, recompute_normals=False, remove_degenerates=False).items()]; E.set_lod_build_settings(o, 0, b); yield 2
    m = fresh('M_City', shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True); par = lambda n, v, y: node(m, 'ScalarParameter', -900, y, parameter_name=n, default_value=v); uv = lambda i, y: node(m, 'TextureCoordinate', -900, y, coordinate_index=i)
    c = custom(m, CITY, dict(Wall=uv(0, 0), What=uv(1, 100), Far=uv(2, 200), N=node(m, 'VertexNormalWS', -900, 300), T=node(m, 'Time', -900, 400), Lights=par('Lights', 1., 500), Air=par('Air', 1., 600), Wake=par('Wake', 1., 700))); out(m, EMISSIVE_COLOR=c); yield 2
    n = '/Game/City/City'; LIB.does_asset_exist(n) and LIB.delete_asset(n); d = LIB.duplicate_asset(o.get_path_name().split('.')[0], n); d.set_material(0, m); LIB.save_loaded_asset(d); LIB.save_loaded_asset(o); x = d.get_bounding_box(); say('city done', d.get_num_triangles(0), 'triangles, uv sets', E.get_num_uv_channels(d, 0), 'from', x.min.x, x.min.y, x.min.z, 'to', x.max.x, x.max.y, x.max.z)
