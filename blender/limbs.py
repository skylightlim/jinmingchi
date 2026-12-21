# 关节运动学：摆姿势时照真人的关节转，转到人体的活动范围（anatomy.ROM）为止。
#   肘、膝是铰链：上一节（肱骨/股骨）绕自己的长轴转 —— 也就是肩/髋的旋内旋外 —— 让铰链轴垂直于「肩–肘–腕」（「髋–膝–踝」）
#     所在的平面，下一节只绕这根轴屈伸，不会往侧面拐。铰链轴在刚建好的站姿里量：肘 = 静止时前臂相对上臂那点弯曲所在平面的法线
#     （和骨骼模型的肱骨内外上髁连线差十几度以内），膝 = 身体左右方向（垂直于大腿）。
#   前臂旋前/旋后：桡骨绕尺骨转，手跟着转；只有一根前臂骨，所以一半给前臂骨、一半留在手骨上（全给手的话手腕皮肤会拧成细颈）。
#   腕：只有屈伸、桡偏/尺偏两个自由度，绕前臂长轴的转动全算旋前旋后。
#   踝：背屈/跖屈绕踝轴（垂直于脚的长轴、外踝那头低 8°），内翻/外翻绕脚的长轴，脚绕小腿长轴还能转一点（距下、跗中关节；屈膝时再加胫骨旋转）。
#   肘、膝朝哪 —— 绕「肩→腕」「髋→踝」这条线的转角 —— 在调用者给的方向附近找：让旋前旋后、腕、肩（肱骨旋转、抬臂的方向）、
#     踝、髋都落在活动范围里，离给的方向近、离上一帧近（不跳）；实在超的就截到范围边上，手（脚）的朝向跟着改，偏了多少返回给调用者。
# 关节轴和站姿静止矩阵存在 ANAT[骨架名]，存成骨架坐标里的站姿方向 + 站姿静止矩阵 —— 骨头自身的坐标架在之后坐姿烘成静止姿势、
# 缩成小孩时都不变，所以一直有效；同时写进 .blend 的文本块 anat_<骨架名>，检查脚本（audit.py）拿它当解剖中立位。
import bpy, math, json
from mathutils import Vector, Matrix
from realhuman import P, upd
import anatomy as A

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
D = math.radians
ROM = {j: {m: D(v) for m, v in d.items()} for j, d in A.ROM.items()}
ANAT = {}
LAST = {}      # (骨架, 'arm'/'leg', 侧) -> 上一帧的结果（转角），片段开始时清空（figures.clip）
STATS = {}     # (骨架, 片段/标签) -> 截了多少（度）：手、脚的朝向偏差最大值
LABEL = None   # 当前片段名（figures.clip 设）：没给 label 的都记在它名下
IN_CLIP = False   # 逐帧烘片段时才按上一帧接着找（肘方向连续、手腕每帧限速）；单独摆一个姿势（放道具、试姿势）时每次从头找

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi
def rot(axis, ang): return Matrix.Rotation(ang, 3, axis)
def m4(R, t):
    M = R.to_4x4(); M.translation = t; return M
def frame(a, b):
    """正交基：第一列 a，第二列 b 去掉 a 方向的分量，第三列 a×b。"""
    a = a.normalized(); b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()
def angle_between(R1, R2): return (R1.transposed() @ R2).to_quaternion().angle
def twist(q, axis):
    """q 绕 axis（单位向量）的扭转角（swing-twist 分解，-π..π）。"""
    return wrap(2 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w))
def exc(v, lo, hi): return max(lo - v, v - hi, 0.0)
def side(k): return 1.0 if k == 'L' else -1.0

