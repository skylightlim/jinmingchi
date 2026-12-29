"""grip.py: the drummer's hands closed round his sticks. In the old motion the stick lies along the hand and two fingers point down it; here every hand is turned about its stick until the stick runs across the palm, the elbow follows, the fingers close until they touch the wood. The sticks themselves do not move, so the beat stays.
The steersman (clip Steer): steer() leans him after the oar and closes his hands round it.
Used by rowbody.py (Body.clip) for the clips Drum and Steer. ~/.local/opt/hunyuan3d/env/bin/python clothes/grip.py Kelvin [steer]   prints how far wrists and elbows move, and how the hand lies on the wood."""
import json, sys
import numpy as np
THETA, ALONG, ROLL, ELBOW, PALM, WOOD = 35., 4.0, 20., -20., np.array([-7.9, 4.0, .2]), 1.36          # degrees between hand and stick (a person can bend the wrist sideways by about 35: more would need that); the hand rolled round the stick and the elbow swung towards the body, found by a search for the least bent wrist; the middle of the palm sits so far up the stick; where the stick crosses the palm, in the right hand's axes (x back to the wrist, y out of the palm, z to the thumb); its radius
FINGERS = ('index', 'middle', 'ring', 'pinky', 'thumb'); THICK = dict(index=.95, middle=.95, ring=.92, pinky=.9, thumb=2.0); unit = lambda v: v / np.linalg.norm(v)
def turn(axis, deg): a = unit(np.asarray(axis, float)); t = np.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K
def onto(a, b): a, b = unit(a), unit(b); v = np.cross(a, b); s = np.linalg.norm(v); return np.eye(3) if s < 1e-9 else turn(v, np.degrees(np.arctan2(s, a @ b)))
def move(Q, at, to): T = np.eye(4); T[:3, :3] = Q; T[:3, 3] = to - Q @ at; return T
def below(B, b, but=()):
    i, L = B.names.index(b), []; stop = {B.names.index(x) for x in but}
    for k in range(len(B.names)):
        p = k
        while p >= 0 and p != i and p not in stop: p = B.parent[p]
        if p == i: L.append(k)
    return L
