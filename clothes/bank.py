"""bank.py: the women on the bank. Her movement (two loops: Watch = hands folded before her belt, breathing; Wave = the right arm up, waving), the blue coat's cloth run over it, and the pictures the game moves the clothes with.
  blender -b --factory-startup -t 6 -P clothes/bank.py -- pose [--px 700]        pictures of both poses, seconds
  blender -b --factory-startup -t 6 -P clothes/bank.py -- run                    cloth run -> out/row/Lady_run.npz, about 6 minutes
  blender -b --factory-startup -t 8 -P clothes/bank.py -- loop                   -> out/row/Lady_Bank.{fbx,json,_pos.exr,_nor.png,_baked.npz} for metahuman/jobs/moving.py, and metahuman/out/Lady_Bank_keys.json for jobs/bank.py
First: under.py, sew.py -- A A3 --stage sim --tag _under, and metahuman/jobs/{retarget,rowbody}.py with Face3 (all women have this body). cm; engine axes +y front, cloth axes -y front."""
import json, math, sys, time; from multiprocessing import get_context; from pathlib import Path
import bpy, numpy as np
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent / 'boat')]; MODE = sys.argv[sys.argv.index('--') + 1]; REST_ARGS = sys.argv[:]
sys.argv = ['x', '--', 'A', 'A3', '--out', 'Lady']; import sew, rowbody; CACHE = sew.CACHE
import row_sim as R; sew.CACHE = CACHE; sys.argv = REST_ARGS; from sew import arg, log, unit
from mathutils.bvhtree import BVHTree; from mathutils import Matrix, Vector
OUT = HERE / 'out/row'; FLIP = rowbody.FLIP; TAU = 2 * math.pi; WHO = 'Face3'; NW, NV = 96, 60          # frames of one loop, 24 a second: 4 s watching, 2.5 s waving
B = rowbody.Body(WHO); B.clip('Idle', tilt=False); B.order = R.order(B); ix = B.names.index


def turn(G, bone, M, only=None):
    """turns a bone and all below it by M (3x3) round the bone's own place"""
    i = ix(bone); o = G[i, :3, 3].copy(); below = {i}
    for k in B.order:
        if B.parent[k] in below: below.add(k)
    j = sorted(below); G[j, :3, 3] = (G[j, :3, 3] - o) @ M.T + o; G[j, :3, :3] = M @ G[j, :3, :3]
def rot(axis, deg): return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)))
def arm(G, s, hand, pole, fingers, palm):
    """two bones to a place of the wrist, elbow towards pole, then the hand: where the fingers point and where the palm looks"""
    S, E, W = (G[ix(f'{b}_{s}'), :3, 3].copy() for b in ('upperarm', 'lowerarm', 'hand')); a, b = np.linalg.norm(E - S), np.linalg.norm(W - E); T = np.array(hand, float); d = T - S; L = min(np.linalg.norm(d), (a + b) * .995); u = d / np.linalg.norm(d); x = (a * a - b * b + L * L) / (2 * L); p = np.array(pole, float); p -= u * (p @ u); p /= np.linalg.norm(p); e = S + u * x + p * math.sqrt(max(a * a - x * x, 0))
    R.aim(B, G, 'upperarm_' + s, 'lowerarm_' + s, tuple(e - S)); R.aim(B, G, 'lowerarm_' + s, 'hand_' + s, tuple(S + u * L - G[ix('lowerarm_' + s), :3, 3]))
    q = lambda n: G[ix(f'{n}_{s}'), :3, 3]; f = unit(q('middle_01') - q('hand')); k = unit(q('index_01') - q('pinky_01')); n = unit(np.cross(f, k)) * PALM[s]; k = np.cross(n, f); F = unit(np.array(fingers, float)); N = np.array(palm, float); N = unit(N - F * (N @ F)); turn(G, 'hand_' + s, np.stack([F, N, np.cross(N, F)], 1) @ np.stack([f, n, k], 1).T)
def curl(G, s, deg):
    for f in ('index', 'middle', 'ring', 'pinky'):
        for j in (1, 2, 3):
            q = lambda n: G[ix(f'{n}_{s}'), :3, 3]; k = unit(q('index_01') - q('pinky_01')); turn(G, f'{f}_0{j}_{s}', rot(k, deg * PALM[s] * (-1 if s == 'l' else 1) * SIGN))
PALM = {}; SIGN = 1
for s in 'lr':          # which side of the hand is the palm: the side the resting fingers bend to
    q = lambda n: B.rest[ix(f'{n}_{s}'), :3, 3]; f = unit(q('middle_01') - q('hand')); k = unit(q('index_01') - q('pinky_01')); n = np.cross(f, k); PALM[s] = float(np.sign((q('middle_03') - q('middle_01')) @ n - 0 * 1)) or 1.
def body(p):
    """trunk: breath and a small shift from side to side; hips and legs stand, so the skirt can stand too. p: 0..1"""
    G = B.rest.copy(); c, z = math.sin(TAU * p), math.sin(TAU * p + 1.1); turn(G, 'spine_02', rot((0, 1, 0), .9 * z)); turn(G, 'spine_04', rot((1, 0, 0), -.8 * c) @ rot((0, 1, 0), -.5 * z)); [turn(G, f'clavicle_{s}', rot((0, 1, 0), (-1 if s == 'l' else 1) * (.9 + .9 * c))) for s in 'lr']; return G
def watch(p):
    G = body(p); m = np.linalg.inv(np.eye(4)); C = G[ix('spine_03')] @ np.linalg.inv(B.rest[ix('spine_03')]); at = lambda x: C[:3, :3] @ np.array(x, float) + C[:3, 3]
    arm(G, 'r', at((-9.0, 20.5, 103.0)), (-.8, -.55, -.5), (.93, .30, -.20), (0, -1, -.15)); arm(G, 'l', at((8.6, 23.4, 104.0)), (.8, -.55, -.5), (-.93, .22, -.26), (0, -1, -.15)); return G
