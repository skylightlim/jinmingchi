# 岸边看客、记者和候场市集共用的人物。开赛后隐藏市集。
#   人：素材里的写实男、女身体（realhuman.py，女性的关节按同拓扑的位移场从男性骨骼搬过去），按宋人打扮穿衣梳头：
#       Scholar 圆领长袍、幞头（男）   Worker 交领短衣、裤、绑腿、包头巾（男）   Lady 褙子、长裙、高髻插簪戴花（女）
#       Boy / Girl 小孩：按儿童比例调整各段骨长和围度，短衣长裤，男孩一撮顶髻、女孩两个丫髻
#   每人四种材质：Tunic 上衣 / Pants 下裳 / Accent 点缀（领缘、腰带、头巾、花）是白色，网页按人随机上色；
#       Rest 是皮肤、头发、幞头、眼睛、鞋……烘成顶点色共用一个材质（少几个绘制调用）。
#   动作片段（骨架原地动，网页沿路径移动根节点）：Walk 散步、Run 小孩跑、Idle 站着、Photo 举手机拍照、Pose 摆姿势（团扇）、
#       Selfie 自拍、Eat 吃糖葫芦、Serve 摊主招呼递东西、HoldL/HoldR 牵手走（大人左手、小孩右手，手的位置相对根节点固定，两边对得上）
#   岸边的看客：网页将动画烘成骨骼贴图，实例化、按人配色。
#   小吃摊：糖葫芦、包子、胡饼、馄饨、鲜果、香饮子、炙羊肉，各带招牌字。
# 坐标同 figures.py：人面朝 +X、左手 +Y、脚底 z=0。
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from lib import *
import realhuman as H
import figures as F
from realhuman import P, upd, rot_about, aim, two_bone, reset
import limbs as LB

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FPS = 24
RUN_STEP = 0.70
R = random.Random(11)

# ---------- 材质 ----------
REST_SRC = ('Skin', 'Hair', 'EyeWhite', 'Iris', 'IrisIn', 'Limbus', 'Pupil', 'Brow', 'HDCap', 'HDShoe', 'Gold', 'HDPhone', 'HDFan', 'HDHaw', 'HDStick',
            'HDCam', 'HDLens', 'HDGlass', 'HDTv', 'HDMic', 'HDMicHead', 'HDJade', 'HDPouch')
def mats():
    M = H.materials()
    M['tunic'] = tex_mat('HDTunic', 'rough_linen', tile=0.25, tint='#ffffff', sat=0.0, gain=1.25, rough=0.85, nstr=0.6)
    M['pants'] = tex_mat('HDPants', 'rough_linen', tile=0.25, tint='#ffffff', sat=0.0, gain=1.2, rough=0.9, nstr=0.6)
    M['accent'] = mat('HDAccent', '#ffffff', 0.6)
    M['cap'] = mat('HDCap', '#141210', 0.5); M['shoe'] = mat('HDShoe', '#241f1e', 0.84)
    M['cam'] = mat('HDCam', '#1a1b1e', 0.45); M['lens'] = mat('HDLens', '#d9d7d0', 0.35); M['glass'] = mat('HDGlass', '#0b1018', 0.08)
    M['tv'] = mat('HDTv', '#2c2e33', 0.5); M['mic'] = mat('HDMic', '#151515', 0.5); M['michead'] = mat('HDMicHead', '#3a3b3d', 0.8)
    M['jade'] = mat('HDJade', '#6fa58c', 0.25); M['pouch'] = mat('HDPouch', '#7a2a1c', 0.7)
    M['phone'] = mat('HDPhone', '#16181c', 0.3); M['fan'] = mat('HDFan', '#e9dcc4', 0.7); M['haw'] = mat('HDHaw', '#b3121a', 0.25); M['stick'] = mat('HDStick', '#b98d55', 0.7)
    r = bpy.data.materials.new('HDRest'); r.use_nodes = True; nt = r.node_tree; b = nt.nodes['Principled BSDF']
    ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Color'; nt.links.new(ca.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.62
    M['rest'] = r
    return M

def bake_rest(ob, M, female=False):
    """Rest 类材质的面：把材质底色写进顶点色（面角），换成共用的 HDRest。"""
    me = ob.data; names = [m.name if m else '' for m in me.materials]
    if not any(n.split('.')[0] in REST_SRC for n in names): return
    col = me.color_attributes.get('Color') or me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
    base = []
    for m in me.materials:
        c = (1, 1, 1, 1)
        if m and m.use_nodes and m.node_tree.nodes.get('Principled BSDF'): c = tuple(m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value)
        base.append(c)
    if M['rest'].name not in names: me.materials.append(M['rest']); names.append(M['rest'].name)
    ri = names.index(M['rest'].name); white = (1.0, 1.0, 1.0, 1.0)
    for p in me.polygons:
        src = names[p.material_index].split('.')[0]
        c = base[p.material_index] if src in REST_SRC else white
        for li in p.loop_indices: col.data[li].color = c
    H.lip_color(ob, female)
    for p in me.polygons:
        if names[p.material_index].split('.')[0] in REST_SRC: p.material_index = ri
    # 用不到的材质槽去掉
    used = sorted({p.material_index for p in me.polygons}); remap = {o: i for i, o in enumerate(used)}
    keep = [me.materials[i] for i in used]
    idx = [remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for m in keep: me.materials.append(m)
    me.polygons.foreach_set('material_index', idx); me.update()

# ---------- 穿衣 ----------
def cover_delete(body, cover, rings=2):
    """删掉被衣服盖住的身体面（往里缩几圈，边缘留着防穿帮）。"""
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    inside = set(i for i in range(len(bm.verts)) if cover[i])
    for _ in range(rings):
        edge = set(v.index for v in bm.verts if v.index in inside and any(n.index not in inside for e in v.link_edges for n in e.verts))
        inside -= edge
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.index in inside for v in f.verts)], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(body.data); bm.free(); H._BP.clear()

