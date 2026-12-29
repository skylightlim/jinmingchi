"""facade.py: a photo of a building becomes a front for the game's city -> city/out/<name>_wall.png (the wall as it looks unlit), <name>_light.png (only what shines: windows, signs), <name>.json (metres)
The owner's photos lie in city/photos and stay on this computer and the 5060.
  python city/facade.py grid photo.jpg                                                 a copy with a net of numbers, to read the corners from: city/out/grid_<photo>.jpg
  python city/facade.py cut photo.jpg name  x,y x,y x,y x,y  wide high                 corners of the front in the photo (top left, top right, bottom right, bottom left), its size in metres
Python: ~/.local/opt/hunyuan3d/env/bin/python"""
import json, sys
from pathlib import Path
import cv2, numpy as np
H = Path(__file__).resolve().parent; OUT = H / 'out'; OUT.mkdir(exist_ok=True)
lin = lambda v: np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4).astype('f4')
srgb = lambda v: np.where(v <= .0031308, v * 12.92, 1.055 * np.clip(v, 1e-9, None) ** (1 / 2.4) - .055).astype('f4')
def read(p):
    im = cv2.imread(str(p if Path(p).exists() else H / 'photos' / p)); assert im is not None, f'cannot read {p}'; return im          # turned upright by its EXIF
def grid(p):
    im = read(p); h, w = im.shape[:2]; s = 1600 / max(h, w); o = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); step = 250 if max(h, w) > 2500 else 100
    for v in range(0, max(h, w), step):
        c = (80, 255, 255); q = int(v * s); cv2.line(o, (q, 0), (q, o.shape[0]), c, 1); cv2.line(o, (0, q), (o.shape[1], q), c, 1); cv2.putText(o, str(v), (q + 2, 12), 0, .42, c, 1); cv2.putText(o, str(v), (2, q + 12), 0, .42, c, 1)
    f = OUT / f'grid_{Path(p).stem}.jpg'; cv2.imwrite(str(f), o); print(f, f'{w} x {h}')
def split(im):
    """wall and light, in linear light. A window shines when it stands out from the wall round it; what the wall itself shows of the city's glow is evened out"""
    a = lin(im[..., ::-1].astype('f4') / 255); y = a @ np.array([.2126, .7152, .0722], 'f4'); k = max(3, int(min(y.shape) * .16)) | 1; small = cv2.resize(y, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); q = max(3, k // 4) | 1
    low = cv2.GaussianBlur(cv2.erode(cv2.medianBlur((np.clip(small, 0, 1) * 255).astype('u1'), min(q, 99)).astype('f4') / 255, np.ones((3, 3))), (0, 0), q / 2); low = cv2.resize(low, y.shape[::-1], interpolation=cv2.INTER_CUBIC); floor = np.maximum(low, np.percentile(y, 20)); m = np.clip((y / (floor + 1e-3) - 2.) / 2.5, 0, 1) * np.clip((y - .02) / .05, 0, 1); m = cv2.GaussianBlur(m, (0, 0), .8)
    light = a * m[..., None]; hole = (cv2.dilate(m, np.ones((5, 5))) > .15).astype('u1'); wall8 = (srgb(np.clip(a, 0, 1)) * 255).astype('u1'); s = .5; wall = cv2.inpaint(cv2.resize(wall8, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.resize(hole, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST), 4, cv2.INPAINT_TELEA); wall = cv2.resize(wall, y.shape[::-1], interpolation=cv2.INTER_CUBIC); wall = np.where(hole[..., None] > 0, wall, wall8).astype('f4') / 255
    even = lin(wall); t = cv2.GaussianBlur(even @ np.array([.2126, .7152, .0722], 'f4'), (0, 0), k); return even / (t[..., None] + 1e-3) * np.median(t), light, m
def cut(p, name, *v):
    pts = np.array([[float(c) for c in q.split(',')] for q in v[:4]], 'f4'); wide, high = float(v[4]), float(v[5]); im = read(p); k = min(24., 2048 / max(wide, high)); w, h = int(wide * k), int(high * k); have = max(np.hypot(*(pts[1] - pts[0])) / w, np.hypot(*(pts[3] - pts[0])) / h)
    big = cv2.warpPerspective(im, cv2.getPerspectiveTransform(pts, np.array([[0, 0], [2 * w, 0], [2 * w, 2 * h], [0, 2 * h]], 'f4')), (2 * w, 2 * h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); im = cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA); wall, light, m = split(im); png = lambda a: (srgb(np.clip(a, 0, 1))[..., ::-1] * 255 + .5).astype('u1')
    cv2.imwrite(str(OUT / f'{name}_wall.png'), png(wall)); cv2.imwrite(str(OUT / f'{name}_light.png'), png(light)); json.dump(dict(photo=Path(p).name, wide=wide, high=high, pixels_to_a_metre=round(k, 2), lit=round(float((m > .4).mean()), 3)), open(OUT / f'{name}.json', 'w')); cv2.imwrite(str(OUT / f'{name}_sheet.jpg'), np.hstack([im, png(wall), png(light)])); print(name, f'{w} x {h}, {k:.1f} pixels to a metre, the photo has {have:.1f} for each of them, {100 * (m > .4).mean():.0f} % lit')
if __name__ == '__main__': dict(grid=grid, cut=cut)[sys.argv[1]](*sys.argv[2:])
