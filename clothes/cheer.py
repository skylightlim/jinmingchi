"""cheer.py: the rowers' joy after a win. From the catch of the approved stroke the rower sits up and lifts the paddle crosswise over his head, both hands keep the grip they have there, then he pumps it up and down (a loop). Starboard; port is the mirror picture.
  ~/.local/opt/hunyuan3d/env/bin/python clothes/cheer.py Kelvin        -> metahuman/out/Kelvin_cheer.npz (bones, paddle: RAISE + 1 frames up, LOOP + 1 frames of the loop, 24 a second) and prints how far the wrists bend; clothes/row_sim.py --win runs the robe over it"""
import os, sys; from pathlib import Path
import numpy as np
from scipy.optimize import minimize
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE)]
import grip, rowbody; from grip import below, move, onto, turn, unit
RAISE, LOOP, BOW = 24, 30, float(os.environ.get('BOW', 6)); AHEAD = 25.; FIRST = float(os.environ.get('FIRST', 1.)); LOOK = 7.          # degrees he lifts his face to the paddle
# FIRST: above 1 the paddle rises before it comes to its place. AHEAD: how far before the shoulders it is held. BOW: so far (cm) the paddle swings out in front of his face on the way up
M = rowbody.M


def local(B, G): return np.array([G[i] if p < 0 else np.linalg.inv(G[p]) @ G[i] for i, p in enumerate(B.parent)])
def world(B, L):
    G, done = L.copy(), set()
    while len(done) < len(L):
        for i, p in enumerate(B.parent):
            if i not in done and (p < 0 or p in done): G[i] = G[p] @ L[i] if p >= 0 else L[i]; done.add(i)
    return G
def slerp(a, b, t):
    from scipy.spatial.transform import Rotation as Ro
    A = Ro.from_matrix(a); return (A * Ro.from_rotvec((A.inv() * Ro.from_matrix(b)).as_rotvec() * t)).as_matrix()
class Arms:
    """both arms set to a paddle: wrists where the grip puts them, the elbow turned about the line shoulder-wrist by a given angle from straight down"""
    def __init__(s, B, G, P):
        s.B, s.n = B, B.names.index; s.H = {x: np.linalg.inv(P) @ G[s.n('hand_' + x)] for x in 'lr'}; s.hand = {x: below(B, f'hand_{x}') for x in 'lr'}; s.fore = {x: below(B, f'lowerarm_{x}', [f'hand_{x}']) for x in 'lr'}; s.up = {x: below(B, f'upperarm_{x}', [f'lowerarm_{x}']) for x in 'lr'}
        s.a = {x: np.linalg.norm(B.rest[s.n('lowerarm_' + x), :3, 3] - B.rest[s.n('upperarm_' + x), :3, 3]) for x in 'lr'}; s.b = {x: np.linalg.norm(B.rest[s.n('hand_' + x), :3, 3] - B.rest[s.n('lowerarm_' + x), :3, 3]) for x in 'lr'}
    def bend(s, g, P, swing):
        """elbow, wrist and how far the hand is bent: (sideways, up or down) degrees, arm stretched to this share"""
        r = {}
        for x, sg in (('l', -1), ('r', 1)):
            S, F = g[s.n('upperarm_' + x), :3, 3], P @ s.H[x]; W = F[:3, 3]; v = W - S; d = np.linalg.norm(v); a, b = s.a[x], s.b[x]; m = min(d, (a + b) * .995); u = v / d; q = (a * a - b * b + m * m) / (2 * m); h = np.sqrt(max(a * a - q * q, 0)); o = np.array([0, 0, -1.]); o = unit(o - (o @ u) * u) if abs(u[2]) < .98 else unit(np.array([sg, 0, 0.]) - (sg * u[0]) * u); o = turn(u, swing[x]) @ o; E = S + u * q + o * h; fa, X = unit(E - W), F[:3, :3] * sg
            r[x] = E, F, np.degrees(np.arcsin(np.clip(fa @ X[:, 2], -1, 1))), np.degrees(np.arctan2(fa @ X[:, 1], fa @ X[:, 0])), d / (a + b), o
        return r
    def put(s, g, P, swing):
        g = g.copy()
        for x, (E, F, *_) in s.bend(g, P, swing).items():
            iu, il, ih = s.n('upperarm_' + x), s.n('lowerarm_' + x), s.n('hand_' + x); S, E0, W0 = g[iu, :3, 3].copy(), g[il, :3, 3].copy(), g[ih, :3, 3].copy(); g[s.up[x]] = move(onto(E0 - S, E - S), S, S) @ g[s.up[x]]; g[s.fore[x]] = move(onto(W0 - E0, F[:3, 3] - E), E0, E) @ g[s.fore[x]]; g[s.hand[x]] = F @ np.linalg.inv(g[ih]) @ g[s.hand[x]]
        return g


