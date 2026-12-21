# 展示镜头：赤龙船前半截、两名近侧桨手正埋桨发力、鼓手、身后岸上的店铺和灯笼，日落时分。
# 路径追踪（Cycles）、4K 布纹和木纹、桨手上衣用布料模拟（随划桨动作摆动、起褶），桨下溅起水花。
# 不是游戏画面：是给「写实化计划」看的样张，人物仍是本项目自己的写实人体（不是 MetaHuman）。
# 用法（项目根目录）：blender -b showcase/hero.blend -P showcase/shot.py -- [layout|final] [宽x高] [采样数] [输出.png]
import bpy, sys, os, math, numpy as np
from mathutils import Vector, Matrix
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TEX = os.path.join(ROOT, 'showcase', 'tex')
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
STAGE = a[0] if a else 'layout'
W, H = (int(v) for v in (a[1] if len(a) > 1 else '1920x1080').split('x'))
SPP = int(a[2]) if len(a) > 2 else 256
OUT = os.path.abspath(a[3]) if len(a) > 3 else os.path.join(ROOT, 'showcase', f'shot_{STAGE}.png')
sc = bpy.context.scene
BOAT_AT = Vector((60.0, 8.0, -0.10))          # 船身原点在水下 0.1 m（同网页）；身后 19 m 是看客那一岸（y = 27）
CAM_L, AIM_L = Vector((6.5, -3.0, 0.8)), Vector((0.5, 0.0, 1.0))   # 船身坐标：鼓手斜前方、贴着水面迎着桨手看（脸都朝镜头）
SHOT_S = 0.11                                 # 一桨里的时刻：刚埋桨（0 入水，0.08 桨杆竖直，0.135 压到底）
CYCLES = 2                                    # 先划两桨，布料和水花才有来历

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

# ---------- 船和岸 ----------
def append(path, keep=lambda o: True):
    with bpy.data.libraries.load(path, link=False) as (src, dst): dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    for o in objs:
        if keep(o): sc.collection.objects.link(o)
    return [o for o in objs if keep(o)]

boat = append(os.path.join(ROOT, 'models', 'src', 'boat.blend'))
broot = bpy.data.objects['Boat']; broot.location = BOAT_AT
env = append(os.path.join(ROOT, 'models', 'src', 'env.blend'), keep=lambda o: o.type == 'MESH' and not o.name.lower().startswith(('water', 'sky', 'moon', 'star')))
for o in env:                                   # 只留船身后那一岸和远处（性能：其余的不进 GPU）
    xs = [ (o.matrix_world @ Vector(c)).y for c in o.bound_box ]
    if max(xs) < 14: o.hide_render = o.hide_viewport = True
bpy.context.view_layer.update()
def W_(p): return broot.matrix_world @ Vector(p)

# ---------- 人：四个桨手（0、2 号在近侧），一个鼓手 ----------
def group(name): return [o for o in bpy.data.objects if o.get('figure') == name]
def clone(rig, parts, tag):
    r2 = rig.copy(); r2.data = rig.data; r2.name = rig.name + tag; sc.collection.objects.link(r2)
    if rig.animation_data:
        r2.animation_data_clear(); ad = r2.animation_data_create()
        for tr in rig.animation_data.nla_tracks:
            t2 = ad.nla_tracks.new(); t2.name = tr.name; t2.mute = tr.mute
            for s in tr.strips: t2.strips.new(s.name, int(s.frame_start), s.action)
    out = []
    for o in parts:
        o2 = o.copy(); o2.name = o.name + tag; sc.collection.objects.link(o2); o2.parent = r2; o2.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for m in o2.modifiers:
            if m.type == 'ARMATURE': m.object = r2
        o2['figure'] = o['figure'] + tag; out.append(o2)
    return r2, out

def play(rig, act, offset=0):
    for tr in rig.animation_data.nla_tracks:
        tr.mute = tr.name != act
        if tr.name == act:
            s = tr.strips[0]; s.frame_start = 1 + offset if offset >= 0 else 1; s.repeat = CYCLES + 2
            if offset < 0: s.action_frame_start -= offset
    rig.animation_data.action = None

