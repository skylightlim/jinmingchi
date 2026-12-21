# 写实人物：身体用 Blender Studio「Human Base Meshes」的写实男性（CC0，雕刻好的解剖结构），
# 骨架的关节点按真实骨骼定：
#   躯干、脊柱、骨盆、肩胛/锁骨、髋 —— 把素材里的骨骼模型等比缩放（×0.948）塞进身体后量出来
#     （股骨头球心 = 髋关节，肱骨头球心 = 肩关节，椎体中心串成脊柱）；
#   膝、踝 —— 高度用骨骼量（股骨髁与胫骨平台之间 = 膝，距骨 = 踝），前后左右按身体腿的横截面定（素材的骨骼小腿和脚没对齐身体）；
#   肘、腕 —— 骨骼的上臂/前臂长度，沿身体手臂的横截面中心线量；
#   手指 —— 每根手指在身体网格上切片求中心线，再按骨骼里各节指骨的长度比例从指尖往回定指间关节；
#   脚 —— 身体脚底的长轴（外八），脚跟、脚尖在长轴两端，跖趾关节在足长 70% 处。
# 关节怎么转（肘膝是铰链、前臂旋前旋后、腕两个自由度、各关节活动范围）见 limbs.py。
# 权重用 Blender 的骨热（bone heat）自动算；坐着的人先把腿摆成坐姿、修正平滑后「应用为静止姿势」，
# 这样网页里只需要小幅度地动上身和手臂，髋部不会因为线性蒙皮塌下去。
# 坐标：X 向前、Y 向左、Z 向上。站姿原点在两脚之间的地面，坐姿原点在坐面（两坐骨下方）。
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from lib import *
from lib import _loops
import anatomy as A

LEVEL = 2          # 身体用多分辨率的第几级（2 级约 17 万面，脸和手的细节都在）
FINGERS = ('index', 'middle', 'ring', 'pinky')
SKEL_FINGER = {'index': 'index', 'middle': 'middle', 'ring': 'ring', 'pinky': 'little'}

def upd(): bpy.context.view_layer.update()
def V(a): return Vector((float(a[0]), float(a[1]), float(a[2])))

def select_only(objs, active):
    for o in bpy.context.view_layer.objects:
        if o: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = active

# ---------- 素材与量骨 ----------
def reference(sex='male'):
    R = A.load_ref()
    body = R['GEO-body_male_realistic']; eyes = [R['GEO-body_male_realistic.eye.L'], R['GEO-body_male_realistic.eye.R']]
    x0 = A.pts(R['GEO-skeletion.skull'])[:, 0].mean()
    skel = [o for o in R.values() if o.name.startswith('GEO-skeletion')]
    allsk = np.vstack([A.pts(o) for o in skel]); B = A.pts(body)
    s = (B[:, 2].max() - 0.006 - 0.012) / (allsk[:, 2].max() - allsk[:, 2].min())   # 头顶头皮约 6 mm、足底软组织约 12 mm
    root = bpy.data.objects.new('SkelFit', None); bpy.context.scene.collection.objects.link(root)
    for o in skel:
        if o.parent is None:
            mw = o.matrix_world.copy(); o.parent = root; o.matrix_world = Matrix.Translation((-x0, 0, -allsk[:, 2].min())) @ mw
    bx = body.location.x
    root.scale = (s, s, s); root.location = (bx, 0, 0.012); upd()
    J = A.measure(R)                                    # 素材坐标（以骨骼中线为 x=0，身体也在这条线上）
    skel_hand = {k: v for k, v in J.items()}            # 手指比例要用骨骼本身的长度
    # 权重代理：同一个身体的底层网格（约 1 万顶点）。骨热在 17 万面上解不出来，先在代理上算再传过去
    proxy = body.copy(); proxy.data = body.data.copy(); bpy.context.scene.collection.objects.link(proxy)
    for m in list(proxy.modifiers): proxy.modifiers.remove(m)
    proxy.name = 'WeightProxy'
    # 身体：取第 LEVEL 级，应用，移到原点并转成项目坐标
    for o in [body] + eyes:
        for m in o.modifiers:
            if m.type == 'MULTIRES': m.levels = m.sculpt_levels = m.render_levels = LEVEL
        select_only([o], o); bpy.ops.object.modifier_apply(modifier=o.modifiers[0].name) if o.modifiers else None
    for o in [body, proxy] + eyes:                       # 先全部解除父子关系（眼睛原本挂在身体上），再一起变换
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    upd()
    for o in [body, proxy] + eyes:
        o.matrix_world = A.TO_PROJECT @ Matrix.Translation((-bx, 0, 0)) @ o.matrix_world
        select_only([o], o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in skel + [root]: bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        if c.name in ('Body Male - Realistic', 'Skeleton - Realistic'):
            for o in list(c.objects): c.objects.unlink(o); bpy.context.scene.collection.objects.link(o)
            bpy.data.collections.remove(c)
    T = A.TO_PROJECT.to_3x3()
    J = {k: T @ V(v) for k, v in J.items() if not k.startswith('_') and getattr(v, 'shape', None) == (3,)}
    body.name = 'Body'; body.data.name = 'Body'; upd()
    body['proxy'] = proxy.name
    if sex == 'female': return female(body, proxy, eyes, J, s)
    return body, eyes, J, s

def female(body, proxy, eyes, J, s):
    """写实女性：素材里的女性身体和男性是同一套网格拓扑（顶点一一对应），骨骼只配了男性的。
    关节按两具身体底层网格的位移场搬过去（每个关节取最近 24 个顶点的位移，按距离平方反比加权），
    肘、腕、手指、脚之后照样在女性身体上重新量（joints()）。"""
    with bpy.data.libraries.load(A.BUNDLE, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == 'Body Female - Realistic']
    for c in dst.collections: bpy.context.scene.collection.children.link(c)
    upd()
    objs = {o.name: o for c in dst.collections for o in c.all_objects}
    fb = objs['GEO-body_female_realistic']; fe = [objs['GEO-body_female_realistic.eye.L'], objs['GEO-body_female_realistic.eye.R']]
    bx = fb.location.x
    fproxy = fb.copy(); fproxy.data = fb.data.copy(); bpy.context.scene.collection.objects.link(fproxy)
    for m in list(fproxy.modifiers): fproxy.modifiers.remove(m)
    for o in [fb] + fe:
        for m in o.modifiers:
            if m.type == 'MULTIRES': m.levels = m.sculpt_levels = m.render_levels = LEVEL
        select_only([o], o); bpy.ops.object.modifier_apply(modifier=o.modifiers[0].name) if o.modifiers else None
    for o in [fb, fproxy] + fe:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    upd()
    for o in [fb, fproxy] + fe:
        o.matrix_world = A.TO_PROJECT @ Matrix.Translation((-bx, 0, 0)) @ o.matrix_world
        select_only([o], o); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    Bm, Bf = body_pts(proxy), body_pts(fproxy)
    assert Bm.shape == Bf.shape, 'female/male base meshes differ'
    D = Bf - Bm; Jf = {}
    for k, v in J.items():
        p = np.array(v); d = np.linalg.norm(Bm - p, axis=1); i = np.argsort(d)[:24]; w = 1.0 / np.maximum(d[i], 0.005) ** 2
        Jf[k] = V(p + (D[i] * w[:, None]).sum(0) / w.sum())
    for o in [body, proxy] + eyes: bpy.data.objects.remove(o)
    for c in list(dst.collections):
        for o in list(c.all_objects):
            if o in [fb] + fe: c.objects.unlink(o); bpy.context.scene.collection.objects.link(o)
            else: bpy.data.objects.remove(o)
        bpy.data.collections.remove(c)
    fb.name = 'Body'; fb.data.name = 'Body'; fproxy.name = 'WeightProxy'; fb['proxy'] = fproxy.name
    upd()
    print(f'FEMALE body {len(fb.data.vertices)} verts, height {float(body_pts(fb)[:, 2].max()):.3f}')
    return fb, fe, Jf, s

def body_pts(body):
    me = body.data; a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); return a.reshape(-1, 3)

def axis_centre(B, P0, d, t, r=0.07, w=0.006):
    """沿 P0 + d·t 的横截面里，离轴 r 以内的身体表面点的中心。"""
    v = B - P0; tt = v @ d; perp = v - np.outer(tt, d); m = (np.abs(tt - t) < w) & (np.linalg.norm(perp, axis=1) < r)
    return B[m].mean(0) if m.sum() > 8 else P0 + d * t

def limb_joint(B, P0, guess, L, r=0.07):
    """从 P0 出发、长度 L 的一节肢体：让末端落在身体肢体横截面的中心线上。"""
    d = (guess - P0); d /= np.linalg.norm(d)
    for _ in range(4):
        c = axis_centre(B, P0, d, L, r); d = (c - P0); d /= np.linalg.norm(d)
    return P0 + d * L