# ---------- 关节轴 ----------
def setup(rig, G):
    """刚建好骨架（站姿）时调：量各关节的解剖轴。G：关节点和手掌方向（骨架坐标）。"""
    N = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
    an = {'rest': {n: [list(r) for r in M] for n, M in N.items()}}
    for k in 'LR':
        s = side(k)
        u, w = N[f'upper_arm.{k}'] @ Y, N[f'forearm.{k}'] @ Y
        ax = u.cross(w)
        if ax.length < 0.1 or abs(ax.normalized().y) < 0.6:             # 静止时手臂几乎伸直：铰链轴取内侧方向
            m = Vector((0, -s, 0)); ax = m - u * m.dot(u)
        ax.normalize(); an[f'elbow.{k}'] = list(ax)                       # 绕它正转 = 屈肘（左臂指向内侧，右臂指向外侧）
        h = Vector(G['palm_h' + k]).normalized(); n = Vector(G['palm_n' + k]); n = (n - h * n.dot(h)).normalized()
        wv = Vector(G['palm_w' + k]); wv = (wv - h * wv.dot(h) - n * wv.dot(n)).normalized()
        an[f'hand.{k}'] = [list(h), list(wv), list(n)]                   # 手的长轴、桡侧（拇指那边）、掌心法线
        # 静止时前臂转了多少：解剖中立位是屈肘时拇指朝上、掌心朝内 —— 掌心法线顺着肘的铰链轴指向身体内侧
        f = w.normalized(); med = s * ax; med = (med - f * med.dot(f)).normalized(); npj = (n - f * n.dot(f)).normalized()
        an[f'pron0.{k}'] = s * math.atan2(f.dot(med.cross(npj)), med.dot(npj))
        t = N[f'thigh.{k}'] @ Y; kx = Y - t * Y.dot(t); an[f'knee.{k}'] = list(kx.normalized())   # 绕它正转 = 屈膝（小腿往后）
        fd = N[f'foot.{k}'] @ Y; fh = Vector((fd.x, fd.y, 0)).normalized()
        apf = rot(fh, -s * D(8)) @ Z.cross(fh).normalized()             # 踝轴：垂直于脚的长轴，外踝那头低 8°
        an[f'ankle.{k}'] = [list(apf), list(fh)]                         # 绕 apf 正转 = 跖屈（脚尖往下）；fh：脚的长轴
    ANAT[rig.name] = an
    txt = bpy.data.texts.get('anat_' + rig.name) or bpy.data.texts.new('anat_' + rig.name)
    txt.use_fake_user = True   # 独立的关节参照数据没有对象引用，也要随 .blend 保存
    txt.clear(); txt.write(json.dumps(an))
    print(f'ANAT {rig.name}: forearm at rest {math.degrees(an["pron0.L"]):+.0f}/{math.degrees(an["pron0.R"]):+.0f} deg from neutral (+ = pronated)')
    return an

def rest(rig, n): return Matrix(ANAT[rig.name]['rest'][n])

def wrist0(an, k):
    """静止姿势里手相对前臂已经偏了多少（解剖角度，弧度）：(屈 +, 桡偏 +)。素材的 A 字站姿手往拇指那边偏约 10°，
    腕的活动范围（屈 80、伸 70、桡偏 20、尺偏 30）是从解剖中立位（第三掌骨顺着前臂）量的，要先把这个偏差加上再比。"""
    key = f'wrist0.{k}'
    if key not in an:
        f = (Matrix(an['rest'][f'forearm.{k}']) @ Y).normalized(); h, w, n = (Vector(v) for v in an[f'hand.{k}'])
        an[key] = [math.atan2(-f.dot(n), f.dot(h)), math.atan2(-f.dot(w), f.dot(h))]
    return an[key]

# ---------- 躯干和头的体积（手臂不许穿过去） ----------
TORSO_BONES = ('hips', 'spine', 'chest', 'upper_chest', 'neck', 'head')
def torso_profile(rig, pts, step=0.025):
    """pts：站姿身体网格的点（numpy N×3，骨架坐标）。每隔 step 横切一刀，取中间那块（躯干、颈、头；离开它 2.5 cm 以上的是手臂）的
    左右、前后范围，当成一个椭圆，挂在那一段的脊柱骨头上（之后跟着弯、转）。肩膀那一段（腋下到颈根）手臂和躯干连在一起，不切。"""
    import numpy as np
    bones = {n: rig.data.bones[n] for n in TORSO_BONES}
    z0 = bones['hips'].head_local.z - 0.06
    sh = max(rig.data.bones['upper_arm.L'].head_local.z, rig.data.bones['upper_arm.R'].head_local.z)
    armpit, c7, top = sh - 0.11, bones['neck'].head_local.z + 0.02, bones['head'].tail_local.z - 0.02
    out = []
    for z in list(np.arange(z0, armpit, step)) + list(np.arange(c7, top, step)):
        S = pts[(np.abs(pts[:, 2] - z) < 0.005) & (np.abs(pts[:, 0]) < 0.35)]
        if len(S) < 12: continue
        ys = np.sort(S[:, 1]); i0 = int(np.argmin(np.abs(ys))); lo, hi = i0, i0
        while lo > 0 and ys[lo] - ys[lo - 1] < 0.025: lo -= 1
        while hi < len(ys) - 1 and ys[hi + 1] - ys[hi] < 0.025: hi += 1
        C = S[(S[:, 1] >= ys[lo]) & (S[:, 1] <= ys[hi])]
        a, b = (ys[hi] - ys[lo]) / 2, (C[:, 0].max() - C[:, 0].min()) / 2
        c = Vector(((C[:, 0].max() + C[:, 0].min()) / 2, (ys[hi] + ys[lo]) / 2, z))
        bn = next((n for n in TORSO_BONES[::-1] if bones[n].head_local.z <= z), 'hips')
        loc = rest(rig, bn).inverted() @ (c - bones[bn].head_local)
        out.append([bn, list(loc), float(a), float(b), bones[bn].length])
    # 肩膀那一段（腋下到颈根）不切：手臂和躯干在这里连着。用腋下那一片和颈根那一片之间插值补上（比真的肩膀窄，只管胸口、锁骨前面）
    tops = [o for o in out if o[0] in ('hips', 'spine', 'chest', 'upper_chest')]; necks = [o for o in out if o[0] in ('neck', 'head')]
    if tops and necks:
        A0, B0 = tops[-1], necks[0]
        pa = bones[A0[0]].head_local + rest(rig, A0[0]) @ Vector(A0[1]); pb_ = bones[B0[0]].head_local + rest(rig, B0[0]) @ Vector(B0[1])
        n = max(1, int((pb_.z - pa.z) / step))
        for i in range(1, n):
            u = i / n; c = pa.lerp(pb_, u)
            loc = rest(rig, 'upper_chest').inverted() @ (c - bones['upper_chest'].head_local)
            out.append(['upper_chest', list(loc), A0[2] + (B0[2] - A0[2]) * u, A0[3] + (B0[3] - A0[3]) * u, bones['upper_chest'].length])
    an = ANAT[rig.name]; an['torso'] = out
    bpy.data.texts['anat_' + rig.name].clear(); bpy.data.texts['anat_' + rig.name].write(json.dumps(an))
    print(f'TORSO {rig.name}: {len(out)} slices, waist {2 * out[2][2]:.2f} x {2 * out[2][3]:.2f} m' if len(out) > 2 else f'TORSO {rig.name}: {len(out)} slices')

