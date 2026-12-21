# 人物：用骨架点 + Skin 修改器长出身体，头部单独雕，衣服按身体部位分材质；
# 建骨架、按到骨头的距离算蒙皮权重；道具（桨、鼓槌、舵桨）是同一个蒙皮网格里只跟一根骨头走的硬件。
# 动作逐帧算好再打关键帧（自己解两节手臂 IK），保证手一直握在桨上。坐标：X 向前、Y 向左、Z 向上，原点在坐面。
import bpy, bmesh, math
from mathutils import Vector, Matrix, Quaternion
from lib import *

Y_AXIS, Z_AXIS = Vector((0, 1, 0)), Vector((0, 0, 1))

def upd(): bpy.context.view_layer.update()

def clothes():
    return dict(
        cloth=mat('Linen', '#e6dccb', 0.9), skin=mat('Skin', '#c98f6a', 0.55), pants=mat('Pants', '#27324a', 0.9),
        wrap=mat('LegWrap', '#b9b2a4', 0.95), shoe=mat('Shoe', '#1a1714', 0.7), hair=mat('Hair', '#100c0a', 0.45),
        team=mat('TeamMain', '#c8321f', 0.5), eye=mat('EyeWhite', '#e8e2d6', 0.3), iris=mat('Iris', '#140d08', 0.2),
        lip=mat('Lip', '#9c5a48', 0.6), wood=mat('PaddleWood', '#b58a52', 0.5), straw=mat('Straw', '#c9a86a', 0.85),
        gold=mat('Gold', '#e2b45a', 0.32, 0.85),
    )

# ---------- 骨架 ----------
def joints(pose='seat', arms='row'):
    J = {}
    if pose == 'seat':
        J.update(pelvis=(0, 0, 0.13), spine=(-0.015, 0, 0.28), chest=(-0.02, 0, 0.43), ctop=(-0.015, 0, 0.55), neck0=(-0.008, 0, 0.6), neck1=(0.006, 0, 0.68), head0=(0.008, 0, 0.69), head1=(0.02, 0, 0.93))
        for s, k in ((1, 'L'), (-1, 'R')):
            J['hip' + k] = (0.0, 0.095 * s, 0.12); J['knee' + k] = (0.42, 0.12 * s, 0.18); J['ankle' + k] = (0.46, 0.13 * s, -0.24); J['toe' + k] = (0.6, 0.13 * s, -0.27)
    else:
        dz = 0.82
        J.update(pelvis=(0, 0, 0.13 + dz), spine=(-0.015, 0, 0.28 + dz), chest=(-0.02, 0, 0.43 + dz), ctop=(-0.015, 0, 0.55 + dz), neck0=(-0.008, 0, 0.6 + dz), neck1=(0.006, 0, 0.68 + dz), head0=(0.008, 0, 0.69 + dz), head1=(0.02, 0, 0.93 + dz))
        for s, k in ((1, 'L'), (-1, 'R')):
            J['hip' + k] = (0.0, 0.095 * s, 0.12 + dz); J['knee' + k] = (0.04, 0.11 * s, 0.5); J['ankle' + k] = (0.0, 0.12 * s, 0.08); J['toe' + k] = (0.15, 0.12 * s, 0.02)
    c = Vector(J['ctop'])
    for s, k in ((1, 'L'), (-1, 'R')):
        sh = c + Vector((0.005, 0.175 * s, 0.01))
        el = sh + Vector((0.13, 0.08 * s, -0.25)); wr = el + Vector((0.26, 0.02 * s, 0.03))
        J['clav' + k] = tuple(c + Vector((0, 0.03 * s, 0.015))); J['sh' + k] = tuple(sh); J['el' + k] = tuple(el); J['wr' + k] = tuple(wr)
        J['palm' + k] = tuple(wr + Vector((0.05, 0, 0))); J['fist' + k] = tuple(wr + Vector((0.095, 0, -0.005)))
    return {k: Vector(v) for k, v in J.items()}

