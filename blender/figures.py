# 人物：桨手、鼓手、舵手。身体是写实解剖模型（见 realhuman.py / anatomy.py），各自一副骨架（含 15 节手指）。
# 动作片段（网页里用 AnimationMixer 按名字取，时间由网页按节拍/划桨进度设定）：
#   Rower.Row    一桨的完整循环：0 = 入水（前倾的桨插下去），0.08 埋桨、桨杆竖直，0.2 边拉边坐直，0.3 到胯边，0.38 出水，之后低桨回桨、转体前伸
#   Rower.Ready  前伸预备（A 字架）   Rower.Idle  桨横在腿上歇着   Rower.Win  双手举桨欢呼
#   Drummer.Drum 两拍一循环：左槌在 0 落鼓、右槌在一半处落鼓   Drummer.Idle   Drummer.Win
#   Steersman.Steer  掌舵摇摆循环
# 划桨技术按龙舟教练的分解（坐在外侧、臀贴船舷、外侧腿前蹬、内侧腿收在座下；
# 前伸时从髋部前倾并转体、胸口朝向同伴，下手臂伸直与水面平行，上手在额头前上方；
# 入水后上手往前下压，桨竖直时坐直往后拉，桨到胯部出水，回桨时桨叶贴着水面）。
# 队色材质：TeamMain（抹额、发带、腰带、桨上色带）。人物面朝 +X，原点在坐面（舵手在脚底）。
import bpy, bmesh, math
from mathutils import Vector, Matrix, Quaternion
from lib import *
import realhuman as H
import limbs as L
from realhuman import P, upd, rot_about, aim, two_bone, reset

WATER = -0.12           # 水面相对桨手坐面的高度（网页里船身压在水下 0.1）
FLOOR = -0.235          # 外侧脚踩的船底相对坐面（圆底船，各座位 -0.21…-0.27 之间取中）
FLOOR_IN = -0.25        # 内侧脚收在座下，踮着脚尖
FLOOR_D = -0.23         # 鼓手脚下
ANKLE = 0.085           # 踝关节离脚底
PADL = 1.17             # 桨：T 形握把中心到桨尖（全长约 1.22 m，桨叶 0.47 m）
SPREAD = 0.60           # 两手间距：下手握在桨叶上方 1–1.5 个手宽（桨叶根在 0.70 处）
FPS = 24
DECIMATE = 0.35         # 成品网格按边塌缩减到 35%（先减平坦处，脸和手的起伏保留）；GTX 1650 上 12 个人物 + 倒影 + 阴影要守住高画质
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

def frame(o, ydir, fwd=X):
    y = ydir.normalized(); x = (fwd - y * fwd.dot(y)).normalized(); z = x.cross(y)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = o; return M

def place(rig, bone, rest, G, tipdir, fwd=X):
    """道具骨头：rest=(握点, 朝向)；把握点放到 G、杆指向 tipdir。返回道具从静止到当前的变换。"""
    D = frame(G, tipdir, fwd) @ frame(*rest).inverted()
    pb = P(rig, bone); pb.matrix = D @ pb.bone.matrix_local; upd()
    return D

def attach(rig, bone, name, pos):
    """挂在骨头上的空物体（网页里取它的世界坐标，比如桨叶中心）。骨头子物体以骨尾为原点。"""
    e = empty(name); e.parent = rig; e.parent_type = 'BONE'; e.parent_bone = bone
    b = rig.data.bones[bone]; e.matrix_parent_inverse = Matrix.Identity(4)
    e.matrix_basis = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ Matrix.Translation(pos)
    return e

