"""cheers.py: the crew's joy after a win, each man his own (29 Dec; the owner: "more lively and more variation"). Every one begins and ends in the approved loop's own picture k0 (the catch; the steersman: picture 0), where the game changes robes.
  ~/.local/opt/hunyuan3d/env/bin/python clothes/cheers.py [spear wave roar pump sticks fist]     -> metahuman/out/<who>_cheer_<style>.npz: bones and tools, UP frames up, LOOP + 1 of the loop, DOWN + 1 down, 24 a second; prints what could be wrong. cheers_look.py shows it, row_sim.py --win <style> runs the robe over it
All is written for a man who paddles to starboard (his right is outboard); port is the mirror picture. Axes: x his left, y ahead, z up, cm, seat = 0."""
import sys; from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation as Ro
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE)]
import grip, rowbody; from grip import below, move, onto, turn, unit
M = rowbody.M; UP, LOOP, DOWN = 18, 60, 20; SG = dict(l=1., r=-1.); BEAT = 12          # LOOP: five beats of half a second
WHO = dict(pump=('Kelvin', 'Row'), spear=('Bo', 'Row'), wave=('Bo', 'Row'), roar=('Kelvin', 'Row'), sticks=('Kelvin', 'Drum'), fist=('Kelvin', 'Steer'))          # Seat0 starboard, Seat1 port, Seat2 starboard, Seat3 port, drummer, steersman
ease = lambda t: (lambda q: q * q * q * (q * (6 * q - 15) + 10))(np.clip(t, 0, 1))


def local(B, G): return np.array([G[i] if p < 0 else np.linalg.inv(G[p]) @ G[i] for i, p in enumerate(B.parent)])
def world(B, L):
    G, done = L.copy(), set()
    while len(done) < len(L):
        for i, p in enumerate(B.parent):
            if i not in done and (p < 0 or p in done): G[i] = G[p] @ L[i] if p >= 0 else L[i]; done.add(i)
    return G
def mix(a, b, t):
    """poses from bone to parent: a towards b by t (a number, or one for each bone)"""
    t = np.broadcast_to(t, len(a)); A = Ro.from_matrix(a[:, :3, :3]); o = a.copy(); o[:, :3, :3] = (A * Ro.from_rotvec((A.inv() * Ro.from_matrix(b[:, :3, :3])).as_rotvec() * t[:, None])).as_matrix(); o[:, :3, 3] += (b[:, :3, 3] - a[:, :3, 3]) * t[:, None]; return o
def keys(K, n=LOOP):
    """a value through {frame: value}, round and round, still at each peak"""
    f = sorted(K); v = np.array([K[k] for k in f], float); x = np.concatenate([np.array(f) + n * i for i in (-1, 0, 1)]); q = PchipInterpolator(x, np.concatenate([v] * 3)); return lambda t: gaussian_filter1d(q(np.arange(n)), .8, axis=0, mode='wrap')[t]
def basis(u, n): return np.stack([u, n, np.cross(u, n)], 1)


