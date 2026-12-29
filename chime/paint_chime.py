"""paint_chime.py: the surfaces of the bell chime -> chime/textures/{panel,plate,plaque,bronze,silk}_{colour,orm,normal}.png (orm: R shade in the hollows, G rough, B metal) and chime/out/relief.npz (heights and outlines for chime.py)
panel = one of the six fields of the canopy, plate = the cloud it hangs from, plaque = the tablet, bronze = worn bell metal, 20 cm to a tile, silk = cords of the tassel. After references/chime. Run: ~/.local/opt/hunyuan3d/env/bin/python chime/paint_chime.py (10 s)"""
import sys; from pathlib import Path
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H.parent / 'boat')]
import cv2, numpy as np
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from ornament import LONG, PX, Relief, cast, curl, panel, spline
from surface import hx, mix, srgb, step
O, T = H / 'out', H / 'textures'; blur = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
def cloudy(h, w, cell, seed, slope=1.8):
    """noise 0..1 that joins up on all sides; cell = size of its largest spots in pixels"""
    r = np.random.default_rng(seed); fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.rfftfreq(w), indexing='ij'); f = np.hypot(fy, fx); a = 1 / (f + 1 / cell) ** slope; a[0, 0] = 0; n = np.fft.irfft2(np.fft.rfft2(r.normal(size=(h, w))) * a, (h, w)); n = (n - n.mean()) / n.std(); return np.clip(.5 + n * .27, 0, 1).astype('f4')
def slopes(h, px, wrap=False):
    e = np.pad(h, 1, mode='wrap' if wrap else 'edge'); dx, dy = (e[1:-1, 2:] - e[1:-1, :-2]) / 2 * px, (e[2:, 1:-1] - e[:-2, 1:-1]) / 2 * px; n = np.stack([-dx, dy, np.ones_like(dx)], -1); return np.round((n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5) * 255).astype('u1')
def save(name, colour, rough, metal, ao, h, px, size=None, wrap=False):
    for k, a in (('colour', np.round(srgb(colour) * 255).astype('u1')), ('orm', np.round(np.clip(np.stack([ao, rough, metal], -1), 0, 1) * 255).astype('u1')), ('normal', slopes(h, px, wrap))): cv2.imwrite(str(T / f'{name}_{k}.png'), (a if size is None else cv2.resize(a, size, interpolation=cv2.INTER_CUBIC))[..., ::-1])
    print(name, h.shape, 'height', round(float(h.min()), 2), round(float(h.max()), 2), flush=True)


def aged(h, gold, px, ground, seed, green=1.):
    """old bronze: dark ground, raised work rubbed bright on its ridges, dirt and verdigris in the hollows"""
    H_, W_ = h.shape; low = lambda s: h - blur(h, s * px); ridge = np.clip(low(.45) / .13, -1, 1); foot = np.clip(-low(.8) / .10, 0, 1); hollow = np.clip(-low(.25) / .06, 0, 1); n = [cloudy(H_, W_, c * px, seed + i) for i, c in enumerate((9, 2.2, .7, 3.5))]
    base = mix(hx(ground[0]), hx(ground[1]), step(.25, .75, n[0])); base = mix(base, hx('#5d4533'), step(.52, .82, n[1]) * .6); base = mix(base, hx('#5f8a80'), step(.62, .9, n[3]) * .50 * green); base = mix(base, hx('#8f8a78'), np.clip(low(.12) / .012, 0, 1) * .12)
    met = mix(hx('#6b4f2a'), hx('#b08f58'), np.clip(.45 + .55 * ridge + .45 * (n[2] - .5), 0, 1)); met = mix(met, hx('#dcc391'), step(.45, 1, ridge + .35 * (n[1] - .5)) * .75); met = mix(met, hx('#4a3a26'), step(.60, .85, n[1]) * .45)
    c = mix(base, met, gold); c = mix(c, hx('#3f7468'), np.clip(foot * step(.50, .72, n[3]) * .6 + hollow * step(.45, .7, n[1]) * .35, 0, .7) * min(1, green * 1.3)); c = c * (1 - .62 * np.clip(.65 * foot + .6 * hollow, 0, 1))[..., None]
    rough = mix(.50 + .16 * n[2], .33 + .20 * n[1] - .07 * np.clip(ridge, 0, 1), gold) + .22 * np.clip(foot + hollow, 0, 1); metal = mix(.80 - .25 * step(.55, .9, n[3]), np.full_like(h, .96), gold) - .35 * np.clip(foot * .6 + hollow * .4, 0, 1); return c, rough, metal, 1 - .55 * np.clip(.6 * foot + .5 * hollow, 0, 1)
