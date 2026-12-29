"""paint_drum.py: the painted textures of the drum, made here from CC0 surfaces and our own flower scroll -> boat/textures/drum/*.png
Body: vermilion lacquer over 18 staves, a gold flower scroll (gold painting on lacquer, a Song craft) between borders of lotus petals, worn where hands and ropes touch it.
Skin: ox hide with a darker back line, stretched pores, polish where the sticks land (spec: x 333, z -7 and 7).
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_drum.py          (about 20 s)"""
import json
from pathlib import Path
import cv2, numpy as np
H = Path(__file__).resolve().parent; T = H / 'textures'; O = T / 'drum'; O.mkdir(parents=True, exist_ok=True)
D = json.loads((H / 'spec.json').read_text())['drum']; R = np.random.default_rng(7)
from surface import cv2, hx, lin, mix, noise, normal, read, srgb, step
import surface
save = lambda *a: surface.save(O, *a)


def lines(h, w, n, seed, length, lean, wide=(1, 2)):
    """scratches 0..1; length in pixels (gamma), lean: spread of the angle from the horizontal"""
    r = np.random.default_rng(seed); q = np.zeros((h, w), np.uint8)
    for _ in range(n): c = r.random(2) * [w, h]; t = r.normal(0, lean); l = r.gamma(2, length); cv2.line(q, tuple(int(v) for v in c), tuple(int(v) for v in c + l * np.array([np.cos(t), np.sin(t)])), int(r.integers(50, 220)), int(r.integers(wide[0], wide[1] + 1)), cv2.LINE_AA)
    return q / 255.