def skirt(name, body, rig, G, M, mat_, z_top, z_hem, gap0=0.02, gap1=0.07, n=56, grow=True, outside=None):
    """从腰往下的裙/袍下摆：每个高度取两腿（和臀）的外轮廓椭圆，往外留空、往下张开。权重：腰部跟 hips，越往下越跟两条大腿。
    outside=(prof, margin)：罩在另一条裙子外面（褙子下摆罩长裙），每个高度都比它的椭圆（prof，skirt 返回的第三项）大 margin。
    返回 (网格, 盖住的身体顶点, prof=[(z, cx, rx, ry)…])。"""
    B = H.body_pts(body); dom, tt, _ = H.bone_param(body, rig)
    legs = np.array([d in ('hips', 'spine', 'thigh.L', 'thigh.R', 'shin.L', 'shin.R') for d in dom])
    K = 19; rings = []; prof = []
    # 褙子从腰下分开，露出里面的百褶裙。后两圈缩短间距，给下摆镶边。
    open_front = name == 'CoatHem'
    n = 72 if name == 'Skirt' else 56
    zs = [z_top + (z_hem - z_top) * (k / (K - 1)) for k in range(K)]
    zs[-2] = z_hem + .038
    def under_at(z):                               # 里面那条裙子在高度 z 的椭圆（线性插值，超出两头取端点）
        P = sorted(outside[0])
        if z <= P[0][0]: return P[0][1:]
        if z >= P[-1][0]: return P[-1][1:]
        for a, b in zip(P, P[1:]):
            if a[0] <= z <= b[0]:
                u = (z - a[0]) / max(1e-6, b[0] - a[0]); return tuple(a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
    prev = None
    for k, z in enumerate(zs):
        m = legs & (np.abs(B[:, 2] - z) < 0.025)
        if m.sum() < 20: m = legs & (np.abs(B[:, 2] - z) < 0.06)
        S = B[m]; cx = (S[:, 0].max() + S[:, 0].min()) / 2; rx = (S[:, 0].max() - S[:, 0].min()) / 2; ry = np.abs(S[:, 1]).max()
        f = k / (K - 1); g = gap0 + (gap1 - gap0) * f ** 1.6
        rx, ry = rx + g, ry + g
        if prev and grow:                          # 往下不收：布是垂下去的，不会贴回腿上
            rx, ry = max(rx, prev[1] + .002*f), max(ry, prev[2] + .004*f)
        elif prev:                                 # 褙子下摆：贴着臀腿，只略收
            rx, ry = max(rx, prev[1] * 0.93), max(ry, prev[2] * 0.93)
        if outside:                                # 以前褙子往下收、长裙往下张，膝盖往下裙子反倒在褙子外面，下摆一圈红色锯齿
            ucx, urx, ury = under_at(z); mg = outside[1]
            rx, ry = max(rx, urx + abs(cx - ucx) + mg), max(ry, ury + mg)
        prev = (cx, rx, ry)
        if name == 'Skirt':
            # 小腿前摆时裙摆向前鼓起；静止时保留落地的褶量。
            rx += .076*f**3
            cx += .016*f**3
        if open_front:
            # 腰头贴合上衣，下摆再放开，盖住内裙的腰口。
            rx -= .016*max(0, 1-7*f)
            ry -= .016*max(0, 1-7*f)
        prof.append((z, cx, rx, ry))
        # 腰头压平，向下放出长褶。内外两层共用同一相位，边缘不会交叉。
        ring = []
        for i in range(n):
            if open_front:
                edge = .12 + .21 * f
                a = -edge - (math.tau - 2*edge) * i / (n-1)
            else:
                a = -math.tau * i / n
            phase = (14 if name in ('Skirt', 'CoatHem') else 10) * a + 0.55 * math.sin(3 * a) + 0.75 * (z_top - z)
            fold = min(1.0, (z_top - z) / 0.45) * (0.014 * math.cos(phase) + 0.004 * math.cos(2 * phase + a))
            ring.append(Vector((cx + (rx + fold) * math.cos(a), (ry + fold) * math.sin(a), z)))
        rings.append(ring)
    bm = bmesh.new()
    bm_loft(bm, rings, closed=not open_front, uv_scale=((z_top - z_hem) / .25, 5))
    cols = n - 1 if open_front else n
    for i, face in enumerate(bm.faces):
        row, col = divmod(i, cols)
        if row == K-2 or open_front and (row == 0 or col in (0, cols-1)): face.material_index = 1
    ob = mesh_obj(name, bm, [mat_, M['accent']], sharp=0)
    solidify(ob, .004, 1)
    zk = (G['kneeL'].z + G['kneeR'].z) / 2
    for g in ('hips', 'thigh.L', 'thigh.R'): ob.vertex_groups.new(name=g)
    for v in ob.data.vertices:
        u = min(1.0, max(0.0, (z_top - v.co.z) / max(0.05, z_top - zk))); leg = 0.85 * u ** 1.3
        s = min(1.0, max(0.0, (v.co.y + 0.07) / 0.14)); s = s * s * (3 - 2 * s)
        ob.vertex_groups['hips'].add([v.index], 1 - leg, 'REPLACE')
        ob.vertex_groups['thigh.L'].add([v.index], leg * s, 'REPLACE'); ob.vertex_groups['thigh.R'].add([v.index], leg * (1 - s), 'REPLACE')
    ob.parent = rig; md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig
    cover = legs & (B[:, 2] < z_top - 0.02) & (B[:, 2] > z_hem + 0.07) & np.array([d.startswith(('thigh', 'shin')) or d == 'hips' for d in dom])
    return ob, cover, prof

# ---------- 裙摆布料：裙骨 + Blender 布料模拟，烘进每个动作片段 ----------
# 袍、长裙、褙子下摆以前按高度跟两条大腿走，迈步时裙子像裤腿一样劈开。现在 hips 下面一圈 SKIRT_N 串、每串两节的裙骨
# （skirt0a→skirt0b……），腰以下的布按角度、高度分给它们。每个动作片段跑一遍 Blender 布料模拟：低模裙子腰那圈钉在 hips 上，
# 套在两条腿的碰撞体外面，先空跑几圈让布进入稳定的摆动，再把接下来两圈里裙子的形状换成裙骨的转动、首尾交叉淡化成无缝循环，烘进片段。
# 网页上就是普通的骨骼动画：人群的骨骼贴图、近处的 SkinnedMesh 都不用改。
SKIRT_N = 8
SKIRT = {}
CLOTH = dict(quality=12, mass=0.4, air=1.0, tension=40, shear=5, bend=15.0, damp=5, bend_damp=0.5, dist=0.008, thick=0.01, friction=0.2)   # 布料参数（调试脚本可以改）       # 种类 -> 轮廓、几串骨头的高度、腿的粗细、给别的零件改权重的函数

def _prof_at(prof, z):
    P = sorted(prof)
    if z >= P[-1][0]: return P[-1][1:]
    if z <= P[0][0]: return P[0][1:]
    for a, b in zip(P, P[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(1e-6, b[0] - a[0]); return tuple(a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))

def skirt_rig(kind, rig, body, G, prof, z_top, z_hem, meshes):
    """hips 下面加一圈裙骨；meshes 里腰以下的顶点改成跟裙骨走（按角度分给相邻两串，按高度分给上下两节）。"""
    th = [rig.data.bones[n].head_local.z for n in ('thigh.L', 'thigh.R')]
    z_a = min(z_top - 0.06, sum(th) / 2)                       # 髋关节那么高往下，布离开身体自己垂
    zk = (G['kneeL'].z + G['kneeR'].z) / 2
    z_b = max(z_hem + 0.12, min(zk, z_a - 0.18))
    def pt(a, z):
        cx, rx, ry = _prof_at(prof, z); return Vector((cx + rx * math.cos(a), ry * math.sin(a), z))
    H.select_only([rig], rig); bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
    for c in range(SKIRT_N):
        a = math.tau * c / SKIRT_N
        A = eb.new(f'skirt{c}a'); A.head, A.tail = pt(a, z_a), pt(a, z_b); A.parent = eb['hips']; A.use_deform = True
        B = eb.new(f'skirt{c}b'); B.head, B.tail = pt(a, z_b), pt(a, z_hem); B.parent = A; B.use_connect = True; B.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    def weigh(o):
        for c in range(SKIRT_N):
            for e in 'ab':
                if not o.vertex_groups.get(f'skirt{c}{e}'): o.vertex_groups.new(name=f'skirt{c}{e}')
        if not o.vertex_groups.get('hips'): o.vertex_groups.new(name='hips')
        bpy.context.view_layer.update()                     # 刚建的零件（玉佩这些带位置的）matrix_world 还没更新，不刷新的话量出来的高度是错的
        Mw = o.matrix_world.copy(); groups = list(o.vertex_groups)
        for v in o.data.vertices:
            co = Mw @ v.co
            if co.z > z_a + 0.04: continue                      # 腰那段照旧
            cx, rx, ry = _prof_at(prof, min(max(co.z, z_hem), z_top))
            f = (math.atan2(co.y / max(ry, 1e-3), (co.x - cx) / max(rx, 1e-3)) % math.tau) / math.tau * SKIRT_N
            c0 = int(f) % SKIRT_N; c1 = (c0 + 1) % SKIRT_N; sa = f - int(f)
            hb = min(1.0, max(0.0, (z_a + 0.04 - co.z) / 0.1)); hb = hb * hb * (3 - 2 * hb)      # 腰 → 裙骨
            u = min(1.0, max(0.0, (z_b + 0.06 - co.z) / 0.12)); u = u * u * (3 - 2 * u)          # 上节 → 下节
            for g in groups: g.remove([v.index])
            W = {'hips': 1 - hb, f'skirt{c0}a': hb * (1 - sa) * (1 - u), f'skirt{c1}a': hb * sa * (1 - u),
                 f'skirt{c0}b': hb * (1 - sa) * u, f'skirt{c1}b': hb * sa * u}
            for n, w in W.items():
                if w > 1e-4: o.vertex_groups[n].add([v.index], w, 'REPLACE')
    for o in meshes: weigh(o)
    # 腿的碰撞体（锥台）：裙子底下的腿面待会儿要删，先量粗细（各段靠两头的顶点离骨轴多远，取 80% 分位）
    dom, _, _ = H.bone_param(body, rig); P = H.body_pts(body); legs = {}
    for n in ('thigh.L', 'thigh.R', 'shin.L', 'shin.R'):
        b = rig.data.bones[n]; h, t = np.array(b.head_local), np.array(b.tail_local); L = np.linalg.norm(t - h); d = (t - h) / L
        m = np.array([x == n for x in dom]); Q = P[m] - h; al = Q @ d / L; rad = np.linalg.norm(Q - np.outer(Q @ d, d), axis=1)
        r0 = float(np.percentile(rad[al < 0.35], 80)) if (al < 0.35).sum() > 10 else 0.07
        r1 = float(np.percentile(rad[al > 0.65], 80)) if (al > 0.65).sum() > 10 else 0.05
        legs[n] = (min(r0, 0.09), min(r1, 0.07))
    SKIRT[kind] = dict(prof=prof, z_top=z_top, z_a=z_a, z_b=z_b, z_hem=z_hem, legs=legs, weigh=weigh)
    print(f'SKIRT {kind}: z_a {z_a:.2f} z_b {z_b:.2f} hem {z_hem:.2f}, legs ' + ', '.join(f'{n} {a:.3f}/{b:.3f}' for n, (a, b) in legs.items()), flush=True)

def cloth_bake(kind, rig, names, probe=None):
    """names 里每个片段：布料模拟 → 裙骨转动，写回片段（覆盖 key_all 打的静止关键帧）。"""
    S = SKIRT[kind]; prof, z_top, z_a, z_b, z_hem = S['prof'], S['z_top'], S['z_a'], S['z_b'], S['z_hem']
    sc = bpy.context.scene; ad = rig.animation_data; NC = SKIRT_N * 4
    zs = [z_top, (z_top + z_a) / 2, z_a] + [z_a + (z_b - z_a) * k / 4 for k in range(1, 5)] + [z_b + (z_hem - z_b) * k / 4 for k in range(1, 5)]
    ia, ib, ih = 2, 6, len(zs) - 1
    rings = []
    for z in zs:
        cx, rx, ry = _prof_at(prof, z); rings.append([Vector((cx + rx * math.cos(math.tau * i / NC), ry * math.sin(math.tau * i / NC), z)) for i in range(NC)])
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rings]
    for k in range(len(rings) - 1):
        for i in range(NC): bm.faces.new((vs[k][i], vs[k][(i + 1) % NC], vs[k + 1][(i + 1) % NC], vs[k + 1][i]))
    me = bpy.data.meshes.new('SkirtSim'); bm.to_mesh(me); bm.free()
    px = bpy.data.objects.new('SkirtSim', me); sc.collection.objects.link(px)
    gh = px.vertex_groups.new(name='hips'); gh.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    gp = px.vertex_groups.new(name='pin'); gp.add(list(range((ia + 1) * NC)), 1.0, 'REPLACE')
    px.modifiers.new('rig', 'ARMATURE').object = rig
    def cloth(frames):                                           # 每个片段一个新的布料修改器：缓存从头算，不会读到上一个片段的
        for m in [m for m in px.modifiers if m.type == 'CLOTH']: px.modifiers.remove(m)
        cm = px.modifiers.new('cloth', 'CLOTH'); cs = cm.settings
        C = CLOTH; cs.quality = C['quality']; cs.mass = C['mass']; cs.air_damping = C['air']; cs.vertex_group_mass = 'pin'; cs.pin_stiffness = 1.0
        cs.tension_stiffness = cs.compression_stiffness = C['tension']; cs.shear_stiffness = C['shear']; cs.bending_stiffness = C['bend']
        cs.tension_damping = cs.compression_damping = cs.shear_damping = C['damp']; cs.bending_damping = C['bend_damp']
        cc = cm.collision_settings; cc.collision_quality = 4; cc.distance_min = C['dist']; cc.use_self_collision = False
        cm.point_cache.frame_start = 0; cm.point_cache.frame_end = frames
        return cm
    cols = []                                                    # 腿：骨头两头各伸出一点的锥台，刚性跟骨头
    for n, (r0, r1) in S['legs'].items():
        b = rig.data.bones[n]; h, t = b.head_local.copy(), b.tail_local.copy(); d = (t - h).normalized()
        ax = d.orthogonal().normalized(); ay = d.cross(ax)
        top = h if n.startswith('thigh') else h - d * 0.03                # 大腿从髋关节起（再往上是钉住的腰臀），小腿从膝盖上一点起
        cr = [[c + (ax * math.cos(math.tau * i / 10) + ay * math.sin(math.tau * i / 10)) * r for i in range(10)] for c, r in ((top, r0), (t + d * 0.04, r1))]
        bm = bmesh.new(); bm_loft(bm, cr, closed=True, cap0=True, cap1=True); m2 = bpy.data.meshes.new('LegCol'); bm.to_mesh(m2); bm.free()
        o = bpy.data.objects.new('LegCol', m2); sc.collection.objects.link(o)
        o.vertex_groups.new(name=n).add(list(range(len(m2.vertices))), 1.0, 'REPLACE'); o.modifiers.new('rig', 'ARMATURE').object = rig
        o.modifiers.new('col', 'COLLISION'); o.collision.use = True; o.collision.thickness_outer = CLOTH['thick']; o.collision.cloth_friction = CLOTH['friction']; o.collision.damping = 0.2
        cols.append(o)
    # 别的网格的蒙皮先关掉（每帧都要求值一遍场景）；片段一个个单独放
    mods = [m for o in bpy.data.objects if o.type == 'MESH' and o is not px and o not in cols for m in o.modifiers if m.type == 'ARMATURE' and m.show_viewport]
    for m in mods: m.show_viewport = False
    tracks = {tr.name: tr for tr in ad.nla_tracks}; mute0 = {tr.name: tr.mute for tr in ad.nla_tracks}
    def fcurves(act): return [fc for ly in act.layers for sp in ly.strips for cb in sp.channelbags for fc in cb.fcurves]
    chains = [(f'skirt{c}a', f'skirt{c}b') for c in range(SKIRT_N)]
    def aim(targets):
        """targets[c] = (膝高那圈的点, 下摆的点)，骨架空间。返回每根裙骨的局部转动。"""
        par0 = rig.pose.bones['hips'].matrix.copy(); out = {}
        for (na, nb), tg in zip(chains, targets):
            par = par0
            for nm, T in zip((na, nb), tg):
                b = rig.data.bones[nm]; M0 = par @ (b.parent.matrix_local.inverted() @ b.matrix_local)
                head = M0.to_translation(); R0 = M0.to_3x3().normalized()
                q = (R0 @ Vector((0, 1, 0))).rotation_difference((T - head).normalized()); Rn = q.to_matrix() @ R0
                out[nm] = (R0.inverted() @ Rn).to_quaternion(); par = Matrix.Translation(head) @ Rn.to_4x4()
        return out
    t0 = __import__('time').time()
    try:
        for name in names:
            st = tracks[name].strips[0]; act = st.action
            N = int(round(st.action_frame_end - st.action_frame_start)); warm = max(1, math.ceil(48 / N)); loops = warm + 2
            # 片段直接挂到骨架上、曲线加循环修改器转几圈（这里 NLA 片段驱动不了骨架：Blender 5 求值时不读它们）
            for t2 in ad.nla_tracks: t2.mute = True
            cyc = [(fc, fc.modifiers.new('CYCLES')) for fc in fcurves(act)]
            # 布一开始要整个套在腿外面：从静止姿势（腿并拢）慢慢摆到片段第 0 帧，再开始放片段。碰撞是单面的，
            # 第 0 帧就迈着腿的话那条腿一开始就在布外面，之后一直穿在外面
            act.update_tag(); ad.action = act; sc.frame_set(0)
            P0 = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in rig.pose.bones}
            ad.action = None; E = N * math.ceil(24 / N)                  # 摆过去用的帧数取 N 的整数倍：片段从第 0 帧接上
            cloth(E + loops * N + 1)
            for f in range(E):
                w = f / E; w = w * w * (3 - 2 * w)
                for pb in rig.pose.bones: l, q = P0[pb.name]; pb.location = l * w; pb.rotation_quaternion = Quaternion().slerp(q, w)
                sc.frame_set(f)
            ad.action = act                                              # 不 update_tag 的话循环修改器不生效，过了第一圈骨架就停在末帧
            rec = []; Mi = rig.matrix_world.inverted(); dg = bpy.context.evaluated_depsgraph_get()
            for f in range(E, E + loops * N + 1):
                sc.frame_set(f)
                if f < E + warm * N: continue
                ev = px.evaluated_get(dg); m3 = ev.to_mesh(); co = np.empty(len(m3.vertices) * 3); m3.vertices.foreach_get('co', co); ev.to_mesh_clear()
                co = co.reshape(-1, 3); Wm = Mi @ px.matrix_world
                if probe: probe(name, f, co, px.matrix_world)
                def at(k, c): return Wm @ Vector(co[[k * NC + (4 * c + j) % NC for j in (-1, 0, 1)]].mean(0))
                rec.append(aim([(at(ib, c), at(ih, c)) for c in range(SKIRT_N)]))
            A, Bq = rec[:N + 1], rec[N:2 * N + 1]               # 连着的两圈：A 的末帧就是 B 的首帧
            for fc, m in cyc: fc.modifiers.remove(m)
            act.update_tag()
            for i in range(N + 1):
                w = i / N
                for nm in A[i]:
                    qa, qb = A[i][nm], Bq[i][nm]
                    if qa.dot(qb) < 0: qa = -qa
                    pb = rig.pose.bones[nm]; pb.rotation_quaternion = qb.slerp(qa, w); pb.keyframe_insert('rotation_quaternion', frame=i)
            sc.frame_set(N // 2); got = rig.pose.bones['skirt0b'].rotation_quaternion.copy(); ad.action = None   # 关键帧确实进了这个片段
            want = Bq[N // 2]['skirt0b'].slerp(A[N // 2]['skirt0b'] if A[N // 2]['skirt0b'].dot(Bq[N // 2]['skirt0b']) >= 0 else -A[N // 2]['skirt0b'], (N // 2) / N)
            if abs(got.dot(want)) < 0.999: print(f'CLOTH WARNING {name}: keys not read back ({tuple(got)} vs {tuple(want)})', flush=True)
            ang = max(2 * math.degrees(math.acos(min(1.0, abs(q.w)))) for fr in rec for q in fr.values())
            print(f'CLOTH {name}: {N} frames x {loops} loops (+{E} ease-in), max skirt bone swing {ang:.1f} deg', flush=True)
    finally:
        for nm, tr in tracks.items(): tr.mute = mute0[nm]
        ad.action = None
        for m in mods: m.show_viewport = True
        for o in [px] + cols: bpy.data.objects.remove(o, do_unlink=True)
        sc.frame_set(0); reset(rig)
    print(f'CLOTH {kind}: {len(names)} clips in {__import__("time").time() - t0:.0f}s', flush=True)

def upper(body, rig, G, M, sleeve=0.86, waist_drop=0.08, name='Upper', off=0.022):
    waist_z = G['L3'].z
    def rule(d, t, w, co):
        if d in ('spine', 'chest', 'upper_chest') or d.startswith('clavicle'): return True
        if d == 'hips': return co.z > waist_z - waist_drop
        if d.startswith('upper_arm'): return True
        if d.startswith('forearm'): return t < sleeve
        return False
    keep = H.region(body, rig, rule)
    def offset(co):   # 袖子往手腕方向越来越宽松
        return off
    sh = H.shell(body, keep, name, offset, M['tunic'], thick=0, smooth=40, min_gap=0.012, coarse=1, waist=waist_z)   # 退两级再抹：布绷在胸背上，看不出肌肉
    H.sleeve_weights(sh, rig)
    if name == 'Upper':
        # 宋袍宽袖从肘下渐放。袖底多留布，向腕部作纵褶；袖筒内外层同时随前臂转。
        for side in 'LR':
            b = rig.data.bones['forearm.' + side]
            group = sh.vertex_groups[b.name].index
            d = (b.tail_local - b.head_local).normalized()
            back = Vector((-1,0,0))
            back = (back - d * back.dot(d)).normalized()
            for v in sh.data.vertices:
                w = next((g.weight for g in v.groups if g.group == group), 0.)
                if w <= .01: continue
                p = v.co - b.head_local
                t = max(0, min(1, p.dot(d) / b.length / sleeve))
                r = (p - d * p.dot(d)).normalized()
                az = math.atan2(r.dot(d.cross(back)), r.dot(back))
                flare = .004 + .023*t**2 + .003*math.cos(6*az + 1.2*t)
                v.co += w * (r*flare + back*(.012*t))
        sh.data.update()
        H.sleeve_border(sh, rig, 'forearm', M['accent'], .057)
    solidify(sh, .003, 1)
    return sh, keep

def collar(shell, G, M, kind='round', down=0.45, extra=None):
    """领缘：round = 圆领（颈根一圈）；straight = 褙子的直领（从后颈绕到胸前两条平行往下）。"""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); bvhs = [BVHTree.FromObject(o, dg) for o in (shell, extra) if o]
    class _B:
        def ray_cast(self, o, d, dist):
            hs = [b.ray_cast(o, d, dist) for b in bvhs]; hs = [h for h in hs if h[0] is not None]
            return min(hs, key=lambda h: h[3]) if hs else (None, None, None, None)
    bvh = _B()
    CT = G['CT']; notch = (G['scL'] + G['scR']) / 2; cx = (CT.x + notch.x) / 2
    def hit(a, z):
        d = Vector((math.cos(a), math.sin(a), 0)); o = Vector((cx, 0, z)); h = bvh.ray_cast(o + d * 0.4, -d, 0.4)
        return (h[0], h[1]) if h[0] is not None and (h[0] - o).dot(d) > 0.02 else None
    def top_z(a):
        z = CT.z + 0.14
        while z > CT.z - 0.25:
            if hit(a, z): return z
            z -= 0.003
        return None
    out = []
    if kind == 'round':
        path = []
        for i in range(48):
            a = 2 * math.pi * i / 48; z = top_z(a)
            if z is not None:
                h = hit(a, z - 0.016)
                if h: path.append(h)
        if len(path) > 30: out.append(H.strip('Collar', path, 0.028, M['accent'], lift=0.004, thick=0.003, closed=True, across=(0, 0, 1)))
    else:
        for s in (1, -1):          # 从后颈绕过颈侧到胸前，再顺着前襟直直往下
            path = []
            for i in range(16):
                a = math.radians(s * (174 - 160 * i / 15)); z = top_z(a)
                if z is not None:
                    h = hit(a, z - 0.015)
                    if h: path.append(h)
            z0 = top_z(math.radians(s * 14))
            if z0 is not None:
                for i in range(1, 30):
                    h = hit(math.radians(s * 14), z0 - 0.015 - down * i / 29)
                    if h: path.append(h)
            if len(path) > 12:
                out.append(H.strip('Lapel', path, .039, M['accent'], lift=.005, thick=.003))
                out.append(H.strip('Lapel', path, .004, M['gold'], lift=.008, thick=.001))
    return out

def belt(shell, G, M, z, w=0.04, name='Belt'):
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(shell, bpy.context.evaluated_depsgraph_get())
    c = Vector((G['L3'].x + 0.02, 0, z)); ring = []
    for i in range(56):
        a = 2 * math.pi * i / 56; d = Vector((math.cos(a), math.sin(a), 0)); h = bvh.ray_cast(c + d * 0.4, -d, 0.4)
        if h[0] is not None: ring.append((h[0], h[1]))
    return [H.strip(name, ring, w, M['accent'], lift=0.006, thick=0.004, closed=True, across=(0, 0, 1))] if len(ring) > 40 else []

def shoes(body, rig, G, M):
    keep = H.region(body, rig, lambda d, t, w, co: d.startswith(('foot', 'toe')) or (d.startswith('shin') and t > 0.94))
    # 以鞋楦截面做出圆头、厚底、鞋口，保留脚背弧度，不把每根脚趾印在鞋上。
    bm = bmesh.new()
    for k in 'LR':
        heel, toe = G['heel'+k], G['toe'+k]
        front = (toe - heel).normalized()
        side = Z.cross(front)
        ankle = G['ankle'+k]
        length = (toe - heel).length
        rings = []
        for z, lo, hi, width in [
            (.001, -.035, 1.04, .054), (.013, -.043, 1.06, .058),
            (.018, -.041, 1.055, .057), (.038, -.024, 1.05, .056),
            (.055, -.015, 1.00, .053), (.070, -.012, .80, .049),
            (.094, .012, .52, .046), (.122, .029, .458, .045),
            (.132, .029, .458, .046), (.134, .053, .417, .038)]:
            row = []
            for i in range(32):
                a = math.tau*i/32
                u = math.copysign(abs(math.cos(a))**.72, math.cos(a))
                v = math.copysign(abs(math.sin(a))**.72, math.sin(a))
                t = lo + (u+1)*.5*(hi-lo)
                p = heel + front*(t*length) + side*(v*width*(.92 + .13*u))
                q = min(1.,max(0.,(z-.07)/.06))
                p += side * ((ankle-heel).dot(side)*q)
                p.z = z + .012*max(0.,(t-.78)/.28)**2
                row.append(p)
            rings.append(row)
        bm_loft(bm, rings, cap0=True)
    shoe = mesh_obj('Shoe', bm, M['shoe'], sharp=42)
    H.weights_from(shoe, body)
    shoe.parent = rig
    return shoe, keep

ARMISH = ('upper_arm', 'forearm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
def torso_only(ob, G):
    """领缘、腰带、前襟：只跟躯干走。从衣服拷来的权重里去掉手臂（垂着的手就在胯边，最近的面常是袖子），
    腰以下按裙子的规则跟 hips / 两条大腿。"""
    waist = G['L3'].z; zk = (G['kneeL'].z + G['kneeR'].z) / 2
    for g in ('hips', 'thigh.L', 'thigh.R', 'spine'):
        if not ob.vertex_groups.get(g): ob.vertex_groups.new(name=g)
    names = {g.index: g.name for g in ob.vertex_groups}
    for v in ob.data.vertices:
        if v.co.z < waist - 0.03:
            for g in list(v.groups): ob.vertex_groups[names[g.group]].remove([v.index])
            u = min(1.0, max(0.0, (waist - v.co.z) / max(0.05, waist - zk))); leg = 0.85 * u ** 1.3
            sd = min(1.0, max(0.0, (v.co.y + 0.07) / 0.14)); sd = sd * sd * (3 - 2 * sd)
            ob.vertex_groups['hips'].add([v.index], 1 - leg, 'REPLACE')
            ob.vertex_groups['thigh.L'].add([v.index], leg * sd, 'REPLACE'); ob.vertex_groups['thigh.R'].add([v.index], leg * (1 - sd), 'REPLACE')
            continue
        arm = [g for g in v.groups if names[g.group].startswith(ARMISH)]
        if not arm: continue
        for g in arm: ob.vertex_groups[names[g.group]].remove([v.index])
        if not any(g.weight > 1e-4 for g in v.groups): ob.vertex_groups['spine'].add([v.index], 1.0, 'REPLACE')

def dress_long(body, rig, G, M, kind):
    """Scholar：圆领长袍到小腿、腰带。Lady：褙子（直领对襟，长到膝下）罩长裙到脚面。"""
    parts = []; waist_z = G['L3'].z; ankle_z = (G['ankleL'].z + G['ankleR'].z) / 2; knee_z = (G['kneeL'].z + G['kneeR'].z) / 2
    up, upk = upper(body, rig, G, M, sleeve=0.9 if kind == 'Lady' else 0.88)
    parts.append(up)
    if kind == 'Scholar':
        sk, cov, prof = skirt('Robe', body, rig, G, M, M['tunic'], waist_z - 0.02, ankle_z + 0.13, gap0=0.03, gap1=0.08)
        parts += [sk] + collar(up, G, M, 'round') + belt(sk, G, M, waist_z - 0.041, 0.055)   # 腰带勒在袍子上（只打袍身，不会打到袖子）
    else:
        sk, cov, prof = skirt('Skirt', body, rig, G, M, M['pants'], waist_z - 0.02, ankle_z + 0.02, gap0=0.02, gap1=0.1)
        # 褙子下摆罩在长裙外面：每个高度都比裙子宽 2.2 cm（两层各加厚 4 mm，再留减面的余量）
        coat, _, _ = skirt('CoatHem', body, rig, G, M, M['tunic'], waist_z - 0.01, knee_z - 0.1, gap0=0.035, gap1=0.05, grow=False, outside=(prof, 0.022))
        parts += [sk, coat] + collar(up, G, M, 'straight', down=G['CT'].z - waist_z + .025, extra=coat)
    s, sk_keep = shoes(body, rig, G, M); parts.append(s)
    for o in parts:
        if o is not sk and o is not s and not o.vertex_groups: H.weights_from(o, up); torso_only(o, G)
    # 裙骨：袍子、长裙和罩在外面的褙子下摆共用一圈，两层一起摆，里层不会从外层里穿出来；顺着褙子往下的直领跟着
    hem = ankle_z + (0.13 if kind == 'Scholar' else 0.02)
    skirt_rig(kind, rig, body, G, prof, waist_z - 0.02, hem, [sk] + [o for o in parts if o.name.split('.')[0] in ('CoatHem', 'Lapel')])
    cover = upk | cov | sk_keep
    H.keep_neck(body, cover, G)
    cover_delete(body, cover)
    return parts

def dress_short(body, rig, G, M, kind):
    """Worker：交领短衣、裤子、绑腿（就是桨手的那身，换成可上色的材质）；Boy/Girl：短衣长裤，不绑腿。"""
    MM = dict(M); MM['cloth'] = M['tunic']; MM['team'] = M['accent']; MM['wrap'] = M['accent'] if kind == 'Worker' else M['pants']
    parts = H.dress(body, rig, G, MM)
    if kind != 'Worker':
        for o in list(parts):
            if o.name.startswith('LegWrap'): parts.remove(o); bpy.data.objects.remove(o)
    s, keep = shoes(body, rig, G, M); parts.append(s)
    cover_delete(body, keep)
    return parts

def dress_modern(body, rig, G, M, kind):
    """现代打扮（来采访的记者、摄影师，也混在看客里当穿便装的游客）。
    Press：短袖 T 恤、长裤、鸭舌帽（Accent）；Anchor：长袖外套（盖过胯）、长裤。"""
    waist_z = G['L3'].z; anchor = kind == 'Anchor'
    def top_rule(d, t, w, co):
        if d in ('spine', 'chest', 'upper_chest') or d.startswith('clavicle'): return True
        if d == 'hips': return co.z > waist_z - (0.16 if anchor else 0.1)
        if d.startswith('upper_arm'): return anchor or t < 0.45
        if d.startswith('forearm'): return anchor and t < 0.9
        return False
    def pants_rule(d, t, w, co):
        if d in ('hips', 'spine'): return co.z < waist_z + 0.03
        if d.startswith('thigh'): return True
        if d.startswith('shin'): return t < 0.93
        return False
    top_keep = H.region(body, rig, top_rule); pan_keep = H.region(body, rig, pants_rule)
    top = H.shell(body, top_keep, 'Top', lambda co: 0.024 if anchor else 0.017, M['tunic'], thick=0.003, smooth=40, min_gap=0.012 if anchor else 0.009, coarse=2 if anchor else 1, waist=waist_z)
    H.sleeve_weights(top, rig)
    pan = H.shell(body, pan_keep, 'Trousers', lambda co: 0.013, M['pants'], thick=0.003, smooth=24, min_gap=0.007, coarse=1, waist=waist_z)
    parts = [top, pan]                               # （试过摄影背心、西装翻领：举手时背心在肩上撕开，翻领像一圈管子，都不要了）
    s, sk = shoes(body, rig, G, M); parts.append(s)
    for o in parts:
        if not o.vertex_groups: H.weights_from(o, top); torso_only(o, G)
    cover = top_keep | pan_keep | sk
    H.keep_neck(body, cover, G)
    cover_delete(body, cover)
    return parts

def cap_brim(cap, hc, z, M):
    """鸭舌帽的帽檐：从帽子前沿往前伸 7 cm、略往下弯。"""
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(cap, bpy.context.evaluated_depsgraph_get()); rows = []
    for i in range(13):
        a = -1.15 + 2.3 * i / 12; d = Vector((math.cos(a), math.sin(a), 0)); o = Vector((hc.x, hc.y, z))
        h = bvh.ray_cast(o + d * 0.3, -d, 0.3); p0 = h[0] if h[0] is not None else o + d * 0.1
        L = 0.075 * max(0.15, math.cos(a)) ** 0.7
        rows.append([p0 - d * 0.006, p0 + d * L * 0.5 + Vector((0, 0, -0.007)), p0 + d * L + Vector((0, 0, -0.019))])
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rows]
    for i in range(len(vs) - 1):
        for j in range(2): bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    ob = mesh_obj('Brim', bm, M['accent'], sharp=0); solidify(ob, 0.005)
    return ob

# ---------- 头 ----------
def head_dress(body, rig, G, eyes, M, kind):
    parts = H.head_parts(body, rig, G, eyes, M, eye_seg=16)   # 远处的看客：眼球 16 段一圈就够圆
    for o in list(parts):
        if o.name.startswith(('Headband', 'BandTail', 'BunTie')) or (o.name.startswith('Bun') and kind in ('Lady', 'Girl', 'Boy', 'Press', 'Anchor')):
            parts.remove(o); bpy.data.objects.remove(o)
    hair = [o for o in parts if o.name.startswith('Hair')][0]
    ec = sum((sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices) for o in eyes), Vector()) / 2
    top = max((v.co for v in hair.data.vertices), key=lambda c: c.z); hc = ec + Vector((-0.06, 0, 0))
    extra = []
    if kind in ('Scholar', 'Worker'):
        # 幞头 / 头巾：头发外面再罩一层，盖住额头以上；幞头后面一个高起的巾子、两条软脚垂在脑后
        cap = hair.copy(); cap.data = hair.data.copy(); link(cap); cap.name = 'Cap'
        bm = bmesh.new(); bm.from_mesh(cap.data); bm.normal_update()
        for v in bm.verts: v.co += v.normal * 0.008
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < ec.z + 0.035 - 0.03 * max(0.0, -(f.calc_center_median() - hc).x / 0.1)], context='FACES')
        bm.to_mesh(cap.data); bm.free()
        cm = M['cap'] if kind == 'Scholar' else M['accent']
        cap.data.materials.clear(); cap.data.materials.append(cm)
        crown = top + Vector((-0.03, 0, 0.0))
        extra.append(cap)
        if kind == 'Scholar':
            # 幞头前低后高，巾子上平，两边留软脚。
            rings = []
            for z, rx, ry, dx in [(-.055,.096,.081,.022),(-.028,.102,.085,.022),
                                  (.006,.096,.081,.019),(.039,.088,.073,.012),(.045,.08,.069,.011)]:
                rings.append([crown + Vector((dx+rx*math.cos(a),ry*math.sin(a),z-.018*math.cos(a)))
                              for a in [math.tau*i/28 for i in range(28)]])
            bm = bmesh.new()
            bm_loft(bm,rings,cap0=True,cap1=True)
            extra.append(mesh_obj('CapCrown',bm,cm))
            for s in (1, -1):
                b0 = crown + Vector((-0.05, 0.02 * s, -0.01))
                extra.append(tube('CapTail', [b0, b0 + Vector((-0.04, 0.025 * s, -0.08)), b0 + Vector((-0.05, 0.035 * s, -0.2))], 0.016, 0.012, cm, sides=5, n=4, squash=(1, 0.22)))
        else:
            extra.append(sphere('CapCrown', .05, crown, cm, scale=(1.12,.98,.64), seg=16, rings=10))
            extra.append(sphere('CapKnot', 0.025, crown + Vector((-0.06, 0, -0.02)), cm, scale=(0.8, 1.3, 0.8), seg=10, rings=6))
    elif kind == 'Lady':
        # 高髻：头顶偏后一个高高的发髻，金簪横插，鬓边一朵花
        b = top + Vector((-0.02, 0, 0.035))
        extra += [sphere('HighBun', 0.05, b, M['hair'], scale=(0.95, 0.75, 1.35), seg=16, rings=12),
                  sphere('HighBun2', 0.035, b + Vector((0.0, 0, 0.06)), M['hair'], scale=(1.0, 0.8, 0.9), seg=12, rings=8),
                  cyl('Hairpin', 0.0045, 0.2, b + Vector((0.0, 0, 0.02)), M['gold'], sides=6, rot=(math.pi / 2, 0, 0.25))]
        fc = hc + Vector((0.035, 0.075, 0.075))
        for i in range(5):
            a = 2 * math.pi * i / 5; extra.append(sphere('Petal', 0.014, fc + Vector((0.004, 0.017 * math.cos(a), 0.017 * math.sin(a))), M['accent'], scale=(0.6, 1, 1), seg=8, rings=5))
        extra.append(sphere('FlowerHeart', 0.008, fc + Vector((0.01, 0, 0)), M['gold'], seg=6, rings=4))
        # 近处两档才有的小件（名字 Detail 开头，Lo/Far 去掉）：髻前一把金梳、左边一支步摇（金簪头上垂三串金珠）、右鬓一朵小花
        extra.append(sphere('DetailComb', 0.036, b + Vector((0.042, 0, -0.012)), M['gold'], scale=(0.14, 1.0, 0.5), seg=10, rings=5))
        s0 = b + Vector((0.0, 0.03, 0.035)); s1 = s0 + Vector((0.05, 0.05, 0.04))
        extra.append(tube('DetailBuyao', [s0, s1], 0.004, 0.003, M['gold'], sides=4, n=1))
        extra.append(sphere('DetailBuyaoHead', 0.012, s1, M['gold'], scale=(1, 1, 0.6), seg=6, rings=4))
        for i, dy in enumerate((-0.012, 0.0, 0.012)):
            q = s1 + Vector((0.004, dy, -0.006)); ln = 0.03 + 0.012 * (i == 1)
            extra += [cyl('DetailBuyaoChain', 0.0012, ln, q + Vector((0, 0, -ln / 2)), M['gold'], sides=3, cap=False),
                      sphere('DetailBuyaoBead', 0.0045, q + Vector((0, 0, -ln - 0.003)), M['gold'], seg=6, rings=4)]
        fc2 = hc + Vector((0.03, -0.074, 0.07))
        for i in range(5):
            a = 2 * math.pi * i / 5 + 0.3; extra.append(sphere('DetailPetal', 0.01, fc2 + Vector((0.003, 0.012 * math.cos(a), 0.012 * math.sin(a))), M['accent'], scale=(0.6, 1, 1), seg=6, rings=4))
        extra.append(sphere('DetailFlowerHeart', 0.006, fc2 + Vector((0.008, 0, 0)), M['gold'], seg=6, rings=4))
    elif kind == 'Girl':
        for s in (1, -1):
            b = top + Vector((-0.01, 0.06 * s, -0.01))
            extra += [sphere('KidBun', 0.032, b, M['hair'], seg=12, rings=8), cyl('KidRibbon', 0.022, 0.014, b + Vector((0, 0, -0.022)), M['accent'], sides=10)]
            fc = b + Vector((0.028, 0.006 * s, 0.008))   # 丫髻前面各一朵小绒花
            for i in range(5):
                a = 2 * math.pi * i / 5; extra.append(sphere('DetailPetal', 0.009, fc + Vector((0, 0.011 * math.cos(a), 0.011 * math.sin(a))), M['accent'], scale=(0.6, 1, 1), seg=6, rings=4))
            extra.append(sphere('DetailFlowerHeart', 0.005, fc + Vector((0.006, 0, 0)), M['gold'], seg=6, rings=4))
    elif kind == 'Boy':
        extra += [sphere('Tuft', 0.024, top + Vector((-0.005, 0, 0.012)), M['hair'], scale=(1, 1, 1.2), seg=10, rings=7),
                  cyl('DetailTuftTie', 0.017, 0.01, top + Vector((-0.005, 0, 0.002)), M['accent'], sides=8)]   # 顶髻根上扎一道红头绳
    elif kind == 'Press':
        # 鸭舌帽：头发外面罩一层，前沿压在眉上 5 cm，往后低到耳朵上沿；前面一片帽檐
        cap = hair.copy(); cap.data = hair.data.copy(); link(cap); cap.name = 'Cap'
        bm = bmesh.new(); bm.from_mesh(cap.data); bm.normal_update()
        for v in bm.verts: v.co += v.normal * 0.01 + Vector((0, 0, 0.004))
        def cut(c):
            r = c - hc; return ec.z + 0.05 - 0.03 * min(1.0, abs(math.atan2(r.y, r.x)) / 2.2)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < cut(f.calc_center_median())], context='FACES')
        bm.to_mesh(cap.data); bm.free()
        cap.data.materials.clear(); cap.data.materials.append(M['accent'])
        extra += [cap, cap_brim(cap, hc, ec.z + 0.054, M), sphere('CapButton', 0.009, top + Vector((-0.02, 0, 0.012)), M['accent'], seg=8, rings=5)]
    elif kind == 'Anchor':
        # 低低的发髻挽在后脑
        back = min((v.co for v in hair.data.vertices if abs(v.co.y) < 0.02 and abs(v.co.z - (ec.z - 0.02)) < 0.02), key=lambda c: c.x, default=hc + Vector((-0.1, 0, -0.02)))
        extra += [sphere('LowBun', 0.038, back + Vector((-0.024, 0, -0.005)), M['hair'], scale=(0.8, 1.0, 0.85), seg=16, rings=10)]
    return parts + extra