def slice_loops(bm, P0, n):
    """用平面切网格，按网格连通性把切口分成一圈一圈（手指并拢贴着也分得开），返回每圈的点。"""
    b2 = bm.copy(); r = bmesh.ops.bisect_plane(b2, geom=b2.verts[:] + b2.edges[:] + b2.faces[:], dist=1e-7, plane_co=Vector(P0), plane_no=Vector(n))
    es = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]; b2.verts.index_update(); b2.verts.ensure_lookup_table()
    par = {}
    def f(v):
        while par.setdefault(v, v) != v: v = par[v]
        return v
    for e in es: par[f(e.verts[0].index)] = f(e.verts[1].index)
    comp = {}
    for e in es:
        for v in e.verts: comp.setdefault(f(v.index), set()).add(v.index)
    out = [np.array([tuple(b2.verts[i].co) for i in c]) for c in comp.values() if len(c) > 5]
    b2.free(); return out

def hand_frame(J, k, names=('wrist', 'middle1', 'index1', 'little1')):
    """骨骼手的局部坐标系：h 沿手、w 指向拇指一侧、n = h×w。"""
    W, M, I, L = (np.array(J[a + k]) for a in names)
    h = (M - W) / np.linalg.norm(M - W); w = I - L; w -= h * (w @ h); w /= np.linalg.norm(w); return W, h, w, np.cross(h, w)

def fingers_from_body(body, B, W, E, k, J):
    """手指：沿手的方向一刀刀切，四根手指和拇指各是一圈切口，跟踪成中心线；
    指间关节按骨骼里各节指骨的长度（按手的大小缩放）从指尖往回量；拇指腕掌关节按骨骼手的相对位置放。"""
    side = 1 if k == 'L' else -1
    fdir = (W - E) / np.linalg.norm(W - E)
    m = ((B - W) @ fdir > -0.02) & (np.linalg.norm(B - W, axis=1) < 0.24) & (B[:, 1] * side > 0.1)
    tip = B[m][np.argmax((B[m] - W) @ fdir)]; h = (tip - W) / np.linalg.norm(tip - W)
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(m[v.index] for v in f.verts)], context='FACES')
    tracks = []
    for t in np.arange((tip - W) @ h - 0.002, 0.06, -0.003):
        for c in slice_loops(bm, W + h * t, h):
            ctr = c.mean(0); off = ctr - W - h * ((ctr - W) @ h)
            if np.ptp(c, axis=0).max() > 0.028 or np.linalg.norm(off) > 0.075: continue      # 手掌那一大圈、别处的切口不要
            best = min(tracks, key=lambda tr: np.linalg.norm(tr[-1] - ctr)) if tracks else None
            if best is not None and np.linalg.norm(best[-1] - ctr) < 0.008 and abs(((best[-1] - W) @ h) - t) > 0.001: best.append(ctr)
            else: tracks.append([ctr])
    bm.free()
    tracks = sorted([np.array(tr) for tr in tracks if len(tr) >= 5], key=len, reverse=True)[:5]
    starts = [((tr[0] - W) @ h) for tr in tracks]                                      # 每条中心线最远端（指尖）的位置
    thumb = tracks[int(np.argmin(starts))]                                               # 拇指最短
    four = [tr for tr in tracks if tr is not thumb]
    w = four[0][-1] - four[0][-1]
    ref = np.mean([tr[-1] for tr in four], 0); tdir = thumb[-1] - ref; tdir -= h * (tdir @ h)  # 拇指那一侧
    four.sort(key=lambda tr: -((tr[-1] - ref) @ tdir))                                   # 离拇指近 → 远：食指、中指、无名指、小指
    w = four[0][-1] - four[-1][-1]; w -= h * (w @ h); w /= np.linalg.norm(w)
    n = np.cross(h, w); n /= np.linalg.norm(n)
    mid = four[1]; bend = (mid[0] - mid[3]) - (mid[-4] - mid[-1]); bend -= h * (bend @ h)
    if bend @ n < 0: n = -n                                                              # 手心 = 手指弯向的那一侧
    Wsk, hs, ws, ns = hand_frame(J, k)
    scale = np.linalg.norm(mid[0] - W) / np.linalg.norm(np.array(J['middle4' + k]) - Wsk)
    hand = B[m]; out = {}
    def place(name, tr, sk_names):
        d0 = tr[0] - tr[min(3, len(tr) - 1)]; d0 /= np.linalg.norm(d0)
        near = hand[np.linalg.norm(np.cross(hand - tr[0], d0), axis=1) < 0.007]
        ftip = near[np.argmax((near - tr[0]) @ d0)] - d0 * 0.004                          # 远节指骨末端在指腹里约 4 mm
        pts = np.vstack([ftip, tr]); seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); acc_s = np.concatenate([[0], np.cumsum(seg)])
        back = pts[-1] - pts[-4]; back /= np.linalg.norm(back)
        def at(L):
            if L <= acc_s[-1]:
                i = min(len(seg) - 1, np.searchsorted(acc_s, L) - 1); f = (L - acc_s[i]) / max(seg[i], 1e-6); return pts[i] + (pts[i + 1] - pts[i]) * f
            return pts[-1] + back * (L - acc_s[-1])
        lens = [np.linalg.norm(np.array(J[sk_names[i + 1]]) - np.array(J[sk_names[i]])) * scale for i in range(len(sk_names) - 1)]
        acc = 0.0; Pp = [ftip]
        for L in reversed(lens): acc += L; Pp.append(at(acc))
        for i, p in enumerate(Pp[::-1]): out[f'{name}{i}{k}'] = p
    for fname, tr in zip(FINGERS, four): place(fname, tr, [f'{SKEL_FINGER[fname]}{i}{k}' for i in (1, 2, 3, 4)])
    place('thumb', thumb, [f'thumb{i}{k}' for i in (0, 1, 2, 3)])
    # 拇指腕掌关节（大多角骨）：腕关节往远端约 13% 手长、偏桡侧、略偏掌侧，再拉回到手的横截面里
    HL = np.linalg.norm(mid[0] - W) + 0.004
    out['thumb0' + k] = W + h * 0.13 * HL + w * 0.11 * HL + n * 0.04 * HL
    return out, h, w, n, scale

def joints(body, J):
    """全部关节点（项目坐标，站姿）。"""
    B = body_pts(body); G = {}
    for key in ('pelvis', 'L5', 'L3', 'L1', 'T12', 'T6', 'T1', 'C7', 'C1', 'vertex'): G[key] = J[key]
    G['L4'] = (J['L5'] + J['L3']) / 2; G['TL'] = (J['T12'] + J['L1']) / 2; G['CT'] = (J['C7'] + J['T1']) / 2
    G['ischium'] = J['ischium']
    for k, side in (('L', 1), ('R', -1)):
        for key in ('hip', 'shoulder', 'sc', 'ac'): G[key + k] = J[key + k]
        # 膝、踝：素材里的骨骼和身体的小腿、脚没对齐（骨骼的脚靠前 5–7 cm、并得更拢、脚尖朝正前；身体的脚外八约 21°），
        # 照骨骼放的踝关节落在身体的脚踝前内侧皮肤外面，膝也偏内 2.5 cm。所以高度用骨骼量的（膝 = 股骨髁和胫骨平台之间，
        # 踝 = 距骨中心），前后左右按身体网格在这个高度的横截面定：膝在横截面正中，踝在两踝之间、离后缘 56%（跟腱和后面的脂肪垫比前面厚）。
        for key, back in (('knee', 0.5), ('ankle', 0.56)):
            z = float(J[key + k][2]); S = leg_slice(B, z, side)
            G[key + k] = V((S[:, 0].min() + back * (S[:, 0].max() - S[:, 0].min()), (S[:, 1].min() + S[:, 1].max()) / 2, z))
            print(f'JOINT {key}{k}: skeleton {tuple(round(float(x), 3) for x in J[key + k])} -> body {tuple(round(x, 3) for x in G[key + k])}')
        sk = lambda a: np.array(J[a + k])
        Lua = np.linalg.norm(sk('elbow') - sk('shoulder')); Lfa = np.linalg.norm(sk('wrist') - sk('elbow'))
        S = np.array(G['shoulder' + k]); E = limb_joint(B, S, sk('elbow'), Lua, r=0.065); W = limb_joint(B, E, sk('wrist'), Lfa, r=0.05)
        G['elbow' + k], G['wrist' + k] = V(E), V(W)
        fj, h, w, n, hs = fingers_from_body(body, B, W, E, k, J)
        print(f'HAND {k}: scale vs skeleton {hs:.3f}')
        for kk, vv in fj.items(): G[kk] = V(vv)
        G['palm_n' + k], G['palm_w' + k], G['palm_h' + k] = V(n), V(w), V(h)
        # 脚：按身体网格的脚底定脚的长轴（主成分，外八约 21°），脚跟、脚尖是长轴上的两端；
        # 跖趾关节（脚掌横纹那条线）在脚长 70% 处、离地高度用骨骼量的（跖骨头），脚趾骨从那里到脚尖。
        sole = B[(B[:, 2] < 0.03) & (B[:, 1] * side > 0.02) & (np.abs(B[:, 1]) < 0.4) & (np.abs(B[:, 0]) < 0.35)][:, :2]
        c = sole.mean(0); U = np.linalg.svd(sole - c, full_matrices=False)[2][0]; U = U if U[0] > 0 else -U
        t = (sole - c) @ U; t0, t1 = float(t.min()), float(t.max())
        on = lambda tt, z: V((c[0] + U[0] * tt, c[1] + U[1] * tt, z))
        G['heel' + k], G['toe' + k] = on(t0, 0.02), on(t1, 0.02)
        G['ball' + k] = on(t0 + 0.70 * (t1 - t0), float(J['ball' + k][2]))
        print(f'FOOT {k}: length {t1 - t0:.3f}, turned out {math.degrees(math.atan2(U[1] * side, U[0])):.1f} deg, ankle->ball {(G["ball" + k] - G["ankle" + k]).length:.3f}')
    return G