rrig = bpy.data.objects['RowerRig']; rparts = group('Rower')
drig = bpy.data.objects['DrummerRig']; dparts = group('Drummer')
sys.path.insert(0, os.path.join(ROOT, 'showcase')); import face   # 脸形照参考图的平均比例（见 face.py）
for r in (rrig, drig): r.data.pose_position = 'REST'
bpy.context.view_layer.update(); face.reface(rparts); face.reface(dparts)
for r in (rrig, drig): r.data.pose_position = 'POSE'
import bmesh
for o in rparts + dparts:                         # 发际线：头发壳的边是一格一格的锯齿，近景看得出来，沿边抹顺
    if o.name.split('.', 1)[1].split('.')[0] != 'Hair': continue
    bm = bmesh.new(); bm.from_mesh(o.data); edge = [v for v in bm.verts if v.is_boundary]
    for _ in range(25):
        new = {}
        for v in edge:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2: new[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
        for v, c in new.items(): v.co = c
    bm.to_mesh(o.data); bm.free()
rowers = [(rrig, rparts)] + [clone(rrig, rparts, f'.{i}') for i in (1, 2, 3)]
act = bpy.data.actions['Rower.Row']; L = act.frame_range[1] - act.frame_range[0]
SHOT = int(round(1 + CYCLES * L + SHOT_S * L))
for i, (rig, parts) in enumerate(rowers):
    seat = bpy.data.objects[f'Seat{i}']
    rig.parent = seat; rig.matrix_parent_inverse = Matrix.Identity(4); rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0)
    rig.scale = (1, -1 if i % 2 else 1, 1)                     # 单号座位在另一舷：左右镜像（同网页）
    play(rig, 'Rower.Row', offset=[0, 1, -1, 0][i])           # 齐桨，但真人总差那么一两帧
dseat = bpy.data.objects['DrummerSeat']; drig.parent = dseat; drig.matrix_parent_inverse = Matrix.Identity(4); drig.location = (0, 0, 0)
play(drig, 'Drummer.Drum')
print('SHOT frame', SHOT, 'stroke frames', L)

# ---------- 材质 ----------
def nodes(m):
    m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(b.outputs[0], out.inputs['Surface']); return nt, b, out
def img(nt, path, non_color=False, vec=None):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True)
    if non_color: t.image.colorspace_settings.name = 'Non-Color'
    if vec is not None: nt.links.new(vec, t.inputs['Vector'])
    return t
def mapping(nt, scale, coord='UV'):
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs[coord], mp.inputs['Vector']); return mp.outputs[0]
def normal_map(nt, b, t, strength=1.0):
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = strength
    nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
def P(b, k, v):
    if k in b.inputs: b.inputs[k].default_value = v

def fabric(m, tex, tint, tile, sheen=0.5, rough_gain=1.0, nstr=1.0):
    nt, b, _ = nodes(m); v = mapping(nt, tile)
    d = img(nt, os.path.join(TEX, f'{tex}_diff_4k.jpg'), vec=v) if os.path.exists(os.path.join(TEX, f'{tex}_diff_4k.jpg')) else None
    r = img(nt, os.path.join(TEX, f'{tex}_rough_4k.jpg'), True, v); n = img(nt, os.path.join(TEX, f'{tex}_nor_4k.jpg'), True, v)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
    mix.inputs['B'].default_value = (*lin(tint), 1)
    if d:
        hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 0.0; hsv.inputs['Value'].default_value = 1.6
        nt.links.new(d.outputs['Color'], hsv.inputs['Color']); nt.links.new(hsv.outputs[0], mix.inputs['A'])
    else: mix.inputs['A'].default_value = (1, 1, 1, 1)
    nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    rg = nt.nodes.new('ShaderNodeMath'); rg.operation = 'MULTIPLY'; rg.inputs[1].default_value = rough_gain
    nt.links.new(r.outputs['Color'], rg.inputs[0]); nt.links.new(rg.outputs[0], b.inputs['Roughness'])
    normal_map(nt, b, n, nstr); P(b, 'Sheen Weight', sheen); P(b, 'Sheen Roughness', 0.45); P(b, 'Specular IOR Level', 0.3)