def fingers(B, s, dh, c, sign, wood=WOOD, beside=(), only=None):
    """how the open hand of the resting body closes round the wood: for each finger three turns in the hand's axes, about its own joints. Bones as round rods; the thumb lies on the other side. beside: more wood the fingers must stay off, as (points in the hand's axes, radius); only: one finger, and every way it could close (closing() chooses)"""
    from scipy.optimize import minimize
    H = np.linalg.inv(B.rest[B.names.index('hand_' + s)]); at = lambda b: (H @ B.rest[B.names.index(b)])[:3, 3] * sign; far = lambda x: np.linalg.norm((x - c) - ((x - c) @ dh)[:, None] * dh, axis=1); U = np.linspace(.1, .95, 8)[:, None]; out, gaps, rods = {}, {}, list(beside)
    for f in (FINGERS if only is None else [only]):
        P = [at(f'{f}_0{k}_{s}') for k in (1, 2, 3)]; P.append(P[2] + unit(P[2] - P[1]) * np.linalg.norm(P[2] - P[1]) * (.75 if f == 'thumb' else .9)); r = THICK[f]; way = unit(P[1] - P[0]); ax = unit(np.cross(way, [0, 1, 0])); side = np.array([0, 1., 0])
        if f == 'thumb':                              # it swings at its root towards the palm and across, then bends in its own plane
            flex = unit(np.cross(P[1] - P[0], P[3] - P[1])); flex = flex if np.linalg.norm(np.cross(P[1] - P[0], P[3] - P[1])) > .5 else ax; T = lambda a: (lambda A: (A, turn(A @ flex, a[2]) @ A, turn(A @ flex, a[3] + a[2]) @ A))(turn([1, 0, 0], a[0]) @ turn([0, 0, 1], a[1])); lim = [(-50, 50), (-40, 40), (-10, 55), (-5, 70)]; first = [[x, y, 20, 30] for x in (-30, 0, 30) for y in (-20, 20)] + ([[-30, -30, 30, 50], [10, 0, 40, 50], [30, 30, 40, 40], [-48, -38, 0, 40], [-28, -38, -8, 30]] if only else []); easy = np.array([0, 0, 20, 25])
        else: T = lambda a: (lambda A: (turn(A @ ax, a[0]) @ A, turn(A @ ax, a[0] + a[1]) @ A, turn(A @ ax, a[0] + a[1] + a[2]) @ A))(turn(side, a[3])); lim = [(0, 50 if f == 'index' else 90), (5, 100), (5, 65), (-12, 12)]; first = [[x, y, 35, 0] for x in (20, 45, 75) for y in (40, 80)]; easy = np.array([30, 50, 30, 0] if f == 'index' else [50, 70, 40, 0])          # the index finger reaches forward round the stick, the others close below it
        def chain(a): Q = T(a); q = [P[0]]; [q.append(q[k] + Q[k] @ (P[k + 1] - P[k])) for k in range(3)]; return Q, q
        def cost(a, tell=False):
            Q, q = chain(a); L = [q[k] + (q[k + 1] - q[k]) * U for k in range(3)]; d = np.array([far(x).min() for x in L]) - wood - r; e = sum((40 if x < 0 else w) * x * x for x, w in zip(d, (0 if f in ('thumb', 'index') else .3, 1, 1.5)))
            for R_, rr in rods: g = np.linalg.norm(np.concatenate(L[1:])[:, None] - R_[None], axis=2).min() - r - rr; e += 25 * min(g + .15, 0) ** 2          # not into the finger beside it
            if only == 'thumb': g = np.concatenate(L[1:]) - c; g = g - (g @ dh)[:, None] * dh; e += 8 * (np.maximum(.3 - g[:, 0], 0) ** 2).mean() + 3 * max(.8 - g[-1, 1], 0) ** 2          # it closes from the wrist's side, against the fingers
            return d if tell else e + 6e-5 * ((a - easy) ** 2).sum()
        tried = [minimize(cost, x, bounds=lim, method='L-BFGS-B') for x in first]
        if only: return [(t.fun, t.x, T(t.x), (lambda q: (np.concatenate([q[k] + (q[k + 1] - q[k]) * U for k in range(3)]), r))(chain(t.x)[1]), cost(t.x, True)) for t in tried]
        best = min(tried, key=lambda x: x.fun); Q, q = chain(best.x); out[f] = Q; gaps[f] = best.x, cost(best.x, True).round(2).tolist(); rods.append((np.concatenate([q[k] + (q[k + 1] - q[k]) * U for k in range(3)]), r))
    return out, gaps
def closing(B, s, dhs, c, sign, wood, beside, every=3):
    """the same for a hand that turns on the wood in the stroke (dhs, beside: one for each frame, the last is the first again): worked out every few frames, each from the one before, and turned evenly in between"""
    from scipy.spatial.transform import Rotation as Ro, Slerp
    n = len(dhs) - 1; K = list(range(0, n, every)); m = len(K); rods = {k: list(beside[k]) if len(beside) else [] for k in K}; R, told = {}, {}
    for f in FINGERS:                                 # of all the ways a finger could close at each of these frames the row that costs least and never jumps
        C = [fingers(B, s, dhs[k], c, sign, wood, rods[k], f) for k in K]; far = lambda a, b: np.array([[4e-4 * ((x[1] - y[1]) ** 2).sum() for y in b] for x in a]); own = [np.array([x[0] for x in c_]) for c_ in C]; best = (1e9, None)
        for first in range(len(C[0])):
            e = np.where(np.arange(len(C[0])) == first, own[0], 1e9); back = []
            for a in range(1, m): q = e[:, None] + far(C[a - 1], C[a]); back.append(q.argmin(0)); e = q.min(0) + own[a]
            q = e + far(C[-1], C[0])[:, first]; x = int(q.argmin())
            if q[x] < best[0]: way = [x]; [way.append(int(b[way[-1]])) for b in back[::-1]]; best = q[x], way[::-1]
        L = [c_[w] for c_, w in zip(C, best[1])]; [rods[k].append(x[3]) for k, x in zip(K, L)]; told[f] = np.array([x[1] for x in L]).round().astype(int).tolist(), np.array([x[4] for x in L]).max(0).round(2).tolist()
        R[f] = [Slerp(K + [n], Ro.from_matrix([x[2][j] for x in L + L[:1]]))(np.arange(n + 1)).as_matrix() for j in range(3)]
    return [{f: [R[f][j][i] for j in range(3)] for f in FINGERS} for i in range(n + 1)], told
