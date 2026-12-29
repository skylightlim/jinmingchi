"""rowbody.py: a crew member's body in any frame of his clips, from what metahuman/jobs/rowbody.py wrote. cm, seat top at z = 0, he faces -y, his left is +x (Blender's way round, like sew.py).
  ~/.local/opt/hunyuan3d/env/bin/python clothes/rowbody.py Kelvin      tests it against the engine's own posed body"""
import json, struct, sys; from pathlib import Path
import numpy as np
M = Path(__file__).resolve().parent.parent / 'metahuman/out'
def matrices(D, names):
    a = np.array([D[b] for b in names]); x, y, z, w = (a[:, 3:] / np.linalg.norm(a[:, 3:], axis=1)[:, None]).T; m = np.tile(np.eye(4), (len(a), 1, 1)); m[:, :3, 3] = a[:, :3]
    m[:, :3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]).transpose(2, 0, 1); return m
class Body:
    def __init__(s, who):
        b = (M / f'{who}_skin.bin').read_bytes(); n, t, q = struct.unpack('<iii', b[:12]); at = 12
        def take(k, d): nonlocal at; a = np.frombuffer(b, d, k, at); at += 4 * k; return a
        s.v = take(n * 3, '<f4').reshape(-1, 3).astype(float); s.f = take(t * 3, '<i4').reshape(-1, 3); own = take(q * 3, '<f4').reshape(-1, 3); w = take(q * 8, '<f4').reshape(-1, 8).astype(float); i = take(q * 8, '<i4').reshape(-1, 8)
        assert n == q and np.abs(own - s.v).max() < .01, ('the weights belong to other points', np.abs(own - s.v).max() if n == q else (n, q)); s.who, s.w, s.i = who, w / w.sum(1, keepdims=True), i; s.names = [x[1] for x in sorted(((int(a), b) for a, b in json.loads((M / f'{who}_skin_bones.json').read_text()).items()))]; s.C = {}
    def clip(s, c, tilt=True, grip=True):
        if c not in s.C or s.C[c]['as'] != (tilt, grip):          # the same clip may be asked for with and without the lean, grip and tilt
            J = json.loads((M / f'{s.who}_{c}_bones.json').read_text()); s.C[c] = J; J['as'] = (tilt, grip); s.parent = [s.names.index(J['parent'][b]) if J['parent'][b] in s.names else -1 for b in s.names]; s.rest = matrices(J['rest'], s.names); s.back = np.linalg.inv(s.rest); J['m'] = np.array([matrices(f, s.names) for f in J['frames']])
            if c in ('Drum', 'Steer', 'Row') and grip:          # his hands closed round the real wood (grip.py); kept in out/<who>_<clip>_grip.npy until grip.py or the clip changes
                import grip as g_; k = M / f'{s.who}_{c}_grip.npy'; new = max(p.stat().st_mtime for p in (Path(g_.__file__), M / f'{s.who}_{c}_bones.json', *M.glob(f'retarget_*_{c}_tools.json')))
                if k.exists() and k.stat().st_mtime > new: J['m'] = np.load(k)
                else: J['m'] = g_.hold(s, J['m'], g_.sticks(M)) if c == 'Drum' else g_.steer(s, J['m'], g_.oar(M)) if c == 'Steer' else g_.row(s, J['m'], g_.paddle(M)); np.save(k, J['m'])
            t = M / f'{s.who}_{c}_tilt.json'; tilt and t.exists() and s.lean(J['m'], json.loads(t.read_text())['tilt'])
        return s.C[c]['m']
    def mirror(s, G):
        """the same movement on the other side of the boat: every bone does what its partner on the other side did, mirrored. How the bone axes lie does not matter, only that the resting body is much the same left and right (Bo's hands are 1 cm apart, his skin .6)"""
        other = [s.names.index(b[:-2] + {'_l': '_r', '_r': '_l'}[b[-2:]]) if b[-2:] in ('_l', '_r') else i for i, b in enumerate(s.names)]; m = np.diag([-1., 1, 1, 1]); d = np.abs(s.rest[other][:, :3, 3] * [-1, 1, 1] - s.rest[:, :3, 3]).max(); assert d < 1.2, ('the resting skeleton is not symmetrical', d); return m @ (G[..., other, :, :] @ s.back[other]) @ m @ s.rest
    def lean(s, m, T):
        """the head tilted for the hat (hat_tilt.py): a third of it at each of neck_01, neck_02 and head, in the chest's axes"""
        k = [s.names.index(b) for b in ('neck_01', 'neck_02', 'head')]; c = s.names.index('spine_05'); below = [{b} for b in k]
        for _ in range(12):
            for i, p in enumerate(s.parent): [b.add(i) for b in below if p in b]
        for g, (p, r) in zip(m, np.radians(np.asarray(T, float)) / 3):
            a = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]]); b = np.array([[np.cos(r), 0, np.sin(r)], [0, 1, 0], [-np.sin(r), 0, np.cos(r)]]); C = (g[c] @ s.back[c])[:3, :3]; R = C @ b @ a @ C.T
            for i, b_ in zip(k, below): o = g[i, :3, 3].copy(); j = list(b_); g[j, :3, 3] = (g[j, :3, 3] - o) @ R.T + o; g[j, :3, :3] = R @ g[j, :3, :3]
    def skin(s, G, v=None, w=None, i=None):
        """points in the engine's axes, bent by bones G"""
        v, w, i = (s.v, s.w, s.i) if v is None else (v, w, i); T = G @ s.back; A = np.einsum('nk,nkab->nab', w, T[i][:, :, :3]); return np.einsum('nab,nb->na', A[:, :, :3], v) + A[:, :, 3]