def torso_now(rig):
    """现在姿势下的躯干切片：[(中心, 左右轴, 前后轴, 上下轴, 半宽, 半厚)]。"""
    out = []
    for bn, loc, a, b, L0 in ANAT[rig.name].get('torso', ()):
        pb = rig.pose.bones[bn]; R = pb.matrix.to_3x3().normalized(); Q = R @ rest(rig, bn).inverted(); k = pb.bone.length / L0
        out.append((pb.head + R @ (Vector(loc) * k), Q @ Y, Q @ X, Q @ Z, a * k, b * k))
    return out

def hand_pen(rig, k, r=0.011):
    """手（腕、掌指关节、指尖、拇指）陷进躯干和头多深，以及往哪边推出来最近（米, 方向）。"""
    tor = torso_now(rig)
    if not tor: return 0.0, None
    pts = [P(rig, f'hand.{k}').head, P(rig, f'hand.{k}').tail] + [P(rig, f'{f}.0{i}.{k}').tail for f in ('index', 'middle', 'ring', 'pinky', 'thumb') for i in (1, 3)]
    worst, away = 0.0, None
    for p in pts:
        best = None
        for c, ew, ed, n, a, b in tor:
            d = p - c; w = abs(d.dot(n))
            if best is None or w < best[0]: best = (w, d, ew, ed, a, b)
        if best[0] > 0.03: continue
        _, d, ew, ed, a, b = best; A_, B_ = a + r, b + r
        u, v = d.dot(ew) / A_, d.dot(ed) / B_; rho = math.hypot(u, v)
        if rho < 1 and (1 - rho) * min(A_, B_) > worst:
            worst = (1 - rho) * min(A_, B_); g = ew * (u / A_) + ed * (v / B_); away = g.normalized() if g.length > 1e-9 else ed
    return worst, away

def pen_depth(tor, pts):
    """pts：[(点, 肢体半径)]。返回最深陷进躯干多少（米）。"""
    worst = 0.0
    for p, r in pts:
        best = None
        for c, ew, ed, n, a, b in tor:
            d = p - c; w = abs(d.dot(n))
            if best is None or w < best[0]: best = (w, d, ew, ed, a, b)
        if best is None or best[0] > 0.03: continue
        _, d, ew, ed, a, b = best; A_, B_ = a + r, b + r
        rho = math.hypot(d.dot(ew) / A_, d.dot(ed) / B_)
        if rho < 1: worst = max(worst, (1 - rho) * min(A_, B_))
    return worst

class Chain:
    """两节肢体：根骨 a（上臂/大腿）、末骨 b（前臂/小腿），中间一个铰链。几何按站姿静止矩阵。"""
    def __init__(self, rig, a, b, axis):
        an = ANAT[rig.name]
        self.Na, self.Nb = rest(rig, a), rest(rig, b)
        self.Rrel = self.Na.inverted() @ self.Nb                          # b 在 a 骨头坐标里的静止朝向
        self.la, self.lb = rig.data.bones[a].length, rig.data.bones[b].length
        ax = self.Na.inverted() @ Vector(an[axis]); self.ax = (ax - Y * ax.dot(Y)).normalized()   # 铰链轴（a 的骨头坐标）
        w0 = self.Rrel @ Y; wp = w0 - self.ax * w0.dot(self.ax)
        self.w0, self.r = w0, wp.length                                   # r < 1：静止时下一节有一点偏出屈伸平面（膝的内外翻）
        self.psi0 = math.atan2(Y.cross(wp).dot(self.ax), Y.dot(wp))       # 静止时的屈曲角
    def solve(self, S, T, p_dir, lim):
        """S 根关节、T 末端目标、p_dir 中间关节朝哪（垂直于 S→T 的单位向量）、lim 屈曲角范围。返回 (Ra, Rb, 差多远, 屈曲角)。"""
        d = T - S; dist = max(d.length, 1e-6); dh = d / dist; la, lb = self.la, self.lb
        c = (dist * dist - la * la - lb * lb) / (2 * la * lb * self.r)
        psi = max(max(lim[0], 0.0), min(lim[1], math.acos(max(-1.0, min(1.0, c)))))
        th = psi - self.psi0; Rh = rot(self.ax, th)
        el = Y * la + (Rh @ self.w0) * lb; L = el.length; e = el / L
        m = Y - e * Y.dot(e)
        if m.length < 1e-5: m = e.cross(self.ax)                          # 伸直了：中间关节的朝向按铰链轴延续
        Ra = frame(dh, p_dir) @ frame(e, m).transposed()
        return Ra, Ra @ Rh @ self.Rrel, dist - L, psi