def skin(m, tone):
    nt, b, _ = nodes(m)
    P(b, 'Base Color', (*lin(tone), 1)); P(b, 'Subsurface Weight', 1.0); P(b, 'Subsurface Radius', (1.0, 0.36, 0.18)); P(b, 'Subsurface Scale', 0.007)
    P(b, 'Roughness', 0.44); P(b, 'Specular IOR Level', 0.55); P(b, 'Coat Weight', 0.06); P(b, 'Coat Roughness', 0.3)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900; nz.inputs['Detail'].default_value = 4
    vo = nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 2600; vo.feature = 'F1'
    for t in (nz, vo): nt.links.new(tc.outputs['Object'], t.inputs['Vector'])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(nz.outputs['Fac'], add.inputs[0]); nt.links.new(vo.outputs['Distance'], add.inputs[1])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.12; bp.inputs['Distance'].default_value = 0.0004
    nt.links.new(add.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    blot = nt.nodes.new('ShaderNodeTexNoise'); blot.inputs['Scale'].default_value = 35; nt.links.new(tc.outputs['Object'], blot.inputs['Vector'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['A'].default_value = (*lin(tone), 1); mix.inputs['B'].default_value = (*lin('#a85d4c'), 1)
    fr = nt.nodes.new('ShaderNodeMapRange'); fr.inputs['From Min'].default_value = 0.45; fr.inputs['From Max'].default_value = 0.75; fr.inputs['To Max'].default_value = 0.22
    nt.links.new(blot.outputs['Fac'], fr.inputs['Value']); nt.links.new(fr.outputs[0], mix.inputs['Factor']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])

def simple(m, color, rough, metal=0.0, coat=0.0, sss=0.0, emit=0.0):
    nt, b, _ = nodes(m); P(b, 'Base Color', (*lin(color), 1)); P(b, 'Roughness', rough); P(b, 'Metallic', metal); P(b, 'Coat Weight', coat)
    if sss: P(b, 'Subsurface Weight', sss); P(b, 'Subsurface Scale', 0.002)
    if emit: P(b, 'Emission Color', (*lin(color), 1)); P(b, 'Emission Strength', emit)
    return nt, b

def wood(m, tex, tint, tile, lacquer=0.0):
    nt, b, _ = nodes(m); v = mapping(nt, tile)
    d = img(nt, os.path.join(TEX, f'{tex}_diff_4k.jpg'), vec=v); r = img(nt, os.path.join(TEX, f'{tex}_rough_4k.jpg'), True, v); n = img(nt, os.path.join(TEX, f'{tex}_nor_4k.jpg'), True, v)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0 if tint else 0.0
    if tint: mix.inputs['B'].default_value = (*lin(tint), 1)
    nt.links.new(d.outputs['Color'], mix.inputs['A']); nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    nt.links.new(r.outputs['Color'], b.inputs['Roughness']); normal_map(nt, b, n, 0.8)
    if lacquer: P(b, 'Coat Weight', lacquer); P(b, 'Coat Roughness', 0.12)

def lacquer(m, color, grime=True):
    """红漆船身：漆面有清漆层；凸起的棱角磨出木色；吃水线以下挂着青苔水垢。"""
    nt, b, _ = nodes(m); P(b, 'Coat Weight', 0.55); P(b, 'Coat Roughness', 0.1)
    tc = nt.nodes.new('ShaderNodeTexCoord'); geo = nt.nodes.new('ShaderNodeNewGeometry')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 18; nz.inputs['Detail'].default_value = 8; nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    wear = nt.nodes.new('ShaderNodeMapRange'); wear.inputs['From Min'].default_value = 0.52; wear.inputs['From Max'].default_value = 0.6
    pz = nt.nodes.new('ShaderNodeMath'); pz.operation = 'MULTIPLY'; nt.links.new(geo.outputs['Pointiness'], pz.inputs[0]); nt.links.new(nz.outputs['Fac'], pz.inputs[1])
    nt.links.new(pz.outputs[0], wear.inputs['Value'])
    c = nt.nodes.new('ShaderNodeMix'); c.data_type = 'RGBA'; c.inputs['A'].default_value = (*lin(color), 1); c.inputs['B'].default_value = (*lin('#6b4a2c'), 1)
    nt.links.new(wear.outputs[0], c.inputs['Factor'])
    out = c.outputs['Result']
    if grime:
        sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
        g = nt.nodes.new('ShaderNodeMapRange'); g.inputs['From Min'].default_value = 0.16; g.inputs['From Max'].default_value = 0.06
        nt.links.new(sep.outputs['Z'], g.inputs['Value'])
        c2 = nt.nodes.new('ShaderNodeMix'); c2.data_type = 'RGBA'; c2.inputs['B'].default_value = (*lin('#2d3224'), 1)
        nt.links.new(out, c2.inputs['A']); nt.links.new(g.outputs[0], c2.inputs['Factor']); out = c2.outputs['Result']
    nt.links.new(out, b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.22; rr.inputs['To Max'].default_value = 0.55
    nt.links.new(nz.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs[0], b.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.15; nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])

def base(n): return n.split('.')[0]
done = set()
for m in list(bpy.data.materials):
    k = base(m.name)
    if k == 'Skin': skin(m, '#e8c3a8')   # 白皙的肤色（同参考图）
    elif k == 'Linen': fabric(m, 'rough_linen', '#e6dccb', 3.0, sheen=0.6)
    elif k == 'Pants': fabric(m, 'rough_linen', '#28344a', 3.0, sheen=0.5)
    elif k == 'LegWrap': fabric(m, 'rough_linen', '#cfc4ae', 4.0, sheen=0.5, nstr=1.2)
    elif k == 'TeamMain' and m.name in ('TeamMain',) : fabric(m, 'fabric_pattern_05', '#a3180f', 6.0, sheen=0.7, rough_gain=1.1)   # 人物身上的队色布（头巾、腰带、袖缘）
    elif k == 'TeamMain': lacquer(m, '#8e140c')               # 船上的 TeamMain（.001）：红漆
    elif k == 'TeamHull': lacquer(m, '#7a120b')
    elif k == 'TeamDark': wood(m, 'dark_wooden_planks', None, 1.5, lacquer=0.25)
    elif k in ('Wood', 'PaddleWood'): wood(m, 'fine_grained_wood', '#d9a86c', 2.0, lacquer=0.35)
    elif k == 'Hair': simple(m, '#120c09', 0.38, coat=0.25)
    elif k == 'Brow': simple(m, '#1d140e', 0.6)
    elif k == 'EyeWhite': simple(m, '#d9cfc3', 0.04, coat=1.0, sss=0.5)
    elif k in ('Iris', 'IrisIn'): simple(m, '#3a2414', 0.1, coat=1.0)
    elif k == 'Limbus': simple(m, '#1a100a', 0.1, coat=1.0)
    elif k == 'Pupil': simple(m, '#030202', 0.05, coat=1.0)
    elif k == 'EyeCatch': simple(m, '#d9cfc3', 0.04, coat=1.0)   # 游戏里画上去的眼神光不要：真眼神光来自天空的反射
    elif k == 'Gold': simple(m, '#e2b45a', 0.3, metal=1.0)
    elif k == 'LanternSilk' and m.node_tree:
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b: P(b, 'Emission Strength', 6.0)

# ---------- 水 ----------
bpy.ops.mesh.primitive_plane_add(size=1, location=(BOAT_AT.x, BOAT_AT.y - 4, 0)); water = bpy.context.object; water.name = 'Lake'
oc = water.modifiers.new('ocean', 'OCEAN')
for k, v in dict(geometry_mode='GENERATE', size=1.0, spatial_size=30, repeat_x=5, repeat_y=5, resolution=14, viewport_resolution=6,
                 wave_scale=0.2, choppiness=1.2, wind_velocity=5.0, wave_alignment=0.4, wave_direction=0.6, use_normals=True, time=3.0).items():
    if hasattr(oc, k): setattr(oc, k, v)
water.location = (BOAT_AT.x - 80, BOAT_AT.y - 80, 0)
sol = water.modifiers.new('deep', 'SOLIDIFY'); sol.thickness = 3.0; sol.offset = -1
wm = bpy.data.materials.new('LakeWater'); nt, b, out = nodes(wm)
P(b, 'Base Color', (1, 1, 1, 1)); P(b, 'Roughness', 0.025); P(b, 'IOR', 1.333); P(b, 'Transmission Weight', 1.0)
va = nt.nodes.new('ShaderNodeVolumeAbsorption'); va.inputs['Color'].default_value = (*lin('#5f7a5c'), 1); va.inputs['Density'].default_value = 1.6
vs = nt.nodes.new('ShaderNodeVolumeScatter'); vs.inputs['Color'].default_value = (*lin('#4d6b55'), 1); vs.inputs['Density'].default_value = 0.25
vadd = nt.nodes.new('ShaderNodeAddShader'); nt.links.new(va.outputs[0], vadd.inputs[0]); nt.links.new(vs.outputs[0], vadd.inputs[1]); nt.links.new(vadd.outputs[0], out.inputs['Volume'])
tcw = nt.nodes.new('ShaderNodeTexCoord')
rip = nt.nodes.new('ShaderNodeTexNoise'); rip.inputs['Scale'].default_value = 0.9; rip.inputs['Detail'].default_value = 6; rip.inputs['Roughness'].default_value = 0.6
sq = nt.nodes.new('ShaderNodeMapping'); sq.inputs['Scale'].default_value = (6.0, 2.2, 1.0); nt.links.new(tcw.outputs['Object'], sq.inputs['Vector']); nt.links.new(sq.outputs[0], rip.inputs['Vector'])
wb = nt.nodes.new('ShaderNodeBump'); wb.inputs['Strength'].default_value = 0.35; wb.inputs['Distance'].default_value = 0.02
nt.links.new(rip.outputs['Fac'], wb.inputs['Height']); nt.links.new(wb.outputs[0], b.inputs['Normal']); P(b, 'Roughness', 0.045)
water.data.materials.append(wm)

# ---------- 水花：近侧两支桨入水时溅起、出水时带起的水 ----------
drop_m = bpy.data.materials.new('Drop'); _, db, _ = nodes(drop_m); P(db, 'Roughness', 0.0); P(db, 'IOR', 1.333); P(db, 'Transmission Weight', 1.0)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, -50)); drop = bpy.context.object; drop.name = 'DropShape'; drop.data.materials.append(drop_m)
bpy.ops.object.shade_smooth()
mist_m = bpy.data.materials.new('Mist'); _, mb_, _ = nodes(mist_m); P(mb_, 'Base Color', (0.9, 0.93, 0.95, 1)); P(mb_, 'Roughness', 0.35); P(mb_, 'Transmission Weight', 0.55); P(mb_, 'Subsurface Weight', 0.3)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -52)); mist = bpy.context.object; mist.name = 'MistShape'; mist.data.materials.append(mist_m)
foam_m = bpy.data.materials.new('Foam'); ft, fb, fo = nodes(foam_m); P(fb, 'Base Color', (0.85, 0.88, 0.88, 1)); P(fb, 'Roughness', 0.6); P(fb, 'Subsurface Weight', 0.4)
fn = ft.nodes.new('ShaderNodeTexVoronoi'); fn.inputs['Scale'].default_value = 40; fn.feature = 'DISTANCE_TO_EDGE'
fn2 = ft.nodes.new('ShaderNodeTexNoise'); fn2.inputs['Scale'].default_value = 9; fn2.inputs['Detail'].default_value = 6
fg = ft.nodes.new('ShaderNodeTexGradient'); fg.gradient_type = 'SPHERICAL'
ftc = ft.nodes.new('ShaderNodeTexCoord'); fmp = ft.nodes.new('ShaderNodeMapping'); fmp.inputs['Scale'].default_value = (2.4, 2.4, 2.4)
ft.links.new(ftc.outputs['Object'], fmp.inputs['Vector']); ft.links.new(fmp.outputs[0], fg.inputs['Vector'])
for t in (fn, fn2): ft.links.new(ftc.outputs['Object'], t.inputs['Vector'])
m1 = ft.nodes.new('ShaderNodeMath'); m1.operation = 'LESS_THAN'; m1.inputs[1].default_value = 0.06; ft.links.new(fn.outputs['Distance'], m1.inputs[0])
m2 = ft.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; ft.links.new(fg.outputs['Fac'], m2.inputs[0]); ft.links.new(fn2.outputs['Fac'], m2.inputs[1])
m3 = ft.nodes.new('ShaderNodeMath'); m3.operation = 'MULTIPLY'; m3.use_clamp = True; m3.inputs[1].default_value = 2.6
m4 = ft.nodes.new('ShaderNodeMath'); m4.operation = 'MAXIMUM'; ft.links.new(m1.outputs[0], m4.inputs[0]); ft.links.new(m2.outputs[0], m4.inputs[1]); ft.links.new(m4.outputs[0], m3.inputs[0])
m5 = ft.nodes.new('ShaderNodeMath'); m5.operation = 'MULTIPLY'; m5.use_clamp = True; ft.links.new(m3.outputs[0], m5.inputs[0]); ft.links.new(fg.outputs['Fac'], m5.inputs[1])
tr = ft.nodes.new('ShaderNodeBsdfTransparent'); mx = ft.nodes.new('ShaderNodeMixShader')
ft.links.new(m5.outputs[0], mx.inputs['Fac']); ft.links.new(tr.outputs[0], mx.inputs[1]); ft.links.new(fb.outputs[0], mx.inputs[2]); ft.links.new(mx.outputs[0], fo.inputs['Surface'])
def foam(name, where, r=0.42):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=48, y_subdivisions=48, size=2 * r, location=(where.x, where.y, 0.3)); f = bpy.context.object; f.name = name
    sw = f.modifiers.new('onwater', 'SHRINKWRAP'); sw.target = water; sw.wrap_method = 'PROJECT'; sw.use_project_z = True; sw.use_negative_direction = True; sw.use_positive_direction = True; sw.offset = 0.004
    f.data.materials.append(foam_m); return f
