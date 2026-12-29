"""paint_wood.py: true-size tiles that lie over the big paint and on the bare parts -> boat/textures/hull/
lacquer_mask.png   76 cm tile: R the order in which paint comes off (low goes first, grown from the real peels of the CC0 set), G hair cracks of old lacquer, B brush strokes
lacquer_normal.png the same tile: wood grain that shows through the paint, brush strokes, cracks (OpenGL)
timber_*.png       50 cm tile: bare old timber, grain along u (rough_wood turned a quarter)
stain_mask.png     4 m tile: R large light and dark, G water marks, B dirt
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_wood.py          (about 15 s)"""
from pathlib import Path
import cv2, numpy as np
from scipy.spatial import cKDTree
from surface import T, noise, normal, step
O = T / 'hull'; N = 2048; raw = lambda s, k: (lambda t: t.astype(np.float32) / (65535 if t.dtype == np.uint16 else 255))(cv2.resize(cv2.imread(str(next((T / s).glob(k + '.*'))), cv2.IMREAD_UNCHANGED), (N, N), interpolation=cv2.INTER_AREA))
rank = lambda a: (np.argsort(np.argsort(a[::4, ::4].ravel())).reshape(N // 4, N // 4) / (N * N / 16)).astype(np.float32)
blur = lambda a, s: (lambda p: cv2.GaussianBlur(p, (0, 0), s)[128:-128, 128:-128])(np.pad(a, 128, mode='wrap')); hp = lambda a, s: a - blur(a, s); std = lambda a: (a - a.mean()) / a.std(); gray = lambda a: a if a.ndim == 2 else a[..., :3].mean(-1)


def lacquer():
    c = raw('wood_peeling_paint_weathered', 'Diffuse'); bare = blur(step(.02, .10, c[..., 2] - c[..., 0]), .8); m = np.pad(bare > .5, 128, mode='wrap').astype(np.uint8); d = (cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5))[128:-128, 128:-128]
    order = np.interp(d + 2.2 * (noise(N, N, (30, 12), 5) - .5) * 6, np.quantile(d[::4, ::4], np.linspace(0, 1, 101)), np.linspace(0, 1, 101)).astype(np.float32); print('bare in the set', round(float(bare.mean()), 2))
    r = np.random.default_rng(4); q = r.random((1900, 2)) * [1, .999]; g = np.stack(np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N), -1).reshape(-1, 2); w = np.stack([noise(N, N, (170, 170), 7) - .5, noise(N, N, (170, 170), 8) - .5], -1).reshape(-1, 2) * .05
    k = cKDTree(q % 1, boxsize=1).query((g + w) % 1, 2, workers=4)[0]; f = ((k[:, 1] - k[:, 0]).reshape(N, N) * N).astype(np.float32); f = f + 5 * (noise(N, N, (26, 26), 9) - .5); crack = step(1.9, .3, f) * step(.50, .68, .7 * noise(N, N, (420, 260), 10) + .3 * noise(N, N, (60, 60), 13))                      # hair cracks, in patches
    bx, by = np.meshgrid(np.arange(N, dtype=np.float32), np.arange(N, dtype=np.float32)); brush = std(cv2.remap(noise(N, N, (330, 8), 11, 3) + .8 * noise(N, N, (420, 34), 12, 3), bx, by + 9 * np.sin(bx / N * 2 * np.pi * 2) + 5 * np.sin(bx / N * 2 * np.pi * 5 + 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)); grain = std(hp(gray(raw('wood_peeling_paint_weathered', 'Displacement')), 40)); g2 = std(hp(gray(raw('fine_grained_wood', 'Diffuse')).T, 30)); px = N / 76.2
    h = .0065 * np.clip(grain, -3, 3) + .0045 * g2 + .0040 * brush - .012 * crack; cv2.imwrite(str(O / 'lacquer_normal.png'), normal(h, (px, px))); cv2.imwrite(str(O / 'lacquer_mask.png'), np.round(np.clip(np.stack([.5 + .17 * brush, crack, order], -1), 0, 1) * 255).astype(np.uint8))


def timber():
    t = lambda k: (lambda a: np.swapaxes(a, 0, 1))(raw('rough_wood', k)); c = t('Diffuse'); cv2.imwrite(str(O / 'timber_colour.png'), np.round(np.clip(c, 0, 1) * 255).astype(np.uint8)); n = t('nor_gl') * 2 - 1; n = np.stack([n[..., 0], -n[..., 2], -n[..., 1]], -1); cv2.imwrite(str(O / 'timber_normal.png'), np.round(np.clip(n * .5 + .5, 0, 1) * 255).astype(np.uint8))      # BGR: b = z, g = -old x, r = -old y
    g = lambda a: a if a.ndim == 2 else a[..., 0]; cv2.imwrite(str(O / 'timber_orm.png'), np.round(np.clip(np.stack([np.zeros((N, N)), g(t('Rough')), g(t('AO'))], -1), 0, 1) * 255).astype(np.uint8))


def stain():
    n = 1024; a = noise(n, n, (260, 150), 21, 5); m = noise(n, n, (200, 90), 22, 5); ring = np.maximum.reduce([step(.022, .004, np.abs(m - v)) * k for v, k in ((.46, .8), (.55, 1.), (.62, .7))]) * step(.42, .6, noise(n, n, (300, 300), 23)); dirt = step(.48, .80, .6 * noise(n, n, (90, 40), 24, 5) + .4 * noise(n, n, (18, 9), 25, 4)); cv2.imwrite(str(O / 'stain_mask.png'), np.round(np.clip(np.stack([dirt, ring, .5 + 1.6 * (a - .5)], -1), 0, 1) * 255).astype(np.uint8))


if __name__ == '__main__': lacquer(); timber(); stain(); print('tiles written')
