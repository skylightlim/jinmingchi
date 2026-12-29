"""check_drum.py: the finished drum against spec.json and against the drummer through the whole drumming motion (points sampled in check_crew.npz). Run: ~/.local/opt/hunyuan3d/env/bin/python boat/check_drum.py"""
import json, numpy as np
from pathlib import Path
from scipy.spatial import cKDTree
H = Path(__file__).resolve().parent; S = json.loads((H / 'spec.json').read_text()); D, ST = S['drum'], S['drum_stand']; M = np.load(H / 'out/drum_mesh.npz'); Z = np.load(H / 'check_crew.npz', allow_pickle=True); bad = 0
def ok(n, c, v=''):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + n, v)
top, body, st, nl, rg = M['drum_skin_top'], M['drum_body'], M['drum_stand'], M['drum_nails'], M['drum_rings']; r = lambda v: np.hypot(v[:, 0], v[:, 1])
ok('skin top height', abs(top[:, 2].max() - D['skin_top_y']) < .02, round(top[:, 2].max(), 2)); ok('greatest radius', abs(r(body).max() - D['body_radius_greatest']) < .2, round(r(body).max(), 2)); ok('body bottom', abs(body[:, 2].min() - D['body_bottom_y']) < .02, round(body[:, 2].min(), 2)); ok('stand stands on the deck', abs(st[:, 2].min() - ST['deck_y']) < .15, round(st[:, 2].min(), 2))
ok('drum rests on the ring, no gap', 0 <= M['drum_skin_bottom'][:, 2].min() - (ST['ring']['bottom_y'] + ST['ring']['height'] - D['skin_thickness']) < .15, round(M['drum_skin_bottom'][:, 2].min(), 2)); ok('rings hang free of the ring stand', rg[:, 2].min() > ST['ring']['bottom_y'] + ST['ring']['height'] + 1, round(rg[:, 2].min(), 1))
P = Z['Drummer_v'] * 100; o = S['crew']['drummer']; f = -1; x = np.c_[P[:, 0] * f + o['x'], P[:, 1] + o['y'], P[:, 2] * f + o['z']]; mats, bones = [str(m) for m in Z['Drummer_mats']], [str(b) for b in Z['Drummer_bones']]; print('drummer materials', mats)
q = np.c_[x[:, 0] - D['centre_x'], -x[:, 2], x[:, 1]]; near = (np.abs(q[:, 0]) < 45) & (np.abs(q[:, 1]) < 45) & (q[:, 2] < 62); q, b = q[near], Z['Drummer_b'][near]; print(near.sum(), 'body points near the drum')
stick = np.array([bones[k].startswith('stick') for k in b]); d = cKDTree(top).query(q[stick])[0]; ok('the sticks reach the skin, 0 to 1.5 cm', d.min() < 1.5, round(float(d.min()), 2)); q, b = q[~stick], b[~stick]
for n in ('drum_stand', 'drum_body', 'drum_rings', 'drum_plates', 'drum_nails', 'drum_skin_top'):
    d, i = cKDTree(M[n]).query(q, distance_upper_bound=12)
    if np.isfinite(d).any(): k = d.argmin(); ok(f'{n}: nearest body point', d[k] > .5, f'{d[k]:.1f} cm, {bones[b[k]]} at {q[k].round(1)}')
    else: ok(f'{n}: nothing within 12 cm', True)
inside = (r(q) < np.interp(q[:, 2], np.sort(body[:, 2]), r(body)[np.argsort(body[:, 2])])) & (q[:, 2] > D['body_bottom_y']) & (q[:, 2] < D['skin_top_y'] - .5); ok('no body point inside the drum', inside.sum() == 0, int(inside.sum())); print('ALL OK' if not bad else f'{bad} FAILED')