BONES = [  # 名字、头、尾、父
    ('root', None, None, None),
    ('hips', 'pelvis', 'spine', 'root'), ('spine', 'spine', 'chest', 'hips'), ('chest', 'chest', 'ctop', 'spine'),
    ('neck', 'neck0', 'neck1', 'chest'), ('head', 'head0', 'head1', 'neck'),
] + [b for k in 'LR' for b in (
    (f'clavicle.{k}', f'clav{k}', f'sh{k}', 'chest'), (f'upper_arm.{k}', f'sh{k}', f'el{k}', f'clavicle.{k}'),
    (f'forearm.{k}', f'el{k}', f'wr{k}', f'upper_arm.{k}'), (f'hand.{k}', f'wr{k}', f'fist{k}', f'forearm.{k}'),
    (f'thigh.{k}', f'hip{k}', f'knee{k}', 'hips'), (f'shin.{k}', f'knee{k}', f'ankle{k}', f'thigh.{k}'), (f'foot.{k}', f'ankle{k}', f'toe{k}', f'shin.{k}'))]

def make_rig(name, J, extra):
    """extra: [(name, head, tail, parent)] 道具骨头。"""
    arm = bpy.data.armatures.new(name); ob = link(bpy.data.objects.new(name, arm))
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for n, h, t, p in BONES + extra:
        b = arm.edit_bones.new(n)
        if n == 'root': b.head, b.tail = (0, 0, 0), (0, 0, 0.12)
        else: b.head, b.tail = (J[h] if isinstance(h, str) else Vector(h)), (J[t] if isinstance(t, str) else Vector(t))
        if p: b.parent = eb[p]; b.use_connect = False
        eb[n] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob

# ---------- 身体 ----------
K_MB = 1 / 0.57  # 元球阈值 0.6、硬度 2 时，表面半径 ≈ 0.57 × 元球半径

def _q(d): return Vector((1, 0, 0)).rotation_difference(Vector(d).normalized())

def mb_mesh(name, els, res=0.01):
    """els: (类型, 中心, 表面半径, 半轴比例 (x,y,z) 或胶囊半长, 朝向四元数)。"""
    mb = bpy.data.metaballs.new(name); mb.resolution = res; mb.render_resolution = res; mb.threshold = 0.6
    ob = link(bpy.data.objects.new(name, mb))
    for typ, co, r, size, q in els:
        e = mb.elements.new(); e.type = typ; e.co = co; e.radius = r * K_MB; e.stiffness = 2.0
        if typ == 'CAPSULE': e.size_x = size
        elif typ == 'ELLIPSOID': e.size_x, e.size_y, e.size_z = size
        if q is not None: e.rotation = q
    upd()
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target='MESH'); ob = bpy.context.view_layer.objects.active; ob.name = name
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def capsule(a, b, r):
    a, b = Vector(a), Vector(b); return ('CAPSULE', (a + b) / 2, r, max(1e-4, (b - a).length / 2), _q(b - a))
def ball(c, r): return ('BALL', Vector(c), r, None, None)
def ellip(c, rx, ry, rz, d=None):
    m = max(rx, ry, rz); return ('ELLIPSOID', Vector(c), m, (rx / m, ry / m, rz / m), _q(d) if d is not None else None)