def hold(B, G, tools, tell=False, theta=THETA, along=ALONG, roll=ROLL, elbow=ELBOW, palm=PALM, wood=WOOD, pole=None, beside=()):
    """G: [frames, bones, 4, 4]; tools: {'l': [frames, 4, 4], 'r': ...}, +z along the wood towards the thumb"""
    G = G.copy()
    for s, PM in tools.items():
        sign = 1. if s == 'r' else -1.; ih, il, iu = (B.names.index(f'{b}_{s}') for b in ('hand', 'lowerarm', 'upperarm')); t = np.radians(np.broadcast_to(theta, len(G))); dhs = np.stack([-np.cos(t), 0 * t, np.sin(t)], 1); c = palm; bends, gaps = closing(B, s, dhs, c, sign, wood, beside) if np.ndim(theta) else (lambda x, g: ([x] * len(G), {k: (v[0].round().astype(int).tolist(), v[1]) for k, v in g.items()}))(*fingers(B, s, dhs[0], c, sign, wood, beside)); hand, fore, up = below(B, f'hand_{s}'), below(B, f'lowerarm_{s}', [f'hand_{s}']), below(B, f'upperarm_{s}', [f'lowerarm_{s}']); H0 = np.linalg.inv(B.rest[ih]); D = []
        for f_, (g, m) in enumerate(zip(G, PM)):
            dh, bend = dhs[f_], bends[f_]; R, W, E, S_ = g[ih, :3, :3].copy(), g[ih, :3, 3].copy(), g[il, :3, 3].copy(), g[iu, :3, 3].copy(); d = m[:3, 2]; R2 = turn(d, roll * sign) @ onto(R @ dh * sign, d) @ R; W2 = m[:3, 3] + along * d - R2 @ c * sign
            a, b = np.linalg.norm(E - S_), np.linalg.norm(W - E); v = W2 - S_; n = min(np.linalg.norm(v), (a + b) * .995); v = unit(v); x = (a * a - b * b + n * n) / (2 * n); h = np.sqrt(max(a * a - x * x, 0)); o = E - S_ if pole is None else pole[s][f_]; o = turn(v, elbow * sign) @ unit(o - (o @ v) * v); E2 = S_ + v * x + o * h
            g[up] = move(onto(E - S_, E2 - S_), S_, S_) @ g[up]; g[fore] = move(onto(W - E, W2 - E2), E, E2) @ g[fore]; F2 = np.eye(4); F2[:3, :3], F2[:3, 3] = R2, W2; g[hand] = F2 @ H0 @ B.rest[hand]           # the hand as at rest, open; then the fingers
            for f in FINGERS:
                P = [g[B.names.index(f'{f}_0{k}_{s}'), :3, 3].copy() for k in (1, 2, 3)]; q = P[0]
                for k in range(3): j = below(B, f'{f}_0{k + 1}_{s}', [f'{f}_0{k + 2}_{s}'] if k < 2 else []); Q = R2 @ bend[f][k] @ R2.T; g[j] = move(Q, P[k], q) @ g[j]; q = q + Q @ (P[k + 1] - P[k]) if k < 2 else q
            fa, X_ = unit(E2 - W2), R2 * sign; D.append((np.linalg.norm(W2 - W), np.linalg.norm(E2 - E), np.degrees(np.arcsin(fa @ X_[:, 2])), np.degrees(np.arctan2(fa @ X_[:, 1], fa @ X_[:, 0])), np.linalg.norm(W2 - S_) / (a + b)))
        if tell: D = np.array(D); print(s, 'wrist moves up to %.1f cm, elbow %.1f; hand bent sideways %.0f..%.0f degrees, up or down %.0f..%.0f; arm stretched to %.0f %%' % (D[:, 0].max(), D[:, 1].max(), D[:, 2].min(), D[:, 2].max(), D[:, 3].min(), D[:, 3].max(), D[:, 4].max() * 100), '| finger bends and gaps', gaps)
    return G
