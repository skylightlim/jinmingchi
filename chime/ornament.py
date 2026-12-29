"""ornament.py: the raised ornament of the chime's canopy, drawn as curves on a grid laid over the owner's picture (references/chime/chime-front.jpg; all numbers are pixels of that picture, left half, mirrored at x = 432)
panel() -> height of one of the six panels in cm and what is gilded, on a flat sheet: x across (cm from the middle), y = way down the curved panel from the top (cm), PX pixels to a cm. Run it to see the sheet: ~/.local/opt/hunyuan3d/env/bin/python chime/ornament.py out.png"""
import sys
import cv2, numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
CM, MID, TOP, PX = .247, 432., 207., 24                                              # cm to a picture pixel, middle, top of the canopy, sheet's fineness
# the canopy's outline in the picture: (y, half width); the rib beside the front panel: (y, distance from the middle)
OUT_ = np.array([(207, 0), (209, 12), (215, 27), (224, 54), (235, 78), (250, 104), (270, 129), (290, 148), (305, 160), (325, 172), (345, 182), (365, 191), (385, 199), (408, 206)], float)
RIB = np.array([(207, 0), (212, 14), (215, 24), (225, 41), (240, 56), (255, 66), (270, 74.5), (285, 81.5), (300, 87.5), (315, 93), (330, 98), (345, 102), (365, 106), (385, 109), (408, 111)], float)
_t = np.r_[0, np.cumsum(np.hypot(*np.diff(OUT_, axis=0).T))]; _q = np.linspace(0, _t[-1], 4000); _y, _r = PchipInterpolator(_t, OUT_[:, 0])(_q), PchipInterpolator(_t, OUT_[:, 1])(_q); S_ = np.r_[0, np.cumsum(np.hypot(np.diff(_y), np.diff(_r)))] * CM; Z_, R_ = (_y - TOP) * CM, _r * CM
radius = lambda s: np.interp(s, S_, R_)
drop = lambda s: np.interp(s, S_, Z_)
way = lambda z: np.interp(z, Z_, S_)
rib = PchipInterpolator(RIB[:, 0], RIB[:, 1]); LONG = S_[-1]
def sheet(p):
    """picture -> sheet, cm"""
    p = np.atleast_2d(np.asarray(p, float)); s = way((p[:, 1] - TOP) * CM); return np.stack([(p[:, 0] - MID) / np.maximum(rib(np.clip(p[:, 1], 209, 407)), 1) * np.pi / 6 * radius(s), s], 1)
def spline(p, n=26, closed=False):
    p = np.asarray(p, float); p = np.r_[p, p[:1]] if closed else p; t = np.r_[0, np.cumsum(np.maximum(np.hypot(*np.diff(p, axis=0).T), 1e-6) ** .6)]; return CubicSpline(t, p, bc_type='periodic' if closed else 'natural')(np.linspace(0, t[-1], n * len(p)))
def curl(c, r, a0, turns, sign=1, end=.12, n=70, sq=.8):
    """a spiral in picture pixels that ends in a small eye"""
    k = np.linspace(0, 1, n); a = np.radians(a0) + sign * k * turns * 2 * np.pi; q = r * (1 - (1 - end) * k ** .85); return np.stack([c[0] + q * np.cos(a), c[1] + q * sq * np.sin(a)], 1)
