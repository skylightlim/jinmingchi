# 解剖参考：从 Blender Studio「Human Base Meshes」（CC0）里取写实男性身体和骨骼，
# 在骨骼模型上量出关节中心（股骨头球心 = 髋关节、肱骨头球心 = 肩关节、股骨髁与胫骨平台之间 = 膝……），
# 再和人体测量学的比例表（Drillis & Contini 1966，见 Winter《Biomechanics and Motor Control of Human Movement》图 4.1）对照。
# 素材文件 blender/ref/human_base_meshes_bundle.blend，用 python3 blender/fetch_tex.py 下载。
# 素材坐标：人面朝 -Y，左手在 +X，脚底 z=0，身高 1.69 m。这里统一转成项目坐标：面朝 +X、左手在 +Y。
import bpy, os, math
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLE = os.path.join(HERE, 'ref', 'human_base_meshes_bundle.blend')
TO_PROJECT = Matrix.Rotation(math.pi / 2, 4, 'Z')   # -Y（素材的前）→ +X

# Drillis & Contini：各关节离地高度 / 身高
DC = dict(eye=0.936, chin=0.870, shoulder=0.818, elbow=0.630, wrist=0.485, hip=0.530, knee=0.285, ankle=0.039,
          upper_arm=0.186, forearm=0.146, hand=0.108, thigh=0.245, shank=0.246, foot=0.152, shoulder_width=0.259, hip_width=0.191, head=0.130)

# 关节活动范围（度，从解剖中立位量）。摆姿势（limbs.py）照这个表限位，检查（audit.py）在这个表上加几度余量判。
# 依据：AAOS《Joint Motion: Method of Measuring and Recording》(1965)；Soucie et al. 2011, Haemophilia 17:500
# （674 名正常人的量角器测量）；Kapandji《The Physiology of the Joints》；脊柱各节按 White & Panjabi《Clinical Biomechanics of the Spine》分配。
ROM = dict(
    # 躯干（每根骨头相对下面那根）：屈、伸、侧屈（单侧）、轴向旋转（单侧）
    lumbar=dict(flex=50, ext=25, lat=20, rot=10),          # spine 相对 hips（L1–L5）
    thor_lo=dict(flex=20, ext=15, lat=15, rot=20),         # chest 相对 spine（T7–T12）
    thor_hi=dict(flex=15, ext=10, lat=12, rot=18),         # upper_chest 相对 chest（T1–T6）
    neck=dict(flex=40, ext=50, lat=35, rot=45),            # neck 相对 upper_chest（C2–C7）
    head=dict(flex=15, ext=25, lat=8, rot=40),             # head 相对 neck（寰枕 + 寰枢）
    cervical=dict(flex=50, ext=60, lat=45, rot=80),        # head 相对 upper_chest 合计
    # 上肢
    sc=dict(elev=40, depr=10, protr=25, retr=25),          # 胸锁关节（锁骨相对胸廓）
    shoulder=dict(flex=180, ext=60, abd=180, hadd=135, ir=70, er=90),   # 肱骨相对胸廓（旋转相对肩胛）
    elbow=dict(flex=145, hyper=5),
    forearm=dict(pron=80, sup=85),                          # 从中立位（拇指朝上）量
    wrist=dict(flex=80, ext=70, radial=20, ulnar=30),
    mcp=dict(flex=90, flex_pinky=95, hyper=30, abd=20), pip=dict(flex=110, hyper=5), dip=dict(flex=80, hyper=10),   # 掌指屈曲从食指到小指递增（小指约 95）
    thumb_cmc=dict(flex=50, ext=45, abd=60), thumb_mcp=dict(flex=55, hyper=10), thumb_ip=dict(flex=80, hyper=15),
    # 下肢
    hip=dict(flex=120, ext=25, abd=45, add=30, ir=40, er=45),
    knee=dict(flex=150, hyper=8, tib_rot=30),               # 胫骨旋转只在屈膝时有（屈 90° 时约 ±30）
    ankle=dict(dorsi=20, dorsi_bent=38, plantar=50, inv=30, ev=18, rot=15),   # rot：足相对小腿绕小腿长轴（距下、跗中关节）
    # dorsi 是伸膝、不负重时（量角器）；屈膝蹲下、身体压在脚上时腓肠肌松了，能背屈到约 38°（负重弓步测试，Bennell et al. 1998,
    # Aust J Physiother 44:175，正常人约 35–45°）—— 屈膝 0→60° 之间线性过渡（limbs.dorsi_lim）
    mtp=dict(ext=80, flex=35),
)

