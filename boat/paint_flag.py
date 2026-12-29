"""paint_flag.py: the team flag's silk and embroidery -> boat/textures/flag/flag_<team>_colour.png, _orm.png, _normal.png (4096 x 4096: upper half the front, lower half the back; along = 105 cm, down = 70 cm)
The dragon is the owner's (references/clothes/rower_embroidery.jpg, cut out by clothes/embroidery.py); the character is stitched on each side for itself, so it reads right from both. Font: Ma Shan Zheng (OFL, boat/fonts).
Run: ~/.local/opt/hunyuan3d/env/bin/python boat/paint_flag.py [red green gold]      (20 s each)"""
import sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H)); CL = H.parent / 'clothes'; T = H / 'textures/flag'
from flag_form import LONG, HIGH, TOOTH, LO, HI, END, inside
exec(compile((CL / 'embroidery.py').read_text().split('\ndef make(')[0].split('CUT = ')[0], 'embroidery.py', 'exec')); exec(compile('\n'.join(l for l in (CL / 'embroidery.py').read_text().split('\ndef make(')[0].split('\n') if not l.startswith(('CUT', '#', 'H =', '"""', 'Writes'))), 'embroidery.py', 'exec'))
H = Path(__file__).resolve().parent; K = 32; W_, H_ = int(LONG * K), int(HIGH * K)                    # painted at 32 pixels to a cm
hexc = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (5, 3, 1)], 'f4')                           # BGR, as shown
TEAM = dict(red=('赤', '#c23a22', '#d9a23c', '#8c1f14', '#f6e6c4'), green=('青', '#17837a', '#d9a23c', '#0b4a45', '#f6e6c4'), gold=('金', '#cf9a2c', '#b8321f', '#6e1a10', '#8c1f14'))          # character, field, tongues, their lines, stitches of the character
S, Q = np.meshgrid((np.arange(W_, dtype='f4') + .5) / K, (np.arange(H_, dtype='f4') + .5) / K); rng = np.random.default_rng(11)
def cloudy(cm, seed, oct=3):
    r = np.random.default_rng(seed); a = np.zeros((H_, W_), 'f4')
    for o in range(oct): n = max(cm / 2 ** o, .05); a += cv2.resize(r.random((int(HIGH / n) + 3, int(LONG / n) + 3)).astype('f4'), (W_, H_), interpolation=cv2.INTER_CUBIC) / 2 ** o
    return (a - a.min()) / (a.max() - a.min())
def stitches(vx, vy, length, seed, pitch=.055):
    n = cv2.resize(np.random.default_rng(seed).normal(size=(int(HIGH / pitch), int(LONG / pitch))).astype('f4'), (W_, H_), interpolation=cv2.INTER_CUBIC); t = comb(n, vx.astype('f4'), vy.astype('f4'), int(length * K)); return np.clip(t / (t.std() * 2.2), -1, 1)