class Relief:
    """a flat sheet with raised work on it: w x h cm, x from -w/2, y down from y0; flat=True: points are already cm on the sheet"""
    def __init__(s, w=56., h=LONG + 2, y0=0., px=PX): s.px, s.x0, s.y0 = px, -w / 2, y0; s.W, s.H = int(w * px), int(h * px); s.X, s.Y = np.meshgrid((np.arange(s.W) + .5) / px + s.x0, (np.arange(s.H) + .5) / px + y0); s.h, s.gold = np.zeros((s.H, s.W), 'f4'), np.zeros((s.H, s.W), 'f4')
    def put(s, box, h, gold): y0, y1, x0, x1 = box; a = s.h[y0:y1, x0:x1]; k = h > a; a[k] = h[k]; g = s.gold[y0:y1, x0:x1]; g[k] = gold
    def line(s, P, w=.27, high=.34, gold=1., taper=(1., 1.), base=0., both=True, flat=False, ease=.32):
        """a rounded cord; w half its width in cm, thinner towards the ends"""
        P = np.asarray(P, float) if flat else sheet(P); PX = s.px; L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.linspace(0, L[-1], max(int(L[-1] * PX * .8), 8)); C = np.stack([np.interp(q, L, P[:, i]) for i in (0, 1)], 1); C = gaussian_filter1d(C, ease * PX * .8, axis=0, mode='nearest') if ease else C; k = q / L[-1]; r = w * np.minimum(1, np.minimum(taper[0] + (1 - taper[0]) * np.clip(k / .3, 0, 1), taper[1] + (1 - taper[1]) * np.clip((1 - k) / .3, 0, 1)))
        for m in ((1, -1) if both else (1,)):
            D = C * [m, 1]; lo, hi = D.min(0) - w - .1, D.max(0) + w + .1; x0, x1 = (np.clip(int((v - s.x0) * PX), 0, s.W) for v in (lo[0], hi[0])); y0, y1 = (np.clip(int((v - s.y0) * PX), 0, s.H) for v in (lo[1], hi[1])); g = np.stack([s.X[y0:y1, x0:x1], s.Y[y0:y1, x0:x1]], -1)
            if not g.size: continue
            d, i = cKDTree(D).query(g.reshape(-1, 2), distance_upper_bound=w * 1.2); rr = r[np.minimum(i, len(r) - 1)]; e = np.where(np.isfinite(d), d / rr, 9).reshape(g.shape[:2]); s.put((y0, y1, x0, x1), np.where(e < 1, base + high * (rr / w).reshape(g.shape[:2]) ** .7 * np.sqrt(np.clip(1 - e ** 2.6, 0, 1)), 0).astype('f4'), gold)
    def area(s, C): a = np.zeros((s.H, s.W), 'u1'); cv2.fillPoly(a, [np.round((np.asarray(C, float) - [s.x0, s.y0]) * s.px * 16).astype('i4')], 1, shift=4); return a
    def fill(s, P, high=.22, gold=1., soft=.35, pattern=None, rim=.0, base=0., both=True, flat=False):
        """a raised patch with rounded edges, if wished with a pattern on it and a raised rim"""
        C = np.asarray(P, float) if flat else sheet(P)
        for m in ((1, -1) if both else (1,)):
            a = s.area(C * [m, 1]); y0, y1, x0, x1 = (lambda i, j: (i.min(), i.max() + 1, j.min(), j.max() + 1))(*np.nonzero(a)); d = cv2.distanceTransform(np.pad(a[y0:y1, x0:x1], 1), cv2.DIST_L2, 5)[1:-1, 1:-1] / s.px; h = base + high * np.sqrt(np.clip(1 - (1 - np.clip(d / soft, 0, 1)) ** 2, 0, 1))
            if pattern is not None: h = h + pattern(s.X[y0:y1, x0:x1], s.Y[y0:y1, x0:x1]) * np.clip((d - rim * 1.6) / .2, 0, 1)
            if rim: h = h + .10 * np.clip(1 - np.abs(d - rim * .7) / (rim * .7), 0, 1) ** .5
            s.put((y0, y1, x0, x1), np.where(a[y0:y1, x0:x1] > 0, h, 0).astype('f4'), gold)
    def bead(s, c, r, high, gold=1., both=True, flat=False):
        c = c if flat else sheet([c])[0]
        for m in ((1, -1) if both else (1,)): d = np.hypot(s.X - c[0] * m, s.Y - c[1]) / r; k = d < 1; h = high * np.sqrt(np.clip(1 - d ** 2, 0, 1)); b = k & (h > s.h); s.h[b] = h[b]; s.gold[b] = gold
def cast(shape, px, seed=5, k=1.):
    """the uneven skin of cast bronze, cm"""
    r = np.random.default_rng(seed); H, W = shape; return k * sum(cv2.resize(r.normal(size=(int(H / px / c) + 3, int(W / px / c) + 3)).astype('f4'), (W, H), interpolation=cv2.INTER_CUBIC) * v for c, v in ((2.5, .016), (.92, .010), (.375, .006), (.146, .004)))


weave = lambda x, y: .10 * np.abs(np.sin((x + y) * 3.0) * np.sin((x - y) * 3.0)) ** .5 - .05
def scales(x, y):
    """small overlapping scales, like on the bat's wings"""
    p = .55; b = np.zeros_like(x) - 1
    for o in (0, 1): u = (x / p + .5 * o) % 1 - .5; v = (y / (p * .9) + .5 * o) % 1; b = np.maximum(b, np.where(np.hypot(u, v - .45) < .52, v, -1))
    return .09 * np.clip(b, 0, 1) - .03
