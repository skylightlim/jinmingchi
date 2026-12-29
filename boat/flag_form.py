"""flag_form.py: the team flag as numbers: its cut (toothed flame border), and its silk in the wind -> boat/out/flag_wind.npz
Flag axes, cm: s from the pole to the fly (0..105), t from the top edge down (0..70). In space: x aft, y to starboard, z up, origin where the flag's top edge meets the pole's middle line.
Two loops of 96 frames (4 s): 0 = a breeze (the boat lies still), 1 = racing. Run: ~/.local/opt/hunyuan3d/env/bin/python boat/flag_form.py [--look]      (under a minute, 6 processes)"""
import json, sys
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; F = json.load(open(H / 'spec.json'))['flags']['team_flag']; LONG, HIGH, R = float(F['flag_length']), float(F['flag_height']), F['pole_radius'] + .25
TOOTH, FRAMES, FPS = 7.5, 96, 24; NS, NT = 71, 48                    # depth of the teeth; cloth points along and down (1.5 cm apart)


LO, HI, END = TOOTH * .72, HIGH - TOOTH, LONG - TOOTH                    # the plain field inside the tongues


def teeth(u, n, depth):
    """outline of the flame border: n tongues that lean with the wind; u 0..1 along the edge -> how far the cloth reaches (0 .. depth)"""
    f = (u * n) % 1; a = .74; f = np.where(f < a, (np.clip(f / a, 0, 1)) ** 1.45, np.clip((1 - f) / (1 - a), 0, 1) ** .9); return np.where((u >= 0) & (u < 1), depth * np.clip(f, 0, 1) ** .92, 0)
def edge(s):
    """lower and upper limit of the cloth (t) at a place s"""
    return LO - teeth(s / END, 8, LO), HI + teeth(s / END, 8, TOOTH)
def fly(t):
    """where the cloth ends towards the fly at a depth t"""
    return END + teeth((t - LO) / (HI - LO), 6, TOOTH)
def inside(S, T, more=0.):
    lo, hi = edge(S); return ((S <= END + .01) & (T >= lo - more) & (T <= hi + more)) | ((T >= LO - more) & (T <= HI + more) & (S <= fly(T) + more))


