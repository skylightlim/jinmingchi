#!/usr/bin/env python3
"""embroidery.py: cuts the gold dragons out of the owner's sheet (references/clothes/rower_embroidery.jpg) and turns them into raised gold thread.
Writes fabric/embroidery/<name>_diff.png (RGBA: thread colour, coverage), _nor_gl.png (relief and single threads), _height.png. Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/embroidery.py [name]   (20 s each)"""
import sys
from pathlib import Path
import cv2, numpy as np
H = Path(__file__).resolve().parent; SHEET = H.parent / 'references/clothes/rower_embroidery.jpg'; OUT = H / 'fabric/embroidery'
# name: box in the sheet (x0, y0, x1, y1), enlargement, width on the cloth in cm, round or not
CUT = dict(chest=(64, 92, 532, 560, 4, 27.0, True), shoulder=(626, 92, 1094, 560, 4, 21.0, True), hem=(38, 627, 558, 776, 6, 64.0, False), cuff=(594, 643, 940, 777, 6, 37.0, False))
step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
blur = lambda x, s: cv2.GaussianBlur(x, (0, 0), s)
def guided(I, p, r, eps):
    b = lambda x: cv2.blur(x, (2 * r + 1, 2 * r + 1)); mi, mp = b(I), b(p); a = (b(I * p) - mi * mp) / (b(I * I) - mi * mi + eps); return b(a) * I + b(mp - a * mi)
def flow(L, s):
    """direction along the drawn lines, from the structure tensor"""
    gx, gy = cv2.Sobel(L, cv2.CV_32F, 1, 0), cv2.Sobel(L, cv2.CV_32F, 0, 1); a, b, c = blur(gx * gx, s), blur(gx * gy, s), blur(gy * gy, s); t = .5 * np.arctan2(2 * b, a - c) + np.pi / 2; return np.cos(t), np.sin(t)
def comb(noise, vx, vy, n):
    """noise smeared along the direction: threads"""
    h, w = noise.shape; X, Y = np.meshgrid(np.arange(w, dtype='f4'), np.arange(h, dtype='f4')); acc = noise.copy()
    for sg in (1, -1):
        x, y, px, py = X.copy(), Y.copy(), vx * sg, vy * sg
        for _ in range(n):
            x += px; y += py; ux, uy = cv2.remap(vx, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), cv2.remap(vy, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); s = np.where(ux * px + uy * py < 0, -1, 1).astype('f4'); px, py = ux * s, uy * s; acc += cv2.remap(noise, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return acc / (2 * n + 1)
def make(name):
    x0, y0, x1, y1, k, cm, disc = CUT[name]; im = cv2.imread(str(SHEET)).astype('f4')[y0:y1, x0:x1] / 255; im = np.clip(cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC), 0, 1); h, w = im.shape[:2]; px = w / cm
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB); L, a = lab[..., 0] / 100, lab[..., 1]
    cov = np.clip(guided(L, 1 - step(a, 24, 36), 2 * k, 2e-4), 0, 1); cov = step(cov, .3, .62)
    if disc:
        Y, X = np.mgrid[:h, :w]; cov *= 1 - step(np.hypot(X - w / 2, Y - h / 2), w * .496, w * .5)
    keep = cv2.morphologyEx((cov > .5).astype('u1'), cv2.MORPH_OPEN, np.ones((3, 3), 'u1')); n, lb, st, _ = cv2.connectedComponentsWithStats(keep); small = np.isin(lb, np.where(st[:, 4] < (.12 * px) ** 2)[0]); cov[blur(((lb > 0) & ~small).astype('f4'), k) < .04] = 0      # specks of the ground weave
    solid = (cov > .9).astype('f4')[..., None]; near = blur(im * solid, 1.5 * k) / np.maximum(blur(np.repeat(solid, 3, 2), 1.5 * k), 1e-3); m = step(cov, .75, 1)[..., None]; col = im * m + near * (1 - m)      # no red rim
    vx, vy = (v.astype('f4') for v in flow(blur(L, k * .5), 1.6 * k)); rng = np.random.default_rng(7); pitch = max(2.2, .045 * px)
    noise = cv2.resize(rng.normal(size=(int(h / pitch), int(w / pitch))).astype('f4'), (w, h), interpolation=cv2.INTER_CUBIC); th = comb(noise, vx, vy, int(.35 * px)); th = np.clip(th / (th.std() * 2.2), -1, 1)
    d = cv2.distanceTransform((cov > .5).astype('u1'), cv2.DIST_L2, 5) / px; dome = np.sqrt(np.clip(d / .22, 0, 1)); line = np.clip((L - blur(L, 3 * k)) * 4, -1, 1)
    hgt = cov * (.045 * dome + .030 * line + .007 * th)                                   # cm
    lo = blur(L, 8 * k); flat = np.clip(1 + .35 * (blur(L[cov > .5].mean() * np.ones_like(L), 1) / np.maximum(lo, .2) - 1), .8, 1.25); col = np.clip(col * (flat * (1 + .13 * th))[..., None], 0, 1)
    gx, gy = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, scale=.125) * px, cv2.Sobel(hgt, cv2.CV_32F, 0, 1, scale=.125) * px; N = np.dstack([-gx, gy, np.ones_like(gx)]); N /= np.linalg.norm(N, axis=2)[..., None]      # OpenGL: green up
    OUT.mkdir(exist_ok=True); cv2.imwrite(str(OUT / f'{name}_diff.png'), (np.dstack([col, cov]) * 255 + .5).astype('u1')); cv2.imwrite(str(OUT / f'{name}_nor_gl.png'), ((N[..., ::-1] * .5 + .5) * 255 + .5).astype('u1')); cv2.imwrite(str(OUT / f'{name}_height.png'), (np.clip(hgt / .09, 0, 1) * 65535).astype('u2'))
    print(name, (w, h), f'{px:.0f} pixels per cm, gold covers {(cov > .5).mean() * 100:.0f} %')