_CH = {}
def chain(rig, a, b, axis):
    key = (rig.name, a)
    if key not in _CH or _CH[key].la != rig.data.bones[a].length: _CH[key] = Chain(rig, a, b, axis)
    return _CH[key]

def decompose(Dm, t_ax, a1, a2, tau_pref=0.0):
    """Dm = T(t_ax, τ)·R(a1, α)·R(a2, β)，a1⊥a2：先绕 a2、再绕 a1、最后绕 t_ax。返回 (τ, α, β)，τ 取离 tau_pref 近的那个解。"""
    v = Dm @ a2; a1p = a1 - t_ax * a1.dot(t_ax)
    A_, B_, C_ = v.dot(t_ax) * a1.dot(t_ax), v.dot(a1p), v.dot(t_ax.cross(a1p))
    R_ = math.hypot(B_, C_)
    if R_ < 1e-9: tau = tau_pref
    else:
        dl = math.atan2(C_, B_); g = math.acos(max(-1.0, min(1.0, -A_ / R_)))
        tau = min((wrap(dl + g), wrap(dl - g)), key=lambda t: abs(wrap(t - tau_pref)))
    Rp = rot(t_ax, -tau) @ Dm
    u = Rp @ a2; al = math.atan2(a1.cross(a2).dot(u), a2.dot(u))
    u2 = rot(a1, -al) @ Rp @ a1; be = math.atan2(a2.cross(a1).dot(u2), a1.dot(u2))
    return tau, al, be

def ellipse(a, b, alo, ahi, blo, bhi):
    """(a, b) 截到椭圆限位里（各象限半轴按各自的上下限）。"""
    na = a / (ahi if a > 0 else alo); nb = b / (bhi if b > 0 else blo); r = math.hypot(na, nb)
    return (a / r, b / r) if r > 1 else (a, b)

def shoulder_lim(v, s):
    """肱骨方向 v（胸廓中立位坐标）能抬多高：返回 (抬起角, 上限)。平面 0 = 外展、90 = 前屈、-90 = 后伸、±180 = 往身前内收。"""
    elev = math.acos(max(-1.0, min(1.0, -v.z))); pl = math.degrees(math.atan2(v.x, s * v.y))
    if pl >= -20 and pl <= 135: lim = 180
    elif pl > 135: lim = 180 - 140 * min(1.0, (pl - 135) / 45)
    elif pl >= -90: lim = 60 + 120 * ((pl + 90) / 70) ** 1.5
    else: lim = 60 - 20 * min(1.0, (-90 - pl) / 60)
    return elev, D(min(180, lim))

# 代价权重（角度都按弧度算）：手的朝向截掉多少、超出活动范围多少（几乎是硬约束）、离调用者给的肘方向多远、离上一帧多远、关节离中立位多远
W_MIS, W_EXC, W_PHI, W_CONT, W_COMF = 40.0, 4000.0, 1.0, 3.0, 0.04
W_PEN = 6000.0   # 手臂陷进躯干（米）：陷 2 cm ≈ 2.4，和手的朝向差 14° 相当
WRIST_SPEED = D(20)   # 手相对前臂每帧最多转多少
STEP = D(25)     # 有上一帧时，肘的方向每帧最多在 ±25° 里找（连续，不跳）；只有这里面最好的也很差（超范围）时才放开全圈找

def _golden(evaluate, best, lo, hi, n=10):
    g = (math.sqrt(5) - 1) / 2
    x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo); f1, f2 = evaluate(x1), evaluate(x2)
    for _ in range(n):
        if f1[0] < f2[0]: hi, x2, f2 = x2, x1, f1; x1 = hi - g * (hi - lo); f1 = evaluate(x1)
        else: lo, x1, f1 = x1, x2, f2; x2 = lo + g * (hi - lo); f2 = evaluate(x2)
    return min((best, f1, f2), key=lambda c: c[0])

def _global(evaluate, span=D(150), step=D(15)):
    best = None
    for i in range(-int(span / step), int(span / step) + 1):
        c = evaluate(i * step)
        if best is None or c[0] < best[0]: best = c
    return _golden(evaluate, best, best[1]['phi'] - step, best[1]['phi'] + step)