GRIP = dict(spear=('l', np.array([-.36, 0, .933]), 34.))          # he lets the end bar go and takes the shaft, thumb to the blade, so many cm below the bar: only so does a raised fist hold it upright
class Man:
    def __init__(s, who, clip, style=''):
        B = s.B = rowbody.Body(who); G = B.clip(clip)[:-1]; s.n = n = B.names.index; s.clip = clip; s.k0 = 0 if clip == 'Steer' else int(G[:, n('hand_r'), 2, 3].argmax()); s.g0 = G[s.k0]; s.L0 = local(B, s.g0); s.up = local(B, B.rest)
        s.tools = dict(p=grip.paddle(M)[:-1][s.k0]) if clip == 'Row' else {x: v[:-1][s.k0] for x, v in grip.sticks(M).items()} if clip == 'Drum' else dict(o=grip.oar(M)['l'][s.k0])
        for i, b in enumerate(B.names):          # hips and legs stay as they are
            if b.startswith(('root', 'pelvis', 'thigh', 'calf', 'foot', 'ball') + (('spine', 'clavicle_l', 'upperarm_l', 'upperarm_correctiveRoot_l', 'lowerarm_l') if clip == 'Steer' else ())): s.up[i] = s.L0[i]
        s.sub = {b: below(B, b) for b in B.names}; s.R = {}; s.fist = {x: np.linalg.inv(s.g0[n('hand_' + x)]) @ s.g0[s.sub['hand_' + x]] for x in 'lr'}
        if clip == 'Steer': d = B.clip('Drum')[0]; s.fist['r'] = np.linalg.inv(d[n('hand_r')]) @ d[s.sub['hand_r']]
        for x in 'lr':
            r = B.rest; S, E, W = (r[n(f'{b}_{x}'), :3, 3] for b in ('upperarm', 'lowerarm', 'hand')); u, f = unit(E - S), unit(W - E); h = unit(np.cross(u, f)); s.R[x] = dict(S=S, E=E, W=W, u=basis(u, h), f=basis(f, h), a=np.linalg.norm(E - S), b=np.linalg.norm(W - E), up=below(B, f'upperarm_{x}', [f'lowerarm_{x}']), fore=below(B, f'lowerarm_{x}', [f'hand_{x}']), hand=below(B, f'hand_{x}'))
        i0 = {x: np.linalg.inv(s.g0[n('hand_' + x)]) for x in 'lr'}; s.H = {x: i0[x] @ s.tools[t] for x, t in dict(l='p' if clip == 'Row' else 'o' if clip == 'Steer' else 'l', r='p' if clip == 'Row' else 'r').items() if t in s.tools}; s.H0 = dict(s.H)          # the tool in the hand's own axes
        if style in GRIP: x, w, far = GRIP[style]; h = s.H[x]; w = unit(w) * -SG[x]; T = np.eye(4); T[:3, :3] = onto(h[:3, 2], w) @ h[:3, :3]; T[:3, 3] = np.array([-6.2, 4.4, .2]) * -SG[x] - w * far; s.H[x] = T
    def bend(s, g, b, R):
        j = s.sub[b]; o = g[s.n(b), :3, 3].copy(); g[j] = move(R, o, o) @ g[j]
    def torso(s, back=0, twist=0, side=0, nod=0, look=0, roll=0, hop=0, l=0, r=0):
        """back: chest leans back; twist: his left shoulder forward; side: he leans to his left; nod: face up; look: to his left; roll: head to his left; hop: off the bench (standing: knees); l, r: shoulders lifted. Degrees, cm"""
        g = world(s.B, s.up); X, Y, Z = np.eye(3)
        for k in (2, 3, 4, 5): s.bend(g, f'spine_0{k}', turn(Z, twist / 4) @ turn(Y, side / 4) @ turn(X, back / 4))
        for b, w in (('neck_01', .3), ('neck_02', .3), ('head', .4)): s.bend(g, b, turn(Z, -look * w) @ turn(Y, roll * w) @ turn(X, nod * w))
        for x, a in (('l', l), ('r', r)): C = (g[s.n('spine_05')] @ s.B.back[s.n('spine_05')])[:3, :3]; s.bend(g, f'clavicle_{x}', turn(C @ Y, -SG[x] * a))
        if hop:
            foot = {x: g[s.n('foot_' + x)].copy() for x in 'lr'}; g[:, 2, 3] += hop
            for x in 'lr':          # feet stay, the knee gives way in the plane it bends in
                t, c, f = (s.n(f'{b}_{x}') for b in ('thigh', 'calf', 'foot')); S, K, F = g[t, :3, 3].copy(), g[c, :3, 3].copy(), g[f, :3, 3].copy(); a, b = np.linalg.norm(K - S), np.linalg.norm(F - K); v = foot[x][:3, 3] - S; d = min(np.linalg.norm(v), (a + b) * .999); u = unit(v); q = (a * a - b * b + d * d) / (2 * d); o = K - S; o = unit(o - (o @ u) * u); E = S + u * q + o * np.sqrt(max(a * a - q * q, 0))
                th, ca, fo = [j for j in s.sub[f'thigh_{x}'] if j not in s.sub[f'calf_{x}']], [j for j in s.sub[f'calf_{x}'] if j not in s.sub[f'foot_{x}']], s.sub[f'foot_{x}']; g[th] = move(onto(K - S, E - S), S, S) @ g[th]; g[ca] = move(onto(F - K, foot[x][:3, 3] - E), K, E) @ g[ca]; g[fo] = foot[x] @ np.linalg.inv(g[f]) @ g[fo]
        return g
    def elbow(s, g, x, W, pole, most=.985):
        q = s.R[x]; S = g[s.n('upperarm_' + x), :3, 3].copy(); v = W - S; d = min(np.linalg.norm(v), (q['a'] + q['b']) * most); u = unit(v); m = (q['a'] ** 2 - q['b'] ** 2 + d * d) / (2 * d); o = unit(pole - (pole @ u) * u); return S, S + u * m + o * np.sqrt(max(q['a'] ** 2 - m * m, 0)), S + u * d, o
    def wrist(s, x, E, W, o, F):
        """how the hand F sits on the forearm: bent sideways, bent up or down, turned about the forearm (0: thumb on the biceps' side)"""
        X = F[:3, :3] * (-SG[x]); a = unit(E - W); side = np.degrees(np.arcsin(np.clip(a @ X[:, 2], -1, 1))); flat = np.degrees(np.arctan2(a @ X[:, 1], a @ X[:, 0])); th = X[:, 2] - (X[:, 2] @ a) * a; ref = -o + (o @ a) * a; th, ref = unit(th), unit(ref); return side, flat, np.degrees(np.arctan2(np.cross(ref, th) @ -a, ref @ th)) * -SG[x]
    def put(s, g, x, E, W, o, F, open_, spread=1.):
        """the arm set anew from the resting body, so nothing is twisted that need not be; the turn of the hand spreads along the forearm. open_: 0 the fingers as they hold the wood, 1 as they rest"""
        q, r = s.R[x], s.B.rest; S = g[s.n('upperarm_' + x), :3, 3].copy(); u, f = unit(E - S), unit(W - E); h = unit(np.cross(u, -o)); Ru = basis(u, h) @ q['u'].T; hf = unit(h - (h @ f) * f); Rf = basis(f, hf) @ q['f'].T; g[q['up']] = move(Ru, q['S'], S) @ r[q['up']]; g[q['fore']] = move(Rf, q['E'], E) @ r[q['fore']]
        ih = s.n('hand_' + x); D = F[:3, :3] @ (Rf @ r[ih, :3, :3]).T; v = Ro.from_matrix(D).as_quat(); a = np.degrees(2 * np.arctan2(v[:3] @ f, v[3])); a = (a + 180) % 360 - 180
        for b, w in ((f'lowerarm_twist_01_{x}', .75), (f'lowerarm_twist_02_{x}', .4)): s.bend(g, b, turn(f, a * w * spread))
        if open_ <= 0: g[q['hand']] = F @ s.fist[x]
        else:
            L = {j: (np.linalg.inv(s.g0[s.B.parent[j]]) @ s.g0[j], np.linalg.inv(r[s.B.parent[j]]) @ r[j]) for j in q['hand'] if j != ih}; j = list(L); m = mix(np.array([L[k][0] for k in j]), np.array([L[k][1] for k in j]), open_); L = dict(zip(j, m)); g[ih] = F; todo = list(j)
            while todo:
                for k in list(todo):
                    if s.B.parent[k] not in todo: g[k] = g[s.B.parent[k]] @ L[k]; todo.remove(k)
        return a
    def pin(s, g, x, F):
        """the hand brought to F with the least change: for a hand that keeps its hold on something"""
        iu, il, ih = (s.n(f'{b}_{x}') for b in ('upperarm', 'lowerarm', 'hand')); S, E0, W0 = (g[i, :3, 3].copy() for i in (iu, il, ih)); _, E, W, o = s.elbow(g, x, F[:3, 3], E0 - S); q = s.R[x]; g[q['up']] = move(onto(E0 - S, E - S), S, S) @ g[q['up']]; g[q['fore']] = move(onto(W0 - E0, W - E), E0, E) @ g[q['fore']]; g[q['hand']] = F @ np.linalg.inv(s.g0[ih]) @ s.g0[q['hand']]; return E, W, o
    def rolls(s, g, x):
        """how upper arm and forearm of the stroke's picture are turned about themselves against an arm set anew"""
        r = []
        for b, c in (('upperarm', 'lowerarm'), ('lowerarm', 'hand')): i, j = s.n(f'{b}_{x}'), s.n(f'{c}_{x}'); u = unit(s.g0[j, :3, 3] - s.g0[i, :3, 3]); v = Ro.from_matrix(s.g0[i, :3, :3] @ g[i, :3, :3].T).as_quat(); a = np.degrees(2 * np.arctan2(v[:3] @ u, v[3])); r.append((a + 180) % 360 - 180)
        return r


