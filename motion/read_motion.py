# read_motion.py: what is inside the motion files. python3 motion/read_motion.py [Rower Drummer Steersman] [--tree]   (glTF: metres, x ahead, y up, z to the person's right, seat at y = 0)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:] = [p for p in sys.path if os.path.abspath(p or '.') != HERE]      # this file is called like Python's own inspect module, which numpy needs
import json, struct
import numpy as np
SHAFT, STICK, SKIN, BALL, WATER = 1.17, .42, .295, .026, -.12              # paddle and stick lengths, drum skin and water heights, from the old project's Tools/motion/check.py
def read(f):
    b = open(f, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; c = dict(SCALAR=1, VEC3=3, VEC4=4, MAT4=16)[a['type']]
        return np.frombuffer(B, '<f4', a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).astype(float)
    return j, acc
def turn(q):
    q = q / np.linalg.norm(q, axis=-1, keepdims=True); x, y, z, w = np.moveaxis(q, -1, 0)
    return np.moveaxis(np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]), (0, 1), (-2, -1))
class File:
    def __init__(s, name):
        s.j, s.acc = read(os.path.join(HERE, name + '.glb')); s.N = s.j['nodes']; s.up = {c: i for i, n in enumerate(s.N) for c in n.get('children', [])}; k = s.j['skins'][0]; s.joints = k['joints']; s.name = {i: s.N[i]['name'] for i in s.joints}
        s.bind = {i: np.linalg.inv(m) for i, m in zip(s.joints, s.acc(k['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1))}; s.rest = s.pose({}, 1)
    def pose(s, ch, n):
        """every joint's place and axes (n, 4, 4) from the channels of one clip"""
        G = {}
        def at(i):
            if i in G: return G[i]
            d = s.N[i]; g = lambda k, z: ch.get((i, k), np.tile(np.array(d.get(k, z), float), (n, 1))); M = np.tile(np.eye(4), (n, 1, 1)); M[:, :3, :3] = turn(g('rotation', [0, 0, 0, 1])) * g('scale', [1, 1, 1])[:, None, :]; M[:, :3, 3] = g('translation', [0, 0, 0])
            G[i] = at(s.up[i]) @ M if i in s.up else M; return G[i]
        return {s.N[i]['name']: at(i) for i in s.joints}
    def clip(s, a):
        t = max((s.acc(x['input']).ravel() for x in a['samplers']), key=len); ch = {}
        for c in a['channels']:
            x = a['samplers'][c['sampler']]; u, v = s.acc(x['input']).ravel(), s.acc(x['output']); ch[c['target']['node'], c['target']['path']] = v if len(u) == len(t) else np.stack([np.interp(t, u, v[:, k]) for k in range(v.shape[1])], 1)
        return t, s.pose(ch, len(t))
P = lambda X, n: X[n][:, :3, 3]
def axis(X, n): v = X[n][:, :3, 1]; return v / np.linalg.norm(v, axis=1)[:, None]                # paddle and sticks point along their own y
def held(X, tool, hand):
    """the point fixed in the hand that stays nearest to the shaft: (in the hand's axes, along the shaft in each frame, worst distance from the shaft)"""
    o, a, h, w = P(X, tool), axis(X, tool), X[hand][:, :3, :3], P(X, hand); Q = np.eye(3) - np.einsum('ni,nj->nij', a, a); A = np.einsum('nki,nkl,nlj->ij', h, Q, h); b = np.einsum('nki,nkl,nl->i', h, Q, o - w)
    g = np.linalg.solve(A + 1e-3 * np.eye(3), b); d = w + np.einsum('nij,j->ni', h, g) - o; u = (d * a).sum(1); return g, u, np.linalg.norm(d - a * u[:, None], axis=1).max()
span = lambda v, k=100, u='cm': f'{v.min() * k:.1f} to {v.max() * k:.1f} {u}'
def tree(F):
    def show(i, d):
        n = F.N[i]['name']; kids = [c for c in F.N[i].get('children', []) if c in F.name]; r = F.rest[n][0]
        print('  ' + '  ' * d + f"{n}{'':{max(1, 26 - 2 * d - len(n))}}at {r[0, 3] * 100:6.1f} {r[1, 3] * 100:6.1f} {r[2, 3] * 100:6.1f}" + (f'   {np.linalg.norm(r[:3, 3] - F.rest[F.N[F.up[i]]["name"]][0, :3, 3]) * 100:5.1f} from {F.N[F.up[i]]["name"]}' if F.up.get(i) in F.name else '')); [show(c, d + 1) for c in kids]
    [show(i, 0) for i in F.joints if F.up.get(i) not in F.name]
def main():
    names = [a for a in sys.argv[1:] if a[0] != '-'] or ['Rower', 'Drummer', 'Steersman']
    for f in names:
        F = File(f); R = {n: m[0, :3, 3] for n, m in F.rest.items()}; d = lambda a, b: np.linalg.norm(R[a] - R[b]) * 100
        worst = max(np.degrees(np.arccos(np.clip((np.trace(F.rest[F.name[i]][0, :3, :3].T @ F.bind[i][:3, :3]) - 1) / 2, -1, 1))) for i in F.joints); print(f'\n== {f}: {len(F.joints)} joints; rest pose and skin bind pose differ by {worst:.1f} degrees at most')
        if '--tree' in sys.argv or len(names) == 3 and f == 'Rower' or len(names) == 1: print('  joint tree, rest place in cm (ahead, up, right) and length'); tree(F)
        elif 'Rower' in names: print('  joints the Rower does not have:', ', '.join(n for n in F.name.values() if n not in File('Rower').name.values()) or 'none')
        print('  rest lengths in cm, left / right: ' + '; '.join(f'{k} {d(a + ".L", b + ".L"):.1f} / {d(a + ".R", b + ".R"):.1f}' for k, a, b in (('collar', 'clavicle', 'upper_arm'), ('upper arm', 'upper_arm', 'forearm'), ('forearm', 'forearm', 'hand'), ('thigh', 'thigh', 'shin'), ('shin', 'shin', 'foot'), ('foot', 'foot', 'toe'))) + f'; hips to neck {d("hips", "neck"):.1f}; shoulders {d("upper_arm.L", "upper_arm.R"):.1f} apart')
        print('  rest pose: hips', *np.round(R['hips'] * 100, 1), '| knees', *np.round(R['shin.L'] * 100, 1), '/', *np.round(R['shin.R'] * 100, 1), '| ankles', *np.round(R['foot.L'] * 100, 1), '/', *np.round(R['foot.R'] * 100, 1), '| ' + ('seated' if R['foot.L'][1] > R['hips'][1] - .7 else 'standing'))
        for a in F.j['animations']:
            t, X = F.clip(a); T = t[-1]; dt = np.diff(t); hands = np.linalg.norm(P(X, 'hand.L') - P(X, 'hand.R'), axis=1); loop = max(np.linalg.norm(X[n][0, :3, 3] - X[n][-1, :3, 3]) for n in X)
            move = {n: np.ptp(P(X, n), axis=0).max() for n in ('hips', 'foot.L', 'foot.R')}
            print(f"  {a['name']}: {len(t)} keys, {T:.3f} s, {1 / np.median(dt):.0f} per second, first = last within {loop * 1000:.1f} mm; wrists {span(hands)} apart; hips move {move['hips'] * 100:.1f} cm, ankles {move['foot.L'] * 100:.1f} / {move['foot.R'] * 100:.1f}")
            if 'paddle' in X:
                o, x = P(X, 'paddle'), axis(X, 'paddle'); tip = o + x * SHAFT; lean = np.degrees(np.arccos(np.clip(-x[:, 1], -1, 1))); side = np.degrees(np.arctan2(x[:, 0], -x[:, 1])); G = [held(X, 'paddle', 'hand.' + s) for s in 'LR']
                q = [np.degrees(np.arccos(np.clip(np.einsum('nki,nk->ni', X['hand.' + s][:, :3, :3], x) @ np.einsum('nki,nk->ni', X['hand.' + s][:, :3, :3], x)[0], -1, 1))).max() for s in 'LR']
                print(f'    paddle: shaft {span(lean, 1, "degrees")} from straight down, fore and aft {span(side, 1, "degrees")}, tip {span(tip[:, 1])} above the seat')
                for s, g, e in zip(('left ', 'right'), G, q): print(f'    {s} hand: holds the shaft {span(g[1])} below its top, {g[2] * 1000:.1f} mm off it at worst; that point in the hand is {np.round(g[0] * 100, 1)} cm; the shaft turns up to {e:.0f} degrees inside the hand')
                if a['name'] == 'Row':
                    w = tip[:, 1] < WATER; k = np.flatnonzero(np.diff(w.astype(int))); c = [t[i] + (WATER - tip[i, 1]) / (tip[i + 1, 1] - tip[i, 1]) * dt[i] for i in k]
                    print(f'    stroke rate: one stroke in {T:.2f} s = {60 / T:.0f} a minute at normal speed; tip crosses the water at ' + ', '.join(f'{v / T:.3f} ({"in" if not w[i] else "out"})' for v, i in zip(c, k)))
            if 'stick.L' in X:
                hits = []
                for s in 'LR':
                    o, x = P(X, 'stick.' + s), axis(X, 'stick.' + s); y = (o + x * STICK)[:, 1] - SKIN; g = held(X, 'stick.' + s, 'hand.' + s); k = int(y[:-1].argmin()); hits.append((t[k], s)); print(f'    {"left " if s == "L" else "right"} stick: tip {span(y)} above the drum skin (the ball is {BALL * 100:.1f} cm thick), lowest at {t[k] / T:.3f} of the clip; held {span(g[1])} from its end, {g[2] * 1000:.1f} mm off it at worst')
                if a['name'] == 'Drum': print(f'    drum rate: {len(hits)} hits in {T:.2f} s = {60 * len(hits) / T:.0f} a minute, one hand then the other')
main()