def _swivel(evaluate, prev):
    """肘（膝）朝哪：第一帧在给定方向（0）附近全圈找；之后从上一帧的方向出发在 ±STEP 里找。"""
    if prev is None: return _global(evaluate)
    best = None
    for i in range(-5, 6):
        c = evaluate(prev + i * STEP / 5)
        if best is None or c[0] < best[0]: best = c
    best = _golden(evaluate, best, best[1]['phi'] - STEP / 5, best[1]['phi'] + STEP / 5, 8)
    if best[0] > 3.0:                                                     # 局部最好的也超了活动范围：看看别处是不是好得多（代价里已含跳过去的连续性代价）
        g = _global(evaluate)
        if g[0] < 0.5 * best[0]: best = g
    return best

def _p_dir(S, Wt, pole, fallback, phi):
    dh = (Wt - S).normalized(); e1 = Vector(pole) - S; e1 = e1 - dh * e1.dot(dh)
    if e1.length < 1e-6: e1 = fallback - dh * fallback.dot(dh)
    e1.normalize(); e2 = dh.cross(e1)
    return e1 * math.cos(phi) + e2 * math.sin(phi)

# ---------- 手臂 ----------
def arm(rig, k, hand_for, pole, iters=1, share=0.5, search=True, label=None, phi_max=None):
    """hand_for(E) -> (Wt, Rh)：给定肘的位置（第一次 None）返回腕关节目标、手骨目标朝向（3x3 骨架坐标；None = 手和前臂保持静止时的关系）。
    pole：肘大致朝哪（一个点）。返回 dict(err 够不着多远, mis 手的朝向截了多少度, pron 旋前角, flex 腕屈, dev 腕偏, er 肱骨外旋, elbow 屈肘角)。"""
    s = side(k); an = ANAT[rig.name]
    ch = chain(rig, f'upper_arm.{k}', f'forearm.{k}', f'elbow.{k}')
    ua, fa, hb = P(rig, f'upper_arm.{k}'), P(rig, f'forearm.{k}'), P(rig, f'hand.{k}')
    S = ua.head.copy()
    Nua, Nfa, Nh = ch.Na, ch.Nb, rest(rig, f'hand.{k}')
    Qcl = P(rig, f'clavicle.{k}').matrix.to_3x3() @ rest(rig, f'clavicle.{k}').inverted()
    Quc = P(rig, 'upper_chest').matrix.to_3x3() @ rest(rig, 'upper_chest').inverted()
    Qcl_i, Quc_i = Qcl.inverted(), Quc.inverted(); Nua_i, Nfa_i = Nua.inverted(), Nfa.inverted()
    u0, f_n = Nua @ Y, Nfa @ Y
    h, wv, n = (Vector(v) for v in an[f'hand.{k}'])
    a_fl, a_rd = h.cross(n).normalized(), h.cross(wv).normalized()
    pron0 = an[f'pron0.{k}']; R_ = ROM; fl0, dv0 = wrist0(an, k)
    # phi_max：肘离 pole 那一侧最多转开多少（弧度）。同一个握法常有两种解（肘朝外下、前臂旋前 / 肘朝上、前臂旋后），给了它就只在前一种里找
    lim_el = (-R_['elbow']['hyper'], R_['elbow']['flex'])
    key = (rig.name, 'arm', k); last = LAST.get(key, {}) if IN_CLIP else {}
    fb = Vector((-0.3, 0.6 * s, -1.0))
    tor = torso_now(rig); ru, rf = 0.17 * ch.la, 0.14 * ch.lb                # 上臂、前臂的粗细（半径，稍宽一点留余量）
    def evaluate(phi):
        Wt, Rh = hand_for(None)
        for it in range(iters):
            Ra, Rb, err, psi = ch.solve(S, Wt, _p_dir(S, Wt, pole, fb, phi), lim_el)
            if it + 1 < iters: Wt, Rh = hand_for(S + (Ra @ Y) * ch.la)
        er = -s * twist((Qcl_i @ Ra @ Nua_i).to_quaternion(), u0)
        elev, elim = shoulder_lim(Quc_i @ (Ra @ Y), s)
        E = S + (Ra @ Y) * ch.la; Wp = E + (Rb @ Y) * ch.lb
        pen = pen_depth(tor, [(S.lerp(E, f), ru) for f in (0.5, 0.75, 1.0)] + [(E.lerp(Wp, f), rf) for f in (0.33, 0.66, 1.0)]) if tor else 0.0
        cost = W_EXC * (exc(er, -R_['shoulder']['ir'], R_['shoulder']['er']) ** 2 + exc(elev, 0, elim) ** 2) + W_PHI * phi * phi + W_PEN * pen * pen
        if phi_max is not None: cost += W_EXC * exc(abs(wrap(phi)), 0.0, phi_max) ** 2
        if 'phi' in last: cost += W_CONT * wrap(phi - last['phi']) ** 2
        out = dict(phi=phi, Ra=Ra, Rb=Rb, err=err, psi=psi, er=er, Wt=Wt, Rh=Rh, tau=0.0, al=0.0, be=0.0, mis=0.0, pron=pron0, pen=pen)
        if Rh is not None:
            Dm = Nfa @ Rb.inverted() @ Rh @ Nh.inverted()
            tau, al, be = decompose(Dm, f_n, a_fl, a_rd, last.get('tau', 0.0))
            pron = s * tau + pron0
            pc = max(-R_['forearm']['sup'], min(R_['forearm']['pron'], pron)); tc = s * (pc - pron0)
            ac, bc = ellipse(al + fl0, be + dv0, R_['wrist']['ext'], R_['wrist']['flex'], R_['wrist']['ulnar'], R_['wrist']['radial'])   # 解剖角度里截
            ac, bc = ac - fl0, bc - dv0
            Dc = rot(f_n, tc) @ rot(a_fl, ac) @ rot(a_rd, bc)
            mis = angle_between(Dm, Dc)
            cost += W_MIS * mis * mis + W_COMF * ((al + fl0) ** 2 + (be + dv0) ** 2 + 0.25 * (pron * pron))
            out.update(tau=tc, al=ac, be=bc, mis=mis, pron=pc, Dc=Dc)
        return cost, out
    _, b = _swivel(evaluate, last.get('phi')) if search else evaluate(0.0)
    if b['Rh'] is not None and 'Dc' in last:   # 手腕每帧最多转 WRIST_SPEED（手的朝向跟不上时宁可慢一点对上杆，也不一帧甩过去）
        q0, q1 = last['Dc'], b['Dc'].to_quaternion(); a = q0.rotation_difference(q1).angle; a = min(a, 2 * math.pi - a)
        if a > WRIST_SPEED:
            Dc = q0.slerp(q1, WRIST_SPEED / a).to_matrix(); b['Dc'] = Dc
            Dm = Nfa @ b['Rb'].inverted() @ b['Rh'] @ Nh.inverted(); b['mis'] = angle_between(Dm, Dc)
            b['tau'], b['al'], b['be'] = decompose(Dc, f_n, a_fl, a_rd, b['tau'])
    LAST[key] = dict(phi=b['phi'], tau=b['tau'])
    if b['Rh'] is not None: LAST[key]['Dc'] = b['Dc'].to_quaternion()
    ua.matrix = m4(b['Ra'], S); upd()
    fa.matrix = m4(b['Rb'] @ rot(Y, share * b['tau']), ua.tail.copy()); upd()
    if b['Rh'] is None: hb.matrix_basis = Matrix.Identity(4)
    else: hb.matrix = m4(b['Rb'] @ Nfa_i @ b['Dc'] @ Nh, fa.tail.copy())
    upd()
    res = dict(err=b['err'], mis=math.degrees(b['mis']), pron=math.degrees(b['pron']), flex=math.degrees(b['al'] + fl0), dev=math.degrees(b['be'] + dv0),
               er=math.degrees(b['er']), elbow=math.degrees(b['psi']), swivel=math.degrees(b['phi']), pen=100 * b['pen'])
    if label or LABEL: _stat(rig, label or LABEL, k, res)
    return res

