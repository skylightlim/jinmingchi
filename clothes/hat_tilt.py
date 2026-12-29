"""hat_tilt.py: the smallest smooth tilt of the head that keeps the winged hat clear of paddle, hands and sleeves through a clip; the rest of the approved motion stays as it is.
  blender -b --factory-startup -P clothes/hat_tilt.py -- points [Bo]   once: writes the points of his hat (out/row/hat.npy, hat_Bo.npy)
  ~/.local/opt/hunyuan3d/env/bin/python clothes/hat_tilt.py Kelvin Row  -> metahuman/out/Kelvin_Row_tilt.json, used by rowbody.py (clip) and metahuman/jobs/tilt.py"""
import json, sys; from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H)); O = H / 'out/row'; O.mkdir(parents=True, exist_ok=True)
tag = lambda who: '' if who == 'Kelvin' else '_' + who
if 'points' in sys.argv:
    import bpy; T = tag((sys.argv[sys.argv.index('points') + 1:] or ['Kelvin'])[0])
    with bpy.data.libraries.load(str(H / f'out/C3{T}.blend')) as (a, b): b.objects = [f'C3{T}']
    m = b.objects[0].data; v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3) * 100; _, k = np.unique(np.round(v / 1.7), axis=0, return_index=True); np.save(O / f'hat{T}.npy', v[k]); print('hat', len(k), 'points'); sys.exit()
import rowbody; from scipy.spatial import cKDTree
who, clip = sys.argv[1:3]; B = rowbody.Body(who); G = B.clip(clip, tilt=False); n = len(G) - 1; J = json.loads((rowbody.M / f"retarget_{'Drummer' if clip == 'Drum' else 'Rower'}_{clip}_tools.json").read_text())['tools']; TOOL = []
for k, t in J.items(): m = rowbody.matrices(dict(enumerate(t)), range(len(t))); a, d, b = m[:, :3, 3], m[:, :3, 2], m[:, :3, 1]; TOOL += [(a, d, 117, 1.75), (a - 6.3 * b, b, 12.6, 1.7)] if k == 'paddle' else [(a, d, 42, 2.6)]          # start, direction, length, thickness; the paddle's grip bar counts too (it cut 1.6 cm into Bo's hat)
hat = np.load(O / f'hat{tag(who)}.npy').astype(float) * rowbody.FLIP
name = lambda k: B.names.index(k); neck, nod = name('neck_01'), name('head'); main = B.i[np.arange(len(B.v)), B.w.argmax(1)]; arm = np.array([any(k in b for k in ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for b in B.names])[main]; fore = np.array([any(k in b for k in ('upperarm', 'lowerarm')) for b in B.names])[main][arm]
S = np.array([(p, r) for p in np.arange(-6, 30.1, 3) for r in np.arange(-24, 15.1, 3)])            # lift the face, lean to his left (degrees)
def turns(p, r): p, r = np.radians(p) / 3, np.radians(r) / 3; a = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]]); b = np.array([[np.cos(r), 0, np.sin(r)], [0, 1, 0], [-np.sin(r), 0, np.cos(r)]]); return b @ a
R = np.array([turns(*s) for s in S])
def gap(i, R):
    """room between hat and paddle, hat and arm (sleeves count 1.5 cm) for each tilt R, in his chest's own axes"""
    c = G[i, name('spine_05')] @ B.back[name('spine_05')]; m = G[i, nod] @ B.back[nod]; w = hat @ m[:3, :3].T + m[:3, 3]; T = c[:3, :3] @ R @ c[:3, :3].T; o = [G[i, name(b), :3, 3] for b in ('neck_01', 'neck_02', 'head')]; T2 = T @ T; W = o[0] + (T @ (o[1] - o[0]) + T2 @ (o[2] - o[1]))[:, None] + np.einsum('sab,nb->sna', T2 @ T, w - o[2]);          # a third of the turn at each joint, just as rowbody.lean() does it
    pad = np.full(len(R), 30.)
    for p, d, long_, thick in TOOL: p, d = p[i], d[i]; t = np.clip((W - p) @ d, 0, long_); pad = np.minimum(pad, np.linalg.norm(W - p - t[..., None] * d, axis=2).min(1) - thick)
    b = B.skin(G[i])[arm]; b2 = b[::2]; f2 = fore[::2]; D, j = cKDTree(b2).query(W.reshape(-1, 3), distance_upper_bound=30); D = np.where(np.isinf(D), 30, D - np.where(f2[np.minimum(j, len(b2) - 1)], 1.5, 0)); return pad, D.reshape(len(R), -1).min(1)