OAR = dict(theta=77., along=0., roll=0., elbow=0., palm=np.array([-7.9, 4.85, .2]), wood=2.2); AT = dict(l=5., r=42.5)          # the steersman's hands lie nearly square across the shaft, so many cm from its end, both thumbs towards the end
def oar(M):
    import rowbody; T = json.loads((M / 'retarget_Steersman_Steer_tools.json').read_text())['tools']['oar']; O = rowbody.matrices(dict(enumerate(T)), range(len(T))); F = O @ np.diag([1., -1, -1, 1]); R = {}
    for s, t in AT.items(): R[s] = F.copy(); R[s][:, :3, 3] = O[:, :3, 3] + t * O[:, :3, 2]
    return R
def steer(B, G, tools, tell=False, most=.95):
    """the steersman: Kelvin's arms are 3.5 cm shorter than the old figure's. When the oar swings away he leans after it from the waist, so that an arm that was overstretched uses `most` of its length and still opens and closes with the oar (a mere limit froze the elbow at one angle for two seconds); where the old arm was dead straight its elbow points nowhere, there the direction is carried over from the frames before and after (it jumped 9 cm). Head, hips, feet and oar stay as they were. Then the hands close round the shaft"""
    from scipy.optimize import minimize; from scipy.spatial.transform import Rotation as Ro; from scipy.ndimage import gaussian_filter1d
    G = G.copy(); n = B.names.index; back = [n(f'spine_0{k}') for k in (2, 3, 4, 5)]; neck = [n(b) for b in ('neck_01', 'neck_02', 'head')]; under = {b: below(B, B.names[b]) for b in back + neck}; t = np.radians(OAR['theta']); dh = np.array([-np.cos(t), 0, np.sin(t)]); W, A = {}, {}
    for s, m in tools.items(): sign = 1. if s == 'r' else -1.; h, l, u = n('hand_' + s), n('lowerarm_' + s), n('upperarm_' + s); W[s] = np.array([p[:3, 3] - onto(g[h, :3, :3] @ dh * sign, p[:3, 2]) @ g[h, :3, :3] @ OAR['palm'] * sign for g, p in zip(G, m)]); A[s] = np.linalg.norm(G[0, l, :3, 3] - G[0, u, :3, 3]) + np.linalg.norm(G[0, h, :3, 3] - G[0, l, :3, 3])
    def shoulder(g, v, s):                            # where the shoulder comes to: a quarter of the turn at each of four joints of the back
        P = [g[b, :3, 3] for b in back]; e = g[n('upperarm_' + s), :3, 3]; q = P[0]; R = np.eye(3); r = Ro.from_rotvec(np.radians(v) / 4).as_matrix()
        for a, b in zip(P, P[1:] + [e]): R = r @ R; q = q + R @ (b - a)
        return q
    def need(f, v): return np.array([np.linalg.norm(W[s][f] - shoulder(G[f], v, s)) / A[s] for s in 'lr'])
    U = np.array([need(f, np.zeros(3)) for f in range(len(G))]); lo, hi = U.min(0), U.max(0); goal = np.where(hi > most, lo + (U - lo) * (most - lo) / (hi - lo), U)
    V, v = [], np.zeros(3)
    for f in range(len(G) - 1): v = minimize(lambda v: 3e4 * (np.maximum(need(f, v) - goal[f], 0) ** 2).sum() + .02 * (v ** 2).sum(), v, method='BFGS').x; V.append(v)
    V = gaussian_filter1d(np.array(V), 3, axis=0, mode='wrap'); V = np.concatenate([V, V[:1]])
    for g, v in zip(G, V):
        r = Ro.from_rotvec(np.radians(v) / 4).as_matrix(); r_ = Ro.from_rotvec(-np.radians(v) / 3).as_matrix()
        for b in back: o = g[b, :3, 3].copy(); g[under[b]] = move(r, o, o) @ g[under[b]]
        for b in neck: o = g[b, :3, 3].copy(); g[under[b]] = move(r_, o, o) @ g[under[b]]
    if tell: a = np.linalg.norm(V, axis=1); print('he leans up to %.1f degrees (frame %d), least %.1f; fastest change %.2f a frame' % (a.max(), a.argmax(), a.min(), np.linalg.norm(np.diff(V, axis=0), axis=1).max()))
    pole = {}
    for s in tools:
        S_ = G[:, n('upperarm_' + s), :3, 3]; o = G[:, n('lowerarm_' + s), :3, 3] - S_; v = W[s] - S_; v /= np.linalg.norm(v, axis=1)[:, None]; perp = lambda x: x - (x * v).sum(1)[:, None] * v; o = perp(o); a = perp(np.tile([0., 0, -1], (len(v), 1))); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(v, a); z = ((o * a).sum(1) + 1j * (o * b).sum(1)); z = (z * np.abs(z))[:-1]; z = gaussian_filter1d(z.real, 12, mode='wrap') + 1j * gaussian_filter1d(z.imag, 12, mode='wrap'); z = np.r_[z, z[:1]]; z /= np.abs(z); pole[s] = z.real[:, None] * a + z.imag[:, None] * b
    return hold(B, G, tools, tell, pole=pole, **OAR)