def belt_charms(parts, rig, M, kind):
    """腰上挂的小件（Detail 开头，只有近处两档有）：Scholar 腰带正前方一块玉佩（金环、青玉璧、红穗）；Worker 腰巾右前方一个荷包。都跟 hips 骨刚性走。"""
    src = next((o for o in parts if o.name.split('.')[0] == ('Belt' if kind == 'Scholar' else 'Sash')), None)
    if kind not in ('Scholar', 'Worker') or not src: return []
    vs = [src.matrix_world @ v.co for v in src.data.vertices]; out = []
    if kind == 'Scholar':
        f = max(vs, key=lambda c: c.x - 3 * abs(c.y)); f = Vector((f.x + 0.006, 0, min(c.z for c in vs) + 0.004))
        out += [cyl('DetailCord', 0.0015, 0.035, f + Vector((0.004, 0, -0.0175)), M['haw'], sides=4, cap=False),
                cyl('DetailRing', 0.011, 0.004, f + Vector((0.008, 0, -0.043)), M['gold'], sides=10, rot=(0, math.pi / 2, 0)),
                cyl('DetailJade', 0.024, 0.006, f + Vector((0.012, 0, -0.078)), M['jade'], sides=14, rot=(0, math.pi / 2, 0)),
                sphere('DetailBead', 0.006, f + Vector((0.014, 0, -0.108)), M['jade'], seg=6, rings=4),
                cyl('DetailTassel', 0.012, 0.07, f + Vector((0.016, 0, -0.15)), M['haw'], sides=6, r2=0.004)]
    else:
        d = Vector((math.cos(0.75), -math.sin(0.75), 0)); f = max(vs, key=lambda c: c.dot(d)); f = Vector((f.x, f.y, min(c.z for c in vs))) + d * 0.008
        out += [cyl('DetailCord', 0.0015, 0.03, f + Vector((0, 0, -0.012)), M['haw'], sides=4, cap=False),
                sphere('DetailPouch', 0.03, f + d * 0.012 + Vector((0, 0, -0.055)), M['pouch'], scale=(0.55, 1.0, 1.25), seg=8, rings=6),
                sphere('DetailPouchTie', 0.008, f + d * 0.01 + Vector((0, 0, -0.022)), M['gold'], seg=6, rings=4)]
        out[1].data.transform(Matrix.Rotation(math.atan2(d.y, d.x), 4, 'Z'))   # 荷包扁的一面转到正对 d（网格在物体原点上）
    for o in out: H.rigid(o, rig, 'hips')
    return out

# ---------- 组装 ----------
KINDS = {'Scholar': 'male', 'Worker': 'male', 'Lady': 'female', 'Boy': 'male', 'Girl': 'male', 'Press': 'male', 'Anchor': 'female'}
# 五档精度，同一副骨架：'' 会走动的人（近看）；Mid 候场时水边几排看客（实例化）；Lo 比赛时整条岸上的看客（实例化）
# 每档：（减面比例，每块至少留几个点，多少点以上才减）
def under(ob, covers, reach):
    """ob 上哪些顶点被 covers 盖住：沿法线往外 reach 以内碰到它们。"""
    from mathutils.bvhtree import BVHTree
    trees = []
    for c in covers:
        mw = c.matrix_world; trees.append(BVHTree.FromPolygons([mw @ v.co for v in c.data.vertices], [tuple(p.vertices) for p in c.data.polygons]))
    mw = ob.matrix_world; m3 = mw.to_3x3(); out = []
    for v in ob.data.vertices:
        co = mw @ v.co; n = (m3 @ v.normal).normalized()
        out.append(any(t.ray_cast(co + n * 0.0003, n, reach)[0] is not None for t in trees))
    return out

def bury_scalp(ps, grow):
    """低精度档：头发壳离头皮只有 1–5 mm，减面后会沉进头皮里（从后面看像光头只剩一圈发际线）。
    先删掉头发下面的头皮、帽子下面的头发，让外面那层就是表面；头发再往外让一点。"""
    body = ps[0]; hair = [o for o in ps if o.name.startswith('Hair')]; caps = [o for o in ps if o.name.startswith('Cap')]
    if not hair: return
    for h in hair:
        if caps: cover_delete(h, under(h, caps, 0.02), rings=1)
        me = h.data; me.update()
        for v in me.vertices: v.co += v.normal * grow
        me.update()
    cover_delete(body, under(body, hair + caps, 0.025), rings=1)

# 衣服由里到外第几层（按部件名）；领缘、腰带、绑腿这些布条另算（TRIMS），压在最外面
CLOTH_LAYER = {'Pants': 1, 'Trousers': 1, 'Skirt': 1, 'Tunic': 2, 'Upper': 2, 'Top': 2, 'Robe': 3, 'CoatHem': 3}
TRIMS = ('Collar', 'Lapel', 'Belt', 'Sash', 'LegWrap')
def bury_cloth(ps, sink, lift, rings=3):
    """低精度档：衣服一层套一层，层间只有几毫米（短衣罩裤子 8 mm、T 恤罩裤子 4 mm、长袍罩上衣下摆……）。
    减面后外层往里塌、里层往外鼓，里层就从外层里透出来（褙子上一块块红裙子、短衣下摆上一个个黑洞），
    镜头飞近、换成高一档时衣服才像是「长出来」。所以减面前：
      被外层整片盖住的里层删掉（反正看不见，省下的三角形留给看得见的面）；盖住的边上留 rings 圈，越往里往身体缩得越多（最多 sink，边上不缩）；
      领缘、腰带、绑腿顺着底下的衣服（或身体）往外让 lift。
    「盖住」：顶点沿法线往外打得到外层。衣服都加厚过（solidify），里表面的点法线朝里打不到，按离它最近的外表面点算。"""
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    base = lambda o: o.name.split('.')[0]
    cloth = [o for o in ps if base(o) in CLOTH_LAYER]
    for o in cloth:
        covers = [c for c in cloth if CLOTH_LAYER[base(c)] > CLOTH_LAYER[base(o)]]
        if not covers: continue
        me = o.data; me.update()
        out_hit = under(o, covers, 0.08)                               # 外表面
        if not any(out_hit): continue
        kd = KDTree(sum(out_hit))
        for v in me.vertices:
            if out_hit[v.index]: kd.insert(v.co, v.index)
        kd.balance()
        in_hit = [not out_hit[v.index] and kd.find(v.co)[2] < 0.0055 for v in me.vertices]   # 里表面（加厚 3–4 mm）
        hid = [a or b for a, b in zip(out_hit, in_hit)]
        bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.normal_update()
        depth, front = {},[v for v in bm.verts if hid[v.index] and any(not hid[e.other_vert(v).index] for e in v.link_edges)]
        for v in front: depth[v.index] = 0
        d = 0
        while front:                                                   # 离没盖住的地方几圈
            d += 1; nxt = []
            for v in front:
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if hid[w.index] and w.index not in depth: depth[w.index] = d; nxt.append(w)
            front = nxt
        for v in bm.verts:
            if not hid[v.index]: continue
            k = min(1.0, (depth.get(v.index, rings) + 1) / rings) * sink
            v.co += v.normal * (-k if out_hit[v.index] else k)          # 外表面法线朝外、里表面朝里：都往身体那边缩
        n0 = len(bm.faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(hid[v.index] and depth.get(v.index, rings) >= rings for v in f.verts)], context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        print(f'BURY {o.name}: under {[c.name for c in covers]}, {n0} -> {len(bm.faces)} faces')
        bm.to_mesh(me); bm.free(); me.update()
    if lift:
        trees = []                                                     # 静止姿势的顶点（和 under 一样，不经修改器）；ps[0] 是身体（绑腿下半截缠在小腿上）
        for c in cloth + [ps[0]]:
            mw = c.matrix_world; trees.append(BVHTree.FromPolygons([mw @ v.co for v in c.data.vertices], [tuple(p.vertices) for p in c.data.polygons]))
        for o in ps:
            if base(o) not in TRIMS: continue
            mw = o.matrix_world; inv = mw.inverted(); m3 = inv.to_3x3()
            for v in o.data.vertices:
                co = mw @ v.co; best = None
                for t in trees:
                    h = t.find_nearest(co)
                    if h[0] is not None and (best is None or h[3] < best[3]): best = h
                if best: v.co += m3 @ (best[1] * lift)                # 整条一起挪（两面挪得一样，厚度不变）
            o.data.update()

