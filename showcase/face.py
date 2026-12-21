# 展示镜头里的脸：把游戏着色器里的脸形（src/faces.js 的 faceField 里固定的部分 + faceIdeal）搬到 Blender，直接改网格。
# 男：宋代男装图（references/images.jpg）7 位男子脸的平均比例；女：references/ 里女星正脸的平均比例（参考图不在仓库里）。只取比例，不照任何一个人。
# 头部坐标同 faces.js：两眼中点为原点，x 朝前，y 朝上，z 朝这个人的右手边；单位是「标准头」的米（两眼距 6.58 cm）。
import bpy, numpy as np
from mathutils import Vector

def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3 - 2 * t)
def G(d, r): t = d / np.asarray(r); return np.exp(-(t * t).sum(-1))

# 在游戏的基础上再补的量（展示镜头里人脸是素材原样的高精度网格，量出来和参考的差同游戏里不一样）。按测量结果调：
EXTRA = dict(brow=0.0, lid=0.36, chin_narrow=0.0, nose=0.0018, philtrum=-0.0010, chin_up=0.0, up_lip=0.0007, lo_lip=0.0016, mouth=0.0015)   # 男：量出来眼裂高 34%、人中长 21%、上唇薄下唇厚

def field(q, female):
    """q: (n,3) 头部坐标。返回位移 (n,3)。faceField 里与个人随机数无关的部分 + faceIdeal。"""
    wf, wm = (1.0, 0.0) if female else (0.0, 1.0); fem = wf
    m = q.copy(); m[:, 2] = np.abs(q[:, 2]); Lz = np.where(q[:, 2] < 0, -1.0, 1.0)
    D = np.zeros_like(q)
    # faceField 固定部分（个人随机项取 0，即平均脸）
    D[:, 0] += 0.0025 * (0.5 - fem) * G(m - [0.018, 0.02, 0.026], [0.015, 0.012, 0.03])          # 眉弓
    D[:, 1] += (-.0015 - .003 * fem + .0018 * (1 - sm(.016, .034, m[:, 2]))) * G(m - [0.013, 0.019, 0.034], [0.022, 0.011, 0.027])
    seam = q[:, 1] + (.0676 if female else .0714)
    D[:, 1] -= .51 * seam * G(np.stack([q[:, 0] - .023, seam, q[:, 2]], -1), [.011, .005, .021])  # 上下唇贴拢
    D[:, 1] += .0016 * G(m - [0.022, -0.071, 0.025], [0.022, 0.014, 0.014])                       # 嘴角微微上扬
    # faceIdeal
    front = sm(-0.075, -0.025, q[:, 0])
    yn = .0055 if female else .0032 + EXTRA['nose']; ym = .0028 if female else .0035 + EXTRA['philtrum']; yc = -.001 if female else .003 - EXTRA['chin_up']
    y = -q[:, 1]
    drop = np.where(y < .042, yn * sm(.012, .042, y), np.where(y < .072, yn + (ym - yn) * (y - .042) / .03,
           np.where(y < .11, ym + (yc - ym) * (y - .072) / .038, yc * (1 - sm(.11, .16, y)))))
    D[:, 1] -= drop * front
    D[:, 1] += ((.0056 if female else .0063) + EXTRA['brow']) * G(m - [.016, .021, .031], [.022, .0125, .028]) * front
    if female:
        lipZ = 1 - sm(.016, .028, m[:, 2]); lipX = sm(.012, .024, q[:, 0])
        upT = sm(-.0676, -.0615, q[:, 1]) * (1 - sm(-.058, -.049, q[:, 1]))
        loT = sm(-.0676, -.0745, q[:, 1]) * (1 - sm(-.084, -.094, q[:, 1]))
        D[:, 1] += lipZ * lipX * (.0016 * upT - .0016 * loT)
        D[:, 0] += lipZ * .0010 * (G(q - [.031, -.064, 0], [.006, .004, .016]) + G(q - [.029, -.078, 0], [.007, .005, .015]))
        D[:, 2] += Lz * .0024 * G(m - [.022, -.072, .025], [.009, .007, .007])
        D[:, 2] -= Lz * .0048 * G(m - [.012, -.104, .022], [.022, .016, .016])
        D[:, 2] -= Lz * .0034 * G(m - [-.012, -.094, .044], [.022, .02, .02])
        D[:, 2] -= Lz * (.0026 * G(m - [-.035, -.088, .05], [.022, .022, .02]) + .0012 * G(m - [0, -.072, .05], [.02, .018, .016]))
        D[:, 0] -= .0012 * G(q - [.018, -.112, 0], [.016, .012, .03])
    else:
        D[:, 2] -= Lz * EXTRA['chin_narrow'] * G(m - [.012, -.104, .022], [.022, .016, .016])
        # 唇：上唇从唇缝往上厚一点，下唇底边往上收一点
        s0 = -.0714; up = sm(s0, s0 + .006, q[:, 1]) * (1 - sm(s0 + .01, s0 + .019, q[:, 1])); lo = sm(s0 - .006, s0 - .013, q[:, 1]) * (1 - sm(s0 - .017, s0 - .025, q[:, 1]))
        lz = (1 - sm(.018, .03, m[:, 2])) * sm(.012, .024, q[:, 0])
        D[:, 1] += lz * (EXTRA['up_lip'] * up + EXTRA['lo_lip'] * lo)
        D[:, 2] -= Lz * EXTRA['mouth'] * G(m - [.022, -.072, .025], [.009, .008, .008])   # 嘴角往里收（参考里嘴小）
    if not female and EXTRA['lid']:   # 上眼睑沿眼球往下转（绕眼球心），眼裂矮一些；眼球本身不动
        e = np.array([0.0, 0.0, 0.033]); rel = m - e
        wl = G(rel - [.0105, .0055, 0], [.009, .0065, .014]) * sm(-.001, .004, rel[:, 1]) * sm(-.004, .004, rel[:, 0])
        th = -EXTRA['lid'] * wl; c, s_ = np.cos(th), np.sin(th)
        nx = rel[:, 0] * c - rel[:, 1] * s_; ny = rel[:, 0] * s_ + rel[:, 1] * c
        D[:, 0] += nx - rel[:, 0]; D[:, 1] += ny - rel[:, 1]
    near = np.linalg.norm((q - [-0.05, -0.02, 0.0]) / [0.15, 0.18, 0.13], axis=1) < 1.1
    return D * near[:, None]