def cyc(s, K):
    """周期 Catmull-Rom：K=[(s, (值...)), ...]，s∈[0,1) 递增，返回插值后的元组。"""
    n = len(K); s %= 1.0
    i = max(k for k in range(n) if K[k][0] <= s) if s >= K[0][0] else -1
    def at(j): sj, v = K[j % n]; return sj + (j // n), v
    (s0, v0), (s1, v1), (s2, v2), (s3, v3) = at(i - 1), at(i), at(i + 1), at(i + 2)
    h = s2 - s1; u = (s - s1) / h; u2 = u * u; u3 = u2 * u
    out = []
    for a, b, c, d in zip(v0, v1, v2, v3):
        m1 = (c - a) / (s2 - s0) * h; m2 = (d - b) / (s3 - s1) * h
        out.append((2 * u3 - 3 * u2 + 1) * b + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * c + (u3 - u2) * m2)
    return out

def shaft_dir(pitch, roll):
    """桨杆朝上的方向：pitch>0 上端往前倒（桨叶在后），roll>0 上端往船内（+Y）。"""
    return Vector((math.sin(pitch) * math.cos(roll), math.sin(roll), math.cos(pitch) * math.cos(roll))).normalized()

# ---------- 道具 ----------
def paddle(M, G0):
    """竖直桨，T 形握把中心在 G0、横杆沿 Y；叶面朝 ±X。"""
    th = G0 - Vector((0, 0, PADL - 0.47)); tip = G0 - Vector((0, 0, PADL))
    parts = [tube('Grip', [G0 + Vector((0, -0.065, 0)), G0 + Vector((0, 0.065, 0))], 0.017, 0.017, M['wood'], sides=10, n=2),
             tube('GripNeck', [G0, G0 - Vector((0, 0, 0.07))], 0.02, 0.016, M['wood'], sides=10, n=2),
             tube('Shaft', [G0 - Vector((0, 0, 0.06)), th + Vector((0, 0, 0.03))], 0.016, 0.018, M['wood'], sides=12, n=2)]
    path = [th.lerp(tip, k / 9) for k in range(10)]
    radii = [0.02, 0.05, 0.075, 0.087, 0.09, 0.09, 0.088, 0.082, 0.066, 0.03]
    bm = bmesh.new(); sweep(bm, path, radii, sides=16, squash=(0.075, 1.0), up_hint=(1, 0, 0))
    parts.append(mesh_obj('Blade', bm, M['wood'], sharp=0))
    for z, mm, r in ((0.0, M['team'], 0.021), (0.07, M['gold'], 0.02)):
        parts.append(cyl('Band', r, 0.03, th + Vector((0, 0, 0.05 + z)), mm, sides=12))
    bm = bmesh.new(); sweep(bm, [th.lerp(tip, 0.35 + 0.08 * k) for k in range(5)], [0.07, 0.078, 0.08, 0.078, 0.07], sides=14, squash=(0.085, 1.0), up_hint=(1, 0, 0))
    parts.append(mesh_obj('BladeMark', bm, M['team'], sharp=0))
    for side in (-1,1):
        for i in range(3):
            z = .185 + .042*i
            chevron = [th + Vector((side*x, y, -z-dz)) for x,y,dz in ((.005,-.062,0),(.007,0,.031),(.005,.062,0))]
            parts.append(tube('BladeInlay', chevron, .003, .003, M['gold'], sides=5, n=1))
    for i in range(6):
        parts.append(cyl('GripWrap', .018, .009, G0-Vector((0,0,.08+i*.011)), M['team'], sides=12))
    return parts

STICK_R = 0.0136   # 鼓槌在握处的半径
DRUM_GRIP = dict(r=STICK_R, diag=1.35)   # 鼓槌斜握：从掌根斜到虎口，几乎顺着手（和手的方向差约 13°）；打鼓时掌心朝下，见 drummer()
def stick(M, G0, d0, L=0.42):
    tip = G0 + d0 * L
    bands = [tube('StickBinding', [G0+d0*t, G0+d0*(t+.009)], .0145, .0145, M[key], sides=12, n=1)
             for t,key in ((.075,'gold'),(.09,'team'),(.105,'gold'),(L-.041,'gold'))]
    return bands + [tube('Stick', [G0 - d0 * 0.06, tip], 0.014, 0.011, M['wood'], sides=10, n=2), sphere('StickTip', 0.026, tip, M['team'], seg=12, rings=8)]

def oar(M, G0, tip):
    d = (tip - G0).normalized(); th = tip - d * 0.75
    parts = [tube('OarShaft', [G0, th], 0.022, 0.026, M['wood'], sides=12, n=2)]
    bm = bmesh.new(); sweep(bm, [th.lerp(tip, k / 7) for k in range(8)], [0.03, 0.08, 0.11, 0.12, 0.12, 0.115, 0.1, 0.05], sides=12, squash=(1.0, 0.1), up_hint=(0, 0, 1))
    parts.append(mesh_obj('OarBlade', bm, M['wood'], sharp=0))
    for distance in (.015,.044,.073,.18):
        start = th - d*distance
        parts.append(tube('Ferrule', [start, start-d*.015], .028, .028, M['gold'], sides=12, n=1))
    parts.append(cyl('OarBand', 0.03, 0.05, G0 + d * 0.08, M['team'], sides=10, rot=Vector((0, 0, 1)).rotation_difference(d).to_euler()))
    return parts

# ---------- 手：握杆 ----------
HANDS = {}   # 每副骨架的静止手部几何：{rig名: {k: dict(h, w, n, C, A)}}，骨架坐标

def hand_setup(rig, G):
    """静止姿势里每只手的握杆几何：手掌法线 n、桡侧方向 w、沿手方向 h；握心 C 在掌指关节近侧、离手骨 2.8 cm 的掌侧；
    握杆轴 A 从小鱼际斜向食指根（偏 15°）。"""
    out = {}
    for k in 'LR':
        b = rig.data.bones[f'hand.{k}']; W = b.head_local.copy(); L = b.length
        h, w, n = G['palm_h' + k].normalized(), G['palm_w' + k].normalized(), G['palm_n' + k].normalized()
        C = W + h * (0.84 * L) + n * 0.03
        A = (w * math.cos(0.26) + h * math.sin(0.26)).normalized()
        # 拇指掌指、指间关节的屈曲轴（固定在拇指上，铰链）：拇指指向 × 指向掌心中点，转正角 = 往掌心弯
        t1, t2 = rig.data.bones[f'thumb.02.{k}'], rig.data.bones[f'thumb.03.{k}']
        td = (t2.tail_local - t1.head_local).normalized(); pc = W + h * (0.6 * L) + n * 0.02
        tax = td.cross((pc - t1.head_local).normalized()).normalized()
        out[k] = dict(h=h, w=w, n=n, C=C, A=A, W=W, L=L, tax=tax)
    HANDS[rig.name] = out

FINGER_R = (0.0085, 0.0075, 0.0065)   # 近、中、远节指骨中心到掌侧皮肤（指头厚度的一半）
GRIP_H, PALM_SKIN = 0.78, 0.010        # 握杆：杆横在掌骨 78% 处（掌指关节近侧约 2 cm，近节指骨卷过来能绕到杆前），掌骨中线到这里的掌心皮肤 1 cm
FINGER_MAX = tuple(math.radians(a) for a in (90, 105, 80))   # 四指各节最多屈多少（掌指、近节指间、远节指间；anatomy.ROM）

def _touch(H, T, rax, line, R, lim):
    """这一节指骨绕 rax（过 H）往里卷，卷到第一次碰到杆（离杆轴 R）为止；碰不到就卷到 lim。rax=None：朝着杆的方向卷（拇指）。"""
    Cp, ax = line
    if rax is None:
        v = H - Cp; q = Cp + ax * v.dot(ax); rax = (T - H).normalized().cross((q - H).normalized())
        if rax.length < 1e-6: return 0.0, Vector((1, 0, 0))
        rax.normalize()
    def dist(t):
        Tt = H + Matrix.Rotation(t, 3, rax) @ (T - H); best = 9.0
        for j in range(1, 6):
            v = H.lerp(Tt, j / 5) - Cp; best = min(best, (v - ax * v.dot(ax)).length)
        return best
    n = 48
    for j in range(1, n + 1):
        if dist(lim * j / n) <= R: return lim * (j - 0.5) / n, rax
    return lim, rax

def finger_curl(rig, k, amt=1.0, r=0.017, line=None):
    """手指绕横轴往掌心卷：先算出当前手掌法线，每节绕 (指节方向 × 法线) 转。
    line=(点, 方向)：握着这根半径 r 的杆，每节卷到指腹贴住杆面为止（不穿进去、也不空握）；否则按固定角度。"""
    hb = P(rig, f'hand.{k}'); Rc = hb.matrix.to_3x3() @ hb.bone.matrix_local.to_3x3().inverted()
    n = (Rc @ HANDS[rig.name][k]['n']).normalized()
    if line is not None: line = (Vector(line[0]), Vector(line[1]).normalized())
    base = {'index': (1.05, 1.45, 0.85), 'middle': (1.12, 1.5, 0.85), 'ring': (1.2, 1.5, 0.85), 'pinky': (1.3, 1.45, 0.8)}
    amt = max(0.0, min(1.0, amt))
    for f, angs in base.items():
        # 屈曲轴整根手指共用：用伸直时的指向（投到掌面上）× 掌心法线。若每节用当前指向，弯过 90° 后轴会翻向，末节反而往外翘
        pb = P(rig, f'{f}.01.{k}'); d0 = pb.tail - pb.head; d0 = (d0 - n * d0.dot(n)).normalized(); rax = d0.cross(n).normalized()
        for i, a in enumerate(angs):
            pb = P(rig, f'{f}.0{i + 1}.{k}'); H, T = pb.head.copy(), pb.tail.copy()
            cap = math.radians(L.A.ROM['mcp']['flex_pinky']) if f == 'pinky' and i == 0 else FINGER_MAX[i]   # 掌指 90°（小指 95°）、近节指间 105°、远节指间 80°
            ang = min(a, cap) * amt if line is None else _touch(H, T, rax, line, r + FINGER_R[i], min(a * 1.35, cap))[0] * amt
            rot_about(pb, H, rax, ang)
    # 拇指：掌骨向掌心对掌（腕掌关节：屈 20°、旋前 26°），掌指、指间关节绕拇指自己的屈曲轴弯（铰链，不往侧面拐、不反弓），
    # 握杆时弯到指腹贴住杆为止（掌指最多 55°、指间最多 80°）
    pb = P(rig, f'thumb.01.{k}'); d = (pb.tail - pb.head).normalized()
    rot_about(pb, pb.head.copy(), d.cross(n), 0.35 * amt)
    rot_about(pb, pb.head.copy(), (Rc @ HANDS[rig.name][k]['h']).normalized(), -0.45 * amt * (1 if k == 'L' else -1))
    t1 = P(rig, f'thumb.01.{k}'); R1 = t1.matrix.to_3x3() @ t1.bone.matrix_local.to_3x3().inverted()
    tax = (R1 @ HANDS[rig.name][k]['tax']).normalized()
    for i, a, cap in ((2, 0.45, math.radians(55)), (3, 0.6, math.radians(80))):
        pb = P(rig, f'thumb.0{i}.{k}'); H, T = pb.head.copy(), pb.tail.copy()
        ang = a * amt if line is None else _touch(H, T, tax, line, r + 0.009, cap)[0] * amt
        rot_about(pb, H, tax, ang)

def clavicle_follow(rig, k, target, frac=0.28, lim=0.5):
    """肩胛和锁骨跟着手臂走（肩肱节律：手臂抬 3 份，肩胛转 1 份），截在胸锁关节的活动范围里（limbs.clavicle）。"""
    L.clavicle(rig, k, target, frac, lim)

def twist_share(rig, k, frac=0.5):
    """前臂旋前/旋后：手相对前臂绕长轴的扭转，一半交给前臂（真人是桡骨绕尺骨转，扭转分布在整段前臂上）。
    手的位置朝向不变，只是手腕处皮肤不再拧成一个细颈。"""
    hb, fa = P(rig, f'hand.{k}'), P(rig, f'forearm.{k}')
    q = hb.matrix_basis.to_quaternion(); ang = 2 * math.atan2(q.y, q.w)   # 绕手骨自身 Y 轴（≈前臂长轴）的扭转
    if ang > math.pi: ang -= 2 * math.pi
    if ang < -math.pi: ang += 2 * math.pi
    if abs(ang) < 1e-3: return
    Mh = hb.matrix.copy()
    rot_about(fa, fa.head.copy(), (fa.tail - fa.head).normalized(), ang * frac)
    hb.matrix = Mh; upd()

LAST_ARM = {}   # 侧 -> 最近一次 grip 的手臂解（limbs.arm 的返回值：旋前、肩外旋、腕屈伸……），试姿势时拿来看关节角
def grip(rig, k, C, axis, pole, curl=1.0, follow=0.28, r=0.016, palm=None, diag=0.26, label=None, phi_max=None):
    """手握在 C 处、握杆轴 axis（指向拇指一侧）、杆半径 r；绕杆的转角让手顺着前臂（腕少弯）。
    palm：指定掌心朝向（绕杆的转角由它定，不看前臂）；diag：杆在掌中斜过去的角度（0 = 横握，桨 15°；鼓槌斜握，从掌根到虎口）。
    杆贴着掌心：杆轴离掌骨中线 PALM_SKIN + r。手臂按真人关节摆（limbs.arm：肘是铰链、旋前旋后、腕两个自由度、都在活动范围里），
    实在够不到这个握法就截到范围边上，这时手和杆差一点。返回 (握点离杆多远 m, 手的朝向截了多少度)。"""
    Hd = HANDS[rig.name][k]; hb, ua, fa = P(rig, f'hand.{k}'), P(rig, f'upper_arm.{k}'), P(rig, f'forearm.{k}')
    for n in (f'clavicle.{k}', f'upper_arm.{k}', f'forearm.{k}', f'hand.{k}'): P(rig, n).matrix_basis = Matrix.Identity(4)
    upd()
    C = Vector(C); axis = Vector(axis).normalized()
    if follow: clavicle_follow(rig, k, C, follow)
    Cr = Hd['W'] + Hd['h'] * (GRIP_H * Hd['L']) + Hd['n'] * (PALM_SKIN + r)
    a0 = (Hd['w'] * math.cos(diag) + Hd['h'] * math.sin(diag)).normalized(); h0 = (Hd['h'] - a0 * a0.dot(Hd['h'])).normalized()
    side = 1.0 if a0.cross(h0).dot(Hd['n']) > 0 else -1.0     # 左右手镜像：a×h 是掌心还是手背
    F0 = Matrix((a0, h0, a0.cross(h0))).transposed(); H0 = hb.bone.matrix_local.to_3x3()
    def hand_for(E):
        if palm is not None:
            pn = Vector(palm); pn = (pn - axis * pn.dot(axis)).normalized(); hp = (pn.cross(axis) * side).normalized()
        else:
            hp = C - (E if E is not None else ua.head); hp = (hp - axis * hp.dot(axis)).normalized()
        F1 = Matrix((axis, hp, axis.cross(hp))).transposed(); Rw = F1 @ F0.transposed()
        return C - Rw @ (Cr - Hd['W']), Rw @ H0
    res = L.arm(rig, k, hand_for, pole, iters=1 if palm is not None else 3, label=label, phi_max=phi_max); LAST_ARM[k] = res
    for pb in rig.pose.bones:
        if pb.name.endswith('.' + k) and pb.name.split('.')[0] in ('index', 'middle', 'ring', 'pinky', 'thumb'): pb.matrix_basis = Matrix.Identity(4)
    upd()
    Mh = hb.matrix @ hb.bone.matrix_local.inverted(); Ca = Mh @ Cr; Aa = (Mh.to_3x3() @ a0).normalized()
    finger_curl(rig, k, curl, r=r, line=(Ca, Aa))             # 手指按手里那根杆（手真正握的位置）卷，手没完全够到时也不会一下张开
    return max(abs(res['err']), (Ca - C).length), res['mis']

# ---------- 躯干 ----------
def body_axes(rig):
    """人自己的前、左、上（整个人绕脚下转过 yaw 时跟着转）：取 root 骨头现在的朝向。"""
    pb = P(rig, 'root'); R = pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()
    return (R @ X).normalized(), (R @ Y).normalized(), (R @ Z).normalized()

def torso(rig, lean, twist=0.0, side=0.0, head_keep=0.7, look=0.8):
    """lean<0 前倾（总角度，弧度）：髋部前倾 45%（坐骨上滚、大腿不动）、腰椎 30%、胸椎 25%；
    twist>0 右肩往前（胸口转向左/船内），主要在胸椎；side<0 往右侧倾；头部回正，眼睛一直看前方。
    前、左、上按人自己的方向（body_axes），转过身也是往自己前面弯。"""
    bx, by, bz = body_axes(rig)
    legs = {n: P(rig, n).matrix.copy() for n in ('thigh.L', 'thigh.R')}
    pb = P(rig, 'hips'); rot_about(pb, pb.head.copy(), by, -lean * 0.45)
    if side: rot_about(pb, pb.head.copy(), bx, -side * 0.5)
    for n, M in legs.items(): P(rig, n).matrix = M
    upd()
    for n, f, tf in (('spine', 0.3, 0.2), ('chest', 0.15, 0.4), ('upper_chest', 0.1, 0.4)):
        pb = P(rig, n); rot_about(pb, pb.head.copy(), by, -lean * f)
        if twist: rot_about(pb, pb.head.copy(), (pb.tail - pb.head).normalized(), twist * tf)
        if side: rot_about(pb, pb.head.copy(), bx, -side * 0.5 * f / 0.55)
    for n, f in (('neck', 0.45), ('head', 0.55)):
        pb = P(rig, n); rot_about(pb, pb.head.copy(), by, lean * head_keep * f)
        if twist: rot_about(pb, pb.head.copy(), bz, -twist * look * f)

# ---------- 腿与骨盆 ----------
def feet_of(rig):
    """静止（刚建好）时脚踩的位置：{k: (踝, 膝, 脚骨矩阵)}。"""
    return {k: (P(rig, f'shin.{k}').tail.copy(), P(rig, f'shin.{k}').head.copy(), P(rig, f'foot.{k}').matrix.copy()) for k in 'LR'}

def pelvis(rig, feet, dx=0.0, dz=0.0, yaw=0.0):
    """骨盆挪 (dx, dz)、绕竖轴转 yaw（上身跟着走），两脚留在原地：髋、膝（铰链）、踝自己转（limbs.leg）。在 torso 之后、握道具之前调。"""
    hb = P(rig, 'hips')
    if yaw: rot_about(hb, hb.head.copy(), Z, yaw)
    Mh = hb.matrix.copy(); Mh.translation += Vector((dx, 0, dz)); hb.matrix = Mh; upd()
    for k, (an, kn, Mf) in feet.items():
        th = P(rig, f'thigh.{k}'); mid = (th.head + an) / 2; out = kn - mid
        L.leg(rig, k, an, kn + out.normalized() * 0.3, Rf=Mf.to_3x3(), Rt=P(rig, f'toe.{k}').bone.matrix_local.to_3x3())

def look_at(rig, yaw=0.0, down=0.0):
    """转头：yaw>0 往左，down>0 低头。颈 40%、头 60%。"""
    bx, by, bz = body_axes(rig)
    for n, f in (('neck', 0.4), ('head', 0.6)):
        pb = P(rig, n)
        if yaw: rot_about(pb, pb.head.copy(), bz, yaw * f)
        if down: rot_about(pb, pb.head.copy(), by, down * f)

# 划桨时骨盆前后（米）：前伸时臀往前收、膝屈起来，入水后外侧腿往踏板上蹬、把臀送回来
LEG_KEYS = [(0.00, (0.038,)), (0.08, (0.031,)), (0.20, (0.000,)), (0.30, (-0.028,)), (0.38, (-0.035,)), (0.50, (-0.012,)), (0.66, (0.016,)), (0.84, (0.040,))]
# 歇着的 12 秒：(转头, 低头, 前倾, 转体, 骨盆前后)。看水里、转头和同伴说话、坐直看岸上、往前趴一点
IDLE_KEYS = [(0.00, (0.00, 0.06, -0.12, 0.00, 0.000)), (0.14, (-0.36, 0.18, -0.16, -0.07, 0.015)), (0.28, (-0.33, 0.13, -0.15, -0.07, 0.015)),
             (0.42, (0.48, 0.02, -0.08, 0.14, -0.010)), (0.56, (0.50, 0.01, -0.07, 0.15, -0.015)), (0.70, (-0.15, -0.07, -0.04, -0.04, -0.030)),
             (0.84, (0.12, 0.11, -0.18, 0.04, 0.030))]
def breath(s, n=1): return 0.5 - 0.5 * math.cos(2 * math.pi * n * s)   # 0 呼尽 … 1 吸满

# ---------- 组装 ----------
def person(name, M, legs=None, stand=False, extra=(), props=(), hat=False):
    """legs: 坐姿时 {k: (膝的弯向, 踝目标, 脚尖下垂)}，坐标相对坐面（x 相对骨盆）；extra/props：道具骨头和挂在上面的网格（最终坐标）。"""
    body, eyes, J, s = H.reference(); G = H.joints(body, J)
    rig = H.make_rig(name + 'Rig', G); H.heat_weights(body, rig); H.fix_head_weights(body, G)
    L.torso_profile(rig, H.body_pts(body))           # 躯干、头的体积：摆手臂时不让它穿进身体
    pel = G['pelvis'].copy()
    if legs:
        seat0 = Vector((pel.x, 0.0, G['ischium'].z - 0.02))                      # 坐骨结节下面压扁后约 2 cm 软组织
        H.seat_legs(rig, G, {k: (seat0 + Vector(kn), seat0 + Vector(an), dr) for k, (kn, an, dr) in legs.items()}); H.bake_rest(body, rig)
        import numpy as np
        B = H.body_pts(body); m = (abs(B[:, 0] - pel.x) < 0.12) & (abs(B[:, 1]) < 0.15) & (B[:, 2] < pel.z) & (B[:, 2] > G['ischium'].z - 0.08)   # 只看臀部，别把收在座下的脚算进去
        seat = Vector((pel.x, 0.0, max(seat0.z, float(B[m][:, 2].min()) + 0.015)))   # 臀下网格最多陷进坐板 1.5 cm
        print(f'SEAT {name}: hip joint {pel.z - seat.z:.3f} above seat, ischium {G["ischium"].z - seat.z:.3f}, mesh bottom {float(B[m][:, 2].min()) - seat.z:+.3f}, estimate off by {seat.z - seat0.z:+.3f}')
    else:
        seat = Vector((pel.x, 0.0, 0.0))
    H.shift(rig, [body] + eyes, -seat)
    G = {k: (v - seat if not k.startswith('palm') else v) for k, v in G.items()}
    if legs: H.squash_seat(body)
    body.data.materials.clear(); body.data.materials.append(M['skin'])
    body.data.polygons.foreach_set('material_index', [0] * len(body.data.polygons)); H.sculpt_face(body, eyes)
    parts = H.dress(body, rig, G, M) + H.head_parts(body, rig, G, eyes, M, hat=hat)
    for o in parts:
        if o.name.startswith(('Bun', 'Headband', 'BandTail', 'Brow', 'Hat', 'GEO-body')): H.rigid(o, rig, 'head')
    if extra:
        H.select_only([rig], rig); bpy.ops.object.mode_set(mode='EDIT')
        for n, h, t, *par in extra:
            b = rig.data.edit_bones.new(n); b.head, b.tail = Vector(h), Vector(t); b.parent = rig.data.edit_bones[par[0] if par else 'root']; b.use_deform = True
        bpy.ops.object.mode_set(mode='OBJECT')
    for bone, objs in props:
        for o in objs: H.rigid(o, rig, bone)
        parts += objs
    swing(rig, parts)
    hand_setup(rig, G)
    lods(rig, [body] + parts, name)
    H.keep_face_loops(body, eyes, 1)                 # 完整档：脸退一级细分（第 1 级），保留眼周、口周的环形布线，减面不碰
    ob = H.finish(rig, [body] + parts, name, DECIMATE)
    print(f'FIGURE {name}: {len(ob.data.vertices)} verts, {len(ob.data.polygons)} faces')
    return rig, ob, G

# 远一点的两档精度，同一副骨架（网页按离镜头远近换；Lo 也拿来投影子、画水里的倒影）：
#   档: (减面比例, 每块至少留几个点, 多少点以上才减, 整个人最多多少三角形, 头发往外再让多少)
LODS = {'Mid': (0.06, 200, 600, 26000, 0.001), 'Lo': (0.016, 60, 200, 7000, 0.0022)}
def swing(rig, parts):
    """抹额后面两条飘带（BandTail）、腰带前面两个垂头（SashEnd）：各加两节骨头（band0a→band0b、sash1a→sash1b……），
    网格按沿着它从上到下的位置分给这两节。网页上用弹簧骨（three-vrm-springbone）让它们跟着划桨、船的一窜一停甩起来、垂下去。"""
    import numpy as np
    chains = []
    for o in parts:
        kind = 'band' if o.name.startswith('BandTail') else 'sash' if o.name.startswith('SashEnd') else None
        if not kind: continue
        Pw = np.array([tuple(o.matrix_world @ v.co) for v in o.data.vertices]); z0, z1 = Pw[:, 2].max(), Pw[:, 2].min()
        t = (z0 - Pw[:, 2]) / max(1e-6, z0 - z1)                       # 从上（结那头）到下 0..1
        top, mid, bot = (Pw[np.abs(t - c) < 0.1].mean(0) for c in (0.03, 0.5, 0.97))
        i = sum(1 for c in chains if c[0] == kind)
        chains.append((kind, i, o, t, Vector(top), Vector(mid), Vector(bot)))
    if not chains: return
    H.select_only([rig], rig); bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
    for kind, i, o, t, top, mid, bot in chains:
        a = eb.new(f'{kind}{i}a'); a.head, a.tail = top, mid; a.parent = eb['head' if kind == 'band' else 'spine']; a.use_deform = True
        b = eb.new(f'{kind}{i}b'); b.head, b.tail = mid, bot; b.parent = a; b.use_connect = True; b.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    for kind, i, o, t, *_ in chains:
        for g in list(o.vertex_groups): o.vertex_groups.remove(g)
        ga, gb = o.vertex_groups.new(name=f'{kind}{i}a'), o.vertex_groups.new(name=f'{kind}{i}b')
        for v, u in zip(o.data.vertices, t):
            wb = float(min(1.0, max(0.0, (u - 0.38) / 0.24))); wb = wb * wb * (3 - 2 * wb)
            if wb < 1: ga.add([v.index], 1 - wb, 'REPLACE')
            if wb > 0: gb.add([v.index], wb, 'REPLACE')
    print(f'SWING {rig.name}: ' + ', '.join(f'{k}{i}' for k, i, *_ in chains))

def lods(rig, parts, name):
    import crowd as C                                # 低精度档的头发处理和人群共用（crowd.bury_scalp）
    out = []
    for suf, (ratio, floor, nmin, cap, grow) in LODS.items():
        ps = [C.dup(o) for o in parts]
        for o in ps:                                 # 蒙皮修改器先摘掉（decimate 会把所有修改器应用掉），finish 再挂回去
            for m in [m for m in o.modifiers if m.type == 'ARMATURE']: o.modifiers.remove(m)
        C.bury_scalp(ps, grow)
        for o in ps:                                 # 眼球在 Mid 不减（还看得见高光），Lo 一起减
            n = len(o.data.vertices)
            if n > nmin and (suf == 'Lo' or '.eye.' not in o.name): decimate(o, max(ratio, floor / n))
        ob = H.finish(rig, ps, name + suf, 1.0)
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        if tris > cap * 1.05:
            ob.modifiers.remove(ob.modifiers['rig']); decimate(ob, cap / tris)
            md = ob.modifiers.new('rig', 'ARMATURE'); md.object = rig
        print(f'LOD {name}{suf}: {len(ob.data.vertices)} verts, {sum(len(p.vertices) - 2 for p in ob.data.polygons)} tris')
        out.append(ob)
    return out

# 一桨的关键姿势（桨在右舷 -Y：左手握 T 柄在上，右手在下）
#   (s, (前倾, 转体, 侧倾, 上手 x, y, z, pitch, roll, 头前探, 头歪向水面, 低头))
#   前倾/转体/侧倾单位弧度；pitch<0 桨叶在前；roll>0 桨杆上端往船内斜（桨叶在船外）。
#   上手握 T 柄横杆（拇指朝船外、手顺着前臂），下手锤式握杆；两只手臂都按真人关节解（limbs.arm：肘是铰链，肩、前臂旋前旋后、
#   腕都在活动范围里），肘朝外下，由解算器在活动范围里、手臂不碰头身的前提下选。
#   这些数在真实网格上优化过（blender/limbs.py 的解算器）：桨尖轨迹（入水深度、前后位置）照原来的划法不动，只让桨杆绕桨尖转，
#   找两只手都握得顺（手和握把的朝向差 ≤ 3°、关节不超范围）、上手和手臂离头颈身体不碰、桨杆过船舷时在船外（离坐线 ≥ 0.31 m，
#   船壳最宽处 0.29 m）的那个角度。结果是桨杆上端比原来往前、往船内多倾一点（上手在脸前更远处，不再贴着额头）。
ROW_KEYS = [
    (0.0, (-0.633, 0.397, -0.214, 0.625, -0.059, 0.899, -0.326, 0.294, -0.05, -0.002, -0.003)),  # 入水：桨前倾插进水里，身体前倾、转体，上手在额头前上方
    (0.08, (-0.632, 0.213, -0.235, 0.76, -0.129, 0.73, 0.106, 0.317, -0.083, -0.097, 0.001)),  # 埋桨：上手往前下压，桨杆竖直，桨叶没入水中
    (0.135, (-0.563, 0.24, -0.25, 0.719, -0.132, 0.671, 0.216, 0.331, -0.062, 0.006, 0.014)),  # 压到底：上手臂平举在脸前
    (0.2, (-0.473, 0.182, -0.246, 0.709, -0.139, 0.648, 0.312, 0.286, -0.053, 0.0, -0.011)),  # 拉桨：两臂伸直，开始回转、坐直
    (0.3, (-0.219, 0.063, -0.118, 0.592, -0.172, 0.676, 0.426, 0.213, -0.05, 0.0, 0.0)),  # 拉到胯边
    (0.38, (-0.139, 0.001, -0.098, 0.522, -0.046, 0.753, 0.476, 0.529, -0.05, 0.0, 0.0)),  # 出水：上手提到脸前，桨叶往外侧翻出水面
    (0.44, (-0.402, 0.14, -0.156, 0.566, -0.018, 0.904, 0.339, 0.536, -0.052, 0.0, 0.0)),  # 出水后：上手继续往上提
    (0.5, (-0.365, 0.12, -0.16, 0.535, -0.024, 1.0, -0.002, 0.44, -0.05, 0.0, 0.002)),  # 回桨：桨叶贴着水面往前摆，上手举到额头前上方
    (0.66, (-0.427, 0.327, -0.169, 0.477, -0.072, 1.005, -0.45, 0.231, -0.05, 0.0, 0.001)),  # 边转体边前倾
    (0.84, (-0.64, 0.487, -0.239, 0.541, 0.047, 0.922, -0.565, 0.366, -0.05, 0.0, 0.0)),  # 前伸 A 字架：桨叶离水面约 10 cm
]
READY_S = 0.9

def poles(rig):
    """肘的弯向：上手肘朝外下（掌心压在 T 柄上时前臂才不用旋前过头），下手肘朝后下（几乎伸直）。解算器在这附近按活动范围、手臂不碰头和身体找。"""
    return {'L': lambda: P(rig, 'upper_arm.L').head + Vector((0.05, 0.45, -0.3)), 'R': lambda: P(rig, 'upper_arm.R').head + Vector((-0.3, -0.25, -0.35))}

def head_room(rig, pro, lat, flex):
    """给上手臂让路：pro 头往前探（颈前倾、头回正），lat 头往水面一侧（-Y）歪，flex 低头。颈 60%、头 40%。"""
    nk, hd = P(rig, 'neck'), P(rig, 'head')
    if pro: rot_about(nk, nk.head.copy(), Y, pro); rot_about(hd, hd.head.copy(), Y, -pro)
    if flex: rot_about(nk, nk.head.copy(), Y, flex * 0.5); rot_about(hd, hd.head.copy(), Y, flex * 0.5)
    if lat: rot_about(nk, nk.head.copy(), X, lat * 0.6); rot_about(hd, hd.head.copy(), X, lat * 0.4)

TOP_STYLE = 'inline'   # 上手握 T 柄：'top' 掌心压在 T 柄顶上、四指从前面扣住横杆（龙舟的握法）；'inline' 手顺着前臂握住横杆
def top_grip(rig, T, d, cross, pole):
    """上手（左手）握 T 柄：拇指朝船外；肘只在朝外下那一侧找（前臂旋前、肩内旋），不翻到肘朝上、前臂旋后到底的那种别扭解。"""
    kw = dict(palm=-d) if TOP_STYLE == 'top' else {}
    return grip(rig, 'L', T + d * 0.005, -cross, pole, phi_max=math.radians(60), **kw)

STATS = {}
def row_pose(rig, v, pl, feet, dx, bob=0.0, note=None, air=0.0):
    lean, tw, side, tx, ty, tz, pitch, roll, pro, lat, flex = v
    torso(rig, lean + 0.028 * air, tw * 0.76, side); head_room(rig, pro, lat, flex)
    pelvis(rig, feet, dx, 0.0, tw * 0.24); look_at(rig, yaw=-tw * 0.19, down=0.02 * air)   # 转体有四分之一来自骨盆
    tx += dx * 0.8
    d = shaft_dir(pitch, roll); T = Vector((tx, ty, tz + bob))
    for it in range(4):   # 哪只手够不着，就把桨往那边肩膀挪一点（手永远握在桨上）
        D = place(rig, 'paddle', (PADDLE_G0, Vector((0, 0, -1))), T, -d)
        cross = (D.to_3x3() @ Y).normalized()                       # T 柄横杆方向（指向船内）
        e1, d1 = top_grip(rig, T, d, cross, pl['L']())
        e2, d2 = grip(rig, 'R', T - d * SPREAD, d, pl['R']())       # 下手锤式握，拇指朝上
        if max(e1, e2) < 0.003: break
        sh, C = (P(rig, 'upper_arm.L').head, T) if e1 >= e2 else (P(rig, 'upper_arm.R').head, T - d * SPREAD)
        T = T + (sh - C).normalized() * (max(e1, e2) + 0.004)
    if note is not None: STATS.setdefault(note, []).append((e1, e2, d1, d2, round(T.z, 2)))
    return T - d * PADL

def rower(M):
    global PADDLE_G0
    G0 = Vector((0.4, -0.3, 0.82)); PADDLE_G0 = G0
    # 相对骨盆中心（两髋关节中点，坐面以上约 8.5 cm）；脚踝离船底约 8.5 cm
    legs = {'R': ((0.5, -0.1, 0.45), (0.62, 0.03, FLOOR + ANKLE), 0.06),            # 外侧腿：往前伸，脚掌踩在踏板上（比坐线靠里 3 cm，船头船尾收窄处也不穿出船壳）
            'L': ((0.6, 0.12, -0.2), (0.0, 0.12, FLOOR_IN + ANKLE + 0.05), 0.11)}  # 内侧腿：收在座下，膝盖朝前，踮着脚尖
    rig, ob, G = person('Rower', M, legs=legs, extra=[('paddle', tuple(G0), tuple(G0 - Vector((0, 0, PADL))))], props=[('paddle', paddle(M, G0))])
    pl = poles(rig); depth = []; feet = feet_of(rig)
    def row(s):
        tip = row_pose(rig, cyc(s, ROW_KEYS), pl, feet, cyc(s, LEG_KEYS)[0], note='row'); depth.append((round(s, 2), round(tip.z - WATER, 2), round(tip.y, 2)))
    clip(rig, 'Rower.Row', FPS, row)
    print('ROW tip (s, depth below water <0, y):', depth[::2])
    st = STATS.get('row', []); print('ROW reach error max L %.3f R %.3f m; wrist deviation max L %.0f R %.0f deg' % tuple(max(x[i] for x in st) for i in range(4)))
    print('ROW per frame (reach L, R, wrist L, R):', [(round(x[0], 2), round(x[1], 2), round(x[2]), round(x[3])) for x in st[::2]])
    clip(rig, 'Rower.Ready', 2 * FPS, lambda s: row_pose(rig, cyc(READY_S, ROW_KEYS), pl, feet, cyc(READY_S, LEG_KEYS)[0], bob=0.016 * (breath(s) - 0.5), air=breath(s)))
    def idle(s):
        hy, hd, lean, tw, dx = cyc(s, IDLE_KEYS); b = breath(s, 3)
        torso(rig, lean + 0.03 * b, tw * 0.8, -0.03)
        pelvis(rig, feet, dx, 0.0, tw * 0.2); look_at(rig, hy, hd)
        T = Vector((0.18 + dx * 0.6, 0.12, 0.32 + 0.01 * b)); tip = Vector((0.12, -1.0, 0.08)); d = (T - tip).normalized()   # 桨横搁在腿上、伸出船舷
        place(rig, 'paddle', (G0, Vector((0, 0, -1))), T, -d)
        # 上手肘朝后下收在身侧：和举桨预备时肘的朝向一致，网页从预备/划完淡到歇着时，手臂是往下放，不会甩过脸
        grip(rig, 'L', T - d * 0.06, -d, P(rig, 'upper_arm.L').head + Vector((-0.2, 0.1, -0.35))); grip(rig, 'R', T - d * 0.45, d, pl['R']())   # 两手都从上面握着横搁的桨杆，拇指朝里
    clip(rig, 'Rower.Idle', 12 * FPS, idle)
    def win(s):
        w = 0.5 - 0.5 * math.cos(2 * math.pi * s)
        sw = math.sin(2 * math.pi * s)
        torso(rig, -0.03 + 0.10 * w, 0.065 * sw, 0.025 * sw, head_keep=0.9)
        pelvis(rig, feet, 0.012 * w, 0.006 * w, 0.035 * sw); look_at(rig, 0.10 * sw, -0.13 * w)
        T = Vector((0.25, 0.37, 0.98 + 0.14 * w)); d = Vector((0.0, 1.0, 0.18)).normalized()
        place(rig, 'paddle', (G0, Vector((0, 0, -1))), T, -d, fwd=Z)
        grip(rig, 'L', T - d * 0.02, -d, P(rig, 'upper_arm.L').head + Vector((-0.1, 0.4, -0.3)), follow=0.35)   # 举过头顶，手心朝前，拇指朝里
        grip(rig, 'R', T - d * 0.70, d, P(rig, 'upper_arm.R').head + Vector((-0.1, -0.4, -0.3)), follow=0.35)
    clip(rig, 'Rower.Win', FPS, win)
    attach(rig, 'paddle', 'BladeTip', G0 - Vector((0, 0, PADL - 0.2)))
    return rig

DSTATS = {}
def drummer(M):
    # 鼓面（坐面上 0.295，约膝高）在膝前。真人打大鼓：槌头平时停在鼓面上方几厘米，轮到这只手时才抬起来（手腕往上翘、前臂抬起），
    # 落下打在鼓面，弹起一点再回到鼓面上方停着。两只手轮流，一只在抬的时候另一只停着。
    # 掌心朝下握槌（像打太鼓），槌上下主要靠手腕屈伸（幅度大），不靠左右偏（锤式握那样偏不了几度）；肘自然往下、略往外。
    def key(T, el, yh, palm, pole, G=None):   # 槌头球心 T、槌的仰角 el（度，负 = 往下）、手的横向位置 yh → 握点；或直接给握点 G
        T = Vector(T)
        if G is None:
            h = 0.42 * math.cos(math.radians(el)); dy = yh - T.y; dx = math.sqrt(h * h - dy * dy)
            G = Vector((T.x - dx, yh, T.z - 0.42 * math.sin(math.radians(el))))
        G = Vector(G); return dict(G=G, d=(T - G).normalized(), palm=Vector(palm).normalized(), pole=Vector(pole))
    def both(fn): return {k: fn(s) for k, s in (('L', 1), ('R', -1))}
    DTOP = 0.295   # 鼓面顶（boat.py：鼓 z 0.165 + 0.41，鼓手坐面 0.28）
    PALM, POLE = (0.15, -0.36, -0.92), (0.0, 0.45, -0.45)   # 掌心朝下略朝里；肘朝下、朝外（左手；右手 y 取反）
    def sy(v, s): return (v[0], v[1] * s, v[2])
    # 槌头落点、仰角、手的横向位置按「手腕弯得最少」挑的（落鼓时手腕约 20°，抬到最高约 35°）
    hit = both(lambda s: key((0.92, 0.07 * s, DTOP + 0.026), -10, 0.25 * s, sy(PALM, s), sy(POLE, s)))      # 落鼓：槌头球底贴鼓面，槌往下斜 10°
    rest = both(lambda s: key((0.9, 0.08 * s, DTOP + 0.075), -8, 0.25 * s, sy(PALM, s), sy(POLE, s)))       # 停着：槌头离鼓面约 5 cm
    top = both(lambda s: key((0.4 + 0.42 * math.cos(math.radians(68)), 0.29 * s, 0.68 + 0.42 * math.sin(math.radians(68))), 0, 0,
                             (0.1, -0.5 * s, -0.86), (0.0, 0.45 * s, -0.4), G=(0.4, 0.29 * s, 0.68)))                 # 抬到最高：手在肩前外侧、下巴高，槌往上斜 68°
    extra = [(f'stick.{k}', tuple(hit[k]['G']), tuple(hit[k]['G'] + hit[k]['d'] * 0.42)) for k in 'LR']
    legs = {k: ((0.45, 0.2 * s, 0.3), (0.45, 0.17 * s, FLOOR_D + ANKLE), 0.06) for k, s in (('L', 1), ('R', -1))}
    rig, ob, G = person('Drummer', M, legs=legs, extra=extra, props=[(f'stick.{k}', stick(M, hit[k]['G'], hit[k]['d'])) for k in 'LR'])
    pole_up = {k: (lambda kk=k, s=s: P(rig, f'upper_arm.{kk}').head + Vector((-0.35, 0.3 * s, 0.0))) for k, s in (('L', 1), ('R', -1))}  # 双手高举（欢呼）时肘朝外
    palm_up = {k: (0.0, -0.95 * s, 0.25) for k, s in (('L', 1), ('R', -1))}
    rest0 = {k: (hit[k]['G'], hit[k]['d']) for k in 'LR'}; feet = feet_of(rig)
    def mix(a, b, u):
        return {n: (a[n].lerp(b[n], u).normalized() if n in ('d', 'palm') else a[n].lerp(b[n], u)) for n in a}
    def pose_sticks(kp, lean, twist=0.0, nod=0.0, side=0.0, dx=0.0, dz=0.0, yaw=0.0, hy=0.0):
        torso(rig, lean, twist, side, head_keep=0.4)
        pelvis(rig, feet, dx, dz, yaw); look_at(rig, hy)
        if nod: pb = P(rig, 'head'); rot_about(pb, pb.head.copy(), Y, nod)
        for k in 'LR':
            q = kp[k]
            place(rig, f'stick.{k}', rest0[k], q['G'], q['d'])
            e, dev = grip(rig, k, q['G'], q['d'], P(rig, f'upper_arm.{k}').head + q['pole'], palm=q['palm'], **DRUM_GRIP)
            st = DSTATS.setdefault(k, [0.0, 0.0]); st[0] = max(st[0], e); st[1] = max(st[1], dev)
    def smooth(u): return u * u * (3 - 2 * u)
    LIFT, TOP, REB = 1.22, 1.74, 0.13
    def stroke(k, q):   # q：距离本手上次落鼓过了几拍（0..2）；2 = 下一次落鼓
        if q < REB: return mix(hit[k], mix(rest[k], top[k], 0.22), math.sin(q / REB * math.pi / 2))          # 弹起
        if q < 0.45: return mix(mix(rest[k], top[k], 0.22), rest[k], smooth((q - REB) / (0.45 - REB)))      # 落回鼓面上方
        if q < LIFT: return rest[k]
        if q < TOP: return mix(rest[k], top[k], smooth((q - LIFT) / (TOP - LIFT)))                          # 抬槌
        u = (q - TOP) / (2 - TOP); return mix(top[k], hit[k], u ** 1.7)                                     # 落槌，越落越快
    def drum(s):
        x = 2 * s; kp = {'L': stroke('L', x % 2), 'R': stroke('R', (x - 1) % 2)}
        near = min(x % 1, 1 - x % 1); pulse = math.exp(-(near / 0.14) ** 2)                                 # 每一下落鼓时身体跟着往前点一下
        u = {k: max(0.0, min(1.0, (kp[k]['G'].z - hit[k]['G'].z) / (top[k]['G'].z - hit[k]['G'].z))) for k in 'LR'}   # 两只手各抬起了几成
        coil, up = u['L'] - u['R'], u['L'] + u['R']                                                          # 身子往抬槌那边拧、往后仰，落槌时卷下来
        pose_sticks(kp, -0.27 + 0.13 * up - 0.07 * pulse, twist=0.13 * coil, nod=0.05 * pulse, side=-0.07 * coil,
                    dx=0.018 * pulse - 0.012 * up, dz=0.012 * up, yaw=0.05 * coil, hy=-0.10 * coil)
    DSTATS.clear(); clip(rig, 'Drummer.Drum', 2 * FPS, drum)
    print('DRUM GRIP', {k: (round(v[0], 3), round(v[1])) for k, v in DSTATS.items()})
    def idle(s):   # 等开赛：槌头停在鼓面上方，跟着呼吸轻轻起伏
        w = math.sin(2 * math.pi * s); kp = {k: mix(rest[k], top[k], 0.04 + 0.03 * w * (1 if k == 'L' else -1)) for k in 'LR'}
        hy, hd, lean, tw, dx = cyc(s, IDLE_KEYS); b = breath(s, 3)
        pose_sticks(kp, -0.12 + 0.028 * b, twist=tw * 0.35, nod=hd * 0.5, dx=dx * 0.5, hy=hy * 0.75)
    clip(rig, 'Drummer.Idle', 12 * FPS, idle)
    def win(s):
        w = math.sin(2 * math.pi * s); b = breath(s, 2)
        torso(rig, 0.02 + 0.14 * b, 0.13 * w, 0.06 * w, head_keep=1.2)
        pelvis(rig, feet, 0.02 * b, 0.035 * b, 0.05 * w); look_at(rig, 0.15 * w, -0.18 * b)
        for k, sg in (('L', 1), ('R', -1)):
            Gp = Vector((0.19, 0.39 * sg, 1.03 + 0.06 * w * sg)); d = Vector((0.08, 0.42 * sg, 1.0)).normalized()
            place(rig, f'stick.{k}', rest0[k], Gp, d); grip(rig, k, Gp, d, pole_up[k](), palm=palm_up[k], **DRUM_GRIP)
    clip(rig, 'Drummer.Win', FPS, win)
    return rig

# ---------- 舷外马达（舵手收在脚前木箱里，回起点时拿出来装上）----------
# 马达自身坐标：原点在夹具（夹在船舷上），z 朝上，x 朝前（舵柄方向）。桨叶轴沿 -x（推船往前）。
# 零件按「+y 朝舷外」画（MOTOR0），画完整体沿 y 镜像，夹在右舷 —— 面朝观众那一侧，看得见舵手拉绳。MOTOR 是镜像后的位置。
MOTOR0 = dict(swivel=Vector((0.0, 0.09, 0.0)), tiller=Vector((0.46, -0.02, 0.2)), shaft=Vector((-0.05, 0.12, -0.16)), hub=Vector((-0.2, 0.12, -0.55)),
              handle=Vector((-0.05, 0.12, 0.41)), edge=Vector((0.065, 0.0, 0.34)))
MOTOR = {k: v * Vector((1, -1, 1)) for k, v in MOTOR0.items()}
def motor_mats():
    return dict(cowl=mat('MotorCowl', '#e9e6df', 0.22), metal=mat('MotorMetal', '#8d9298', 0.35, 0.8), black=mat('MotorBlack', '#141414', 0.55),
                brass=mat('MotorBrass', '#c8963c', 0.3, 0.9), stripe=mat('MotorStripe', '#c8321f', 0.3), fuel=mat('MotorCap', '#2a2a2a', 0.4))

def motor_parts(K):
    """返回 (马达本体, 桨, 拉绳把手) 三组零件，建在马达自身坐标里。"""
    body, prop, handle = [], [], []
    # 机头罩：圆角盒，下面一圈黑色下罩，侧面一道红条
    body.append(box('Cowl', (0.34, 0.25, 0.18), (-0.05, 0.12, 0.3), K['cowl'], bevel=0.055))
    body.append(box('CowlLow', (0.36, 0.27, 0.08), (-0.05, 0.12, 0.18), K['black'], bevel=0.025))
    for sg in (1, -1): body.append(box('CowlStripe', (0.26, 0.004, 0.03), (-0.05, 0.12 + sg * 0.126, 0.3), K['stripe']))
    body.append(cyl('FuelCap', 0.025, 0.02, (-0.17, 0.12, 0.395), K['fuel'], sides=10))
    body.append(cyl('StarterHub', 0.04, 0.012, (-0.05, 0.12, 0.393), K['black'], sides=12))
    # 夹具与转向管
    body.append(box('Clamp', (0.12, 0.05, 0.16), (0.0, 0.0, -0.02), K['metal'], bevel=0.008))
    for dx in (-0.04, 0.04): body.append(tube('ClampScrew', [(dx, -0.025, -0.06), (dx, -0.065, -0.06)], 0.008, 0.008, K['metal'], sides=6, n=2))
    for dx in (-0.04, 0.04): body.append(tube('ClampHandle', [(dx, -0.065, -0.085), (dx, -0.065, -0.035)], 0.007, 0.007, K['black'], sides=6, n=2))
    body.append(cyl('Swivel', 0.035, 0.22, (0.0, 0.09, 0.02), K['metal'], sides=12))
    # 立轴、防空化板、齿轮箱、尾鳍
    bm = bmesh.new(); sweep(bm, [Vector((-0.05, 0.12, z)) for z in (0.15, -0.1, -0.33, -0.5)], [0.045, 0.042, 0.04, 0.042], sides=12, squash=(1.0, 0.55), up_hint=(0, 1, 0))
    body.append(mesh_obj('Shaft', bm, K['metal'], sharp=0))
    body.append(box('AntiCav', (0.25, 0.15, 0.01), (-0.09, 0.12, -0.45), K['metal'], bevel=0.004))
    bm = bmesh.new(); sweep(bm, [Vector((x, 0.12, -0.55)) for x in (0.08, 0.02, -0.08, -0.17)], [0.02, 0.046, 0.046, 0.03], sides=12)
    body.append(mesh_obj('Gearcase', bm, K['metal'], sharp=0))
    body.append(box('Skeg', (0.12, 0.012, 0.07), (-0.07, 0.12, -0.6), K['metal'], bevel=0.004))
    # 舵柄（握把是黑色橡胶）
    body.append(tube('Tiller', [(0.1, 0.06, 0.2), (0.28, 0.0, 0.2), MOTOR0['tiller'] - Vector((0.08, 0, 0))], 0.017, 0.017, K['metal'], sides=10, n=3))
    body.append(tube('TillerGrip', [MOTOR0['tiller'] - Vector((0.09, 0, 0)), MOTOR0['tiller'] + Vector((0.07, 0, 0))], 0.022, 0.02, K['black'], sides=10, n=2))
    # 桨：毂 + 三片叶（单独一根骨头，网页里转）
    hub = MOTOR0['hub']
    prop.append(tube('PropHub', [hub + Vector((0.02, 0, 0)), hub - Vector((0.06, 0, 0))], 0.026, 0.012, K['brass'], sides=10, n=2))
    for k in range(3):
        a = 2 * math.pi * k / 3; d = Vector((0, math.cos(a), math.sin(a))); tng = Vector((0, -math.sin(a), math.cos(a)))
        pts = [hub + d * (0.025 + 0.025 * j) + tng * 0.01 * j - Vector((0.012 * j, 0, 0)) for j in range(4)]
        bm = bmesh.new(); sweep(bm, pts, [0.03, 0.04, 0.035, 0.015], sides=8, squash=(0.18, 1.0), up_hint=tuple(Vector((1, 0, 0)) + tng * 0.6))
        prop.append(mesh_obj('PropBlade', bm, K['brass'], sharp=0))
    # 拉绳把手（T 形）
    hp = MOTOR0['handle']
    handle.append(tube('PullHandle', [hp + Vector((0, -0.05, 0)), hp + Vector((0, 0.05, 0))], 0.012, 0.012, K['black'], sides=8, n=2))
    handle.append(tube('PullNeck', [hp - Vector((0, 0, 0.015)), hp], 0.006, 0.006, K['black'], sides=6, n=2))
    # 整体沿 y 镜像（夹到右舷），面的朝向跟着翻回来
    S = Matrix.Scale(-1, 4, Vector((0, 1, 0))); bpy.context.view_layer.update()
    for o in body + prop + handle:
        o.data.transform(S @ o.matrix_world); o.matrix_world = Matrix.Identity(4)
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free()
    return body, prop, handle

def mframe(o, z, x):
    """马达的位姿：原点 o、马达 z 轴（朝上）、x 轴（舵柄）→ 4×4。"""
    z = Vector(z).normalized(); x = Vector(x); x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = Vector(o); return M

# 舵手自身坐标（原点在脚底，船身里的 SteerSpot = (-4.7, 0, 0.15)）
STEER_AT = Vector((-4.7, 0.0, 0.15))
M_CRATE = mframe((0.615, 0.1, 0.29), (-0.966, 0, 0.259), (0.259, 0, 0.966))       # 斜躺在木箱里：机头朝舵手、略抬起，舵柄朝上（好抓）
M_MOUNT = mframe((0.2, -0.35, 0.4), (0, 0, 1), (1, 0, 0))                           # 夹在右舷：机头在船外，桨在水下约 0.1
M_CARRY = mframe((0.33, -0.06, 0.80), (0, 0, 1), (-0.2, 1, 0))                       # 抱在身前（舵柄朝左手），离胸口约 15 cm、两手都够得着
M_ABOVE = mframe((0.2, -0.4, 0.62), (0, 0, 1), (1, 0, 0))                           # 架到舷外正上方，再往下放
PULLS, YANK = (3.0, 3.55, 4.1), 0.2                                                  # 三下拉绳的起点和猛拉用时（网页 scene3d.js 的 MOTOR_PULLS 要一致）
MOTOR_CLIP = 4.7                                                                     # Steersman.Motor 总长（秒）
OAR_L, OAR_R = 0.04, 0.42                                                            # 舵桨上两只手离桨柄末端多远：左手（上手）握末端，右手（下手）往下 0.42 m、在右胯旁
OAR_AX = {'L': -1.0, 'R': -1.0}                                                      # 握杆轴（拇指那侧）顺着桨杆往桨叶（+1）还是往桨柄（-1）：两手拇指都朝桨柄（左手反握、右手垂手握）
MOTOR_SQUAT = (0.36, -0.62, 0.12)                                                    # 从木箱里拎马达：蹲多深（米）、前倾（弧度）、两膝分开多少（米）
DRIVE_POSE = (-0.3, 0.32, -0.78)                                                     # 开船：转身（弧度）、蹲多深（米）、前倾（弧度）：身子压低、肩在膝盖前上方
CORD_PULL = 0.5                                                                      # 拉绳一下拉出多长（米）：手拉到右肩前下方，手臂不用伸直
STEER_TWIST = -0.39                                                                  # 掌舵时胸口往右（舵桨那边）转多少（弧度）
TILLER_MAX = 0.45                                                                    # Steersman.Drive：片段 0..1 对应舵柄 -0.45..+0.45 rad

def lerp_frame(A, B, t):
    qa, qb = A.to_quaternion(), B.to_quaternion(); q = qa.slerp(qb, t)
    M = q.to_matrix().to_4x4(); M.translation = A.translation.lerp(B.translation, t); return M

def tiller_frame(a):
    """装好以后舵柄转 a（绕转向管）。"""
    sw = M_MOUNT @ MOTOR['swivel']; R = Matrix.Translation(sw) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation(-sw)
    return R @ M_MOUNT

def steersman(M):
    G0 = Vector((0.4, -0.18, 1.1)); tip0 = Vector((-2.15, -0.9, -0.5))
    pivot = G0.lerp(tip0, 0.42)
    K = motor_mats(); body, prop, handle = motor_parts(K)
    for o in body + prop + handle: o.matrix_world = M_CRATE @ o.matrix_world
    bpy.context.view_layer.update()
    for o in body + prop + handle:
        o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)
    org, zc = M_CRATE.translation, M_CRATE.to_3x3() @ Z; hub = M_CRATE @ MOTOR['hub']; hpos = M_CRATE @ MOTOR['handle']
    extra = [('oar', tuple(G0), tuple(tip0)), ('motor', tuple(org), tuple(org + zc * 0.3)),
             ('prop', tuple(hub), tuple(hub - M_CRATE.to_3x3() @ X * 0.1), 'motor'), ('cord', tuple(hpos), tuple(hpos + zc * 0.06))]
    rig, ob, G = person('Steersman', M, stand=True, extra=extra, props=[('oar', oar(M, G0, tip0)), ('motor', body), ('prop', prop), ('cord', handle)], hat=True)
    attach(rig, 'motor', 'CordAnchor', M_CRATE @ (MOTOR['handle'] - Vector((0, 0, 0.012))))
    attach(rig, 'cord', 'CordHandle', hpos - zc * 0.012)
    attach(rig, 'motor', 'Exhaust', M_CRATE @ Vector((-0.12, -0.12, 0.15)))
    # 舵桨在右舷：左手（上手）握桨柄末端，在身前右胯前面；右手（下手）握桨杆，在右胯旁边偏后。
    # 两只手都在身体这一侧够得着的地方，手臂不用绕过、穿过身子；左肘朝左下前，右肘朝后外。
    pole = {'R': lambda: P(rig, 'upper_arm.R').head + Vector((-0.35, -0.35, -0.3)), 'L': lambda: P(rig, 'upper_arm.L').head + Vector((0.05, 0.6, -0.4))}
    feet = {k: (P(rig, f'shin.{k}').tail.copy(), P(rig, f'thigh.{k}').tail.copy()) for k in 'LR'}

    def oar_at(s):
        a = 0.12 * math.sin(2 * math.pi * s); b = 0.04 * math.sin(4 * math.pi * s + 1)
        R = Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(b, 4, 'Y')
        return pivot + (R @ (G0 - pivot).to_4d()).to_3d(), (R @ (tip0 - G0).to_4d()).to_3d().normalized(), a
    def body_pose(yaw=0.0, drop=0.0, lean=-0.14, twist=-0.2, side=-0.04, shift=(0.0, 0.0), spread=0.0):
        """转身（整个人绕脚下转 yaw）、下蹲 drop 米、前倾/转体；脚踩在原地（跟着转）。spread：蹲下时两膝往外分开多少（米，膝朝脚尖方向）。"""
        Ry = Matrix.Rotation(yaw, 4, 'Z')
        if yaw: rot_about(P(rig, 'root'), Vector((0, 0, 0)), Z, yaw)
        if drop or shift != (0.0, 0.0):
            hb = P(rig, 'hips'); Mh = hb.matrix.copy(); Mh.translation += Vector((shift[0], shift[1], -drop)); hb.matrix = Mh; upd()
        torso(rig, lean, twist, side)
        for k, sg in (('L', 1), ('R', -1)):   # 脚踩在原地（跟着身子转 yaw），膝朝前、在脚尖上方
            an, kn = feet[k]; an = (Ry @ an.to_4d()).to_3d(); kn = (Ry @ (kn + Vector((0.3 + drop, sg * spread, 0))).to_4d()).to_3d()
            L.leg(rig, k, an, kn, Rf=L.foot_pitch(rig, k, 0.0, yaw), Rt=L.toe_flat(rig, k, yaw))
    def steer(s):
        Gp, d, a = oar_at(s)
        ph = 2 * math.pi * s; wt = a / 0.12                                        # 扳舵往哪边，重心就压到哪只脚上
        body_pose(0.0, 0.028 + 0.014 * math.cos(2 * ph), -0.15 - 0.055 * math.sin(ph + 0.6), STEER_TWIST + a * 1.2, -0.04 + 0.035 * wt, shift=(0.022 * math.sin(ph + 0.6), 0.042 * wt))
        look_at(rig, 0.22 * math.sin(ph - 0.7) - STEER_TWIST * 0.6, 0.05 * math.sin(2 * ph))                  # 胸口转向舵桨，眼睛还看前方
        place(rig, 'oar', (G0, (tip0 - G0).normalized()), Gp, d, fwd=Z)
        grip(rig, 'L', Gp + d * OAR_L, OAR_AX['L'] * d, pole['L'](), r=0.023, label='steer')
        grip(rig, 'R', Gp + d * OAR_R, OAR_AX['R'] * d, pole['R'](), r=0.024, label='steer')
    clip(rig, 'Steersman.Steer', 4 * FPS, steer)

    # ---- 拿出马达、装上、拉绳（网页按时间放；收回时倒着放 0..2.7 秒）----
    rest = {n: rig.data.bones[n].matrix_local.copy() for n in ('motor', 'cord')}
    def put(bone, Mw):   # 道具骨头放到 Mw（马达坐标系）；静止时它在 M_CRATE
        pb = P(rig, bone); pb.matrix = Mw @ M_CRATE.inverted() @ rest[bone]; upd()
    def bar(Mw, local, axis): return Mw @ local, (Mw.to_3x3() @ Vector(axis)).normalized()
    sm = lambda a, b, t: (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, (t - a) / (b - a))))
    G_oar = oar_at(0.0)
    # 松手后舵桨靠在桨架上：握把落下 0.35 m（桨叶翘到水面）
    ax_o = G_oar[1].cross(Z).normalized()
    def oar_drop(f):
        best = min((abs((pivot + Matrix.Rotation(th, 3, ax_o) @ (G_oar[0] - pivot)).z - (G_oar[0].z - 0.35)), th) for th in [k / 200 - 0.8 for k in range(321)])[1]
        R3 = Matrix.Rotation(best * f, 3, ax_o); return pivot + R3 @ (G_oar[0] - pivot), (R3 @ G_oar[1]).normalized()
    def keyv(t, keys):   # keys: [(t, v)]，分段平滑
        if t <= keys[0][0]: return keys[0][1]
        for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
            if t <= t1: u = sm(t0, t1, t); return tuple(a + (b - a) * u for a, b in zip(v0, v1)) if isinstance(v0, tuple) else v0 + (v1 - v0) * u
        return keys[-1][1]
    def pull_amt(t):   # 0..1：拉绳拉出去多少
        for p in PULLS:
            if p <= t < p + YANK: u = (t - p) / YANK; return 1 - (1 - u) ** 2.2
            if p + YANK <= t < p + YANK + 0.35: u = (t - p - YANK) / 0.35; return 1 - u * u * (3 - 2 * u)
        return 0.0
    def motor_at(t):
        if t < 1.0: return M_CRATE
        if t < 1.7: return lerp_frame(M_CRATE, M_CARRY, sm(1.0, 1.7, t))
        if t < 2.35: return lerp_frame(M_CARRY, M_ABOVE, sm(1.7, 2.35, t))
        if t < 2.7: return lerp_frame(M_ABOVE, M_MOUNT, sm(2.35, 2.7, t))
        return M_MOUNT
    def motor_seq(s):
        t = s * MOTOR_CLIP
        pa = pull_amt(t)
        yaw = keyv(t, [(0.3, 0.0), (0.45, 0.0), (1.7, 0.0), (2.35, -1.1), (2.9, -1.2)])    # 往右转身面对马达（也就面朝观众）
        # 木箱紧贴脚尖：两膝分开蹲下，马达机头在两膝之间；右手抓机头顶上的拉绳把手（拎起、搬、装、拉都是这只手），左手抓舵柄
        drop = keyv(t, [(0.3, 0.0), (0.95, MOTOR_SQUAT[0]), (1.15, MOTOR_SQUAT[0]), (1.65, 0.0), (2.35, 0.02), (2.7, 0.13), (2.95, 0.11)]) + 0.03 * pa
        lean = keyv(t, [(0.0, -0.14), (0.3, -0.12), (0.95, MOTOR_SQUAT[1]), (1.15, MOTOR_SQUAT[1]), (1.65, -0.12), (2.35, -0.35), (2.7, -0.64), (2.95, -0.6)]) + 0.32 * pa   # 弯腰压在马达上方：右手在肩膀下面握把手
        twist = keyv(t, [(0.0, STEER_TWIST), (0.3, STEER_TWIST), (0.9, 0.0), (2.95, -0.05)]) - 0.35 * pa   # 手离开舵桨以后胸口才转回来（不然两条胳膊被压进胸口）
        body_pose(yaw, drop, lean, twist, -0.04, spread=MOTOR_SQUAT[2] * drop / MOTOR_SQUAT[0])
        Go, do = oar_drop(sm(0.25, 0.7, t)); place(rig, 'oar', (G0, (tip0 - G0).normalized()), Go, do, fwd=Z)
        Mm = motor_at(t); put('motor', Mm)
        hz = (Mm.to_3x3() @ Z).normalized(); Ry = Matrix.Rotation(yaw, 3, 'Z')
        hand_out = Mm @ MOTOR['handle'] + (Ry @ Vector((-0.3, -0.5, 0.0)) + hz * 0.6).normalized() * CORD_PULL * pa   # 往右后上方猛拉（从身体右侧拉过去，不往胸口拽）
        put('cord', Matrix.Translation(hand_out - Mm @ MOTOR['handle']) @ Mm)
        # 手：先松开舵桨，再抓马达（左手舵柄、右手机头顶上的把手）；马达架到船舷外之前左手从舵柄换到机头上沿按住，右手一直握着把手、最后拉绳
        oarL = (G_oar[0] + G_oar[1] * OAR_L, OAR_AX['L'] * G_oar[1]); oarR = (G_oar[0] + G_oar[1] * OAR_R, OAR_AX['R'] * G_oar[1])
        tilL = bar(Mm, MOTOR['tiller'], (1, 0, 0))
        edgeL = bar(Mm, MOTOR['edge'], (1, 0, 0)); hndR = (hand_out, (Mm.to_3x3() @ Y).normalized())
        def blend(A, B, u): return (A[0].lerp(B[0], u), A[1].lerp(B[1], u).normalized())
        lr = lambda a, b, u: a + (b - a) * u                                       # 杆粗细跟着手的过渡一起变，手指不会一下张开、合上
        uR = sm(0.3, 0.95, t); R_ = blend(oarR, hndR, uR); rR = lr(0.024, 0.014, uR)        # 身子先蹲下去，手再跟着往下伸
        R_ = (R_[0] + Ry @ Vector((0.0, -0.08, 0.0)) * math.sin(math.pi * uR), R_[1])         # 右手从身侧往外绕一点过去，不贴着胯擦过去
        if t < 0.95: uL = sm(0.3, 0.95, t); L_ = blend(oarL, tilL, uL); rL = 0.023
        else: uL = sm(1.8, 2.3, t); L_ = blend(tilL, edgeL, uL); rL = lr(0.022, 0.02, uL)
        poleR = lambda: P(rig, 'upper_arm.R').head + (Ry @ Vector((-0.2, -0.4, -0.35)))
        poleL = lambda: P(rig, 'upper_arm.L').head + (Ry @ Vector((-0.15, 0.55, -0.3)))
        grip(rig, 'R', R_[0], R_[1], poleR(), r=rR, label='motor'); grip(rig, 'L', L_[0], L_[1], poleL(), r=rL, label='motor')
    clip(rig, 'Steersman.Motor', int(MOTOR_CLIP * FPS), motor_seq, loop=False, after='Steersman.Steer')

    # ---- 开船：蹲在舵柄左边，右手握舵柄，左手搭在左膝上；片段 0..1 = 舵柄从 -TILLER_MAX 扳到 +TILLER_MAX ----
    #   舵柄握把离脚下约 0.6 m 高、往前 0.66 m：站着够不到，得蹲下、身子往前探
    def drive(s):
        a = (s - 0.5) * 2 * TILLER_MAX; Mm = tiller_frame(a)
        yaw, drop, lean = DRIVE_POSE
        body_pose(yaw, drop, lean - 0.05 * a, -0.12 - 0.25 * a, -0.03, spread=0.1)
        Go, do = oar_drop(1.0); place(rig, 'oar', (G0, (tip0 - G0).normalized()), Go, do, fwd=Z)
        put('motor', Mm); put('cord', Mm)
        c, ax = bar(Mm, MOTOR['tiller'], (1, 0, 0)); c = c - ax * 0.05             # 握在橡胶握把靠里的一半
        Ry = Matrix.Rotation(yaw, 3, 'Z')
        grip(rig, 'R', c, ax, P(rig, 'upper_arm.R').head + Ry @ Vector((-0.3, -0.35, -0.2)), r=0.022, label='drive')
        th = P(rig, 'thigh.L'); kn = th.tail.copy(); fwd = (th.tail - th.head).normalized()
        top = kn + Vector((0, 0, 0.1)) + fwd * 0.01 + Ry @ Vector((0, 0.055, 0))        # 膝盖顶上（大腿远端前上面）、偏外侧一点
        grip(rig, 'L', top, Ry @ Vector((0.15, -1.0, 0.0)), P(rig, 'upper_arm.L').head + Ry @ Vector((-0.1, 0.65, -0.25)), curl=0.35, r=0.05,
             follow=0.1, palm=(-fwd * 0.3 + Vector((0, 0, -1))).normalized(), label='drive')   # 手掌扣在膝盖上，手指朝前往下搭
    clip(rig, 'Steersman.Drive', FPS, drive, loop=False)
    return rig