LODS = {'': (0.19, 760, 1500), 'Mid': (0.07, 350, 700), 'Lo': (0.016, 110, 300), 'Far': (0.008, 60, 150), 'Vfar': (0.004, 30, 80)}
LOD_GROW = {'Mid': 0.0012, 'Lo': 0.0025, 'Far': 0.004, 'Vfar': 0.006}  # 低精度档头发往外再让多少
LOD_SINK = {'Mid': 0.004, 'Lo': 0.008, 'Far': 0.014, 'Vfar': 0.02}    # 低精度档：被外层盖住的里层往身体缩多少（减面误差 Far 一厘米上下）
LOD_LIFT = {'Mid': 0.001, 'Lo': 0.003, 'Far': 0.006, 'Vfar': 0.009}    # 低精度档：领缘、腰带、绑腿往外让多少
LOD_TRIS = {'Mid': 9800, 'Lo': 2700, 'Far': 1000, 'Vfar': 400}     # 每档整个人最多多少三角形（网页按离镜头远近换：9 m 内 Mid、35 m 内 Lo、60 m 内 Far、再远 Vfar：那时一个人才 40 来个像素高）
def tuck_shoulders(ob, rig):
    """领口保留颈根。衣内锁骨外侧的皮肤收进衣料，抬臂时不从袖山穿出来。"""
    me = ob.data
    neck = rig.data.bones['neck'].head_local
    span = abs(rig.data.bones['upper_arm.L'].head_local.y - neck.y)
    colors = me.color_attributes['Color'].data
    skin = Vector(lin('#e7b79d'))
    ids = {loop.vertex_index for loop in me.loops
           if (Vector(colors[loop.index].color[:3]) - skin).length < .01}
    arms = {ob.vertex_groups['upper_arm.' + k].index for k in 'LR'}
    chest = ob.vertex_groups['upper_chest']
    for i in ids:
        v = me.vertices[i]
        p = (v.co - neck) / span
        side = abs(p.y)
        if not (.36 < side < 1.17 and -1.0 < p.z < .16): continue
        w = sstep(.36, .69, side) * (1 - sstep(-.23, .16, p.z))
        # 最外侧靠近袖口的裸臂不动，尺寸跟各副骨架的肩宽走。
        w *= 1 - sstep(.99, 1.17, side)
        # 与袖山的权重分配一致。原先锁骨下有些点近八成跟随上臂，挥手会把它们拖到衣服外。
        for group, weight in [(e.group, e.weight) for e in v.groups if e.group in arms]:
            moved = w * weight
            ob.vertex_groups[group].add([i], weight - moved, 'REPLACE')
            chest.add([i], moved, 'ADD')
        v.co -= Vector((p.x * .48, p.y * .24, .14)) * span * w
    me.update()

def dup(o):
    c = o.copy(); c.data = o.data.copy(); link(c); return c

def person(kind, M):
    """返回 (骨架, {档: 网格}, G)。"""
    lev = H.LEVEL; H.LEVEL = 1                       # 人群用多分辨率第 1 级就够（离镜头 3 m 以外）
    try:
        body, eyes, J, s = H.reference(KINDS[kind])
    finally:
        H.LEVEL = lev
    G = H.joints(body, J)
    rig = H.make_rig(kind + 'Rig', G); H.heat_weights(body, rig); H.fix_head_weights(body, G)
    LB.torso_profile(rig, H.body_pts(body))          # 躯干、头的体积（没穿衣服的身体）：摆手臂时不让它穿进身体；小孩缩小后跟着骨头长度缩
    body.data.materials.clear(); body.data.materials.append(M['skin'])
    body.data.polygons.foreach_set('material_index', [0] * len(body.data.polygons)); H.sculpt_face(body, eyes, KINDS[kind] == 'female', kind in ('Boy','Girl'))
    heads = head_dress(body, rig, G, eyes, M, kind)                  # 头发按身体网格取，先做（穿衣会删身体面）
    if kind in ('Press', 'Anchor'): parts = dress_modern(body, rig, G, M, kind)
    elif kind in ('Scholar', 'Lady'): parts = dress_long(body, rig, G, M, kind)
    else: parts = dress_short(body, rig, G, M, kind)
    parts += belt_charms(parts, rig, M, kind)
    if kind in SKIRT:                                # 玉佩垂在袍子前面：跟着袍子摆
        for o in parts:
            if o.name.startswith('Detail'): SKIRT[kind]['weigh'](o)
    for o in heads:
        if o.name != 'Hair': H.rigid(o, rig, 'head')     # 头发壳带着身体的权重，其余（帽、髻、花、眉、眼）跟头刚性走
    F.hand_setup(rig, G)
    allp = [body] + heads + parts
    print('PARTS', kind, sorted(((len(o.data.vertices), o.name) for o in allp), reverse=True)[:8])
    sets = {suf: (allp if suf == '' else [dup(o) for o in allp if not (suf in ('Lo', 'Far', 'Vfar') and o.name.startswith('Detail'))]) for suf in ('Mid', 'Lo', 'Far', 'Vfar', '')}   # 簪、梳、玉佩这些小件远处几档不要
    obs = {}
    for suf, ps in sets.items():
        ratio, floor, nmin = LODS[suf]
        if suf: bury_scalp(ps, LOD_GROW[suf]); bury_cloth(ps, LOD_SINK[suf], LOD_LIFT[suf])
        else: H.keep_face_loops(body, eyes, 1)        # 近景这一档：脸保留素材的环形布线（退到第 0 级），不按边塌缩
        for o in ps:                                 # 只减密的（身体、头发、上衣壳、鞋）；裙摆、腰带、领缘本来就疏，减了边会成锯齿；眼球不减
            n = len(o.data.vertices)
            if o.name.split('.')[0] in ('CoatHem', 'Robe', 'Skirt'):
                if not suf: continue
                # 远景只保留主色，减面后太窄的滚边会碎成三角形。
                if suf != 'Mid': o.data.polygons.foreach_set('material_index', [0] * len(o.data.polygons))
            if n > nmin and '.eye.' not in o.name: decimate(o, max(ratio, floor / n))
        ob = obs[suf] = H.finish(rig, ps, kind + suf, 1.0)
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons); cap = LOD_TRIS.get(suf)
        if cap and tris > cap * 1.05:                # 小零件（眼球、眉、领缘、绑腿……）加起来也不少：整个再减到预算
            ob.modifiers.remove(ob.modifiers['rig']); decimate(ob, cap / tris)
            md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig
        ob.data.polygons.foreach_set('use_smooth', [True] * len(ob.data.polygons))   # 女性身体素材带进来的是平直着色，衣服壳也跟着平：一律光滑（硬边另有标记）
        ob.data.update()
    if kind in ('Boy', 'Girl'): childify(rig, list(obs.values()), G, kind)
    for suf, ob in obs.items():
        # 极远处的减面可能把衣料内外层压到一起，导出前去掉重叠面。
        if suf in ('Far', 'Vfar'): ob.data.validate(clean_customdata=False)
        bake_rest(ob, M, KINDS[kind] == 'female')
        tuck_shoulders(ob, rig)
        print(f'PERSON {kind}{suf}: {len(ob.data.vertices)} verts, {sum(len(p.vertices) - 2 for p in ob.data.polygons)} tris, height {max(v.co.z for v in ob.data.vertices):.2f}')
    return rig, obs, G

# 8 岁孩子对成年男子，各段的长度比、粗细比（骨头：(长, 粗)）。在 Anny 人体模型（NAVER LABS Europe，Apache-2.0）上量的：
# 用它自带的年龄标定（8 岁、18 岁的平均身高、胖瘦、肌肉），量同一套网格上各关节之间的距离、各段的肉离骨轴多远。
# 孩子腿和胳膊比躯干短得多、头只小一成（男孩 1.31 m 对成年 1.78 m），不再是整个缩 0.7 再把头放大
CHILD = {'hips': (0.752, 0.752), 'spine': (0.752, 0.766), 'chest': (0.752, 0.766), 'upper_chest': (0.752, 0.766),
         'neck': (0.837, 0.813), 'head': (0.895, 0.874), 'clavicle': (0.702, 0.766),
         'upper_arm': (0.714, 0.736), 'forearm': (0.697, 0.705), 'hand': (0.716, 0.725),
         'thigh': (0.681, 0.726), 'shin': (0.741, 0.791), 'foot': (0.732, 0.767)}
CHILD_GIRL = 0.964   # 同岁女孩平均矮 4%（Anny 的标定：1.26 m 对 1.31 m）；8 岁男女身材比例差不多，都用男孩的比例

def _child_ratio(name):
    base = name.split('.')[0]
    if base in CHILD: return CHILD[base]
    if base == 'toe': return CHILD['foot']
    if base.startswith(('thumb', 'index', 'middle', 'ring', 'pinky', 'finger')): return CHILD['hand']
    return None

def childify(rig, obs, G, kind):
    """大人变成 8 岁孩子：每根骨头按 CHILD 沿骨头方向缩长度、横向缩粗细，子骨头的起点跟着父骨头走；
    网格按原来的蒙皮权重把各骨头的变换混起来（同一套权重，各档一样），最后整个落回地面。骨架的静止姿势一起改。"""
    reset(rig); upd()
    bones = rig.data.bones; Mr = rig.matrix_world.copy(); Mri = Mr.inverted()
    T = {}   # 骨头名 -> (原起点 h, 新起点 h2, 3×3 线性部分)
    def walk(b, parent):
        h = np.array(b.head_local)
        if parent is None: h2 = h.copy()
        else: ph, ph2, pA = T[parent.name]; h2 = ph2 + pA @ (h - ph)
        r = _child_ratio(b.name) if b.use_deform else None
        if r is None: A = T[parent.name][2] if parent is not None and b.use_deform else np.eye(3)
        else: R = np.array(b.matrix_local.to_3x3()); A = R @ np.diag([r[1], r[0], r[1]]) @ R.T   # 骨头自己的 y 轴是长度方向
        T[b.name] = (h, h2, A)
        for c in b.children: walk(c, b)
    for b in bones:
        if b.parent is None: walk(b, None)
    deform = [b.name for b in bones if b.use_deform and b.name in T]
    def blend(P, W, names):   # P: N×3 骨架坐标；W: N×K 权重（列对应 names）
        out = np.zeros_like(P); tot = W.sum(1)
        for j, n in enumerate(names):
            w = W[:, j]
            if not w.any(): continue
            h, h2, A = T[n]; out += w[:, None] * (h2 + (P - h) @ A.T)
        free = tot < 1e-6; out[~free] /= tot[~free, None]; out[free] = P[free]
        return out
    data = []
    for ob in obs:
        me = ob.data; n = len(me.vertices); M = Mri @ ob.matrix_world; Mi = M.inverted()
        names = [g.name for g in ob.vertex_groups]; col = {i: (deform.index(nm) if nm in deform else -1) for i, nm in enumerate(names)}
        W = np.zeros((n, len(deform)))
        for v in me.vertices:
            for g in v.groups:
                j = col.get(g.group, -1)
                if j >= 0: W[v.index, j] += g.weight
        keys = [kb for kb in me.shape_keys.key_blocks] if me.shape_keys else []
        sets = [(None, np.array([M @ v.co for v in me.vertices]))] + [(kb, np.array([M @ d.co for d in kb.data])) for kb in keys]
        data.append((ob, M, Mi, W, sets))
    lo = min(s[0][1][:, 2].min() for s in [d[4] for d in data])                 # 原来脚底在哪
    new = [(ob, M, Mi, W, [(kb, blend(P, W, deform)) for kb, P in sets]) for ob, M, Mi, W, sets in data]
    drop = lo - min(s[0][1][:, 2].min() for s in [d[4] for d in new])           # 腿短了：整个往下落回地面
    hip = T['hips'][1]; g = CHILD_GIRL if kind == 'Girl' else 1.0
    def place(P):   # 落地，女孩再按脚下那点整个缩一点
        P = P + np.array([0.0, 0.0, drop]); c = np.array([hip[0], hip[1], lo]); return c + (P - c) * g
    for ob, M, Mi, W, sets in new:
        for kb, P in sets:
            P = place(P); co = [Mi @ Vector(p) for p in P]
            if kb is None:
                for v, c in zip(ob.data.vertices, co): v.co = c
            else:
                for d, c in zip(kb.data, co): d.co = c
        ob.data.update()
    old = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in bones}   # 改骨架前先记下原来的起止点
    sk = g * (max(d[4][0][1][:, 2].max() for d in new) + drop - lo) / max(1e-6, max(d[4][0][1][:, 2].max() for d in data) - lo)   # 新身高 / 原身高
    c0 = np.array([hip[0], hip[1], lo])
    H.select_only([rig], rig); bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
    for b in bones:
        if b.parent is None: continue                    # root 留在原点（人站的那一点）
        h, t = old[b.name]; e = eb[b.name]
        if b.use_deform: h2, A = T[b.name][1], T[b.name][2]; e.head = Vector(place(h2[None])[0]); e.tail = Vector(place((h2 + A @ (t - h))[None])[0])
        else: e.head = Vector(c0 + (h - c0) * sk); e.tail = Vector(c0 + (t - c0) * sk)   # 道具骨头：按身高比整个缩（以前整个缩 0.7 时也是这样）
    bpy.ops.object.mode_set(mode='OBJECT')
    def near(p):   # 关节点属于哪根骨头：离哪段最近（用原来的骨架）
        best, bn = 1e9, None
        for n in deform:
            h, t = old[n]; d = t - h; u = np.clip((p - h) @ d / max(1e-9, d @ d), 0, 1); e = np.linalg.norm(h + u * d - p)
            if e < best: best, bn = e, n
        return bn
    for k, v in list(G.items()):
        if k.startswith('palm'): continue
        p = np.array(v); n = near(p); h, h2, A = T[n]; G[k] = Vector(place((h2 + A @ (p - h))[None])[0])
    F.hand_setup(rig, G)
    print(f'CHILD {kind}: {sk:.3f} of the adult height, {(max(d[4][0][1][:, 2].max() for d in data) - lo) * sk:.2f} m')

# ---------- 动作 ----------
def _lat(k): return 1.0 if k == 'L' else -1.0
def leg(rig, k, ankle, pitch=0.0, toe_flat=True):
    """腿按真人关节摆（limbs.leg：髋三个自由度、膝是铰链、踝背屈/跖屈和内外翻，都在活动范围里）：踝到 ankle、膝盖朝前；
    脚掌绕自己的横轴转 pitch（>0 脚尖翘起）；toe_flat：脚趾平贴地面（跖趾关节伸，蹬地时）。"""
    th = P(rig, f'thigh.{k}')
    LB.leg(rig, k, Vector(ankle), th.head + Vector((0.6, 0.04 * _lat(k), -0.1)), Rf=LB.foot_pitch(rig, k, pitch), Rt=LB.toe_flat(rig, k) if toe_flat else None)

def arm_down(rig, k, fwd=0.0, out=0.13, bend=0.22, curl=0.35):
    """手臂自然下垂：上臂往前摆 fwd（弧度）、略张开，肘绕自己的铰链轴屈 bend；前臂、手保持中立（掌心朝大腿）；手指半握。"""
    # 袖子有厚度，孩子的臂长更短。给肘部留出随体型变化的间隙。
    short = rig.data.bones['upper_arm.' + k].length < .23
    clearance = {'ScholarRig': .25, 'WorkerRig': .25, 'PressRig': .25, 'LadyRig': .26}
    out = max(out, .235 if short else clearance.get(rig.name, .19))
    LB.arm_swing(rig, k, Vector((math.sin(fwd), _lat(k) * out, -math.cos(fwd))), bend)
    if curl: F.finger_curl(rig, k, curl)

def hand_to(rig, k, target, pole, curl=0.45, follow=0.2):
    """手腕放到 target，肘大致朝 pole（limbs.arm：肘是铰链、肩在活动范围里、手臂不穿进身体）；手顺着前臂，手指半握。
    follow：肩胛、锁骨跟着手臂抬多少（肩肱节律）。"""
    for n in (f'clavicle.{k}', f'upper_arm.{k}', f'forearm.{k}', f'hand.{k}'): P(rig, n).matrix_basis = Matrix.Identity(4)
    upd()
    if follow: F.clavicle_follow(rig, k, target, follow)
    target = Vector(target); LB.arm(rig, k, lambda E: (target, None), pole)
    if curl: F.finger_curl(rig, k, curl)

def shift_hips(rig, off, yaw=0.0, pitch=0.0):
    hb = P(rig, 'hips'); c = hb.head.copy()
    M = Matrix.Translation(c + Vector(off)) @ Matrix.Rotation(yaw, 4, Z) @ Matrix.Rotation(pitch, 4, Y) @ Matrix.Translation(-c)
    hb.matrix = M @ hb.matrix; upd()

def spine_turn(rig, yaw=0.0, lean=0.0, side=0.0):
    for n, f in (('spine', 0.3), ('chest', 0.35), ('upper_chest', 0.35)):
        pb = P(rig, n)
        if lean: rot_about(pb, pb.head.copy(), Y, lean * f)
        if yaw: rot_about(pb, pb.head.copy(), Z, yaw * f)
        if side: rot_about(pb, pb.head.copy(), X, side * f)

def look(rig, yaw=0.0, pitch=0.0, roll=0.0):
    """头朝向：先把头扶正（抵消躯干带来的转动），再按 yaw/pitch 转；颈 40%、头 60%。"""
    for n, f in (('neck', 0.4), ('head', 0.6)):
        pb = P(rig, n)
        if yaw: rot_about(pb, pb.head.copy(), Z, yaw * f)
        if pitch: rot_about(pb, pb.head.copy(), Y, pitch * f)
        if roll: rot_about(pb, pb.head.copy(), X, roll * f)