FLIP = np.array([1., -1, 1])
class Head:
    """neck and chest of Epic's head model: the body model has none, it is cut out there. It hangs on the body's bones of the same name, its other bones go with their parent (as the engine does it). From metahuman/jobs/rowdress.py, "head": true"""
    def __init__(s, B):
        J = json.loads((M / f'{B.who}_headskin.json').read_text()); s.p = np.array(J['points']); s.f = np.array(J['triangles']); s.w, s.i = np.zeros((len(s.p), 8)), np.zeros((len(s.p), 8), int)
        for k, x in enumerate(J['weights']): s.w[k, :len(x)], s.i[k, :len(x)] = [y[0] for y in x], [y[1] for y in x]
        s.w /= s.w.sum(1, keepdims=True); s.b = sorted(J['bones'], key=lambda b: b['i']); s.back = np.linalg.inv(matrices({k: b['rest'] for k, b in enumerate(s.b)}, range(len(s.b)))); s.own = [B.names.index(b['name']) if b['name'] in B.names else -1 for b in s.b]
        a = (s.p * FLIP)[s.f]; n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); c = a.mean(1) - np.linalg.inv(B.back[B.names.index('neck_01')])[:3, 3] * FLIP; c[:, 2] = 0; s.f = s.f if np.einsum('ij,ij->i', n, c).sum() > 0 else s.f[:, ::-1]          # outward in the mirrored axes of the cloth
    def points(s, G, out=0.0):
        """in the engine's axes, out cm outside the skin"""
        T = np.zeros((len(s.b), 4, 4))
        for k, b in enumerate(s.b): T[k] = G[s.own[k]] @ s.back[k] if s.own[k] >= 0 else T[b['parent']] if b['parent'] >= 0 else np.eye(4)
        A = np.einsum('nk,nkab->nab', s.w, T[s.i]); q = np.einsum('nab,nb->na', A[:, :3, :3], s.p) + A[:, :3, 3]
        if out: x = q * FLIP; a = x[s.f]; n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); n = np.stack([sum(np.bincount(s.f[:, c], n[:, k], len(q)) for c in range(3)) for k in range(3)], 1); q = (x + out * n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]) * FLIP
        return q


def turns(ms):
    """matrices to turns x, y, z, w without jumps of sign"""
    q = []
    for m in ms: w, v = np.linalg.eigh(np.array([[m[0, 0] - m[1, 1] - m[2, 2], m[0, 1] + m[1, 0], m[0, 2] + m[2, 0], m[2, 1] - m[1, 2]], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], m[1, 2] + m[2, 1], m[0, 2] - m[2, 0]], [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], m[1, 0] - m[0, 1]], [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3); a = v[:, 3]; q.append(a if not q or a @ q[-1] > 0 else -a)
    return np.array(q)