def leg_slice(B, z, side, w=0.003):
    """这一条腿在高度 z 的水平横截面（身体表面点）：只取这一侧，排除另一条腿。"""
    S = B[(np.abs(B[:, 2] - z) < w) & (B[:, 1] * side > 0.0) & (np.abs(B[:, 1]) < 0.32) & (np.abs(B[:, 0]) < 0.3)]
    if len(S) <= 20 and w < 0.006: return leg_slice(B, z, side, w * 1.5)
    assert len(S) > 20, f'leg slice at z={z:.3f} has {len(S)} points'
    return S

# ---------- 骨架 ----------
def bone_list():
    L = [('root', None, None, None, False),
         ('hips', 'pelvis', 'L4', 'root', True), ('spine', 'L4', 'TL', 'hips', True), ('chest', 'TL', 'T6', 'spine', True),
         ('upper_chest', 'T6', 'CT', 'chest', True), ('neck', 'CT', 'C1', 'upper_chest', True), ('head', 'C1', 'vertex', 'neck', True)]
    for k in 'LR':
        L += [(f'clavicle.{k}', f'sc{k}', f'ac{k}', 'upper_chest', True), (f'upper_arm.{k}', f'shoulder{k}', f'elbow{k}', f'clavicle.{k}', True),
              (f'forearm.{k}', f'elbow{k}', f'wrist{k}', f'upper_arm.{k}', True), (f'hand.{k}', f'wrist{k}', f'middle0{k}', f'forearm.{k}', True),
              (f'thigh.{k}', f'hip{k}', f'knee{k}', 'hips', True), (f'shin.{k}', f'knee{k}', f'ankle{k}', f'thigh.{k}', True),
              (f'foot.{k}', f'ankle{k}', f'ball{k}', f'shin.{k}', True), (f'toe.{k}', f'ball{k}', f'toe{k}', f'foot.{k}', True)]
        for f in FINGERS:
            L += [(f'{f}.01.{k}', f'{f}0{k}', f'{f}1{k}', f'hand.{k}', True), (f'{f}.02.{k}', f'{f}1{k}', f'{f}2{k}', f'{f}.01.{k}', True), (f'{f}.03.{k}', f'{f}2{k}', f'{f}3{k}', f'{f}.02.{k}', True)]
        L += [(f'thumb.01.{k}', f'thumb0{k}', f'thumb1{k}', f'hand.{k}', True), (f'thumb.02.{k}', f'thumb1{k}', f'thumb2{k}', f'thumb.01.{k}', True), (f'thumb.03.{k}', f'thumb2{k}', f'thumb3{k}', f'thumb.02.{k}', True)]
    return L

def make_rig(name, G, extra=()):
    """extra: [(名字, 头, 尾)] 道具骨头（不参与骨热权重，挂在 root 下）。"""
    arm = bpy.data.armatures.new(name); ob = link(bpy.data.objects.new(name, arm))
    select_only([ob], ob); bpy.ops.object.mode_set(mode='EDIT'); eb = {}
    for n, h, t, p, deform in bone_list() + [(n, h, t, 'root', False) for n, h, t in extra]:
        b = arm.edit_bones.new(n)
        if n == 'root': b.head, b.tail = (0, 0, 0), (0, 0, 0.12)
        else: b.head, b.tail = (G[h] if isinstance(h, str) else Vector(h)), (G[t] if isinstance(t, str) else Vector(t))
        if p: b.parent = eb[p]; b.use_connect = False
        b.use_deform = deform; b.align_roll(Vector((0, 0, 1)) if abs((b.tail - b.head).normalized().z) < 0.9 else Vector((1, 0, 0)))
        eb[n] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    import limbs; limbs.setup(ob, G)                  # 站姿里量各关节的解剖轴（肘膝的铰链轴、手和脚的坐标架）
    return ob

def heat_weights(body, rig):
    """在底层网格代理上算骨热权重，再按最近面插值传到细网格上。"""
    proxy = bpy.data.objects[body['proxy']]
    select_only([proxy], proxy); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode='OBJECT')
    select_only([proxy, rig], rig); bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    proxy.modifiers.clear()
    dt = body.modifiers.new('dt', 'DATA_TRANSFER'); dt.object = proxy; dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'; dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
    select_only([body], body); bpy.ops.object.datalayout_transfer(modifier='dt'); bpy.ops.object.modifier_apply(modifier='dt')
    bpy.data.objects.remove(proxy)
    body.parent = rig; md = body.modifiers.new('rig', 'ARMATURE'); md.object = rig
    cnt = {g.index: 0 for g in body.vertex_groups}
    for v in body.data.vertices:
        for g in v.groups:
            if g.weight > 0.05: cnt[g.group] += 1
    empty = [g.name for g in body.vertex_groups if cnt[g.index] == 0]
    if empty: print('HEAT empty groups:', empty)
    return empty

def fix_head_weights(body, G, band=0.015):
    """头颅是一整块骨头，绕寰枕关节（C1）整体转：下巴—枕骨底这个斜面以上的皮肤全给 head，
    不然骨热会把脸分一半给 neck，转头时眼皮和眼球（刚性跟着 head）错开。斜面附近 ±band 平滑过渡。"""
    C1 = G['C1']; A_ = Vector((C1.x - 0.05, 0, C1.z - 0.005)); B_ = Vector((C1.x + 0.10, 0, C1.z - 0.075))   # 枕骨底、下巴底（D&C 下巴高 0.870H）
    n = Vector((-(B_.z - A_.z), 0, B_.x - A_.x)).normalized()
    gh, gn = body.vertex_groups['head'], body.vertex_groups['neck']; cnt = 0
    for v in body.data.vertices:
        sd = (v.co - A_).dot(n)
        if sd < -band: continue
        ws = {g.group: g.weight for g in v.groups}; wn = ws.get(gn.index, 0.0)
        if wn <= 0: continue
        t = min(1.0, (sd + band) / (2 * band)); t = t * t * (3 - 2 * t)
        gh.add([v.index], ws.get(gh.index, 0.0) + wn * t, 'REPLACE'); gn.add([v.index], wn * (1 - t), 'REPLACE'); cnt += 1
    print(f'HEADW {cnt} verts moved from neck to head')

# ---------- 摆姿势工具（世界坐标，和骨头的 roll 无关） ----------
def P(rig, n): return rig.pose.bones[n]
def reset(rig):
    for pb in rig.pose.bones: pb.matrix_basis = Matrix.Identity(4)
    upd()
def rot_about(pb, pivot, axis, ang):
    pb.matrix = Matrix.Translation(pivot) @ Matrix.Rotation(ang, 4, Vector(axis).normalized()) @ Matrix.Translation(-pivot) @ pb.matrix; upd()