def blow(speed, seed, seconds, gust, sink=981.):
    """silk held along s = 0 in an uneven wind; returns every 24th of a second (frames, NT, NS, 3) in cm"""
    rng = np.random.default_rng(seed); S, T = np.meshgrid(np.linspace(0, LONG, NS), np.linspace(0, HIGH, NT)); x = np.stack([S * .97, 1.5 * np.sin(S / 17) * S / LONG, -T], -1); a = np.radians(20 if speed > 300 else 75); x[..., 2] -= x[..., 0] * np.sin(a); x[..., 0] *= np.cos(a); v = np.zeros_like(x); ds, dt_ = LONG / (NS - 1), HIGH / (NT - 1); dd = np.hypot(ds, dt_)
    there = inside(S, T, .3); use = inside(S, T, 2.4); mass = np.where(there, .020, .010) * ds * dt_; w = np.where(use, 1 / mass, 0); w[:, 0] = 0                    # grams: silk, lining and embroidery together 200 g to a square metre
    pair = {(1, o): (use[:, o:-1:2] & use[:, o + 1::2]) for o in (0, 1)} | {(0, o): (use.T[:, o:-1:2] & use.T[:, o + 1::2]) for o in (0, 1)}; use4 = use[:-1, :-1] & use[1:, 1:] & use[:-1, 1:] & use[1:, :-1]
    stiff = 1 + 14 * ((T < LO + .8) | (T > HI - .8) | (S > END - .8))[..., None]                 # the tongues are lined and starched, or they would hang down over the field
    sub = 36; h = 1 / (FPS * sub); rho = .0012; ph = rng.uniform(0, 6.28, 12); out = []; pairs = []
    for ax, l, k in ((1, ds, 1.), (0, dt_, 1.)):
        for p in (0, 1): pairs.append((ax, p, l, k))
    def rows(A, ax, i0, i1, st=2): return A[:, i0:i1:st] if ax == 1 else A[i0:i1:st]
    for f in range(int(seconds * FPS)):
        for q in range(sub):
            t = (f + q / sub) / FPS
            # the wind: along x, swings to both sides and up and down; the whirls run along with it
            c = speed * .8; g = 1 + gust * (.6 * np.sin(1.31 * t * 1.6 + ph[0]) + .4 * np.sin(3.1 * t + ph[1])); W = np.empty_like(x); W[..., 0] = speed * g
            W[..., 1] = speed * (gust * .55 * np.sin(.9 * t * 1.7 + ph[2]) + .20 * np.sin(6.283 * (x[..., 0] - c * t) / 62 + ph[3] + x[..., 2] / 40) + .14 * np.sin(6.283 * (x[..., 0] - c * t) / 37 + ph[4] - x[..., 2] / 23) + .07 * np.sin(6.283 * (x[..., 0] - c * t) / 21 + ph[5] + x[..., 2] / 14))
            W[..., 2] = speed * (.06 * np.sin(2.3 * t + ph[6]) + .06 * np.sin(6.283 * (x[..., 0] - c * t) / 48 + ph[7]))
            es = np.empty_like(x); es[:, 1:-1] = x[:, 2:] - x[:, :-2]; es[:, 0] = x[:, 1] - x[:, 0]; es[:, -1] = x[:, -1] - x[:, -2]; et = np.empty_like(x); et[1:-1] = x[2:] - x[:-2]; et[0] = x[1] - x[0]; et[-1] = x[-1] - x[-2]
            n = np.cross(es, et); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9; rel = W - v; vn = (rel * n).sum(-1, keepdims=True); tang = rel - vn * n; m = mass[..., None]; area = np.where(there, 1., .0)[..., None] * ds * dt_
            force = rho * area * (1.05 * np.abs(vn) * vn * n + .9 * np.linalg.norm(rel, axis=-1, keepdims=True) * vn * n * .8 + .018 * np.linalg.norm(rel, axis=-1, keepdims=True) * tang)
            # bending: silk is soft, the hem and the embroidery a little stiffer
            b = np.zeros_like(x)
            for ax, l, k in ((1, ds, 26.), (0, dt_, 26.)):
                c2 = (x[:, 2:] - 2 * x[:, 1:-1] + x[:, :-2]) if ax == 1 else (x[2:] - 2 * x[1:-1] + x[:-2]); c2 = k * c2 / l * (stiff[:, 1:-1] if ax == 1 else stiff[1:-1])
                c2 = c2 * ((use[:, 2:] & use[:, 1:-1] & use[:, :-2]) if ax == 1 else (use[2:] & use[1:-1] & use[:-2]))[..., None]
                if ax == 1: b[:, 1:-1] += 2 * c2; b[:, 2:] -= c2; b[:, :-2] -= c2
                else: b[1:-1] += 2 * c2; b[2:] -= c2; b[:-2] -= c2
            v += h * (force + b * .5) / m; v[..., 2] -= h * sink; v *= 1 - .25 * h; v[w == 0] = 0; p = x + h * v
            for it in range(3):
                for ax, o, l, k in pairs:
                    A = p if ax == 1 else p.swapaxes(0, 1); B = w if ax == 1 else w.T; i, j = A[:, o:-1:2], A[:, o + 1::2]; wi, wj = B[:, o:-1:2], B[:, o + 1::2]; e = j - i; L = np.linalg.norm(e, axis=-1); r = (pair[ax, o] * (L - l) * np.where(L > l, 1., .35) / (L * (wi + wj) + 1e-12))[..., None] * e; i += r * wi[..., None]; j -= r * wj[..., None]
                for d in (1, -1):                       # the diagonal gives, as in woven cloth
                    for o in (0, 1):
                        i = p[:-1, :-1] if d == 1 else p[:-1, 1:]; j = p[1:, 1:] if d == 1 else p[1:, :-1]; wi = w[:-1, :-1] if d == 1 else w[:-1, 1:]; wj = w[1:, 1:] if d == 1 else w[1:, :-1]; e = (j - i)[o::2]; L = np.linalg.norm(e, axis=-1); r = (.10 * use4[o::2] * (L - dd) / (L * (wi[o::2] + wj[o::2]) + 1e-12))[..., None] * e; i[o::2] += r * wi[o::2][..., None]; j[o::2] -= r * wj[o::2][..., None]
            near = np.hypot(p[..., 0] + R, p[..., 1]); push = np.maximum(R + .3 - near, 0) / (near + 1e-9); push[:, 0] = 0; p[..., 0] += (p[..., 0] + R) * push; p[..., 1] += p[..., 1] * push          # not through the pole
            v = (p - x) / h; x = p
        out.append(x.copy())
    return np.array(out)


