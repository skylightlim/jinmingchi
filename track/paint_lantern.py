"""paint_lantern.py: the cloth of the standard red lantern -> track/textures/silk_{colour,orm,normal,glow}.png, 4096 x 2048 = once round (201 cm) x from the upper to the lower gold band; gilt_{orm,normal}.png = hammered, slightly worn gold; thread_{colour,orm,normal}.png = the gold fringe
Plain red silk, no words and no painting (the owner, 29 Dec: "just plain lanterns, make it has texture"): uneven threads, creases that start at the 24 wires, gathers where the cloth is drawn together under the gold bands, a seam with stitches along every wire. At night the lantern only glows, so all of this must be in "glow" too (R how much light comes through, G not used, B wires).
Run: ~/.local/opt/hunyuan3d/env/bin/python track/paint_lantern.py [silk gilt thread]"""
import sys; from pathlib import Path
import cv2, numpy as np
H = Path(__file__).resolve().parent; B = H.parent / 'boat'; sys.path[:0] = [str(H), str(B), str(H.parent / 'chime')]; from surface import hx, mix, srgb, step; from paint_chime import slopes; import lantern_form as F
W_, H_, RIBS = 4096, 2048, F.RIBS; PX, PY = W_ / (2 * np.pi * F.R), H_ / F.LONG; O = H / 'textures'
def grain(sx, sy, seed, w=W_, h=H_):
    """soft noise, spread 1, blobs sx by sy dots; joins up on all sides"""
    n = np.fft.rfft2(np.random.default_rng(seed).standard_normal((h, w)).astype('f4')); n *= np.exp(-2 * np.pi ** 2 * ((np.fft.rfftfreq(w)[None] * sx) ** 2 + (np.fft.fftfreq(h)[:, None] * sy) ** 2)); n = np.fft.irfft2(n, s=(h, w)); return (n / n.std()).astype('f4')
def bent(a, dx, dy): h, w = a.shape; y, x = np.mgrid[:h, :w].astype('f4'); return cv2.remap(a, (x + dx) % w, np.clip(y + dy, 0, h - 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
def save(n, v): cv2.imwrite(str(O / f'{n}.png'), np.clip(np.round(v), 0, 255).astype('u1')[..., ::-1])
def silk():
    y, x = np.meshgrid((np.arange(H_, dtype='f4') + .5) / H_, (np.arange(W_, dtype='f4') + .5) / W_, indexing='ij'); q = np.abs(((x * RIBS) % 1) - .5) * 2; wire = np.clip((q - .965) / .025, 0, 1); seam = np.clip((q - .885) / .02, 0, 1); end = np.minimum(y, 1 - y); gather = np.exp(-end / .085); slack = grain(130, 130, 1)
    crease = bent(grain(34, 6.5, 2), 0, slack * 16) * (.22 + .95 * q ** 3) * (1 - .8 * gather); pleat = bent(grain(8, 170, 3), grain(60, 90, 4) * 5, 0) * gather; loose = grain(70, 34, 5) * .5
    thick = np.clip(grain(100, 1.15, 6) - .9, 0, 2.2) + .6 * np.clip(grain(1.2, 80, 7) - 1.3, 0, 2); fine = .6 * grain(26, .8, 8) + .4 * grain(.8, 20, 9); weave = np.sin(x * W_ * 6.283 / 4.) * np.sin(y * H_ * 6.283 / 4.)
    stitch = np.exp(-((q - .905) / .012) ** 2) * (np.sin(y * H_ * 6.283 / 22.) > -.2)
    folds = .046 * crease + .050 * pleat + .030 * loose; hi = folds + .011 * thick + .0035 * fine + .02 * seam + .05 * wire - .010 * stitch
    dy = np.gradient(cv2.GaussianBlur(folds, (0, 0), 1.5), axis=0) * PY; dx = np.gradient(cv2.GaussianBlur(folds, (0, 0), 1.5), axis=1) * PX; lit = np.clip(1 - .75 * dy + .30 * dx, .45, 1.6)          # creases as a light from above shows them
    dirt = np.clip(grain(260, 200, 10) * .5 + grain(50, 60, 11) * .3 - .5, 0, 1); soot = np.clip(1 - y / .20, 0, 1) ** 1.8
    body = (1 - .16 * thick) * (1 + .055 * fine + .04 * weave) * (1 + .05 * slack); c = mix(hx('#b80f0a'), hx('#7a0705'), np.clip(.16 + .10 * slack + .25 * dirt, 0, 1)); c = mix(c, hx('#2a0705'), soot * .4); c = c * np.clip(body * (.65 + .35 * lit) * (1 - .22 * seam) * (1 - .35 * wire) * (1 + .5 * stitch), .2, 1.5)[..., None]
    glow = np.clip(.66 * body * lit ** .8 * (1 + .16 * crease * .5 + .14 * pleat * .5) * (1 - .30 * seam) * (1 - .55 * wire) * (1 + .35 * stitch) * (1 - .35 * soot) * (1 - .22 * dirt), .02, 1); rough = .46 - .05 * fine + .10 * thick + .2 * soot
    save('silk_colour', srgb(c) * 255); save('silk_orm', np.stack([1 - .35 * wire - .2 * seam * (1 - wire), rough, 0 * q], -1) * 255); save('silk_normal', slopes(hi.astype('f4'), PX)); save('silk_glow', np.stack([glow, 0 * q, wire], -1) * 255)
def gilt(n=1024):
    """hammer marks, scratches, dark in the hollows; the sheet covers 10 units = 32 cm"""
    y, x = np.mgrid[:n, :n].astype('f4'); r = np.random.default_rng(4); P = r.random((190, 2)) * n; d = np.full((n, n), 1e9, 'f4')
    for a, b in P: d = np.minimum(d, ((x - a + n / 2) % n - n / 2) ** 2 + ((y - b + n / 2) % n - n / 2) ** 2)
    d = cv2.GaussianBlur(np.sqrt(d) / 44, (0, 0), 5); dent = np.clip(d, 0, 1.3) ** 2; g = lambda *a: grain(*a, w=n, h=n); scratch = np.clip(g(60, .7, 12) - 2.2, 0, 1); worn = np.clip(g(70, 60, 13) * .5 + g(9, 9, 14) * .35, 0, 1); save('gilt_normal', slopes((.022 * dent - .002 * scratch).astype('f4'), n / 10)); save('gilt_orm', np.stack([np.clip(1 - .25 * np.clip(dent - .8, 0, 1) - .30 * worn, 0, 1), .27 + .14 * worn + .08 * scratch, 1 - .1 * worn], -1) * 255)
def thread():
    """the chime's red thread, dyed golden yellow"""
    s = H.parent / 'chime/textures'; t = cv2.imread(str(s / 'silk_colour.png')).astype('f4') / 255; g = t.max(-1) / np.percentile(t.max(-1), 90); cv2.imwrite(str(O / 'thread_colour.png'), np.clip(g[..., None] * np.array([28, 142, 226.]), 0, 255).astype('u1')); [(O / f'thread_{k}.png').write_bytes((s / f'silk_{k}.png').read_bytes()) for k in ('orm', 'normal')]
if __name__ == '__main__': O.mkdir(parents=True, exist_ok=True); [globals()[k]() for k in (sys.argv[1:] or ('silk', 'gilt', 'thread'))]
