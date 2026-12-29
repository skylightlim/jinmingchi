"""Paints the flower scroll for collar bands and cuffs (outfits.json, decoration of A3_collar): peony, camellia, plum, hibiscus.
Own drawing, no outside picture. One repeat is 30 cm along the band and 6 cm high; it tiles along the band.
Run: python paint.py   (needs numpy, opencv)  ->  fabric/painted/scroll_paint_4k.png (RGBA), scroll_height_4k.png, handloom_60cm_2k.png"""
import math
from pathlib import Path
import cv2
import numpy as np

W, H, K = 30.0, 6.0, 272                                       # cm, cm, drawing pixels per cm (halved at the end)
OUT = Path(__file__).resolve().parent / 'fabric' / 'painted'
hx = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255
RED, PINK, GREEN, CREAM, INK = map(hx, ('#B5463C', '#D98A8A', '#5F7F5C', '#F2EBDD', '#5B4636'))
DEEP, PALE = RED * .72, PINK * .45 + CREAM * .55
rng = np.random.default_rng(1101)
nx, ny = int(W * K), int(H * K)
col, cov, hgt = np.zeros((ny, nx, 3), np.float32), np.zeros((ny, nx), np.float32), np.zeros((ny, nx), np.float32)
streak = cv2.resize(rng.normal(size=(60, 60)).astype(np.float32), (900, 900), interpolation=cv2.INTER_CUBIC)


def shape(pts, colour, base, reach, ink=.022, lift=1.0, veins=(), alpha=.95):
    """paint one closed outline (cm). colour(t, side) -> rgb from t = 0 at `base` to 1 at distance `reach`; then its ink line"""
    pts = np.asarray(pts, float)
    for dx in (-W, 0, W):
        q = pts + [dx, 0]
        lo, hi = q.min(0) - .1, q.max(0) + .1
        if hi[0] < 0 or lo[0] > W:
            continue
        x0, y0 = max(int(lo[0] * K), 0), max(int(lo[1] * K), 0)
        x1, y1 = min(int(hi[0] * K) + 1, nx), min(int(hi[1] * K) + 1, ny)
        if x1 <= x0 or y1 <= y0:
            continue
        o = np.array([x0, y0])
        iq = np.round((q * K - o) * 16).astype(np.int32)
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [iq], 255, cv2.LINE_AA, 4)
        yy, xx = np.mgrid[y0:y1, x0:x1] / K
        bx, by = xx - base[0] - dx, yy - base[1]
        t = np.clip(np.hypot(bx, by) / reach, 0, 1)
        an = np.arctan2(by, bx)
        g = streak[((an * 90).astype(int)) % 900, (t * 120).astype(int) % 900]          # brush streaks running out from the base
        rgb = colour(np.clip(t + .05 * g, 0, 1))
        a = m.astype(np.float32) / 255 * alpha
        # the wash stays a little inside the ink line and is thinner in places
        d = cv2.distanceTransform((m > 127).astype(np.uint8), cv2.DIST_L2, 3) / K
        rgb = rgb * (1 - .10 * np.exp(-(d / .03) ** 2))[..., None]
        s = np.s_[y0:y1, x0:x1]
        col[s] = col[s] * (1 - a[..., None]) + rgb * a[..., None]
        cov[s] = cov[s] + a * (1 - cov[s])
        hgt[s] = hgt[s] * (1 - a) + a * (.35 + .65 * np.clip(d / .12, 0, 1) ** .5) * lift
        lines = [(iq, True, ink)] + [(np.round(((np.asarray(v) + [dx, 0]) * K - o) * 16).astype(np.int32), False, ink * .6) for v in veins]
        for l, closed, w in lines:
            lm = np.zeros_like(m)
            seg = np.concatenate([l, l[:1]]) if closed else l
            ph = rng.uniform(0, 6)
            for i, (p1, p2) in enumerate(zip(seg, seg[1:])):   # a brush line swells and thins
                f = .75 + .45 * math.sin(ph + i * 5.0 / len(seg))
                cv2.line(lm, tuple(map(int, p1)), tuple(map(int, p2)), 255, max(1, round(w * f * K)), cv2.LINE_AA, 4)
            la = lm.astype(np.float32) / 255 * (.88 if closed else .5)
            col[s] = col[s] * (1 - la[..., None]) + INK * .8 * la[..., None]
            cov[s] = cov[s] + la * (1 - cov[s])
            hgt[s] = np.maximum(hgt[s] - .15 * la * (cov[s] > .5), 0)


def ramp(*c):
    c = np.array(c, float)
    return lambda t: np.stack([np.interp(t, np.linspace(0, 1, len(c)), c[:, i]) for i in range(3)], -1).astype(np.float32)


