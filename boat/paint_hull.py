"""paint_hull.py: the painted outside of the hull -> boat/textures/hull/outside_*.png, 8192 x 2048: upper half starboard, lower half port; u = x from stern to bow, v = keel to gunwale
Red lacquer on planks, a white and green band at the water (Tianjin painting), a gold flower scroll under the rail, scales that run from the dragon's neck into the bow planks (Met painting 1966), puttied nails, butt joints, wear and water marks.
outside_mask: R where the team colour goes, G how much of the paint has come off (lacquer_mask of paint_wood.py says in which order).
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_hull.py          (about 20 s); with --gold the bow scales are gilded, to go with the golden dragon -> outside_gold_*.png"""
from pathlib import Path
from surface import cv2, hx, mix, noise, normal, read, srgb, step
import sys
import numpy as np
from hullform import section, PLANKS, S
H = Path(__file__).resolve().parent; O = H / 'textures/hull'; O.mkdir(parents=True, exist_ok=True); W, Hh = 8192, 1024; WATER = S['about']['still_water_y']; GOLD = '--gold' in sys.argv; NAME = 'outside_gold' if GOLD else 'outside'


def scales(a, b, size):
    """fish scales on a plane (cm), round edges towards -a, each lying over the one behind it: distance from its edge 0 .. 1, a number per scale, distance from its middle line"""
    best, who, ridge = np.zeros(a.shape, np.float32), np.zeros(a.shape, np.float32), np.ones(a.shape, np.float32); step_, R = size * .56, size * .80; r0 = np.floor(a / step_).astype(int)
    for k in range(-1, 3):                                                                        # from the tail to the head; the later one lies on top
        r = r0 + k; off = (r % 2) * .5; c = np.round(b / size - off); dx, dy = (a - r * step_) / R, (b - (c + off) * size) / (size * .56); d = np.where(dx < 0, np.hypot(dx, dy), np.abs(dy)); inn = d < 1; best = np.where(inn, 1 - d, best); ridge = np.where(inn, np.abs(dy) + np.clip(-dx - .62, 0, 1) * 9, ridge); who = np.where(inn, np.abs(np.sin(r * 12.9898 + c * 78.233) * 43758.5453) % 1, who)
    return best, who, ridge


