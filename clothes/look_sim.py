"""look_sim.py <snapshot.npz> <out.jpg>: a fast look at a drape without Blender: front, side, back, and where warp or weft are stretched (red) or squeezed (blue). Snapshots come from sew.py --snap 95,150 --snapdir DIR. Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/look_sim.py a.npz a.jpg"""
import sys, cv2, numpy as np
from pathlib import Path
Z = np.load(sys.argv[1]); V, F = Z['v'], Z['f']; H = Path(__file__).resolve().parent; q = np.load(sys.argv[3] if len(sys.argv) > 3 else H / 'out/cache/A3_sim.npz'); R = np.concatenate([q['V|' + k] for k in q['keys']]); T = R[q['f']]; d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
g1, g2 = np.c_[d2[:, 1], -d2[:, 0]] / det[:, None], np.c_[-d1[:, 1], d1[:, 0]] / det[:, None]; G = np.stack([-g1 - g2, g1, g2], 1); W = np.einsum('tjd,tjk->tdk', G, V[F]); l = np.linalg.norm(W, axis=2) - 1; sh = np.degrees(np.arcsin(np.clip((W[:, 0] * W[:, 1]).sum(1) / np.linalg.norm(W, axis=2).prod(1), -1, 1)))
A = np.abs(det) / 2; big = A > np.median(A) * .3
for n, m in (('ordinary triangles', big), ('slivers', ~big)): m.any() and print(f'{n:18s} {m.mean() * 100:5.1f}%  weft {np.percentile(l[m, 0], [1, 50, 99]).round(3)}  warp {np.percentile(l[m, 1], [1, 50, 99]).round(3)}  shear deg {np.percentile(np.abs(sh[m]), [50, 90, 99]).round(1)}')
piece = np.repeat(np.arange(len(q['keys'])), [len(q['F|' + k]) for k in q['keys']]); w = np.abs(l).max(1) > .15
for i, k in enumerate(q['keys']): m = piece == i; print(f'   {k:22s} bad {w[m].mean() * 100:5.1f}%', end='' if i % 3 < 2 else '\n')
print(); P, S, Z0 = 720, *map(float, __import__('os').environ.get('VIEW', '4.6,82.5').split(',')); out = []
def draw(M, tri, col, yaw):
    c, s = np.cos(yaw), np.sin(yaw); x, y = M[:, 0] * c + M[:, 1] * s, -M[:, 0] * s + M[:, 1] * c; p = np.stack([P / 2 + x * S, 380 - (M[:, 2] - Z0) * S], -1); im = np.full((760, P, 3), 235, np.uint8); d = y[tri].mean(1)
    for i in np.argsort(-d): cv2.fillConvexPoly(im, np.round(p[tri[i]] * 16).astype(np.int32), col[i].tolist(), cv2.LINE_8, 4)
    return im
def shade(M, tri, yaw, base): n = np.cross(M[tri[:, 1]] - M[tri[:, 0]], M[tri[:, 2]] - M[tri[:, 0]]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9; c, s = np.cos(yaw), np.sin(yaw); L = np.array([-.55 * c + .6 * s, -.55 * s - .6 * c, .58]); return np.clip(base * (.25 + .75 * np.abs(n @ L))[:, None], 0, 255)
B, BF = Z['b'], Z['bf']; U = [np.load(p) for p in sys.argv[4:]]; nb = len(BF)
for u in U: BF = np.r_[BF, u['fw'] + len(B)]; B = np.r_[B, u['xw']]
M = np.r_[V, B]; tri = np.r_[F, BF + len(V)]
for yaw in (0, np.pi / 2.6, np.pi): out.append(draw(M, tri, np.r_[shade(V, F, yaw, np.array([[215, 175, 120.]])), shade(B, BF, yaw, np.where(np.arange(len(BF))[:, None] < nb, [[190, 195, 200.]], [[200, 225, 235.]]))], yaw))
e = l[np.arange(len(l)), np.abs(l).argmax(1)]; k = np.clip(e / .2, -1, 1)[:, None]; col = 225 + np.where(k > 0, k * [-200, -200, 0], -k * [0, -170, -200]); out.append(draw(V, F, np.clip(col, 0, 255), 0)); cv2.imwrite(sys.argv[2], np.hstack(out))
