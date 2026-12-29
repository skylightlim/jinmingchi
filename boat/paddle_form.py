"""paddle_form.py: the outline of the rowers' paddle and the steering oar, and where each part lies on its texture; shared by paint_paddle.py and paddle.py
Axes of a tool, cm: x across the blade, y through it, z from the handle end (the clip holds it there) to the tip. Sizes from boat/spec.json; the hands were posed on them, so length, shaft and grip must not change."""
import json
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
H = Path(__file__).resolve().parent; S = json.loads((H / 'spec.json').read_text()); P_, O_ = S['paddle'], S['steering_oar']; TAU = 2 * np.pi
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


class Tool:
    def __init__(s, name):
        s.name = name
        if name == 'paddle':
            s.tip = float(P_['length_grip_to_tip']); s.sh = s.tip - P_['blade']['length']; w = P_['blade']['half_width_from_shoulder_to_tip']; r0, r1 = P_['shaft']['diameter_top'] / 2, P_['shaft']['diameter_bottom'] / 2
            s.start = 0.; s.R = PchipInterpolator([-5, 0, 45, s.sh - 6, s.sh], [r0, r0, r0 + .08, r1, r1]); z = np.linspace(s.sh, s.tip, len(w)); s.W = PchipInterpolator(np.r_[s.sh - 9, s.sh - 4, z], np.r_[r1, r1, w])
            s.edge, s.mid = P_['blade']['edge_thickness'] / 2, P_['blade']['middle_thickness'] / 2; s.ridge = PchipInterpolator([s.sh - 9, s.sh, s.sh + 10, s.sh + 24, s.sh + 38, s.tip], [r1, r1, 1.45, 1.02, .72, .50]); s.rr = PchipInterpolator([s.sh - 9, s.sh, s.sh + 10, s.sh + 38, s.tip], [r1, 2.0, 1.75, 1.0, .8])
            s.cords = [(2.9, 6.7), (s.sh - 3.0, s.sh + 1.6)]; s.paint = s.sh + 6.0; s.bar = (P_['grip']['width'], P_['grip']['thickness'] / 2); s.size, s.px = (2048, 4096), 34.; s.hands = [(-8, 8), (52, 68)]
            s.where = dict(front=(10.4, 0., 1), back=(30.6, 0., 1), shaft=(41.6, 0.), bar=(8., 9.), cord=(17., 2., 12., 12.))          # cm on the texture: middle of a blade side; left edge of the shaft; middle of the bar; corner and size of the cord
        else:
            s.tip = O_['length']; s.sh = s.tip - O_['blade']['length']; r0, r1 = O_['shaft_radius_handle'], O_['shaft_radius_blade']; h = O_['blade']['width'] / 2
            s.start = 0.; s.R = PchipInterpolator([-5, 0, 1.2, 40, s.sh], [r0, r0, r0, r0, r1]); s.W = PchipInterpolator([s.sh - 14, s.sh - 8, s.sh, s.sh + 14, s.sh + 30, s.sh + 55, s.tip - 6, s.tip], [r1 - .03, r1, 3.3, 6.9, 8.6, h, h - .1, h - 1.2])
            t = O_['blade']['thickness'] / 2; s.edge, s.mid = .34, t; s.ridge = PchipInterpolator([s.sh - 14, s.sh, s.sh + 25, s.sh + 50, s.tip], [r1 - .03, r1, 2.0, t + .15, t * .8]); s.rr = PchipInterpolator([s.sh - 14, s.sh, s.sh + 25, s.sh + 50, s.tip], [r1 - .03, 2.9, 2.3, 1.7, 1.4])
            s.rest = 130.; s.cords = [(s.rest - 8.5, s.rest + 8.5, .26), (s.sh - 6., s.sh + 1.)]; s.paint = s.sh + 22.; s.bar = None; s.size, s.px = (4096, 4096), 34.; s.hands = [(0, 10), (36, 50)]
            s.where = dict(front=(10.5, 200., 1), back=(31., 200., 1), shaft=(43., 0.), cord=(17., 2., 12., 12.))          # rest: there the oar lies in its fork (measured in the clip: that point stays within .02 cm), wound with rope
        s.around = 1.02 * TAU * max(float(s.R(s.sh)), float(s.R(0)))          # width of the shaft on the texture
        s.cols, s.long, s.next = (1, 119., 0.) if name == 'paddle' else (2, 116., 18.)          # a long shaft lies on the texture in columns: so many, cm each, so far apart

    def half(s, z): return s.W(np.clip(z, s.sh - 9, s.tip)) if s.name == 'paddle' else np.where(z < s.sh - 14, s.R(np.minimum(z, s.sh)), s.W(np.clip(z, s.sh - 14, s.tip)))
    def width(s, z): return np.where(z < s.sh - 9, s.R(np.minimum(z, s.sh)), s.half(z)) * np.sqrt(1 - .72 * np.clip((z - s.tip + 2.6) / 2.6, 0, 1) ** 2.4)          # the corners of the tip are rounded off

    def thick(s, x, z):
        """half the thickness at x across and z along: a thin board with a rounded edge, and the shaft running out in it as a ridge"""
        X = np.maximum(s.width(z), 1e-6); u = np.clip(np.abs(x) / X, 0, 1); on = step(s.sh - 5, s.sh + 9, z); board = (s.edge + (s.mid - s.edge) * (1 - u ** 1.7)) * np.sqrt(np.clip(1 - u ** 14, 0, 1)) * on
        far = z > s.sh - 9 if s.name == 'paddle' else z > s.sh - 14; q = np.clip(z, s.sh - (9 if s.name == 'paddle' else 14), s.tip); h, r = np.where(far, s.ridge(q), s.R(np.minimum(z, s.sh))), np.where(far, np.minimum(s.rr(q), X), X)
        rod = h * np.sqrt(np.clip(1 - (np.abs(x) / r) ** 2, 0, 1)); k = .30 * on + 1e-6; m = np.clip(.5 + .5 * (board - rod) / k, 0, 1); return board * m + rod * (1 - m) + k * m * (1 - m) * on

    def uv(s, part, a, z):
        """place on the texture (0..1, v up) of a point: a = x on the blade, share of a turn on the shaft, along the bar x and z = share of a turn there"""
        w = s.where; W, Hh = s.size[0] / s.px, s.size[1] / s.px
        if part in ('front', 'back'): u, v = w[part][0] + a, z - w[part][1]
        elif part == 'shaft': n = np.clip(np.floor(z.mean(-1, keepdims=True) / s.long), 0, s.cols - 1); u, v = w['shaft'][0] + n * s.next + a * s.around, z - n * s.long          # a whole face in one column
        elif part == 'bar': u, v = w['bar'][0] + a, w['bar'][1] - 6 + z * 11.
        elif part == 'cord': x0, y0, dx, dy = w['cord']; u, v = x0 + a * dx, y0 + z * dy
        return np.stack([u / W, 1 - (v + .75) / Hh], -1)