def one_panel():
    h, g, out = panel(); pits = np.clip(cloudy(*h.shape, .35 * PX, 41, 1.4) - .80, 0, 1) * .10; h = h - pits * (1 - g); c, r, m, a = aged(h, g, PX, ('#2b3539', '#48565b'), 10, .5); save('panel', c, r, m, a, h, PX, (2048, 2048)); return dict(panel=h)


Q = .0635                                                                                # cm to a pixel of the enlarged picture of the plate and the tablet
half = lambda L: (np.array(L, float) - [340, 0]) * Q
def cloud():
    """the ruyi cloud: outline from the picture, right half, mirrored"""
    a = [spline(half(p), 14) for p in ([(340, 418), (380, 420), (420, 432), (455, 458), (473, 490)], [(473, 490), (503, 487), (537, 500), (563, 527), (575, 565), (570, 600), (548, 630), (520, 646), (492, 652)], [(492, 652), (480, 674), (455, 693), (425, 702), (392, 701), (362, 688), (340, 668)])]; R = np.concatenate([a[0], a[1][1:], a[2][1:]]); hole = spline(half([(340, 486), (368, 492), (384, 512), (377, 535), (358, 548), (340, 545)]), 10); both = lambda p: np.r_[p, (p * [-1, 1])[::-1][1:-1]]
    return both(R), both(hole)
def one_plate():
    px = 48; O_, I = cloud(); lo = O_.min(0); r = Relief(32, 20, lo[1] - 1, px); L = r.line; ring = lambda p: np.r_[p, p[:2]]; d = cv2.distanceTransform(r.area(O_), cv2.DIST_L2, 5) / px; rim = .34 * np.sqrt(np.clip(1 - ((d - .55) / .5) ** 2, 0, 1)); k = rim > r.h; r.h[k] = rim[k]; r.gold[k] = 1; d2 = cv2.distanceTransform(1 - r.area(I), cv2.DIST_L2, 5) / px; rim = .26 * np.sqrt(np.clip(1 - ((d2 - .35) / .33) ** 2, 0, 1)); k = rim > r.h; r.h[k] = rim[k]; r.gold[k] = 1
    P = lambda *p: spline(half(p), 22); C = lambda c, q, a, t, s: curl(half([c])[0], q * Q, a, t, s, .16, sq=.95); kw = dict(flat=True, ease=.12)
    L(np.r_[C((410, 506), 25, 250, 1.35, -1)[::-1], P((402, 482), (425, 484), (436, 506), (429, 534), (440, 562), (468, 576), (502, 570)), C((497, 544), 27, 75, 1.45, -1)], .32, .36, taper=(.4, .4), **kw); L(np.r_[P((512, 508), (538, 522), (546, 556), (526, 588), (492, 602), (466, 606), (456, 634), (436, 660)), C((410, 640), 33, 40, 1.4, 1)], .32, .36, taper=(.3, .4), **kw); L(P((364, 668), (352, 640), (356, 612), (372, 600)), .22, .26, taper=(1, .3), **kw)
    n = cast(r.h.shape, px, 8) + .03 * (cloudy(*r.h.shape, .14 * px, 9, 1.) - .5) * (r.h < .02); h = blur(r.h, .8) + n; c, ro, m, a = aged(h, blur(r.gold * (r.h > .03), .8), px, ('#4c3f2c', '#6b5a3e'), 20, .5); save('plate', c, ro, m, a, h, px, (2048, 1280)); return dict(plate=h, plate_out=O_, plate_hole=I, plate_y0=r.y0)


