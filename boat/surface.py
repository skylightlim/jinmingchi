"""surface.py: texture tools shared by paint_drum.py and paint_hull.py: colours, noise that joins up, normal maps from a height in cm, reading the CC0 sets"""
from pathlib import Path
import cv2, numpy as np
T = Path(__file__).resolve().parent / 'textures'
lin = lambda c: np.where((c := np.asarray(c, float)) <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); srgb = lambda c: np.where((c := np.clip(c, 0, 1)) <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
hx = lambda h: lin([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]); mix = lambda a, b, t: a + (b - a) * (t[..., None] if np.ndim(t) == 2 and np.ndim(a) != 2 else t); step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def noise(h, w, cell, seed, octaves=4, wrap=True):
    """smooth noise 0..1 that joins up left to right"""
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp = tot = 0; a = 1.
    for o in range(octaves):
        cx, cy = max(2, int(round(w / cell[0] * 2 ** o))), max(2, int(round(h / cell[1] * 2 ** o))); g = r.random((cy + 3, cx + 4), np.float32); g[:, -4:] = g[:, :4] if wrap else g[:, -4:]
        x, y = np.meshgrid(np.arange(w, dtype=np.float32) / w * cx + 1.5 - .5, np.arange(h, dtype=np.float32) / h * cy + 1); out += a * cv2.remap(g, x, y, cv2.INTER_CUBIC); tot += a; a *= .5
    return np.clip(out / tot, 0, 1)


def normal(height, px):
    """height in cm, px per cm (u, v) -> OpenGL normal map, 8 bit BGR"""
    e = np.pad(height, 1, mode='edge'); e[:, 0], e[:, -1] = np.r_[height[:1, -1], height[:, -1], height[-1:, -1]], np.r_[height[:1, 0], height[:, 0], height[-1:, 0]]
    dx = (e[1:-1, 2:] - e[1:-1, :-2]) / 2 * px[0]; dy = (e[2:, 1:-1] - e[:-2, 1:-1]) / 2 * px[1]; n = np.stack([-dx, dy, np.ones_like(dx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return np.round((n * .5 + .5) * 255).astype(np.uint8)[..., ::-1]


def save(O, name, colour, rough, metal, ao, height, px):
    cv2.imwrite(str(O / f'{name}_colour.png'), np.round(srgb(colour) * 255).astype(np.uint8)[..., ::-1]); cv2.imwrite(str(O / f'{name}_orm.png'), np.round(np.clip(np.stack([metal, rough, ao], -1), 0, 1) * 255).astype(np.uint8)); cv2.imwrite(str(O / f'{name}_normal.png'), normal(height, px)); print(name, colour.shape[:2], 'height', height.min().round(3), height.max().round(3), 'cm')


def read(name, kind, w, h, reps):
    p = next((T / name).glob(kind + '.*')); t = cv2.imread(str(p), cv2.IMREAD_UNCHANGED); t = t.astype(np.float32) / (65535 if t.dtype == np.uint16 else 255); t = cv2.resize(t, (max(8, int(w / reps[0])), max(8, int(h / reps[1]))), interpolation=cv2.INTER_AREA); ry, rx = int(np.ceil(h / t.shape[0])), int(np.ceil(w / t.shape[1])); t = np.tile(t, (ry, rx) + (1,) * (t.ndim - 2))[:h, :w]; return t if t.ndim == 2 else t[..., :3][..., ::-1]
