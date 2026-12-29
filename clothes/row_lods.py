"""row_lods.py: lighter versions of a moving outfit (clothes/row_loop.py), for a man who is far away. They use the points of the approved outfit, so the same two pictures move them.
clothes/out/row/<run>_lods.npz: tri1, tri2, ... with name, uv, gold; how far the surface moves (cm) is printed. Then row_lods_fbx.py. Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/row_lods.py Kelvin_Loop [...]"""
import subprocess, sys, tempfile; from pathlib import Path
import numpy as np; from scipy.spatial import cKDTree
H = Path(__file__).resolve().parent; ROW = H / 'out/row'; M = Path.home() / '.local/opt/meshoptimizer/src'; EXE = H / 'out/lighten'; WANT = (80000, 26000, 8000, 3000)          # the first three that are smaller than the outfit
if not EXE.exists() or EXE.stat().st_mtime < (H / 'lighten.cpp').stat().st_mtime: subprocess.run(['g++', '-std=c++20', '-O3', '-march=native', f'-I{M}', str(H / 'lighten.cpp'), *map(str, sorted(M.glob('*.cpp'))), '-o', str(EXE), '-pthread'], check=True)
def spread(P, t, n, rng): a, b, c = (P[t[:, i]] for i in range(3)); s = np.linalg.norm(np.cross(b - a, c - a), axis=1); i = rng.choice(len(t), n, p=s / s.sum()); u, v = rng.random((2, n, 1)); f = u + v > 1; u, v = np.where(f, 1 - u, u), np.where(f, 1 - v, v); return a[i] + u * (b[i] - a[i]) + v * (c[i] - a[i])
for run in sys.argv[1:]:
    Z = np.load(ROW / f'{run}_baked.npz'); pos, tri, name, uv, gold = (Z[k] for k in ('pos', 'tri', 'name', 'uv', 'gold')); F, P, _ = pos.shape; size = float(np.ptp(pos[0], 0).max()); slots, s = np.unique(name, return_inverse=True)
    key = np.c_[tri.ravel(), np.round(uv.reshape(-1, 2) * 1e4), np.round(gold.reshape(-1, 2) * 1e4), np.repeat(s, 3)].astype(np.int64); _, first, own = np.unique(key, axis=0, return_index=True, return_inverse=True); own = own.reshape(-1, 3); point = tri.ravel()[first]
    q = [F // 4, F // 2, 3 * F // 4]; e = pos[0][tri]; fn = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]); nor = np.zeros((P, 3)); [np.add.at(nor, tri[:, i], fn) for i in range(3)]; nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    A = np.c_[(*[pos[k][point] / size for k in q], nor[point], gold.reshape(-1, 2)[first], uv.reshape(-1, 2)[first])].astype('f4'); W = np.r_[np.full(9, .8), np.full(3, .02), np.full(2, .3), np.full(2, .004)].astype('f4')
    with tempfile.TemporaryDirectory() as d:
        with open(f'{d}/in', 'wb') as f: np.array([P, len(tri), F, len(point), A.shape[1]], 'i4').tofile(f); [a.tofile(f) for a in (pos.astype('f4'), tri.astype('i4'), point.astype('i4'), own.astype('u4'), A, W)]
        print(run, flush=True); subprocess.run([str(EXE), f'{d}/in', f'{d}/out', str(max(8, 960 // F)), *map(str, [w for w in WANT if w < len(tri)][:3])], check=True); r = np.fromfile(f'{d}/out', 'u4')
    L = []; i = 0
    while i < len(r): n = int(r[i]); L.append(r[i + 1:i + 1 + 3 * n].reshape(-1, 3).astype(int)); i += 1 + 3 * n
    out = {}; rng = np.random.default_rng(1)
    for l, c in enumerate(L):
        out |= {f'tri{l}': point[c], f'name{l}': name.astype(str)[first[c[:, 0]] // 3], f'uv{l}': uv.reshape(-1, 2)[first[c]], f'gold{l}': gold.reshape(-1, 2)[first[c]]}
        if l: far = [np.concatenate([cKDTree(spread(pos[k], point[L[0]], 400000, rng)).query(spread(pos[k], point[c], 30000, rng), workers=8)[0]]) for k in (0, F // 3, 2 * F // 3)]; print(f'  version {l}: {len(c)} triangles, its surface lies off the full one by', *(np.percentile(x, (50, 95, 99.5)).round(2) for x in far), 'cm (half, 95 %, 99.5 % of the places, three frames)', flush=True)
    np.savez_compressed(ROW / f'{run}_lods.npz', **out)