BAR = dict(along=0., roll=0., elbow=0., palm=np.array([.83, 4.35, .2]), wood=1.68); SHAFT = dict(along=0., roll=0., elbow=0., palm=np.array([1.23, 4.42, .2]), wood=1.79); LOW = 59.          # the rowers: the upper hand lies over the grip bar with the shaft between the fingers, the lower one round the shaft LOW cm down, both thumbs to the outside and up; the place in the palm is counted from the knuckles, Bo's are 2 cm nearer to the wrist than Kelvin's
def paddle(M):
    """the paddle in the axes of boat/paddle.py: x across blade and grip bar, y through them, z to the tip. In the motion's own axes the bar lies along y, exactly in his fingers, and the blade stands across the pull (turning it by hand put the bar 37 degrees askew)"""
    import rowbody; T = json.loads((M / 'retarget_Rower_Row_tools.json').read_text())['tools']['paddle']; return rowbody.matrices(dict(enumerate(T)), range(len(T))) @ np.array([[0, -1., 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
UPRIGHT = dict(Bo=4.)          # degrees a rower sits more upright than the old figure, all through the stroke: Bo is so broad that hat, upper hand and grip bar met at the catch
def upright(B, G, deg):
    G = G.copy(); t = np.radians(deg) / 4; r = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    for b in [B.names.index(f'spine_0{k}') for k in (2, 3, 4, 5)]:
        j = below(B, B.names[b])
        for g in G: o = g[b, :3, 3].copy(); g[j] = move(r, o, o) @ g[j]
    return G
def row(B, G, P, tell=False, bar=BAR, shaft=SHAFT, low=LOW):
    """the rowers' hands on the real paddle: in the old motion palm and fingers sank 1.5 cm into the wood. The paddle does not move; starboard, port is its mirror picture"""
    G = upright(B, G, UPRIGHT[B.who]) if B.who in UPRIGHT else G; knuckles = lambda s, sign: np.mean([(np.linalg.inv(B.rest[B.names.index('hand_' + s)]) @ B.rest[B.names.index(f'{f}_01_{s}')])[0, 3] * sign for f in FINGERS[:4]]); bar, shaft = ({**q, 'palm': q['palm'] + [knuckles(s, sign), 0, 0]} for q, s, sign in ((bar, 'l', -1), (shaft, 'r', 1)))
    up, dn = P @ np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.]]), P @ np.diag([1., -1, -1, 1]); dn[:, :3, 3] = P[:, :3, 3] + low * P[:, :3, 2]; hand = lambda s, sign: G[:, B.names.index('hand_' + s), :3, :3] * sign
    def tilt(X, d): q = np.einsum('nji,nj->ni', X, d); return np.degrees(np.arctan2(q[:, 2], -q[:, 0]))          # the angle between hand and wood stays as he moved it: the hand swings on the paddle in every stroke
    tu, td = tilt(hand('l', -1), up[:, :3, 2]), tilt(hand('r', 1), dn[:, :3, 2]); beside, k = [], np.linspace(1.7, 9, 16)[:, None]
    for X, t, m, p in zip(hand('l', -1), np.radians(tu), up, P): q = (onto(X @ [-np.cos(t), 0, np.sin(t)], m[:3, 2]) @ X).T @ p[:3, 2]; beside.append([(bar['palm'] + k * q, 1.62)])          # the shaft under the bar, in the hand's axes
    td = np.where(td > 95, 95 + (td - 95) * .4, td)          # beyond that little finger and thumb do not reach round the shaft any more
    tell and print('hand on the bar at %.0f..%.0f degrees, on the shaft %.0f..%.0f' % (tu.min(), tu.max(), td.min(), td.max())); return hold(B, hold(B, G, dict(l=up), tell, theta=tu, beside=beside, **bar), dict(r=dn), tell, theta=td, **shaft)