def load_ref(colls=('Body Male - Realistic', 'Skeleton - Realistic')):
    with bpy.data.libraries.load(BUNDLE, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in colls]
    for c in dst.collections: bpy.context.scene.collection.children.link(c)
    bpy.context.view_layer.update()
    return {o.name: o for c in dst.collections for o in c.all_objects}

def pts(ob, mirror=False):
    """物体顶点的世界坐标（N×3），带 MIRROR 修改器的补上另一半。"""
    me = ob.data; a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); a = a.reshape(-1, 3)
    M = np.array(ob.matrix_world); a = a @ M[:3, :3].T + M[:3, 3]
    if mirror and any(m.type == 'MIRROR' for m in ob.modifiers): a = np.vstack([a, a * [-1, 1, 1]])
    return a

def sphere_fit(p):
    """最小二乘球心：|p|² = 2c·p + k。"""
    A = np.hstack([2 * p, np.ones((len(p), 1))]); b = (p ** 2).sum(1)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]; return sol[:3], math.sqrt(sol[3] + (sol[:3] ** 2).sum())

def ends(p):
    """沿主轴的两端（各取最外 12% 的点求平均），返回 (近端, 远端) 按 z 高的在前。"""
    c = p.mean(0); u = np.linalg.svd(p - c, full_matrices=False)[2][0]; t = (p - c) @ u
    lo, hi = np.quantile(t, 0.12), np.quantile(t, 0.88)
    a, b = p[t <= lo].mean(0), p[t >= hi].mean(0)
    return (a, b) if a[2] >= b[2] else (b, a)