def loop(X, first, ok):
    """a stretch of about FRAMES frames whose end lies nearest to its start, led over into it during its last quarter, then brought to FRAMES frames"""
    K = FRAMES // 4; Q = X[:, ok]; V = np.gradient(Q, axis=0); D = lambda a, n: float(np.sqrt(((Q[a:a + 6:2] - Q[a + n:a + n + 6:2]) ** 2).sum(-1).mean()) + 2 * np.sqrt(((V[a] - V[a + n]) ** 2).sum(-1).mean())); m, a, n = min((D(a, n), a, n) for n in range(FRAMES - 14, FRAMES + 15, 2) for a in range(first + K, len(X) - n - 6, 2))
    k = np.arange(K) / K; k = (k * k * (3 - 2 * k))[:, None, None, None]; Y = X[a:a + n].copy(); Y[-K:] = Y[-K:] * (1 - k) + X[a - K:a] * k; t = np.arange(FRAMES) * n / FRAMES; i = t.astype(int); g = (t - i)[:, None, None, None]; P = [Y[(i + d) % n] for d in (-1, 0, 1, 2)]
    return P[1] + .5 * g * (P[2] - P[0] + g * (2 * P[0] - 5 * P[1] + 4 * P[2] - P[3] + g * (3 * (P[1] - P[2]) + P[3] - P[0]))), m, a


if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    seeds = 3; jobs = [(300., 5 + k, 12, .34) for k in range(seeds)] + [(560., 3 + k, 12, .22) for k in range(seeds)]; Z = np.load(H / 'out/dragon_mesh.npz')['tail_v']; from scipy.spatial import cKDTree; tail = cKDTree(np.unique(Z.round(0), axis=0)); S, T = np.meshgrid(np.linspace(0, LONG, NS), np.linspace(0, HIGH, NT)); ok = inside(S, T, .3)
    with ProcessPoolExecutor(6) as e: X = [q.result() for q in [e.submit(blow, *j) for j in jobs]]
    L = []
    for n, xs in (('breeze', X[:seeds]), ('racing', X[seeds:])):
        def room(y): P = y[::3][:, ok]; return tail.query(np.stack([F['pole_x'] - P[..., 0], F['flag_top_y'] + P[..., 2], P[..., 1]], -1).reshape(-1, 3))[0].min()
        C = [(*loop(x, 60, ok), k) for k, x in enumerate(xs)]; R = [room(c[0]) for c in C]; print(n, 'ends apart', [round(float(c[1]), 1) for c in C], 'room to the tail', np.round(R, 1).tolist()); b = min(range(seeds), key=lambda i: C[i][1] + 3 * max(8 - R[i], 0)); y, m, a, k = C[b]; L.append(C[b])
        g = ok[:, 1:] & ok[:, :-1]; d = (np.linalg.norm(np.diff(y, axis=2), axis=-1) / (LONG / (NS - 1)))[:, g]; st = np.linalg.norm(np.roll(y, -1, 0) - y, axis=-1)[:, ok].mean(1); q = y[:, ok]; print(f'{n}: seed {k}, ends {m:.1f} cm from its start; threads {np.percentile(d, .5):.2f} to {np.percentile(d, 99.5):.2f} of their length; mean step {st.min():.1f} to {st.max():.1f} cm a frame; reaches x {q[..., 0].max():.0f}, z {q[..., 2].min():.0f} to {q[..., 2].max():.0f}, side {q[..., 1].min():.0f} to {q[..., 1].max():.0f}')
    np.savez_compressed(H / 'out/flag_wind.npz', breeze=L[0][0].astype('f4'), racing=L[1][0].astype('f4'))
    if '--look' in sys.argv:
        import cv2
        n0 = np.array([-.3, .8, .5]); n0 /= np.linalg.norm(n0); rowsL = []
        for y, *_ in L:
            im = np.full((2 * 330, 6 * 400, 3), 60, 'u1')
            for k in range(12):
                q = y[k * 8]; ox, oy = (k % 6) * 400 + 60, (k // 6) * 330 + 60; P = np.stack([q[..., 0] * 2.7 + q[..., 1] * .9 + ox, -q[..., 2] * 2.4 + q[..., 1] * .5 + oy], -1); es, et = np.gradient(q, axis=1), np.gradient(q, axis=0); N = np.cross(es, et); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9; sh = .25 + .75 * np.abs((N * n0).sum(-1)); order = [(q[j, i, 1], j, i) for j in range(NT - 1) for i in range(NS - 1)]; order.sort()
                for _, j, i in order:
                    if ok[j, i] and ok[j + 1, i + 1]: c = sh[j, i]; col = (40, 60, 215) if (i // 6 + j // 6) % 2 else (60, 90, 235); cv2.fillConvexPoly(im, P[[j, j, j + 1, j + 1], [i, i + 1, i + 1, i]].astype('i4'), [int(v * c) for v in col])
            rowsL.append(im)
        cv2.imwrite(sys.argv[sys.argv.index('--look') + 1], np.vstack(rowsL))