W2, H2, N2 = 7.85, 13.5, 1.75                                                            # the tablet: half width, half height, its cut corners
def tablet():
    a = np.linspace(np.pi, np.pi / 2, 12); k = np.stack([W2 + N2 * np.cos(a) * 1., -H2 + N2 * np.sin(a)], 1); k = np.r_[k[::-1]] if k[0, 1] > k[-1, 1] else k; c = np.array([[W2 - N2, -H2], *np.stack([W2 - N2 * np.sin(np.linspace(np.pi / 2, 0, 12)) , -H2 + N2 * (1 - np.cos(np.linspace(np.pi / 2, 0, 12))) * 0 + N2 * np.cos(np.linspace(np.pi / 2, 0, 12))], 1)[1:], [W2, -H2 + N2]]); R = np.r_[c, (c * [1, -1])[::-1]]; return np.r_[R, (R * [-1, 1])[::-1]]
def one_plaque():
    px = 64; O_ = tablet(); r = Relief(16.4, 28, -14, px); L, F = r.line, r.fill; kw = dict(flat=True, ease=.08); d = cv2.distanceTransform(r.area(O_), cv2.DIST_L2, 5) / px; rim = .36 * np.sqrt(np.clip(1 - ((d - .48) / .46) ** 2, 0, 1)); k = rim > r.h; r.h[k] = rim[k]; r.gold[k] = 1
    x0, y0 = 3.75, 10.9; L([(x0, -y0), (x0, y0)], .10, .20, both=True, **kw); [L([(-x0, s * y0), (x0, s * y0)], .10, .20, both=False, **kw) for s in (1, -1)]                                                          # a thin frame round the writing
    for m in (1, -1):                                                                      # scrolls between the frame and the rim: a wave with a curl in every bend
        f = lambda p: np.asarray(p, float) * [1, m]; xm = 5.35; ys = np.linspace(0, y0 - .2, 5); y = np.linspace(0, y0 - .2, 160); wave = xm + .62 * np.cos(y / (y0 - .2) * 4 * np.pi); L(f(np.stack([wave, y], 1)), .15, .24, **kw)
        for i in range(4): s = 1 if i % 2 else -1; c = (xm + s * .30, (ys[i] + ys[i + 1]) / 2 - .0); L(f(curl(c, .82, 90 if s > 0 else 270, 1.35, s, .16, sq=1.)), .13, .22, taper=(.6, .5), **kw); [L(f(spline([(c[0] + s * .15, c[1] + q * 1.0), (c[0] + s * .75, c[1] + q * 1.15), (c[0] + s * .95, c[1] + q * .8)], 10)), .11, .20, taper=(1, .3), **kw) for q in (1, -1)]
        L(f(curl((5.3, 11.5), 1.0, 200, 1.5, 1, .14, sq=.95)), .15, .24, taper=(.6, .5), **kw); L(f(np.r_[spline([(4.4, 11.8), (3.5, 12.35), (2.6, 11.9)], 12), curl((2.2, 11.75), .62, 20, 1.2, -1, .18, sq=.95)]), .14, .24, taper=(.6, .5), **kw); L(f(np.r_[spline([(2.9, 12.2), (1.9, 12.5), (1.0, 12.2)], 12)]), .12, .22, taper=(.4, .4), **kw)
        for a in np.linspace(0, 2 * np.pi, 6)[:-1]: F(f(np.array([0, 11.95]) + .42 * np.array([np.cos(a), np.sin(a)]) + .30 * np.stack([np.cos(np.linspace(0, 6.28, 20)), np.sin(np.linspace(0, 6.28, 20))], 1)), .26, 1, .25, both=False, flat=True)
        r.bead((0, 11.95 * m), .24, .40, 1, False, True)
    k = 4; t = Image.new('L', (r.W, r.H), 0); g = ImageDraw.Draw(t); f = ImageFont.truetype('/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc', int(5.2 * px), index=2); [g.text((r.W / 2, (14 + (i - 1.5) * 5.22) * px), z, 255, f, 'mm') for i, z in enumerate('器语无声')]; a = (np.array(t) > 127).astype('u1'); e = cv2.distanceTransform(a, cv2.DIST_L2, 5) / px; h = np.where(a > 0, .13 + .19 * np.sqrt(np.clip(1 - (1 - np.clip(e / .16, 0, 1)) ** 2, 0, 1)), 0); b = h > r.h; r.h[b] = h[b]; r.gold[b] = 1
    n = cast(r.h.shape, px, 12) + .035 * (cloudy(*r.h.shape, .12 * px, 13, 1.) - .5) * (r.h < .02); h = blur(r.h, 1.1) + n; c, ro, m, a = aged(h, blur(r.gold * (r.h > .03), 1.), px, ('#453927', '#5f4f36'), 30, .35); save('plaque', c, ro, m, a, h, px, (1024, 1748)); return dict(plaque=h, plaque_out=O_)