def splash(name, where, f0, f1, count, speed, rand, size, shape=None):
    bpy.ops.mesh.primitive_circle_add(vertices=12, radius=0.09, fill_type='NGON', location=where); e = bpy.context.object; e.name = name
    ps = e.modifiers.new('p', 'PARTICLE_SYSTEM').particle_system.settings
    ps.count = count; ps.frame_start = f0; ps.frame_end = f1; ps.lifetime = 40; ps.emit_from = 'FACE'
    ps.normal_factor = speed; ps.factor_random = rand; ps.object_align_factor = (0.0, 0.0, 0.0)
    ps.render_type = 'OBJECT'; ps.instance_object = shape or drop; ps.particle_size = size; ps.size_random = 0.7
    ps.use_rotations = False; e.show_instancer_for_render = False
    return e

# ---------- 布料：近侧两名桨手和鼓手的上衣 ----------
def pin_weights(tunic, rig):
    """上衣跟身体走的程度：肩、胸、腰带一圈全跟；下摆、袖口最松。"""
    vg = {g.index: g.name for g in tunic.vertex_groups}
    pin = tunic.vertex_groups.new(name='pin')
    sash = [o for o in bpy.data.objects if o.get('figure') == tunic.get('figure') and base(o.name.split('.', 1)[1]) == 'Sash']
    waist = np.mean([(v.co.z) for v in sash[0].data.vertices]) if sash else 0.3
    for v in tunic.data.vertices:
        w = {vg[g.group]: g.weight for g in v.groups if g.group in vg}
        torso = sum(x for k, x in w.items() if k in ('upper_chest', 'chest', 'neck') or k.startswith('clavicle'))
        arm = sum(x for k, x in w.items() if k.startswith(('upper_arm', 'forearm')))
        z = v.co.z
        p = 0.35 + 0.65 * min(1.0, torso * 1.3)
        p = max(p, math.exp(-((z - waist) / 0.035) ** 2))      # 腰带勒着
        if z < waist - 0.03: p = min(p, 0.12 + 0.5 * max(0.0, 1 - (waist - z) / 0.09))   # 腰带以下的下摆
        if arm > 0.4:
            sh = rig.data.bones['upper_arm.L' if v.co.y > 0 else 'upper_arm.R'].head_local
            p = min(p, max(0.1, 1.0 - (v.co - sh).length / 0.22))
        pin.add([v.index], max(0.0, min(1.0, p)), 'REPLACE')
    return pin