def body_mesh(J, M, sleeves=0.55):
    E = []
    pv, sp, ch, ct = J['pelvis'], J['spine'], J['chest'], J['ctop']
    E += [ellip(pv + Vector((-0.005, 0, 0.03)), 0.105, 0.155, 0.095), ellip(sp + Vector((0.0, 0, 0)), 0.098, 0.138, 0.09),
          ellip(ch + Vector((0.012, 0, 0.02)), 0.11, 0.155, 0.11), ellip(ct + Vector((-0.01, 0, -0.035)), 0.085, 0.17, 0.065),
          ellip(ct + Vector((-0.03, 0, -0.01)), 0.06, 0.1, 0.05), capsule(ct + Vector((-0.01, 0, 0)), J['head0'] + Vector((0, 0, 0.05)), 0.055)]
    for k in 'LR':
        sh, el, wr, palm, fist = J['sh' + k], J['el' + k], J['wr' + k], J['palm' + k], J['fist' + k]
        mid = el.lerp(wr, 0.45)
        E += [ball(sh, 0.057), capsule(sh, el, 0.044), ball(el, 0.037), capsule(el, mid, 0.04), capsule(mid, wr, 0.031),
              ellip(wr.lerp(fist, 0.5), 0.052, 0.033, 0.04, fist - wr)]
        hp, kn, an, to = J['hip' + k], J['knee' + k], J['ankle' + k], J['toe' + k]
        E += [ball(hp, 0.085), capsule(hp, kn, 0.072), ball(kn, 0.052), capsule(kn, kn.lerp(an, 0.45), 0.05), capsule(kn.lerp(an, 0.45), an, 0.038),
              ellip(an.lerp(to, 0.42) + Vector((0, 0, -0.015)), 0.115, 0.042, 0.036, to - an)]
    ob = mb_mesh('Body', E)
    for m in (M['cloth'], M['skin'], M['pants'], M['wrap'], M['shoe'], M['team']): ob.data.materials.append(m)
    segs = {'torso': [('pelvis', 'spine'), ('spine', 'chest'), ('chest', 'ctop')], 'neck': [('ctop', 'head0')]}
    for k in 'LR':
        segs['ua' + k] = [('sh' + k, 'el' + k)]; segs['fa' + k] = [('el' + k, 'wr' + k)]; segs['hand' + k] = [('wr' + k, 'fist' + k)]
        segs['th' + k] = [('hip' + k, 'knee' + k)]; segs['sh_' + k] = [('knee' + k, 'ankle' + k)]; segs['ft' + k] = [('ankle' + k, 'toe' + k)]
    def near(p):
        best = (9, None, 0)
        for part, ss in segs.items():
            for a, b in ss:
                A, B = J[a], J[b]; ab = B - A; t = max(0, min(1, (p - A).dot(ab) / ab.length_squared)); d = (A + ab * t - p).length
                if d < best[0]: best = (d, part, t)
        return best
    for poly in ob.data.polygons:
        p = Vector(poly.center); _, part, t = near(p); mi = 0
        if part == 'neck': mi = 1 if p.z > ct.z + 0.015 else 0
        elif part.startswith('hand'): mi = 1
        elif part.startswith('fa'): mi = 0 if t < sleeves else 5 if t < sleeves + 0.07 else 1
        elif part.startswith('th'): mi = 0 if t < 0.2 else 2
        elif part.startswith('sh_'): mi = 2 if t < 0.3 else 3
        elif part.startswith('ft'): mi = 4
        poly.material_index = mi
    smooth_materials(ob, 5)
    return ob

def smooth_materials(ob, passes=4):
    """按相邻面多数票平滑材质分区，去掉锯齿边。"""
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table()
    for _ in range(passes):
        new = []
        for f in bm.faces:
            cnt = {}
            for e in f.edges:
                for g in e.link_faces:
                    if g is not f: cnt[g.material_index] = cnt.get(g.material_index, 0) + 1
            best = max(cnt.items(), key=lambda kv: kv[1]) if cnt else (f.material_index, 0)
            new.append(best[0] if best[1] > len(f.edges) / 2 else f.material_index)
        for f, m in zip(bm.faces, new): f.material_index = m
    bm.to_mesh(ob.data); bm.free()

def surface_hits(ob, origins_dirs):
    """从内部往外打射线，返回 (命中点, 法线) 列表。"""
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    out = []
    for o, d in origins_dirs:
        hit = bvh.ray_cast(Vector(o), Vector(d).normalized(), 1.0)
        out.append((hit[0], hit[1]) if hit[0] is not None else (Vector(o) + Vector(d).normalized() * 0.1, Vector(d).normalized()))
    return out

def ribbon(name, hits, width, mats, lift=0.004, thick=0.004, closed=False, across=None):
    """沿表面点做一条带子：宽度方向 = 法线×切线（或给定 across）。"""
    n = len(hits); bm = bmesh.new(); rings = []
    for i, (p, nn) in enumerate(hits):
        a = hits[(i - 1) % n if closed else max(i - 1, 0)][0]; b = hits[(i + 1) % n if closed else min(i + 1, n - 1)][0]
        t = (b - a).normalized(); w = Vector(across) if across else nn.cross(t)
        w = (w - nn * w.dot(nn)).normalized()
        q = p + nn * lift; rings.append([q - w * width / 2, q + w * width / 2])
    if closed: rings.append(rings[0])
    bm_loft(bm, rings, closed=False)
    ob = mesh_obj(name, bm, mats, sharp=0); solidify(ob, thick, 0)
    return ob

def ring_hits(ob, center, z, rx=1.0, ry=1.0, n=40):
    return surface_hits(ob, [((center.x, center.y, z), (math.cos(a) * rx, math.sin(a) * ry, 0)) for a in [2 * math.pi * k / n for k in range(n)]])

