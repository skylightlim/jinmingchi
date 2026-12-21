# 第二步：主成分分析（前脸权重 1、别处 0.35；去掉整个头平移、转动这类修形），取前 12 个，每个存 1 个标准差的位移。
# 重新生成 models/faces.bin：要 Python 3.12，pip install anny torch（CPU 版就行），然后依次运行
#   python tools/faces/facemodes.py && python tools/faces/facepca.py && python tools/faces/facegrid.py
import json, os, numpy as np
D = os.environ.get('FACES_WORK', '/tmp/jmc-faces/'); os.makedirs(D, exist_ok=True)   # 中间文件放这里（FACES_WORK 可改）
R = np.load(D + 'face_raw.npz'); Dp, Dm, q, names = R['Dp'], R['Dm'], R['q'], [str(x) for x in R['names']]
meta = json.load(open(D + 'face_meta.json')); sx, sy, sz = meta['fit']
qf = np.stack([np.polyval(sx, q[:, 0]), np.polyval(sy, q[:, 1]), q[:, 2] * sz], 1)
eyes = [np.array([sx[1], sy[1], s * 0.033 * sz]) for s in (-1, 1)]
near = np.zeros(len(qf), bool)
for e in eyes: near |= np.linalg.norm(qf - e, axis=1) < 0.02
keep, sig = [], []
for i, n in enumerate(names):
    if n.startswith(('head-trans', 'head-angle')) or n in ('mouth-trans-out', 'nose-trans-out', 'chin-trans-out') or (n.startswith('eye-') and n not in ('eye-trans-up', 'eye-trans-out')): continue   # 整个头挪、转不是脸形；嘴、鼻往一边歪也不要；眼睑形状不要（网格太粗，眼球会陷进去；眼睑另有 faces.js 手调的）
    keep.append(i); sig.append(0.15 if n.startswith(('head-scale', 'head-back')) else 0.2 if n.startswith('ear') else 0.45 if n.startswith(('nose', 'mouth', 'chin', 'eye', 'cheek', 'eyebrows')) else 0.3)
Dp, Dm, names, sig = Dp[keep], Dm[keep], [names[i] for i in keep], np.array(sig)
Dp -= Dp[:, near].mean(1, keepdims=True); Dm -= Dm[:, near].mean(1, keepdims=True)   # 眼睛不动，脸围着眼睛变
rng = np.random.default_rng(11); NS = 4000
W = np.clip(rng.normal(0, 1, (NS, len(names))) * sig, -1, 1)
X = (np.einsum('sm,mvc->svc', np.maximum(W, 0), Dp) + np.einsum('sm,mvc->svc', np.maximum(-W, 0), Dm)).reshape(NS, -1)
X -= X.mean(0)
# 看脸主要看正面（鼻、嘴、眼、颧、下巴）：PCA 里正脸的位移算满，耳朵、两侧、后脑只算 0.35
om = np.where((qf[:, 0] > -0.04) & (np.abs(qf[:, 2]) < 0.07), 1.0, 0.35); omx = np.repeat(om, 3)
U, S, VT = np.linalg.svd(X * omx, full_matrices=False)
var = S ** 2 / (S ** 2).sum(); cum = np.cumsum(var); K = 12
print(len(names), 'modifiers kept; weighted variance', np.round(var[:14], 3), 'K=12 covers', round(float(cum[K - 1]), 3))
modes = (U[:, :K].T @ X).reshape(K, len(qf), 3) / np.sqrt(NS - 1)   # 每个模式分数单位方差时、不加权的原空间里的位移（X 对分数回归）
# 每个主成分主要是哪几个修形带出来的（主成分得分和修形权重的相关系数）
sc = U[:, :K] * S[:K]
for k in range(K):
    c = np.array([np.corrcoef(sc[:, k], W[:, j])[0, 1] for j in range(len(names))]); top = np.argsort(-np.abs(c))[:3]
    print(f'mode {k}: max {np.abs(modes[k]).max()*1000:.1f} mm  ', ', '.join(f'{names[j]} {c[j]:+.2f}' for j in top))
np.save(D + 'face_pts.npy', qf.astype(np.float32)); np.save(D + 'face_modes.npy', modes.astype(np.float32))
meta.update(K=K, var=var[:K].tolist(), names_used=names); json.dump(meta, open(D + 'face_meta.json', 'w'))