def aim(pb, target, up=None):
    cur = pb.matrix.copy(); h = cur.translation.copy(); y = (cur.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = y.rotation_difference((Vector(target) - h).normalized())
    M = (q.to_matrix() @ cur.to_3x3()).to_4x4(); M.translation = h; pb.matrix = M; upd()
def two_bone(rig, a, b, target, pole):
    """两节 IK：a 根、b 末，让 b 的尾巴落到 target，中间关节往 pole 那侧弯。返回够不着的距离。"""
    pa, pb_ = P(rig, a), P(rig, b); S = pa.head.copy(); la, lb = pa.bone.length, pb_.bone.length
    d = Vector(target) - S; dist = d.length; L = min(dist, la + lb - 1e-4); d.normalize()
    x = (la * la - lb * lb + L * L) / (2 * L); hgt = math.sqrt(max(0.0, la * la - x * x))
    pp = Vector(pole) - S; pp = (pp - d * pp.dot(d)).normalized()
    Ej = S + d * x + pp * hgt
    aim(pa, Ej); aim(pb_, S + d * L)
    return max(0.0, dist - (la + lb))

def seat_legs(rig, G, legs):
    """legs: {'L': (膝的弯向, 踝目标, 脚尖下垂), 'R': ...}：膝是铰链（limbs.leg）；脚绕自己的横轴转到脚掌（跖趾关节）比踝低「下垂」那么多，
    0.06 ≈ 脚掌放平、0.11 ≈ 踮着脚尖；脚趾平贴地面。"""
    import limbs
    for k, (knee, ankle, drop) in legs.items():
        ft = P(rig, f'foot.{k}'); v = ft.tail - ft.head; L = v.length
        pitch = math.asin(max(-1.0, min(1.0, v.z / L))) - math.asin(max(-1.0, min(1.0, -drop / L)))   # >0：脚尖要往下转多少
        r = limbs.leg(rig, k, Vector(ankle), Vector(knee), Rf=limbs.foot_pitch(rig, k, -pitch), Rt=limbs.toe_flat(rig, k))
        print(f'SEAT LEG {rig.name} {k}: knee {r["knee"]:.0f} deg, ankle {r["ankle"]:+.0f} (plantar +), hip rotation {r["hip_ir"]:+.0f} (internal +), reach error {r["err"]:+.3f}, foot clamp {r["mis"]:.1f} deg')

def bake_rest(body, rig, smooth_groups=('thigh.L', 'thigh.R', 'hips'), iters=12):
    """把当前姿势烘成新的静止姿势：先蒙皮变形 + 修正平滑（只在髋部过渡区），再应用为骨架静止姿势。"""
    vg = body.vertex_groups.new(name='_blend'); me = body.data
    idx = {body.vertex_groups[g].index for g in smooth_groups if body.vertex_groups.get(g)}
    th = {body.vertex_groups[g].index for g in ('thigh.L', 'thigh.R') if body.vertex_groups.get(g)}
    for v in me.vertices:
        wt = sum(g.weight for g in v.groups if g.group in th); s = sum(g.weight for g in v.groups if g.group in idx)
        b = 4 * wt * (1 - wt) if s > 0 else 0.0
        if b > 0.02: vg.add([v.index], min(1.0, b * 1.6), 'REPLACE')
    cs = body.modifiers.new('cs', 'CORRECTIVE_SMOOTH'); cs.rest_source = 'ORCO'; cs.iterations = iters; cs.factor = 0.6; cs.vertex_group = '_blend'; cs.smooth_type = 'LENGTH_WEIGHTED'
    select_only([body], body)
    for m in list(body.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    if body.vertex_groups.get('_blend'): body.vertex_groups.remove(body.vertex_groups['_blend'])
    select_only([rig], rig); bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.select_all(action='SELECT'); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='OBJECT')
    md = body.modifiers.new('rig', 'ARMATURE'); md.object = rig

def shift(rig, objs, off):
    off = Vector(off)
    for o in objs:
        o.data.transform(Matrix.Translation(off)); o.data.update()
    select_only([rig], rig); bpy.ops.object.mode_set(mode='EDIT')
    for b in rig.data.edit_bones: b.head += off; b.tail += off
    bpy.ops.object.mode_set(mode='OBJECT')

# ---------- 穿衣 ----------
def materials():
    return dict(
        skin=mat('Skin', '#e7b79d', 0.54), cloth=tex_mat('Linen', 'rough_linen', tile=0.25, tint='#e9e0cf', sat=0.3, gain=1.05, rough=0.9, nstr=0.8),
        pants=tex_mat('Pants', 'rough_linen', tile=0.25, tint='#2c3850', sat=0.6, gain=0.9, rough=0.9, nstr=0.8),
        wrap=tex_mat('LegWrap', 'rough_linen', tile=0.2, tint='#d8d0bf', sat=0.2, rough=0.95, nstr=0.9), hair=mat('Hair', '#15100d', 0.62),
        team=mat('TeamMain', '#c8321f', 0.5), eye=mat('EyeWhite', '#d8cfc4', 0.12), iris=mat('Iris', '#3d2414', 0.15), pupil=mat('Pupil', '#060404', 0.08),
        irisin=mat('IrisIn', '#56371f', 0.15), limbus=mat('Limbus', '#1c110a', 0.15), catch=mat('EyeCatch', '#fffaf0', 0.3, emit='#fff1dc', strength=1.2),
        brow=mat('Brow', '#2b1f17', 0.8),
        wood=tex_mat('PaddleWood', 'fine_grained_wood', tile=0.5, tint='#c99a5e', gain=1.6, rough=0.45, nstr=0.5), straw=mat('Straw', '#c9a86a', 0.85),
        gold=mat('Gold', '#e2b45a', 0.32, 0.85), cord=mat('Cord', '#1a1714', 0.7),
    )

_BP = {}
def bone_param(body, rig):
    """每个顶点：权重最大的骨头名、在该骨头上的位置 t（0 = 骨头头，1 = 骨头尾）、权重表。"""
    key = (body.data.as_pointer(), rig.name, len(body.data.vertices))
    if key in _BP: return _BP[key]
    me = body.data; names = {g.index: g.name for g in body.vertex_groups}
    bones = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in rig.data.bones}
    dom, tt, W = [], [], []
    for v in me.vertices:
        ws = {names[g.group]: g.weight for g in v.groups if names[g.group] in bones}
        n = max(ws, key=ws.get) if ws else 'root'; dom.append(n); W.append(ws)
        h, t = bones[n]; ab = t - h; tt.append((v.co - h).dot(ab) / max(ab.length_squared, 1e-9))
    _BP.clear(); _BP[key] = (dom, tt, W)
    return dom, tt, W

def region(body, rig, rule):
    dom, tt, W = bone_param(body, rig)
    return np.array([rule(d, t, w, body.data.vertices[i].co) for i, (d, t, w) in enumerate(zip(dom, tt, W))])

def push_out(ob, bvh, min_gap):
    """衣服顶点离身体不足 min_gap 的，沿身体法线推出去。"""
    for v in ob.data.vertices:
        q, nrm, _, _ = bvh.find_nearest(v.co)
        if q is not None:
            gap = (v.co - q).dot(nrm)
            if gap < min_gap: v.co += nrm * (min_gap - gap)
    ob.data.update()

def drape(ob, rig, waist, trousers):
    """在加厚、贴领缘之前塑出衣褶。沿骨头量到肘/膝的距离，按蒙皮权重接起来，坐姿也适用。"""
    bones = {}
    for group in ob.vertex_groups:
        part = group.name.split('.')[0]
        if part not in ('thigh', 'shin', 'upper_arm', 'forearm'): continue
        b = rig.data.bones[group.name]
        axis = (b.tail_local - b.head_local).normalized()
        joint = b.tail_local if part in ('thigh', 'upper_arm') else b.head_local
        bones[group.index] = (joint, axis)
    offsets = []
    for v in ob.data.vertices:
        x, y, z = v.co
        # 袖口、肘窝、膝弯附近布料堆叠，斜褶在关节两边错开。
        limb = weight = 0.0
        for g in v.groups:
            if g.group not in bones or g.weight <= 0: continue
            joint, axis = bones[g.group]
            p = v.co - joint
            along = p.dot(axis)
            radial = p - along * axis
            phase = 81 * along + 20 * radial.x + 13 * radial.y + 0.7 * math.sin(35 * radial.z)
            slack = math.exp(-((along + 0.045) / 0.16) ** 2)
            limb += g.weight * (0.002 + 0.005 * slack) * (0.62 + 0.55 * math.cos(phase) + 0.25 * math.cos(1.67 * phase + 1))
            weight += g.weight
        d = z - waist
        # 束腰处两侧向腰带收拢，胸前衰减，留出交领。
        gathers = math.cos(64 * y + 10 * d + 2 * math.sin(22 * x))
        diagonal = math.cos(69 * d - 21 * abs(y) + 1.2 * math.sin(23 * y))
        slack = math.exp(-((d - 0.085) / 0.11) ** 2) * min(1.0, abs(d) / 0.04)
        blouse = 0 if trousers else slack * (0.004 + 0.003 * gathers + 0.0035 * diagonal)
        offsets.append(v.normal * (limb + max(0, 1 - weight) * blouse))
    for v, delta in zip(ob.data.vertices, offsets): v.co += delta
    ob.data.update()