# ---------- 关键帧 ----------
NOKEY = {'prop'}   # 网页自己转的骨头（螺旋桨），不打关键帧，免得动画混合器每帧把它写回去
def key_all(rig, f):
    for pb in rig.pose.bones:
        if pb.name in NOKEY: continue
        pb.keyframe_insert('location', frame=f); pb.keyframe_insert('rotation_quaternion', frame=f)

FINGER_SPEED = math.radians(24)   # 手指每帧最多转这么多（握、松、换握的时候手指是慢慢卷、慢慢张开的，不会一帧就跳过去）
def _is_finger(n): return n.split('.')[0] in ('index', 'middle', 'ring', 'pinky', 'thumb')
SNAP = {}   # (骨架, 片段) -> 第 0 帧摆完时肘、膝的方向（limbs.LAST），后面的片段可以从这里接着走
def clip(rig, name, frames, posefn, loop=True, after=None):
    """逐帧摆姿势、打关键帧，存成一条 NLA 片段。loop：循环片段（最后一帧 = 第一帧），先把后四分之一空跑一遍，
    肘、膝的方向和手指从「上一圈的末尾」接着走，首尾接得上。after：这个片段从哪个片段的第 0 帧接过来（网页从那个片段淡进来），
    第 0 帧的肘、膝方向从那里接着找，两个片段的手臂摆法是同一种。"""
    # 摆每节手指时只需要更新骨架。临时暂停各档网格的蒙皮，导出前恢复。
    mods = [m for o in rig.children for m in o.modifiers
            if m.type == 'ARMATURE' and m.object == rig and m.show_viewport]
    for m in mods: m.show_viewport = False
    try:
        return _bake_clip(rig, name, frames, posefn, loop, after)
    finally:
        for m in mods: m.show_viewport = True
        L.LABEL = None; L.IN_CLIP = False