def measure(R):
    """在骨骼模型上量关节中心（素材坐标），返回 {名字: np.array}。"""
    x0 = pts(R['GEO-skeletion.skull'])[:, 0].mean()                      # 骨骼的中线（素材里骨骼和身体并排摆着）
    g = lambda n: pts(R['GEO-skeletion.' + n]) - [x0, 0, 0]
    J = {}
    for k, sx in (('L', 1), ('R', -1)):
        fem = g(f'leg_femur.{k}'); top = fem[fem[:, 2] > fem[:, 2].max() - 0.06]
        head = top[np.abs(top[:, 0]) < np.median(np.abs(top[:, 0]))]          # 股骨头在内侧（大转子在外侧）
        J['hip' + k], J['hip_r' + k] = sphere_fit(head)
        J['trochanter' + k] = top[np.argmax(np.abs(top[:, 0]))]
        cond = fem[fem[:, 2] < fem[:, 2].min() + 0.03].mean(0)
        tib = g(f'leg_tibula.{k}'); plat = tib[tib[:, 2] > tib[:, 2].max() - 0.025].mean(0)
        J['knee' + k] = (cond + plat) / 2
        tal = g(f'foot_talus.{k}'); J['ankle' + k] = tal.mean(0) + [0, 0, 0.008]
        mts = [g(f'metatarsal.{i}.{k}') for i in range(1, 6)]
        J['ball' + k] = np.mean([m[np.argmin(m[:, 1])] for m in mts], 0) + [0, 0.006, 0.004]
        J['toe' + k] = g(f'distal.2.{k}')[:, 1].min() * np.array([0, 1, 0]) + J['ball' + k] * [1, 0, 1]
        J['heel' + k] = g(f'foot_calcaneus.{k}')[np.argmax(g(f'foot_calcaneus.{k}')[:, 1])]
        hum = g(f'arm_humerus.{k}'); top = hum[hum[:, 2] > hum[:, 2].max() - 0.05]
        head = top[np.abs(top[:, 0]) < np.median(np.abs(top[:, 0]))]
        J['shoulder' + k], J['shoulder_r' + k] = sphere_fit(head)
        J['elbow' + k] = hum[hum[:, 2] < hum[:, 2].min() + 0.025].mean(0) + [0, 0, 0.008]
        rad = g(f'arm_radius.{k}'); rlo = rad[rad[:, 2] < rad[:, 2].min() + 0.015].mean(0)
        carp = g(f'hand_center.{k}').mean(0)
        J['wrist' + k] = (rlo + carp) / 2
        cla = g(f'clavicle.{k}'); J['sc' + k], J['ac' + k] = cla[np.argmin(np.abs(cla[:, 0]))], cla[np.argmax(np.abs(cla[:, 0]))]
        for f in ('index', 'middle', 'ring', 'little', 'thumb'):
            chain = ['metacarpal', 'proximal'] + (['middle'] if f != 'thumb' else []) + ['distal']
            E = [ends(g(f'{b}.{f}.{k}')) for b in chain]
            J[f'{f}0{k}'] = E[0][0]                                            # 掌骨近端（腕掌关节）
            for i in range(1, len(E)): J[f'{f}{i}{k}'] = (E[i - 1][1] + E[i][0]) / 2   # 掌指、近节、远节指间关节
            J[f'{f}{len(E)}{k}'] = E[-1][1]                                    # 指尖
    vb = lambda n: (lambda p: np.array([0.0, p[:, 1][p[:, 1] < np.quantile(p[:, 1], 0.35)].mean(), p[:, 2].mean()]))(g(n))  # 椎体中心（前 1/3），中线 x=0
    J['L5'], J['L3'], J['L1'] = vb('spine_lumbar_l5'), vb('spine_lumbar_l3'), vb('spine_lumbar_l1')
    J['T12'], J['T6'], J['T1'] = vb('spine_thoracic_t12'), vb('spine_thoracic_6'), vb('spine_thoracic_t1')
    J['C7'], J['C1'] = vb('spine_cervical_c7'), vb('spine_cervical_c1')
    J['pelvis'] = (J['hipL'] + J['hipR']) / 2
    sk = g('skull'); J['vertex'] = sk[np.argmax(sk[:, 2])]
    J['skull_c'] = sk.mean(0)
    J['ischium'] = (lambda p: p[np.argmin(p[:, 2])])(g('hip'))
    J['_x0'] = x0
    return J

def report(J, body):
    """和 Drillis & Contini 比例表对照，打印出来。"""
    b = pts(body); H = b[:, 2].max() - b[:, 2].min(); z0 = b[:, 2].min()
    print(f'ANATOMY skull top {J["vertex"][2]:.3f} m, body top {b[:, 2].max():.3f} m, body x centre {b[:, 0].mean():.3f}, skeleton x centre {J["_x0"]:.3f}')
    hz = lambda p: (p[2] - z0) / H
    d = lambda a, c: float(np.linalg.norm(J[a] - J[c])) / H
    rows = [('shoulder', hz(J['shoulderL'])), ('elbow', hz(J['elbowL'])), ('wrist', hz(J['wristL'])), ('hip', hz(J['hipL'])), ('knee', hz(J['kneeL'])), ('ankle', hz(J['ankleL'])),
            ('upper_arm', d('shoulderL', 'elbowL')), ('forearm', d('elbowL', 'wristL')), ('hand', d('wristL', 'middle4L')), ('thigh', d('hipL', 'kneeL')), ('shank', d('kneeL', 'ankleL')),
            ('shoulder_width', d('shoulderL', 'shoulderR')), ('hip_width', d('hipL', 'hipR'))]
    print(f'ANATOMY height {H:.3f} m')
    for n, v in rows: print(f'ANATOMY {n:15s} measured {v:.3f}H ({v * H:.3f} m)   Drillis-Contini {DC[n]:.3f}H   diff {(v - DC[n]) * H * 100:+.1f} cm')
    return H