def shell(body, keep, name, offset, mats, thick=0.003, smooth=6, min_gap=0.005, coarse=0, edge=None, waist=None):
    """从身体上取 keep 的面复制一层，外扩 offset(顶点)、抹平肌肉起伏、加厚。顶点组（权重）原样带着。
    coarse>0：先退回粗网格（每级顶点间距翻倍）再抹，布才会绷在肌肉凸起之间，而不是贴着每条肌肉沟；之后再细分回来。"""
    ob = body.copy(); ob.data = body.data.copy(); ob.name = name; ob.data.name = name; link(ob)
    ob.modifiers.clear(); ob.data.materials.clear(); ob.data.materials.append(mats)
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(keep[v.index] for v in f.verts)], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    n0 = len(bm.verts)
    if coarse: bmesh.ops.unsubdivide(bm, verts=bm.verts[:], iterations=2 * coarse)
    bm.normal_update()
    for v in bm.verts: v.co += v.normal * offset(v.co)
    boundary = [v for v in bm.verts if v.is_boundary]
    for _ in range(10):                                                    # 边缘（袖口、下摆、发际线）按面选出来是锯齿，沿边缘抹顺
        new = {}
        for v in boundary:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2: new[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
        for v, c in new.items(): v.co = c
    if edge:                                                               # 边缘吸到给定的光滑曲线上（发际线），再抹里面
        for v in boundary:
            c = edge(v.co)
            if c is not None: v.co = c
    inner = [v for v in bm.verts if not v.is_boundary]
    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    for it in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        if it % 8 == 7:                                                    # 抹的过程中也不许陷进身体
            for v in bm.verts:
                q, nrm, _, _ = bvh.find_nearest(v.co)
                if q is not None and (v.co - q).dot(nrm) < min_gap: v.co += nrm * (min_gap - (v.co - q).dot(nrm))
    bm.verts.index_update(); rim = {v.index for v in boundary} | ({e.other_vert(v).index for v in boundary for e in v.link_edges} if edge else set())
    bm.to_mesh(ob.data); bm.free()
    if edge: ob.vertex_groups.new(name='nodec').add(sorted(rim), 1.0, 'REPLACE')   # 减面时不动这一圈（lib.decimate）
    if coarse:
        md = ob.modifiers.new('ss', 'SUBSURF'); md.levels = md.render_levels = 1; md.boundary_smooth = 'PRESERVE_CORNERS'; apply_mods(ob)
    if waist is not None: drape(ob, body.parent, waist, name in ('Pants', 'Trousers'))
    push_out(ob, bvh, min_gap)
    print(f'SHELL {name}: {n0} -> {len(ob.data.vertices)} verts')
    if thick: solidify(ob, thick, offset=1)
    return ob

def sleeve_weights(ob, rig):
    """衣服上只有袖筒跟着上臂走。骨热把胸口、腋下、肋侧、领口的布也分了一份给上臂，
    手一举过头半件衣服就被扯上去（肩膀鼓成两只翅膀、交领被拉成一个兜）：那一份改给上胸和锁骨。"""
    def ss(a, b, x):
        u = max(0.0, min(1.0, (x - a) / (b - a))); return u * u * (3 - 2 * u)
    g = {x.name: x for x in ob.vertex_groups}
    def group(n): return g.get(n) or ob.vertex_groups.new(name=n)
    to = rig.matrix_world.inverted() @ ob.matrix_world
    for k in 'LR':
        ua = g.get(f'upper_arm.{k}')
        if ua is None: continue
        cl, uc = group(f'clavicle.{k}'), group('upper_chest')
        b = rig.data.bones[f'upper_arm.{k}']; H0 = b.head_local.copy(); ax = b.tail_local - H0; L = ax.length; ax.normalize()
        for v in ob.data.vertices:
            w = next((e.weight for e in v.groups if e.group == ua.index), 0.0)
            if w <= 0: continue
            c = to @ v.co - H0; t = c.dot(ax) / L; r = (c - ax * c.dot(ax)).length
            give = w * (1 - ss(0.0, 0.32, t) * (1 - ss(0.082, 0.135, r)))
            if give < 1e-4: continue
            ua.add([v.index], w - give, 'REPLACE'); cl.add([v.index], give * 0.2, 'ADD'); uc.add([v.index], give * 0.8, 'ADD')

def sleeve_border(shell, rig, part, trim, width):
    """沿真实袖口的边环量距离，在同一张布上染出滚边，保证抬臂时与袖子共用权重。"""
    mesh = shell.data
    slot = len(mesh.materials)
    mesh.materials.append(trim)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    deform = bm.verts.layers.deform.active
    rim = []
    for side in 'LR':
        bone = rig.data.bones[f'{part}.{side}']
        axis = (bone.tail_local - bone.head_local).normalized()
        origin = bone.head_local
        group = shell.vertex_groups[bone.name].index
        points = {v for v in bm.verts if v[deform].get(group, 0.) > .20}
        if not points: continue
        level = max((v.co - origin).dot(axis) for v in points) - width
        # 用一刀截出平整的滚边，避免材质跟着减面后的三角形边界走。
        faces = {f for v in points for f in v.link_faces if all(w in points for w in f.verts)}
        edges = {e for f in faces for e in f.edges}
        cut = bmesh.ops.bisect_plane(bm, geom=list(points | faces | edges),
                                     plane_co=origin + level*axis, plane_no=axis, dist=.0001)
        rim.extend(v for v in cut['geom_cut'] if isinstance(v, bmesh.types.BMVert))
        for face in bm.faces:
            if ((face.calc_center_median() - origin).dot(axis) > level and
                    all(v[deform].get(group, 0.) > .20 for v in face.verts)):
                face.material_index = slot
    bm.verts.index_update()
    keep = [v.index for v in rim if v.is_valid]
    bm.to_mesh(mesh)
    bm.free()
    if keep:
        vg = shell.vertex_groups.get('nodec') or shell.vertex_groups.new(name='nodec')
        vg.add(keep, 1., 'REPLACE')

def cover_weights(body, cloths, reach=0.045, ramp=0.012, sink=0.002, top=4):
    """衣服盖住的皮肤改用盖在它上面那块布的蒙皮权重，往里收 2 mm。
    骨热给领口、肩头的皮肤分了不少给脖子和上臂，衣服那里却跟上胸走（sleeve_weights），一划桨、一转体皮肤就从衣服里顶出来。
    权重一样，皮肤和布就一起动，两层之间的空隙保持住。露在外面的皮肤不动；离领口、袖口 ramp 以内渐变，接缝处不起台阶。
    每点最多留 top 根骨头（导出 glTF 也只留 4 根，这里先裁好，网页和 Blender 里一致）。"""
    import heapq
    me = body.data
    names = {g.index: g.name for g in body.vertex_groups}
    trees = []
    for c in cloths:
        cm = c.data; cn = {g.index: g.name for g in c.vertex_groups}
        W = [{cn[e.group]: e.weight for e in v.groups if e.weight > 0} for v in cm.vertices]
        bvh = BVHTree.FromPolygons([v.co.copy() for v in cm.vertices], [tuple(p.vertices) for p in cm.polygons])
        trees.append((bvh, cm, W))
    hit = {}
    for v in me.vertices:
        o = v.co + v.normal * 1e-4
        best = None
        for bvh, cm, W in trees:
            q, _, fi, d = bvh.ray_cast(o, v.normal, reach)
            if q is not None and (best is None or d < best[0]): best = (d, q, cm, W, fi)
        if best is None: continue
        d, q, cm, W, fi = best
        vs = cm.polygons[fi].vertices; inv = [1 / max((cm.vertices[k].co - q).length, 1e-5) for k in vs]; s = sum(inv)
        w = {}
        for k, a in zip(vs, inv):
            for n, x in W[k].items(): w[n] = w.get(n, 0.0) + x * a / s
        hit[v.index] = w
    if not hit: return 0
    # 离没被盖住的皮肤（沿网格量）多远：领口、袖口那一圈渐变
    adj = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; L = (me.vertices[a].co - me.vertices[b].co).length
        adj[a].append((b, L)); adj[b].append((a, L))
    dist = {i: 0.0 for i in range(len(me.vertices)) if i not in hit}
    pq = [(0.0, i) for i in dist if any(n in hit for n, _ in adj[i])]
    heapq.heapify(pq); far = {}
    while pq:
        d, i = heapq.heappop(pq)
        if d > ramp: break
        for n, L in adj[i]:
            if n in hit and d + L < far.get(n, 9.0): far[n] = d + L; heapq.heappush(pq, (d + L, n))
    groups = {g.name: g for g in body.vertex_groups}
    for i, cw in hit.items():
        f = min(1.0, far.get(i, ramp) / ramp); f = f * f * (3 - 2 * f)
        v = me.vertices[i]
        old = {names[e.group]: e.weight for e in v.groups if e.weight > 0}
        new = {n: (1 - f) * old.get(n, 0.0) + f * cw.get(n, 0.0) for n in set(old) | set(cw)}
        keep = dict(sorted(new.items(), key=lambda kv: -kv[1])[:top]); s = sum(keep.values()) or 1.0
        for n in set(old) | set(keep):
            g = groups.get(n) or body.vertex_groups.new(name=n); groups[n] = g
            if n in keep: g.add([i], keep[n] / s, 'REPLACE')
            else: g.remove([i])
        v.co -= v.normal * sink * f
    me.update()
    print(f'COVER {len(hit)} skin verts under the clothes now follow the cloth weights')
    return len(hit)

def keep_neck(body, cover, G):
    # 低领露出的颈根、锁骨一直留到衣料里面，转头时领口下方也有皮肤。
    pts = body_pts(body) - np.array(G['CT'])
    cover[(pts[:, 2] > -.118) & (abs(pts[:, 1]) < .148)] = False

def dress(body, rig, G, M, kind='rower'):
    """短衣（交领、半袖）、长裤到小腿、绑腿、腰带；身体被衣服完全盖住的面删掉。"""
    waist_z = G['L3'].z
    def tunic_rule(d, t, w, co):
        if d in ('hips', 'spine', 'chest', 'upper_chest') or d.startswith('clavicle'): return True
        if d.startswith('upper_arm'): return t < 0.9
        if d.startswith('thigh'): return t < 0.16
        return False
    def pants_rule(d, t, w, co):
        if d == 'hips': return co.z < waist_z + 0.02 or True
        if d == 'spine': return t < 0.3
        if d.startswith('thigh'): return True
        if d.startswith('shin'): return t < 0.62
        return False
    tun = region(body, rig, tunic_rule); pan = region(body, rig, pants_rule)
    dom, tt, _ = bone_param(body, rig)
    def tun_off(co):
        return 0.011
    parts = []
    # 布是绷在肌肉的凸起之间的：多抹几遍（凹处被拉平），再保证离身体不少于 min_gap
    t = shell(body, tun, 'Tunic', lambda co: 0.02, M['cloth'], thick=0.003, smooth=40, min_gap=0.009, coarse=1, waist=waist_z)
    p = shell(body, pan, 'Pants', lambda co: 0.012, M['pants'], thick=0.003, smooth=24, min_gap=0.006, coarse=1, waist=waist_z)
    sleeve_weights(t, rig)
    sleeve_border(t, rig, "upper_arm", M["team"], .042)
    parts += [t, p] + [leg_wrap(body, p, rig, k, M) for k in 'LR'] + trims(t, rig, G, M)
    # 删掉被盖住的身体面（往里缩两圈，边缘留着防穿帮）
    cover = tun | pan
    keep_neck(body, cover, G)
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    inside = set(i for i in range(len(bm.verts)) if cover[i])
    for _ in range(2):
        edge = set(v.index for v in bm.verts if v.index in inside and any(not cover[n.index] or n.index not in inside for e in v.link_edges for n in e.verts))
        inside -= edge
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.index in inside for v in f.verts)], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(body.data); bm.free()
    cover_weights(body, [t, p])
    return parts