def wave(p):
    G = body(p * 1.0); w = math.sin(2 * TAU * p); C = G[ix('spine_05')] @ np.linalg.inv(B.rest[ix('spine_05')]); at = lambda x: C[:3, :3] @ np.array(x, float) + C[:3, 3]; D = G[ix('spine_03')] @ np.linalg.inv(B.rest[ix('spine_03')]); turn(G, 'clavicle_r', rot((0, 1, 0), 9))
    arm(G, 'r', at((-37.0 + 6.5 * w, 17.0, 157.5 - 1.2 * w * w)), (-.6, -.25, -.9), (.10 + .34 * w, .10, 1), (.05, 1, .05)); arm(G, 'l', D[:3, :3] @ np.array([5.5, 22.0, 104.0]) + D[:3, 3], (.8, -.55, -.5), (-.93, .22, -.26), (0, -1, -.15)); return G
SLOW = float(arg('--slow', 1))          # how much longer the arms take from pose to pose in the cloth run
ease = lambda t: (lambda q: q * q * (3 - 2 * q))(min(max(t, 0.), 1.))
NC = 24          # frames of the clapping loop: two claps
def clap(p):
    """hands before the breast, the right a little across the left; they meet at p 0 and .5"""
    G = body(p); g = abs(math.sin(TAU * p)); C = G[ix('spine_04')] @ np.linalg.inv(B.rest[ix('spine_04')]); at = lambda x: C[:3, :3] @ np.array(x, float) + C[:3, 3]; [curl(G, s, FLAT * k) for s, k in (('l', 1), ('r', -1))]
    arm(G, 'l', at((MEET + 3.8 * g, 26.0, 112.0 - .6 * g)), (.85, -.45, -.55), (-.04 + .05 * g, .66, .75), (-1, -.04 - .10 * g, .02)); arm(G, 'r', at((-MEET - 8.0 * g, 24.6, 114.6 + 1.4 * g)), (-.85, -.45, -.55), (.04 - .10 * g, .84, .54), (1, -.04 - .14 * g, .02)); return G
MEET, FLAT = 3.0, -16.          # cm from the middle to each wrist when the hands meet; degrees the resting fingers are straightened in every joint
def clapping():
    """--move clap: a second run of the same cloth, from the folded hands up to clapping, five turns of it"""
    a, b, c = (R.local(B, g) for g in (B.rest, watch(0), clap(.25))); q1, q2 = round(26 * SLOW), round(18 * SLOW); mid = body(0); [arm(mid, s, (x * 17, 27, 112), (x * .9, -.3, -.6), (-x * .35, .9, 0), (0, -.2, -1)) for s, x in (('l', 1), ('r', -1))]; m = R.local(B, mid); M = []
    M += [R.world(B, R.between(B, a, m, ease(f / q1))) for f in range(q1)] + [R.world(B, R.between(B, m, b, ease(f / q1))) for f in range(q1)] + [watch(0)] * 34; u = len(M); M += [R.world(B, R.between(B, b, c, ease(f / q2))) for f in range(q2)] + [clap(.25)] * 4; v0 = len(M); M += [clap(.25 + f / NC) for f in range(5 * NC + 1)]
    return np.array(M), u, u, v0, v0 + 4 * NC
def movement():
    if arg('--move') == 'clap': return clapping()
    """every bone in every frame: from the pose the coat was draped in to the folded hands, two turns of watching, up, three turns of waving. Returns frames and where each last loop begins"""
    a, b, c = (R.local(B, g) for g in (B.rest, watch(0), wave(0))); q1, q2 = round(26 * SLOW), round(22 * SLOW); mid = body(0); [arm(mid, s, (x * 17, 27, 112), (x * .9, -.3, -.6), (-x * .35, .9, 0), (0, -.2, -1)) for s, x in (('l', 1), ('r', -1))]; m = R.local(B, mid); M = []
    M += [R.world(B, R.between(B, a, m, ease(f / q1))) for f in range(q1)] + [R.world(B, R.between(B, m, b, ease(f / q1))) for f in range(q1)] + [watch(0)] * 34; w0 = len(M); M += [watch(f / NW) for f in range(2 * NW)]; u = len(M); M += [R.world(B, R.between(B, b, c, ease(f / q2))) for f in range(q2)] + [wave(0)] * 4; v0 = len(M); M += [wave(f / NV) for f in range(3 * NV + 1)]
    return np.array(M), w0 + NW, u, v0, v0 + 2 * NV


def tied(P):
    """points of the cloth's closed shape or of a garment -> weights of the skin points they are nearest to"""
    from scipy.spatial import cKDTree
    d, k = cKDTree(B.v * FLIP).query(P, k=4); w = 1 / np.maximum(d, .3) ** 2; w /= w.sum(1, keepdims=True); W = np.zeros((len(P), len(B.names)))
    for j in range(4): np.add.at(W, (np.arange(len(P))[:, None], B.i[k[:, j]]), B.w[k[:, j]] * w[:, j:j + 1])
    i = np.argsort(-W, 1)[:, :8]; w = np.take_along_axis(W, i, 1); return w / w.sum(1, keepdims=True), i
ARM = np.array([b.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist')) for b in B.names])
HAND = np.array([b.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'wrist')) for b in B.names])
class Worn:
    """a shape that goes with her body; points in the cloth's axes"""
    def __init__(s, v, f, trunk=False):
        s.v, s.f = v, f; s.w, s.i = tied(v)
        if trunk: w = s.w * ~ARM[s.i]; n = w.sum(1); ok = n > .02; s.w[ok] = w[ok] / n[ok][:, None]          # the bodice does not go with the arms
    def at(s, G): return B.skin(G, s.v * FLIP, s.w, s.i) * FLIP