def _bake_clip(rig, name, frames, posefn, loop, after):
    print('BAKE', name, frames, flush=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    ad = rig.animation_data_create(); ad.action = None
    for tr in ad.nla_tracks: tr.mute = True   # 先烘好的片段都在 NLA 里：不静音的话，第 0 帧摆姿势时它们会把自己的姿势写回骨头，第 0 帧就叠成了两个姿势
    for key in [kk for kk in L.LAST if kk[0] == rig.name]: del L.LAST[key]   # 肘、膝朝向的「上一帧」从头算
    if after: L.LAST.update({k: dict(v) for k, v in SNAP.get((rig.name, after), {}).items()})
    L.LABEL = name; L.IN_CLIP = True          # 手、脚的朝向截了多少记到这个片段名下（limbs.STATS）；逐帧接着上一帧找
    fingers = [pb for pb in rig.pose.bones if _is_finger(pb.name)]; prev = {}
    def pose(f):
        reset(rig); posefn(f / frames)
        for pb in fingers:   # 手指限速
            q = pb.matrix_basis.to_quaternion(); q0 = prev.get(pb.name)
            if q0 is not None:
                a = q0.rotation_difference(q).angle; a = min(a, 2 * math.pi - a)
                if a > FINGER_SPEED: q = q0.slerp(q, FINGER_SPEED / a); pb.matrix_basis = q.to_matrix().to_4x4()
            prev[pb.name] = q
        upd()
    if loop:
        for f in range(int(frames * 0.75), frames + 1): pose(f)
    # 连续求解会沿用上一帧的肘、腕角度。循环末帧直接复用首帧，消除接缝。
    for f in range(frames + 1):
        if loop and f == frames:
            for pb, loc, rot in start:
                pb.location = loc
                pb.rotation_quaternion = rot
        else:
            pose(f)
        if loop and f == 0:
            start = [(pb, pb.location.copy(), pb.rotation_quaternion.copy()) for pb in rig.pose.bones]
        key_all(rig, f)
        if f == 0: SNAP[rig.name, name] = {k: dict(v) for k, v in L.LAST.items() if k[0] == rig.name}
    act = ad.action; act.name = name; act.use_fake_user = True
    tr = ad.nla_tracks.new(); tr.name = name; tr.strips.new(name, 0, act); ad.action = None
    for tr in ad.nla_tracks: tr.mute = False
    reset(rig)
    return act

def build(coll=None):
    bpy.context.scene.render.fps = FPS
    M = H.materials()
    r = rower(M); d = drummer(M); s = steersman(M)
    d.location = (0, 1.6, 0); s.location = (-3.0, 0.6, 0)
    # 舵手拉马达的启动绳：1 m 长的细绳，网页每帧从绳头拉到把手（沿 +Z 伸缩）
    cord = cyl('StarterCord', 0.0045, 1.0, (0, -2.0, 0.5), mat('StarterCord', '#2a2622', 0.8), sides=5)
    cord.data.transform(Matrix.Translation((0, 0, 0.5))); cord.location = (0, -2.0, 0)
    # 合并材质：纯色的进色板，三种布并成一种（颜色进顶点色）；队色、桨木单独留着
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in meshes: strip_colors(o, ())
    cloth(meshes, ('Linen', 'Pants', 'LegWrap'), nstr=0.8, rough=0.9)
    for o in meshes: H.lip_color(o, palette=True)
    palette(meshes)
    H.palette_tint()
    for o in meshes: print('MATS', o.name, [m.name for m in o.data.materials], sum(len(p.vertices) - 2 for p in o.data.polygons), 'tris')
    return [r, d, s]

# 预览：每张图只留一个片段在 NLA 里起作用，跳到指定帧
PREVIEW_POSES = [('RowerRig', 'Rower.Row', s) for s in (0.0, 0.08, 0.2, 0.31, 0.4, 0.6, 0.84)] + \
                [('RowerRig', 'Rower.Idle', 0.0), ('RowerRig', 'Rower.Win', 0.5), ('DrummerRig', 'Drummer.Drum', 0.0), ('DrummerRig', 'Drummer.Drum', 0.25), ('SteersmanRig', 'Steersman.Steer', 0.25)]

def set_pose(rig_name, act_name, s):
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.type != 'ARMATURE' or not o.animation_data: continue
        for tr in o.animation_data.nla_tracks: tr.mute = not (o.name == rig_name and tr.name == act_name)
    act = bpy.data.actions[act_name]; f0, f1 = act.frame_range
    sc.frame_set(int(round(f0 + (f1 - f0) * s)))

def preview_scene():
    """水面（桨手坐面以下 0.12）和一截船舷，便于看桨叶吃水。"""
    w = mat('PreviewWater', '#1d4a6a', 0.2)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=3)
    o = mesh_obj('Water', bm, w); o.location = (0, 0, WATER)
    box('Gunwale', (3.0, 0.05, 0.06), (0, -0.25, 0.12), mat('PreviewWood', '#6b4527', 0.6))