def side(sd):
    R = np.random.default_rng(20 + sd); x1 = (np.arange(W) + .5) / W * 1200 - 600; s1 = 1 - (np.arange(Hh) + .5) / Hh; xs = np.linspace(-600, 600, 301); zz, yy, gg = section(xs, s1); at = lambda t: cv2.resize(t.T.astype(np.float32), (W, Hh), interpolation=cv2.INTER_LINEAR)
    y = at(yy); g = np.interp(x1, xs, gg)[None].astype(np.float32); s = s1[:, None].astype(np.float32); x = np.broadcast_to(x1[None].astype(np.float32), y.shape); run = s * g; top = y[:1]; below = (1 - s) * g                      # below: cm down the plank face from the gunwale
    k = np.clip(np.searchsorted(PLANKS, s1, 'right') - 1, 0, 6); lo, hi = PLANKS[k][:, None] * g, PLANKS[k + 1][:, None] * g; tone = R.normal(0, 1, (7, 4)); big, mid, fine = noise(Hh, W, (900, 260), 50 + sd), noise(Hh, W, (150, 70), 52 + sd), noise(Hh, W, (22, 14), 54 + sd)
    seam = np.minimum(np.where(k[:, None] > 0, run - lo, 99), np.where(k[:, None] < 6, hi - run, 99)); wob = (noise(Hh, W, (260, 90), 56 + sd) - .5) * .35
    butt = np.full(y.shape, 99., np.float32); piece = np.zeros(y.shape, int)
    for q in range(7):                                                                            # planks are 4 to 5 m long; the joints of neighbours never meet
        cuts = -600 + np.r_[150 + 173 * ((q * 3) % 7) % 420, 0, 0]; cuts = cuts[0] + np.arange(3) * 430 + R.normal(0, 12, 3); m = k == q; butt[m] = np.abs(x[m][..., None] - cuts).min(-1); piece[m] = np.searchsorted(cuts, x1)[None]
    joint = np.maximum(1 - step(.10, .42, np.abs(seam + wob * .3)), (1 - step(.08, .30, butt)) * (s < 1)); t = tone[np.broadcast_to(k[:, None], y.shape), np.clip(piece, 0, 3)]
    grain = read('fine_grained_wood', 'Diffuse', Hh, W, (6, 11)).mean(-1).T; grain = (grain - grain.mean()) / grain.std()
    col = mix(hx('#6f130e')[None, None], hx('#8f1d15')[None, None], np.clip(.5 + .9 * (big - .5) + .14 * t + .10 * grain, 0, 1)); metal = np.zeros(y.shape, np.float32); rough = .24 + .10 * (mid - .4) + .03 * t; hgt = .014 * grain + .02 * (mid - .5) + .11 * (noise(Hh, W, (520, 34), 64 + sd, 3) - .5)      # long shallow hollows of the plane
    leaf_no = np.floor(x / 9.3 + .5 * (np.floor(below / 9.3) % 2)) * 7 + np.floor(below / 9.3) * 13; leaf_tone = np.abs(np.sin(leaf_no * 12.9898) * 43758.5453) % 1; lap = np.maximum(step(.22, .08, np.abs(((x / 9.3 + .5 * (np.floor(below / 9.3) % 2) + .06 * (mid - .5)) % 1) - .5) * -9.3 + 4.65), step(.22, .08, np.abs(((below / 9.3 + .06 * (fine - .5)) % 1) - .5) * -9.3 + 4.65))
    # below the water a pale lime and oil bottom, then green, then white; the hand-painted edges waver
    ed = y + 1.1 * (noise(Hh, W, (420, 1400), 58 + sd, 2) - .5) * 2; bot = step(WATER - 3.4, WATER - 3.9, ed); green = step(WATER - 3.9, WATER - 3.4, ed) * step(WATER + 3.3, WATER + 3.0, ed); white = step(WATER + 3.0, WATER + 3.3, ed) * step(WATER + 5.0, WATER + 4.7, ed)
    col = mix(col, mix(hx('#7c6c52')[None, None], hx('#a39474')[None, None], np.clip(big + .5 * (mid - .5), 0, 1)), bot); col = mix(col, mix(hx('#1d5e4b')[None, None], hx('#2f7d63')[None, None], np.clip(mid + .1 * t, 0, 1)), green); col = mix(col, np.broadcast_to(hx('#d9d0b8')[None, None], col.shape), white); rough = rough + .35 * bot + .14 * green + .16 * white
    # gold scroll below the rail, between two lines; it stops where the scales begin
    P = cv2.imread(str(H.parent / 'clothes/fabric/painted/scroll_paint_4k.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255; a = P[..., 3]; L = cv2.cvtColor(P[..., :3], cv2.COLOR_BGR2GRAY); loc = cv2.GaussianBlur(L * a, (0, 0), 16) / np.maximum(cv2.GaussianBlur(a, (0, 0), 16), .05); ink = cv2.dilate(step(.02, .06, loc - L) * step(.5, .9, cv2.GaussianBlur(a, (0, 0), 3)), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))); core = (step(.35, .65, a) * (1 - .92 * ink)).astype(np.float32); band = 11.0; d0 = 3.6
    thin = int(np.argmin(cv2.blur(np.r_['0', core.sum(0), core.sum(0)[:80]].reshape(1, -1).astype(np.float32), (41, 1))[0, :core.shape[1]])); mu = np.broadcast_to(((x1 + 546.4) / (832.8 / 15) * core.shape[1] + thin) % core.shape[1], y.shape).astype(np.float32); mv = ((below - d0) / band * core.shape[0]).astype(np.float32); gold = cv2.remap(cv2.GaussianBlur(core, (0, 0), 3), mu, mv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); front = 300 + 22 * np.abs(((below / 15) % 1) - .5) * 2 + 10 * np.sin(below * .35); fore = step(front, front + 1.2, x); gold = gold * step(286.6, 286.2, x) * step(-546.6, -546.2, x)
    inb = (below > d0 - 1.1) & (below < d0 + band + .7); line = np.maximum(step(.28, .16, np.abs(below - d0 + 1.0)), step(.28, .16, np.abs(below - d0 - band - .6))) * (x > -548) * (x < 288); line = np.maximum(line, np.maximum(step(.28, .16, np.abs(x - 288)), step(.28, .16, np.abs(x + 548))) * inb);   # the scroll sits in a closed gold frame
    gold = np.maximum(gold, line); team = step(d0 - 1.6, d0 - 1.9, below) * (1 - fore)
    # scales on the bow, above the green band
    sc, who, ridge = scales(x, below, 8.5); up = fore * step(WATER + 5.0, WATER + 5.3, ed); body = mix(hx('#12493d')[None, None], hx('#2f8a72')[None, None], np.clip(.25 + .75 * np.clip(sc, 0, 1) + .35 * (who - .5), 0, 1)); blue = step(.84, .86, who); body = mix(body, mix(hx('#143657')[None, None], hx('#2a5f92')[None, None], np.clip(sc, 0, 1)), blue); col = mix(col, body, up); rim = step(.13, .09, sc) * up; rib = up * step(.05, .03, ridge) * .6; full = up * step(.05, .10, sc)
    if GOLD: col = mix(col, np.broadcast_to(hx('#2c1008')[None, None], col.shape), up); rim, rib = full, 0 * rib
    flame = np.maximum(step(1.1, .8, np.abs(x - front - .4)), 0) * step(WATER + 5.0, WATER + 5.3, ed) * (x > 250); gold = np.maximum.reduce([gold, rim, rib, flame]); hgt = hgt + up * (.10 * np.clip(sc, 0, 1) ** .5 - .05)
    # nails: along both edges of every plank at the frames, sunk and puttied
    nail = S['planking']; near = np.stack([run - lo, hi - run]); dn = np.abs(near - nail['nail_from_seam']).min(0); dx = (x + 600 + 8 * (k[:, None] % 2)) % nail['nail_spacing'] - nail['nail_spacing'] / 2; r = np.hypot(dn, dx); head = step(.72, .55, r) * (s < 1); halo = step(2.4, .6, r)
    streak = noise(Hh, W, (7, 340), 60 + sd, 2); rust = head * .5 + .35 * halo * step(.45, .8, mid); col = mix(col, col * .72 + hx('#8a5a34')[None, None] * .10, np.clip(rust, 0, 1)); hgt = hgt - .035 * head
    # wear: down to the brown under-lacquer on edges, at the water, and where hands and paddles rub under the rail
    rub = step(8, 1, below) * step(-400, -340, x) * step(330, 270, x); foam = np.exp(-((y - WATER - 1) / 5) ** 2); wear = step(.64, .86, .45 * mid + .55 * fine + .14 * joint + .12 * foam + .10 * rub); scr = np.zeros((Hh, W), np.uint8)
    for _ in range(700): c = R.random(2) * [W, Hh]; l = R.gamma(2, 45); th = R.normal(0, .10); cv2.line(scr, tuple(int(v) for v in c), tuple(int(v) for v in c + l * np.array([np.cos(th), np.sin(th)])), int(R.integers(40, 150)), 1, cv2.LINE_AA)
    scr = scr / 255. * (1 - bot); leaf = np.clip(gold, 0, 1) * (1 - .55 * step(.60, .80, .6 * fine + .4 * mid + .10 * foam)) * (1 - .6 * scr); g2 = mix(hx('#a8741f')[None, None], hx('#deab48')[None, None], np.clip(.5 + .8 * (big - .5) + .5 * (fine - .5) + .55 * (leaf_tone - .5) - .5 * lap, 0, 1)); g2 = mix(g2, mix(hx('#b8701a')[None, None], hx('#f2b040')[None, None], np.clip(.5 + .8 * (big - .5) + .5 * (fine - .5), 0, 1)), GOLD * full) * (1 - GOLD * full * (.30 - .55 * np.clip(sc, 0, .55) - .22 * (who - .5)))[..., None]; col = mix(col, np.broadcast_to(hx('#4a1f12')[None, None], col.shape), np.clip((.16 * wear + .3 * scr) * (1 - .5 * bot), 0, 1)); col = mix(col, g2, leaf)
    col = col * (1 - .60 * joint)[..., None]; putty = joint * step(.40, .62, fine) * (1 - bot) * .35; col = mix(col, np.broadcast_to(hx('#a08f72')[None, None], col.shape), putty); runs = step(.58, .85, streak) * step(30, 0, below) * .16 + .18 * step(WATER + 9, WATER - 1, y) * (.5 + mid) + bot * .12 * mid; col = col * (1 - np.clip(runs, 0, .6))[..., None]; slime = bot * step(.52, .75, .6 * mid + .4 * fine); col = mix(col, np.broadcast_to(hx('#3f4a2a')[None, None], col.shape), .5 * slime)
    wet = step(WATER + 15 * (.4 + .6 * noise(Hh, W, (200, 1500), 62 + sd, 3)), WATER, y); rough = np.where(leaf > .3, .30, rough) + .28 * wear + .2 * joint; rough = rough * (1 - .55 * wet) + .06 * wet; col = col * (1 - .22 * wet)[..., None]; hgt = hgt - .06 * joint - .012 * wear - .008 * scr + .085 * cv2.GaussianBlur(np.clip(gold, 0, 1).astype(np.float32), (0, 0), 1.3);      # raised gesso under the gold
    seams = step(1.4, .1, np.abs(seam)) * .13 + step(1.2, .1, butt) * .12; worn = .004 + seams * step(.35, .7, mid) + .045 * step(.58, .80, .5 * mid + .5 * fine) + foam * .10 * step(.35, .75, fine) + rub * .09 * step(.40, .75, mid) + .15 * halo * step(.5, .8, mid) + .04 * bot; worn = worn * (1 - .45 * np.clip(gold, 0, 1)); print('side', sd, 'done', flush=True)
    return col.astype(np.float32), np.stack([leaf * .95, rough, 1 - .45 * joint], -1).astype(np.float32), hgt.astype(np.float32), np.stack([np.zeros_like(worn), np.clip(worn, 0, 1), np.broadcast_to(np.clip(team, 0, 1), worn.shape)], -1).astype(np.float32)


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor as Pool
    cv2.setNumThreads(4)
    with Pool(2) as p: A = list(p.map(side, (0, 1)))
    cv2.imwrite(str(O / f'{NAME}_colour.png'), np.concatenate([np.round(srgb(a[0]) * 255).astype(np.uint8)[..., ::-1] for a in A])); cv2.imwrite(str(O / f'{NAME}_orm.png'), np.concatenate([np.round(np.clip(a[1], 0, 1) * 255).astype(np.uint8) for a in A])); cv2.imwrite(str(O / f'{NAME}_normal.png'), np.concatenate([normal(a[2], (W / 1200, Hh / 85.)) for a in A])); cv2.imwrite(str(O / f'{NAME}_mask.png'), np.concatenate([np.round(a[3] * 255).astype(np.uint8) for a in A])); print('hull painted')