def hold_way(s, x, E, W, o, want, last, wide=20.):
    """the hand that keeps a tool and points it along want: as near as a wrist can. last: the turn vector of the frame before"""
    z = s.H[x][:3, 2]; w = unit(want)
    def cost(v): R = Ro.from_rotvec(v).as_matrix(); F = np.eye(4); F[:3, :3] = R; a, b, c = s.wrist(x, E, W, o, F); return (a / 16) ** 2 + (b / 26) ** 2 + (max(abs(c) - 45, 0) / 18) ** 2 + (c / 90) ** 2 + (np.degrees(np.arccos(np.clip(R @ z @ w, -1, 1))) / wide) ** 2
    starts = [last] if last is not None else [Ro.from_matrix(turn(w, a) @ onto(z, w)).as_rotvec() for a in range(0, 360, 30)]; r = min((minimize(cost, v, method='Nelder-Mead', options=dict(xatol=1e-4, fatol=1e-5, maxiter=900, initial_simplex=v + np.r_[np.zeros((1, 3)), .15 * np.eye(3)])) for v in starts), key=lambda t: t.fun); return r.x, r.fun
def free(x, E, W, o, c, wag):
    """a free hand: turned c degrees on the forearm (0: thumb on the biceps' side, + palm down, - palm up; a man can do 80 each way), bent wag degrees towards the thumb"""
    X = unit(E - W); Z = turn(-X, -SG[x] * c) @ unit(-o + (o @ X) * X); Y = np.cross(Z, X) * -SG[x]; R = np.stack([X, Y, Z], 1); F = np.eye(4); F[:3, :3] = turn(Y, wag) @ R * -SG[x]; F[:3, 3] = W; return F


