"""paint_foam.py: how foam breaks up (water/textures/foam.png, 2048 x 2048, tiles, 2.4 m wide). Red: in which order the places turn white (0 first: the walls between bubbles, then the small bubbles, last the middles of the large holes), spread evenly, so foam of .3 covers 30 %. Green: brightness of the small bubbles. Blue: large soft patches. Run: ~/.local/opt/hunyuan3d/env/bin/python water/paint_foam.py"""
from concurrent.futures import ThreadPoolExecutor; from pathlib import Path
import cv2, numpy as np; from scipy.ndimage import gaussian_filter; from scipy.spatial import cKDTree
H = Path(__file__).resolve().parent; N = 2048; rng = np.random.default_rng(5); v = (np.arange(N) + .5) / N; X, Y = np.meshgrid(v, v)
def soft(s, seed): a = gaussian_filter(np.random.default_rng(seed).standard_normal((N, N)).astype('f4'), s, mode='wrap'); return a / a.std()
wx, wy = .012 * soft(60, 1) + .0035 * soft(16, 2), .012 * soft(60, 3) + .0035 * soft(16, 4)
def cells(k, seed, jitter=1.):          # distance to the wall between two bubbles, in bubble widths
    g = np.random.default_rng(seed); p = (np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2) + .5 + jitter * (g.random((k * k, 2)) - .5)) / k; t = cKDTree(p % 1, boxsize=1.); q = np.stack([(X + wx) % 1, (Y + wy) % 1], -1).reshape(-1, 2); d, _ = t.query(q, k=2, workers=3); return ((d[:, 1] - d[:, 0]) * k).reshape(N, N).astype('f4')
with ThreadPoolExecutor(4) as T: a, b, c, d = T.map(lambda q: cells(*q), ((9, 11), (22, 12), (56, 13), (130, 14)))
patch = .6 * soft(130, 6) + .4 * soft(45, 7); wall = lambda e, w: np.exp(-(e / w) ** 1.3); w = np.clip(.22 + .07 * patch, .06, .5)
lace = np.maximum.reduce([wall(a, w), .86 * wall(b, w * 1.25) * (1 - .45 * wall(-np.minimum(0, a - .9), 1.)), .62 * wall(c, .34)]) + .10 * patch + .05 * soft(3, 8)
order = np.empty(N * N, 'f4'); order[np.argsort(-lace, axis=None)] = np.linspace(0, 1, N * N); order = order.reshape(N, N); bub = np.clip(.55 + .45 * wall(d, .3) - .25 * wall(c, .2) + .12 * soft(1.2, 9), 0, 1); q = lambda z: (np.clip(z, 0, 1) * 255 + .5).astype('u1')
cv2.imwrite(str(H / 'textures/foam.png'), np.dstack([q(.5 + .18 * patch), q(bub), q(order)])); show = [np.clip((f - order) / .10 + .5, 0, 1) * (.45 + .55 * bub) for f in (.08, .25, .6)]; cv2.imwrite(str(H / 'out/foam_look.jpg'), (np.hstack([cv2.resize(s, (800, 800), interpolation=cv2.INTER_AREA) for s in show]) * 235 + 12).astype('u1')); print('foam.png done')
