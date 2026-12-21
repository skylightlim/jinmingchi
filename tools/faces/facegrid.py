# 第三步：把主成分（点 + 位移）插到脸部坐标里的三维网格上，写 models/faces.bin（src/faces.js 的 loadFaceGrid 读）。
# 格式：uint32 头长、JSON 头、补齐到 4 字节，然后是半精度 RGBA：下标 ((s*nz + z)*ny + y)*nx + x，第 j = 4s+c 个分量是第 j//3 个主成分的第 j%3 个坐标
# 用法：python tools/faces/facegrid.py [格距，默认 0.0125 米] [输出，默认 models/faces.bin]
import json, os, sys, numpy as np
D = os.environ.get('FACES_WORK', '/tmp/jmc-faces/'); os.makedirs(D, exist_ok=True)   # 中间文件放这里（FACES_WORK 可改）
Q = np.load(D + 'face_pts.npy').astype(np.float64); M = np.load(D + 'face_modes.npy').astype(np.float64)   # (n,3), (K,n,3)
meta = json.load(open(D + 'face_meta.json')); K = M.shape[0]; K = min(K, 12); M = M[:K]
h = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0125
lo = Q.min(0) - 0.02; hi = Q.max(0) + 0.02
n = np.ceil((hi - lo) / h).astype(int) + 1
gx, gy, gz = [lo[i] + h * np.arange(n[i]) for i in range(3)]
G = np.stack(np.meshgrid(gx, gy, gz, indexing='ij'), -1).reshape(-1, 3)        # (格数, 3)；下面转置后 x 变化最快
C = np.array([-0.05, -0.02, 0.0]); sig = 0.007
out = np.zeros((len(G), K, 3)); fall = np.zeros(len(G))
for a in range(0, len(G), 800):
    g = G[a:a + 800]; d2 = ((g[:, None, :] - Q[None]) ** 2).sum(-1)              # (b, n)
    w = np.exp(-(d2 - d2.min(1, keepdims=True)) / (2 * sig * sig))                 # 最近的点权重为 1，深处也不下溢
    out[a:a + 800] = np.einsum('bn,knc->bkc', w, M) / w.sum(1)[:, None, None]
    i = d2.argmin(1); p = Q[i]; dn = np.sqrt(d2.min(1)); outward = ((g - p) * (p - C)).sum(1) > 0
    fall[a:a + 800] = np.where(outward, np.clip((0.04 - dn) / 0.025, 0, 1), 1.0)   # 头外 1.5 cm 以内全跟、4 cm 以外不动；头里面跟最近的皮肤
out *= fall[:, None, None]
grid = out.reshape(n[0], n[1], n[2], K * 3).transpose(2, 1, 0, 3)                 # (nz, ny, nx, 3K)
S = int(np.ceil(K * 3 / 4)); pad = np.zeros(grid.shape[:3] + (S * 4 - K * 3,)); grid = np.concatenate([grid, pad], -1)
tex = grid.reshape(n[2], n[1], n[0], S, 4).transpose(3, 0, 1, 2, 4).astype(np.float16)   # (S, nz, ny, nx, 4)
hdr = json.dumps({'K': K, 'S': S, 'nx': int(n[0]), 'ny': int(n[1]), 'nz': int(n[2]), 'lo': lo.round(5).tolist(), 'h': h,
                  'var': [round(v, 4) for v in meta['var'][:K]], 'src': 'Anny (NAVER LABS Europe, Apache-2.0) / MakeHuman face modifiers (CC0): PCA of 3000 random faces'}).encode()
hdr += b' ' * ((4 - (len(hdr) + 4) % 4) % 4)
with open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models', 'faces.bin'), 'wb') as f:
    f.write(np.uint32(len(hdr)).tobytes()); f.write(hdr); f.write(tex.tobytes())
print('grid', n.tolist(), 'S', S, 'bytes', 4 + len(hdr) + tex.nbytes, 'max |d| mm', round(float(np.abs(out).max() * 1000), 1))