def body():
    W, Hh = 4096, 1024; n = D['staves']; tall = D['skin_top_y'] - D['skin_thickness'] - D['body_bottom_y']; arc = tall * 1.03; circ = 2 * np.pi * 30.5; px = (W / circ, Hh / arc)
    x, y = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Hh) + .5) / Hh); down = y * arc                     # y 0 at the top rim, down in cm along the side
    grain = read('fine_grained_wood', 'Diffuse', W, Hh, (6, 1.4)).mean(-1); grain = (grain - grain.mean()) / grain.std()
    s = x * n; k = np.floor(s).astype(int); f = s - k; wob = (noise(Hh, W, (300, 90), 3) - .5) * .02; edge = np.minimum(f + wob, 1 - f - wob) * circ / n; tone = R.normal(0, 1, n)[k % n]; gap = .06 + .05 * R.random(n)[k % n]
    joint = 1 - step(gap * .5, gap + .16, edge); big, mid, fine = noise(Hh, W, (700, 500), 11), noise(Hh, W, (120, 90), 12), noise(Hh, W, (18, 14), 13)
    red = mix(hx('#7d120e')[None, None], hx('#a32018')[None, None], .5 + .9 * (big - .5) + .10 * tone + .05 * grain); red = red * (1 - .10 * np.clip(grain, 0, 3))[..., None]
    # gold: the scroll of the coat as one tone of gold, its ink lines left open so that the red shows; one turn of the drum holds two repeats
    P = cv2.imread(str(H.parent / 'clothes/fabric/painted/scroll_paint_4k.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255; band = 17.0; bh = int(band * px[1]); a = cv2.resize(P[..., 3], (W // 2, bh), interpolation=cv2.INTER_AREA); L = cv2.resize(cv2.cvtColor(P[..., :3], cv2.COLOR_BGR2GRAY), (W // 2, bh), interpolation=cv2.INTER_AREA)
    loc = cv2.GaussianBlur(L * a, (0, 0), 9) / np.maximum(cv2.GaussianBlur(a, (0, 0), 9), .05); ink = step(.035, .11, loc - L); core = step(.35, .65, a) * (1 - .92 * ink); core = np.tile(core, (1, 2)); shade = np.tile(np.clip(L / np.maximum(loc, .05), .6, 1.4), (1, 2)); gold = np.zeros((Hh, W), np.float32); y0 = int((arc / 2 - band / 2 + .2) * px[1]); gold[y0:y0 + bh] = core; tint = np.ones((Hh, W), np.float32); tint[y0:y0 + bh] = shade
    # borders: two fine lines, then a row of lotus petals towards the rim; mirrored below
    def border(d):                                                                              # d: cm from the rim
        g = np.maximum(step(.07, .03, np.abs(d - 9.95)) + step(.13, .08, np.abs(d - 10.45)), step(.09, .05, np.abs(d - 6.95))); t = (9.65 - d) / 2.45; ok = (t > 0) & (t < 1); half = lambda q: .5 * np.clip(1 - np.clip(t, 0, 1) ** q, 0, 1) ** .95 * (1 - .10 * np.exp(-((t - .86) / .10) ** 2))      # two rows of petals, tips towards the rim
        u = (x * 52) % 1 - .5; w = half(2.4); front = ok & (np.abs(u) < w - .015); line = front & ~((np.abs(u) < w - .075) & (t < .92)); heart = (np.abs(u) < w - .15) & (t > .06) & (t < .80); rib = np.abs(u) < .022
        ub = (x * 52 + .5) % 1 - .5; back = ok & (np.abs(ub) < half(3.0) - .01) & ~front; bline = back & ~((np.abs(ub) < half(3.0) - .075) & (t < .94)); return np.maximum(g, (line | (heart & ~rib) | bline).astype(np.float32))
    gold = np.maximum(gold, cv2.GaussianBlur(np.maximum(border(down), border(arc - down)).astype(np.float32), (0, 0), .8))
    # four-petal ground under each ring plate (persimmon calyx, a Song pattern)
    for q in range(4):
        dx = ((x - (q + .5) / 4 + .5) % 1 - .5) * circ; dy = down - arc / 2; r = np.hypot(dx, dy); phi = np.arctan2(dy, dx); lobe = 6.4 * (.70 + .30 * np.abs(np.cos(2 * phi)) ** .7); gold = np.where(r < lobe + .55, 0, gold); gold = np.maximum(gold, step(.16, .10, np.abs(r - lobe + .15)))
    # wear: the lacquer goes first at the edges of the staves, under the nails, round the rings and on the belly; under it lies a dark ground, under that the wood
    belly = np.exp(-((down - arc / 2) / 9) ** 2); rimd = np.minimum(down, arc - down); near = np.min([np.hypot(((x - (q + .5) / 4 + .5) % 1 - .5) * circ, down - arc / 2 - 4) for q in range(4)], 0); hands = np.exp(-(near / 7.5) ** 2); peel = .46 * noise(Hh, W, (60, 34), 71) + .30 * noise(Hh, W, (150, 90), 72) + .24 * noise(Hh, W, (14, 9), 73, 2)
    need = .695 - .085 * np.exp(-(edge / 1.1) ** 2) - .055 * hands - .055 * np.exp(-((rimd - 6.2) / 1.6) ** 2) - .02 * belly - .03 * np.clip(tone, -1, 1) * .5; chip = step(need, need + .010, peel); rim_ = step(need - .014, need, peel) * (1 - chip); deep = step(need + .030, need + .042, peel + .02 * (fine - .5))
    scr = np.clip(lines(Hh, W, 1500, 74, 9, .9) * step(.35, .65, mid) + .45 * lines(Hh, W, 90, 75, 30, .25), 0, 1) * (.35 + .65 * fine); rubbed = step(.50, .80, .5 * mid + .5 * fine + .22 * hands + .10 * belly)
    craze = noise(Hh, W, (64, 170), 76, 3); craze = np.maximum(step(.010, .0, np.abs(craze - .5)), .8 * step(.012, .0, np.abs(noise(Hh, W, (120, 46), 77, 3) - .5))) * step(.30, .62, big + .25 * joint)      # hair cracks of old lacquer, along and across
    leaf = gold * (1 - .80 * step(.56, .74, .6 * fine + .4 * mid + .16 * joint + .12 * hands)) * (1 - .75 * scr) * (1 - chip) * (1 - .8 * craze); sq = np.abs(((x * circ / 5.5) % 1) - .5) > .492; leaf = leaf * np.where(sq, .85, 1)
    wood = mix(hx('#a56a38')[None, None], hx('#6b3c1e')[None, None], np.clip(.5 + .28 * grain + .5 * (mid - .5), 0, 1)); col = mix(red * (1 + .16 * (rubbed - .4))[..., None], np.broadcast_to(hx('#5b1a10')[None, None], red.shape), .35 * rubbed); col = mix(col, np.broadcast_to(hx('#c08a63')[None, None], col.shape), .30 * scr); col = col * (1 - .62 * joint)[..., None] * (1 - .55 * craze)[..., None]
    g = mix(hx('#96641c')[None, None], hx('#e2b04a')[None, None], np.clip(.45 + .9 * (big - .5) + .45 * (tint - 1) + .5 * (fine - .5), 0, 1)); col = mix(col, g, np.clip(leaf, 0, 1)); col = mix(col, np.broadcast_to(hx('#2a0f0a')[None, None], col.shape), np.maximum(chip, .5 * rim_)); col = mix(col, wood, deep); col = col * (1 - .5 * joint * chip)[..., None]
    runs = step(.52, .80, noise(Hh, W, (16, 700), 78, 2)) * step(26, 4, down) * step(3, 7, down); dirt = np.clip(step(9.5, 5.0, rimd) * .55 * (.5 + mid) + .30 * runs + .25 * step(.55, .8, mid) * step(18, 8, arc - down), 0, .8); col = mix(col, col * .30 + hx('#1d140c')[None, None] * .35, dirt)
    rough = .16 + .12 * (mid - .3) + .20 * rubbed + .22 * scr + .25 * joint + .12 * leaf + .34 * dirt + .30 * chip + .12 * deep + .2 * craze; metal = leaf * .92 * (1 - .5 * dirt)
    hgt = -.11 * joint - .030 * chip - .018 * deep - .010 * scr + .010 * np.clip(leaf, 0, 1) + (.008 + .016 * deep) * grain + .014 * (fine - .5) - .012 * craze + .010 * rim_
    save('body', col, rough, metal, 1 - .5 * joint - .4 * dirt, hgt.astype(np.float32), px)


def skin():
    N = 2048; reach = 34.6; px = (N / (2 * reach),) * 2; y, x = np.mgrid[0:N, 0:N].astype(np.float32); x = (x + .5) / N * 2 * reach - reach; y = -((y + .5) / N * 2 * reach - reach); r = np.hypot(x, y)      # cm on the hide laid flat; +x towards the bow, +y to port
    lea = read('leather_white', 'Diffuse', N, N, (2.6, 2.6)).mean(-1); lea = (lea - cv2.GaussianBlur(lea, (0, 0), 40)) / .06; bump = read('leather_white', 'Displacement', N, N, (2.6, 2.6)); bump = bump if bump.ndim == 2 else bump.mean(-1); bump = bump - cv2.GaussianBlur(bump, (0, 0), 30); a, b, c, d = noise(N, N, (800, 800), 31, wrap=False), noise(N, N, (190, 150), 32, wrap=False), noise(N, N, (30, 26), 33, wrap=False), noise(N, N, (9, 7), 34, 2, wrap=False)
    base = mix(hx('#cdb283')[None, None], hx('#ead9b6')[None, None], np.clip(.5 + 1.3 * (a - .5) + .7 * (b - .5), 0, 1)); back = np.exp(-((y + 4 + 5 * (a - .5)) / 5.5) ** 2) * .5; base = mix(base, np.broadcast_to(hx('#a27c48')[None, None], base.shape), back * (.5 + b)); base = base * (1 + .05 * np.clip(lea, -2.5, 2.5) + .10 * (c - .5))[..., None]
    v = np.zeros((N, N), np.uint8)                                                              # faint veins that branch towards the edge
    def vein(p, t, w, l):
        for _ in range(int(l)):
            q = p + 9 * np.array([np.cos(t), np.sin(t)]); cv2.line(v, tuple(int(k) for k in p), tuple(int(k) for k in q), int(60 + 40 * w), max(1, int(round(w))), cv2.LINE_AA); p = q; t += R.normal(0, .16)
            if w > 1 and R.random() < .07: vein(p, t + R.choice([-1, 1]) * R.uniform(.4, .8), w * .6, l * .5)
    for _ in range(6): t = R.uniform(0, 2 * np.pi); vein(np.array([N / 2, N / 2]) + R.uniform(250, 480) * np.array([np.cos(t), np.sin(t)]), t + R.normal(0, .4), R.uniform(1.6, 3), 70)
    v = cv2.GaussianBlur(v.astype(np.float32) / 255, (0, 0), 3.4); base = mix(base, np.broadcast_to(hx('#8d6038')[None, None], base.shape), np.clip(v * .26, 0, 1))
    cx = D['sticks']['lands_at_x'] - D['centre_x']; hit = sum(np.exp(-(((x - cx) / 5.2) ** 2 + ((y - z) / 4.6) ** 2)) for z in D['sticks']['lands_at_z']); dots = np.zeros((N, N), np.float32)
    for _ in range(700): z = R.choice(D['sticks']['lands_at_z']); p = np.array([cx, z]) + R.normal(0, 2.7, 2); q = (p * [1, -1] + reach) / (2 * reach) * N; cv2.circle(dots, tuple(int(k) for k in q), int(R.uniform(8, 26)), float(R.uniform(.2, 1)), -1, cv2.LINE_AA); dots = dots * .995
    dots = cv2.GaussianBlur(dots, (0, 0), 4); use = np.clip(.75 * hit * (.6 + .6 * b) + .25 * dots, 0, 1); base = mix(base, np.broadcast_to(hx('#8a5f35')[None, None], base.shape), .70 * use)
    wet = noise(N, N, (460, 460), 81, 4, wrap=False) + .10 * (c - .5); water = np.clip(step(.555, .575, wet) * (.35 + .65 * step(.66, .575, wet)), 0, 1) * step(.30, .60, noise(N, N, (300, 300), 88, wrap=False)); base = mix(base, np.broadcast_to(hx('#93683c')[None, None], base.shape), .34 * water)      # dried water marks, darker towards their edge
    scuff = np.clip(lines(N, N, 520, 82, 26, 1.6) * step(24, 10, r) + lines(N, N, 260, 83, 14, 1.6, (1, 3)) * np.clip(hit, 0, 1), 0, 1); base = mix(base, np.broadcast_to(hx('#f0e2c4')[None, None], base.shape), .30 * scuff * (1 - use)); base = mix(base, np.broadcast_to(hx('#5e3d20')[None, None], base.shape), .45 * scuff * use + .40 * step(.70, .82, c * .6 + d * .4) * (.3 + .7 * b))
    lap = step(26.6, 29.0, r); grime = lap * (.45 + .5 * b); base = mix(base, np.broadcast_to(hx('#6d4a2b')[None, None], base.shape), np.clip(.62 * grime + .36 * step(18, 27, r) * c, 0, 1)); th = np.arctan2(y, x); pull = np.sin(th * 55 + 1.2 * (b - .5)) * step(25.5, 29, r) * .03; pores = step(.62, .80, d) * .008
    rough = .56 + .10 * (b - .5) + .05 * np.clip(lea, -2, 2) - .20 * use + .12 * grime; hgt = .035 * bump * 2 - pores + pull + .016 * v - .016 * dots - .020 * scuff
    save('skin', base, rough, np.zeros_like(r), 1 - .25 * grime, hgt.astype(np.float32), px)


def metals():
    N = 1024; a, b, c = noise(N, N, (300, 300), 41), noise(N, N, (60, 60), 42), noise(N, N, (12, 12), 43, 2); ru = step(.50, .68, .6 * a + .4 * b); px = (N / 12.,) * 2
    col = mix(np.broadcast_to(hx('#2b2725')[None, None], (N, N, 3)), np.broadcast_to(hx('#6e3b1e')[None, None], (N, N, 3)), ru * (.5 + .6 * c)); save('iron', col, .42 + .4 * ru + .15 * (b - .5), 1 - .75 * ru, np.ones((N, N)), (.02 * b + .012 * c * ru).astype(np.float32), px)
    ta = step(.40, .70, .5 * a + .5 * b); gr = step(.62, .78, .5 * noise(N, N, (90, 90), 85) + .5 * noise(N, N, (22, 22), 86)); sc = lines(N, N, 500, 87, 40, 1.6); full = lambda h: np.broadcast_to(hx(h)[None, None], (N, N, 3)); col = mix(full('#c08f3c'), full('#4e3218'), ta * .9); col = mix(col, full('#e2bd6a'), .4 * sc); col = mix(col, full('#4f7a62'), .75 * gr); save('brass', col, np.clip(.26 + .32 * ta + .10 * (c - .5) + .35 * gr + .1 * sc, 0, 1), 1 - .35 * ta * .8 - .6 * gr, np.ones((N, N)), (.016 * b + .005 * c - .006 * sc + .010 * gr).astype(np.float32), px)


def stick():
    W, Hh = 1024, 2048; px = (W / 8.2, Hh / 42.); x, y = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Hh) + .5) / Hh * 42)      # u round the shaft, v along it in cm, grip at the top
    a, b = noise(Hh, W, (150, 900), 61), noise(Hh, W, (26, 700), 62, 3); w = x + .10 * (a - .5); ring = .5 + .5 * np.sin(2 * np.pi * (7 * w + 1.8 * a)); fibre = noise(Hh, W, (5, 260), 63, 2); t = np.clip(.55 * ring ** 2 + .45 * b, 0, 1); col = mix(hx('#b98a58')[None, None], hx('#7d5230')[None, None], t); col = col * (1 - .22 * np.clip(fibre - .45, 0, 1) * 2)[..., None]
    hand = step(17, 6, y) * (.55 + .6 * noise(Hh, W, (120, 160), 64)); col = mix(col, np.broadcast_to(hx('#4b2c18')[None, None], col.shape), np.clip(.55 * hand, 0, 1)); save('stick', col, .52 - .20 * hand + .10 * (fibre - .5), 0 * x, 1 - 0 * x, (.010 * fibre - .008 * ring).astype(np.float32), px)
    N = 1024; u, v = np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N); n = 150; warp, weft = np.sin(np.pi * n * u) ** 2, np.sin(np.pi * n * v) ** 2; over = ((np.floor(n * u) + np.floor(n * v)) % 2).astype(np.float32); weave = np.where(over > 0, warp, weft); slub = noise(N, N, (240, 5), 65, 2) * .5 + noise(N, N, (5, 240), 66, 2) * .5; m = noise(N, N, (200, 200), 67)
    pleat = (.5 + .5 * np.cos(2 * np.pi * 14 * (u + .02 * (m - .5)))) ** 3 * step(.72, 1.0, np.abs(2 * v - 1)); use = step(.60, .95, v) * (.4 + .8 * m); col = mix(hx('#8f1a14')[None, None], hx('#b52a1e')[None, None], np.clip(.3 + .5 * slub + .4 * (m - .5), 0, 1)) * (.62 + .38 * weave - .35 * pleat)[..., None]; col = mix(col, np.broadcast_to(hx('#5a2a1c')[None, None], col.shape), .5 * np.clip(use, 0, 1)); save('wrap', col, .72 - .12 * use, 0 * u, 1 - .4 * pleat, (.022 * weave + .02 * slub - .10 * pleat).astype(np.float32), (N / 16.3, N / 8.2))


if __name__ == '__main__': body(); skin(); metals(); stick()