def clothes_on(body, J, M):
    """腰带、交领、袖口：贴着身体表面。"""
    parts = []; sp, ct, ch = J['spine'], J['ctop'], J['chest']
    parts.append(ribbon('Sash', ring_hits(body, sp + Vector((0.0, 0, 0)), sp.z - 0.02, n=56), 0.06, M['team'], lift=0.002, closed=True, across=(0, 0, 1), thick=0.004))
    for s in (0.04, -0.035):
        b0 = Vector((sp.x - 0.1, s, sp.z - 0.03))
        parts.append(tube('SashTail', [b0, b0 + Vector((-0.04, s * 0.5, -0.1)), b0 + Vector((-0.05, s, -0.2))], 0.028, 0.022, M['team'], sides=5, n=4, squash=(1, 0.25)))
    # 交领（右衽）：后颈 → 左侧颈 → 斜下到右肋；另一襟从右侧颈到胸口
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    def lapel(pts):
        hits = []
        for p in catmull(pts, 6):
            q, nrm, _, _ = bvh.find_nearest(p); hits.append((q, nrm))
        return ribbon('Collar', hits, 0.03, M['team'], lift=0.002, thick=0.003)
    z = ct.z
    nk = ct + Vector((-0.012, 0, 0.035))   # 颈根
    ring = lambda a, r=0.075: nk + Vector((r * math.cos(a), r * math.sin(a), 0.0))
    parts.append(lapel([ring(0.8), ring(1.6), ring(2.4), ring(3.14), ring(-2.4), ring(-1.6), ring(-0.9, 0.08) + Vector((0, 0, -0.03)),
                        Vector((ct.x + 0.11, -0.02, ct.z - 0.07)), Vector((ch.x + 0.13, 0.06, ch.z - 0.02)), Vector((sp.x + 0.12, 0.12, sp.z + 0.02))]))
    parts.append(lapel([ring(1.6), ring(0.9, 0.08) + Vector((0, 0, -0.03)), Vector((ct.x + 0.11, 0.02, ct.z - 0.08)), Vector((ch.x + 0.13, -0.04, ch.z + 0.0))]))
    return parts