def write(name, col, hgt, px, rough=None):
    """col BGR 0..1, relief in cm, px per cm"""
    gx, gy = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, scale=.125) * px, cv2.Sobel(hgt, cv2.CV_32F, 0, 1, scale=.125) * px; N = np.dstack([-gx, gy, np.ones_like(gx)]); N /= np.linalg.norm(N, axis=2)[..., None]
    cv2.imwrite(str(OUT / f'{name}_diff.png'), (np.clip(col, 0, 1) * 255 + .5).astype('u1')); cv2.imwrite(str(OUT / f'{name}_nor_gl.png'), ((N[..., ::-1] * .5 + .5) * 255 + .5).astype('u1'))
hexc = lambda h: np.array([int(h[i:i + 2], 16) for i in (5, 3, 1)], 'f4') / 255
def cloudy(n, seed, scales=(3, 7, 17, 41)):
    r = np.random.default_rng(seed); x = sum(cv2.resize(r.normal(size=(k + 3, k + 3)).astype('f4'), (n, n), interpolation=cv2.INTER_CUBIC) / (i + 1) for i, k in enumerate(scales)); return np.clip(.5 + x / (4.5 * x.std()), 0, 1)
def plaques():
    """jade carved with the dragon's scales and clouds, and chased gold, one picture per plaque"""
    n = 1024; h = cv2.imread(str(OUT / 'shoulder_height.png'), -1).astype('f4') / 65535; carved = blur(cv2.resize(h[430:1330, 560:1460], (n, n), interpolation=cv2.INTER_AREA), 3)
    c = cloudy(n, 5)[..., None]; v = cloudy(n, 9, (5, 13, 31)); vein = np.exp(-((v - .5) / .035) ** 2)[..., None]; jade = hexc('#7E9F88') * (1 - c) + hexc('#B4C6AE') * c; jade = jade * (1 - .25 * vein) + hexc('#A8894E') * .25 * vein; jade = jade * (.80 + .30 * carved[..., None]); write('jade', jade, carved * .06, n / 3.8)
    h = cv2.imread(str(OUT / 'hem_height.png'), -1).astype('f4') / 65535; g = blur(cv2.resize(h[640:880, 1200:1900], (n, n), interpolation=cv2.INTER_LINEAR), 2); c = cloudy(n, 11)[..., None]; gold = hexc('#A87A34') * (1 - c) + hexc('#D8B262') * c; write('gold', gold * (.62 + .45 * g[..., None]), g * .035, n / 4.2)
    print('jade and gold plaques')