def shapes():
    q = sew.load_body(); d = np.linalg.norm(np.sort(B.v * FLIP, 0) - np.sort(sew.read_bin(sew.MH / 'body_rest.bin')[0] * FLIP, 0), axis=1).max(); log('her body against the one the coat was cut on: differs by', round(float(d), 3), 'cm'); assert d < .5
    U = [dict(np.load(CACHE / f'{k}_sim.npz')) for k in ('A1', 'A2')]; e = sew.envelope(q, [(u, None) for u in U])
    skin = Worn(q['v'], q['f']); far = float(arg('--round', 0))
    if far:          # the arms without the point of the elbow: smoothed and a little thicker, or it bores through the sleeve
        v, f = q['v'].copy(), q['f']; on = np.array([b.startswith(('upperarm', 'lowerarm')) for b in B.names], float); W = np.clip((skin.w * on[skin.i]).sum(1) * 1.6 - .5, 0, 1); E = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); E = np.concatenate([E, E[:, ::-1]]); n = np.maximum(np.bincount(E[:, 0], minlength=len(v)), 1)
        for _ in range(25): m = np.stack([np.bincount(E[:, 0], v[E[:, 1], k], len(v)) for k in range(3)], 1) / n[:, None]; v += (m - v) * (.6 * W)[:, None]
        a = v[f]; fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); N = unit(np.stack([sum(np.bincount(f[:, i], fn[:, k], len(v)) for i in range(3)) for k in range(3)], 1)); out = 1 if np.einsum('ij,ij->', N, v - v.mean(0)) > 0 else -1; skin.v = v + N * out * (far * W)[:, None]; log('rounder arms: moved by at most', np.linalg.norm(skin.v - q['v'], axis=1).max().round(2), 'cm')
    dress = Worn(e['v'], e['f']); arm = (dress.w * np.array([b.startswith(('upperarm', 'lowerarm', 'hand')) for b in B.names], float)[dress.i]).sum(1); on = arm > .3; log('shape of the clothes below:', len(dress.v), 'points,', on.sum(), 'of them on the arms, reaching out to', np.abs(dress.v[:, 0]).max().round(1), 'cm, lowest there', dress.v[on, 2].min().round(1) if on.any() else '-')
    if not arg('--sleeved'): dress.f = dress.f[~on[dress.f].any(1)]          # trunk only: it ended at her elbow, and the bent arm drove that end out through the sleeve (28 Dec)
    return skin, dress, [Worn(u['xw'], u['fw']) for u in U]


def bare(X, F, G):
    """how much of the arms looks out of the sleeves: points between shoulder and wrist from which no cloth lies outwards"""
    v = B.skin(G) * FLIP; main = B.i[np.arange(len(v)), B.w.argmax(1)]; T = BVHTree.FromPolygons(X.tolist(), F.tolist()); r = []
    for s in 'lr':
        for b, c, lo, hi in ((f'upperarm_{s}', f'lowerarm_{s}', .3, 1.05), (f'lowerarm_{s}', f'hand_{s}', -.05, .7)):
            p, q = G[ix(b), :3, 3] * FLIP, G[ix(c), :3, 3] * FLIP; d = q - p; m = np.isin(main, [i for i, n in enumerate(B.names) if n.startswith(b.split('_')[0]) and n.endswith('_' + s)]); u = ((v - p) @ d) / (d @ d); I = np.where(m & (u > lo) & (u < hi))[0]; o = unit(v[I] - p - u[I][:, None] * d); r.append(100 * np.mean([T.ray_cast(a, n, 30)[0] is None for a, n in zip((v[I] + o * .05).tolist(), o.tolist())]))
    log('bare arm, % of the points (left upper, left lower, right upper, right lower):', np.round(r, 1)); return r


