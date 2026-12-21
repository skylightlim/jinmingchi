# 第一步：Anny 人体模型（NAVER LABS Europe，Apache-2.0；脸部修形是 MakeHuman 的数据，CC0）上随机组合脸部修形，
# 量出每个修形在游戏脸部坐标里的位移（两眼中点为原点，x 朝前、y 朝上、z 朝本人右边，成年男子的米）。
# 重新生成 models/faces.bin：要 Python 3.12，pip install anny torch（CPU 版就行），然后依次运行
#   python tools/faces/facemodes.py && python tools/faces/facepca.py && python tools/faces/facegrid.py
import json, os, sys, time, torch, numpy as np, anny
D = os.environ.get('FACES_WORK', '/tmp/jmc-faces/'); os.makedirs(D, exist_ok=True)   # 中间文件放这里（FACES_WORK 可改）
OUT = D
t0 = time.time()
m = anny.Anny(local_changes="default", facial_actions="all").to(dtype=torch.float32)
L = list(m.local_change_labels); bi = {n: i for i, n in enumerate(m.bone_labels)}
FACE = ('cheek', 'chin', 'ear', 'eyebrows', 'eye', 'forehead', 'head', 'mouth', 'nose', 'jaw', 'lip')
base = lambda n: n[2:] if n[:2] in ('l-', 'r-') else n
face = [n for n in L if base(n).split('-')[0] in FACE]
print('face labels', len(face), sorted({base(n) for n in face}), flush=True)
ph = {k: 0.5 for k in m.phenotype_labels}; ph.update(gender=0.0, age=0.786)
P = torch.eye(4)[None, None].repeat(1, m.bone_count, 1, 1)
def run(lc=None):
    with torch.no_grad(): o = m(pose_parameters=P, phenotype_kwargs=ph, local_changes_kwargs=lc or {})
    return o['rest_vertices'][0].numpy().astype(np.float64), o['rest_bone_heads'][0].numpy().astype(np.float64)
V0, H0 = run()
up = int(np.argmax(V0.max(0) - V0.min(0)))
eL, eR = H0[bi['eye.L']], H0[bi['eye.R']]; mid = (eL + eR) / 2
z = eR - eL; z /= np.linalg.norm(z); y = np.zeros(3); y[up] = 1; y -= z * (y @ z); y /= np.linalg.norm(y); x = np.cross(y, z)
R = np.stack([x, y, z]); s = 0.066 / np.linalg.norm(eR - eL)
Q0 = (V0 - mid) @ R.T * s
if np.percentile(Q0[(np.abs(Q0[:, 2]) < 0.01) & (Q0[:, 1] > -0.06) & (Q0[:, 1] < -0.02), 0], 95) < 0:   # 鼻子应该朝 +x
    x = -x; z = -z; R = np.stack([x, y, z]); Q0 = (V0 - mid) @ R.T * s