class Flower:
    def __init__(s, x, y, size, turn=0., squash=.86):
        s.c, s.k = np.array([x, y]), size
        a, b = math.cos(turn), math.sin(turn)
        s.M = np.array([[a, -b], [b, a]]) @ np.diag([1, squash])

    def put(s, p):
        return s.c + np.asarray(p, float) @ s.M.T * s.k

    def petal(s, ang, r0, r1, wide, colour, lobes=1, notch=.0, ruffle=.0, veins=3, **kw):
        """petal from radius r0 to r1 (in flower sizes), `wide` = half angle; lobes and notch shape its tip"""
        u = np.linspace(-1, 1, 60)
        tip = r1 * (1 - .16 * np.abs(u) ** 3 - notch * np.exp(-(u / .16) ** 2) + ruffle * np.cos(u * math.pi * lobes) * (1 - u ** 4))
        body = np.sqrt(np.clip(1 - np.abs(u) ** 3.2, 0, 1))
        r = r0 + (tip - r0) * (.18 + .82 * body)
        a = ang + wide * u * (.62 + .38 * body)
        P = np.r_[np.c_[r * np.cos(a), r * np.sin(a)], [[r0 * .4 * math.cos(ang), r0 * .4 * math.sin(ang)]]]
        v = []
        for f in np.linspace(-.55, .55, veins) if veins else []:
            q = np.linspace(.25, .80, 12)
            aa = ang + wide * f * (.35 + .75 * q)
            v.append(s.put(np.c_[(r0 + (r1 - r0) * q) * np.cos(aa), (r0 + (r1 - r0) * q) * np.sin(aa)]))
        shape(s.put(P), colour, s.c, r1 * s.k, veins=v, **kw)

    def dots(s, r, n, size, colour, jitter=.12, stalk=None):
        for a in np.linspace(0, 2 * math.pi, n, endpoint=False) + rng.uniform(0, 1):
            q = r * (1 + rng.uniform(-jitter, jitter))
            p = np.array([q * math.cos(a), q * math.sin(a)])
            if stalk:
                n_ = np.array([-math.sin(a), math.cos(a)]) * .012
                shape(s.put([p * stalk + n_, p + n_, p - n_, p * stalk - n_]), ramp(CREAM, CREAM), s.c, 1, ink=.006)
            t = np.linspace(0, 2 * math.pi, 14)
            shape(s.put(p + size * np.c_[np.cos(t), np.sin(t)]), ramp(colour, colour), s.c, 1, ink=.010, lift=1.2)


def leaf(x, y, ang, length, width, lobes=0, bend=.25, dark=1.0):
    """leaf from its stalk end; one half darker than the other, with midrib and side veins"""
    t = np.linspace(0, 1, 50)
    a = ang + bend * (t - .3)
    mid = np.c_[x + np.cumsum(np.cos(a)) * length / 50, y + np.cumsum(np.sin(a)) * length / 50]
    n = np.c_[-np.sin(a), np.cos(a)]
    w = width * np.sin(math.pi * t ** .8) ** .8 * (1 + (.28 * np.cos(t * math.pi * 2 * lobes) if lobes else .03 * np.cos(t * 60)))
    w[[0, -1]] = 0
    g1, g2 = GREEN * .74 * dark, GREEN * 1.02 * dark + .05
    for sg, c in ((1, ramp(g1, g1 * 1.1, g2 * .95)), (-1, ramp(g2, g2, g2 * .9 + CREAM * .10))):
        v = []
        for q in np.arange(8, 42, 6):
            e = min(q + 5, 49)
            v.append(np.array([mid[q], mid[e] + n[e] * w[e] * .72 * sg]))
        shape(np.r_[mid, (mid + n * (w * sg)[:, None])[::-1]], c, (x, y), length, veins=v, ink=.018, lift=.75)


def stem(pts, w0, w1, colour=None):
    p = np.asarray(pts, float)
    d = np.gradient(p, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1, keepdims=True)
    w = np.linspace(w0, w1, len(p))[:, None] / 2
    c = GREEN * .62 + INK * .3 if colour is None else colour
    shape(np.r_[p + n * w, (p - n * w)[::-1]], ramp(c, c * 1.1), p[0], W, ink=.012, lift=.6)