def frame(way, roll):
    """the paddle's axes: z along way (from the grip to the blade), turned about it"""
    z = unit(np.array(way, float)); x = unit(np.cross([0, 1., 0], z)); return turn(z, roll) @ np.stack([x, np.cross(z, x), z], 1)
def main(who):
    B = rowbody.Body(who); G = B.clip('Row')[:-1]; P = grip.paddle(M)[:-1]; n = B.names.index; k0 = int(G[:, n('hand_r'), 2, 3].argmax()); g0, p0 = G[k0], P[k0]; A = Arms(B, g0, p0); L0 = local(B, g0); up = local(B, B.rest)
    for i, b in enumerate(B.names):
        if b.startswith(('root', 'pelvis', 'thigh', 'calf', 'foot', 'ball')): up[i] = L0[i]
    for x in 'lr':          # the fingers stay closed round the paddle (till 29 Dec they opened to the resting hand)
        for i in below(B, f'hand_{x}'):
            if B.names[i] != f'hand_{x}' and not B.names[i].startswith('wrist'): up[i] = L0[i]
    def sit(back=6., lift=6.):
        """upright on the bench, chest a little back, shoulders lifted, face up"""
        g = world(B, up); q = [(f'spine_0{k}', back / 4, 0) for k in (2, 3, 4, 5)] + [('head', 7., 0)]
        for b, d, _ in q: j = below(B, b); o = g[n(b), :3, 3].copy(); g[j] = move(turn([1, 0, 0], d), o, o) @ g[j]
        for s, sg in (('l', 1), ('r', -1)): j = below(B, f'clavicle_{s}'); o = g[n(f'clavicle_{s}'), :3, 3].copy(); g[j] = move(turn([0, 1, 0], -sg * lift), o, o) @ g[j]
        return g
    top = sit(); head = top[n('head'), :3, 3] + [0, 0, 10]; sh = (top[n('upperarm_l'), :3, 3] + top[n('upperarm_r'), :3, 3]) / 2; print('pelvis', top[n('pelvis'), :3, 3].round(1), 'shoulders', sh.round(1), 'head', head.round(1), 'chest leans', np.degrees(np.arctan2(*(top[n('neck_01'), 1:3, 3] - top[n('pelvis'), 1:3, 3]))).round(1))
    def place(v):
        R = frame((-np.cos(np.radians(v[0])) * np.cos(np.radians(v[1])), np.cos(np.radians(v[0])) * np.sin(np.radians(v[1])), np.sin(np.radians(v[0]))), v[2]); T = np.eye(4); T[:3, :3] = R; T[:3, 3] = sh + [v[3], v[4], v[5]] - R[:, 2] * 30; return T          # the middle between his hands is what is placed
    def cost(v, tell=False):
        T = place(v); r = A.bend(top, T, dict(l=v[6], r=v[7])); e = 0
        for x, (E, F, side, flat, far, o) in r.items(): e += (side / 18) ** 2 + (flat / 28) ** 2 + 400 * max(far - .93, 0) + 60 * max(.72 - far, 0) + (3 * max(0, 8 - (E[0] - sh[0]) * (1 if x == 'l' else -1) - 6) / 10) ** 2
        w = T[:3, 3] + T[:3, 2] * np.linspace(0, 70, 30)[:, None]; e += 40 * max(0, 27 - np.linalg.norm(w - head, axis=1).min()) / 10 + ((v[0] - 14) / 14) ** 2 + (v[1] / 16) ** 2 + (v[3] / 12) ** 2 + ((v[4] - AHEAD) / 5) ** 2 + ((v[5] - 50) / 7) ** 2 + (v[6] / 32) ** 2 + (v[7] / 32) ** 2 + 60 * max(0, 19 - (w[:, 1] - head[1]).min()) / 10          # the whole shaft before the hat, never over or behind it: on the way there it would go through it
        return e
    keep = M / f'{who}_cheer_found.npy'          # the search takes a minute: kept until this file changes
    best = np.load(keep) if keep.exists() and keep.stat().st_mtime > Path(__file__).stat().st_mtime and '--again' not in sys.argv else None
    if best is None: best = min((minimize(cost, [14, 0, a, 0, 6, 46, e, -e], method='Nelder-Mead', options=dict(maxiter=6000, maxfev=9000, xatol=1e-2, fatol=1e-3)) for a in range(0, 360, 30) for e in (-40, 0, 40)), key=lambda t: t.fun).x; np.save(keep, best)
    v = best; T = place(v); r = A.bend(top, T, dict(l=v[6], r=v[7])); print('found', v.round(1), 'cost', round(float(cost(v)), 2)); [print('  hand', x, 'bent sideways %.0f, up or down %.0f degrees; arm stretched to %.0f %%; elbow at' % (q[2], q[3], q[4] * 100), q[0].round(0), 'wrist', q[1][:3, 3].round(0)) for x, q in r.items()]
    w = T[:3, 3] + T[:3, 2] * np.linspace(0, 117, 60)[:, None]; print('paddle from', w[0].round(0), 'to', w[-1].round(0), '| off the middle of the head', np.linalg.norm(w - head, axis=1).min().round(1))
    # the way up: chest first, the paddle turns over in front of him, the hands stay on it
    ease = lambda t: (lambda q: q * q * q * (q * (6 * q - 15) + 10))(np.clip(t, 0, 1)); Lt = local(B, top); mid0 = p0[:3, 3] + p0[:3, 2] * 30; mid1 = T[:3, 3] + T[:3, 2] * 30; F, W = [], []
    def swing_of(g, P_):          # the elbow angle this pose has, for put()
        o = {}
        for x in 'lr':
            S, E, H = (g[n(f'{b}_{x}'), :3, 3] for b in ('upperarm', 'lowerarm', 'hand')); u = unit(H - S); a = unit((E - S) - ((E - S) @ u) * u); z = A.bend(g, P_, dict(l=0., r=0.))[x][5]; o[x] = np.degrees(np.arctan2(np.cross(z, a) @ u, z @ a))
        return o
    s0 = swing_of(g0, p0); print('elbows turned', {k: round(float(a)) for k, a in s0.items()}, '->', dict(l=round(v[6]), r=round(v[7])))
    near = lambda a, b: a + (b - a + 180) % 360 - 180
    for f in range(RAISE + 1):
        t = f / RAISE; b, q = float(ease(t * 1.15)), float(ease(t)); L = L0.copy()
        for i in range(len(L)): L[i, :3, :3] = slerp(L0[i, :3, :3], Lt[i, :3, :3], b); L[i, :3, 3] = L0[i, :3, 3] * (1 - b) + Lt[i, :3, 3] * b
        g = world(B, L); X = np.eye(4); X[:3, :3] = slerp(p0[:3, :3], T[:3, :3], q); q_ = np.array([q, q, float(ease(t * FIRST))]); c = mid0 * (1 - q_) + mid1 * q_ + np.array([0, 1., .12]) * BOW * np.sin(np.pi * q ** 1.5); X[:3, 3] = c - X[:3, 2] * 30; F.append(g if f else g0); W.append(X if f else p0)
    ang = np.arange(-180, 180, 6.); T_ = np.linspace(0, 1, RAISE + 1); ways = {}
    for x, w_ in (('l', v[6]), ('r', v[7])):          # of all ways of the elbow the one with the least bent wrists that never jumps
        c = np.array([[(q[2] / 25) ** 2 + (q[3] / 35) ** 2 for q in (A.bend(g, X, {'l': a, 'r': a})[x] for a in ang)] for g, X in zip(F, W)]); d = np.abs(near(0, ang[:, None] - ang[None])); m = (d / 10) ** 2 + np.where(d > 30, 1e3, 0); e = np.where(np.abs(near(0, ang - s0[x])) < 4, 0, 1e6); back = []
        for f in range(1, RAISE + 1): z = e[:, None] + m; back.append(z.argmin(0)); e = z.min(0) + c[f]
        j = int(np.argmin(e + np.where(np.abs(near(0, ang - w_)) < 4, 0, 1e6))); r_ = [j]; [r_.append(int(b[r_[-1]])) for b in back[::-1]]; y = np.degrees(np.unwrap(np.radians(ang[r_[::-1]]))); y += np.linspace(near(0, s0[x] - y[0]), near(0, w_ - y[-1]), RAISE + 1)
        for _ in range(6): y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
        ways[x] = y
    F = [g if f == 0 else A.put(g, X, dict(l=ways['l'][f], r=ways['r'][f])) for f, (g, X) in enumerate(zip(F, W))]
    # the loop: two pumps, the body goes along
    for f in range(LOOP + 1):
        t = f / LOOP; c = .5 - .5 * np.cos(4 * np.pi * t); s_ = np.sin(2 * np.pi * t); g = sit(6 - 3.5 * c, 6 - 4 * c); X = T.copy(); X[:3, 3] += [2.2 * s_, 1.5 * c, -9.5 * c]; R = turn([0, 1, 0], 3.5 * s_); m = X[:3, 3] + X[:3, 2] * 30; X = move(R, m, m) @ X; F.append(A.put(g, X, dict(l=v[6], r=v[7]))); W.append(X)
    F, W = np.array(F), np.array(W); f = np.arange(len(F)); B.lean(F, np.c_[LOOK * ease((f - 8) / 16), np.zeros(len(F))]); np.savez_compressed(M / f'{who}_cheer.npz', bones=F, paddle=W, up=RAISE, loop=LOOP, k0=k0)
    for x in 'lr': q = np.array([A.bend(g, p, swing_of(g, p))[x][2:5] for g, p in zip(F, W)]); print('  all the way', x, 'sideways %.0f..%.0f up or down %.0f..%.0f stretched to %.0f %%' % (q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(), q[:, 2].max() * 100), '| wrist off the grip', max(np.linalg.norm((p @ A.H[x])[:3, 3] - g[n('hand_' + x), :3, 3]) for g, p in zip(F, W)).round(2), 'cm')
    d = [np.linalg.norm(p[:3, 3] + p[:3, 2] * np.linspace(0, 117, 60)[:, None] - (g[n('head'), :3, 3] + [0, 0, 10]), axis=1).min() for g, p in zip(F, W)]; print('paddle nearest to the middle of the head:', round(min(d), 1), 'cm in frame', int(np.argmin(d)), '| fastest hand', (np.linalg.norm(np.diff(F[:, n('hand_l'), :3, 3], axis=0), axis=1).max() * .24).round(1), 'm/s')
if __name__ == '__main__': [main(w) for w in [a for a in sys.argv[1:] if a[0] != '-'] or ['Kelvin']]