def run():
    skin, dress, _ = shapes(); M, w0, up, top, v0 = movement(); M = M[:int(arg('--until', 0)) or None]; NAME = arg('--name', 'Lady_run'); q = dict(sew.QUALITY['draft']); q['steps'] = int(q['steps'] * float(arg('--more', 1))) // 10 * 10; G = sew.Garment('A', 'A3', q); G.mesh(); Z = dict(np.load(CACHE / 'A3_sim_under.npz')); keys = [str(k) for k in Z['keys']]; assert keys == list(G.V) and all(len(Z[f'V|{k}']) == len(G.V[k]) for k in keys)
    R0 = np.concatenate([G.V[k] for k in keys]); F, f, w = Z['f'], Z['fw'], Z['grp']; a = lambda k: 2 if G.P[k].double else 1; per = lambda val: np.concatenate([np.full(len(G.F[k]), float(val(k))) for k in keys]); fab = lambda k: sew.FAB[G.P[k].fab]
    gsm = per(lambda k: fab(k)['weight_gsm'] * (a(k) + .7 * (a(k) > 1))); stiff = per(lambda k: sew.BEND[fab(k)['stiffness']] * (6 if a(k) > 1 else 1)); shear = per(lambda k: sew.SHEAR[fab(k)['stiffness']] * (6 if a(k) > 1 else 1)); flat = R0[F] / 100; e = np.concatenate([flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]], 1); area = np.abs(e[:, 0] * e[:, 3] - e[:, 1] * e[:, 2]) / 2; x = Z['xw'] / 100
    mass = sum(np.bincount(f[:, i], area * gsm / 1000 / 3, len(x)) for i in range(3)); C = sew.Cloth(x, f, flat, mass, stiff, 1 / 24 / q['steps'], shear); piece = np.concatenate([np.full(len(G.V[k]), i) for i, k in enumerate(keys)]); C.rest = np.zeros((len(x), 3)); C.rest[w] = np.c_[R0 / 100, piece * 10.]; C.onseam = np.bincount(w) > 1
    X0 = C.x * 100; nape = np.where((X0[:, 2] > 139.5) & (np.abs(X0[:, 0]) < 9) & (X0[:, 1] > 0))[0]; hold = Worn(X0[nape], None); log(len(x), 'cloth points,', len(nape), 'held at the nape,', len(M), 'frames'); box = lambda v: (v.min(0), v.max(0)); out, stretch, part = [X0], [], q['steps'] // 10; at = lambda s, g: s.at(g) / 100; P = [at(s, M[0]) for s in (skin, dress)]; h0 = at(hold, M[0])
    for fr in range(len(M) - 1):
        N = [at(s, M[fr + 1]) for s in (skin, dress)]; h1 = at(hold, M[fr + 1]); V = [(n - p) * 24 for n, p in zip(N, P)]; looks = 1 if max(np.linalg.norm(v, axis=1).max() for v in V) < .12 else 2 if max(np.linalg.norm(v, axis=1).max() for v in V) < 1. else 5
        for k in range(10):
            if k % (10 // looks) == 0: S = [p + (n - p) * k / 10 for p, n in zip(P, N)]; R.look(C, [(BVHTree.FromPolygons(v.tolist(), s.f.tolist()), s.f, u, .05, *box(v)) for v, s, u in zip(S, (skin, dress), V)], .005)
            if k % 2 == 0: C.layers(.0025, q['h'] / 100 * float(arg('--lay', .95)))
            C.run(part, 2.5, mu=float(arg('--mu', .22))); C.x[nape] = h0 + (h1 - h0) * (k + 1) / 10; C.v[nape] = (h1 - h0) * 24
        if not np.isfinite(C.x).all(): sys.exit(f'cloth blew up at frame {fr}')
        out.append(C.x * 100); P, h0 = N, h1; t = np.linalg.norm(np.einsum('tjd,tjk->tdk', C.G, C.x[C.F]), axis=2).max(1) - 1; stretch.append((t > .1).mean() * 100)
        if fr % 40 == 0: log(f'frame {fr} of {len(M) - 1}: z {C.x[:, 2].min() * 100:.0f}..{C.x[:, 2].max() * 100:.0f}, stretched over 10 %: {stretch[-1]:.1f} % of the cloth, fastest {np.linalg.norm(C.v, axis=1).max():.2f} m/s')
    np.savez_compressed(OUT / f'{NAME}.npz', cloth=np.array(out, np.float32), faces=C.F, bones=M, w0=w0, up=up, top=top, v0=v0); bare(np.array(out[-1]), C.F, M[-1]); log('written')


KW, KR, KV = 24, 12, 20          # pictures kept: 0..24 watching (a loop, its first moment again at the end), 25..37 the arm goes up, 38..58 waving (a loop). Core/JmcBank.h has the same numbers
KU, KC = 10, 16          # after them, when out/row/Lady_clap.npz is there (run --slow 2 --move clap --name Lady_clap): 59..69 both hands up, 70..86 clapping (a loop, begins with the hands apart)
def keys(Z): u, t = int(Z['up']), int(Z['top']); assert (t - u) % KR == 0; return [watch(k / KW) for k in range(KW + 1)] + [Z['bones'][u + k * (t - u) // KR] for k in range(KR + 1)] + [wave(k / KV) for k in range(KV + 1)]
def keys2(Z): u, t = int(Z['up']), int(Z['top']); assert (t - u) % KU == 0; return [Z['bones'][u + k * (t - u) // KU] for k in range(KU + 1)] + [clap(.25 + k / KC) for k in range(KC + 1)]
def raised(C, Z, m=KR, start=None):
    """the way up, led over at both ends into the closed loops"""
    u, t, a, b = (int(Z[k]) for k in ('up', 'top', 'w0', 'v0')); r = []; start = C[a] if start is None else start
    for k in range(m + 1): w = k / m; w = w * w * (3 - 2 * w); r.append(C[u + k * (t - u) // m] + (1 - w) * (start - C[u]) + w * (C[b] - C[t]))
    return r
def closed(C, at, n, m):
    """the last turn led over into the turn before, so that its end meets its beginning; m + 1 moments of it"""
    r = []
    for k in np.linspace(0, n, m + 1): i = int(k); g = k - i; w = k / n; w = w * w * (3 - 2 * w); q = lambda b: C[b + i] * (1 - g) + (C[b + i + 1] * g if g else 0); r.append((1 - w) * q(at) + w * q(at - n))
    return r
def ironed(X, F, K, turns=5, gap=.35, sharp=70, parts=None):
    """the coat is cut straight, spare cloth gathers in front of the armpit: the coarse cloth of the run bunches it into small teeth. Only there, and by the same measure in every picture, it is evened out, then kept off her skin"""
    turns, sharp = int(arg('--turns', turns)), float(arg('--sharp', sharp)); X = np.array(X); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); t = np.tile(np.arange(len(F)), 3); q = np.sort(e, 1); o = np.lexsort((q[:, 1], q[:, 0])); q, t = q[o], t[o]; m = np.flatnonzero((q[1:] == q[:-1]).all(1)); a, b, q = t[m], t[m + 1], q[m]; n = X.shape[1]
    def folded(Y): v = Y[F]; N = unit(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])); return np.degrees(np.arccos(np.clip((N[a] * N[b]).sum(1), -1, 1)))
    bend = np.array([folded(x) for x in X]); part = np.max([bend[i:j].mean(0) for i, j in parts or ((0, len(X)),)], 0)
    heat = np.zeros(n); np.maximum.at(heat, q.ravel(), np.repeat(part, 2)); w = np.clip((heat - sharp) / 40, 0, 1); w[X[0][:, 2] < 70] = 0; E = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0); deg = np.maximum(np.bincount(E[:, 0], minlength=n), 1); near = lambda A: np.stack([np.bincount(E[:, 0], A[E[:, 1], k], n) for k in range(A.shape[1])], 1) / deg[:, None]
    for _ in range(2): g = np.zeros(n); np.maximum.at(g, E[:, 0], w[E[:, 1]]); w = np.maximum(w, .6 * g)
    s_, c_ = np.unique(np.sort(e, 1), axis=0, return_counts=True); w[s_[c_ == 1].ravel()] = 0          # its open edges stay as they are
    I = np.flatnonzero(w > .02); was = X[:, I].copy(); body = Worn(sew.load_body()['v'], sew.load_body()['f']); deep = 0
    for k in range(len(X)):
        T = BVHTree.FromPolygons(body.at(K[k]).tolist(), body.f.tolist())
        for r in range(2):
            for _ in range(turns if r == 0 else 1): X[k] += (.6 * w)[:, None] * (near(X[k]) - X[k])
            for i in I.tolist():
                p, u, _, d = T.find_nearest(X[k][i].tolist(), 4.)
                if p is None: continue
                h = (X[k][i] - np.array(p)) @ np.array(u)
                if h < gap and abs(h) > .5 * d: X[k][i] += np.array(u) * (gap - h); deep = max(deep, gap - h)
    new = np.array([folded(x) for x in X]); log('ironed', len(I), 'points of the coat; edges folded over 60 degrees per picture', (bend > 60).sum(1).mean().round(0), '->', (new > 60).sum(1).mean().round(0), '; moved (half, most)', np.percentile(np.linalg.norm(X[:, I] - was, axis=2), [50, 100]).round(2), 'cm; put back outside her skin by at most', round(float(deep), 2), 'cm'); return list(X)
def real():
    """her bones as Unreal really bends them: Epic's helpers turn the forearm and swell the elbow (metahuman/jobs/bank.py real). None before that job has run"""
    f = rowbody.M / 'Lady_Bank_real.json'
    if not f.exists(): return None
    J = json.loads(f.read_text()); G = np.array([rowbody.matrices({b: x[b][:7] for b in B.names}, B.names) for x in J['frames']]); G[:, :, :3, :3] *= np.array([[x[b][7:] for b in B.names] for x in J['frames']])[:, :, None]; return G          # the helpers also swell bones, up to 1.3 times
class Skin:
    """what the game shows of her: the arms and upper trunk of the body, and neck and chest of each woman's head model, which fill the body model's hole. Points in the cloth's axes"""
    def __init__(s):
        main = B.i[np.arange(len(B.v)), B.w.argmax(1)]; on = ARM[main] | (B.v[:, 2] > 112); s.f = B.f[on[B.f].all(1)]
        s.heads = [rowbody.Head(type('Who', (), dict(who=w, names=B.names, back=B.back))) for w in ('Face3', 'Face4', 'Lady2') if (rowbody.M / f'{w}_headskin.json').exists()]
        v = B.skin(np.linalg.inv(B.back)) * FLIP; a = v[s.f]; o = np.array([b.startswith('lowerarm') and b.endswith('_l') for b in B.names])[main]; e = v[o].mean(0); m = o[s.f].all(1); n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])[m]; s.f = s.f if np.einsum('ij,ij->', n, a[m].mean(1) - e) > 0 else s.f[:, ::-1]          # outward
    def at(s, G): return [(B.skin(G) * FLIP, s.f)] + [(h.points(G) * FLIP, h.f) for h in s.heads]
def kept_off(X, F, K, gap=.5, reach=4.):
    """the coat lifted off her skin wherever it dips into it, the lift running out softly in the cloth around"""
    X = np.array(X); n = X.shape[1]; e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0); deg = np.maximum(np.bincount(E[:, 0], minlength=n), 1); near = lambda A: np.stack([np.bincount(E[:, 0], A[E[:, 1], k], n) for k in range(3)], 1) / deg[:, None]; skin = Skin(); I = np.flatnonzero(X[:, :, 2].max(0) > 85); size = lambda A: np.linalg.norm(A, axis=1); most, count, last = [], [], []
    for k in range(len(X)):
        T = [BVHTree.FromPolygons(v.tolist(), f.tolist()) for v, f in skin.at(K[k])]; was = X[k].copy()
        for r in range(8):
            need = np.zeros((n, 3))
            for t in T:
                for i in I.tolist():
                    p, u, _, d = t.find_nearest(X[k][i].tolist(), reach)
                    if p is None: continue
                    h = (X[k][i] - np.array(p)) @ np.array(u)
                    if h < gap - .02 and abs(h) > .5 * d and gap - h > size(need[i:i + 1])[0]: need[i] = np.array(u) * (gap - h)
            m = size(need); r == 0 and count.append((m > .05).sum())
            if m.max() < .05: break
            D = need.copy()
            for _ in range(8 if r < 5 else 0): S = near(D) * .95; j = size(S) > size(D); D[j] = S[j]
            X[k] += D
        most.append(size(X[k] - was).max()); last.append(m.max())
    log('coat lifted off her skin: points per picture', int(np.mean(count)), 'most', max(count), '; farthest', round(max(most), 2), 'cm in picture', int(np.argmax(most)), '; still short of the gap by at most', round(float(max(last)), 2), 'cm'); return list(X)