class Body:
    """每副骨架的静止尺寸（踝高、踝的左右位置、髋高）；给了网格的话再量每个高度上身体（连衣服）前、后、两侧最远到哪。"""
    def __init__(self, rig, G, kid=False, ob=None):
        self.rig, self.G, self.kid = rig, G, kid
        self.ank = {k: P(rig, f'shin.{k}').bone.tail_local.copy() for k in 'LR'}
        self.hip_z = P(rig, 'hips').bone.head_local.z
        self.h = rig.data.bones['head'].tail_local.z
        self.prof = None
        if ob is not None:
            co = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            self.prof = co
    def _band(self, z, w=0.025):
        c = self.prof; m = np.abs(c[:, 2] - z) < w
        return c[m]
    def front(self, z):
        b = self._band(z); b = b[np.abs(b[:, 1]) < 0.07]; return float(b[:, 0].max()) if len(b) else 0.12
    def back(self, z):
        b = self._band(z); b = b[np.abs(b[:, 1]) < 0.07]; return float(b[:, 0].min()) if len(b) else -0.12
    def side(self, z, x0=-0.08, x1=0.08):
        """躯干在这个高度的半宽：从中线往外数，碰到 2 cm 以上的空当就停（垂着的手臂在静止姿势里就在胯边）。"""
        b = self._band(z); b = b[(b[:, 0] > x0) & (b[:, 0] < x1)]
        if not len(b): return 0.16
        ys = np.sort(np.abs(b[:, 1])); gap = [i for i in np.nonzero(np.diff(ys) > 0.02)[0] if ys[i] > 0.08]   # 衣服里层、腰带扣这些靠中线的点不算
        return float(ys[gap[0]] if gap else ys[-1])

def gait(B, t, step, lift, stance=0.6, bob=0.016, sink=0.025, sway=0.022, yaw=0.07, arm=0.28, bend=0.25, lean=0.03, run=False, hold=None):
    """原地走/跑一个周期（t∈[0,1)）：左脚 t=0 落地、右脚 t=0.5 落地。step 步长（两脚落地时的前后距离）。
    支撑相脚相对骨盆匀速往后，摆动相抬脚往前；骨盆在双支撑时最低、往支撑腿一侧晃、绕竖轴转；手臂与对侧腿同步摆。"""
    rig = B.rig; reset(rig); tw = 2 * math.pi * t
    # 脚跟着地 → 全脚掌承重 → 前掌蹬地。以脚跟或跖趾关节为支点反推踝的位置。
    exc = step * stance
    ahead = exc * (0.10 if run else 0.17)
    sink *= B.h / 1.7
    z = -sink - bob * math.cos(2 * tw - (1.8 if run else 0.6))
    targets = {}
    for k, ph in (('L', t % 1.0), ('R', (t + 0.5) % 1.0)):
        A = B.ank[k]
        axis = Z.cross(Vector(LB.ANAT[rig.name]['ankle.' + k][1])).normalized()
        def roll(pitch):
            pivot = B.G[('heel' if pitch > 0 else 'ball') + k]
            d = A - pivot
            return Matrix.Rotation(-pitch, 3, axis) @ d - d
        strike = 0.06 if run else 0.20
        push = -0.62 if run else -0.51
        if ph < stance:
            u = ph / stance
            x = exc * (1 - 2 * u)
            pitch = strike * (1 - sstep(0, 0.18, u)) + push * sstep(0.58 if run else 0.69, 1, u)
            shift = roll(pitch)
        else:
            u = (ph - stance) / (1 - stance)
            f = sstep(0, 1, u)
            # 摆动两端速度和支撑相相接，脚在离地后继续向后收，再越过支撑脚。
            x = exc * (2 * f - 1) - 2 * step * (1 - stance) * (u - f)
            pitch = push + (strike - push) * sstep(0.05, 0.89, u)
            shift = roll(push).lerp(roll(strike), f)
            shift.z += lift * math.sin(math.pi * u) ** 2
        ankle = Vector((A.x + x + ahead, A.y * 0.78, A.z)) + shift
        targets[k] = (ankle, pitch, ph < stance and pitch < 0)
    # 骨盆向承重腿移动，轻微侧倾。着地时降低到两段腿长能达到的高度，避免伸直腿悬空。
    wt = math.sin(tw - 0.34)
    shift_hips(rig, (0, sway * wt, z), yaw=-yaw * math.cos(tw), pitch=lean)
    hips = P(rig, 'hips')
    rot_about(hips, hips.head.copy(), X, 0.045 * wt)
    lower = 0.0
    for k, (ankle, _, _) in targets.items():
        thigh = P(rig, 'thigh.' + k)
        reach = thigh.bone.length + P(rig, 'shin.' + k).bone.length - 0.004
        d = thigh.head - ankle
        lower = max(lower, d.z - math.sqrt(max(0, reach ** 2 - d.x ** 2 - d.y ** 2)))
    if lower: shift_hips(rig, (0, 0, -lower))
    spine_turn(rig, yaw=yaw * 1.3 * math.cos(tw), side=-0.037 * wt)
    for k, (ankle, pitch, flat) in targets.items():
        leg(rig, k, ankle, pitch, toe_flat=flat)
    for k in 'LR':
        if hold and hold[0] == k: continue
        sw = -_lat(k) * arm * math.cos(tw - 0.13) - (0 if run else .09)
        # 牵手向孩子一侧侧身时，另一只手的袖口让开胯部。
        room = .30 if hold and rig.name.startswith(('Scholar', 'Worker', 'Press', 'Lady')) else .18
        if not hold and rig.name.startswith('Scholar'): room = .32  # 长袖随向前迈步的胳膊让开胸廓
        arm_down(rig, k, fwd=sw, out=room, bend=bend + (0.25 if run else 0.15) * max(0.0, sw), curl=0.48 if run else 0.21)
    if hold:   # 牵着手：身子往那边稍微侧一点、肩往下沉，手才够得着
        k, C = hold
        spine_turn(rig, side=0.08 * _lat(k))
        hand_to(rig, k, C, P(rig, f'upper_arm.{k}').head + Vector((-0.3, 0.3 * _lat(k), -0.2)), curl=0.55)
    look(rig, yaw=yaw * 0.4 * math.cos(tw), pitch=-lean * 0.8)

def stand(B, t, sway=0.012, breathe=0.004, look_yaw=0.0, look_pitch=0.0, weight=0.5):
    """站着：重心在两脚之间慢慢换（weight 0 = 全在右脚、1 = 左脚），呼吸起伏。"""
    rig = B.rig; reset(rig); w = math.sin(2 * math.pi * t)
    shift_hips(rig, (0.0, sway * w + 0.03 * (weight - 0.5), -0.008 + breathe * math.sin(4 * math.pi * t)), yaw=0.03 * w)
    for k in 'LR':
        A = B.ank[k]; leg(rig, k, Vector((A.x, A.y * 0.9, A.z)), 0.0)
    spine_turn(rig, yaw=-0.03 * w)
    look(rig, yaw=look_yaw, pitch=look_pitch)

def prop(name, rig, bone, objs):
    ob = join(objs, name); H.rigid(ob, rig, bone); return ob

LAST = {}
def grip_at(rig, k, C, axis, pole, r=0.008, curl=1.0):
    LAST[k] = (C.copy(), axis.normalized())          # 道具按这一握摆
    return F.grip(rig, k, C, axis, pole, curl=curl, r=r, follow=0.15)

# 各种人的动作（t∈[0,1) 一个周期）。手里的道具（手机、团扇、糖葫芦）做成刚性挂在手骨上的小网格
def clips_for(kind, rig, G, M, props_out, B=None):
    kid = kind in ('Boy', 'Girl'); B = B or Body(rig, G, kid); out = {}
    sc = B.h / 1.73
    # 看比赛的（水边看客实例化用，大人小孩都有）
    crowd = {'Clap': (1.0, lambda t: clap(B, t)), 'Wave': (1.2, lambda t: wave(B, t)), 'Point': (4.0, lambda t: point(B, t)), 'Flag': (1.4, lambda t: flag_wave(B, t))}
    if kid:
        out['Walk'] = (int(0.92 * FPS), lambda t: gait(B, t, 0.42, 0.06, sway=0.018, arm=0.32))
        out['Run'] = (round(0.67 * FPS), lambda t: gait(B, t, RUN_STEP, 0.13, stance=0.36, bob=0.028, sink=0.10, sway=0.012, yaw=0.12, arm=0.75, bend=1.25, lean=0.14, run=True))
        out['HoldR'] = (int(0.92 * FPS), lambda t: gait(B, t, 0.42, 0.06, sway=0.018, arm=0.32, hold=('R', Vector((0.05, -0.25, 0.82)))))
        out['Idle'] = (int(4 * FPS), lambda t: stand(B, t, look_yaw=0.3 * math.sin(2 * math.pi * t)) or [arm_down(rig, k, -.075, .10, .24, .23) for k in 'LR'])
        out['Cheer'] = (int(1.2 * FPS), lambda t: cheer(B, t))
        out['Eat'] = (int(3 * FPS), lambda t: eat(B, t))
        crowd['Clap'] = (0.8, lambda t: clap(B, t)); crowd['Wave'] = (1.0, lambda t: wave(B, t)); crowd['Flag'] = (1.1, lambda t: flag_wave(B, t))
        for n, (sec, fn) in crowd.items(): out[n] = (int(sec * FPS), fn)
        return out
    out['Walk'] = (int(1.2 * FPS), lambda t: gait(B, t, 0.55 * sc, 0.07))
    out['Idle'] = (int(6 * FPS), lambda t: idle(B, t))
    out['Cheer'] = (int(1.2 * FPS), lambda t: cheer(B, t))
    out['Eat'] = (int(3 * FPS), lambda t: eat(B, t))
    lady = kind in ('Lady', 'Anchor')
    out['HoldL'] = (int(1.2 * FPS), lambda t: gait(B, t, (0.5 if lady else 0.55) * sc, 0.06 if lady else 0.07, hold=('L', Vector((0.05, 0.33, 0.82)))))
    if kind in ('Scholar', 'Worker', 'Press', 'Anchor'): out['Photo'] = (int(4 * FPS), lambda t: photo(B, t))
    if kind in ('Lady', 'Anchor'): out['Selfie'] = (int(4 * FPS), lambda t: selfie(B, t))
    if kind in ('Scholar', 'Worker', 'Lady'): out['Serve'] = (int(3 * FPS), lambda t: serve(B, t))
    if kind == 'Lady':
        out['Pose'] = (int(4 * FPS), lambda t: fan_pose(B, t))
        out['FanSelf'] = (int(1.6 * FPS), lambda t: fan_self(B, t))
    if kind == 'Press':
        out['Shoot'] = (int(8 * FPS), lambda t: shoot(B, t))
        out['TVCam'] = (int(6 * FPS), lambda t: tvcam(B, t))
    if kind == 'Anchor': out['Report'] = (int(6 * FPS), lambda t: report(B, t))
    crowd.update({'Pump': (0.9, lambda t: pump(B, t)), 'Clasp': (6.0, lambda t: clasp(B, t)), 'Back': (6.0, lambda t: hands_back(B, t, lady)),
                  'Hips': (6.0, lambda t: hands_hips(B, t)), 'Chat': (5.0, lambda t: chat(B, t))})
    for n, (sec, fn) in crowd.items(): out[n] = (int(sec * FPS), fn)
    return out

def idle(B, t):
    w = math.sin(math.tau * t)
    stand(B, t, look_yaw=.2 * math.sin(math.tau*t + .6), look_pitch=.055+.018*w, weight=.62)
    for k in 'LR':
        s = _lat(k)
        arm_down(B.rig, k, -.085 + s*.03*w, .12, .22 + .035*s, .24)

def cheer(B, t):
    """一手举起呼应，另一手在胸前，脚跟保持着地。"""
    rig = B.rig
    w = .5 - .5 * math.cos(math.tau*t)
    stand(B, t, sway=.008, weight=.55, look_pitch=-.04)
    spine_turn(rig, yaw=.055*w, lean=.035*(1-w))
    sc = B.h / 1.73
    shoulder = sh(rig, 'R')
    target = shoulder + Vector((.24, -.11 - .025*w, .18 + .17*w)) * sc
    hand_to(rig, 'R', target, shoulder + Vector((.03,-.45,-.28)), curl=.8)
    shoulder = sh(rig, 'L')
    target = shoulder + Vector((.28, -.045, -.23 + .075*w)) * sc
    hand_to(rig, 'L', target, shoulder + Vector((-.12,.38,-.34)), curl=.45)

def photo(B, t):
    """举手机拍照：两手在脸前约 35 cm 横握手机，屏幕朝自己；身体慢慢晃、偶尔低头看。"""
    rig = B.rig; w = math.sin(2 * math.pi * t); sc = B.h / 1.73
    stand(B, t, sway=0.008, look_pitch=0.08)
    eye = rig.data.bones['head'].head_local + Vector((0.08, 0, 0.07)) * sc
    c = eye + Vector((0.36, 0.0, -0.06 + 0.015 * w)) * sc
    for k in 'LR':
        s = _lat(k); grip_at(rig, k, c + Vector((0, s * 0.07, 0)), Vector((0, 0, -s)), P(rig, f'upper_arm.{k}').head + Vector((0.0, s * 0.35, -0.3)), r=0.005)

def selfie(B, t):
    rig = B.rig; w = math.sin(2 * math.pi * t); sc = B.h / 1.73
    stand(B, t, sway=0.006, look_yaw=-0.25, look_pitch=-0.12)
    sh = P(rig, 'upper_arm.R').head.copy()
    grip_at(rig, 'R', sh + Vector((0.4, -0.22, 0.3 + 0.01 * w)) * sc, Vector((0, 0, 1)), sh + Vector((0.0, -0.5, -0.3)), r=0.005)
    arm_down(rig, 'L', 0.1, 0.14, 0.5)

def fan_pose(B, t):
    """摆姿势给人拍：右手执团扇在胸前斜着，左手垂着，身子微侧、头偏一点。"""
    rig = B.rig; w = math.sin(2 * math.pi * t); sc = B.h / 1.73
    stand(B, t, sway=0.006, weight=0.7, look_yaw=0.12 + 0.05 * w, look_pitch=0.04)
    spine_turn(rig, yaw=0.18, side=-0.05)
    sh = P(rig, 'upper_arm.R').head.copy()
    grip_at(rig, 'R', sh + Vector((0.27, 0.025, -0.22 + 0.015 * w)) * sc, Vector((0.25, 0.1, 1.0)).normalized(), sh + Vector((-0.1, -0.5, -0.35)), r=0.006)
    arm_down(rig, 'L', -.04, .12, .27)
    look(rig, roll=-0.055)

def eat(B, t):
    """吃糖葫芦：右手拿签子，隔一会儿送到嘴边咬一口。"""
    rig = B.rig; sc = B.h / 1.73; u = 0.5 - 0.5 * math.cos(2 * math.pi * t); u = u ** 2.5
    stand(B, t, sway=0.006, look_pitch=0.15 * (1 - u))
    sh = P(rig, 'upper_arm.R').head.copy(); mouth = rig.data.bones['head'].head_local + Vector((0.12, 0, -0.02)) * sc
    lo = sh + Vector((0.28, 0.05, -0.28)) * sc; hi = mouth + Vector((0.07, -0.06, -0.12)) * sc
    grip_at(rig, 'R', lo.lerp(hi, u), Vector((0.2, 0.4, 1.0)).normalized(), sh + Vector((-0.1, -0.4, -0.35)), r=0.004)
    arm_down(rig, 'L', 0.05, 0.12, 0.3)

def serve(B, t):
    """摊主：两手往柜台上递东西、收回来，人往前倾一点。"""
    rig = B.rig; sc = B.h / 1.73; u = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    reset(rig); shift_hips(rig, (0.0, 0.0, -0.01), pitch=0.12 * u)
    for k in 'LR':
        A = B.ank[k]; leg(rig, k, Vector((A.x, A.y * 0.9, A.z)), 0.0)
    spine_turn(rig, lean=0.15 * u)
    for k in 'LR':
        sh = P(rig, f'upper_arm.{k}').head.copy(); s = _lat(k)
        C = sh + Vector((0.27 + 0.2 * u, -s * 0.05, -0.35 + 0.05 * u)) * sc
        hand_to(rig, k, C, sh + Vector((-0.2, s * 0.4, -0.3)), curl=0.5)
    look(rig, pitch=0.25 * u + 0.05)

# ---------- 看比赛的各种样子 ----------
def sh(rig, k): return P(rig, f'upper_arm.{k}').head.copy()
def on_bone(rig, bone, p_rest):
    """静止姿势里的点 p_rest 跟着骨头 bone 走到现在的位置。"""
    pb = P(rig, bone); return pb.matrix @ pb.bone.matrix_local.inverted() @ Vector(p_rest)
def dir_on_bone(rig, bone, d_rest):
    pb = P(rig, bone); return ((pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()) @ Vector(d_rest)).normalized()
def sstep(a, b, x):
    u = min(1.0, max(0.0, (x - a) / (b - a))); return u * u * (3 - 2 * u)
def window(t, a, b, c, d):
    """t 在 a→b 渐起、b→c 保持、c→d 渐落。"""
    return sstep(a, b, t) * (1 - sstep(c, d, t))

def open_hand(rig, k, P_palm, fwd, palm, pole, curl=0.15):
    """张开的手：掌心（皮肤）中点放到 P_palm，手指朝 fwd，掌心朝 palm；肘朝 pole（两节 IK）。"""
    Hd = F.HANDS[rig.name][k]; hb = P(rig, f'hand.{k}')
    for n in (f'clavicle.{k}', f'upper_arm.{k}', f'forearm.{k}', f'hand.{k}'): P(rig, n).matrix_basis = Matrix.Identity(4)
    upd()
    fwd = Vector(fwd).normalized(); pn = Vector(palm); pn = (pn - fwd * pn.dot(fwd)).normalized()
    h0 = Hd['h'].normalized(); n0 = (Hd['n'] - h0 * Hd['n'].dot(h0)).normalized()
    F0 = Matrix((h0, n0, h0.cross(n0))).transposed(); F1 = Matrix((fwd, pn, fwd.cross(pn))).transposed(); Rw = F1 @ F0.transposed()
    c_rest = Hd['W'] + h0 * (0.5 * Hd['L']) + n0 * 0.013
    Wt = Vector(P_palm) - Rw @ (c_rest - Hd['W'])
    F.clavicle_follow(rig, k, Wt, 0.15)
    Rh = Rw @ hb.bone.matrix_local.to_3x3()
    LB.arm(rig, k, lambda E: (Wt, Rh), pole)            # 旋前旋后、腕屈伸和尺桡偏都在活动范围里；够不到这个朝向时截到范围边上
    if curl: F.finger_curl(rig, k, curl)

def straighten(rig, k, fingers=('index',)):
    for f in fingers:
        for i in (1, 2, 3): P(rig, f'{f}.0{i}.{k}').matrix_basis = Matrix.Identity(4)
    upd()