def _stat(rig, label, k, res):
    st = STATS.setdefault((rig.name, label, k), dict(n=0, mis=0.0, err=0.0, pen=0.0))
    st['n'] += 1; st['mis'] = max(st['mis'], res['mis']); st['err'] = max(st['err'], abs(res['err'])); st['pen'] = max(st['pen'], res.get('pen', 0.0))

def arm_swing(rig, k, d, bend, clear=True):
    """手臂自然摆：上臂从静止的方向最小转动到 d（肱骨不额外旋转），肘绕铰链屈 bend（弧度，0 = 伸直），手和前臂保持静止时的关系。
    clear：上臂、前臂贴进躯干（站姿身体的体积）的话，往外张开一点（每次 2°，最多 20°），垂着的手臂贴着身体侧面、不陷进去。"""
    ch = chain(rig, f'upper_arm.{k}', f'forearm.{k}', f'elbow.{k}')
    ua, fa, hb = P(rig, f'upper_arm.{k}'), P(rig, f'forearm.{k}'), P(rig, f'hand.{k}')
    for pb in (ua, fa, hb): pb.matrix_basis = Matrix.Identity(4)
    upd()
    cur = ua.matrix.to_3x3(); y = (cur @ Y).normalized(); S = ua.head.copy(); d = Vector(d).normalized()
    psi = max(-ROM['elbow']['hyper'], min(ROM['elbow']['flex'], bend))
    tor = torso_now(rig) if clear else None
    if tor:
        # 手臂靠近胸廓时，横切片会把上臂也算进躯干，导致手越推越远。
        # 只对自然摆臂限制胸廓宽度，肩关节间距跟着成人和小孩各自的骨架走。
        span = (rig.data.bones['upper_arm.L'].head_local - rig.data.bones['upper_arm.R'].head_local).length
        tor = [(c, w, f, up, min(a, .445 * span), b) for c, w, f, up, a, b in tor]
    fw = (P(rig, 'upper_chest').matrix.to_3x3() @ rest(rig, 'upper_chest').inverted()) @ X
    for i in range(11):
        Ra = y.rotation_difference(d).to_matrix() @ cur
        Rb = Ra @ rot(ch.ax, psi - ch.psi0) @ ch.Rrel
        if not tor: break
        E = S + (Ra @ Y) * ch.la; W = E + (Rb @ Y) * ch.lb
        pen = pen_depth(tor, [(S.lerp(E, f), 0.15 * ch.la) for f in (0.5, 0.75, 1.0)] + [(E.lerp(W, f), 0.13 * ch.lb) for f in (0.33, 0.66, 1.0)])
        if pen < 0.004: break
        d = rot(fw, side(k) * D(2)) @ d
    ua.matrix = m4(Ra, S); upd()
    fa.matrix = m4(Rb, ua.tail.copy()); upd()