def peony(x, y, r):
    f = Flower(x, y, r, .2)
    outer, mid, inn = ramp(DEEP, RED, PINK, PALE), ramp(DEEP, RED, PINK * .8 + RED * .2, PALE), ramp(DEEP, DEEP, RED, PINK)
    for i in range(8):
        f.petal(i * math.tau / 8 + rng.uniform(-.06, .06), .12, 1.0 + rng.uniform(-.05, .05), .50, outer, lobes=3, ruffle=.055)
    for i in range(7):
        f.petal(i * math.tau / 7 + .3, .10, .76 + rng.uniform(-.05, .04), .53, mid, lobes=3, ruffle=.05)
    for i in range(6):
        f.petal(i * math.tau / 6 + .1, .06, .53 + rng.uniform(-.04, .04), .56, inn, lobes=2, ruffle=.05, veins=2)
    for i in range(5):
        f.petal(i * math.tau / 5 + .5, .02, .30, .62, ramp(DEEP * .85, DEEP, RED), veins=0)
    f.dots(.13, 9, .035, CREAM)


def camellia(x, y, r):
    f = Flower(x, y, r, -.3)
    c = ramp(DEEP * .9, DEEP, RED, RED * .85 + PINK * .2)
    for i in range(5):
        f.petal(i * math.tau / 5 + .6, .1, 1.0, .68, c, notch=.09)
    for i in range(4):
        f.petal(i * math.tau / 4 + .1, .1, .70, .74, c, notch=.08)
    t = np.linspace(0, math.tau, 30)
    shape(f.put(.27 * np.c_[np.cos(t), np.sin(t)]), ramp(CREAM * .8, CREAM), f.c, .3 * r, ink=.014)
    f.dots(.27, 16, .040, CREAM * .97, jitter=.10, stalk=.3)
    f.dots(.12, 7, .036, CREAM * .97)


def plum(x, y, r, turn=0.):
    f = Flower(x, y, r, turn)
    for i in range(5):
        f.petal(i * math.tau / 5 + .3, .08, 1.0, .60, ramp(PINK, PALE, CREAM, CREAM), veins=0, ink=.018)
    f.dots(.46, 11, .055, INK * .6 + RED * .4, stalk=.15)
    f.dots(.05, 3, .06, GREEN)


def bud(x, y, ang, r):
    f = Flower(x, y, r, ang, 1.0)
    f.petal(.25, .0, 1.0, .5, ramp(RED, PINK, PALE), veins=0, ink=.016)
    f.petal(-.2, .0, .95, .45, ramp(RED, PINK, PALE), veins=0, ink=.016)
    for a in (-.6, 0, .6):
        f.petal(a, -.1, .42, .35, ramp(GREEN * .7, GREEN), veins=0, ink=.014)


def hibiscus(x, y, r):
    f = Flower(x, y, r, .5)
    c = ramp(DEEP, RED * .6 + PINK * .4, PINK, PALE, CREAM * .97)
    for i in range(5):
        f.petal(i * math.tau / 5 + .2, .03, 1.0 + rng.uniform(-.05, .05), .98, c, lobes=3, ruffle=.05, veins=7)
    p = np.c_[np.linspace(0, .40, 14), .08 * np.sin(np.linspace(0, 2.4, 14))]
    stem(f.put(p), .09, .05, CREAM * .9)
    for q in p[5:]:
        for sg in (-1, 1):
            t = np.linspace(0, math.tau, 10)
            shape(f.put(q + [.01, sg * .06] + .034 * np.c_[np.cos(t), np.sin(t)]), ramp(CREAM, CREAM), f.c, 1, ink=.009, lift=1.2)