def clap(B, t, n=2):
    """鼓掌：两手在胸前拍，一个周期拍 n 下（合得快、分得慢）。"""
    rig = B.rig; sc = B.h / 1.73
    stand(B, t, sway=0.006, look_pitch=0.02)
    u = 0.5 - 0.5 * math.cos(2 * math.pi * n * t); u = u ** 0.7
    gap = 0.15 * u * sc
    c = (sh(rig, 'L') + sh(rig, 'R')) / 2 + Vector((0.326, 0.0, -0.188 + 0.03 * u)) * sc
    for k in 'LR':
        s = _lat(k)
        open_hand(rig, k, c + Vector((0, s * (gap / 2 + 0.003), 0)), Vector((0.75, -s * 0.15, 0.6)), Vector((0, -s, 0)), sh(rig, k) + Vector((-0.15, s * 0.5, -0.35)), curl=0.1)   # 指尖朝前上 40°：腕伸 30° 左右、前臂中立

def wave(B, t, k='R'):
    """一只手举过肩、手心朝船左右挥。"""
    rig = B.rig; sc = B.h / 1.73; s = _lat(k); w = math.sin(2 * math.pi * t)
    stand(B, t, sway=0.008, weight=0.42 if k == 'R' else 0.58, look_pitch=-0.06)
    S = sh(rig, k)
    Pp = S + Vector((0.24, s * (0.12 + 0.08 * w), 0.32)) * sc
    open_hand(rig, k, Pp, Vector((0.12, s * 0.27 * w, 1.0)), Vector((1.0, -s * 0.15, -0.1)), S + Vector((0.05, s * 0.6, -0.15)), curl=0.08)
    arm_down(rig, 'L' if k == 'R' else 'R', 0.05, 0.12, 0.3)

def point(B, t):
    """指着船给旁边的人看：抬手指一会儿（手跟着船慢慢移），放下，再回头跟旁边的人说两句。"""
    rig = B.rig; sc = B.h / 1.73
    u = window(t, 0.0, 0.12, 0.62, 0.76); talk = window(t, 0.66, 0.74, 0.9, 0.98)
    stand(B, t, sway=0.008, weight=0.4, look_yaw=0.5 * talk, look_pitch=-0.03)
    spine_turn(rig, yaw=-0.07 * u + 0.1 * talk)
    S = sh(rig, 'R'); L = (P(rig, 'upper_arm.R').bone.length + P(rig, 'forearm.R').bone.length) * 0.95
    d = Vector((0.93, -0.14 + 0.13 * sstep(0.12, 0.62, t), -0.08)).normalized()
    up_t = S + d * L; dn_t = S + Vector((0.09, -0.33, -1.0)).normalized() * L * 0.97
    hand_to(rig, 'R', dn_t.lerp(up_t, u) + Vector((0.08, 0, 0)) * math.sin(math.pi * u), S + Vector((-0.2, -0.5, -0.3)), curl=0.35 + 0.65 * u)
    if u > 0.35: straighten(rig, 'R')
    arm_down(rig, 'L', 0.06, 0.12, 0.3)

def pump(B, t):
    """握拳往上一冲一冲（喊“加油”）。"""
    rig = B.rig; sc = B.h / 1.73
    u = sstep(0.0, 0.3, t) * (1 - sstep(0.36, 1.0, t))      # 冲上去约 0.27 秒
    stand(B, t, sway=0.006, weight=0.4 + 0.18 * u)
    spine_turn(rig, lean=0.055 * (1 - u), yaw=0.09 * u)
    S = sh(rig, 'R')
    lo = S + Vector((0.2, -0.1, -0.08)) * sc; hi = S + Vector((0.21, -0.12, 0.34)) * sc
    hand_to(rig, 'R', lo.lerp(hi, u), S + Vector((0.0, -0.6, -0.3)), curl=1.0)
    arm_down(rig, 'L', 0.12, 0.13, 0.7, 0.9)
    look(rig, pitch=-0.12 * u)

def clasp(B, t):
    """两手在小腹前交握，站着看，重心慢慢换、头左右看。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, look_yaw=0.28 * math.sin(2 * math.pi * t + 1.0), look_pitch=0.04, weight=0.5 + 0.25 * w)
    long_sleeves = rig.name.startswith('Lady')
    z = (sh(rig, 'L').z + sh(rig, 'R').z) / 2 - (.36 if long_sleeves else .395) * sc
    x = B.front(z) + (.153 if long_sleeves else .15)
    for k in 'LR':
        s = _lat(k); dx = 0.022 if k == 'R' else 0.0
        open_hand(rig, k, Vector((x + dx, s * 0.025 * sc, z + (0.01 if k == 'R' else 0.0))), Vector((0.15, -s * 0.85, -0.5)), Vector((-1.0, -s * 0.15, 0.0)),
                  sh(rig, k) + Vector((.045 if long_sleeves else -.025, s * .65, -.29)), curl=0.45)

def hands_back(B, t, lady=False):
    """背着手看（老人家常这样）。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, look_yaw=0.3 * math.sin(2 * math.pi * t + 0.4), look_pitch=0.02, weight=0.5 - 0.22 * w)
    # 宽背与窄肩需要不同的握手高度，以免抬肘超过肩关节后伸的范围。
    z = (sh(rig, 'L').z + sh(rig, 'R').z) / 2 - (0.52 if lady else 0.37) * sc
    x = B.back(z) - (0.08 if lady else 0.10)
    for k in 'LR':
        s = _lat(k)
        hand_to(rig, k, Vector((x - (0.015 if k == 'R' else 0.0), s * 0.045 * sc, z + (0.02 if k == 'R' else 0.0))), sh(rig, k) + Vector((-0.35, s * 0.65, -0.15)), curl=0.55)

def hands_hips(B, t):
    """叉着腰看。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, look_yaw=0.22 * math.sin(2 * math.pi * t + 2.0), look_pitch=0.0, weight=0.5 + 0.28 * w)
    z = B.G['L3'].z - 0.03; sd = max(B.side(z), B.side(z - 0.08)) + 0.041
    for k in 'LR':
        s = _lat(k)
        open_hand(rig, k, Vector((0.045, s * sd, z)), Vector((0.68, -s * 0.08, -0.74)), Vector((0, -s, 0)), sh(rig, k) + Vector((-0.25, s * 0.7, -0.1)), curl=0.12)

def chat(B, t):
    """和旁边的人说话：身子、头转过去，右手摊开比划，偶尔点头。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t); w2 = math.sin(4 * math.pi * t + 0.5)
    stand(B, t, weight=0.62, sway=0.006)
    spine_turn(rig, yaw=0.16)
    look(rig, yaw=0.36 + 0.055 * w2, pitch=0.05 + 0.05 * math.sin(6 * math.pi * t))
    S = sh(rig, 'R'); g = 0.5 + 0.5 * w
    Pp = S + Vector((0.292 + 0.06 * g, 0.01 + 0.05 * w2, -0.36 + 0.08 * g)) * sc
    open_hand(rig, 'R', Pp, Vector((0.8, 0.35, 0.1 + 0.2 * g)), Vector((0.1, 0.6, 0.8)), S + Vector((-0.15, -0.45, -0.35)), curl=0.3)   # 掌心朝上偏里（前臂旋后约 60°），不用旋后到底
    arm_down(rig, 'L', 0.05, 0.12, 0.35)

def fan_self(B, t):
    """扇扇子：右手执团扇在胸前，手腕来回转。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * 2 * t)
    stand(B, t, sway=0.006, weight=0.6, look_yaw=0.2 * math.sin(2 * math.pi * t), look_pitch=0.03)
    S = sh(rig, 'R'); a = Vector((0.2, 0.15, 1.0)).normalized()
    p0 = Vector((-0.35, 0.9, 0.0)); palm = Matrix.Rotation(0.55 * w, 3, a) @ p0
    F.grip(rig, 'R', S + Vector((0.365, 0.045, -0.145)) * sc, a, S + Vector((-0.1, -0.5, -0.35)), curl=1.0, follow=0.15, r=0.006, palm=palm)   # 扇面在下巴前下方，不挡脸
    arm_down(rig, 'L', 0.12, 0.12, 0.6)

def flag_wave(B, t):
    """举着小旗左右摇。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, sway=0.008, look_pitch=-0.05)
    S = sh(rig, 'R')
    grip_at(rig, 'R', S + Vector((0.32, -0.1 + 0.07 * w, 0.24)) * sc, Vector((0.1, -0.5 * w, 1.0)).normalized(), S + Vector((0.0, -0.6, -0.3)), r=0.007)   # 手在脸前上方、前臂斜着，旗杆竖起来左右摇（前臂旋转 + 腕尺桡偏）
    arm_down(rig, 'L', 0.06, 0.12, 0.3)

# ---------- 记者、摄影师 ----------
CAM = dict(w=0.145, h=0.105, d=0.078, lr=0.043, ll=0.25, hr=0.054, hl=0.09)   # 单反机身宽高厚、长焦镜头半径长度、遮光罩
def eye_pt(rig, B, side=-1):
    sc = B.h / 1.73
    return on_bone(rig, 'head', rig.data.bones['head'].head_local + Vector((0.10, 0.034 * side, 0.041)) * sc)

def shoot(B, t):
    """摄影师：单反接长焦，右眼贴着取景器、跟着船拍；每一轮放下来到胸前低头看一眼屏幕再举起来。"""
    rig = B.rig; sc = B.h / 1.73
    chk = window(t, 0.68, 0.76, 0.88, 0.96)
    stand(B, t, sway=0.004, weight=0.42)
    spine_turn(rig, lean=0.06)
    look(rig, pitch=0.5 * chk + 0.02 * math.sin(2 * math.pi * 3 * t) * (1 - chk))
    E = eye_pt(rig, B); hf = dir_on_bone(rig, 'head', X); hf = Vector((hf.x, hf.y, hf.z * 0.3)).normalized()
    up = Vector((0, 0, 1)); left = up.cross(hf).normalized(); up = hf.cross(left)
    BC1 = E + hf * (0.047 + CAM['d'] / 2) - up * 0.04
    chest = (sh(rig, 'L') + sh(rig, 'R')) / 2
    BC2 = chest + hf * 0.37 * sc - up * 0.12 * sc + left * 0.02
    f2 = (hf - up * 0.9).normalized()
    fwd = hf.lerp(f2, chk).normalized()
    # 从右眼移向胸口时，先向前送出相机，再把手肘收回来。
    BC = BC1.lerp(BC2, chk) + (hf * 0.046 - left * 0.023) * math.sin(math.pi * chk)
    up = (up - fwd * up.dot(fwd)).normalized(); left = up.cross(fwd).normalized()
    LAST['cam'] = (BC.copy(), fwd.copy(), up.copy())
    gR = BC - left * (CAM['w'] / 2 + 0.012) + fwd * 0.012
    F.grip(rig, 'R', gR, up, sh(rig, 'R') + Vector((-0.05, -0.46, -0.6)), curl=1.0, follow=0.1, r=0.017, diag=1.0)   # 右肘往下收（抬到肩高袖口会撕开）
    gL = BC + fwd * (CAM['d'] / 2 + 0.12) - up * 0.005
    F.grip(rig, 'L', gL, fwd, sh(rig, 'L') + Vector((0.1, 0.22, -0.5)), curl=0.6, follow=0.15, r=CAM['lr'], palm=up)