def leg_wrap(body, pants, rig, k, M, t0=0.42, t1=0.86, pitch=0.026, width=0.03):
    """绑腿：一条布带从膝下往脚踝螺旋缠下去，每圈压住上一圈一点。"""
    b = rig.data.bones[f'shin.{k}']; A0, A1 = b.head_local.copy(), b.tail_local.copy(); ax = (A1 - A0).normalized()
    u = ax.orthogonal().normalized(); v = ax.cross(u)
    dg = bpy.context.evaluated_depsgraph_get(); trees = [BVHTree.FromObject(o, dg) for o in (body, pants)]
    L = (A1 - A0).length * (t1 - t0); n = int(L / pitch * 28); hits = []
    for i in range(n + 1):
        f = i / n; a = 2 * math.pi * f * L / pitch; c = A0 + ax * ((A1 - A0).length * (t0 + (t1 - t0) * f))
        d = u * math.cos(a) + v * math.sin(a); best = None
        for tr in trees:
            h = tr.ray_cast(c + d * 0.15, -d, 0.15)
            if h[0] is not None and (best is None or (h[0] - c).dot(d) > (best[0] - c).dot(d)): best = h
        if best: hits.append((best[0], best[1]))
    ob = strip('LegWrap', hits, width, M['wrap'], lift=0.005, thick=0.0025, across=tuple(ax))
    rigid(ob, rig, f'shin.{k}'); return ob

def weights_from(ob, src):
    """按最近的面从 src 拷权重（饰边、腰带跟着衣服动）。"""
    for g in src.vertex_groups:
        if not ob.vertex_groups.get(g.name): ob.vertex_groups.new(name=g.name)
    dt = ob.modifiers.new('dt', 'DATA_TRANSFER'); dt.object = src; dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'; dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
    select_only([ob], ob); bpy.ops.object.modifier_apply(modifier='dt')

def trims(tunic, rig, G, M):
    """宋式短衣：交领右衽（左襟压右襟，领口从左颈斜下到右腋下），深色缘边；队色腰带。"""
    out = []
    dg = bpy.context.evaluated_depsgraph_get(); bvh = BVHTree.FromObject(tunic, dg)
    def snap(pts):
        hits = []
        for p in pts:
            q, n, _, _ = bvh.find_nearest(Vector(p))
            if q is not None: hits.append((q, n))
        return hits
    CT, scL, scR = G['CT'], G['scL'], G['scR']; notch = (scL + scR) / 2
    cx = (CT.x + notch.x) / 2
    def hit(a, z):          # 从躯干外面水平往里打，只要近侧的衣服表面
        d = Vector((math.cos(a), math.sin(a), 0)); o = Vector((cx, 0, z)); h = bvh.ray_cast(o + d * 0.4, -d, 0.4)
        return (h[0], h[1]) if h[0] is not None and (h[0] - o).dot(d) > 0.02 else None
    def neck_z(a):          # 这个方向上领口（衣服上沿）的高度
        z = CT.z + 0.14
        while z > CT.z - 0.2:
            if hit(a, z): return z
            z -= 0.002
        return None
    W = 0.041; path = []
    for f in [i / 40 for i in range(41)]:                              # 领口：右前 → 右侧 → 后颈 → 左侧 → 左前
        a = math.radians(-28 - (360 - 56) * f)
        z = neck_z(a)
        if z is not None:
            h = hit(a, z - W / 2 - 0.002)
            if h: path.append(h)
    zl = neck_z(math.radians(28))
    if zl is not None:
        for f in [i / 24 for i in range(1, 25)]:                         # 左襟斜着压过来，到右腋下
            a = math.radians(28 - 106 * f); z = zl - W / 2 - (zl - W / 2 - (notch.z - 0.2)) * (f ** 0.85)
            h = hit(a, z)
            if h: path.append(h)
    # 右襟从领口斜入左襟下方。
    zr = neck_z(math.radians(-28))
    if zr is not None and zl is not None:
        inner = []
        for i in range(13):
            t = i / 12
            h = hit(math.radians(-28 + 32*t), zr - W/2 - (zr - notch.z + .19)*.35*t)
            if h: inner.append(h)
        if len(inner) > 4: out.append(strip('CollarInner', inner, W*.83, M['pants'], lift=.003, thick=.002))
    if len(path) > 20: out.append(strip('CollarCord', path, .007, M['team'], lift=.008, thick=.002))
    if len(path) > 20: out.append(strip('Collar', path, W, M['pants'], lift=0.0045, thick=0.003))
    # 腰带：腰椎 L3 高度水平一圈，从脊柱往外打射线吸到衣服表面
    c = Vector((G['L3'].x + 0.02, 0, G['L3'].z - 0.01)); ring = []
    for i in range(56):
        a = 2 * math.pi * i / 56; d = Vector((math.cos(a), math.sin(a), 0)); h = bvh.ray_cast(c + d * 0.3, -d, 0.3)
        if h[0] is not None: ring.append((h[0], h[1]))
    if len(ring) > 40: out.append(strip('Sash', ring, 0.055, M['team'], lift=0.007, thick=0.004, closed=True, across=(0, 0, 1)))
    if len(ring) > 40:
        out.append(strip('SashBraid', ring, 0.006, M['gold'], lift=0.01, thick=.0015, closed=True, across=(0,0,1)))
    knot = c + Vector((0.0, 0, 0)); fr = [h for h, _ in ring if h.x > c.x]
    if fr:
        k0 = max(fr, key=lambda h: h.x - abs(h.y) * 0.5) + Vector((0.01, -0.03, 0))
        for s_, dy in ((1, 0.0), (-1, 0.035)):
            out.append(tube('SashEnd', [k0 + Vector((0.005, dy, 0)), k0 + Vector((0.02, dy - 0.01, -0.08)), k0 + Vector((0.025, dy - 0.02, -0.17))], 0.022, 0.02, M['team'], sides=6, n=4, squash=(1, 0.25)))
    for o in out: weights_from(o, tunic)
    return out

def surface_line(target, pts, offset_dir=None):
    """把一串点吸到 target 表面最近处，返回 (点, 法线)。"""
    bvh = BVHTree.FromObject(target, bpy.context.evaluated_depsgraph_get()); out = []
    for p in pts:
        q, n, _, _ = bvh.find_nearest(Vector(p)); out.append((q, n))
    return out

def strip(name, hits, width, mats, lift=0.002, thick=0.003, closed=False, across=None, taper=None):
    n = len(hits); bm = bmesh.new(); rings = []
    for i, (p, nn) in enumerate(hits):
        a = hits[(i - 1) % n if closed else max(i - 1, 0)][0]; b = hits[(i + 1) % n if closed else min(i + 1, n - 1)][0]
        tg = (b - a).normalized(); wv = Vector(across) if across else nn.cross(tg)
        wv = (wv - nn * wv.dot(nn)).normalized(); wd = width * (taper(i / max(1, n - 1)) if taper else 1.0)
        q = p + nn * lift; rings.append([q - wv * wd / 2, q + wv * wd / 2])
    if closed: rings.append(rings[0])
    bm_loft(bm, rings, closed=False)
    if closed: bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)   # 首尾那圈点焊上，接缝处才没有折痕
    ob = mesh_obj(name, bm, mats, sharp=0)
    if thick: solidify(ob, thick, 0)
    return ob

