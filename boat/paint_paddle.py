"""paint_paddle.py: the painted texture of the rowers' paddle -> boat/textures/paddle/paddle_*.png (one picture for the whole paddle, 34 pixels to a cm)
Oiled wood with its grain, darker and polished where the hands hold it, grey and raised where it is always wet; the blade in the red of the drum and hull (red blades: Tianjin painting) with the hull's gold flower scroll between two lines, worn to bare wood at edge, tip and ridge.
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_paddle.py [paddle]          (about 15 s)"""
import sys
import cv2, numpy as np
from pathlib import Path
from surface import hx, mix, noise, read, step
import surface
from paddle_form import Tool, TAU
H = Path(__file__).resolve().parent; name = sys.argv[1] if len(sys.argv) > 1 else 'paddle'; T = Tool(name); O = H / f'textures/{name}'; O.mkdir(parents=True, exist_ok=True)
W, Hh = T.size; px = T.px; u, v = np.meshgrid((np.arange(W, dtype=np.float32) + .5) / px, (np.arange(Hh, dtype=np.float32) + .5) / px - .75); w = T.where; c_ = lambda a: max(2, int(a * px))
N = lambda across, along, seed, octaves=4: noise(Hh, W, (c_(across), c_(along)), seed, octaves)


def scroll(x, z, top, band):
    """the painted flower scroll of drum and hull, laid across the blade: x across, z along from top"""
    P = cv2.imread(str(H.parent / 'clothes/fabric/painted/scroll_paint_4k.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255; a = P[..., 3]; L = cv2.cvtColor(P[..., :3], cv2.COLOR_BGR2GRAY); loc = cv2.GaussianBlur(L * a, (0, 0), 16) / np.maximum(cv2.GaussianBlur(a, (0, 0), 16), .05)
    ink = cv2.dilate(step(.02, .06, loc - L) * step(.5, .9, cv2.GaussianBlur(a, (0, 0), 3)), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))); g = (step(.35, .65, a) * (1 - .92 * ink)).astype(np.float32); k = g.shape[0] / band; g = cv2.GaussianBlur(g, (0, 0), max(.4 * k / px, .3))
    return cv2.remap(g, ((x * k + g.shape[1] * .5) % g.shape[1]).astype(np.float32), ((z - top) * k).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


# which part a pixel belongs to, its place across (l) and along (z)
z = v.copy(); part = np.zeros((Hh, W), np.uint8); l = np.zeros((Hh, W), np.float32)
for i, side in ((1, 'front'), (2, 'back')): k = (np.abs(u - w[side][0]) < 10.05) & (v + w[side][1] > T.sh - 6); part[k] = i; l[k] = (u - w[side][0])[k]; z[k] = v[k] + w[side][1]
for n in range(T.cols): a = w['shaft'][0] + n * T.next; k = (u > a - .6) & (u < (a + T.around + .6 if T.cols > 1 else 1e9)) & (v + n * T.long < T.sh + 6); part[k] = 3; l[k] = (u - a)[k]; z[k] = v[k] + n * T.long
if T.bar: k = (np.abs(u - w['bar'][0]) < 7.2) & (v > w['bar'][1] - 6.6) & (v < w['bar'][1] + 5.6); part[k] = 4
x0, y0, dx, dy = w['cord']; k = (u > x0 - .4) & (u < x0 + dx + .4) & (v > y0 - .4) & (v < y0 + dy + .4); part[k] = 5
blade, shaft, bar, cord = (part == 1) | (part == 2), part == 3, part == 4, part == 5


def joined(F):
    """the shaft's picture meets itself all round"""
    n = int(2.2 * px); t = np.linspace(0, 1, n, dtype=np.float32)[None]; F = F.copy(); q = int(T.long * px); y = int(3.6 * px); e = np.clip(np.arange(y, dtype=np.float32) / px - .78, 0, 2.7)[:, None] / 2.7; at = [(int((w['shaft'][0] + k * T.next) * px), int((w['shaft'][0] + k * T.next + T.around) * px)) for k in range(T.cols)]
    for (a0, b0), (a, b) in zip(at, at[1:]): r = slice(a0 - n, b0 + 9), slice(a - n, a - n + b0 + 9 - a0 + n); F[:y, r[1]] = F[q:q + y, r[0]] * (1 - e) + F[:y, r[1]] * e          # and its columns follow on
    for a, b in at: F[:, b - n:b] = F[:, b - n:b] * (1 - t) + F[:, a - n:a] * t; m = W - b if T.cols == 1 else 18; F[:, b:b + m] = F[:, a:a + m]
    return F
def turned(F):
    """on the bar of the grip the grain runs along the bar"""
    if not T.bar: return F
    F = F.copy(); ys, xs = np.where(bar); y1, x1, y2, x2 = ys.min(), xs.min(), ys.max() + 1, xs.max() + 1; F[y1:y2, x1:x2] = np.rot90(F)[200:200 + y2 - y1, 100:100 + x2 - x1]; return F
G = lambda *a, **k: joined(turned(N(*a, **k)))
tex = read('fine_grained_wood', 'Diffuse', W, Hh, (W / px / 26., Hh / px / 40.)).mean(-1); tex = joined(turned(((tex - cv2.GaussianBlur(tex, (0, 0), 60)) / tex.std()).astype(np.float32)))
fibre, streak, broad, cloud, fine, spots = G(.10, 7., 1), G(.45, 26., 2), G(3.0, 40., 3), G(5., 7., 4), G(.35, .5, 5), G(.9, 1.4, 6)
ring = np.abs(((broad * 7 + .10 * streak + .06 * fibre) % 1) - .5) * 2; ring = step(.72, 1., ring)                                     # the year rings, cut open lengthwise
hold = sum(step(a - 4, a + 2, z) * step(b + 4, b - 2, z) for a, b in T.hands) * shaft; hold = np.where(bar, 1., np.clip(hold, 0, 1)); wet = np.where(blade | shaft, step(T.sh - 12, T.sh + 14, z + 5 * (cloud - .5)), 0)
light, dark = hx('#a87644')[None, None], hx('#5c3519')[None, None]
wood = mix(light, dark, np.clip(.36 + .75 * (streak - .5) + .55 * (fibre - .5) + .34 * ring - .10 * tex, 0, 1)); wood = wood * (1 + .30 * (cloud - .5))[..., None]
wood = mix(wood, wood * hx('#a07a56')[None, None] * 1.6, .62 * hold * (.65 + .7 * cloud)); grey = wood.mean(-1, keepdims=True) * np.array([1.10, 1.0, .88]); wood = mix(wood, grey * .80, .60 * wet * (1 - .55 * step(T.paint - 1, T.paint + 1, z) * blade))          # under the paint it stays warmer
rough = .46 + .16 * (fibre - .5) - .17 * hold + .10 * wet; height = .012 * (fibre - .5) + .016 * wet * (streak - .5) - .010 * ring * (.4 + wet) + .004 * tex; ao = np.ones((Hh, W), np.float32); metal = np.zeros((Hh, W), np.float32)
crack = step(.80, .90, G(.10, 9., 21, octaves=2)) * step(.60, .75, G(2., 14., 22)) * (1 - hold); wood = wood * (1 - .55 * crack)[..., None]; height = height - .03 * crack
# dirt in the corners of the two bindings and at the grip
for a, b, *_ in T.cords: d = np.minimum(np.abs(z - a), np.abs(z - b)); near = (step(1.4, 0, d) * (.55 + .6 * cloud)) * (blade | shaft); wood = wood * (1 - .50 * near)[..., None]; ao = ao * (1 - .35 * step(.6, 0, d) * (blade | shaft))

# the paint
X = T.width(np.clip(z, T.start, T.tip)); e = np.where(blade, X - np.abs(l), 9.); tipd = T.tip - z; brush = .22 * (G(.7, 9., 31) - .5) + .10 * (fibre - .5); below = z - T.paint + brush
paint = step(-.05, .05, below) * blade
rubbed = 1.30 * np.exp(-np.clip(e, 0, None) / .28) + 1.10 * np.exp(-np.clip(tipd, 0, None) / 1.7) + .52 * np.exp(-np.clip(e, 0, None) / 1.5) * step(T.paint + 2, T.tip, z) + .42 * np.exp(-(l / .55) ** 2) * step(T.paint + 28, T.paint + 2, z)          # where it knocks against boat, stones and the other paddles
grit = .50 * spots + .30 * fine + .20 * fibre; bare = step(.86, 1.00, rubbed + grit * .95 - .02); chips = step(.735, .755, .55 * G(.55, .9, 41) + .45 * G(.16, .28, 42) + .10 * step(6, 0, np.minimum(e, tipd)))
R = np.random.default_rng(8); scr = np.zeros((Hh, W), np.uint8)
for side in ('front', 'back'):
    for _ in range(170):
        x, y = w[side][0] + R.normal(0, 4.4), T.paint - w[side][1] + (T.tip - T.paint) * R.random() ** .7; t = np.pi / 2 + R.normal(0, .35); n = R.gamma(2, 1.5); cv2.line(scr, (int(x * px), int((y + .75) * px)), (int((x + n * np.cos(t)) * px), int((y + .75 + n * np.sin(t)) * px)), int(R.integers(40, 200)), 1, cv2.LINE_AA)
scr = scr / 255.; left = np.clip(paint * (1 - bare) * (1 - chips), 0, 1); left = left * (1 - .85 * step(.45, .8, scr))
red = mix(hx('#7d130d')[None, None], hx('#a8241a')[None, None], np.clip(.5 + .9 * (cloud - .5) + .35 * (streak - .5), 0, 1)); red = red * (1 - .16 * np.clip(ring + .3 * (fibre - .5), 0, 1) - .10 * scr)[..., None]
thin = step(.55, .95, rubbed + grit * .55) * (1 - bare); red = mix(red, wood * .7 + hx('#6a1b10')[None, None] * .5, .45 * thin)
top = T.paint + 3.0; band = 6.4; line = lambda c, h: step(h + .035, h - .035, np.abs(z - c + .25 * brush)); frame = np.maximum.reduce([line(T.paint + 1.55, .16), line(T.paint + 2.10, .06), line(top + band + .55, .06), line(top + band + 1.10, .16)]); g = scroll(l * np.where(part == 2, -1, 1) + 1.2, z, top, band)
gold = np.clip(np.maximum(frame, g) * paint, 0, 1); gold = gold * step(.30, .55, e) * (1 - step(.50, .62, .6 * spots + .4 * fine + .20 * rubbed))
ochre = mix(hx('#a8741f')[None, None], hx('#d8a545')[None, None], np.clip(.5 + 1.2 * (cloud - .5) + .5 * (fine - .5), 0, 1))
coat = mix(red, ochre, gold); rim = np.clip(cv2.GaussianBlur(left.astype(np.float32), (0, 0), 2.2) * 2, 0, 1) - left; rim = np.clip(rim, 0, 1) * paint          # the dark ground under the lacquer shows round every bare place
colour = mix(mix(wood, hx('#2b1610')[None, None], .55 * rim), coat, left); rough = rough * (1 - left) + left * (.30 + .14 * (cloud - .5) + .22 * thin + .12 * scr); rough = rough * (1 - .0 * gold); metal = metal + .55 * gold * left
height = height * (1 - .65 * left) + .022 * left + .010 * gold * left - .012 * scr * left

# the binding: twisted hemp, dark with water; along the cord is u, round it v
cu, cv_ = (u - x0) / dx, (v - y0) / dy; tw = np.abs(((cu * dx / .42 + cv_ * 1.) % 1) - .5) * 2; hair = noise(Hh, W, (c_(.5), c_(.06)), 51); hemp = mix(hx('#3d2a18')[None, None], hx('#9c7a4c')[None, None], np.clip(.25 + .55 * (1 - tw ** 2) + .5 * (hair - .5) + .3 * (cloud - .5), 0, 1)); colour = np.where(cord[..., None], hemp, colour); rough = np.where(cord, .78, rough); height = np.where(cord, .035 * (1 - tw ** 2) + .012 * hair, height); ao = np.where(cord, .62 + .38 * (1 - tw ** 3), ao)
surface.save(O, name, np.clip(colour, 0, 1), np.clip(rough, .12, .95), metal, ao, height.astype(np.float32), (px, px)); k = blade & (e > 0) & (z > T.paint) & (z < T.tip); print('paint left on the blade: %.0f %%, gold %.0f %%' % (100 * left[k].mean(), 100 * (gold * left)[k].mean()))