head = np.where(np.linalg.norm((Q0 - [-0.05, -0.02, 0]) / [0.15, 0.18, 0.13], axis=1) < 1.15)[0]
print('eye dist', np.linalg.norm(eR - eL), 'scale', s, 'up axis', up, 'head verts', len(head), flush=True)
# Anny 脸上的标志点对游戏里的头（faces.js 开头的注释）：每个轴各拟合缩放和偏移
q = Q0[head]
mid_line = np.abs(q[:, 2]) < 0.006
nose = q[mid_line & (q[:, 1] < -0.01) & (q[:, 1] > -0.06)]; nose = nose[np.argmax(nose[:, 0])]
lip = q[mid_line & (q[:, 1] < nose[1] - 0.015) & (q[:, 1] > nose[1] - 0.045)]; lip = lip[np.argmax(lip[:, 0])]
chin = q[mid_line & (q[:, 1] < lip[1] - 0.025) & (q[:, 0] > lip[0] - 0.02)]; chin = chin[np.argmin(chin[:, 1])]   # 下巴前面最低的一点
top = q[np.argmax(q[:, 1])]; back = q[np.argmin(q[:, 0])]
ear = q[(np.abs(q[:, 1] + 0.02) < 0.02) & (q[:, 0] < -0.05)]; ear_z = np.abs(ear[:, 2]).max()
A = {'nose': nose.tolist(), 'lip': lip.tolist(), 'chin': chin.tolist(), 'top': top.tolist(), 'back': back.tolist(), 'ear_z': float(ear_z)}
print('anny landmarks', json.dumps({k: np.round(v, 3).tolist() for k, v in A.items()}), flush=True)
G = {'nose': (0.042, -0.035), 'lip': (0.033, -0.064), 'chin': (0.022, -0.112), 'top_y': 0.11, 'back_x': -0.16, 'ear_z': 0.08}
# 每个轴一个线性映射，过两眼中点（原点不动）：x 按鼻尖、后脑，y 按下巴、头顶，z 按两耳
sx = np.polyfit([nose[0], lip[0], chin[0], back[0]], [G['nose'][0], G['lip'][0], G['chin'][0], G['back_x']], 1)
sy = np.polyfit([nose[1], lip[1], chin[1], top[1]], [G['nose'][1], G['lip'][1], G['chin'][1], G['top_y']], 1)
sz = G['ear_z'] / ear_z
fitq = lambda Q: np.stack([np.polyval(sx, Q[:, 0]), np.polyval(sy, Q[:, 1]), Q[:, 2] * sz], 1)
fitd = lambda D: D * np.array([sx[0], sy[0], sz])
print('axis fits x', np.round(sx, 3), 'y', np.round(sy, 3), 'z', round(sz, 3), flush=True)
# 每个修形在 +1、-1 时的位移
pairs = {}
for n in face: pairs.setdefault(base(n), []).append(n)
Dp, Dm, names = [], [], []
for b, ns in sorted(pairs.items()):
    Vp, _ = run({n: 1.0 for n in ns}); Vm, _ = run({n: -1.0 for n in ns})
    dp = ((Vp - V0) @ R.T * s)[head]; dm = ((Vm - V0) @ R.T * s)[head]
    if np.abs(dp).max() < 1e-5 and np.abs(dm).max() < 1e-5: continue
    Dp.append(fitd(dp)); Dm.append(fitd(dm)); names.append(b)
Dp, Dm = np.array(Dp), np.array(Dm)
np.savez(OUT + 'face_raw.npz', Dp=Dp, Dm=Dm, q=q, names=np.array(names))
c = [float(np.sum(a * -b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)) for a, b in zip(Dp, Dm)]
print(len(names), 'modifiers; corr(+1, -(-1)) min/median', round(min(c), 3), round(float(np.median(c)), 3), 'max disp mm', round(float(np.abs(Dp).max() * 1000), 1), flush=True)
# 随机脸：每个修形取 N(0, 0.35)，夹在 [-1, 1]；位移在 -1、+1 两头之间按线性插（这一步的主成分只是初看，facepca.py 重算）
rng = np.random.default_rng(7); NS = 3000
W = np.clip(rng.normal(0, 0.35, (NS, len(names))), -1, 1)
X = np.einsum('sm,mvc->svc', np.maximum(W, 0), Dp) + np.einsum('sm,mvc->svc', np.maximum(-W, 0), Dm)
X = X.reshape(NS, -1); X -= X.mean(0)
U, S, VT = np.linalg.svd(X, full_matrices=False)
var = S ** 2 / (S ** 2).sum(); cum = np.cumsum(var)
K = int(np.searchsorted(cum, 0.9) + 1); K = min(max(K, 8), 16)
print('variance per mode', np.round(var[:20], 3), 'K', K, 'covers', round(float(cum[K - 1]), 3), flush=True)
sig = S[:K] / np.sqrt(NS - 1)
modes = (VT[:K] * sig[:, None]).reshape(K, len(head), 3)    # 每个主成分 1 个标准差的位移
Qf = fitq(q)
print('mode max |disp| mm', np.round(np.abs(modes).max((1, 2)) * 1000, 1), flush=True)
np.save(OUT + 'face_pts.npy', Qf.astype(np.float32)); np.save(OUT + 'face_modes.npy', modes.astype(np.float32))
json.dump({'names': names, 'K': K, 'var': var[:K].tolist(), 'landmarks': A, 'fit': [sx.tolist(), sy.tolist(), sz]}, open(OUT + 'face_meta.json', 'w'))
print('done', round(time.time() - t0), 's', flush=True)
