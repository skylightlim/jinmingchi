"""shapes.py: small mesh tools shared by drum.py and hull.py: grids, solids of revolution, rods, and the change into Blender objects"""
import numpy as np


def grid(P, closed_u=False, closed_v=False, flip=False):
    a, b = P.shape[:2]; f = []; i = lambda r, c: (r % a) * b + c % b
    for r in range(a if closed_v else a - 1):
        for c in range(b if closed_u else b - 1): q = (i(r, c), i(r, c + 1), i(r + 1, c + 1), i(r + 1, c)); f.append(q[::-1] if flip else q)
    return f


def join(*M):
    v, f, u, w, n = [], [], [], [], 0
    for a, b, c, d in M: v.append(a); f += [tuple(i + n for i in q) for q in b]; u.append(c); w.append(np.broadcast_to(d, len(a))); n += len(a)
    return np.concatenate(v), f, np.concatenate(u), np.concatenate(w)


def revolve(prof, seg, uvs=1 / 12., closed=True):
    """turn a closed (r, z) outline round the axis; uv at true size, 12 cm to a tile"""
    prof = np.asarray(prof, float); th = np.linspace(0, 2 * np.pi, seg + 1); P = np.stack([np.outer(np.cos(th), prof[:, 0]), np.outer(np.sin(th), prof[:, 0]), np.tile(prof[:, 1], (seg + 1, 1))], -1); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(l[None] * uvs, th[:, None] * prof[:, 0].mean() * uvs), -1); return P.reshape(-1, 3), grid(P, closed_u=False, flip=True), uv.reshape(-1, 2), 0.


def sweep(C, rad, k=16, up=(0, 0, 1.), uvs=1 / 12., sq=2.0, closed=False):
    """a rod along points C with half sizes rad (n,) or (n, 2); sq 2 = round, higher = squarer; ends are closed"""
    C = np.asarray(C, float); n = len(C); rad = np.broadcast_to(np.asarray(rad, float).reshape(len(rad), -1) if np.ndim(rad) else np.full((n, 1), rad), (n, np.shape(rad)[1] if np.ndim(rad) == 2 else 1)); rad = np.repeat(rad, 2, 1) if rad.shape[1] == 1 else rad
    t = np.roll(C, -1, 0) - np.roll(C, 1, 0) if closed else np.gradient(C, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; a = np.cross(np.asarray(up, float), t); bad = np.linalg.norm(a, axis=1) < 1e-3; a[bad] = np.cross([1., .2, 0], t[bad]); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(t, a)
    ph = np.linspace(0, 2 * np.pi, k + 1); c, s = np.cos(ph), np.sin(ph); q = (np.abs(c) ** sq + np.abs(s) ** sq) ** (-1 / sq); P = C[:, None] + a[:, None] * (q * c)[None, :, None] * rad[:, None, :1] + b[:, None] * (q * s)[None, :, None] * rad[:, None, 1:]
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(ph[None] * rad.mean() * uvs, l[:, None] * uvs), -1); f = grid(P, closed_v=closed)
    v = P.reshape(-1, 3); uv = uv.reshape(-1, 2)
    if not closed: v = np.r_[v, C[:1], C[-1:]]; uv = np.r_[uv, [[0, 0], [0, 0]]]; m = k + 1; f += [(n * m, i + 1, i) for i in range(k)] + [(n * m + 1, (n - 1) * m + i, (n - 1) * m + i + 1) for i in range(k)]
    return v, f, uv, 0.