# ---- what each man does in the loop: {frame: value} for the body; for each hand its place from the shoulder joint (outward, ahead, up) in the chest's axes, where the elbow points, and the tool's way or the palm's
def K(**k): return k
STYLE = dict(
    # paddle upright in the inner hand like a spear: two thrusts, two punches of the other fist, then both together
    spear=dict(body=K(back={0: 1, 5: 9, 12: 2, 17: 10, 24: 1, 30: 7, 36: 1, 42: 7, 48: -3, 54: 12}, twist={0: -4, 5: 9, 12: -2, 17: 11, 24: 5, 30: -13, 36: 3, 42: -14, 48: 0, 54: 0}, side={0: 3, 5: -5, 12: 3, 17: -6, 24: 0, 30: 6, 36: 0, 42: 6, 48: 0, 54: 0}, nod={0: 8, 5: 14, 12: 8, 17: 15, 24: 8, 36: 9, 48: 4, 54: 20}, look={0: 6, 17: -4, 36: 14, 54: 0}, roll={0: 4, 17: -5, 36: 5, 54: 0}, hop={0: 0, 5: 2, 12: 0, 17: 2.2, 24: 0, 30: 1.4, 36: 0, 42: 1.4, 48: 0, 54: 3.2}),
        l=K(at={0: (9, 29, 14), 5: (7, 28, 43), 12: (10, 29, 15), 17: (8, 27, 44), 24: (12, 29, 24), 36: (13, 29, 26), 48: (9, 30, 13), 54: (9, 26, 45)}, pole={0: (1, .4, -.5)}, way={0: (.05, .15, 1), 5: (.05, -.25, 1), 12: (0, .12, 1), 17: (.10, -.28, 1), 24: (.14, 0, 1), 36: (.05, 0, 1), 48: (0, .16, 1), 54: (.08, -.28, 1)}),
        r=K(at={0: (13, 21, 1), 12: (13, 20, -1), 24: (12, 17, -4), 30: (7, 23, 43), 36: (12, 18, -2), 42: (8, 21, 44), 48: (12, 18, -5), 54: (14, 13, 46)}, pole={0: (1, -.1, -.8), 24: (1, -.2, -.9), 30: (1, .1, -.3), 36: (1, -.2, -.8), 42: (1, .1, -.3), 48: (1, -.2, -.9), 54: (1, .1, -.3)}, turn={0: -50, 30: -15, 36: -50, 42: -15, 48: -55, 54: -10}, open={0: 0})),
    # the paddle on his lap in the outer hand, the inner arm waves wide to the people on the bank, the whole back goes along
    wave=dict(body=K(back={0: 4, 10: 7, 20: 3, 30: 8, 40: 3, 50: 7}, twist={0: -13, 30: -17}, side={0: 9, 10: -5, 20: 10, 30: -6, 40: 9, 50: -5}, nod={0: 8, 10: 12, 20: 8, 30: 13, 40: 7, 50: 12}, look={0: 24, 30: 30}, roll={0: -6, 10: 5, 20: -7, 30: 5, 40: -6, 50: 5}, hop={0: 0, 10: 1.6, 20: 0, 30: 2, 40: 0, 50: 1.6}),
        l=K(at={0: (35, 8, 31), 10: (3, 14, 48), 20: (37, 7, 28), 30: (0, 13, 48), 40: (36, 9, 30), 50: (4, 14, 48)}, pole={0: (.7, .1, -1), 10: (1, .2, -.2), 20: (.7, .1, -1), 30: (1, .2, -.2), 40: (.7, .1, -1), 50: (1, .2, -.2)}, turn={0: 25, 10: 5, 20: 25, 30: 0, 40: 25, 50: 5}, wag={3: 14, 13: -16, 23: 14, 33: -16, 43: 14, 53: -16}, open={0: 1}),
        r=K(at={0: (10, 25, -31), 10: (10, 25, -28), 20: (10, 25, -31), 30: (10, 25, -27), 40: (10, 25, -31), 50: (10, 25, -28)}, pole={0: (1, -.7, .1)}, way={0: (1, -.05, .05), 10: (1, -.05, .14), 20: (1, -.05, .05), 30: (1, -.05, .16), 40: (1, -.05, .05), 50: (1, -.05, .14)})),
    # both arms thrown up and wide, he roars at the sky and shakes them; then he yanks them down, and again
    roar=dict(body=K(back={0: 13, 5: 11, 10: 14, 15: 12, 24: -7, 34: 15, 39: 12, 44: 15, 52: -5}, twist={0: 4, 10: -5, 24: 0, 34: 6, 44: -6, 52: 0}, side={0: 4, 7: -4, 14: 4, 24: 0, 34: -4, 41: 4, 52: 0}, nod={0: 22, 14: 20, 24: -2, 34: 24, 44: 20, 52: 0}, look={0: 8, 10: -8, 24: 0, 34: 10, 44: -8, 52: 0}, roll={0: 0}, hop={0: 3, 14: 2.4, 24: 0, 34: 3.4, 44: 2.4, 52: 0}),
        l=K(at={0: (25, 11, 41), 4: (22, 13, 43), 8: (26, 10, 40), 12: (22, 13, 43), 16: (25, 12, 40), 24: (10, 22, -3), 34: (26, 9, 41), 38: (22, 12, 43), 42: (26, 10, 40), 46: (23, 13, 41), 52: (10, 22, -2)}, pole={0: (1, .2, -.6), 24: (1, -.5, -.7), 34: (1, .2, -.6), 46: (1, .1, -.6), 52: (1, -.5, -.7)}, turn={0: -10, 24: -60, 34: -10, 46: -10, 52: -60}, open={0: 0}),
        r=K(at={0: (24, 15, 40), 4: (21, 17, 42), 8: (25, 14, 39), 12: (21, 17, 42), 16: (24, 16, 39), 24: (17, 34, -9), 34: (25, 13, 40), 38: (21, 16, 42), 42: (25, 14, 39), 46: (22, 17, 40), 52: (17, 34, -8)}, pole={0: (1, .2, -.6), 24: (1, -.3, -.7), 34: (1, .2, -.6), 46: (1, .1, -.6), 52: (1, -.3, -.7)}, way={0: (.9, .15, -.25), 4: (.9, .1, -.1), 8: (.9, .15, -.3), 12: (.9, .1, -.1), 16: (.9, .2, -.25), 24: (.9, .45, .0), 34: (.9, .15, -.25), 38: (.9, .1, -.1), 42: (.9, .15, -.3), 46: (.9, .2, -.2), 52: (.9, .45, .0)})),
    # the drummer: four times the sticks clack together above his face, then arms wide
    sticks=dict(body=K(back={0: 3, 6: 7, 12: 3, 18: 7, 24: 3, 30: 7, 36: 3, 44: 13, 50: 11}, twist={0: 7, 12: -7, 24: 8, 36: -8, 48: 0}, side={0: -5, 12: 5, 24: -5, 36: 5, 48: 0}, nod={0: 12, 12: 12, 24: 12, 36: 12, 46: 20}, look={0: 10, 12: -10, 24: 10, 36: -10, 48: 0}, roll={0: -5, 12: 5, 24: -5, 36: 5, 48: 0}, hop={0: 0, 6: 2, 12: 0, 18: 2, 24: 0, 30: 2, 36: 0, 44: 3, 52: 1.5}),
        l=K(at={0: (-5, 30, 30), 6: (15, 22, 38), 12: (-5, 30, 31), 18: (15, 22, 38), 24: (-5, 30, 30), 30: (15, 22, 38), 36: (-5, 30, 31), 44: (28, 8, 40), 48: (24, 10, 42), 52: (28, 8, 39)}, pole={0: (1, .1, -.6)}, way={0: (-.6, .25, 1), 6: (.1, .1, 1), 12: (-.6, .25, 1), 18: (.1, .1, 1), 24: (-.6, .25, 1), 30: (.1, .1, 1), 36: (-.6, .25, 1), 44: (.45, 0, 1), 48: (.3, 0, 1), 52: (.45, 0, 1)}),
        r=K(at={0: (-5, 26, 32), 6: (15, 22, 38), 12: (-5, 26, 33), 18: (15, 22, 38), 24: (-5, 26, 32), 30: (15, 22, 38), 36: (-5, 26, 33), 44: (28, 8, 40), 48: (24, 10, 42), 52: (28, 8, 39)}, pole={0: (1, .1, -.6)}, way={0: (-.6, .25, 1), 6: (.1, .1, 1), 12: (-.6, .25, 1), 18: (.1, .1, 1), 24: (-.6, .25, 1), 30: (.1, .1, 1), 36: (-.6, .25, 1), 44: (.45, 0, 1), 48: (.3, 0, 1), 52: (.45, 0, 1)})),
    # the steersman: one hand stays on the oar, the other fist goes up, his knees go along; then he circles it over his head
    fist=dict(body=K(back={0: 1, 6: 6, 12: 0, 18: 7, 24: 0, 32: 8, 42: 7, 52: 6}, twist={0: 6, 6: -5, 12: 6, 18: -6, 24: 5, 36: -4, 48: -4}, side={0: -3, 6: 4, 12: -3, 18: 4, 24: -3, 36: 3, 48: 2}, nod={0: 8, 6: 14, 12: 7, 18: 15, 24: 7, 36: 16, 50: 14}, look={0: 0, 18: -8, 36: 8, 50: 4}, roll={0: 3, 18: -3, 36: 4}, hop={0: -6, 6: -.4, 12: -6.5, 18: -.4, 24: -7, 32: -.6, 39: -3, 46: -.6, 53: -3}),
        l=None,
        r=K(at={0: (16, 24, 6), 6: (7, 13, 50), 12: (16, 24, 5), 18: (8, 11, 50), 24: (16, 25, 3), 32: (6, 20, 47), 37: (22, 10, 44), 42: (10, -1, 49), 46: (-1, 12, 49), 50: (12, 21, 45), 55: (20, 13, 32)}, pole={0: (1, -.4, -.8), 6: (1, .2, -.3), 12: (1, -.4, -.8), 18: (1, .2, -.3), 24: (1, -.4, -.8), 32: (1, .2, -.3), 50: (1, .2, -.3)}, turn={0: -55, 6: -15, 12: -55, 18: -15, 24: -55, 32: -15, 50: -15}, open={0: 0})))