def simulate(parts, rig):
    tunic = next(o for o in parts if base(o.name.split('.', 1)[1]) == 'Tunic')
    body = next(o for o in parts if base(o.name.split('.', 1)[1]) == 'Body')
    pants = next(o for o in parts if base(o.name.split('.', 1)[1]) == 'Pants')
    pin_weights(tunic, rig)
    proxy = body.copy(); proxy.data = body.data.copy(); proxy.name = body.name + '.collide'; sc.collection.objects.link(proxy)
    dec = proxy.modifiers.new('d', 'DECIMATE'); dec.ratio = 0.12
    proxy.modifiers.move(len(proxy.modifiers) - 1, 0)   # 先减面再蒙皮
    proxy.hide_render = True; proxy.display_type = 'WIRE'
    for o in (proxy, pants):
        c = o.modifiers.new('collide', 'COLLISION'); o.collision.thickness_outer = 0.004; o.collision.cloth_friction = 6.0
    cl = tunic.modifiers.new('cloth', 'CLOTH'); s = cl.settings
    s.quality = 6; s.mass = 0.18; s.air_damping = 1.2; s.tension_stiffness = 12; s.compression_stiffness = 12; s.shear_stiffness = 6
    s.bending_stiffness = 0.25; s.vertex_group_mass = 'pin'; s.pin_stiffness = 1.0
    cs = cl.collision_settings; cs.distance_min = 0.004; cs.collision_quality = 3; cs.use_self_collision = False
    cl.point_cache.frame_start = 1; cl.point_cache.frame_end = SHOT + 2
    return tunic