# ---------- 腿 ----------
def leg(rig, k, At, pole, Rf=None, Rt=None, search=True, label=None):
    """At：踝关节目标；pole：膝大致朝哪（一个点）；Rf：脚骨目标朝向（3x3 骨架坐标；None = 脚和小腿保持站姿时的关系）；
    Rt：脚趾骨目标朝向（None = 跟着脚）。返回 dict(err, mis 脚的朝向截了多少度, knee 屈膝角, ...)。"""
    s = side(k); an = ANAT[rig.name]
    ch = chain(rig, f'thigh.{k}', f'shin.{k}', f'knee.{k}')
    th, sh, ft, tb = (P(rig, f'{n}.{k}') for n in ('thigh', 'shin', 'foot', 'toe'))
    S = th.head.copy()
    Nth, Nsh, Nft, Nto = ch.Na, ch.Nb, rest(rig, f'foot.{k}'), rest(rig, f'toe.{k}')
    Qhp_i = (P(rig, 'hips').matrix.to_3x3() @ rest(rig, 'hips').inverted()).inverted(); Nth_i, Nsh_i = Nth.inverted(), Nsh.inverted()
    t0, s_n = Nth @ Y, Nsh @ Y
    apf, fh = (Vector(v) for v in an[f'ankle.{k}'])
    R_ = ROM; lim_kn = (-R_['knee']['hyper'], R_['knee']['flex'])
    key = (rig.name, 'leg', k); last = LAST.get(key, {}) if IN_CLIP else {}
    fb = Vector((1.0, 0.1 * s, 0.0))
    def evaluate(phi):
        Ra, Rb, err, psi = ch.solve(S, At, _p_dir(S, At, pole, fb, phi), lim_kn)
        q = (Qhp_i @ Ra @ Nth_i).to_quaternion(); ir = s * twist(q, t0)
        v = Qhp_i @ (Ra @ Y); flex = math.atan2(v.x, -v.z); abd = math.atan2(s * v.y, math.hypot(v.x, v.z))
        cost = W_EXC * (exc(ir, -R_['hip']['er'], R_['hip']['ir']) ** 2 + exc(flex, -R_['hip']['ext'], R_['hip']['flex']) ** 2 +
                        exc(abd, -R_['hip']['add'], R_['hip']['abd']) ** 2) + W_PHI * phi * phi
        if 'phi' in last: cost += W_CONT * wrap(phi - last['phi']) ** 2
        out = dict(phi=phi, Ra=Ra, Rb=Rb, err=err, psi=psi, ir=ir, tib=0.0, tau=0.0, mis=0.0, al=0.0, be=0.0)
        if Rf is not None:
            Dm = Nsh @ Rb.inverted() @ Rf @ Nft.inverted()
            tau, al, be = decompose(Dm, s_n, apf, fh, last.get('tau', 0.0))
            tib_lim = R_['knee']['tib_rot'] * max(0.0, min(1.0, (psi - D(10)) / D(80)))   # 胫骨旋转：伸直时没有，屈到 90° 时约 ±30°
            tl = tib_lim + R_['ankle']['rot']
            tc = max(-tl, min(tl, tau))
            ac = max(-dorsi_lim(psi), min(R_['ankle']['plantar'], al))
            inv = -s * be; bc = -s * max(-R_['ankle']['ev'], min(R_['ankle']['inv'], inv))
            Dc = rot(s_n, tc) @ rot(apf, ac) @ rot(fh, bc)
            mis = angle_between(Dm, Dc)
            cost += W_MIS * mis * mis + W_COMF * (tau * tau + 0.3 * al * al + be * be)
            out.update(tau=tc, al=ac, be=bc, mis=mis, Dc=Dc, tib=max(-tib_lim, min(tib_lim, tc)))
        return cost, out
    _, b = _swivel(evaluate, last.get('phi')) if search else evaluate(0.0)
    LAST[key] = dict(phi=b['phi'], tau=b['tau'])
    th.matrix = m4(b['Ra'], S); upd()
    sh.matrix = m4(b['Rb'] @ rot(Y, b['tib']), th.tail.copy()); upd()
    if Rf is None: ft.matrix_basis = Matrix.Identity(4); upd(); Rfc = ft.matrix.to_3x3()
    else: Rfc = b['Rb'] @ Nsh_i @ b['Dc'] @ Nft; ft.matrix = m4(Rfc, sh.tail.copy()); upd()
    if Rt is None: tb.matrix_basis = Matrix.Identity(4)
    else:   # 跖趾关节只绕踝轴方向屈伸（伸 80、屈 35）
        Dt = Nft @ Rfc.inverted() @ Rt @ Nto.inverted(); a = twist(Dt.to_quaternion(), apf)
        a = max(-R_['mtp']['ext'], min(R_['mtp']['flex'], a))
        tb.matrix = m4(Rfc @ Nft.inverted() @ rot(apf, a) @ Nto, ft.tail.copy())
    upd()
    res = dict(err=b['err'], mis=math.degrees(b['mis']), knee=math.degrees(b['psi']), hip_ir=math.degrees(b['ir']), ankle=math.degrees(b['al']),
               inv=math.degrees(-s * b['be']), foot_rot=math.degrees(b['tau']), swivel=math.degrees(b['phi']))
    if label or LABEL: _stat(rig, 'leg ' + (label or LABEL), k, res)
    return res

