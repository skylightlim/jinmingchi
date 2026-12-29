"""check_hull.py: the finished hull against spec.json and against the four rowers through their whole stroke (check_crew.npz). Run: ~/.local/opt/hunyuan3d/env/bin/python boat/check_hull.py"""
import json, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from hullform import section
H = Path(__file__).resolve().parent; S = json.loads((H / 'spec.json').read_text()); M = np.load(H / 'out/hull_mesh.npz'); Z = np.load(H / 'check_crew.npz', allow_pickle=True); bad = 0
def ok(n, c, v=''):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + n, v)
o, r, st, fl, fb, fr = (M[k] for k in ('hull_outside', 'rail', 'seats', 'floor_boards', 'foot_blocks', 'frames'))
ok('length 1200', abs(np.ptp(o[:, 0]) - 1200) < .1, np.ptp(o[:, 0])); ok('beam 132', abs(np.ptp(o[:, 2]) - 132) < .6, round(np.ptp(o[:, 2]), 1)); ok('beam over the rail 137.6', abs(np.ptp(r[:, 2]) - 137.6) < .1, round(np.ptp(r[:, 2]), 1))
x = np.round(r[:, 0]); u = np.unique(x); z, y, _ = section(u, [1.]); k = np.searchsorted(u, x); ok('rail not higher than 4.8 above the planks, not wider than 2.8', (r[:, 1] - y[k, 0]).max() < 4.81 and (np.abs(r[:, 2]) - z[k, 0]).max() < 2.81, ((r[:, 1] - y[k, 0]).max().round(2), (np.abs(r[:, 2]) - z[k, 0]).max().round(2)))
for q in S['thwarts']['list']: m = (st[:, 0] > q['x_from'] - .1) & (st[:, 0] < q['x_to'] + .1) & (st[:, 1] > 17.95); ok(q['seat'] + ' top at 22', abs(st[m, 1].max() - 22) < .05, st[m, 1].max().round(2))
low = (fl[:, 0] > -339) & (fl[:, 0] < 301); ok('rower boards at -5.5', abs(fl[low, 1].max() + 5.5) < .2, fl[low, 1].max().round(2)); ok('foot blocks at -1.5', abs(fb[:, 1].max() + 1.5) < .05, fb[:, 1].max().round(2))
u = np.unique(fl[:, 0].round()); z, y, _ = section(u, np.linspace(0, 1, 200)); w = np.array([np.interp(p[1], y[i], z[i]) for p, i in zip(fl, np.searchsorted(u, fl[:, 0].round()).clip(0, len(u) - 1))]); ok('boards stay inside the planks', (w - np.abs(fl[:, 2])).min() > 2.0, round(float((w - np.abs(fl[:, 2])).min()), 2))
V = Z['Rower_v'] * 100; B = Z['Rower_bones'][Z['Rower_b']].astype(str); A = Z['Rower_mats'][Z['Rower_m']].astype(str); k = (A != 'PaddleWood') & (B != 'paddle') & (V[:, 1] < 60); V, B, A = V[k], B[k], A[k]; F, L, TH, s = S['frames'], S['rail'], S['planking']['thickness'], np.linspace(0, 1, 600)
for q in S['crew']['rowers']:                                                                     # depth inside the timber; the body may touch by .5 cm as in check.py; the old costume only gets a note
    P = V * [1, 1, 1 if q['paddles_to'] == 'starboard' else -1] + [q['x'], q['y'], q['z']]; deep = {'body': [0., ''], 'old costume': [0., '']}
    def note(dep, a, b, what):
        for n, m in (('body', a == 'Palette'), ('old costume', a != 'Palette')):
            if m.any() and dep[m].max() > deep[n][0]: deep[n] = [round(float(dep[m].max()), 2), what + ' / ' + b[m][dep[m].argmax()]]
    for x0 in F['x']:
        m = np.abs(P[:, 0] - x0) < F['width'] / 2
        if not m.any(): continue
        z, y, _ = section(x0, s); C = np.c_[z[0], y[0]]; p = np.c_[np.abs(P[m, 2]), P[m, 1]]; d, j = cKDTree(C).query(p); t = np.gradient(C, axis=0); n = np.c_[-t[:, 1], t[:, 0]]; inn = (((p - C[j]) * n[j]).sum(1) > 0) & (p[:, 1] < C[-1, 1]); note(np.where(inn, TH + F['depth'] - d, 0), A[m], B[m], f'frame {x0}')
    c = np.unique(np.round(P[:, 0])); z, y, _ = section(c, [1.]); i = np.searchsorted(c, np.round(P[:, 0])); a, b = np.abs(P[:, 2]) - z[i, 0], P[:, 1] - y[i, 0]; note(np.minimum.reduce([a + L['inboard_of_plank_face'], L['outboard_of_plank_face'] - a, b, L['height'] - b]), A, B, 'rail')
    ok(f"{q['name']}: body clear of frames and rail", deep['body'][0] <= .5, deep)
print('ALL OK' if not bad else f'{bad} FAILED')