def thicken(parts):
    tunic = next(o for o in parts if base(o.name.split('.', 1)[1]) == 'Tunic')
    so = tunic.modifiers.new('thick', 'SOLIDIFY'); so.thickness = 0.003; so.offset = 1
    ss = tunic.modifiers.new('smooth', 'SUBSURF'); ss.levels = 0; ss.render_levels = 1
    for o in parts:                              # 领口、腰带、袖缘跟着模拟出来的上衣走
        if base(o.name.split('.', 1)[1]) in ('Collar', 'CollarCord', 'CollarInner', 'Sash', 'SashBraid', 'SashEnd', 'Band') and STAGE == 'final' and tunic.modifiers.get('cloth'):
            sd = o.modifiers.new('follow', 'SURFACE_DEFORM'); sd.target = tunic
            with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.surfacedeform_bind(modifier='follow')
    return tunic

sc.frame_set(1)
sim = [rowers[0], rowers[2], (drig, dparts)] if STAGE == 'final' else []
for rig, parts in sim: simulate(parts, rig)
for rig, parts in rowers + [(drig, dparts)]: thicken(parts)

blade_hits = []
if STAGE == 'final':
    for i in (0, 2):
        rig = rowers[i][0]
        f_in = int(round(1 + (CYCLES) * L + [0, 1, -1, 0][i]))      # 这一桨入水的那一帧
        f_out = int(round(1 + (CYCLES - 1) * L + 0.38 * L + [0, 1, -1, 0][i]))
        tip = next(o for o in bpy.data.objects if o.name.startswith('BladeTip') and o.parent == rig) if any(o.name.startswith('BladeTip') and o.parent == rig for o in bpy.data.objects) else None
        sc.frame_set(f_in + 1); bpy.context.view_layer.update()
        y_side = W_((0.0, -0.95 if i % 2 == 0 else 0.95, 0.0))
        at = (tip.matrix_world.translation if tip else W_((bpy.data.objects[f'Seat{i}'].location.x + 0.45, -0.85, 0.1)))
        at = Vector((at.x, at.y, 0.02))
        blade_hits.append(at)
        splash(f'Splash{i}', at, f_in - 1, f_in + 3, 700, 2.0, 1.6, 0.006)
        splash(f'Spray{i}', at, f_in, f_in + 2, 1800, 3.0, 2.4, 0.0025, shape=mist); foam(f'Foam{i}', at)
        sc.frame_set(f_out); bpy.context.view_layer.update()
        at2 = (tip.matrix_world.translation if tip else at); splash(f'Drip{i}', Vector((at2.x, at2.y, max(0.05, at2.z))), f_out, f_out + 8, 300, 0.4, 0.8, 0.005)
    print('BLADE HITS', [tuple(round(c, 2) for c in p) for p in blade_hits])
    for f in range(1, SHOT + 1):                 # 一帧一帧往前算：布料、水花都要从头积累
        sc.frame_set(f)
        if f % 10 == 0: print('SIM frame', f, flush=True)
