"""paint_glaze.py: the fired glaze of the dragon, a 40 cm tile that joins up on all sides -> boat/textures/dragon/*.png (dragon.py and metahuman/jobs/boat.py lay it over the colours in the points)
glaze_mask.png    R crackle lines, G how thick the glaze pooled, B the order in which it chips (low goes first)
glaze_wear.png    R pinholes, G soot and tarnish, B runs of rain and glaze
glaze_normal.png  the slightly wavy skin of a glaze, pinholes, crackle;  clay_colour.png, clay_normal.png  the bare fired clay under a chip
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_glaze.py          (about 10 s)"""
import numpy as np, cv2
from pathlib import Path
from scipy.spatial import cKDTree
from surface import hx, mix, normal, srgb, step
O = Path(__file__).resolve().parent / 'textures/dragon'; O.mkdir(parents=True, exist_ok=True); N, CM = 2048, 40.; px = N / CM; fx, fy = np.meshgrid(np.fft.fftfreq(N) * N / CM, np.fft.fftfreq(N) * N / CM)


def field(cell, seed, wide=1.0, stretch=1.):
    """even noise 0..1 with spots of about `cell` cm that joins up on all sides; stretch > 1 draws it out along v"""
    f = np.hypot(fx, fy * stretch) * cell; a = np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).normal(size=(N, N))) * np.exp(-((f - .35) / (.35 * wide)) ** 2)).real; return (cv2.resize(np.interp(a, np.quantile(a[::4, ::4], np.linspace(0, 1, 257)), np.linspace(0, 1, 257)), (N, N))).astype(np.float32)


def crackle(cell, seed, width, bend):
    """cracks between the cells of a Voronoi net, bent a little; distance to the nearest crack in cm -> 1 on the line"""
    n = int((CM / cell) ** 2); p = np.random.default_rng(seed).random((n, 2)) * CM; y, x = np.mgrid[0:N, 0:N] / px; q = np.stack([x + bend * (field(cell * .8, seed + 1) - .5), y + bend * (field(cell * .8, seed + 2) - .5)], -1) % CM
    d, i = cKDTree(p, boxsize=CM).query(q.reshape(-1, 2), k=2, workers=8); a, b = p[i[:, 0]], p[i[:, 1]]; w = lambda v: (v + CM / 2) % CM - CM / 2; ab = w(b - a); e = np.abs((w(q.reshape(-1, 2) - a) * ab).sum(1) / np.maximum(np.linalg.norm(ab, axis=1), 1e-6) - np.linalg.norm(ab, axis=1) / 2); return step(width, width * .3, e.reshape(N, N)).astype(np.float32)


big, mid, fine, grit = field(9, 1), field(2.6, 2), field(.6, 3), field(.12, 4)
net = np.maximum(crackle(2.6, 11, .045, .9), .62 * crackle(1.05, 14, .030, .5) * step(.35, .65, field(5, 17))); net = net * (.45 + .55 * field(1.5, 18))
pool = np.clip(.5 + .75 * (mid - .5) + .45 * (big - .5) + .15 * (fine - .5), 0, 1); order = .62 * field(2.2, 21) + .32 * field(.7, 22) + .06 * grit; order = np.interp(order, np.quantile(order[::4, ::4], np.linspace(0, 1, 129)), np.linspace(0, 1, 129)).astype(np.float32)
pit = np.zeros((N, N), np.float32); r = np.random.default_rng(31)
for _ in range(2600): c = r.random(2) * N; cv2.circle(pit, tuple(int(v) for v in c), int(r.choice([1, 1, 2, 2, 3, 4])), 1., -1, cv2.LINE_AA)
pit = cv2.GaussianBlur(pit, (0, 0), .8); soot = np.clip(.55 * field(6, 41) + .45 * field(1.4, 42) - .08 * grit, 0, 1); run = step(.62, .92, field(1.1, 51, 1, 9.)) * (.4 + .6 * big)
png = lambda n, *c: cv2.imwrite(str(O / n), np.round(np.clip(np.stack(c[::-1], -1), 0, 1) * 255).astype(np.uint8))
png('glaze_mask.png', net, pool, order); png('glaze_wear.png', pit, soot, run)
cv2.imwrite(str(O / 'glaze_normal.png'), normal((.045 * cv2.GaussianBlur(mid, (0, 0), 6) + .012 * cv2.GaussianBlur(fine, (0, 0), 3) - .010 * net - .022 * pit).astype(np.float32), (px, px)))
clay = mix(hx('#8a4a2c')[None, None], hx('#c08a5e')[None, None], np.clip(.5 + .9 * (field(1.2, 61) - .5) + .5 * (grit - .5), 0, 1)); clay = clay * (1 - .45 * step(.90, .97, field(.25, 62)))[..., None]; cv2.imwrite(str(O / 'clay_colour.png'), np.round(srgb(clay) * 255).astype(np.uint8)[..., ::-1])
cv2.imwrite(str(O / 'clay_normal.png'), normal((.030 * fine + .016 * grit + .02 * field(1.2, 61)).astype(np.float32), (px, px))); print('glaze painted')