PUMP = dict(body=K(back={0: 4, 6: 10, 12: 2, 18: 10, 24: 3, 30: 10, 36: 1, 43: 12, 52: 10}, twist={0: 9, 12: -10, 24: 10, 36: -10, 48: 0}, side={0: 6, 6: -2, 12: -7, 18: 2, 24: 7, 30: -2, 36: -7, 48: 0}, nod={0: 9, 6: 16, 12: 9, 18: 16, 24: 9, 30: 16, 36: 8, 43: 20, 52: 18}, look={0: -4, 12: 6, 24: -4, 36: 6, 48: 0}, roll={0: 4, 12: -5, 24: 5, 36: -5, 48: 0}, hop={0: 0, 6: 2.6, 12: 0, 18: 2.6, 24: 0, 30: 2.6, 36: 0, 43: 3.2, 52: 2}),
    mid=K(at={0: (3, 27, 37), 6: (0, 22, 57), 12: (-4, 27, 37), 18: (0, 22, 57), 24: (4, 27, 37), 30: (0, 22, 57), 36: (-4, 27, 36), 43: (0, 21, 58), 47: (0, 22, 55), 51: (0, 21, 58), 55: (0, 23, 54)}, tilt={0: 9, 6: 2, 12: -10, 18: -2, 24: 10, 30: 2, 36: -9, 43: 8, 47: -8, 51: 8, 55: -5}, yaw={0: 5, 12: -6, 24: 6, 36: -6, 48: 0}))          # the paddle crosswise in both hands: four pumps, he sways to and fro, then he shakes it high up. mid: the middle between his hands from the middle of the shoulders