sc.frame_set(SHOT)

# ---------- 光和镜头 ----------
wd = sc.world or bpy.data.worlds.new('World'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree
for n in list(nt.nodes): nt.nodes.remove(n)
env_t = nt.nodes.new('ShaderNodeTexEnvironment'); env_t.image = bpy.data.images.load(os.path.join(TEX, 'qwantani_sunset_puresky_4k.hdr'))
px = np.array(env_t.image.pixels[:], np.float32).reshape(env_t.image.size[1], env_t.image.size[0], 4)
lum = px[..., :3].sum(-1); vy, ux = np.unravel_index(np.argmax(lum), lum.shape)
u, v = (ux + 0.5) / env_t.image.size[0], (vy + 0.5) / env_t.image.size[1]
sun_az, sun_el = (u - 0.5) * 2 * math.pi, (v - 0.5) * math.pi
want = math.atan2(-0.55, -0.85)                    # 太阳在镜头左前（船身 +x、-y 一侧），低低地照着桨手的脸
mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
mp.inputs['Rotation'].default_value = (0, 0, want - sun_az)
nt.links.new(tc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], env_t.inputs['Vector'])
bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 1.0
o = nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(env_t.outputs['Color'], bg.inputs['Color']); nt.links.new(bg.outputs[0], o.inputs['Surface'])
print(f'SUN in sky image: azimuth {math.degrees(sun_az):.0f}, elevation {math.degrees(sun_el):.1f} deg')