def main():
    wave = lambda x: H / 2 + 1.25 * np.sin(2 * math.pi * 2 * np.asarray(x) / W)          # two waves in a repeat, a flower in every bay
    x = np.linspace(-1, W + 1, 900)
    stem(np.c_[x, wave(x)], .13, .13)
    bays = [(3.75, 1), (11.25, -1), (18.75, 1), (26.25, -1)]
    for i, (c, s) in enumerate(bays):                          # side shoots curl into the bays, leaves on both sides
        y = H / 2 - s * .35
        for sg in (-1, 1):
            a0 = c + sg * 3.1
            q = np.linspace(0, 1, 30)
            stem(np.c_[a0 - sg * 2.2 * q, wave(a0) + (y - wave(a0)) * q ** 1.4], .09, .05)
        up = -s
        shapes = [(2.75, .10, 1.9, .42), (-2.75, math.pi - .10, 1.9, .42), (2.1, .75, 1.7, .40), (-2.1, math.pi - .75, 1.7, .40),
                  (1.35, 1.05, 1.5, .36), (-1.35, math.pi - 1.05, 1.5, .36)]
        for dx, an, l, w in shapes:
            lob = 3 if i in (0, 3) else 0
            dx, an, l, w = dx + rng.uniform(-.3, .3), an + rng.uniform(-.28, .28), l * rng.uniform(.8, 1.15), w * rng.uniform(.88, 1.12)
            leaf(c + dx * .62, y + up * .55 * abs(math.sin(an)), up * an, l, w * (1.2 if lob else 1), lob, .5 * up * np.sign(dx), rng.uniform(.9, 1.08))
        for sg in (-1, 1):                                     # small leaves on the main stem between the flowers
            a = c + sg * 3.45
            leaf(a, float(wave(a)), -s * (math.pi / 2 - sg * .5 + rng.uniform(-.35, .35)), 1.25 * rng.uniform(.8, 1.15), .27, 0, .4 * sg, 1.0)
        for dx, an, l in ((1.7, .55, 1.5), (-1.7, math.pi - .55, 1.5)):
            an, l = an + rng.uniform(-.3, .3), l * rng.uniform(.8, 1.2)
            leaf(c + dx * .6, y - up * .5, -up * an, l, .36, 3 if i in (0, 3) else 0, -.4 * up * np.sign(dx), .95)
    peony(3.75, H / 2 - .30, 2.05)
    camellia(11.25, H / 2 + .30, 1.60)
    twig = np.linspace(0, 1, 40)
    stem(np.c_[16.9 + 3.9 * twig, H / 2 + .7 - 1.6 * twig + .35 * np.sin(twig * 7)], .12, .05, INK)
    for a, b, r, t in ((17.75, 2.55, .82, .2), (19.55, 2.05, .74, 1.1), (18.95, 3.55, .78, 2.0)):
        plum(a, b, r, t)
    for a, b, an, r in ((20.75, 2.05, -.4, .42), (17.0, 3.75, 2.6, .40), (20.35, 3.2, .5, .38)):
        bud(a, b, an, r)
    hibiscus(26.25, H / 2 + .25, 1.95)
    f = lambda a: cv2.resize(a, (nx // 2, ny // 2), interpolation=cv2.INTER_AREA)
    c, a, h = f(col), f(cov), f(hgt)
    c = c / np.maximum(a, 1e-3)[..., None]
    fill = cv2.GaussianBlur(f(col), (0, 0), 12) / np.maximum(cv2.GaussianBlur(a, (0, 0), 12), 1e-3)[..., None]
    c = np.where(a[..., None] > .02, c, fill)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / 'scroll_paint_4k.png'), (np.clip(np.dstack([c[..., ::-1], a]), 0, 1) * 255 + .5).astype(np.uint8))
    cv2.imwrite(str(OUT / 'scroll_height_4k.png'), (np.clip(h / 1.3, 0, 1) * 65535).astype(np.uint16))
    print('scroll', c.shape, 'painted', round(float(a.mean()), 3))
    return c, a


def handloom(side=60.0, n=2048):
    """what makes hand-woven silk look alive from a metre away: weft threads of uneven thickness and tension, a few slubs,
    slightly uneven dye. Grey map, 0.5 = even cloth, tiles every 60 cm; across = weft, up = warp."""
    r = np.random.default_rng(960)
    def bands(cm, amount):                                      # noise that differs from thread to thread, slowly changing along it
        a = r.normal(size=(n, n)).astype(np.float32)
        f = np.fft.rfft2(a)
        fy, fx = np.fft.fftfreq(n)[:, None] * n / side, np.fft.rfftfreq(n)[None] * n / side      # cycles per cm
        f *= np.exp(-(fx * cm[0]) ** 2) * np.exp(-(fy * cm[1]) ** 2)
        a = np.fft.irfft2(f, (n, n))
        return amount * a / a.std()
    m = bands((14, .05), 1.0) + bands((9, .35), .8) + bands((.05, 16), .45) + bands((5, 7), .55)
    for _ in range(230):                                        # slubs: a thicker bit of weft, 1 to 5 cm long
        x, y, l = r.uniform(0, n), int(r.uniform(0, n)), r.uniform(1, 5) * n / side
        d = np.abs((np.arange(n) - x + n / 2) % n - n / 2) / (l / 2)
        for k, w in ((-1, .4), (0, 1), (1, .4)):
            m[(y + k) % n] += w * 2.6 * np.clip(1 - d, 0, 1) ** .6 * r.uniform(.4, 1)
    m = np.clip(.5 + .13 * (m - m.mean()) / m.std(), 0, 1)
    cv2.imwrite(str(OUT / 'handloom_60cm_2k.png'), (m * 255 + .5).astype(np.uint8))


if __name__ == '__main__':
    c, a = main()
    handloom()
    import sys
    if len(sys.argv) > 1:                                      # preview on the silk colour
        g = hx('#EADFBE')
        v = g * (1 - a[..., None]) + c * a[..., None]
        cv2.imwrite(sys.argv[1], (cv2.resize(np.vstack([v[:, :v.shape[1] // 2], v[:, v.shape[1] // 2:]]), None, fx=.75, fy=.75, interpolation=cv2.INTER_AREA)[..., ::-1] * 255).astype(np.uint8))