MIDWAY = dict(spear=dict(at=.52, l=K(at=(16, 33, 14), pole=(1, .1, -.6), way=(-1, .55, .15)), r=K(at=(16, 22, -8), pole=(1, -.4, -.8), turn=-20, open=.5)))          # the paddle swings up round the outboard side, not through him


def pose(s, body, arms, last):
    """one picture: body numbers, {hand: at, pole, way or palm, open}. Returns bones, tools, wrists"""
    g = s.torso(**body); C = (g[s.n('spine_05')] @ s.B.back[s.n('spine_05')])[:3, :3]; told, T = {}, {}
    for x in 'lr':
        a = arms.get(x)
        if a is None:          # this hand stays where it was, on the oar
            F = s.g0[s.n('hand_' + x)]; E, W, o = s.pin(g, x, F); told[x] = (*s.wrist(x, E, W, o, F), np.linalg.norm(F[:3, 3] - W)); continue
        flip = np.array([SG[x], 1, 1]); S = g[s.n('upperarm_' + x), :3, 3]; S, E, W, o = s.elbow(g, x, S + C @ (np.array(a['at']) * flip), C @ (np.array(a['pole']) * flip))
        if 'way' in a:
            v, c = hold_way(s, x, E, W, o, C @ (np.array(a['way']) * flip), last.get(x)); last[x] = v; F = np.eye(4); F[:3, :3] = Ro.from_rotvec(v).as_matrix(); F[:3, 3] = W
        else: F = free(x, E, W, o, float(a['turn']), float(a.get('wag', 0)))
        t = s.put(g, x, E, W, o, F, a.get('open', 0)); told[x] = (*s.wrist(x, E, W, o, F), t)
    return g, told
def tools_of(s, style, g, q=1.):
    """q: 0 the hand holds as in the stroke, 1 as in the loop"""
    if s.clip == 'Steer': return [s.tools['o']]
    if s.clip == 'Drum': return [g[s.n('hand_' + x)] @ s.H[x] for x in 'lr']
    x = 'l' if style == 'spear' else 'r'; return [g[s.n('hand_' + x)] @ mix(s.H0[x][None], s.H[x][None], q)[0]]