def steady(B, G):
    """CHECK: does any arm bone jump? For elbow, wrist, and the turn of the wrist against the forearm: the sharpest change from one frame to the next against the usual one. A jump shows as many times the usual (the steersman's elbow once: 9.6 cm against .05)"""
    n = B.names.index; R = {}
    for s in 'lr':
        E, H = G[:-1, n('lowerarm_' + s)], G[:-1, n('hand_' + s)]; Q = np.einsum('nji,njk->nik', E[:, :3, :3], H[:, :3, :3]); d = np.einsum('nji,njk->nik', Q, np.roll(Q, -1, 0)); a = np.degrees(np.arccos(np.clip((np.trace(d, axis1=1, axis2=2) - 1) / 2, -1, 1)))
        for k, x in (('elbow cm', E[:, :3, 3]), ('wrist cm', H[:, :3, 3])): c = np.linalg.norm(np.roll(x, 1, 0) + np.roll(x, -1, 0) - 2 * x, axis=1); R[f'{k} {s}'] = c.max().round(2), int(c.argmax()), np.median(c).round(2)
        R[f'wrist turn deg {s}'] = a.max().round(2), int(a.argmax()), np.median(a).round(2)
    return R
def sticks(M): import rowbody; T = json.loads((M / 'retarget_Drummer_Drum_tools.json').read_text())['tools']; return {k[-1].lower(): rowbody.matrices(dict(enumerate(v)), range(len(v))) for k, v in T.items()}
if __name__ == '__main__':
    import rowbody; B = rowbody.Body(sys.argv[1]); DR = 'steer' not in sys.argv; J = B.clip('Drum' if DR else 'Steer', tilt=False, grip=False); PM = sticks(rowbody.M) if DR else oar(rowbody.M); wood = WOOD if DR else OAR['wood']; G = np.array(hold(B, J, PM, True) if DR else steer(B, J, PM, True)); main = np.array(B.names)[B.i[np.arange(len(B.v)), B.w.argmax(1)]]
    print('sharpest change, at frame, usual:', {k: tuple(float(x) for x in v) for k, v in steady(B, G).items()})
    for s in 'rl':                                    # CHECK on his real skin: how deep the wood is in the hand, how much of the hand touches it, and that it stays so in every frame
        for f in (0, 20): p = B.skin(G[f]); m = PM[s][f]; k = np.array([b.endswith('_' + s) and b.startswith(('hand', 'thumb', *FINGERS)) for b in main]); q = p[k] - m[:3, 3]; t = q @ m[:3, 2]; d = np.linalg.norm(q - t[:, None] * m[:3, 2], axis=1) - wood; ok = (t > (0 if DR else -12)) & (t < (40 if DR else AT[s])); w = main[k][ok]; d = d[ok]; print(s, 'frame', f, 'deepest', {str(x): round(float(d[w == x].min()), 2) for x in sorted(set(w), key=lambda x: d[w == x].min())[:5]}, '| points touching (.15 cm)', int((np.abs(d) < .15).sum()), 'inside by more', int((d < -.15).sum()), '| along the wood', t[ok][d < .3].min().round(1), 'to', t[ok][d < .3].max().round(1))