cam = bpy.data.objects.new('ShotCam', bpy.data.cameras.new('ShotCam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = W_(CAM_L); cam.rotation_euler = (W_(AIM_L) - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 40; cam.data.sensor_width = 36
hero = rowers[2][0]; head = hero.matrix_world @ hero.pose.bones['head'].head
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = (head - cam.location).length; cam.data.dof.aperture_fstop = 2.8
print('FOCUS', round(cam.data.dof.focus_distance, 2))

sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.resolution_percentage = 100
sc.render.filepath = OUT; sc.render.image_settings.file_format = 'PNG'
if STAGE == 'layout':
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'MATERIAL'
else:
    sc.render.engine = 'CYCLES'
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'OPTIX'
    cy = sc.cycles; cy.device = 'GPU'; cy.samples = SPP; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.015
    cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
    cy.max_bounces = 10; cy.diffuse_bounces = 4; cy.glossy_bounces = 4; cy.transmission_bounces = 10; cy.volume_bounces = 1
    cy.caustics_reflective = False; cy.caustics_refractive = False; cy.blur_glossy = 1.0; cy.sample_clamp_indirect = 8.0
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.3
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception: pass
    sc.view_settings.exposure = -0.35
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'showcase', f'shot_{STAGE}.blend'))
bpy.ops.render.render(write_still=True)
print('RENDERED', OUT)
# 近景：2 号座（近侧）桨手的脸，从船内另一侧斜前方看，85 mm、f/2
hp = hero.matrix_world @ hero.pose.bones['head'].head; R3 = broot.matrix_world.to_3x3()
eye = hero.matrix_world @ ((hero.pose.bones['head'].head + hero.pose.bones['head'].tail) / 2)
aim = eye - Vector((0, 0, 0.06)); cam.location = aim + R3 @ Vector((1.4, 0.85, -0.02)); cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 85; cam.data.dof.focus_distance = (eye - cam.location).length; cam.data.dof.aperture_fstop = 2.0
sc.render.filepath = OUT.replace('.png', '_closeup.png'); bpy.ops.render.render(write_still=True)
print('RENDERED', sc.render.filepath)