def through(pos, tri, K, every=1):
    """points of her skin that look out through the coat: cloth lies close behind them and none before them. Worst places, by the bone they hang on"""
    skin = Skin(); found = {}
    for k in range(0, len(K), every):
        T = BVHTree.FromPolygons(pos[k].astype(float).tolist(), tri.tolist())
        for j, (v, f) in enumerate(skin.at(K[k])):
            a = v[f]; fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); N = unit(np.stack([sum(np.bincount(f[:, i], fn[:, c], len(v)) for i in range(3)) for c in range(3)], 1))
            U = np.unique(f); U = U[~HAND[B.i[U, B.w[U].argmax(1)]]] if j == 0 else U          # hands lie before the coat, and should
            for i in U.tolist():
                h = T.ray_cast((v[i] + N[i] * .01).tolist(), (-N[i]).tolist(), 2.5)
                if h[0] is None or T.ray_cast((v[i] + N[i] * .01).tolist(), N[i].tolist(), 6.)[0] is not None: continue
                b = B.names[B.i[i, B.w[i].argmax()]] if j == 0 else 'neck of ' + ('Face3', 'Face4', 'Lady2')[j - 1]; found.setdefault((k, b), []).append(h[3])
    w = sorted(found.items(), key=lambda x: -max(x[1]))[:14]; log('skin through the coat:', sum(map(len, found.values())), 'points in', len({k for k, _ in found}), 'of', len(range(0, len(K), every)), 'pictures; worst', '; '.join(f'{k} {b} {len(d)} points {max(d):.2f} cm' for (k, b), d in w)); return found