def make(style):
    who, clip = WHO[style]; s = Man(who, clip, style); Q = STYLE[style]; f = np.arange(LOOP); body = {k: keys(v)(f) for k, v in Q['body'].items()}; arms = {x: None if Q[x] is None else {k: keys(v)(f) for k, v in Q[x].items()} for x in 'lr'}
    for x in 'lr':          # a raised arm takes the shoulder with it
        body[x] = np.full(LOOP, 2.) if arms[x] is None else 3 + 15 * np.clip(gaussian_filter1d(arms[x]['at'][:, 2], 1., mode='wrap') / 45, 0, 1) ** 1.3
    at = lambda i: ({k: float(v[i]) for k, v in body.items()}, {x: None if a is None else {k: v[i] for k, v in a.items()} for x, a in arms.items()}); last = {}
    for i in range(LOOP): pose(s, *at(i), last)          # once round, so that the second round closes
    L, told = [], []
    for i in range(LOOP): g, t = pose(s, *at(i), last); L.append(local(s.B, g)); told.append(t)
    L = np.array(L); top = L[0]; n = len(top); mid = None
    if style in MIDWAY:
        m = MIDWAY[style]; b = {k: float(v[0]) * m['at'] for k, v in body.items()}; g, _ = pose(s, b, {x: m[x] for x in 'lr'}, {}); mid = local(s.B, g)
    first = np.array([0 if b.startswith(('spine', 'pelvis', 'neck', 'head')) else .10 if b.startswith('clavicle') else .14 for b in s.B.names])          # the back begins, the arms follow
    def way(t):          # 0 the stroke's picture, 1 the loop's first
        q = ease((t - first * .8) / (1 - first * .8))
        if mid is None: return mix(s.L0, top, q)
        c = MIDWAY[style]['at']; return mix(s.L0, mid, q / c) if t < c else mix(mid, top, (q - c) / (1 - c))
    def ride(k):          # smoothed, or the corner midway shows
        P = np.array([mix(s.L0, s.L0, 0) if t <= 0 else np.where((ease((t - first * .8) / (1 - first * .8)) < MIDWAY[style]['at'])[:, None, None], mix(s.L0, mid, ease((t - first * .8) / (1 - first * .8)) / MIDWAY[style]['at']), mix(mid, top, (ease((t - first * .8) / (1 - first * .8)) - MIDWAY[style]['at']) / (1 - MIDWAY[style]['at']))) if mid is not None else way(t) for t in np.linspace(0, 1, 4 * k + 1)])
        if mid is not None:
            q = Ro.from_matrix(P[:, :, :3, :3].reshape(-1, 3, 3)).as_quat().reshape(len(P), n, 4)
            for j in range(1, len(q)): q[j] *= np.where((q[j] * q[j - 1]).sum(1) < 0, -1, 1)[:, None]
            w = np.sin(np.pi * np.linspace(0, 1, len(P)))[:, None, None] ** .5; q = q * (1 - w) + gaussian_filter1d(q, 5, axis=0, mode='nearest') * w; P[:, :, :3, :3] = Ro.from_quat(q.reshape(-1, 4)).as_matrix().reshape(len(P), n, 3, 3); P[0], P[-1] = s.L0, top
        return P[::4]
    F = np.array([world(s.B, l) for l in [*ride(UP)[:-1], *L, L[0], *ride(DOWN)[::-1][1:]]]); [s.pin(g, x, s.g0[s.n('hand_' + x)]) for x in 'lr' if arms[x] is None for g in F]; F[0] = F[-1] = s.g0; slide = lambda k: ease((np.linspace(0, 1, k + 1) - .1) / .75); hold = np.r_[slide(UP)[:-1], np.ones(LOOP + 1), slide(DOWN)[::-1][1:]]; T = np.array([tools_of(s, style, g, q) for g, q in zip(F, hold)]).transpose(1, 0, 2, 3); assert len(F) == UP + LOOP + DOWN + 1
    np.savez_compressed(M / f'{who}_cheer_{style}.npz', bones=F, tools=T, up=UP, loop=LOOP, down=DOWN, k0=s.k0); report(s, style, F, T, told); return F, T
def pump():
    who = 'Kelvin'; s = Man(who, 'Row'); n = s.n; f = np.arange(LOOP); body = {k: keys(v)(f) for k, v in PUMP['body'].items()}; mid = {k: keys(v)(f) for k, v in PUMP['mid'].items()}; body['l'] = body['r'] = 6 + 10 * np.clip((mid['at'][:, 2] - 37) / 20, 0, 1); p0 = s.tools['p']; H = {x: np.linalg.inv(s.H[x]) for x in 'lr'}; HALF = 30.
    v = np.load(M / 'Kelvin_cheer_found.npy'); e, a = np.radians(v[0]), np.radians(v[1]); z = np.array([-np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]); x_ = unit(np.cross([0, 1., 0], z)); R0 = turn(z, v[2]) @ np.stack([x_, np.cross(z, x_), z], 1)          # cheer.py found how the paddle lies in his hands with the least bent wrists
    sh = lambda g: (g[n('upperarm_l'), :3, 3] + g[n('upperarm_r'), :3, 3]) / 2; base = sh(s.torso(back=4)); pole = {'l': np.array([1, .25, -.5]), 'r': np.array([-1, .25, -.5])}
    def wood(R, mid_): T = np.eye(4); T[:3, :3] = R; T[:3, 3] = mid_ - R[:, 2] * HALF; return T
    def both(g, X, po, rolls=None, share=0.):
        t = {}
        for x in 'lr':
            F = X @ H[x]; S, E, W, o = s.elbow(g, x, F[:3, 3], po[x]); s.put(g, x, E, W, o, F, 0, 1 - share); t[x] = (*s.wrist(x, E, W, o, F), np.linalg.norm(F[:3, 3] - W))
            if rolls: q = s.R[x]; u, w = unit(E - S), unit(W - E); g[q['up']] = move(turn(u, rolls[x][0] * share), S, S) @ g[q['up']]; g[q['fore']] = move(turn(w, rolls[x][1] * share), E, E) @ g[q['fore']]
        return t
    G, T, told = [], [], []
    for _ in range(3):          # the paddle only as high as both arms reach
        far = np.zeros(LOOP)
        for i in range(LOOP):
            g = s.torso(**{k: float(w[i]) for k, w in body.items()}); X = wood(turn([0, 1, 0], mid['tilt'][i]) @ turn([0, 0, 1], mid['yaw'][i]) @ R0, .5 * base + .5 * sh(g) + mid['at'][i])
            for x in 'lr':
                v_ = (X @ H[x])[:3, 3] - g[n('upperarm_' + x), :3, 3]; r_ = .975 * (s.R[x]['a'] + s.R[x]['b']); far[i] = max(far[i], v_[2] - np.sqrt(max(r_ ** 2 - v_[0] ** 2 - v_[1] ** 2, 0)))
        mid['at'][:, 2] -= gaussian_filter1d(np.maximum(far, 0), 1.2, mode='wrap') * 1.15
    for i in range(LOOP): g = s.torso(**{k: float(w[i]) for k, w in body.items()}); X = wood(turn([0, 1, 0], mid['tilt'][i]) @ turn([0, 0, 1], mid['yaw'][i]) @ R0, .5 * base + .5 * sh(g) + mid['at'][i]); told.append(both(g, X, pole)); G.append(g); T.append(X)
    top, X1 = local(s.B, G[0]), T[0]; m0, m1 = (X[:3, 3] + X[:3, 2] * HALF for X in (p0, X1)); el = {}
    for x in 'lr': S, E, W = (s.g0[n(f'{b}_{x}'), :3, 3] for b in ('upperarm', 'lowerarm', 'hand')); u = unit(W - S); el[x] = unit((E - S) - ((E - S) @ u) * u)
    g = s.g0.copy(); both(g, p0, el); rolls = {x: s.rolls(g, x) for x in 'lr'}
    def rise(k):
        r = []
        for t in np.linspace(0, 1, k + 1):
            b, q = float(ease(t * 1.15)), float(ease(t)); g = world(s.B, mix(s.L0, top, b)); A = Ro.from_matrix(p0[:3, :3]); R = (A * Ro.from_rotvec((A.inv() * Ro.from_matrix(X1[:3, :3])).as_rotvec() * q)).as_matrix(); X = wood(R, m0 * (1 - q) + m1 * q + np.array([0, 1, .12]) * 6 * np.sin(np.pi * q ** 1.5)); po = {x: unit(el[x] * (1 - q) + pole[x] * q) for x in 'lr'}; w = both(g, X, po, rolls, 1 - q); r.append((g, X, w))
        r[0] = (s.g0, p0, r[0][2]); return r
    a, b = rise(UP), rise(DOWN)[::-1]; F = np.array([*[x[0] for x in a[:-1]], *G, G[0], *[x[0] for x in b[1:]]]); W = np.array([[*[x[1] for x in a[:-1]], *T, T[0], *[x[1] for x in b[1:]]]]); assert len(F) == UP + LOOP + DOWN + 1; w = [x[2] for x in a]; print('  on the way up: ' + '; '.join(f'hand {x} sideways %.0f..%.0f, up or down %.0f..%.0f, turned %.0f..%.0f, off its place %.1f' % (*[v for c in range(3) for v in (min(t[x][c] for t in w), max(t[x][c] for t in w))], max(t[x][3] for t in w)) for x in 'lr'))
    np.savez_compressed(M / f'{who}_cheer_pump.npz', bones=F, tools=W, up=UP, loop=LOOP, down=DOWN, k0=s.k0); report(s, 'pump', F, W, told)
