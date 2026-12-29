"""hullform.py: the hull surface of spec.json as numbers, for hull.py and paint_hull.py"""
import json, numpy as np
from pathlib import Path
S = json.loads((Path(__file__).resolve().parent / 'spec.json').read_text()); smooth = lambda t: (lambda q: q * q * (3 - 2 * q))(np.clip(t, 0, 1)); PLANKS = np.r_[0, .10, .10 + .15 * np.arange(1, 7)]          # shares of the half girth: half of the flat bottom plank, then six planks


def section(x, s, k=400):
    """points of the outer plank face at stations x (n,) and girth shares s (m,), keel 0 to gunwale 1: half-breadth and height (n, m), cm; the formula of spec.json"""
    x = np.atleast_1d(np.asarray(x, float)); u = np.clip((x + 600) / 1200, 0, 1); n = np.sin(np.pi * u); w = smooth((-320 - x) / 180); m = smooth((np.abs(x) - 200) / 100); top = 34 + 46 * np.abs(2 * u - 1) ** 4; B = 66 * np.maximum(n, .03) ** (.55 - .20 * w); D = 13 + 41 * np.maximum(n, 0) ** .3 + 7 * w + 2.5 * m; p = 8 / 3 + (4 - 8 / 3) * m + 4 * w
    t = np.linspace(0, np.pi / 2, k) ; z = B[:, None] * np.sin(t); y = top[:, None] - D[:, None] * np.cos(t) ** (2 / p[:, None]); z[:, -1], y[:, -1] = B, top; g = np.c_[np.zeros(len(x)), np.cumsum(np.hypot(np.diff(z, axis=1), np.diff(y, axis=1)), 1)]; s = np.asarray(s, float)
    return np.array([np.interp(s * a[-1], a, b) for a, b in zip(g, z)]), np.array([np.interp(s * a[-1], a, b) for a, b in zip(g, y)]), g[:, -1]


if __name__ == '__main__':                                                                        # against the table in spec.json
    e = []
    for q in S['hull']['sections']: z, y, _ = section(q['x'], PLANKS); P = np.array(q['points']); e.append(np.hypot(z[0] - P[:, 0], y[0] - P[:, 1]).max())
    print('largest distance from the table of spec.json', round(max(e), 2), 'cm, at x', S['hull']['sections'][int(np.argmax(e))]['x'])