RIM = [(432, 354.4), (416, 355.2), (400, 360), (390, 366), (382.5, 373.7), (375, 378.2), (363.7, 379.4), (355, 382.5), (346, 390), (336, 396), (325, 399.4), (318, 401.5)]
def lower(a):
    """the lower edge of the panel: way down (cm) at a = -1 .. 1 across it"""
    p = spline(RIM, 30); q = np.abs(p[:, 0] - MID) / rib(np.clip(p[:, 1], 209, 407)); s = way((p[:, 1] - TOP) * CM); i = np.argsort(q); return np.interp(np.abs(a), q[i], s[i]) + .55


def panel():
    r = Relief(); L, F, X, Y, H_, W_ = r.line, r.fill, r.X, r.Y, r.H, r.W; DARK = .32                                          # the clouds near the top are not gilded, only rubbed
    # three clouds at the top: there the panel leans away in the picture, so they are drawn flat (cm) in their true shape
    def cloud(balls, tails, eyes, at, k, both):
        """a cloud: round lobes that melt together, with a raised edge; tails that run out thin; a scroll in every lobe"""
        T_ = lambda p: np.asarray(p, float) * k + at
        for m in ((1, -1) if both else (1,)):
            d = np.maximum.reduce([b * k - np.hypot(X * m - at[0] - x * k, Y - at[1] - y * k) for x, y, b in balls]); h = .07 + .13 * np.sqrt(np.clip(1 - (1 - np.clip(d / .4, 0, 1)) ** 2, 0, 1)) + .15 * np.sqrt(np.clip(1 - ((d - .24) / .2) ** 2, 0, 1)); r.put((0, H_, 0, W_), np.where(d > 0, h, 0).astype('f4'), DARK)
        for t in tails: L(T_(spline(t)), .24, .32, DARK, taper=(1, .25), flat=True, both=True if not both else both)
        for c, q, a, t, g in eyes: L(T_(curl(c, q, a, t, g, .12, sq=.9)), .17, .24, DARK, base=.12, flat=True, both=both, ease=.12)
    cloud([(0, -2.2, 2.7), (-3.4, -.2, 2.5), (3.4, -.2, 2.5), (0, .9, 2.3)], [[(-3.6, 2.0), (-6.4, 2.3), (-8.4, 1.2), (-10.6, 1.6)]], [((0, -2.3), 1.9, 90, 1.7, 1), ((-3.5, -.2), 1.7, 60, 1.6, 1), ((3.5, -.2), 1.7, 120, 1.6, -1)], (0, 18.4), .60, False)
    cloud([(2.6, 0, 2.6), (-.6, -1.6, 2.5), (-3.2, .5, 2.0)], [[(3.4, 2.4), (0, 2.9), (-3.4, 2.5), (-6.2, 3.2), (-8.6, 2.4)], [(-4.4, 1.7), (-6.6, 1.3), (-8.0, .4)]], [((2.6, 0), 1.8, 170, 1.7, 1), ((-.6, -1.7), 1.7, 60, 1.6, -1), ((-3.2, .5), 1.2, 30, 1.4, 1)], (-5.0, 26.2), .80, True)
    # the flower stalk
    leaf = lambda c, a, l, w, h=.42: F((lambda k: np.stack([c[0] + l * np.cos(k) * np.cos(a) - w * np.sin(k) * np.sin(a) * (1 - .35 * np.cos(k)), c[1] + (l * np.cos(k) * np.sin(a) + w * np.sin(k) * np.cos(a) * (1 - .35 * np.cos(k))) * .85], 1))(np.linspace(0, 2 * np.pi, 40)), h, 1., .5)
    L([(432, 258), (432, 292)], .22, .3, both=False); F(spline([(432, 256.6), (429.6, 260.4), (432, 264.4), (434.4, 260.4)], 10, True), .45, 1., .5, both=False)
    for c, a, l, w in (((428.0, 265.4), 3.65, 3.2, 2.0), ((427.0, 270.6), 3.75, 4.4, 2.6), ((426.0, 276.0), 3.45, 5.2, 2.7), ((424.8, 281.8), 3.0, 4.9, 2.7), ((428.0, 287.0), 2.1, 4.9, 2.7)): leaf(c, a, l, w)
    F(spline([(432, 283), (429.8, 287), (432, 292), (434.2, 287)], 10, True), .5, 1., .5, both=False)
    # horns, wings, the woven belt between them
    L(np.r_[spline([(432, 293.4), (422.5, 290.4), (413.8, 283.8), (410.2, 278.4), (410.8, 274)]), curl((414.6, 276.4), 4.2, 215, 1.05, 1, .3)], .36, .42, taper=(1, .55)); F(spline([(395.2, 286), (398, 291), (401, 297.6), (407.4, 301.8), (417.4, 302), (420, 298), (414, 292.4), (408.6, 288), (402, 287)], 12, True), .17, 1., .4); L(spline([(395.2, 286), (398, 291), (401, 297.6), (407.4, 301.8), (417.4, 302.2)]), .22, .32, base=.06); L(spline([(395.2, 286), (402, 286.6), (408.8, 288.2), (414.4, 292.6)]), .22, .32, base=.06); L(curl((406.6, 292.6), 4.4, 200, 1.4, 1, .16), .20, .30, base=.10); L(spline([(411, 299.4), (404.6, 298), (401.4, 292)]), .13, .2, base=.10)
    F([(412, 293.8), (418, 294.6), (425, 293.8), (432.4, 294.4), (432.4, 308.8), (426, 307.4), (420, 303), (416, 298.6)], .26, 1., .5, weave); L(spline([(412, 293.6), (416, 299), (420.6, 303.8), (426, 307.8), (432.4, 309)]), .2, .42, base=.05)
    # the wide loop beside them with its curls
    BIG = [(421, 302.6), (408, 303.8), (397.5, 304.6), (390, 303.8), (383.9, 300.2), (379.8, 294.6), (379.6, 287.6), (383.8, 281.4), (390, 279), (395.6, 280.6), (397.6, 284)]; L(spline(BIG), .34, .42, taper=(.7, .5)); L(spline([(418, 304.8), (407, 306), (396, 306.6), (387, 305), (380, 300.8), (376.6, 295.6)]), .18, .3, taper=(.6, .5)); [L(curl(c, q, a, .95, s_, .25), .22, .32) for c, q, a, s_ in (((377.4, 292), 2.7, 60, 1), ((378.4, 299), 2.5, 40, 1), ((394.6, 283.6), 2.2, 250, 1))]
    F(spline([(386, 303.6), (390.5, 300.6), (394, 303.6), (390, 306.4)], 10, True), .3, 1., .4)
    L(np.r_[spline([(387.8, 279.6), (387.2, 274), (385, 269.4), (380, 266.2)]), curl((377, 271), 5.6, 300, 1.05, -1, .24)], .28, .36, taper=(.9, .5)); L(np.r_[spline([(391, 278), (393, 272.6), (397.4, 267.6), (402.6, 265.2)]), curl((405.6, 269), 4.9, 235, 1.35, 1, .16)], .28, .36, taper=(.9, .5)); L(np.r_[spline([(396.4, 268), (391, 264.6), (386, 264.6)]), curl((384.6, 261), 3.6, 90, .85, 1, .35)], .24, .32, taper=(.8, .5))
    # eyes
    F(spline([(395.4, 318.4), (399.6, 312.6), (406, 310), (410, 305.4), (416, 303.6), (422, 305.8), (423.8, 311), (420.6, 316), (413.6, 318), (406, 316.4), (400, 315.6)], 12, True), .16, 1., .4); L(spline([(395.4, 318.4), (399.6, 312.6), (406, 310), (410, 305.4), (416, 303.6), (422, 305.8), (423.8, 311), (420.6, 316), (413.6, 318), (406, 316.4), (400, 315.6), (395.4, 318.4)]), .24, .36, base=.05); L(curl((414.6, 310.2), 5.4, 150, 1.25, 1, .3, sq=.85), .22, .32, base=.08); r.bead((414.4, 310), .55, .62)
    # the drop with its pearl, the bat
    F([(421.2, 329.4), (417.6, 327), (410.4, 328.2), (405.4, 330.4), (402.6, 325.6), (398.4, 328), (395.6, 331), (397.4, 334), (398, 338), (397.6, 343), (400, 339.6), (402.8, 338.6), (404.6, 341), (405.6, 346), (407.6, 341.6), (411, 339), (415, 338.4), (418.4, 340), (419.4, 343), (418, 348), (422.4, 345.8), (426.6, 346), (429, 349), (432.4, 350.4), (432.4, 330)], .24, 1., .5, scales, .16); L([(395.8, 331), (398.4, 328), (402.6, 325.6), (405.4, 330.4), (410.4, 328.2), (417.6, 327), (421.2, 329.4)], .18, .42, base=.04)
    for k in (-1., 0., 1.): L(spline([(421, 333), (412, 333 + k * 3), (401, 334 + k * 4)]), .10, .16, base=.22, taper=(1, .3))
    F(spline([(430.2, 308.6), (429.6, 314), (427, 318), (423, 321.6), (421.4, 327.6), (423.4, 333.6), (428, 337), (432.4, 338), (432.4, 308.6)], 8), .30, 1., .45); L(spline([(430, 309), (429.4, 314), (427, 318), (423, 321.6), (421.4, 327.6), (423.4, 333.6), (428, 337), (432, 338)]), .26, .46, base=.05); r.bead((432, 327.4), 1.55, 1.25, 1., False)
    # scrolls to both sides of the bat
    L(np.r_[spline([(396, 333.4), (390, 337.6), (381, 337.6), (372.6, 335), (368.2, 330), (369.2, 323.8), (373.8, 318.8), (380, 316.6), (386, 317.4)])], .34, .42, taper=(.6, .8)); L(spline([(394, 330), (389, 333.6), (381, 333.8), (375, 331.6), (372.4, 327.6), (374, 323)]), .22, .32, taper=(.6, .4)); F(spline([(383, 316.4), (387.6, 313.4), (391.2, 311.8), (391.4, 315.4), (387.6, 318.8), (383, 318.8)], 10, True), .36, 1., .5); L(curl((391.6, 329), 4.2, 330, 1.2, -1, .2), .22, .34)
    L(np.r_[spline([(370, 325.2), (362.6, 325), (355.4, 322.4), (352.2, 318)]), curl((357.2, 317), 5.0, 170, 1.05, 1, .25)], .28, .36, taper=(.7, .5)); F(spline([(368.4, 312), (373, 308.6), (378, 307.8), (383.2, 308.6), (382.4, 311.6), (377, 314.2), (372, 314)], 10, True), .15, 1., .3); L(curl((376.6, 311), 4.9, 200, 1.5, 1, .14, sq=.6), .19, .28, base=.06)
    # clouds in the lower corners, with the long line that runs into the rib
    F(spline([(369, 357.6), (368.4, 351), (371, 345.6), (376, 343.4), (382, 345), (386, 348), (388.2, 345.6), (390.4, 349), (387.6, 353.8), (380, 356.4)], 12, True), .16, 1., .35); L(spline([(333, 367.4), (347.5, 366), (360, 368), (365, 363.8), (370.4, 357.8), (380, 356.2), (387.5, 353.8), (390.4, 348.8), (388, 345.4)]), .25, .36, taper=(1, .5)); L(curl((376.4, 349), 6.8, 60, 1.75, -1, .1, sq=.72), .22, .32, base=.06)
    L(np.r_[spline([(374, 353.6), (365.4, 353.2), (360.4, 348.8), (360, 342.8)]), curl((364.4, 341.8), 4.3, 190, .75, 1, .4)], .26, .36, taper=(.7, .5)); L(np.r_[spline([(361, 352.4), (356.4, 357), (349, 358)]), curl((348.4, 352.8), 5.0, 95, 1.2, 1, .18)], .28, .36, taper=(.7, .5)); r.bead((360.4, 359.6), .35, .3)
    # the rim along the edge, the ribs at both sides
    h = np.zeros((H_, W_), 'f4'); a = X / np.maximum(np.pi / 6 * radius(Y), .3); e = lower(a) - Y; b = np.clip(1 - np.abs(e - .75) / .8, 0, 1); rimh = .62 * np.sqrt(np.clip(1 - (1 - np.clip(b * 1.7, 0, 1)) ** 2, 0, 1)); d = (1 - np.abs(a)) * np.pi / 6 * radius(Y); w = 1.45 * np.clip(.45 + Y / 28, 0, 1); q = np.clip(1 - d / w, 0, 1); ribh = .85 * np.sqrt(np.clip(1 - (1 - np.clip(q * 3.2, 0, 1)) ** 2, 0, 1)) - .13 * np.exp(-((d - .40 * w) / .09) ** 2) + .10 * np.clip(1 - d / (.34 * w), 0, 1); edge = np.maximum(rimh, ribh * (q > 0)); k = edge > r.h; r.h[k] = edge[k]; r.gold[k] = 1; out = (np.abs(a) > 1.02) | (e < -.1)
    n = cast(r.h.shape, PX); return cv2.GaussianBlur(r.h, (0, 0), .9) + n, cv2.GaussianBlur(r.gold * (r.h > .03), (0, 0), .8), out


if __name__ == '__main__':
    h, g, out = panel(); gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125) * PX, cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125) * PX; n = np.dstack([-gx, -gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2)[..., None]; sh = np.clip(n @ np.array([-.5, -.62, .6]), 0, 1); c = np.where(g[..., None] > .5, [95, 150, 190], [80, 78, 66]) * (.25 + 1.0 * sh)[..., None]; c = c * (1 - .0 * g[..., None]); c[out] = 40; cv2.imwrite(sys.argv[1], np.clip(c, 0, 255).astype('u1')); print(h.shape, h.min(), h.max(), 'length', round(LONG, 1))
