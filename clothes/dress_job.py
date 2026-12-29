#!/usr/bin/env python3
"""dress_job.py [C|B|A] [Bo]: writes metahuman/out/dress.json for metahuman/jobs/dress.py. C = the red dragon robe, B = the first outfit; both on Kelvin; C also on Bo (after refit.py). Run with ~/.local/opt/hunyuan3d/env/bin/python"""
import json, sys, numpy as np
from pathlib import Path
from PIL import Image
H = Path(__file__).resolve().parent; D = json.loads((H / 'outfits.json').read_text()); which, who = (sys.argv[1:] + ['C', 'Kelvin'][len(sys.argv) - 1:])[:2]; TAG = '' if who == 'Kelvin' else '_' + who
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); hexa = lambda h: lin(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255); F = {}
def woven(name, folder, tint, weave, shine=(.78, 1.0, .15)):
    d = H / 'fabric' / folder; m = lin(np.asarray(Image.open(next(d.glob('*_diff_*'))).convert('RGB').resize((256, 256))) / 255.).mean((0, 1)); t = hexa(tint); F[name] = dict(folder=str(d), tint=t.tolist(), gain=(t / float(m @ [.3, .59, .11])).tolist(), weave=weave, shine=shine)
def own(n, weave, *a): f = D['fabrics'][n]; woven(n, f['texture_folder'], f['tint_hex'], weave, *a)
full = [0, 0, 97, 660, 0, 20, 17.5, 800, 1240]; turn = lambda s, a: s[:4] + [a] + s[5:]
if which == 'A':          # the women on the bank: metahuman/out/bank.json for jobs/bank.py, not dress.json
    [own(n, w, *s) for n, w, *s in (('luo_blue', .45, (.55, .9, .22)), ('juan_painted', .4), ('juan_indigo', .4), ('luo_red', .5, (.5, .9, .25)), ('luo_apricot', .45, (.55, .9, .22)), ('juan_plain', .4))]; P = H / 'fabric/painted'; n = P / 'scroll_nor_gl.png'
    if not n.exists():
        h = np.asarray(Image.open(P / 'scroll_height_4k.png').convert('I;16')).astype(float); h /= max(h.max(), 1); gy, gx = np.gradient(h * 9); v = np.dstack([-gx, gy, np.ones_like(h)]); v /= np.linalg.norm(v, axis=2, keepdims=True); Image.fromarray(((v * .5 + .5) * 255).round().astype('u1')).save(n)
    F['gold_scroll'] = dict(diff=str(P / 'scroll_paint_4k.png'), nor=str(n), tint=[1, 1, 1], kind='gold', rough=.6, metal=0); rel = lambda x: str(Path(x).relative_to(H.parent)); [f.update({k: rel(f[k]) for k in ('folder', 'diff', 'nor') if k in f}) for f in F.values()]
    (H.parent / 'metahuman/out/bank_cloth.json').write_text(json.dumps(dict(fabrics=F), indent=1)); print('written', list(F)); sys.exit()
if which == 'B':
    wears = ['B2', 'B3', 'B4', 'B5', 'B5T']; own('ramie_white', .8); [own(n, 1.4) for n in ('ramie_blue', 'ramie_blue_dark', 'ramie_red', 'ramie_black')]; woven('silk_thread', 'ramie', '#F4F0E5', 0); lift = 0
    shots = dict(chest=[0, 0, 140, 260, 18, 20, 20, 900, 1100], waist=[0, 5, 100, 260, 12, 25, 20, 900, 1100], head=[0, 2, 172, 200, 35, 6, 18, 800, 1000], nape=[0, 0, 160, 240, 155, 20, 20, 800, 1000])
else:
    wears = ['C0', 'C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7']; own('robe_red', .55, (.62, .95, .16)); own('under_white', .25); woven('silk_thread', 'ramie', '#F4F0E5', 0); woven('thread_red', 'ramie', '#9A3C29', 0); lift = 2.2      # his soles
    woven('hat_black', 'gauze_open_sha', '#2C2A28', .15, (.70, .95, .20)); woven('hat_edge', 'gauze_open_sha', '#171615', .3, (.5, .8, .3)); woven('leather_brown', 'leather', '#5C3829', 1.2, (.38, .70, .40)); woven('leather_black', 'leather', '#403D3A', 1.0, (.36, .70, .40)); woven('sole_white', 'ramie', '#DDD5C4', .5)
    E = H / 'fabric/embroidery'; pic = lambda n, **k: dict(diff=str(E / f'{n}_diff.png'), nor=str(E / f'{n}_nor_gl.png'), tint=[1, 1, 1], **k)
    for n in ('chest', 'shoulder', 'hem', 'cuff'): F['gold_' + n] = pic(n, kind='gold', rough=.56, metal=.35)
    F['gold'] = pic('gold', kind='solid', rough=.36, metal=.85); F['jade'] = pic('jade', kind='solid', rough=.26, metal=0)
    g = H / 'fabric/gauze_open_sha'; F['hat_gauze'] = dict(kind='gauze', nor=str(next(g.glob('*_nor_gl_*'))), mask=str(next(g.glob('*_mask_*'))), tint=hexa('#161514').tolist(), rough=.95, metal=0)
    shots = dict(collar=[-3, 8, 146, 130, -12, 14, 20, 1100, 900], chest=[0, 0, 134, 290, 14, 20, 20, 1000, 1100], waist=[0, 5, 98, 270, 10, 20, 20, 1000, 900], head=[0, 2, 176, 230, 32, 6, 20, 900, 1000], hat_back=[0, 0, 176, 260, 160, 14, 20, 1000, 900], shoulder=[0, 0, 128, 330, 78, 20, 20, 900, 1100], hem=[0, 0, 45, 320, 24, 30, 20, 1000, 900], feet=[0, 6, 14, 230, 32, 50, 20, 1000, 700])
J = dict(who=who, wears=[g + TAG for g in wears], fabrics=F, tag='rower' + TAG, lift=lift, solid=[g + TAG for g in ('C3', 'C4', 'C5', 'C7')], shots=dict(front=full, three_quarter=turn(full, 40), side=turn(full, 90), back=turn(full, 180), **shots))
(H.parent / 'metahuman/out/dress.json').write_text(json.dumps(J, indent=1)); print('written', which, who, wears, list(F))