def tile(path, cm):
    im = cv2.imread(str(path)); k = int(cm * K); im = cv2.resize(im, (k, k), interpolation=cv2.INTER_AREA if k < im.shape[0] else cv2.INTER_CUBIC); return np.tile(im, (H_ // k + 1, W_ // k + 1, 1))[:H_, :W_].astype('f4') / 255


def cut():
    """distances (cm): to the outer edge, to the line where the tongues begin"""
    big = inside(S, Q); pad = np.pad(big, ((0, 0), (K, 0)), mode='edge').astype('u1'); pad = np.pad(pad, ((K, K), (0, K))); rim = cv2.distanceTransform(pad, cv2.DIST_L2, 5)[K:-K, K:-K] / K; field = np.minimum(np.minimum(Q - LO, HI - Q), END - S) - .2; return big, rim, field
def paint(team):
    word, FIELD, TONG, LINE, STITCH = TEAM[team]; FIELD, TONG, LINE, STITCH = map(hexc, (FIELD, TONG, LINE, STITCH)); GOLD = hexc('#d2a044'); big, rim, field = cut()
    dam = tile(CL / 'fabric/robe_damask/robe_damask_diff_2k.png', 26.).mean(2); dam = np.clip((dam - dam.mean()) / (dam.std() * 2.5), -1, 1); weave = tile(CL / 'fabric/silk_lustrous_ling/crepe_satin_diff_2k.jpg', 14.).mean(2); weave = np.clip((weave - weave.mean()) / (weave.std() * 3), -1, 1)
    tone, spots = cloudy(22, 1), cloudy(5, 2); col = FIELD * (1 + .17 * dam + .07 * weave + .14 * (tone - .5))[..., None]; hgt = .006 * dam + .004 * weave; rough = .47 - .07 * dam + .05 * spots; metal = np.zeros_like(S)
    def lay(mask, c, h=None, r=None, m=0.):
        nonlocal col, hgt, rough, metal; a = np.clip(mask, 0, 1); col = col * (1 - a[..., None]) + c * a[..., None]
        if h is not None: hgt = hgt * (1 - a) + h * a
        if r is not None: rough = rough * (1 - a) + r * a
        metal = metal * (1 - a) + m * a
    soft = lambda d, w=.04: np.clip(d / w + .5, 0, 1)
    # tongues of another silk, sewn on; two rows of stitched flame lines follow each of them
    lay(soft(-field), TONG * (1 + .07 * weave + .20 * (cloudy(9, 3) - .5))[..., None], .012 + .003 * weave, .50 + .06 * spots); g = np.gradient(cv2.GaussianBlur(rim, (0, 0), 6)); along = stitches(-g[0] / (np.hypot(*g) + 1e-6), g[1] / (np.hypot(*g) + 1e-6), .25, 4)
    for at, w in ((1.15, .17), (1.95, .11)):
        d = np.abs(rim - at) - w; m = soft(-d) * soft(-field - .5); lay(m, LINE * (1 + .16 * along)[..., None], .012 + .035 * np.sqrt(np.clip(-d / w, 0, 1)) + .004 * along, .45)
    hem = soft(.38 - rim) * soft(-field); lay(hem, TONG * .74 * (1 + .1 * along)[..., None], .030 + .010 * np.cos(np.clip(rim / .38, 0, 1) * np.pi) + .004 * along, .55)
    # the seam: a gold cord laid down on it, a thin one inside
    X = np.where(END - S < np.minimum(Q - LO, HI - Q), Q, S)
    for at, w, k in ((0., .30, .55), (.95, .11, .24)):
        d = np.abs(field - at) - w; tw = np.sin(6.283 * (X / k + (field - at) / w * .32)); m = soft(-d) ; lay(m, GOLD * (1 + .20 * tw)[..., None], .02 + .28 * w * np.sqrt(np.clip(-d / w, 0, 1)) + .012 * tw, .40, .55)
    # the dragon
    D = 46.5; cx, cy = 69., (LO + HI) / 2; im = cv2.imread(str(CL / 'fabric/embroidery/shoulder_diff.png'), cv2.IMREAD_UNCHANGED).astype('f4') / 255; hh = cv2.imread(str(CL / 'fabric/embroidery/shoulder_height.png'), cv2.IMREAD_UNCHANGED).astype('f4'); hh = (hh if hh.ndim == 2 else hh[..., 0]); hh /= hh.max(); k = int(D * K); x0, y0 = int(cx * K - k / 2), int(cy * K - k / 2)
    big_ = lambda a: cv2.resize(a, (k, k), interpolation=cv2.INTER_AREA if k < a.shape[0] else cv2.INTER_CUBIC); pic = np.zeros((H_, W_, 4), 'f4'); pic[y0:y0 + k, x0:x0 + k] = big_(im); hd = np.zeros_like(S); hd[y0:y0 + k, x0:x0 + k] = big_(hh); c = pic[..., :3] * (np.array([.92, 1., 1.06], 'f4') if team != 'gold' else np.array([.55, .55, .85], 'f4')); lay(pic[..., 3], c, .02 + .11 * hd, .44, .42)
    # the character: padded satin stitch across the strokes, a gold cord round it
    px = int(35 * K); f = ImageFont.truetype(str(H / 'fonts/MaShanZheng-Regular.ttf'), px); a = Image.new('L', (W_, H_)); d = ImageDraw.Draw(a); bx = d.textbbox((0, 0), word, font=f); s = 35 * K / max(bx[2] - bx[0], bx[3] - bx[1]); f = ImageFont.truetype(str(H / 'fonts/MaShanZheng-Regular.ttf'), int(px * s)); bx = d.textbbox((0, 0), word, font=f); wx = 25.
    d.text((wx * K - (bx[0] + bx[2]) / 2, cy * K - (bx[1] + bx[3]) / 2), word, font=f, fill=255); a = (np.asarray(a) > 127).astype('u1'); plain = (col, hgt, rough, metal); out = {}
    for side in ('front', 'back'):
        col, hgt, rough, metal = (q.copy() for q in plain); A = a
        if side == 'back': u = int(2 * wx * K); A = np.zeros_like(a); A[:, :u] = a[:, :u][:, ::-1]
        inn, outn = (cv2.distanceTransform(q, cv2.DIST_L2, 5) / K for q in (A, 1 - A)); sd = inn - outn; gy, gx = np.gradient(cv2.GaussianBlur(sd, (0, 0), 14)); n = np.hypot(gx, gy) + 1e-6; th = stitches(gx / n, gy / n, .5, 6)
        lay(soft(sd + .42), LINE * .8, .0, .6); fill = soft(sd + .05); lay(fill, STITCH * (1 + .11 * th - .10 * (spots - .5))[..., None], .03 + .13 * np.clip(inn / 1.1, 0, 1) ** .6 + .009 * th, .40 - .05 * th)
        e = np.abs(sd + .16) - .19; ang = np.arctan2(gy, gx); tw = np.sin(6.283 * ((S * -np.sin(ang) + Q * np.cos(ang)) / .5)); lay(soft(-e), GOLD * (1 + .16 * tw)[..., None], .04 + .07 * np.sqrt(np.clip(-e / .19, 0, 1)) + .008 * tw, .38, .55)
        # the strip that goes round the pole, with two rows of stitches
        band = soft(4.6 - S); lay(band, LINE * (.78 + .10 * weave + .12 * tone)[..., None], .03 + .004 * weave, .62)
        for at in (4.1, 3.5): st = np.clip(1.4 - np.hypot((S - at) / .07, (((Q / .62) % 1) - .5) / .30), 0, 1); lay(st, GOLD * .9, .045, .5, .2)
        # what a season on the water leaves: sun-faded towards the fly, damp tide lines below, frayed rims
        fade = np.clip((S - 30) / 75, 0, 1) * .16 + .10 * np.clip(tone - .55, 0, 1); grey = col.mean(2, keepdims=True); col = col * (1 - fade[..., None]) + (grey * .45 + col * .55 + .05) * fade[..., None]
        tide = np.exp(-((Q - (HIGH - 9 - 7 * cloudy(30, 8))) / .8) ** 2) * np.clip(cloudy(6, 9) * 2.6 - 1.2, 0, 1) * .16 + np.clip((Q - HIGH + 9) / 9, 0, 1) * .16 * spots; col *= (1 - tide)[..., None] * np.array([.94, .97, 1.], 'f4'); fr = np.clip(1 - rim / .16, 0, 1) * (cloudy(.35, 10) > .45) * big; col = col * (1 - .35 * fr[..., None]) + .22 * fr[..., None]; rough = rough + .12 * tide + .2 * fr
        hh2 = cv2.GaussianBlur(hgt, (0, 0), .8); gx, gy = cv2.Sobel(hh2, cv2.CV_32F, 1, 0, scale=.125) * K, cv2.Sobel(hh2, cv2.CV_32F, 0, 1, scale=.125) * K; N = np.dstack([np.ones_like(gx), gy, -gx]); N /= np.linalg.norm(N, axis=2)[..., None]; ao = np.clip(1 - 5 * np.clip(cv2.GaussianBlur(hgt, (0, 0), 9) - hgt, 0, .1), .4, 1)
        out[side] = (np.clip(col, 0, 1), np.dstack([metal, np.clip(rough, .2, .95), ao]), N * .5 + .5)
    for i, n in enumerate(('colour', 'orm', 'normal')): cv2.imwrite(str(T / f'flag_{team}_{n}.png'), (np.vstack([cv2.resize(out[q][i].astype('f4'), (4096, 2048), interpolation=cv2.INTER_AREA) for q in ('front', 'back')]) * 255 + .5).clip(0, 255).astype('u1'))
    print(team, 'painted')


T.mkdir(parents=True, exist_ok=True)
if __name__ == '__main__': [paint(t) for t in (sys.argv[1:] or TEAM)]