def frame(eyes):
    """两眼中点（世界坐标）和头的缩放（两眼距 / 6.58 cm）。眼球心取网格中心。"""
    cs = [sum((e.matrix_world @ v.co for v in e.data.vertices), Vector()) / len(e.data.vertices) for e in eyes]
    return (cs[0] + cs[1]) / 2, (cs[0] - cs[1]).length / 0.0658

def reface(parts, female=False):
    """parts：一个人的零件（静止姿势）。改身体、眉毛的网格；眼球是刚体不动。"""
    eyes = [o for o in parts if '.eye.' in o.name]
    c, w = frame(eyes)
    for o in parts:
        k = o.name.split('.', 1)[1].split('.')[0]
        if k not in ('Body', 'Brow') or o.type != 'MESH': continue
        me = o.data; n = len(me.vertices)
        co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        M = np.array(o.matrix_world); R = M[:3, :3]; t = M[:3, 3]
        wco = co @ R.T + t
        d = (wco - np.array(c)) / w
        q = np.stack([d[:, 0], d[:, 2], -d[:, 1]], -1)            # Blender（x 前、y 左、z 上）→ 头部坐标（x 前、y 上、z 右）
        D = field(q, female) * w
        Dw = np.stack([D[:, 0], -D[:, 2], D[:, 1]], -1)
        co = co + Dw @ np.linalg.inv(R).T
        me.vertices.foreach_set('co', co.ravel()); me.update()
    print(f'REFACE {parts[0].get("figure")}: frame {tuple(round(x, 3) for x in c)} scale {w:.3f}', 'female' if female else 'male')