Q = [gap(i, R) for i in range(n)]; step = ((S[:, None] - S[None]) ** 2).sum(2) * .12
def path(first):
    c = np.full(len(S), 1e9); c[first] = cost[0, first]; back = []
    for i in range(1, n): t = c[:, None] + step; k = t.argmin(0); back.append(k); c = t[k, np.arange(len(S))] + cost[i]
    c = c + step[:, first]; e = [int(c.argmin())]
    for k in back[::-1]: e.append(int(k[e[-1]]))
    return c.min(), e[::-1]
from scipy.interpolate import RegularGridInterpolator; from scipy.optimize import minimize
pp, rr = np.unique(S[:, 0]), np.unique(S[:, 1]); TAB = [[RegularGridInterpolator((pp, rr), x.reshape(len(pp), len(rr)), bounds_error=False, fill_value=None) for x in q] for q in Q]
def price(x):
    P = x.reshape(n, 2); d2 = np.roll(P, 1, 0) + np.roll(P, -1, 0) - 2 * P; d1 = np.roll(P, -1, 0) - P; c = .004 * (P ** 2).sum() + .05 * (d1 ** 2).sum() + .15 * (d2 ** 2).sum()
    for i in range(n):
        g, a = TAB[i][0](P[i])[0], TAB[i][1](P[i])[0]; c += 60 * max(1.1 - g, 0) ** 2 + 60 * max(.4 - a, 0) ** 2
    return c
def slope(x):
    # every frame's gap hangs on its own two numbers only
    P = x.reshape(n, 2); d2 = np.roll(P, 1, 0) + np.roll(P, -1, 0) - 2 * P; d1 = np.roll(P, -1, 0) - P; g = .008 * P + .1 * (np.roll(d1, 1, 0) - d1) + .3 * (np.roll(d2, 1, 0) + np.roll(d2, -1, 0) - 2 * d2); h = .05
    for i in range(n):
        for T_, w in ((TAB[i][0], 1.1), (TAB[i][1], .4)):
            v = T_([P[i], P[i] + [h, 0], P[i] - [h, 0], P[i] + [0, h], P[i] - [0, h]]); k = w - v[0]
            if k > 0: g[i] -= 120 * k * np.array([v[1] - v[2], v[3] - v[4]]) / (2 * h)
    return g.ravel()
cost = np.array([(S ** 2).sum(1) * .06 + 40 * np.clip(1.3 - p, 0, None) ** 2 + 40 * np.clip(.6 - a, 0, None) ** 2 for p, a in Q]); starts = [S[path(f)[1]].astype(float) for f in np.argsort(cost[0])[:6]] + [np.zeros((n, 2)) + q for q in ((0, 0), (10, -10), (10, 8), (20, 0))]; lim = [(-6, 30), (-24, 15)] * n
best = min((minimize(price, x.ravel(), jac=slope, bounds=lim, method='L-BFGS-B', options=dict(maxiter=400)) for x in starts), key=lambda r: r.fun); P = best.x.reshape(n, 2); print('smoothest way costs', round(best.fun, 1))          # the smoothest tilt that keeps the gap
z = int(np.where((S == 0).all(1))[0][0]); now = [gap(i, turns(*P[i])[None]) for i in range(n)]; print('frame: lift, lean | paddle before, now | arm or sleeve before, now'); [print(f'{i:3d}: {P[i, 0]:6.1f} {P[i, 1]:6.1f} | {Q[i][0][z]:5.1f} {now[i][0][0]:5.1f} | {Q[i][1][z]:5.1f} {now[i][1][0]:5.1f}') for i in range(n)]
v = np.abs(np.diff(np.r_[P, P[:1]], axis=0)).max(0); print('largest tilt', np.abs(P).max(0).round(1), 'fastest change per frame', v.round(1), '| least room: paddle', min(x[0][0] for x in now).round(1), 'arm', min(x[1][0] for x in now).round(1)); json.dump(dict(about='degrees: the face lifted, the head leaned to his left, about neck_01 in the chest\'s axes, spread over neck_01, neck_02 and head', tilt=np.r_[P, P[:1]].round(3).tolist()), open(rowbody.M / f'{who}_{clip}_tilt.json', 'w'))