def head_mesh(J, M, hat=False):
    """头：单位球按函数雕出脸型；头发是同一函数外扩一层、按发际线裁掉的壳。返回物体列表。"""
    h0 = J['head0']; c = h0 + Vector((0.014, 0, 0.098))
    g = lambda dx, dy, dz, sx, sy, sz: math.exp(-((dx / sx) ** 2 + (dy / sy) ** 2 + (dz / sz) ** 2))
    def F(x, y, z, grow=0.0):
        sx, sy, sz = 0.096 + grow, 0.077 + grow, 0.112 + grow
        if z < 0: sy *= 1 - 0.17 * (-z) ** 1.8; sx *= 1 - 0.1 * (-z) ** 2 * (1 if x < 0 else 0.3)
        if x < 0 and z > -0.3: sx *= 1.07
        X, Y, Z = x * sx, y * sy, z * sz
        if grow == 0:
            X += 0.017 * g(x - 1, y, z + 0.16, 0.2, 0.13, 0.24) * (x > 0.5)                       # 鼻梁、鼻头
            X += 0.003 * g(x - 1, y, z + 0.34, 0.3, 0.22, 0.07)                                     # 人中
            X += 0.006 * (g(x - 0.92, y - 0.36, z - 0.27, 0.22, 0.24, 0.1) + g(x - 0.92, y + 0.36, z - 0.27, 0.22, 0.24, 0.1))  # 眉骨
            X -= 0.012 * (g(x - 0.9, y - 0.36, z - 0.1, 0.2, 0.15, 0.11) + g(x - 0.9, y + 0.36, z - 0.1, 0.2, 0.15, 0.11))     # 眼窝
            Y += 0.006 * math.copysign(1, y) * g(x - 0.62, abs(y) - 0.72, z + 0.05, 0.25, 0.2, 0.2)   # 颧骨
            X += 0.008 * g(x - 0.95, y, z + 0.84, 0.25, 0.32, 0.14)                                   # 下巴
            X += 0.002 * g(x - 0.98, y, z + 0.5, 0.2, 0.35, 0.06)                                     # 上唇
        return c + Vector((X, Y, Z))
    def sphere_bm(seg=64, rings=44):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0); return bm
    bm = sphere_bm()
    for v in bm.verts: v.co = F(*v.co)
    parts = [mesh_obj('Head', bm, M['skin'], sharp=0)]
    # 头发：发际线（前额高、太阳穴收、耳上、后脑低到后颈）
    def hairline(phi):
        phi = abs(phi)
        if phi < 0.6: return 0.5 - 0.28 * phi / 0.6
        if phi < 1.7: return 0.22 - 0.1 * (phi - 0.6) / 1.1
        return 0.12 - 0.8 * ((phi - 1.7) / (math.pi - 1.7)) ** 1.3
    bm = sphere_bm(); unit = {v: v.co.copy() for v in bm.verts}
    for v in bm.verts: v.co = F(*v.co, grow=0.006)
    kill = [f for f in bm.faces if any(unit[v].z < hairline(math.atan2(unit[v].y, unit[v].x)) for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    parts.append(mesh_obj('Hair', bm, M['hair'], sharp=0))
    # 发髻 + 包髻的布
    parts.append(sphere('Bun', 0.042, c + Vector((-0.03, 0, 0.118)), M['hair'], scale=(1, 1, 0.85), seg=16, rings=10))
    parts.append(cyl('BunTie', 0.032, 0.022, c + Vector((-0.03, 0, 0.142)), M['team'], sides=14))
    # 眼睛：嵌进眼窝，上眼睑盖住上半
    for s in (1, -1):
        e = c + Vector((0.071, 0.03 * s, 0.011))
        parts.append(sphere('EyeW', 0.0118, e, M['eye'], seg=14, rings=10))
        parts.append(sphere('Iris', 0.0062, e + Vector((0.0085, 0, 0.0)), M['iris'], scale=(0.5, 1, 1), seg=12, rings=8))
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.0128)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < 0.003 or f.calc_center_median().x < -0.004], context='FACES')
        lid = mesh_obj('Lid', bm, M['skin'], sharp=0); lid.location = e; solidify(lid, 0.0015)
        parts.append(lid)
        parts.append(tube('Lash', [e + Vector((0.006, -0.01 * s, 0.003)), e + Vector((0.0115, 0.0, 0.0045)), e + Vector((0.006, 0.0105 * s, 0.003))], 0.0016, 0.0016, M['hair'], sides=4, n=3))
        parts.append(tube('Brow', [e + Vector((0.006, -0.015 * s, 0.02)), e + Vector((0.01, 0.002 * s, 0.025)), e + Vector((0.004, 0.019 * s, 0.021))], 0.0045, 0.0028, M['hair'], sides=5, n=3, squash=(0.5, 1)))
        ear = sphere('Ear', 1, c + Vector((-0.006, 0.076 * s, -0.01)), M['skin'], scale=(0.02, 0.008, 0.031), seg=12, rings=8)
        ear.rotation_euler = (0, -0.15, 0.25 * s); parts.append(ear)
    parts.append(sphere('Mouth', 1, c + Vector((0.093, 0, -0.054)), M['lip'], scale=(0.004, 0.019, 0.0035), seg=12, rings=6))
    # 头巾（队色）：贴着头发绕一圈，脑后两条飘带
    probe = [o for o in parts if o.name.startswith('Hair')][0]
    band = ring_hits(probe, c, c.z + 0.05, n=44)
    parts.append(ribbon('Headband', band, 0.024, M['team'], lift=0.002, thick=0.004, closed=True, across=(0, 0, 1)))
    for s in (1, -1):
        b0 = c + Vector((-0.098, 0.01 * s, 0.045))
        parts.append(tube('BandTail', [b0, b0 + Vector((-0.05, 0.02 * s, -0.05)), b0 + Vector((-0.08, 0.035 * s, -0.14))], 0.013, 0.008, M['team'], sides=5, n=4, squash=(1, 0.3)))
    if hat:
        bm = bmesh.new(); prof = [(0.0, 0.2), (0.08, 0.17), (0.2, 0.09), (0.3, 0.035), (0.31, 0.02)]
        rings = [[c + Vector((r * math.cos(a), r * math.sin(a), 0.075 + z)) for a in [2 * math.pi * k / 32 for k in range(32)]] for r, z in prof]
        bm_loft(bm, rings, closed=True); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        hat_ob = mesh_obj('Hat', bm, M['straw'], sharp=0); solidify(hat_ob, 0.008); parts.append(hat_ob)
        parts.append(tube('HatStrap', [c + Vector((0.0, 0.08, 0.05)), c + Vector((0.04, 0.06, -0.09)), c + Vector((0.07, 0.0, -0.12)), c + Vector((0.04, -0.06, -0.09)), c + Vector((0.0, -0.08, 0.05))], 0.003, 0.003, M['shoe'], sides=4, n=4))
    return parts

