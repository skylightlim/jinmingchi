"""banner.py: the winner's silk banner of the result screen (JmcHud.cpp, Hud::result) -> unreal/Content/Data/art/win_*.png
Also in the same silk: the card the QR code hangs on (win_card, win_rod_card, win_roller_card) and the race at the top (win_ribbon_*, win_badge_*, win_cord).
Silk, damask and gold thread are those of the robes and flags (clothes/fabric), the characters are stitched (Ma Shan Zheng, OFL, boat/fonts). 1 rem = 1 % of the screen's width; painted at 88 pixels to a rem, saved at 44.
Run: ~/.local/opt/hunyuan3d/env/bin/python game/unreal/Tools/banner.py [red green gold draw parts card bar_red bar_green bar_gold]      (all at once, half a minute)"""
import sys
from multiprocessing import Pool
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = Path(__file__).resolve().parents[3]; CL = R / 'clothes/fabric'; OUT = R / 'game/unreal/Content/Data/art'; K = 88
W, H = 19., 48.                                                         # the silk, rem; JmcHud.cpp knows these too
PLATE = (1.5, 36.3, 17.5, 47.2); DRAGON = (9.5, 4.35, 7.2); CHARS = (9.5, 8.05, 6.95, 7.35)      # x0 y0 x1 y1 · middle, width · middle x, top, pitch, size
hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (5, 3, 1)], 'f4')                           # BGR
KIND = dict(red=('赤龙夺标', '#8f1319', '#5c0b10', '#f7e6c2', '#d8a448'), green=('青龙夺标', '#1d5359', '#0b2a2f', '#f7e6c2', '#d8a448'), gold=('金龙夺标', '#d3a53a', '#7d1a14', '#8e1a14', '#8a3a14'), draw=('并驾齐驱', '#262f58', '#12162e', '#f7e6c2', '#d8a448'))      # words, field, edge, stitches, dragon tint for gold
soft = lambda d, w=.03: np.clip(d / w + .5, 0, 1)
FONT = str(R / 'boat/fonts/MaShanZheng-Regular.ttf'); GOLD = hexc('#d6a548')
def save(name, col, a, big=2):
    im = np.dstack([np.clip(col, 0, 1) * 1., np.clip(a, 0, 1)]).astype('f4'); im[..., :3] *= im[..., 3:]; im = cv2.resize(im, (im.shape[1] // big, im.shape[0] // big), interpolation=cv2.INTER_AREA); im[..., :3] /= np.maximum(im[..., 3:], 1e-4); OUT.mkdir(parents=True, exist_ok=True); cv2.imwrite(str(OUT / f'win_{name}.png'), (im * 255 + .5).clip(0, 255).astype('u1'), [cv2.IMWRITE_PNG_COMPRESSION, 9])


class Cloth:
    """a piece of damask, wide x high rem, that gold thread, stitches and other silks are laid on; light() photographs it"""
    def __init__(q, wide, high, field, seed=1):
        q.W, q.H, q.w, q.h = wide, high, int(wide * K), int(high * K); q.X, q.Y = np.meshgrid((np.arange(q.w, dtype='f4') + .5) / K, (np.arange(q.h, dtype='f4') + .5) / K); q.seed = seed
        q.dam, q.weave = q.tile(CL / 'robe_damask/robe_damask_diff_2k.png', 9.), q.tile(CL / 'silk_lustrous_ling/crepe_satin_diff_2k.jpg', 5.)
        q.col = field * (1 + .20 * q.dam + .05 * q.weave + .12 * (q.cloudy(9, seed) - .5))[..., None]; q.hgt = .010 * q.dam + .003 * q.weave; q.metal = np.zeros_like(q.X); q.sheen = np.full_like(q.X, .55) + .35 * q.dam
    def cloudy(q, size, seed, oct=3):
        r = np.random.default_rng(seed); a = np.zeros((q.h, q.w), 'f4')
        for o in range(oct): n = max(size / 2 ** o, .05); a += cv2.resize(r.random((int(q.H / n) + 3, int(q.W / n) + 3)).astype('f4'), (q.w, q.h), interpolation=cv2.INTER_CUBIC) / 2 ** o
        return (a - a.min()) / (a.max() - a.min())
    def comb(q, noise, vx, vy, n):
        acc = noise.copy(); xx, yy = np.meshgrid(np.arange(q.w, dtype='f4'), np.arange(q.h, dtype='f4'))
        for i in range(1, n): acc += cv2.remap(noise, xx + vx * i, yy + vy * i, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return acc / n
    def tile(q, path, size):
        im = cv2.imread(str(path)); k = int(size * K); im = cv2.resize(im, (k, k), interpolation=cv2.INTER_AREA if k < im.shape[0] else cv2.INTER_CUBIC).mean(2) / 255; im = np.tile(im, (q.h // k + 1, q.w // k + 1))[:q.h, :q.w].astype('f4'); return np.clip((im - im.mean()) / (im.std() * 2.5), -1, 1)
    def lay(q, m, c, h=None, me=0., sh=.4):
        m = np.clip(m, 0, 1); q.col = q.col * (1 - m[..., None]) + c * m[..., None]; q.metal = q.metal * (1 - m) + me * m; q.sheen = q.sheen * (1 - m) + sh * m
        if h is not None: q.hgt = q.hgt * (1 - m) + h * m
    def cord(q, d, w, pitch, along, h=.09): tw = np.sin(6.283 * (along / pitch + d / w * .3)); q.lay(soft(w - np.abs(d)), GOLD * (1 + .22 * tw)[..., None], h * np.sqrt(np.clip(1 - (d / w) ** 2, 0, 1)) + .008 * tw, .8, .9)
    def rect(q, x0, y0, x1, y1): return np.maximum(np.abs(q.X - (x0 + x1) / 2) - (x1 - x0) / 2, np.abs(q.Y - (y0 + y1) / 2) - (y1 - y0) / 2)          # below 0 inside
    def plate(q, *box): d = q.rect(*box); q.lay(soft(-d), hexc('#e7d3a6') * (1 + .05 * q.weave + .035 * q.dam + .10 * (q.cloudy(3, 8) - .5))[..., None], .004 * q.weave, 0, .25); q.cord(d, .10, .20, q.X + q.Y); q.cord(d + .42, .035, .12, q.X + q.Y, .03)
    def words(q, put, edge, stitch, cord=.062):
        """characters in padded satin stitch, a gold cord round every stroke; put = [(character, x, y, size)]"""
        a = Image.new('L', (q.w, q.h)); d = ImageDraw.Draw(a)
        for ch, x, y, size in put: f = ImageFont.truetype(FONT, int(size * K)); bx = d.textbbox((0, 0), ch, font=f); d.text((x * K - (bx[0] + bx[2]) / 2, y * K - (bx[1] + bx[3]) / 2), ch, font=f, fill=255)
        A = (np.asarray(a) > 127).astype('u1'); inn, outn = (cv2.distanceTransform(v, cv2.DIST_L2, 5) / K for v in (A, 1 - A)); sd = inn - outn; gy, gx = np.gradient(cv2.GaussianBlur(sd, (0, 0), 7)); n = np.hypot(gx, gy) + 1e-6
        noise = cv2.resize(np.random.default_rng(6).normal(size=(int(q.H / .030), int(q.W / .030))).astype('f4'), (q.w, q.h), interpolation=cv2.INTER_CUBIC); th = q.comb(noise, (gx / n).astype('f4'), (gy / n).astype('f4'), 26); th = np.clip(th / (th.std() * 2.2), -1, 1)
        q.lay(np.exp(-np.clip(outn, 0, 9) / .16) * .62 * (1 - A), edge * .45)                                       # the pressed-in silk round the stitches
        q.lay(soft(sd + .02), stitch * (1 + .10 * th)[..., None], .05 + .17 * np.clip(inn / .42, 0, 1) ** .6 + .010 * th, .05, .75)
        e = np.abs(sd + cord * .9) - cord; ang = np.arctan2(gy, gx); tw = np.sin(6.283 * ((q.X * -np.sin(ang) + q.Y * np.cos(ang)) / .17)); q.lay(soft(-e), GOLD * (1 + .18 * tw)[..., None], .07 + .05 * np.sqrt(np.clip(-e / cord, 0, 1)) + .006 * tw, .8, .9)
    def dragon(q, x, y, D, tint):
        k = int(D * K); x0, y0 = int(x * K - k / 2), int(y * K - k / 2); im = cv2.imread(str(CL / 'embroidery/chest_diff.png'), -1).astype('f4') / 255; hh = cv2.imread(str(CL / 'embroidery/chest_height.png'), -1).astype('f4'); hh = hh if hh.ndim == 2 else hh[..., 0]; hh /= hh.max()
        fit = lambda a: cv2.resize(a, (k, k), interpolation=cv2.INTER_AREA); pic = np.zeros((q.h, q.w, 4), 'f4'); pic[y0:y0 + k, x0:x0 + k] = fit(im); hd = np.zeros_like(q.X); hd[y0:y0 + k, x0:x0 + k] = fit(hh); q.lay(pic[..., 3], pic[..., :3] * np.array(tint, 'f4'), .02 + .12 * hd, .45, .8)
    def hem(q, edge):          # the long edges: another silk, two cords, a running stitch
        rim = np.minimum(q.X, q.W - q.X); q.lay(soft(.95 - rim), edge * (1 + .10 * q.weave + .16 * (q.cloudy(4, 3) - .5))[..., None], .004 * q.weave, sh=.5); q.cord(rim - .95, .10, .20, q.Y); q.cord(rim - 1.25, .045, .12, q.Y, .04)
        q.lay(np.clip(1.5 - np.hypot((rim - .48) / .055, (((q.Y / .52) % 1) - .5) / .30), 0, 1), GOLD * .92, .03, .6, .8); return rim
    def light(q, folds=1., rods=True):          # hanging folds, and the light of the lanterns from above on the right
        X, Y = q.X, q.Y; fold = folds * (.050 * np.sin(X * .74 + .5 * np.sin(Y * .09)) + .030 * np.sin(X * 1.55 + 1.3 + .7 * np.sin(Y * .06 + 1)) + .07 * (q.cloudy(7, 20 + q.seed, 2) - .5))
        def norm(h, s): h = cv2.GaussianBlur(h, (0, 0), s); return cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125) * K, cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125) * K
        ax, ay = norm(q.hgt, 1.2); bx, by = norm(fold, 6); nx, ny = -(ax * .9 + bx * 3.4), -(ay * .9 + by * 2.2); nz = 1 / np.sqrt(1 + nx * nx + ny * ny); nx *= nz; ny *= nz
        L = np.array([.42, -.50, .76]); L /= np.linalg.norm(L); hv = L + np.array([0, 0, 1.]); hv /= np.linalg.norm(hv); lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1); hal = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0, 1)
        occ = np.clip(1 - 2.6 * np.clip(cv2.GaussianBlur(q.hgt, (0, 0), 14) - q.hgt, 0, .2), .45, 1); warm = np.array([.80, .95, 1.06], 'f4'); spec = np.array([.55, .80, 1.], 'f4'); col, metal = q.col, q.metal
        lit = col * (.30 + .92 * lam)[..., None] * occ[..., None] * warm + (hal ** 26 * .20 * q.sheen * (1 - metal))[..., None] * spec * (.35 + .65 * col) + (hal ** 14 * .55 * metal)[..., None] * col * spec * 1.5
        if rods: lit *= (.45 + .55 * np.clip(Y / 1.1, 0, 1) ** .6 * np.clip((q.H - Y) / .9, 0, 1) ** .6)[..., None]          # in the shade of the rods
        return lit / (1 + .18 * lit) * 1.10


def silk(kind):          # the winner's banner
    words, FIELD, EDGE, STITCH, _ = KIND[kind]; FIELD, EDGE, STITCH = map(hexc, (FIELD, EDGE, STITCH)); q = Cloth(W, H, FIELD); rim = q.hem(EDGE); q.dragon(*DRAGON, (.42, .40, .80) if kind == 'gold' else (.9, 1., 1.08)); mx, top, pitch, size = CHARS
    q.words([(ch, mx, top + pitch * (i + .5), size * 1.12) for i, ch in enumerate(words)], EDGE, STITCH); q.plate(*PLATE); save(kind, q.light(), soft(rim - .02, .05)); print(kind)
def card(_=0):          # the silk the QR code hangs on: 30 x 38.2 rem, the code's place 26 x 26 at (2, 2.2)
    q = Cloth(30., 38.2, hexc(KIND['red'][1]), 3); rim = q.hem(hexc(KIND['red'][2])); d = q.rect(1.86, 2.06, 28.14, 28.34); q.lay(soft(-d), hexc('#fff4dc'), 0., 0, .1); q.cord(d, .13, .24, q.X + q.Y, .10); save('card', q.light(.8), soft(rim - .02, .05))
    q = Cloth(25., 4.4, hexc(KIND['red'][1]), 4); d = -q.rect(0, 0, q.W, q.H); q.cord(d - .16, .11, .22, q.X + q.Y, .08); q.cord(d - .48, .04, .12, q.X + q.Y, .04); save('plaque', q.light(.6, False), soft(d - .03, .04)); print('card')          # and the strip below it that counts down to the start
def bars(kind):          # the race at the top: a ribbon that grows, 60 x 1.3 rem, and a round badge with the boat's character, 3.4 rem
    words, FIELD, EDGE, STITCH, _ = KIND[kind]; FIELD, EDGE, STITCH = map(hexc, (FIELD, EDGE, STITCH)); up = 1.35 if kind != 'gold' else 1.05          # brighter than the banner: it is small and stands before the night
    q = Cloth(60., 1.3, FIELD * up, 5); d = np.minimum(q.Y, q.H - q.Y); q.cord(d - .13, .09, .22, q.X, .07); save('ribbon_' + kind, q.light(.5, False), soft(d - .02, .04))
    q = Cloth(3.4, 3.4, FIELD * up, 6); r = np.hypot(q.X - 1.7, q.Y - 1.7); q.words([(words[0], 1.7, 1.7, 2.35)], EDGE, STITCH if kind != 'gold' else hexc('#5e0c0a'), .035); q.cord(r - 1.52, .13, .26, np.arctan2(q.Y - 1.7, q.X - 1.7) * 1.52 * (.26 * 37 / (2 * np.pi * 1.52)), .10); save('badge_' + kind, q.light(.4, False), soft(1.655 - r, .04)); print('bars', kind)


def parts():
    """the rod above and the roller below (lacquered wood with gilt knobs), one tassel"""
    def turned(L, prof, wood, seed):
        n, m = int(L * K), int(2.2 * K); x, y = np.meshgrid((np.arange(n, dtype='f4') + .5) / K, (np.arange(m, dtype='f4') + .5) / K - 1.1); r = np.interp(np.minimum(x, L - x), *zip(*prof)).astype('f4'); u = np.clip(y / r, -1, 1); nz = np.sqrt(1 - u * u); sl = np.gradient(cv2.GaussianBlur(r, (0, 0), 2), axis=1) * K; sl = np.clip(sl, -3, 3); cap = np.minimum(x, L - x) < 1.5
        nn = np.stack([-sl * nz * 0 - sl, u, nz], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True); l = np.array([.35, -.62, .70]); l /= np.linalg.norm(l); hv = l + [0, 0, 1]; hv /= np.linalg.norm(hv); lam = np.clip(nn @ l, 0, 1); hal = np.clip(nn @ hv, 0, 1); rng = np.random.default_rng(seed); gr = cv2.GaussianBlur(cv2.resize(rng.random((m // 3, n // 60)).astype('f4'), (n, m), interpolation=cv2.INTER_CUBIC), (0, 0), 1)
        w = hexc(wood) * (.8 + .4 * gr)[..., None]; g = hexc('#d9a545') * (.92 + .16 * gr)[..., None]; c = np.where(cap[..., None], g * (.18 + .75 * lam)[..., None] + (hal ** 18 * .8)[..., None] * np.array([.55, .82, 1.]), w * (.22 + .9 * lam)[..., None] + (hal ** 46 * .5)[..., None] * np.array([.6, .82, 1.])); return c.astype('f4'), soft(r - np.abs(y), .03) * soft(r - .02, .02)
    knob = [(0, .0), (.04, .22), (.14, .38), (.30, .50), (.52, .56), (.74, .50), (.90, .36), (.96, .30), (1.0, .46), (1.12, .50), (1.20, .46), (1.24, .36), (1.36, .36), (1.40, .50), (1.50, .50), (1.52, .40)]
    save('rod', *turned(22.4, knob + [(10, .40)], '#5a1410', 1)); big = [(x, r * 1.35) for x, r in knob]; save('roller', *turned(22.4, big + [(10, .58)], '#5a1410', 2)); save('rod_card', *turned(33.4, knob + [(10, .40)], '#5a1410', 3)); save('roller_card', *turned(33.4, big + [(10, .58)], '#5a1410', 4))
    c = 60 * K; x, y = np.meshgrid((np.arange(c, dtype='f4') + .5) / K, (np.arange(int(.5 * K), dtype='f4') + .5) / K - .25); tw = np.sin(6.283 * (x / .30 + y / .16 * .3)); u = np.clip(y / .16, -1, 1); save('cord', GOLD * ((.35 + .75 * np.sqrt(1 - u * u) * (1 - .35 * u)) * (1 + .25 * tw))[..., None], soft(.16 - np.abs(y)))
    n, m = int(2.0 * K), int(6.4 * K); x, y = np.meshgrid((np.arange(n, dtype='f4') + .5) / K - 1., (np.arange(m, dtype='f4') + .5) / K); rng = np.random.default_rng(5); col = np.zeros((m, n, 3), 'f4'); al = np.zeros((m, n), 'f4'); red, gold = hexc('#a8181c'), hexc('#dba748')
    def put(a, c): nonlocal_ = np.clip(a, 0, 1)[..., None]; col[:] = col * (1 - nonlocal_) + c * nonlocal_; al[:] = np.maximum(al, nonlocal_[..., 0])
    sh = lambda r: np.sqrt(np.clip(1 - (x / r) ** 2, 0, 1)); put(soft(.055 - np.abs(x)) * (y < 1.3), gold * (.5 + .5 * sh(.055))[..., None])
    b = np.hypot(x, (y - 1.35) * 1.0); put(soft(.30 - b), gold * (.25 + .85 * np.clip((-(y - 1.35) * .6 + x * .3) / .3 + .55, 0, 1))[..., None])
    wid = np.interp(y, [1.7, 2.0, 2.5, 6.1], [.24, .34, .42, .62]).astype('f4'); f = cv2.GaussianBlur(cv2.resize(rng.random((9, n // 2)).astype('f4'), (n, m), interpolation=cv2.INTER_CUBIC), (0, 0), .8); f = (f - f.min()) / (f.max() - f.min()); end = 5.75 + .45 * cv2.resize(rng.random((1, n // 3)).astype('f4'), (n, m), interpolation=cv2.INTER_LINEAR)
    put(soft(wid - np.abs(x), .10) * (y > 1.66) * soft(end - y, .2), red * ((.40 + .75 * sh(wid * 1.05)) * (.55 + .75 * f))[..., None]); put(soft(wid + .03 - np.abs(x)) * (np.abs(y - 2.1) < .17), gold * ((.35 + .8 * sh(wid * 1.1)) * (.8 + .3 * np.sin(y * 70)))[..., None]); save('tassel', col, al); print('parts')


JOBS = {**{k: (silk, (k,)) for k in KIND}, 'parts': (parts, ()), 'card': (card, ()), **{'bar_' + k: (bars, (k,)) for k in ('red', 'green', 'gold')}}
if __name__ == '__main__':
    what = sys.argv[1:] or list(JOBS); cv2.setNumThreads(2)
    with Pool(min(4, len(what))) as p: [r.get() for r in [p.apply_async(*JOBS[n]) for n in what]]