def dorsi_lim(knee):
    """踝最多背屈多少（弧度）：伸膝 20°，屈膝 60° 以上（腓肠肌松弛、负重）38°。"""
    u = max(0.0, min(1.0, knee / D(60)))
    return ROM['ankle']['dorsi'] + u * (ROM['ankle']['dorsi_bent'] - ROM['ankle']['dorsi'])

def foot_pitch(rig, k, pitch, yaw=0.0):
    """脚骨朝向：站姿静止时的脚绕自己的横轴（水平、垂直于脚的长轴）转 pitch（>0 脚尖翘起），再绕竖轴转 yaw。"""
    fh = Vector(ANAT[rig.name][f'ankle.{k}'][1]); lat = Z.cross(fh).normalized()
    return rot(Z, yaw) @ rot(lat, -pitch) @ rest(rig, f'foot.{k}')

def toe_flat(rig, k, yaw=0.0):
    """脚趾平贴地面（站姿静止时的朝向，跟着绕竖轴转 yaw）。"""
    return rot(Z, yaw) @ rest(rig, f'toe.{k}')

# ---------- 锁骨（胸锁关节） ----------
def clavicle(rig, k, target, frac=0.28, lim=0.5):
    """肩胛和锁骨跟着手臂走（肩肱节律），按手臂指向（肩 → target，胸廓中立位坐标）连续算出来，截到胸锁关节的活动范围（抬 40、压 10、前后 25）：
    手臂抬过 30° 以后每抬 1°，锁骨抬 frac/2 度（举过头顶、frac 0.28 时约 21°）；往前够、往对侧够时前伸（前平举约 frac·60°），手往身后时后缩。
    手臂垂着时锁骨在中立位。lim 不用了（留着兼容）。"""
    s = side(k); cl, ua = P(rig, f'clavicle.{k}'), P(rig, f'upper_arm.{k}')
    Quc = P(rig, 'upper_chest').matrix.to_3x3() @ rest(rig, 'upper_chest').inverted()
    N = rest(rig, f'clavicle.{k}'); c0 = N @ Y
    v = Quc.inverted() @ (Vector(target) - ua.head)
    if v.length < 1e-6: return
    v.normalize()
    th = math.acos(max(-1.0, min(1.0, -v.z)))                                  # 0 = 垂着，π = 举过头顶
    d_el = 0.5 * frac * max(0.0, th - D(30))
    ch = chain(rig, f'upper_arm.{k}', f'forearm.{k}', f'elbow.{k}'); far = (Vector(target) - ua.head).length - 0.97 * (ch.la + ch.lb)
    if far > 0 and th < D(60): d_el -= min(ROM['sc']['depr'], far / 0.15)            # 手往下够不着：肩往下沉（锁骨压低，最多 10°）
    d_pr = frac * (D(60) * v.x + D(40) * max(0.0, -s * v.y))                   # 往前（+x）、往对侧（-s·y）前伸；往后（-x）后缩
    el0, pr0 = math.asin(max(-1, min(1, c0.z))), math.atan2(c0.x, s * c0.y)
    el = el0 + max(-ROM['sc']['depr'], min(ROM['sc']['elev'], d_el))
    pr = pr0 + max(-ROM['sc']['retr'], min(ROM['sc']['protr'], d_pr))
    cn = Vector((math.cos(el) * math.sin(pr), s * math.cos(el) * math.cos(pr), math.sin(el)))
    Rn = c0.rotation_difference(cn).to_matrix() @ N                       # 从中立位最小转动过去（锁骨自身不额外旋转）
    cl.matrix = m4(Quc @ Rn, cl.head.copy()); upd()