# ---------- 权重 ----------
def weights(ob, rig, rigid=None, exclude=()):
    """rigid: 骨头名 → 整个物体只跟这根骨头。否则按到各骨段的距离（四次方反比，取最近三根）。"""
    bones = [b for b in rig.data.bones if b.name not in ('root',) and b.name not in exclude and not b.name.startswith(('paddle', 'stick', 'oar', 'grip'))]
    vg = {b.name: ob.vertex_groups.new(name=b.name) for b in rig.data.bones}
    if rigid:
        for name, w in (rigid if isinstance(rigid, list) else [(rigid, 1.0)]):
            vg[name].add(list(range(len(ob.data.vertices))), w, 'REPLACE')
        return
    segs = [(b.name, b.head_local, b.tail_local) for b in bones]
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co; ds = []
        for n, A, B in segs:
            ab = B - A; t = max(0, min(1, (p - A).dot(ab) / ab.length_squared)); ds.append(((A + ab * t - p).length, n))
        ds.sort(); top = ds[:3]; w = [1 / (d + 0.012) ** 4 for d, _ in top]; s = sum(w)
        for (d, n), wi in zip(top, w):
            if wi / s > 0.02: vg[n].add([v.index], wi / s, 'REPLACE')

def finish(rig, parts, name):
    ob = join(parts, name)
    ob.parent = rig; md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig
    return ob

# ---------- 摆姿势 ----------
def P(rig, n): return rig.pose.bones[n]
def reset(rig):
    for pb in rig.pose.bones: pb.matrix_basis = Matrix.Identity(4)
    upd()
def rot_about(pb, pivot, axis, ang):
    pb.matrix = Matrix.Translation(pivot) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-pivot) @ pb.matrix; upd()
def aim(pb, target):
    cur = pb.matrix.copy(); h = cur.translation.copy(); y = (cur.to_3x3() @ Y_AXIS).normalized()
    q = y.rotation_difference((target - h).normalized())
    M = (q.to_matrix() @ cur.to_3x3()).to_4x4(); M.translation = h; pb.matrix = M; upd()
def set_delta(pb, D): pb.matrix = D @ pb.bone.matrix_local; upd()
def reach(rig, k, target, pole):
    """两节手臂 IK：让拳心落在 target，肘往 pole 那边弯。"""
    ua, fa = P(rig, f'upper_arm.{k}'), P(rig, f'forearm.{k}')
    S = ua.head.copy(); a = ua.bone.length; b = fa.bone.length + 0.05
    d = target - S; L = min(d.length, a + b - 1e-3); d.normalize()
    x = (a * a - b * b + L * L) / (2 * L); hgt = math.sqrt(max(0, a * a - x * x))
    pp = pole - S; pp = (pp - d * pp.dot(d)).normalized()
    E = S + d * x + pp * hgt
    aim(ua, E); aim(fa, E + (S + d * L - E).normalized() * fa.bone.length)
def spine(rig, lean, twist=0.0, side=0.0, head_keep=0.65):
    for n, f in (('spine', 0.55), ('chest', 0.45)):
        pb = P(rig, n); rot_about(pb, pb.head.copy(), Y_AXIS, -lean * f)        # lean<0 前俯
    pb = P(rig, 'chest'); rot_about(pb, pb.head.copy(), (pb.tail - pb.head).normalized(), twist)   # twist>0 右肩向前
    if side: pb = P(rig, 'spine'); rot_about(pb, pb.head.copy(), Vector((1, 0, 0)), -side)   # side<0 往右舷(-Y)倾
    pb = P(rig, 'head'); rot_about(pb, pb.head.copy(), Y_AXIS, lean * head_keep)

def key_all(rig, f):
    for pb in rig.pose.bones:
        pb.keyframe_insert('location', frame=f); pb.keyframe_insert('rotation_quaternion', frame=f)

def clip(rig, name, frames, posefn):
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    ad = rig.animation_data_create(); ad.action = None
    for f in range(frames + 1):
        reset(rig); posefn(f / frames); key_all(rig, f)
    act = ad.action; act.name = name; act.use_fake_user = True
    tr = ad.nla_tracks.new(); tr.name = name; tr.strips.new(name, 0, act); ad.action = None
    reset(rig)
    return act

def smooth(a, b, t): t = max(0.0, min(1.0, t)); t = t * t * (3 - 2 * t); return a + (b - a) * t
def keys(s, pts):
    """分段平滑插值：pts=[(s, value), ...]，s 递增，首尾相同可循环。"""
    for (s0, v0), (s1, v1) in zip(pts, pts[1:]):
        if s0 <= s <= s1: return smooth(v0, v1, (s - s0) / max(1e-6, s1 - s0))
    return pts[-1][1]