if __name__ == '__main__' and {'port', 'hat'} & set(sys.argv):          # rowbody.py Kelvin Row port -> out/<who>_<clip>_Port_keys.json (every bone from its parent, for metahuman/jobs/port.py) and ..._Port_bones.json (where the bones are, for checks). hat: the same for the clip as it is, with the head tilted for the hat (..._Hat_...)
    who, clip = sys.argv[1:3]; B = Body(who); G0 = B.clip(clip); port = 'port' in sys.argv; new = 'Port' if port else 'Hat'; G = B.mirror(G0) if port else G0
    if port:
        a, b = B.skin(G0[5]) * [-1, 1, 1], B.skin(G[5]); from scipy.spatial import cKDTree; d = cKDTree(a).query(b)[0]; own = cKDTree(B.v * [-1, 1, 1]).query(B.v)[0].max(); print('mirrored body against the mirror image: middle', np.median(d).round(3), 'worst', d.max().round(3), 'cm; his two halves at rest differ by', own.round(3)); assert d.max() < own + .3
    L = np.array([G[:, i] if p < 0 else np.linalg.inv(G[:, p]) @ G[:, i] for i, p in enumerate(B.parent)]); r = np.array([B.rest[i] if p < 0 else np.linalg.inv(B.rest[p]) @ B.rest[i] for i, p in enumerate(B.parent)])
    json.dump({b: dict(at=L[i][:, :3, 3].round(5).tolist(), turn=turns(L[i][:, :3, :3]).round(7).tolist(), still=bool(np.abs(L[i] - r[i]).max() < 2e-3)) for i, b in enumerate(B.names)}, open(M / f'{who}_{clip}_{new}_keys.json', 'w'))
    json.dump(dict(rest={b: [*B.rest[i, :3, 3].tolist(), *turns(B.rest[i:i + 1, :3, :3])[0].tolist()] for i, b in enumerate(B.names)}, frames=[{b: g[i, :3, 3].round(5).tolist() for i, b in enumerate(B.names)} for g in G]), open(M / f'{who}_{clip}_{new}_bones.json', 'w')); print(who, clip, new, 'written', len(G), 'frames,', sum(np.abs(L[i] - r[i]).max() >= 2e-3 for i in range(len(L))), 'bones move')
elif __name__ == '__main__' and 'keys' in sys.argv:          # rowbody.py Kelvin Row keys -> out/<who>_<clip>_hat.json: neck and head of the clip with the tilt for the hat, for metahuman/jobs/rowdress.py
    who, clip = sys.argv[1:3]; B = Body(who); G = B.clip(clip); R = {}
    for b in ('neck_01', 'neck_02', 'head'):
        i = B.names.index(b); L = np.linalg.inv(G[:, B.parent[i]]) @ G[:, i]; q = []
        for m in L[:, :3, :3]:
            w, v = np.linalg.eigh(np.array([[m[0, 0] - m[1, 1] - m[2, 2], m[0, 1] + m[1, 0], m[0, 2] + m[2, 0], m[2, 1] - m[1, 2]], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], m[1, 2] + m[2, 1], m[0, 2] - m[2, 0]], [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], m[1, 0] - m[0, 1]], [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3); a = v[:, 3]; q.append((a if not q or a @ q[-1] > 0 else -a))
        R[b] = dict(at=L[:, :3, 3].round(5).tolist(), turn=np.array(q).round(7).tolist())
    (M / f'{who}_{clip}_hat.json').write_text(json.dumps(R)); print('neck and head written', len(G), 'frames')
elif __name__ == '__main__':
    B = Body(sys.argv[1]); G = B.clip('Row'); e = np.fromfile(M / f'{sys.argv[1]}_Row_first.bin', '<f4').reshape(-1, 3); d = np.linalg.norm(B.skin(G[0]) - e, axis=1); print('against the engine: worst', d.max().round(3), 'cm, middle', np.median(d).round(4)); r = np.linalg.norm(B.skin(B.rest) - B.v, axis=1).max(); print('rest pose worst', r.round(4)); assert np.percentile(d, 99) < .1 and d.max() < .3 and r < .05
    P = np.array([B.skin(g) for g in G]); print('Row: x', P[..., 0].min().round(1), P[..., 0].max().round(1), 'y', P[..., 1].min().round(1), P[..., 1].max().round(1), 'z', P[..., 2].min().round(1), P[..., 2].max().round(1), '| loop closes to', np.linalg.norm(P[0] - P[-1], axis=1).max().round(3)); h = [B.names.index(k) for k in ('hand_r', 'hand_l', 'head', 'pelvis')]; [print(B.names[k], G[:, k, :3, 3].min(0).round(1), G[:, k, :3, 3].max(0).round(1), 'fastest', (np.linalg.norm(np.diff(G[:, k, :3, 3], axis=0), axis=1).max() * 24 / 100).round(2), 'm/s') for k in h]