def eyeball(e, c, r, fwd, M, seg=32):
    """把素材的眼球换成以视线为极轴的球：瞳孔、虹膜（靠瞳孔一圈浅、外面深）、角膜缘一圈深色、眼白，各占整圈，
    边缘就是圆的（以前按面挑虹膜，减面后成了锯齿状的黑星）。角度按真人：虹膜半径约 28°、瞳孔约 10°（从眼球中心看）。"""
    up0 = Vector((0, 0, 1)) if abs(fwd.z) < 0.9 else Vector((0, 1, 0))
    s1 = up0.cross(fwd).normalized(); s2 = fwd.cross(s1)
    TH = [0, 5, 10, 15, 21, 26, 29, 36, 48, 62, 78, 96, 116, 136, 158, 180]
    band = lambda m: 4 if m < 10 else 3 if m < 15 else 1 if m < 26 else 2 if m < 29 else 0   # 0 眼白 1 虹膜 2 角膜缘 3 浅虹膜 4 瞳孔
    bm = bmesh.new(); rings = []
    for th in TH:
        t = math.radians(th)
        if th in (0, 180): rings.append([bm.verts.new(c + fwd * (r if th == 0 else -r))])
        else: rings.append([bm.verts.new(c + (fwd * math.cos(t) + (s1 * math.cos(a) + s2 * math.sin(a)) * math.sin(t)) * r) for a in [2 * math.pi * k / seg for k in range(seg)]])
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]; mi = band((TH[i] + TH[i + 1]) / 2)
        for k in range(seg):
            if len(A) == 1: f = bm.faces.new((A[0], B[k], B[(k + 1) % seg]))
            elif len(B) == 1: f = bm.faces.new((A[k], B[0], A[(k + 1) % seg]))
            else: f = bm.faces.new((A[k], B[k], B[(k + 1) % seg], A[(k + 1) % seg]))
            f.material_index = mi; f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.faces.ensure_lookup_table()
    if bm.faces[seg].normal.dot(bm.faces[seg].calc_center_median() - c) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    if seg >= 24:   # 眼神光：瞳孔左上（看的人那边）一个 0.7 mm 的小亮点，眼睛才有神；远处的看客不用
        dl = (-s1 * 0.55 + s2 * 0.83).normalized(); t = math.radians(12); n0 = (fwd * math.cos(t) + dl * math.sin(t)).normalized()
        a1 = n0.cross(fwd).normalized(); a2 = n0.cross(a1); p0 = c + n0 * (r + 0.00015)
        vs = [bm.verts.new(p0 + (a1 * math.cos(2 * math.pi * k / 8) + a2 * math.sin(2 * math.pi * k / 8)) * 0.0007) for k in range(8)]
        f = bm.faces.new(vs); f.material_index = 5; f.smooth = True
        if f.normal.dot(n0) < 0: f.normal_flip()
    for g in list(e.vertex_groups): e.vertex_groups.remove(g)
    e.data.materials.clear()                       # 先换材质槽：clear() 会把面的材质序号清零，要在写入网格之前
    for m in (M['eye'], M['iris'], M.get('limbus') or mat('Limbus', '#1c110a', 0.15), M.get('irisin') or mat('IrisIn', '#56371f', 0.15), M['pupil'],
              M.get('catch') or mat('EyeCatch', '#fffaf0', 0.3, emit='#fff1dc', strength=1.2)): e.data.materials.append(m)
    bm.to_mesh(e.data); bm.free(); e.data.update()

def head_parts(body, rig, G, eyes, M, hat=False, eye_seg=32):
    """头发（按发际线从头皮外扩一层）、发髻、队色抹额、眉毛、眼睛上色。"""
    ec = sum((sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices) for o in eyes), Vector()) / 2
    def hairline(az):   # 相对眼睛中心的高度；az=0 正前方，±π 后脑。耳朵一段（az 约 1.2–2.2）从耳朵上面绕过去，到耳后才往下拐向后颈
        a = abs(az); pts = [(0, .059), (.28, .061), (.58, .054), (.87, .045), (1.03, .033), (1.15, .019), (1.25, .017), (1.36, .034), (1.79, .036), (2.07, .025), (2.29, -.045), (2.7, -.076), (math.pi, -.084)]   # 鬓角圆一些（以前在太阳穴折成一个尖角，正面看是锯齿）
        for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
            if a <= a1: return z0 + (z1 - z0) * (a - a0) / (a1 - a0)
        return pts[-1][1]
    hc = ec + Vector((-0.06, 0, 0.0))                                         # 头的中心（眼睛往后 6 cm）
    def hair_rule(d, t, w, co):
        if d not in ('head', 'neck'): return False
        r = co - hc; az = math.atan2(r.y, r.x)
        ear = abs(r.y) > 0.06 and -0.045 < r.z < 0.035 and -0.05 < r.x < 0.03
        return r.z > hairline(az) and not ear and (d == 'head' or r.z > -0.06)
    keep = region(body, rig, hair_rule)
    def hair_off(co):    # 发际线处贴着头皮，往上 3 cm 内渐渐蓬起来
        r = co - hc; return 0.0012 + 0.007 * min(1.0, max(0.0, (r.z - hairline(math.atan2(r.y, r.x))) / 0.03))   # 梳紧挽髻的头发只有几毫米厚
    bvh_b0 = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    AZ = [math.pi * (k / 360 - 1) for k in range(721)]; HL = [hairline(a) for a in AZ]
    def hair_edge(co):   # 发际线上的边界点：吸到发际线曲线上离它最近的那点（按头皮上的弧长量），贴在头皮外 1.2 mm
        r = co - hc; az = math.atan2(r.y, r.x)
        k = min(range(721), key=lambda i: (0.08 * (AZ[i] - az)) ** 2 + (HL[i] - r.z) ** 2)
        if abs(HL[k] - r.z) > 0.02: return None                               # 不在发际线上（比如绕开耳朵的那一圈）
        d = Vector((math.cos(AZ[k]), math.sin(AZ[k]), 0.0)); o = Vector((hc.x, hc.y, hc.z + HL[k])) + d * 0.3
        q, n, _, _ = bvh_b0.ray_cast(o, -d, 0.35)
        return q + n * 0.0012 if q is not None else None
    hair = shell(body, keep, 'Hair', hair_off, M['hair'], thick=0.0015, smooth=10, min_gap=0.001, edge=hair_edge)
    parts = [hair]
    top = max((v.co for v in hair.data.vertices), key=lambda c: c.z)
    bun_c = top + Vector((-0.025, 0, 0.012))
    parts.append(sphere('Bun', 0.032, bun_c, M['hair'], scale=(1.0, 1.0, 0.9), seg=28, rings=16))
    parts.append(cyl('BunTie', 0.022, 0.012, bun_c + Vector((0, 0, -0.022)), M['team'], sides=28))
    # 抹额：前低后高的一圈
    bvh = BVHTree.FromObject(hair, bpy.context.evaluated_depsgraph_get()); bvh2 = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    ring = []
    for i in range(48):
        a = 2 * math.pi * i / 48; dvec = Vector((math.cos(a), math.sin(a), 0)); z = ec.z + 0.068 + 0.022 * (1 - math.cos(a)) / 2   # 压住前额发际线
        o = Vector((hc.x, hc.y, z)); h1 = bvh.ray_cast(o + dvec * 0.2, -dvec, 0.2); h2 = bvh2.ray_cast(o + dvec * 0.2, -dvec, 0.2)
        if h2[0] is None: continue
        # 贴着皮肤、用皮肤的法线（光滑）；头发在这里的话往外让出头发的厚度。以前直接取最外面的交点，射到发际线边缘那圈头发的侧面，法线朝下，抹额就折了
        out = (h1[0] - h2[0]).dot(h2[1]) if h1[0] is not None else 0.0
        ring.append([h2[0], h2[1], min(max(out, 0.0), 0.008)])
    for _ in range(6):                                                         # 让出的厚度沿着一圈抹匀（发际线上下不起台阶）
        ring = [[q, n, (ring[i - 1][2] + 2 * d + ring[(i + 1) % len(ring)][2]) / 4] for i, (q, n, d) in enumerate(ring)]
    ring = [(q + n * d, n) for q, n, d in ring]
    if len(ring) > 30: parts.append(strip('Headband', ring, 0.028, M['team'], lift=0.003, thick=0.0025, closed=True, across=(0, 0, 1)))
    if len(ring) > 30:
        parts.append(strip('HeadbandBraid', ring, 0.004, M['gold'], lift=0.005, thick=.0015, closed=True, across=(0,0,1)))
    back = hc + Vector((-0.1, 0, 0.07))
    for s in (1, -1):
        b0 = back + Vector((0.0, 0.012 * s, 0.0))
        parts.append(tube('BandTail', [b0, b0 + Vector((-0.04, 0.02 * s, -0.06)), b0 + Vector((-0.06, 0.035 * s, -0.15))], 0.012, 0.009, M['team'], sides=5, n=4, squash=(1, 0.3)))
    # 眉头微方、眉峰偏外。射线投影保持弧线，避免最近点把眉尾缩到太阳穴前。
    for s in (1, -1):
        e = [o for o in eyes if (o.matrix_world @ o.data.vertices[0].co).y * s > 0][0]
        c = sum((e.matrix_world @ v.co for v in e.data.vertices), Vector()) / len(e.data.vertices)
        fine = 'female' in e.name
        ridge = []
        for j in range(25):
            u = j / 24
            z = (.016 if fine else .014) + (.006 if fine else .004) * math.sin(2.65*u) - .004*u**5
            q, normal, _, _ = bvh_b0.ray_cast(c + Vector((.06, s*(-.018 + .044*u), z)), (-1,0,0), .1)
            if q is not None: ridge.append((q,normal))
        parts.append(strip('Brow', ridge, .0043 if fine else .0057, M['brow'], lift=.0009, thick=.0008,
                           taper=lambda u: (.66 + .34*math.sin(min(1, u*4)*math.pi/2))*(1-.93*u**2.3)))
    # 眼睛：按眼睑开口定视线，换成以视线为极轴的球（瞳孔、虹膜是整圈的环，见 eyeball）
    for e in eyes:
        c = sum((v.co for v in e.data.vertices), Vector()) / len(e.data.vertices); r = max((v.co - c).length for v in e.data.vertices)
        bvh_b = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get()); open_dirs = []
        for v in e.data.vertices:                  # 眼睑开口：从正前方看过来、没被眼皮挡住的那部分眼球
            if (v.co - c).x > 0 and bvh_b.ray_cast(v.co + Vector((0.0005, 0, 0)), Vector((1, 0, 0)), 0.04)[0] is None: open_dirs.append((v.co - c).normalized())
        fwd = (sum(open_dirs, Vector()) / len(open_dirs)).normalized() if open_dirs else Vector((1, 0, 0))
        fwd = Vector((1.0, 0.0, fwd.z / max(fwd.x, 0.5))).normalized()   # 开口略朝外，眼睛本身平视正前方：只取上下
        print(f'EYE {e.name[-1]}: {len(open_dirs)} visible verts, gaze {tuple(round(x, 2) for x in fwd)}, r {r * 1000:.1f} mm')
        eyeball(e, c, r * 0.985, fwd, M, eye_seg)
        parts.append(e)
    if hat:
        bm = bmesh.new(); cc = hc + Vector((0, 0, 0.115)); prof = [(0.005, 0.11), (0.06, 0.085), (0.13, 0.04), (0.2, 0.0), (0.24, -0.015)]
        rings = [[cc + Vector((r * math.cos(a), r * math.sin(a), z)) for a in [2 * math.pi * k / 40 for k in range(40)]] for r, z in prof]
        bm_loft(bm, rings, closed=True); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        hat_ob = mesh_obj('Hat', bm, M['straw'], sharp=0); solidify(hat_ob, 0.008); parts.append(hat_ob)
    return parts