def report(s, style, F, T, told):
    n = s.n; print(f'== {style}: {s.B.who} {s.clip} from picture {s.k0}, {len(F)} frames'); [print('  hand', x, 'sideways %.0f..%.0f, up or down %.0f..%.0f, turned %.0f..%.0f' % tuple(v for c in range(3) for v in (min(t[x][c] for t in told), max(t[x][c] for t in told))), '| off its place or twist up to %.1f' % max(abs(t[x][3]) for t in told)) for x in 'lr']
    sp = np.linalg.norm(np.diff(F[:, [n('hand_l'), n('hand_r'), n('head')]][:, :, :3, 3], axis=0), axis=2) * .24; print('  fastest m/s: left hand %.1f, right hand %.1f, head %.1f' % tuple(sp.max(0)), '| at frames', sp.argmax(0).tolist()); L = np.array([local(s.B, g) for g in F]); q = Ro.from_matrix((np.swapaxes(L[:-1, :, :3, :3], 2, 3) @ L[1:, :, :3, :3]).reshape(-1, 3, 3)).magnitude().reshape(len(F) - 1, -1) * 57.3; j = np.unravel_index(q.argmax(), q.shape); print('  sharpest turn of a bone in one frame %.0f degrees:' % q.max(), s.B.names[j[1]], 'frame', int(j[0]))
    long = dict(Row=117, Drum=42, Steer=0)[s.clip]
    if long:
        for k, t in enumerate(T): sh = t[:, None, :3, 3] + t[:, None, :3, 2] * np.linspace(0, long, 60)[None, :, None]; h = F[:, n('head'), :3, 3] + np.einsum('nab,b->na', (F @ s.B.back)[:, n('head'), :3, :3], np.array([0, 2., 8])); d = np.linalg.norm(sh - h[:, None], axis=2).min(1); ch = np.linalg.norm(sh - F[:, None, n('spine_05'), :3, 3], axis=2).min(1); print(f'  tool {k}: nearest to the head {d.min():.0f} cm (frame {d.argmin()}), to the chest {ch.min():.0f} cm (frame {ch.argmin()}), lowest point z {sh[..., 2].min():.0f} (frame {sh[..., 2].min(1).argmin()})')
if __name__ == '__main__':
    for st in [a for a in sys.argv[1:] if a in WHO] or list(WHO): pump() if st == 'pump' else make(st)
