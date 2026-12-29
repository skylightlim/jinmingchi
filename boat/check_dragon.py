"""check_dragon.py: the dragon's head and tail against what stands near them (spec.json) and against the drummer in motion (check_crew.npz). Run: ~/.local/opt/hunyuan3d/env/bin/python boat/check_dragon.py          (seconds)"""
import json, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
from hullform import section
H = Path(__file__).resolve().parent; S = json.loads((H / 'spec.json').read_text()); M = np.load(H / 'out/dragon_mesh.npz'); Z = np.load(H / 'check_crew.npz', allow_pickle=True); bad = 0
def ok(n, c, v=''):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + n, v)
def mids(g): v, t = M[g + '_v'].astype(float), M[g + '_t']; return np.r_[v, v[t].mean(1)]
head, tail = mids('head'), mids('tail'); where = lambda P, i: P[i].round(0).tolist()
def clear(name, P, d, need): i = int(d.argmin()); ok(name, d[i] > need, f'{d[i]:.1f} cm, nearest dragon point {where(P, i)}')
def bar(P, a, b, r): a, b = np.asarray(a, float), np.asarray(b, float); t = np.clip((P - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1) - r
for g in ('head', 'tail', 'eye'): ok(g + ': no broken numbers', np.isfinite(M[g + '_v']).all() and M[g + '_t'].max() < len(M[g + '_v']))
for g in ('head', 'tail', 'eye'):                                                                # Unreal hides faces that look inwards
    v, t, piece = M[g + '_v'].astype(float), M[g + '_t'], M[g + '_piece']; fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); mid = v[t].mean(1); k = piece[t[:, 0]]; c = np.stack([np.bincount(piece, v[:, i]) for i in range(3)], 1) / np.bincount(piece)[:, None]; vol = np.bincount(k, ((mid - c[k]) * fn).sum(1), minlength=len(c)); ok(f'{g}: pieces look outwards', (vol <= 0).mean() < .01, f'{(vol <= 0).sum()} of {len(c)} doubtful')
q = S['dragon_head']['snout_tip']; p = np.array([q['x'], q['y'], 0.]); d = np.linalg.norm(head - p, axis=1).min(); front = head[np.abs(head[:, 2]) < 12][:, 0].max(); ok('the mouth opens at the point that takes the prize', 3 < d < 25 and abs(front - p[0]) < 15, f'nearest carving {d:.1f} cm, front of the head at x {front:.0f}')
L = S['lanterns']; r, h = L['radius'], L['height']
for c in L['bow_pair']: c = np.array(c, float); e = np.abs(head - c) - [r, h / 2, r]; clear(f'lantern {c.tolist()} hangs free', head, np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0), 2.)
y = L['yard']; far = np.abs(head[:, 2]) > 24; clear('the lantern yard outside the neck', head[far], bar(head[far], [y['x'], y['y'], -y['length'] / 2], [y['x'], y['y'], y['length'] / 2], y['radius']), 1.)
F = S['flags']['team_flag']; e = np.c_[np.maximum(F['pole_x'] - F['flag_length'] - tail[:, 0], tail[:, 0] - F['pole_x']), F['flag_top_y'] - F['flag_height'] - tail[:, 1], np.abs(tail[:, 2]) - 30]; clear('the flag flies above the tail (30 cm to each side)', tail, np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0), 5.)
O = S['steering_oar']; pv = np.array(O['pivot'], float); D = []
for yaw in np.linspace(-1, 1, 5) * O['swing_degrees']['yaw']:
    for pit in np.linspace(-1, 1, 3) * O['swing_degrees']['pitch']: a, b = np.radians([yaw, pit]); Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]); Rz = np.array([[np.cos(b), -np.sin(b), 0], [np.sin(b), np.cos(b), 0], [0, 0, 1]]); u, w = (pv + (Ry @ Rz @ (np.array(O[k], float) - pv)) for k in ('handle_end', 'tip')); D.append(bar(tail, u, w, O['shaft_radius_blade']))
clear('the steering oar swings free', tail, np.min(D, 0), 1.)
s = S['crew']['steersman']; clear('the steersman (60 cm across, up to 175)', tail, np.maximum.reduce([np.abs(tail[:, 0] - s['x']) - 30, np.abs(tail[:, 2]) - 30, tail[:, 1] - 175 - s['y']]), 5.)
P = Z['Drummer_v'] * 100; o = S['crew']['drummer']; x = np.c_[-P[:, 0] + o['x'], P[:, 1] + o['y'], -P[:, 2] + o['z']]; d, i = cKDTree(np.unique(head.round(1), axis=0), balanced_tree=False, compact_nodes=False).query(x); ok('the drummer through his whole motion', d.min() > 3, f'{d.min():.1f} cm at {x[d.argmin()].round(0).tolist()}')
for g, A in (('head', head), ('tail', tail)):                                                    # below the gunwale the foot stands inside the planks; the clouds and the fan of the tail are outside on purpose
    v, piece = M[g + '_v'], M[g + '_piece']; first = np.arange(len(v)); xs = np.linspace(-600, 600, 601); z, y, _ = section(xs, np.linspace(0, 1, 200)); n = np.abs(v[:, 0]) < 596; q = np.clip(np.round((v[:, 0] + 600) / 2).astype(int), 0, 600); low = n & (v[:, 1] < y[q, -1] - 1); C = M[g + '_col']; gold = (C[:, 0] > C[:, 1]) & (C[:, 1] > 2 * C[:, 2]) & (C[:, 1] > .35 * C[:, 0]); m = low & gold; w = np.array([np.interp(b, y[k], z[k], left=0) for b, k in zip(v[m, 1], q[m])]); out = np.abs(v[m, 2]) - w; ok(f'{g}: scales stay behind the planks', len(out) > 0 and out.max() < .6, f'{out.max():.1f} cm' if len(out) else '')
print('ALL OK' if not bad else f'{bad} FAILED')