def sculpt_face(body, eyes, female=False, child=False):
    """以写实眼球中点为原点，毫米为单位塑出颊、下颌、鼻翼和唇形。保持眼眶与眼球配合。"""
    ec = np.mean([body_pts(e).mean(0) for e in eyes], axis=0)
    pts = body_pts(body)
    idx = np.flatnonzero((pts[:, 2] > ec[2] - .14) & (pts[:, 0] > ec[0] - .095))
    x, y, z = ((pts[idx] - ec) * 1000).T
    side = np.tanh(y / 9)
    def falloff(cx, cy, cz, rx, ry, rz):
        return np.exp(-(((x - cx) / rx)**2 + ((abs(y) - cy) / ry)**2 + ((z - cz) / rz)**2))
    jaw = falloff(-13, 47, -81, 43, 29, 32)
    cheek = falloff(9, 43, -34, 24, 22, 24)
    bridge = falloff(34, 0, -25, 19, 14, 24)
    brow = falloff(18, 24, 20, 16, 24, 12)
    chin = falloff(18, 18, -103, 26, 24, 20)
    mouth = falloff(30, 0, -68, 14, 28, 18)
    # 下颌两侧向下巴收，颧前补体积。小孩保留圆腮，缩短鼻梁。
    dx = (2.6 if female else 3.9) * cheek - (5.6 if female or child else 3.8) * bridge
    dx += 1.6 * chin - (2.6 if female else 1.2) * mouth - (1.8 if female else 2.4) * brow
    dy = side * (-(5.6 if female else 3.6) * jaw - (3 if female else 1.8) * chin
                 - 1.5 * falloff(27, 15, -39, 12, 9, 10) + (2 if child else .6) * cheek)
    dz = 1.5 * jaw + 1.3 * falloff(23, 23, -70, 16, 11, 10)
    # 睑缘跟眼角一起轻微上扬；在眼窝深处衰减。
    dz += .095 * (abs(y) - 33) * falloff(8, 33, 0, 14, 19, 10)
    pts[idx] += np.column_stack((dx, dy, dz)) * .001
    me = body.data
    me.vertices.foreach_set('co', pts.astype(np.float32).ravel())
    me.update()

def lip_color(ob, female=False, palette=False):
    """网格减面后再上唇色。插值顶点颜色，唇缘不会沿多边形起锯齿。"""
    me = ob.data
    slots = [m.name.split('.')[0] if m else '' for m in me.materials]
    if 'EyeWhite' not in slots or 'Skin' not in slots: return
    col = me.color_attributes.get('Color')
    if not col: return
    mi = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index', mi)
    loops, faces = _loops(me)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', vi)
    def indices(name): return loops[mi[faces] == slots.index(name)]
    pts = np.empty((len(me.vertices), 3), np.float32)
    me.vertices.foreach_get('co', pts.ravel())
    eyes = pts[np.unique(vi[indices('EyeWhite')])]
    if len(eyes) < 8: return
    center = (eyes.min(0) + eyes.max(0)) / 2
    scale = np.clip(abs(eyes[:, 1] - center[1]).mean() / .03291, .82, 1.06)
    corner = indices('Skin')
    x, y, z = ((pts[vi[corner]] - center) * (1000 / scale)).T
    u = abs(y) / 25
    line = z + (68 if female else 72) - 2 * u*u
    edge = (6.6 + 1.1 * np.sin(np.pi*u)) * np.maximum(0, 1-u*u)
    a = np.clip((edge + 2.2 - abs(line)) / 4.4, 0, 1) * np.clip((x-10)/11, 0, 1) * np.clip((1-u)*6, 0, 1)
    skin = np.array(lin('#e7b79d'))
    lip = np.array(lin('#bd7166'))
    colors = np.empty((len(me.loops),4), np.float32)
    col.data.foreach_get('color', colors.ravel())
    colors[corner,:3] = (skin + (lip - skin)*a[:,None]) / (skin if palette else 1.)
    col.data.foreach_set('color', colors.ravel())

def palette_tint():
    # 桨手的布料已经用 Color 染色，皮肤材质复用同一层。
    nt = bpy.data.materials['Palette'].node_tree
    base = nt.nodes['Principled BSDF'].inputs['Base Color']
    tex = base.links[0].from_socket
    ca = nt.nodes.new('ShaderNodeVertexColor')
    ca.layer_name = 'Color'
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MULTIPLY'
    mx.inputs['Factor'].default_value = 1.
    nt.links.new(tex, mx.inputs['A'])
    nt.links.new(ca.outputs['Color'], mx.inputs['B'])
    nt.links.new(mx.outputs['Result'], base)

def squash_seat(body, top=0.004, soft=0.014, xr=0.12, yr=0.2):
    """坐着时臀部的软组织被坐板压扁：坐面以下的臀、大腿后侧顶点压到坐面上（平滑过渡）。坐面在 z=0。"""
    grp = {g.index for g in body.vertex_groups if g.name in ('hips', 'spine', 'thigh.L', 'thigh.R')}; n = 0
    for v in body.data.vertices:
        if v.co.z < top + 0.004 and abs(v.co.x) < xr and abs(v.co.y) < yr and sum(g.weight for g in v.groups if g.group in grp) > 0.5:
            v.co.z = top - soft * (1 - math.exp((v.co.z - top) / soft)); n += 1
    body.data.update(); print(f'SQUASH {n} verts flattened onto the seat')

def rigid(ob, rig, bone):
    for g in list(ob.vertex_groups): ob.vertex_groups.remove(g)
    vg = ob.vertex_groups.new(name=bone); vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')

def finish(rig, parts, name, ratio=1.0):
    for o in parts:
        for m in list(o.modifiers):
            if m.type == 'ARMATURE': o.modifiers.remove(m)
        o.parent = None
    fine = [o for o in parts if o.type == 'MESH' and (o.name.startswith(('Brow', 'Bun', 'Headband', 'BandTail')) or '.eye.' in o.name)] if ratio < 1.0 else []
    ob = join([o for o in parts if o not in fine], name); n0 = len(ob.data.vertices)   # 眼睛、眉毛、发髻、抹额本来就不密，减面只会让它们起棱起锯齿
    if ratio < 1.0: decimate(ob, ratio); print(f'DECIMATE {name}: {n0} -> {len(ob.data.vertices)} verts (+{sum(len(o.data.vertices) for o in fine)} kept at full detail)')
    if fine: ob = join([ob] + fine, name)
    ob.parent = rig; ob.matrix_parent_inverse = Matrix.Identity(4)
    md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig
    return ob

def keep_face_loops(body, eyes, levels=1, iters=2):
    """前脸（眉上到下巴下、两耳之间）退回粗 levels 级的网格，再标 nodec，减面不碰它。
    素材（Human Base Meshes）的脸是规整的四边形环形布线：眼周、口周一圈圈，鼻唇沟、颧骨顺着肌肉走（references/ 的脸部布线图就是这种；参考图不在仓库里）。
    按边塌缩减面会把这些环打成乱三角形，眼睑、唇缘、鼻翼起棱，脸也就不像了。退一级细分（unsubdivide）布线原样保留，只是稀一倍。
    边上留一圈不标 nodec，好和周围减过面的网格接上。返回脸上剩下的四边形数。"""
    ec = np.mean([body_pts(e).mean(0) for e in eyes], axis=0)
    def inside(co, pad=0.0):
        d = np.array(co) - ec
        return d[0] > -0.05 + pad and -0.14 + pad < d[2] < 0.058 - pad and abs(d[1]) < 0.074 - pad
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    sel = [v for v in bm.verts if inside(v.co)]
    if levels: bmesh.ops.unsubdivide(bm, verts=sel, iterations=iters * levels)
    bm.verts.index_update(); keep = [v.index for v in bm.verts if inside(v.co, 0.006)]
    quads = sum(1 for f in bm.faces if len(f.verts) == 4 and all(inside(v.co) for v in f.verts))
    bm.to_mesh(body.data); bm.free(); body.data.update()
    vg = body.vertex_groups.get('nodec') or body.vertex_groups.new(name='nodec')
    vg.add(keep, 1.0, 'REPLACE')
    print(f'FACE LOOPS {body.name}: {len(keep)} face verts kept out of decimation, {quads} quads in the face')
    return quads