def corners(m, *uv):
    k = len(m.polygons); v = np.empty(k * 3, 'i'); m.polygons.foreach_get('vertices', v); s = np.empty(k, 'i'); m.polygons.foreach_get('material_index', s); r = []
    for n in uv: q = np.zeros(k * 6, 'f'); m.uv_layers[n].data.foreach_get('uv', q); r.append(q.reshape(-1, 3, 2).astype(float))
    return v.reshape(-1, 3), s, r


def loop():
    Z = np.load(OUT / 'Lady_run.npz'); C = Z['cloth'].astype(float); X = closed(C, int(Z['w0']), NW, KW) + raised(C, Z) + closed(C, int(Z['v0']), NV, KV); K = keys(Z); f2 = OUT / 'Lady_clap.npz'; Z2 = np.load(f2) if f2.exists() and not arg('--no-clap') else None; G = sew.Garment('A', 'A3', dict(sew.QUALITY['draft'], fine=2.4, along=2.4)); G.mesh(); D = dict(np.load(CACHE / 'A3_sim_under.npz')); X = ironed(X, Z['faces'], K, parts=((0, KW + 1), (KW + 1, KW + KR + 2), (KW + KR + 2, len(X))))
    if Z2 is not None: assert (Z2['faces'] == Z['faces']).all(); D2 = Z2['cloth'].astype(float); X2 = raised(D2, Z2, KU, C[int(Z['w0'])]) + closed(D2, int(Z2['v0']), NC, KC); K2 = keys2(Z2); X += ironed(X2, Z['faces'], K2, parts=((0, KU + 1), (KU + 1, len(X2)))); K += K2
    N = len(K); O = real()
    if O is not None and len(O) != N: log('Lady_Bank_real.json has', len(O), 'pictures, not', N, ': this is the first of two turns, now the job real, then loop again'); O = None
    far = 0 if O is None else max(np.linalg.norm(O[k][ix(b), :3, 3] - K[k][ix(b), :3, 3]) for k in range(N) for b in ('pelvis', 'spine_05', 'hand_l', 'hand_r')); assert far < .3, ('the movement has changed: run the job real again', far); PLAN = K; K = K if O is None else list(O); X = kept_off(X, Z['faces'], K); L = np.load(CACHE / 'A012_light.npz'); coat = []
    for x in X: parts, _, _ = sew.build(G, dict(D, xw=x, v=x[D['grp']])); coat.append(np.concatenate([q[0] for q in parts]))
    parts, _, _ = sew.build(G, dict(D, xw=X[0], v=X[0][D['grp']])); o = sew.assemble(G, parts, None); v = np.array([q.co[:] for q in o.data.vertices]) * 100; from scipy.spatial import cKDTree; far, own = cKDTree(v).query(coat[0]); assert far.max() < .05, far.max(); cnt = np.bincount(own, minlength=len(v)); T, slot, (uv, paint) = corners(o.data, 'weave', 'paint')
    pos = np.array([np.stack([np.bincount(own, c[:, k], len(v)) for k in range(3)], 1) / cnt[:, None] for c in coat]); name = np.array([m.name.replace('_painted_scroll', '+gold_scroll') for m in o.data.materials], object)[slot]; paint = np.where(np.char.find(name.astype(str), '+') >= 0, 1, np.nan)[:, None, None] * paint; paint = np.where(np.isnan(paint), -1., paint); P = [dict(pos=pos, tri=T, uv=uv, gold=paint, name=name, part=np.full(len(T), 'A3'))]; bpy.data.objects.remove(o); log('coat', len(T), 'triangles', len(v), 'points in', N, 'pictures'); through(pos, T, K, int(arg('--every', 3)))
    w, v = Worn(L['A1_X'], None), Worn(L['A1_X'], None, True); log('the arms would pull the bodice by at most', max(np.linalg.norm(w.at(g) - v.at(g), axis=1).max() for g in K[::6]).round(2), 'cm')
    for k in ('A1', 'A2', 'A0'): w = Worn(L[f'{k}_X'], None, k == 'A1'); t = L[f'{k}_F']; n = L[f'{k}_S'].astype(object); pt = np.where((np.char.find(n.astype(str), '+') >= 0)[:, None, None], L[f'{k}_paint'][t], -1.); P.append(dict(pos=np.array([w.at(g) for g in K]), tri=t, uv=L[f'{k}_uv'][t], gold=pt, name=n, part=np.full(len(t), k)))
    for p in P[1:]:          # pleats and bodice that would look out through the coat lie flat under it
        if p['part'][0] == 'A0': continue
        most = 0
        for k in range(N):
            T_ = BVHTree.FromPolygons(P[0]['pos'][k].tolist(), P[0]['tri'].tolist()); q = p['pos'][k]; I = np.where(q[:, 2] < (118 if p['part'][0] == 'A2' else 999))[0]; mid = np.array([0, q[:, 1].mean(), 0]); d = (q[I] - mid) * [1, 1, 0]; r = np.linalg.norm(d, axis=1); d /= np.maximum(r, 1e-6)[:, None]; o = mid + [0, 0, 1] * q[I]; h = [T_.ray_cast((a + n * max(0, x - 5)).tolist(), n.tolist(), 5.6) for a, n, x in zip(o, d, r)]; at = np.array([(t[3] + max(0, x - 5)) if t[0] is not None else 1e9 for t, x in zip(h, r)]) - .55; m = r > at; q[I[m]] = o[m] + d[m] * at[m][:, None]; most = max(most, (r - at)[m].max() if m.any() else 0)
        log(dict(A1='bodice', A2='skirt')[p['part'][0]], 'laid under the coat: by at most', round(float(most), 2), 'cm')
    base = np.cumsum([0] + [p['pos'].shape[1] for p in P]); tri = np.concatenate([p['tri'] + b for p, b in zip(P, base)]); pos = np.concatenate([p['pos'] for p in P], 1); uv, gold, name, part = (np.concatenate([p[k] for p in P]) for k in ('uv', 'gold', 'name', 'part')); a = pos[:, tri]; fn = np.cross(a[:, :, 1] - a[:, :, 0], a[:, :, 2] - a[:, :, 0]); nor = np.array([unit(np.stack([sum(np.bincount(tri[:, c], f[:, k], pos.shape[1]) for c in range(3)) for k in range(3)], 1)) for f in fn])
    WIDE = 4096; count = pos.shape[1]; blocks = -(-count // WIDE); mean = (pos.min(0) + pos.max(0)) / 2; big = np.zeros((blocks * N, WIDE, 4), np.float32); small = np.zeros((blocks * N, WIDE, 3), np.uint8); i = np.arange(count); x, y = i % WIDE, i // WIDE * N; jump = np.linalg.norm(np.diff(pos, axis=0), axis=2); log('all', len(tri), 'triangles', count, 'points; picture', WIDE, 'x', blocks * N, '| loops close to', np.abs(pos[0] - pos[KW]).max().round(3), np.abs(pos[KW + KR + 2] - pos[KW + KR + 2 + KV]).max().round(3), 'up begins and ends', np.abs(pos[KW] - pos[KW + 1]).max().round(3), np.abs(pos[KW + KR + 1] - pos[KW + KR + 2]).max().round(3), '| most a point moves between two pictures, watching', jump[:KW].max().round(2), 'up', jump[KW + 1:KW + 1 + KR].max().round(2), 'waving', jump[KW + KR + 2:KW + KR + 2 + KV].max().round(2), 'clapping', jump[KW + KR + KV + 3:].max().round(2) if N > KW + KR + KV + 3 else '-', 'cm')
    for k in range(N): big[y + k, x, :3] = (pos[k] - mean) * FLIP; big[y + k, x, 3] = 1; small[y + k, x] = np.round((unit(nor[k] * FLIP) * .5 + .5) * 255)          # in the engine's axes
    import OpenImageIO as oiio
    NAME = 'Lady_Bank'
    for f, a, kind in ((f'{NAME}_pos.exr', big, 'half'), (f'{NAME}_nor.png', small, 'uint8')): s = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], kind); s.attribute('oiio:ColorSpace', 'Linear') if kind == 'half' else None; q = oiio.ImageOutput.create(str(OUT / f)); q.open(str(OUT / f), s); q.write_image(np.ascontiguousarray(a)); q.close()
    m = bpy.data.meshes.new(NAME); m.from_pydata((mean / 100).tolist(), [], tri.tolist()); names = sorted(set(name)); [m.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n)) for n in names]; m.polygons.foreach_set('material_index', np.searchsorted(np.array(names, str), name.astype(str))); m.polygons.foreach_set('use_smooth', np.ones(len(tri), bool)); spot = np.c_[(x + .5) / WIDE, 1 - (i // WIDE + .5) / blocks]
    for n_, u in (('weave', uv), ('gold', gold), ('spot', spot[tri])): m.uv_layers.new(name=n_).data.foreach_set('uv', u.astype(np.float32).ravel())
    o = bpy.data.objects.new(NAME, m); bpy.context.scene.collection.objects.link(o); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=str(OUT / f'{NAME}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
    json.dump(dict(who=WHO, clip='Bank', frames=N, wide=WIDE, blocks=int(blocks), points=int(count), slots=names, loops=dict(watch=[0, KW, NW / 24], up=[KW + 1, KW + 1 + KR], wave=[KW + KR + 2, KW + KR + 2 + KV, NV / 24], **(dict(clapup=[KW + KR + KV + 3, KW + KR + KV + 3 + KU], clap=[KW + KR + KV + KU + 4, N - 1, NC / 24]) if Z2 is not None else {})), reach=np.abs(pos - mean).max((0, 1)).round(1).tolist()), open(OUT / f'{NAME}.json', 'w')); np.savez_compressed(OUT / f'{NAME}_baked.npz', pos=pos.astype(np.float32), tri=tri, name=name.astype(str), uv=uv.astype(np.float32), gold=gold.astype(np.float32), part=part.astype(str))
    for name_, M in (('plan', PLAN), ('keys', K)): M = np.array(list(M) + [M[0]]); L_ = np.array([M[:, i] if p < 0 else np.linalg.inv(M[:, p]) @ M[:, i] for i, p in enumerate(B.parent)]); json.dump(dict(keys={b: dict(at=L_[i][:, :3, 3].round(5).tolist(), turn=rowbody.turns(L_[i][:, :3, :3]).round(7).tolist()) for i, b in enumerate(B.names)}, frames=[{b: g[i, :3, 3].round(4).tolist() for i, b in enumerate(B.names)} for g in M]), open(rowbody.M / f'{NAME}_{name_}.json', 'w'))
    if O is not None:          # the keys as Unreal gave them, each bone against its parent, with its size
        H = json.loads((rowbody.M / 'Lady_Bank_real.json').read_text())['own']; f = rowbody.M / f'{NAME}_keys.json'; J = json.loads(f.read_text()); H.append(H[0]); J['keys'] = {b: dict(at=[h[b][:3] for h in H], turn=rowbody.turns(rowbody.matrices({i: h[b][:7] for i, h in enumerate(H)}, range(len(H)))[:, :3, :3]).round(7).tolist(), size=[h[b][7:] for h in H]) for b in B.names}; f.write_text(json.dumps(J))
    log('written', names)


def gpu(sc):
    """the graphics card draws the pictures where there is one Blender knows (1 s instead of 8)"""
    try: p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices(); [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]; sc.cycles.device = 'GPU' if any(d.use for d in p.devices) else 'CPU'
    except Exception as e: log('no graphics card for the pictures:', e)
def camera(px):
    sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.35, .4, .46, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .7; bpy.ops.mesh.primitive_plane_add(size=30)
    aim = lambda o, p: setattr(o, 'rotation_euler', (Vector(p) - o.location).to_track_quat('-Z', 'Y').to_euler())
    for p, e, s in (((-2.2, -2.8, 2.6), 170, 1.2), ((2.8, -1.2, 1.6), 50, 1.5), ((.8, 3, 2.4), 120, 1.)): d = bpy.data.lights.new('l', 'AREA'); d.energy, d.size = e, s; o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.location = p; aim(o, (0, 0, .9))
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.data.lens = 70; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True; gpu(sc); sc.view_settings.view_transform = 'AgX'; sc.render.resolution_y = px; sc.render.resolution_x = int(px * .66)
    def shot(name, at=(0, 0, .82), frm=(1.6, -4.4, 1.25)): c.location = frm; aim(c, at); sc.render.filepath = str(OUT / name); bpy.ops.render.render(write_still=True)
    return shot
def plain(n, c): m = bpy.data.materials.new(n); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*c, 1); return m
def put(n, v, f, m): o = sew.new_obj(n, v / 100, f); o.data.polygons.foreach_set('use_smooth', np.ones(len(o.data.polygons), bool)); o.data.materials.append(m); return o
def pose():
    bpy.ops.wm.read_factory_settings(use_empty=True); shot = camera(int(arg('--px', 700))); m = plain('skin', (.5, .36, .28)); cl = plain('coat', (.12, .3, .45)); U = [(k, *(lambda z: (z['xw'], z['fw']))(np.load(CACHE / f'{k}_sim.npz')), plain(k, c)) for k, c in (('A1', (.45, .06, .04)), ('A2', (.6, .3, .08)))]; f = OUT / f"{arg('--name', 'Lady_run')}.npz"; Z = np.load(f) if f.exists() and arg('--cloth') else None; Z = dict(Z) if Z is not None else None
    M, w0, up, top, v0 = movement(); [put(k, v, t, x) for k, v, t, x in U]; I = [int(x) for x in arg('--frames', '0').split(',')]
    if arg('--iron'): Z['cloth'] = Z['cloth'].astype(float); Z['cloth'][I] = ironed(Z['cloth'][I], Z['faces'], [M[k] for k in I])
    for i, fr in enumerate([int(x) for x in arg('--frames', f'{w0},{v0},{v0 + 8}').split(',')]):
        o = [put('her', B.skin(M[fr]) * FLIP, B.f[:, ::-1], m)] + ([put('coat', Z['cloth'][fr].astype(float), Z['faces'], cl)] if Z is not None else []); T = arg('--name', 'Lady') + '_pose'; shot(f'{T}{i}.png'); shot(f'{T}{i}_s.png', frm=(-3.9, -2.4, 1.5))
        if arg('--near'):          # a joint (lowerarm_r, upperarm_r) from behind and from outside
            e = M[fr][ix(arg('--near')), :3, 3] * FLIP / 100; [shot(f'{T}{i}_{n}.png', at=tuple(e), frm=tuple(e + np.array(d))) for n, d in (('n1', (-1.1, .9, .35)), ('n2', (-1.2, -.7, .2)))]
        [bpy.data.objects.remove(x) for x in o]

def look():
    """the finished light clothes on her, single pictures (--frames 0,8,25,30)"""
    bpy.ops.wm.read_factory_settings(use_empty=True); shot = camera(int(arg('--px', 700))); Z = np.load(OUT / 'Lady_Bank_baked.npz'); K = keys(np.load(OUT / 'Lady_run.npz')); K += keys2(np.load(OUT / 'Lady_clap.npz')) if (OUT / 'Lady_clap.npz').exists() else []; m = plain('skin', (.5, .36, .28)); C = dict(luo_blue=(.18, .36, .50), luo_red=(.43, .06, .04), luo_apricot=(.71, .37, .11), juan_indigo=(.03, .05, .12)); names = sorted(set(Z['name'])); S = [plain(n, C.get(n.split('+')[0], (.8, .74, .6))) for n in names]
    for fr in [int(x) for x in arg('--frames', '0,25').split(',')]:
        a = put('clothes', Z['pos'][fr].astype(float), Z['tri'], S[0]); [a.data.materials.append(x) for x in S[1:]]; a.data.polygons.foreach_set('material_index', np.searchsorted(np.array(names, str), Z['name'].astype(str))); b = put('her', B.skin(K[fr]) * FLIP, B.f[:, ::-1], m)
        shot(f'Lady_look{fr}.png'); shot(f'Lady_look{fr}_s.png', frm=(-3.9, -2.4, 1.5)); shot(f'Lady_look{fr}_b.png', frm=(1.2, 4.5, 1.5)); bpy.data.objects.remove(a); bpy.data.objects.remove(b)


if __name__ == '__main__': bpy.ops.wm.read_factory_settings(use_empty=True); dict(pose=pose, run=run, loop=loop, look=look)[MODE]()