def damask():
    """the red silk of the robe: the free satin scan with a woven cloud pattern of its own colour, one tile = 28 cm"""
    n, cm = 2048, 28.0; src = H / 'fabric/silk_lustrous_ling'; g = lambda k: cv2.imread(str(next(src.glob(f'*{k}*')))).astype('f4') / 255; rep = lambda im, k: np.tile(cv2.resize(im, (n // k, n // k), interpolation=cv2.INTER_AREA), (k, k, 1)); d, nr, r = rep(g('_diff_'), 2), rep(g('_nor_gl_'), 2), rep(g('_rough_'), 2)
    pic = cv2.imread(str(OUT / 'hem_diff.png'), -1); cov = pic[..., 3]; lines = blur(cv2.imread(str(OUT / 'hem_height.png'), -1).astype('f4') / 65535, 2.5); k, lb, st, _ = cv2.connectedComponentsWithStats((cov > 128).astype('u1')); pick = [i for i in range(1, k) if 150 < st[i, 2] < 420 and 80 < st[i, 3] < 260 and st[i, 1] < 330 and st[i, 4] > 9000 and st[i, 0] > 20]; print('cloud motifs', [st[i, :4].tolist() for i in pick])
    m = np.zeros((n, n), 'f4'); px = n / cm; rng = np.random.default_rng(3); rows = 6
    for a in range(rows):
        for b in range(4):
            i = pick[(a * 3 + b) % len(pick)]; x, y, w, h = st[i, :4]; q = (lb[y:y + h, x:x + w] == i).astype('f4'); t = lines[y:y + h, x:x + w]; lo, hi = np.percentile(t[q > 0], (25, 75)); q = q * np.clip((t - lo) / (hi - lo), .0, 1); w2 = 5.0 * px; q = cv2.resize(q, (int(w2), int(w2 * h / w)), interpolation=cv2.INTER_AREA); q = q[:, ::-1] if (a + b) % 2 else q; e = blur(q, .8); cx, cy = int((b + .5 * (a % 2) + .25) * n / 4), int((a + .5) * n / rows)
            yy, xx = np.mgrid[:q.shape[0], :q.shape[1]]; m[(yy + cy - q.shape[0] // 2) % n, (xx + cx - q.shape[1] // 2) % n] = np.maximum(m[(yy + cy - q.shape[0] // 2) % n, (xx + cx - q.shape[1] // 2) % n], e)
    m = np.clip(m, 0, 1); lum = d.mean(2, keepdims=True); base = lum / lum.mean() * .5; out = H / 'fabric/robe_damask'; out.mkdir(exist_ok=True); tw = np.sin((np.mgrid[:n, :n][0] + np.mgrid[:n, :n][1]) * 2 * np.pi / 8).astype('f4')      # the pattern floats as twill
    diff = base * (1 + .06 * (m - .25) + .02 * tw * m)[..., None]; gx, gy = cv2.Sobel(blur(m, 1), cv2.CV_32F, 1, 0), cv2.Sobel(blur(m, 1), cv2.CV_32F, 0, 1); N = nr[..., ::-1] * 2 - 1; N = np.dstack([N[..., 0] * .7 - gx * .05, N[..., 1] * .7 + gy * .05, N[..., 2]]); N /= np.linalg.norm(N, axis=2)[..., None]
    cv2.imwrite(str(out / 'robe_damask_diff_2k.png'), (np.clip(np.repeat(diff, 3, 2) if diff.shape[2] == 1 else diff, 0, 1) * 255).astype('u1')); cv2.imwrite(str(out / 'robe_damask_nor_gl_2k.png'), ((N[..., ::-1] * .5 + .5) * 255).astype('u1')); cv2.imwrite(str(out / 'robe_damask_rough_2k.png'), (np.clip(r - .09 * m[..., None], 0, 1) * 255).astype('u1')); print('damask', diff.mean(), 'pattern covers', (m > .5).mean().round(2))
if __name__ == '__main__':
    for n in sys.argv[1:] or [*CUT, 'plaques', 'damask']: make(n) if n in CUT else globals()[n]()