TV = dict(L=0.42, W=0.13, H=0.2, lr=0.05, ll=0.2)
def tvcam(B, t):
    """电视摄像：肩扛摄像机（压在右肩上），右手穿过镜头侧边的握把，左手扶着镜头前面的对焦环，右眼贴取景器。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, sway=0.004, weight=0.55 + 0.1 * w)
    spine_turn(rig, yaw=0.04 * w)
    look(rig, roll=-0.06, pitch=0.02)
    E = eye_pt(rig, B)
    fwd = dir_on_bone(rig, 'upper_chest', X); fwd = Vector((fwd.x, fwd.y, 0)).normalized()
    up = Vector((0, 0, 1)); left = up.cross(fwd).normalized()
    S = sh(rig, 'R')
    C = S + fwd * 0.04 + left * (-0.01) + up * (0.075 * sc + TV['H'] / 2)
    LAST['tv'] = (C.copy(), fwd.copy(), up.copy(), E.copy())
    lens = C + fwd * (TV['L'] / 2 + TV['ll'] * 0.45) - up * 0.025
    F.grip(rig, 'R', lens - left * (TV['lr'] + 0.022) - up * 0.005, (up + fwd * 0.3).normalized(), S + Vector((0.0, -0.3, -0.6)), curl=0.9, follow=0.08, r=0.018, palm=left)
    F.grip(rig, 'L', lens + fwd * (TV['ll'] * 0.42), fwd, sh(rig, 'L') + Vector((0.0, 0.3, -0.45)), curl=0.7, follow=0.2, r=TV['lr'] + 0.008, palm=(up - left * 0.6).normalized())

def report(B, t):
    """出镜记者：右手拿话筒在嘴前下方，说话时头轻轻点；左手不时抬起来摊开比划。"""
    rig = B.rig; sc = B.h / 1.73; w = math.sin(2 * math.pi * t)
    stand(B, t, sway=0.006, weight=0.5 + 0.15 * w, look_pitch=0.02 + 0.035 * math.sin(2 * math.pi * 5 * t))
    mouth = on_bone(rig, 'head', rig.data.bones['head'].head_local + Vector((0.11, 0, -0.005)) * sc)
    C = mouth + Vector((0.14, -0.035, -0.19)) * sc + Vector((0, 0, 0.01)) * math.sin(2 * math.pi * 2 * t)
    a = (mouth - C).normalized()
    grip_at(rig, 'R', C, a, sh(rig, 'R') + Vector((-0.1, -0.35, -0.35)), r=0.017)
    g = window(t, 0.15, 0.25, 0.45, 0.58) + 0.6 * window(t, 0.7, 0.78, 0.85, 0.95)
    S = sh(rig, 'L'); dn = S + Vector((0.06, 0.08, -0.62)) * sc; upp = S + Vector((0.3, 0.14, -0.32)) * sc
    open_hand(rig, 'L', dn.lerp(upp, g), Vector((0.1, 0.0, -1.0)).lerp(Vector((0.85, 0.25, 0.25)), g), Vector((0.0, -1.0, 0.0)).lerp(Vector((0.0, -0.2, 1.0)), g),
              S + Vector((-0.2, 0.45, -0.35)), curl=0.3 - 0.1 * g)

PROP_FOR = {'Photo': 'Phone', 'Selfie': 'Phone', 'Pose': 'Fan', 'FanSelf': 'Fan', 'Eat': 'Haw', 'Flag': 'Flag', 'Shoot': 'Dslr', 'TVCam': 'TvCam', 'Report': 'Mic'}
def frame_mat(c, fwd, up):
    """以 c 为原点、x 朝 fwd、z 朝 up 的坐标架。"""
    fwd = Vector(fwd).normalized(); up = (Vector(up) - fwd * Vector(up).dot(fwd)).normalized(); left = up.cross(fwd)
    M = Matrix((fwd, left, up)).transposed().to_4x4(); M.translation = c; return M
def part(ob, Mf, loc=(0, 0, 0), rot=None):
    """把在原点建好的零件放到坐标架 Mf 里的 loc 处（rot：零件先绕自身转，Euler）。"""
    L = Matrix.Translation(Vector(loc)) @ (Matrix.Identity(4) if rot is None else rot.to_matrix().to_4x4())
    ob.matrix_world = Mf @ L; return ob
def make_props(kind, rig, B, M):
    """手里的道具：手机、团扇、糖葫芦、小旗，记者的单反（接长焦）、肩扛摄像机、话筒。按那个动作里的一握在世界里摆好，
    再用挂的那根骨头“摆好的姿势 → 静止姿势”的变换搬回静止姿势，整块刚性挂上去。网页按片段显示/隐藏。"""
    out = {}
    def place(objs, name, bone='hand.R'):
        hb = P(rig, bone)
        ob = join(objs, name); upd()
        ob.data.transform(ob.matrix_world); ob.matrix_world = Matrix.Identity(4)
        ob.data.transform(hb.bone.matrix_local @ hb.matrix.inverted())
        H.rigid(ob, rig, bone); bake_rest(ob, M); ob.parent = rig
        md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig; out[name] = ob
    def up_ref(a, ref=X):
        f = (ref - a * ref.dot(a)).normalized(); return f, a.cross(f)
    kid = kind in ('Boy', 'Girl')
    E = lambda x, y, z: __import__('mathutils').Euler((x, y, z))
    alongX = E(0, math.pi / 2, 0)                          # 圆柱（沿 z 建的）转成沿坐标架的 x
    if not kid:
        reset(rig); photo(B, 0.0); upd(); C, a = LAST['R']
        ph = box('Phone', (0.008, 0.155, 0.075), C + Vector((0, 0.07, 0)), M['phone']); place([ph], 'PropPhone')
    if kind == 'Lady':
        reset(rig); fan_pose(B, 0.0); upd(); C, a = LAST['R']
        f, sd = up_ref(a)
        q = a.to_track_quat('Z', 'X').to_euler()
        hd = cyl('FanHandle', 0.006, 0.17, C + a * 0.03, M['stick'], sides=6, rot=q)
        disc = cyl('FanFace', 0.115, 0.005, C + a * 0.2, M['fan'], sides=28, rot=f.to_track_quat('Z', 'Y').to_euler())
        rim = cyl('FanRim', 0.119, 0.004, C + a * 0.2, M['stick'], sides=28, rot=f.to_track_quat('Z', 'Y').to_euler())
        place([hd, disc, rim], 'PropFan')
    reset(rig); eat(B, 0.0); upd(); C, a = LAST['R']
    st = [cyl('HawStick', 0.0035, 0.34, C + a * 0.09, M['stick'], sides=5, rot=a.to_track_quat('Z', 'X').to_euler())]
    for i in range(5): st.append(sphere('Haw', 0.017 * (1.0 - 0.06 * i), C + a * (0.09 + 0.034 * i), M['haw'], seg=10, rings=6))
    place(st, 'PropHaw')
    # 小旗：竹竿 0.5 m（手握在离底 8 cm 处），顶上挂一面 0.28×0.19 的旗（Accent，网页按人上色），往外侧飘
    reset(rig); flag_wave(B, 0.0); upd(); C, a = LAST['R']
    side = (Vector((0, -1, 0)) - a * a.dot(Vector((0, -1, 0)))).normalized()
    stick = cyl('FlagStick', 0.0045, 0.5, C + a * 0.17, M['stick'], sides=5, rot=a.to_track_quat('Z', 'X').to_euler())
    bm = bmesh.new(); top = C + a * 0.4; pts = []
    for i in range(5):
        u = i / 4; wv = 0.012 * math.sin(math.pi * 1.6 * u)
        n = side.cross(a).normalized()
        pts.append((top + side * (0.28 * u) + n * wv, top - a * 0.19 + side * (0.28 * u) + n * wv))
    vs = [(bm.verts.new(p), bm.verts.new(q)) for p, q in pts]
    for i in range(4): bm.faces.new((vs[i][0], vs[i + 1][0], vs[i + 1][1], vs[i][1]))
    cloth = mesh_obj('FlagCloth', bm, M['accent'], sharp=0); solidify(cloth, 0.002)
    place([stick, cloth], 'PropFlag')
    if kind == 'Press':
        # 单反：机身、五棱镜顶、右手握把、长焦（浅灰）、黑遮光罩、前镜片
        reset(rig); shoot(B, 0.0); upd(); BC, fwd, up = LAST['cam']; Mf = frame_mat(BC, fwd, up); c = CAM
        ps = [part(box('CamBody', (c['d'], c['w'], c['h']), (0, 0, 0), M['cam'], bevel=0.008), Mf),
              part(box('CamPrism', (0.05, 0.06, 0.035), (0, 0, 0), M['cam'], bevel=0.006), Mf, (-0.005, 0, c['h'] / 2 + 0.015)),
              part(box('CamGrip', (0.045, 0.03, c['h'] * 0.92), (0, 0, 0), M['cam'], bevel=0.01), Mf, (0.012, -c['w'] / 2 - 0.006, -0.004)),
              part(cyl('LensMount', c['lr'] * 0.9, 0.03, (0, 0, 0), M['cam'], sides=20), Mf, (c['d'] / 2 + 0.015, 0, -0.005), alongX),
              part(cyl('Lens', c['lr'], c['ll'], (0, 0, 0), M['lens'], sides=24), Mf, (c['d'] / 2 + 0.03 + c['ll'] / 2, 0, -0.005), alongX),
              part(cyl('LensRing', c['lr'] + 0.003, 0.05, (0, 0, 0), M['cam'], sides=24), Mf, (c['d'] / 2 + 0.03 + c['ll'] * 0.45, 0, -0.005), alongX),
              part(cyl('LensHood', c['hr'], c['hl'], (0, 0, 0), M['cam'], sides=24, r2=c['hr'] + 0.006, cap=False), Mf, (c['d'] / 2 + 0.03 + c['ll'] + c['hl'] / 2, 0, -0.005), alongX),
              part(cyl('LensGlass', c['lr'] * 0.96, 0.004, (0, 0, 0), M['glass'], sides=24), Mf, (c['d'] / 2 + 0.03 + c['ll'] + 0.004, 0, -0.005), alongX)]
        for o in ps:
            if o.name.startswith('LensHood'): solidify(o, 0.003)
        place(ps, 'PropDslr')
        # 肩扛摄像机：机身、镜头、方遮光罩、取景器（伸到右眼前）、提手、机头话筒、电池
        reset(rig); tvcam(B, 0.0); upd(); C, fwd, up, Eye = LAST['tv']; Mf = frame_mat(C, fwd, up); T = TV
        loc = Mf.inverted() @ Eye                                  # 右眼在摄像机坐标架里的位置
        ps = [part(box('TvBody', (T['L'], T['W'], T['H']), (0, 0, 0), M['tv'], bevel=0.015), Mf),
              part(box('TvPad', (0.16, 0.1, 0.03), (0, 0, 0), M['cam'], bevel=0.01), Mf, (-0.02, 0, -T['H'] / 2 - 0.012)),
              part(cyl('TvLens', T['lr'], T['ll'], (0, 0, 0), M['cam'], sides=20), Mf, (T['L'] / 2 + T['ll'] / 2, 0, -0.025), alongX),
              part(box('TvGripBox', (0.1, 0.035, 0.06), (0, 0, 0), M['cam'], bevel=0.01), Mf, (T['L'] / 2 + T['ll'] * 0.45, -T['lr'] - 0.012, -0.02)),
              part(box('TvHood', (0.07, 0.13, 0.11), (0, 0, 0), M['cam'], bevel=0.006), Mf, (T['L'] / 2 + T['ll'] + 0.03, 0, -0.025)),
              part(cyl('TvGlass', T['lr'] * 0.95, 0.004, (0, 0, 0), M['glass'], sides=20), Mf, (T['L'] / 2 + T['ll'] + 0.004, 0, -0.025), alongX),
              part(box('TvHandle', (0.24, 0.03, 0.025), (0, 0, 0), M['cam'], bevel=0.008), Mf, (0.04, 0, T['H'] / 2 + 0.06)),
              part(box('TvPost', (0.025, 0.025, 0.06), (0, 0, 0), M['cam']), Mf, (0.15, 0, T['H'] / 2 + 0.03)),
              part(box('TvPost', (0.025, 0.025, 0.06), (0, 0, 0), M['cam']), Mf, (-0.07, 0, T['H'] / 2 + 0.03)),
              part(cyl('TvMic', 0.011, 0.2, (0, 0, 0), M['cam'], sides=8), Mf, (T['L'] / 2 + 0.02, 0.03, T['H'] / 2 + 0.03), alongX),
              part(box('TvBattery', (0.05, 0.1, 0.13), (0, 0, 0), M['cam'], bevel=0.008), Mf, (-T['L'] / 2 - 0.025, 0, -0.01)),
              part(box('TvViewfinder', (0.13, 0.045, 0.06), (0, 0, 0), M['cam'], bevel=0.012), Mf, (loc.x + 0.09, loc.y, loc.z)),
              part(box('TvVfArm', (0.03, abs(loc.y) - T['W'] / 2 + 0.01, 0.02), (0, 0, 0), M['cam']), Mf, (loc.x + 0.13, (loc.y + T['W'] / 2) / 2, loc.z))]
        place(ps, 'PropTvCam', bone='upper_chest')
    if kind == 'Anchor':
        reset(rig); report(B, 0.0); upd(); C, a = LAST['R']
        q = a.to_track_quat('Z', 'X').to_euler()
        ps = [cyl('MicHandle', 0.016, 0.2, C + a * 0.0, M['mic'], sides=12, r2=0.019, rot=q),
              sphere('MicHead', 0.029, C + a * 0.125, M['michead'], seg=14, rings=10),
              box('MicFlag', (0.055, 0.055, 0.05), C + a * 0.07, M['accent'], rot=q)]
        place(ps, 'PropMic')
    reset(rig)
    return out

def static_pose(rig, objs, name, fn, ratio=0.55):
    """把 fn() 摆出的姿势烘成静态网格（看客实例化用），连同手里的道具；按材质拆成 Tunic/Pants/Accent/Rest 挂在空物体 name 下。"""
    reset(rig); fn(); upd()
    dg = bpy.context.evaluated_depsgraph_get(); parts = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        st = bpy.data.objects.new(name + 'Mesh', me); link(st); st.matrix_world = o.matrix_world.copy(); parts.append(st)
    st = join(parts, name + 'Mesh') if len(parts) > 1 else parts[0]
    for g in list(st.vertex_groups): st.vertex_groups.remove(g)
    decimate(st, ratio)
    root = empty(name)
    H.select_only([st], st); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
    for o in list(bpy.context.selected_objects):
        used = sorted({p.material_index for p in o.data.polygons}); m = o.data.materials[used[0]]
        for p in o.data.polygons: p.material_index = 0
        o.data.materials.clear(); o.data.materials.append(m)
        o.name = name + {'HDTunic': 'Tunic', 'HDPants': 'Pants', 'HDAccent': 'Accent'}.get(m.name, 'Rest'); o.parent = root; o.matrix_parent_inverse = Matrix.Identity(4)
    reset(rig)
    return root

# ---------- 小吃摊 ----------
# 每个摊子在原点建、正面朝 -Y（朝水面），地面 z=0；网页放到远岸步道上（地面高 0.9）。
# 摊子里的空物体：Vendor 摊主站的位置（面朝 -Y）、Steam/Smoke 冒热气/烟的地方（网页放粒子）
def stall_mats():
    S = dict(
        wood=tex_mat('HDWood', 'dark_wooden_planks', tile=1.2, rough=0.75), board=tex_mat('HDBoard', 'brown_planks_05', tile=1.0, tint='#c8a27a', rough=0.7, fac=True),
        cloth=tex_mat('HDCloth', 'rough_linen', tile=0.6, tint='#efe6d2', rough=0.9, fac=True), straw=tex_mat('HDStraw', 'rough_linen', tile=0.25, tint='#c9a253', gain=1.1, rough=0.95, fac=True),
        bamboo=mat('HDBamboo', '#b99a5e', 0.6), clay=mat('HDClay', '#9c5a3a', 0.85), pot=mat('HDIron', '#2a2826', 0.45, 0.6), bowl=mat('HDBowl', '#e9e4d8', 0.25),
        lantern=mat('HDLantern', '#ff5a2a', 0.5, emit='#ff7a3a', strength=4.0), glow=mat('HDCoal', '#ff4a10', 0.6, emit='#ff5a14', strength=6.0),
        ink=mat('HDInk', '#1a1512', 0.6), red=mat('HDRed', '#9e1c18', 0.55), gold=mat('HDGold', '#d8a64a', 0.35, 0.7),
        haw=mat('HDHaw', '#b3121a', 0.18), bun=mat('HDBun', '#f3ecdd', 0.7), bing=mat('HDBing', '#c98a3e', 0.65), meat=mat('HDMeat', '#6e3b22', 0.55),
        peach=mat('HDPeach', '#f0a08a', 0.6), pear=mat('HDPear', '#d6c35a', 0.55), orange=mat('HDOrange', '#f08a1e', 0.5), plum=mat('HDPlum', '#5c2a4a', 0.4),
        melon=mat('HDMelon', '#2e5a26', 0.4), melonin=mat('HDMelonIn', '#e8384a', 0.5), sugar=mat('HDSugar', '#e8a83a', 0.15), wonton=mat('HDWonton', '#efe2c4', 0.5),
        tea=mat('HDTea', '#6a8a7a', 0.3), stool=mat('HDStool', '#7a4a2a', 0.7))
    for name, c in (('Awn0', '#a8342a'), ('Awn1', '#2f5f7a'), ('Awn2', '#c9a24a'), ('Awn3', '#4a6a3a'), ('Awn4', '#7a3a5a'), ('Awn5', '#e3d9c4')):
        S[name] = tex_mat('HD' + name, 'rough_linen', tile=0.7, tint=c, rough=0.85, ds=True, fac=True)   # 同一张布纹 × 颜色系数：只导出一份图
    return S

def _grp(name, objs, extra=()):
    """按材质合并成一块网格挂在空物体 name 下（世界坐标 UV 先算好）。"""
    for o in objs: world_uv(o)
    ob = join([o for o in objs if o], name + 'Mesh'); root = empty(name)
    ob.parent = root
    for e in extra: e.parent = root
    return root

def frame(S, w, d, awn, sign, out, extras, sign_v=True):
    """木架、斜布篷（前檐垂一圈布幔）、柜台、竖招幌、两盏灯笼。"""
    hF, hB = 2.25, 2.6
    for sx in (-1, 1):
        out.append(cyl('Post', 0.05, hF, (sx * w / 2, -d / 2, hF / 2), S['wood'], sides=8))
        out.append(cyl('Post', 0.05, hB, (sx * w / 2, d / 2, hB / 2), S['wood'], sides=8))
        out.append(box('Rail', (0.06, d, 0.06), (sx * w / 2, 0, hF + 0.1), S['wood'], rot=(math.atan2(hB - hF, d), 0, 0)))
    out.append(box('Beam', (w + 0.1, 0.07, 0.07), (0, -d / 2, hF), S['wood'])); out.append(box('Beam', (w + 0.1, 0.07, 0.07), (0, d / 2, hB), S['wood']))
    bm = bmesh.new(); y0, y1 = -d / 2 - 0.45, d / 2 + 0.1; z0, z1 = hF - 0.12, hB + 0.06; nx = 10
    rows = []
    for j in range(6):                                 # 布篷：中间微微下垂
        t = j / 5; y = y0 + (y1 - y0) * t; z = z0 + (z1 - z0) * t
        rows.append([Vector((-w / 2 - 0.25 + (w + 0.5) * i / nx, y, z - 0.05 * math.sin(math.pi * t) - 0.03 * math.sin(math.pi * i / nx))) for i in range(nx + 1)])
    bm_loft(bm, rows, closed=False, uv_scale=(2, 2)); out.append(mesh_obj('Awning', bm, S[awn], smooth=False)); solidify(out[-1], 0.01, 0)
    bm = bmesh.new(); top = []; bot = []                # 前檐布幔：一个个半圆的垂边
    for i in range(41):
        x = -w / 2 - 0.25 + (w + 0.5) * i / 40; s = abs(math.sin(math.pi * i / 5))
        top.append(Vector((x, y0 + 0.01, z0 + 0.01))); bot.append(Vector((x, y0 + 0.01, z0 - 0.12 - 0.1 * s)))
    bm_loft(bm, [top, bot], closed=False); out.append(mesh_obj('Valance', bm, S['red'] if awn != 'Awn0' else S['Awn2'], smooth=False)); solidify(out[-1], 0.006, 0)
    # Scalloped binding, pendant knots and brass post shoes
    for i, (a, b) in enumerate(zip(bot, bot[1:])):
        out.append(tube('Binding', [a, b], 0.009, 0.009, S['bamboo'], sides=5, n=1))
        if i % 5 == 0 and i:
            out.append(sphere('Knot', 0.027, a - Z * 0.02, S['gold'], seg=8, rings=5))
            out.append(cyl('Fringe', 0.028, 0.12, a - Z * 0.095, S['red'], sides=8, r2=0.012))
    for side in (-1, 1):
        for y in (-d / 2, d / 2):
            for z, r, h, mat_key in ((0.09, .058, .18, 'pot'), (.18, .062, .023, 'gold'), (1.94, .055, .065, 'bamboo')):
                out.append(cyl('PostCollar', r, h, (side*w/2, y, z), S[mat_key], sides=10))
    for z in (.08, .78):
        out.append(box('CounterEdging', (w-.24, .022, .032), (0, -d/2+.054, z), S['bamboo'], bevel=.004))
    out.append(box('Counter', (w - 0.2, 0.55, 0.06), (0, -d / 2 + 0.33, 0.86), S['board']))
    out.append(box('CounterFront', (w - 0.24, 0.02, 0.8), (0, -d / 2 + 0.07, 0.42), S[awn]))
    for sx in (-1, 1): out.append(box('CounterLeg', (0.06, 0.5, 0.83), (sx * (w / 2 - 0.16), -d / 2 + 0.33, 0.415), S['wood']))
    out.append(box('Back', (w - 0.3, 0.45, 0.04), (0, d / 2 - 0.3, 0.75), S['board']))
    for sx in (-1, 1): out.append(box('BackLeg', (0.05, 0.4, 0.73), (sx * (w / 2 - 0.25), d / 2 - 0.3, 0.365), S['wood']))
    for sx in (-1, 1):                                  # 灯笼
        p = Vector((sx * (w / 2 + 0.1), y0 + 0.08, z0 - 0.42))
        out.append(cyl('Cord', 0.006, 0.2, p + Vector((0, 0, 0.32)), S['ink'], sides=4))
        out.append(sphere('Lantern', 0.15, p, S['lantern'], scale=(1, 1, 1.2), seg=12, rings=8))
        out.append(cyl('LanternCap', 0.08, 0.04, p + Vector((0, 0, 0.18)), S['gold'], sides=10)); out.append(cyl('LanternBot', 0.07, 0.04, p + Vector((0, 0, -0.18)), S['gold'], sides=10))
        out.append(cyl('Tassel', 0.02, 0.2, p + Vector((0, 0, -0.3)), S['red'], sides=5))
    px, py = -w / 2 - 0.3, -d / 2 - 0.55                # 招幌：篷外的竖杆往外挑出一条长布，写字
    out.append(cyl('SignPole', 0.035, 3.5, (px, py, 1.75), S['wood'], sides=6))
    out.append(cyl('SignArm', 0.025, 0.75, (px - 0.33, py, 3.4), S['wood'], sides=6, rot=(0, math.pi / 2, 0)))
    n = len(sign); hb = 0.34 * n + 0.3; sx_ = px - 0.38
    out.append(box('SignCloth', (0.46, 0.012, hb), (sx_, py, 3.35 - hb / 2), S['cloth']))
    out.append(box('SignEdge', (0.5, 0.014, 0.05), (sx_, py, 3.35 - hb), S['red'])); out.append(box('SignEdge', (0.5, 0.014, 0.04), (sx_, py, 3.35), S['red']))
    import env as E
    t = E.text_mesh(sign, (sx_, py - 0.015, 3.35 - hb / 2), 0.31, S['ink'], vertical=True, depth=0.004)
    if t: out.append(t)
    t = E.text_mesh(sign, (0, y0 - 0.03, z0 - 0.04), 0.16, S['gold'], vertical=False, depth=0.004)   # 布幔上横着再写一遍
    if t: t.location.z -= 0.02; out.append(t)
    v = empty('Vendor', (0, d / 2 - 0.75, 0)); extras.append(v)

def haw_stick(S, p, a, out, n=5, r=0.017):
    out.append(cyl('Stick', 0.003, 0.3, p + a * 0.15, S['bamboo'], sides=4, rot=a.to_track_quat('Z', 'X').to_euler()))
    for i in range(n): out.append(sphere('Haw', r * (1 - 0.05 * i), p + a * (0.12 + 0.032 * i), S['haw'], seg=8, rings=5))

def stall_haw(S):
    out, ex = [], []; w, d = 2.6, 1.8; frame(S, w, d, 'Awn0', '冰糖葫芦', out, ex)
    c = Vector((0.75, -d / 2 + 0.3, 0.89))           # 草把子：插满糖葫芦
    out.append(cyl('StrawPole', 0.025, 0.7, c + Vector((0, 0, 0.35)), S['wood'], sides=6))
    out.append(cyl('Straw', 0.13, 0.55, c + Vector((0, 0, 0.95)), S['straw'], sides=14, r2=0.1))
    for k in range(34):
        z = 0.72 + 0.46 * ((k * 0.618) % 1.0); a = 2 * math.pi * k * 0.382
        ax = Vector((math.cos(a), math.sin(a), 0.9 + 0.5 * ((k * 0.37) % 1.0))).normalized()
        haw_stick(S, c + Vector((math.cos(a) * 0.1, math.sin(a) * 0.1, z)), ax, out, n=4 + k % 2)
    for i in range(9): haw_stick(S, Vector((-0.6 + 0.09 * i, -d / 2 + 0.25, 0.9)), Vector((0.05, -1, 0.02)).normalized() * -1, out)
    out.append(cyl('SyrupPot', 0.16, 0.14, (-0.6, d / 2 - 0.3, 0.84), S['pot'], sides=14)); out.append(cyl('Syrup', 0.15, 0.005, (-0.6, d / 2 - 0.3, 0.91), S['sugar'], sides=14))
    out.append(cyl('Brazier', 0.18, 0.2, (-0.6, d / 2 - 0.3, 0.68), S['clay'], sides=12))
    return _grp('StallHaw', out, ex)

def steamer(S, p, n, r, out):
    for i in range(n): out.append(cyl('Steamer', r, 0.085, p + Vector((0, 0, 0.0425 + 0.09 * i)), S['bamboo'], sides=18))
    lid = sphere('Lid', r * 1.02, p + Vector((0, 0, 0.09 * n)), S['bamboo'], scale=(1, 1, 0.32), seg=18, rings=6); out.append(lid)

def stall_bun(S):
    out, ex = [], []; w, d = 3.0, 2.0; frame(S, w, d, 'Awn5', '灌汤包子', out, ex)
    out.append(box('Stove', (0.9, 0.6, 0.78), (-0.75, -d / 2 + 0.95, 0.39), S['clay']))
    out.append(box('StoveMouth', (0.3, 0.02, 0.2), (-0.75, -d / 2 + 0.64, 0.3), S['glow']))
    for i, (x, n) in enumerate(((-0.95, 5), (-0.55, 4))):
        steamer(S, Vector((x, -d / 2 + 0.95, 0.78)), n, 0.2, out); ex.append(empty('Steam', (x, -d / 2 + 0.95, 0.78 + 0.09 * n + 0.08)))
    for k in range(3): steamer(S, Vector((0.25 + 0.42 * k, -d / 2 + 0.33, 0.89)), 1, 0.19, out)
    for k in range(3):
        for j in range(6):
            a = 2 * math.pi * j / 6; c = Vector((0.25 + 0.42 * k + 0.1 * math.cos(a), -d / 2 + 0.33 + 0.1 * math.sin(a), 0.99))
            out.append(sphere('Bun', 0.05, c, S['bun'], scale=(1, 1, 0.75), seg=10, rings=6))
            out.append(sphere('BunTop', 0.012, c + Vector((0, 0, 0.034)), S['bun'], seg=6, rings=4))
    for j in range(10): out.append(sphere('Bun', 0.05, (0.0 + 0.11 * (j % 5), d / 2 - 0.35 + 0.1 * (j // 5), 0.8), S['bun'], scale=(1, 1, 0.7), seg=10, rings=6))
    return _grp('StallBun', out, ex)

def stall_bing(S):
    out, ex = [], []; w, d = 2.8, 2.0; frame(S, w, d, 'Awn2', '胡饼', out, ex)
    oc = Vector((-0.85, -d / 2 + 1.05, 0))              # 馕坑似的泥炉
    out.append(cyl('Oven', 0.38, 0.85, oc + Vector((0, 0, 0.425)), S['clay'], sides=18, r2=0.3))
    out.append(cyl('OvenMouth', 0.2, 0.02, oc + Vector((0, 0, 0.86)), S['glow'], sides=16)); ex.append(empty('Smoke', oc + Vector((0, 0, 0.95))))
    for k in range(4):
        for j in range(7):
            out.append(cyl('Bing', 0.11, 0.018, (0.0 + 0.26 * k, -d / 2 + 0.33, 0.9 + 0.02 * j), S['bing'], sides=16))
    for j in range(5): out.append(cyl('BingRaw', 0.1, 0.012, (0.2 + 0.22 * j, d / 2 - 0.3, 0.78), S['bun'], sides=14))
    out.append(cyl('Pin', 0.018, 0.4, (0.9, d / 2 - 0.4, 0.8), S['board'], sides=8, rot=(0, math.pi / 2, 0)))
    return _grp('StallBing', out, ex)

def stall_wonton(S):
    out, ex = [], []; w, d = 3.0, 2.0; frame(S, w, d, 'Awn1', '馄饨', out, ex)
    pc = Vector((-0.8, -d / 2 + 0.95, 0))
    out.append(cyl('Brazier', 0.3, 0.6, pc + Vector((0, 0, 0.3)), S['clay'], sides=16)); out.append(box('Fire', (0.25, 0.02, 0.15), pc + Vector((0, -0.3, 0.25)), S['glow']))
    out.append(cyl('Pot', 0.33, 0.32, pc + Vector((0, 0, 0.76)), S['pot'], sides=20)); out.append(cyl('Soup', 0.31, 0.01, pc + Vector((0, 0, 0.9)), S['tea'], sides=20))
    for j in range(8):
        a = 2 * math.pi * j / 8; out.append(sphere('Wonton', 0.03, pc + Vector((0.18 * math.cos(a), 0.18 * math.sin(a), 0.91)), S['wonton'], scale=(1, 1, 0.6), seg=8, rings=4))
    out.append(cyl('Ladle', 0.008, 0.6, pc + Vector((0.2, 0.0, 1.05)), S['wood'], sides=5, rot=(0, 0.6, 0)))
    ex.append(empty('Steam', pc + Vector((0, 0, 0.98))))
    for k in range(3):
        for j in range(5): out.append(cyl('Bowl', 0.07, 0.045, (0.2 + 0.2 * k, -d / 2 + 0.33, 0.915 + 0.047 * j), S['bowl'], sides=14, r2=0.045))
    for j in range(12): out.append(sphere('Wonton', 0.028, (0.85 + 0.06 * (j % 4), -d / 2 + 0.28 + 0.07 * (j // 4), 0.9), S['wonton'], scale=(1, 1, 0.6), seg=8, rings=4))
    for k, x in enumerate((-0.6, 0.7)):                 # 摊前的小桌子和条凳
        tc = Vector((x, -d / 2 - 1.1, 0))
        out.append(box('Table', (0.8, 0.5, 0.04), tc + Vector((0, 0, 0.62)), S['stool']))
        for sx in (-1, 1):
            for sy in (-1, 1): out.append(box('TableLeg', (0.04, 0.04, 0.6), tc + Vector((sx * 0.35, sy * 0.2, 0.3)), S['stool']))
            out.append(box('Bench', (0.7, 0.2, 0.03), tc + Vector((0, sx * 0.48, 0.4)), S['stool']))
            for bx in (-1, 1): out.append(box('BenchLeg', (0.03, 0.15, 0.39), tc + Vector((bx * 0.3, sx * 0.48, 0.195)), S['stool']))
        out.append(cyl('Bowl', 0.07, 0.045, tc + Vector((0.15, 0.05, 0.66)), S['bowl'], sides=14, r2=0.045))
    return _grp('StallWonton', out, ex)

def basket(S, p, fruit, out, r=0.2, n=14, fr=0.038, sc=(1, 1, 1)):
    out.append(cyl('Basket', r, 0.12, p + Vector((0, 0, 0.06)), S['straw'], sides=16, r2=r * 0.8))
    rr = random.Random(int(p.x * 100 + p.y * 10))
    for i in range(n):
        a = rr.uniform(0, 2 * math.pi); q = rr.uniform(0, r - fr) ** 0.8
        out.append(sphere('Fruit', fr, p + Vector((q * math.cos(a), q * math.sin(a), 0.12 + fr * 0.6 + 0.02 * (1 - q / r))), S[fruit], scale=sc, seg=10, rings=6))

def stall_fruit(S):
    out, ex = [], []; w, d = 3.2, 2.0; frame(S, w, d, 'Awn3', '时新果子', out, ex)
    for k, f in enumerate(('peach', 'pear', 'orange', 'plum', 'peach')):
        basket(S, Vector((-1.2 + 0.6 * k, -d / 2 + 0.33, 0.89)), f, out, r=0.2, n=16, fr=0.036 if f != 'plum' else 0.024)
    for k, f in enumerate(('orange', 'pear', 'plum')): basket(S, Vector((-0.8 + 0.7 * k, d / 2 - 0.3, 0.77)), f, out, r=0.22, n=18, fr=0.034)
    for k in range(4):                                  # 地上的西瓜，一个切开
        p = Vector((-1.0 + 0.32 * k, -d / 2 - 0.35, 0.13)); out.append(sphere('Melon', 0.14, p, S['melon'], scale=(1, 1, 0.9), seg=14, rings=8))
    out.append(sphere('MelonHalf', 0.14, (0.6, -d / 2 + 0.35, 0.95), S['melonin'], scale=(1, 1, 0.25), seg=14, rings=6))
    out.append(box('Scale', (0.02, 0.02, 0.5), (1.3, -d / 2 + 0.3, 1.5), S['wood']))
    return _grp('StallFruit', out, ex)

def stall_drink(S):
    out, ex = [], []; w, d = 2.8, 2.0; frame(S, w, d, 'Awn4', '香饮子', out, ex)
    for k in range(3):
        p = Vector((-0.9 + 0.55 * k, -d / 2 + 0.36, 0.89))
        out.append(sphere('Jar', 0.17, p + Vector((0, 0, 0.18)), S['clay'] if k != 1 else S['tea'], scale=(1, 1, 1.2), seg=16, rings=10))
        out.append(cyl('JarLid', 0.09, 0.04, p + Vector((0, 0, 0.4)), S['red'], sides=12))
        out.append(box('JarLabel', (0.12, 0.005, 0.16), p + Vector((0, -0.165, 0.2)), S['red']))
    for j in range(10): out.append(cyl('Cup', 0.035, 0.06, (0.55 + 0.08 * (j % 5), -d / 2 + 0.28 + 0.09 * (j // 5), 0.92), S['bowl'], sides=10, r2=0.028))
    out.append(cyl('Urn', 0.18, 0.5, (0.9, d / 2 - 0.3, 1.02), S['gold'], sides=16, r2=0.12)); out.append(cyl('UrnFire', 0.2, 0.25, (0.9, d / 2 - 0.3, 0.64), S['clay'], sides=12))
    ex.append(empty('Steam', (0.9, d / 2 - 0.3, 1.3)))
    return _grp('StallDrink', out, ex)

def stall_skewer(S):
    out, ex = [], []; w, d = 3.0, 2.0; frame(S, w, d, 'Awn0', '炙羊肉', out, ex)
    g = Vector((0.0, -d / 2 + 0.32, 0))                 # 长条炭炉代替柜台中段
    out.append(box('Grill', (1.4, 0.3, 0.12), g + Vector((0, 0, 0.94)), S['pot']))
    out.append(box('Coals', (1.3, 0.22, 0.02), g + Vector((0, 0, 1.0)), S['glow']))
    for i in range(16):
        x = -0.6 + 0.08 * i; a = Vector((0, 1, 0))
        out.append(cyl('Skewer', 0.003, 0.5, g + Vector((x, 0.05, 1.04)), S['bamboo'], sides=4, rot=(math.pi / 2, 0, 0)))
        for j in range(4): out.append(box('Meat', (0.025, 0.03, 0.025), g + Vector((x, -0.06 + 0.035 * j, 1.04)), S['meat']))
    ex.append(empty('Smoke', g + Vector((0, 0, 1.08))))
    for j in range(20): out.append(cyl('Skewer', 0.003, 0.4, (0.95 + 0.012 * (j % 10), d / 2 - 0.35 + 0.05 * (j // 10), 0.78), S['bamboo'], sides=4, rot=(math.pi / 2, 0, 0)))
    for k in range(3): out.append(sphere('Carcass', 0.09, (-1.1 + 0.25 * k, d / 2 - 0.3, 1.1), S['meat'], scale=(0.8, 0.6, 1.6), seg=10, rings=6))
    out.append(box('Hook', (0.9, 0.03, 0.03), (-0.85, d / 2 - 0.3, 1.32), S['wood']))
    return _grp('StallSkewer', out, ex)

def stall_sugar(S):
    out, ex = [], []; w, d = 2.4, 1.8; frame(S, w, d, 'Awn1', '吹糖人', out, ex)
    b = Vector((0.55, -d / 2 + 0.3, 0.89))              # 插糖人的草靶
    out.append(box('Board', (0.6, 0.12, 0.4), b + Vector((0, 0, 0.2)), S['straw']))
    for k in range(10):
        p = b + Vector((-0.25 + 0.055 * k, 0, 0.42 + 0.04 * (k % 3)))
        out.append(cyl('Stick', 0.003, 0.2, p + Vector((0, 0, 0.05)), S['bamboo'], sides=4))
        out.append(sphere('SugarBody', 0.035, p + Vector((0, 0, 0.17)), S['sugar'], scale=(0.8, 0.5, 1.2), seg=8, rings=5))
        out.append(sphere('SugarHead', 0.022, p + Vector((0, 0, 0.23)), S['sugar'], seg=8, rings=5))
    out.append(cyl('SugarPot', 0.12, 0.1, (-0.5, -d / 2 + 0.3, 0.94), S['pot'], sides=12)); out.append(cyl('SugarFire', 0.14, 0.15, (-0.5, -d / 2 + 0.3, 0.97 - 0.2), S['clay'], sides=12))
    return _grp('StallSugar', out, ex)

STALLS = (stall_haw, stall_bun, stall_bing, stall_wonton, stall_fruit, stall_drink, stall_skewer, stall_sugar)

# ---------- 导出 ----------
# ---------- 记者区的隔离绳、闪光灯（网页 audience.js 原样放进去）----------
PEN_X, PEN_Y, PEN_Z0 = tuple(x + 48.0 for x in (93.8, 96.6, 99.4, 103.8, 106.6, 109.4)), 26.75, 0.972   # 终点标竿 x=146.2 前后（赛道加长前 100.2；挪 48 米＝灯杆间距 8 米的整数倍，站位照样让开灯杆）；three 的 z = -26.75；远岸步道顶面 0.972（= market.js 的 GROUND）

def press_pen():
    """不锈钢立柱（底座、立杆、顶球）、下垂的红绳，摄像机那儿（99.4～103.8）留口。世界坐标。"""
    steel = mat('HDSteel', '#b8bcc4', 0.3, 0.85); rope = mat('HDRope', '#9a1420', 0.6)
    posts, ropes = [], []
    for x in PEN_X:
        pole = cyl('PenPole', 0.028, 0.95, (x, PEN_Y, PEN_Z0 + 0.475), steel, sides=10); pole.data.set_sharp_from_angle(angle=math.radians(50))   # 10 边的侧面也要光滑
        posts += [pole, cyl('PenBase', 0.16, 0.03, (x, PEN_Y, PEN_Z0 + 0.015), steel, sides=16, r2=0.14), sphere('PenBall', 0.04, (x, PEN_Y, PEN_Z0 + 0.96), steel, seg=10, rings=8)]
    for a, b in zip(PEN_X, PEN_X[1:]):
        if a < 148 and b > 151: continue   # 摄像机那儿留个口
        A, B = Vector((a, PEN_Y, PEN_Z0 + 0.9)), Vector((b, PEN_Y, PEN_Z0 + 0.9)); C = (A + B) / 2 - Vector((0, 0, 0.16))   # 二次贝塞尔的控制点（绳子中间实际垂 8 cm）
        path = [(1 - t) ** 2 * A + 2 * (1 - t) * t * C + t * t * B for t in (i / 16 for i in range(17))]
        bm = bmesh.new(); sweep(bm, path, [0.014] * 17, sides=6, cap0=False, cap1=False)
        ropes.append(mesh_obj('PenRope', bm, rope, sharp=0))
    return join(posts, 'PenPosts'), join(ropes, 'PenRopes')

def flashes(n=40):
    """闪光灯：n 个散点（网页每闪一下挪一个过去）＋ 64×64 的光斑图（按原来 canvas 的径向渐变算）。"""
    S = 64; st = [(0.0, (255, 255, 255), 1.0), (0.18, (255, 250, 240), 0.9), (0.45, (220, 230, 255), 0.25), (1.0, (200, 210, 255), 0.0)]
    c = (np.arange(S) + 0.5 - S / 2) / (S / 2); d = np.clip(np.hypot(*np.meshgrid(c, c)), 0, 1); pos = [q[0] for q in st]
    rgb = np.round(np.stack([np.interp(d, pos, [q[1][k] for q in st]) for k in range(3)], -1)) / 255
    a = np.round(np.interp(d, pos, [q[2] for q in st]) * 255)[..., None] / 255
    # 原来的 canvas 贴图不做 sRGB 解码（字节值直接当线性用）；glTF 颜色贴图按 sRGB 解码，所以这里先编码一次，网页里拿到同样的值
    enc = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    im = bpy.data.images.new('FlashDot', S, S, alpha=True); im.colorspace_settings.name = 'sRGB'
    im.pixels.foreach_set(np.concatenate([enc, a], -1).astype(np.float32).ravel()); im.pack()
    m = bpy.data.materials.new('FlashDot'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = im
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    me = bpy.data.meshes.new('Flashes'); me.from_pydata([(i * 0.05, 0.0, -1000.0) for i in range(n)], [], []); me.materials.append(m)
    ob = link(bpy.data.objects.new('Flashes', me)); ob['points'] = True   # 导出成 POINTS（build.py export(points=True)）
    return ob

def build():
    """crowd.glb：七种人（五档精度的网格、骨架和全部动作片段、手里道具）、八个小吃摊 Stall<…>。
    环境变量 CROWD_KINDS=Press,Anchor 只做这几种人、不做摊子（试动作用，build.py 导出成 crowd_test.glb）。"""
    import os
    bpy.context.scene.render.fps = FPS
    M = mats(); S = stall_mats()
    only = [k for k in os.environ.get('CROWD_KINDS', '').split(',') if k]
    for k in (only or KINDS):
        rig, obs, G = person(k, M); kid = k in ('Boy', 'Girl'); B = Body(rig, G, kid, obs[''])
        props = make_props(k, rig, B, M)
        cl = clips_for(k, rig, G, M, None, B)
        for name, (n, fn) in cl.items(): F.clip(rig, f'{k}.{name}', n, fn)
        if k in SKIRT:
            if os.environ.get('CLOTH_SAVE'):              # 调试：存下烘布料之前的场景，单独调布料参数（不用整个重建）
                import pickle; pickle.dump({a: b for a, b in SKIRT[k].items() if a != 'weigh'}, open(f"{os.environ['CLOTH_SAVE']}.{k}.pkl", 'wb'))
                bpy.ops.wm.save_as_mainfile(filepath=f"{os.environ['CLOTH_SAVE']}.{k}.blend", copy=True)
            cloth_bake(k, rig, [f'{k}.{name}' for name in cl])
        sc = B.h / 1.73
        # 一个循环两步。按实际烘出的整数帧数算，和网页动画播放速度一致。
        steps = {'Walk': 0.42 if kid else 0.55 * sc, 'HoldR': 0.42, 'Run': RUN_STEP,
                 'HoldL': (0.5 if k in ('Lady', 'Anchor') else 0.55) * sc}
        sp = {name: 2 * step * FPS / cl[name][0] for name, step in steps.items() if name in cl}
        rig['speeds'] = ','.join(f'{a}:{b:.3f}' for a, b in sp.items())
        if 'G' in rig.keys(): del rig['G']
        for o in props.values(): o.name = f'{k}{o.name}'
        print('SPEEDS', k, rig['speeds'], flush=True)
    if not only:
        for i, fn in enumerate(STALLS):
            root = fn(S); root.location = (i * 4.0, 12.0, 0)
        press_pen(); flashes()
    for o in bpy.data.objects:                         # 只导出用到的骨架属性（速度）
        for key in [kk for kk in o.keys() if kk not in ('speeds',)]:
            if isinstance(o[key], (str, int, float)) and key not in ('tile', 'roof', 'points'): del o[key]