def one_bronze():
    n = 2048; px = n / 20; N = [cloudy(n, n, c * px, 50 + i) for i, c in enumerate((6, 1.6, .5, 3))]; pit = step(.80, .93, cloudy(n, n, .22 * px, 60, 1.2)) * step(.45, .7, N[3]); r = np.random.default_rng(61); s = np.zeros((n, n), 'u1')
    for _ in range(420): x, y, a, l = r.integers(n), r.integers(n), r.normal() * .5 + (0 if r.random() < .6 else 1.5), r.exponential(90) + 15; cv2.line(s, (x, y), (int(x + l * np.cos(a)), int(y + l * np.sin(a))), int(r.integers(60, 200)), 1, cv2.LINE_AA)
    s = blur(s.astype('f4') / 255, .7); c = mix(hx('#6b512c'), hx('#a3864f'), step(.25, .75, N[0] * .6 + N[1] * .4)); c = mix(c, hx('#53412a'), step(.58, .82, N[1]) * .60); c = mix(c, hx('#4b4a3a'), step(.62, .85, N[3]) * .45); c = mix(c, hx('#d3bb88'), np.clip(s * .5 + step(.66, .9, N[2]) * .30, 0, 1)); c = c * (1 - .55 * pit)[..., None]
    h = .004 * (N[2] - .5) + .012 * (N[1] - .5) + .0012 * (cloudy(n, n, .12 * px, 63, 1.1) - .5) - .010 * pit - .002 * s; rough = .27 + .16 * N[1] + .10 * step(.55, .85, N[3]) + .25 * pit - .05 * s; save('bronze', c, rough, .97 - .3 * pit, 1 - .4 * pit, h, px, wrap=True); return {}
def one_silk():
    """threads of a tassel cord: v along it, 1 cm; two plies twisted"""
    n = 512; y, x = np.meshgrid(np.arange(n) / n, np.arange(n) / n, indexing='ij'); t = (x * 2 + y * 4) % 1; h = .035 * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0, 1)); fine = .5 + .5 * np.sin((x * 2 + y * 4) * 2 * np.pi * 7 + 1.5 * np.sin(2 * np.pi * y * 2)); h = h + .003 * fine; k = np.clip(h / .035, 0, 1); q = cloudy(n, n, 160, 71); c = mix(hx('#38091a'), hx('#6f1a2d'), np.clip(k * .8 + .2 * fine, 0, 1)) * (.85 + .3 * q)[..., None]; save('silk', c, .52 + .12 * (1 - k), 0 * h, .55 + .45 * k, h, n / 1.0 * .5, wrap=True); return {}


if __name__ == '__main__':
    O.mkdir(exist_ok=True); T.mkdir(exist_ok=True); J = (one_panel, one_plate, one_plaque, one_bronze, one_silk)
    with ProcessPoolExecutor(5) as e: R = [f.result() for f in [e.submit(j) for j in J]]
    np.savez_compressed(O / 'relief.npz', **{k: v for r in R for k, v in r.items()})
