#!/usr/bin/env python3
"""check_dress.py: does anything poke through? Signed distance (cm, + = outside) of every draped layer to his real skin and to the layer worn below it.
Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/check_dress.py   (after sew.py and ties.py; about 10 seconds)"""
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
H = Path(__file__).resolve().parent; MH = H.parent / 'metahuman/out'; C = H / 'out/cache/Kelvin'
def read(p):
    b = p.read_bytes(); n, t = np.frombuffer(b, '<i4', 2); v = np.frombuffer(b, '<f4', n * 3, 8).reshape(-1, 3).astype(float); return v * [1, -1, 1], np.frombuffer(b, '<i4', t * 3, 8 + 12 * n).reshape(-1, 3)[:, ::-1]
def dense(v, f):
    """points and outward normals: corners and middles of the triangles"""
    t = v[f]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12; return np.r_[t.mean(1), t[:, 0], t[:, 1], t[:, 2]], np.r_[n, n, n, n]
def outward(v, f, c=None):
    a = v[f]; s = np.einsum('ij,ij->i', a[:, 0] - (v.mean(0) if c is None else c), np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])).sum(); return f if s > 0 else f[:, ::-1]
def look(name, top, below, reach=6.0, least=0.0):
    P, N = below; d, i = cKDTree(P).query(top, distance_upper_bound=reach, workers=6); k = np.isfinite(d); s = np.einsum('ij,ij->i', top[k] - P[i[k]], N[i[k]]); d = d[k]; s = np.where(np.abs(s) > .5 * d, s, d * np.sign(s) * .0 + s)
    bad = s < least - .02; w = top[k][bad]; print(f"{'ok ' if bad.mean() < .002 else 'LOOK'} {name:34s} nearest {s.min():6.2f} cm, inside {bad.mean() * 100:5.2f} % of {k.sum()} points" + (f', worst around {w[s[bad].argmin()].round(0)}' if bad.any() else ''))
body = read(MH / 'Kelvin_rest.bin'); v, f = read(MH / 'Kelvin_head.bin'); head = v, f[(f < 24049).all(1)]
body = dense(body[0], outward(*body)); head = dense(head[0], outward(head[0], head[1], np.array([0, 0, 168.])))
S = {k: np.load(C / f'{k}_sim.npz') for k in ('B2', 'B3', 'B5')}; X = {k: z['xw'] for k, z in S.items()}
skin = np.r_[body[0], head[0]], np.r_[body[1], head[1]]      # one skin: the head's lower rim is the body's upper rim
look('trousers over skin', X['B2'], skin); look('jacket over skin', X['B3'], skin)
z = S['B2']; look('jacket over trousers', X['B3'][X['B3'][:, 2] < z['xw'][:, 2].max() - 1], dense(z['xw'], z['fw'])); look('headcloth over head', X['B5'], head)
w = X['B5'][:, 2] > 178; print('headcloth above the scalp: least room for hair %.1f cm (crown)' % cKDTree(head[0]).query(X['B5'][(X['B5'][:, 2] > 174) & (X['B5'][:, 2] < 180)])[0].min())
