"""swing.py: how the chime moves and sounds when the dragon blows at it -> chime/out/swing.json (place and turn of every part, 24 pictures a second), chime/out/sound/{chime,breath}.wav, bell_0..5.wav, jingle_0..3.wav (48 kHz)
Every part is a pendulum on its own hinge, shaken by the part above it; the breath pushes all of them, each bell a little later and with its own gusts. A tongue has 4.2 cm of room in its bell: when it touches, that is one stroke, as loud as it was fast.
The game can run the same few lines live (step()). Run: ~/.local/opt/hunyuan3d/env/bin/python chime/swing.py [--look x.png]"""
import json, sys; from pathlib import Path
import numpy as np
O = Path(__file__).resolve().parent / 'out'; L = json.loads((O / 'chime.json').read_text()); NAMES = [p['name'] for p in L]; ID = {n: i for i, n in enumerate(NAMES)}; N = len(L); UP = [ID.get(p['on'], -1) for p in L]; AT = np.array([p['at'] for p in L]); TURN = np.radians([p['turn'] for p in L]); BELL = [ID[f'bell{k}'] for k in range(6)]; BALL = [ID[f'ball{k}'] for k in range(6)]
G, RATE, FPS, LAST = 981., 480, 24, 12.; BLOW, LONG_ = 1.5, 2.6                          # the breath starts at 1.5 s and lasts 2.6 s
kind = lambda n: n.rstrip('0123456789'); K = dict(hang=(120, .05, 42), canopy=(56, .06, 80), bell=(37, .05, 185), ball=(33, .09, 330), rod=(33, .09, 60), tablet=(48, .09, 165), tassel=(52, .34, 380))          # length of the pendulum (cm), damping, push of the breath (cm/s2)
LEN, DAMP, PUSH = (np.array([K[kind(n)][i] for n in NAMES], float) for i in range(3)); W0 = np.sqrt(G / LEN); ROOM, DEEP = 4.2, 11.6; smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def gusts(n, seed, fast):
    r = np.random.default_rng(seed); f = np.r_[r.uniform(.25, .6, 2), r.uniform(.7, 1.1, 2), r.uniform(1.6, 3.2, 2)] * fast; p = r.uniform(0, 6.283, 6); t = np.arange(n) / RATE; return (np.sin(2 * np.pi * f[:, None] * t + p[:, None]) * np.array([1, 1, 1.2, 1.2, .5, .5])[:, None]).sum(0) / 3.2
def breath(t): return smooth(BLOW, BLOW + .28, t) * (1 + .28 * np.exp(-((np.asarray(t) - BLOW - .35) / .22) ** 2)) * (1 - smooth(BLOW + LONG_ - .5, BLOW + LONG_ + .9, t))


def run():
    n = int(LAST * RATE); dt = 1 / RATE; T = np.arange(n) * dt; u, v = np.zeros((N, 2)), np.zeros((N, 2)); bend, vb = np.zeros(2), np.zeros(2); yaw = vy = 0.; F, hits, slide = [], [], np.zeros((n, 6)); own = np.stack([gusts(n, 10 + i, 1.) for i in range(N)]); side = np.stack([gusts(n, 60 + i, 1.) for i in range(N)]); air = np.stack([gusts(n, 90 + i, .8) for i in range(2)]); arm = [AT[b][:2] for b in BELL]; last = np.zeros(6)
    late = np.zeros(N); late[BELL] = [.10 - a[0] / 900 * -1 for a in arm]; late[BALL] = late[BELL] + .05; late[ID['tassel']] = .12; r0 = np.random.default_rng(7); u += r0.normal(size=u.shape) * .012
    for i in range(n):
        t = T[i]; a = np.zeros((N, 2)); acc_h = np.zeros((N, 2)); w = breath(t - late); light = 5. * np.stack([.6 + air[0, i] + .35 * own[:, i], air[1, i] + .35 * side[:, i]], 1); push = PUSH * w ** 2 * (1 + .62 * own[:, i]); force = np.stack([push, PUSH * w * .42 * side[:, i]], 1) + light
        for j in range(N):                                                                  # parents come first in the list
            p = UP[j]
            if p >= 0: acc_h[j] = acc_h[p] + a[p] * -AT[j, 2]
            a[j] = -(W0[j] ** 2) * u[j] - 2 * DAMP[j] * W0[j] * v[j] - acc_h[j] / LEN[j] * .8 + force[j] / LEN[j]
        v += a * dt; u += v * dt; k = ID['tassel']; ab = -(6.2 ** 2) * (bend - u[k]) - 2 * .22 * 6.2 * (vb - v[k]) + np.array([w[k] ** 2 * (1 + .8 * own[k, i]), .5 * w[k] * side[k, i]]) * 16; vb += ab * dt; bend += vb * dt; vy += (-(1.7 ** 2) * yaw - 2 * .12 * 1.7 * vy + .55 * w[1] * side[1, i] + .02 * air[1, i]) * dt; yaw += vy * dt
        for q, (b, c) in enumerate(zip(BELL, BALL)):
            d, s = (u[c] - u[b]) * DEEP, (v[c] - v[b]) * DEEP; r = np.hypot(*d); slide[i, q] = np.hypot(*(v[c] - (v[b] if i else 0)))
            if r > ROOM:
                m = d / r; s_ = s @ m; u[c] -= m * (r - ROOM) / DEEP
                if s_ > 0:
                    v[c] -= m * s_ * 1.45 / DEEP; v[b] += m * s_ * .10 / DEEP
                    if s_ > 3 and t - last[q] > .09: hits.append((t, q, s_)); last[q] = t
        if i % (RATE // FPS) == 0: F.append((u.copy(), yaw, bend.copy() - u[k], float(breath(t))))
    return F, hits, slide


def frames(F):
    """hinge and turn of every part in space (cm; axes of chime.py)"""
    R = []
    for u, yaw, bend, w in F:
        P, M = [None] * N, [None] * N
        for j in range(N):
            d = np.r_[u[j], -1.]; d /= np.linalg.norm(d); z = -d; c = z[2]; x = np.cross([0, 0, 1.], z); K_ = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]]); tilt = np.eye(3) + K_ + K_ @ K_ / (1 + c); a = TURN[j] + yaw * (1 if j else .35); s, k = np.sin(a), np.cos(a); M[j] = tilt @ np.array([[k, -s, 0], [s, k, 0], [0, 0, 1.]]); p = UP[j]; P[j] = np.zeros(3) if p < 0 else P[p] + M[p] @ (AT[j] if TURN[p] == 0 else AT[j])
        R.append(dict(at=np.round(P, 3).tolist(), turn=np.round(M, 5).tolist(), bend=np.round(bend, 4).tolist(), wind=round(w, 3)))
    return R


SR = 48000; NOTES = [1174.7, 1318.5, 1480.0, 1760.0, 1975.5, 2349.3]                          # 宫商角徵羽 on D and the octave
def tone(f, k, force=1.):
    """a small cast bronze bell: partials of a bell, each a close pair that beats, high ones die first and only sound when struck hard"""
    r = np.random.default_rng(k + 3); t = np.arange(int(4.2 * SR)) / SR; y = np.zeros(len(t))
    for m, a, d in ((.5, .42, 2.6), (1., 1., 1.9), (1.19, .34, 1.4), (1.51, .26, 1.0), (2.0, .62, .95), (2.74, .24, .55), (3.02, .20, .45), (4.16, .16, .26), (5.43, .11, .16), (6.8, .08, .10), (8.3, .05, .06)):
        g = f * m * (1 + r.normal() * .002)
        if g < 19000: a = a * force ** (.25 * m); y += a * np.exp(-t * 3.2 / d) * (np.sin(2 * np.pi * g * t + r.uniform(0, 6.28)) * .62 + np.sin(2 * np.pi * (g + r.uniform(.5, 1.6)) * t + r.uniform(0, 6.28)) * .38)
    c = r.normal(size=len(t)) * np.exp(-t / .0022) * .30 * force; return (y + np.convolve(c, [1, -1], 'same')) * (1 - np.exp(-t / .0006)) * .30
def jingle(k): r = np.random.default_rng(40 + k % 97); t = np.arange(int(.35 * SR)) / SR; return sum(a * np.exp(-t / d) * np.sin(2 * np.pi * f * t + r.uniform(0, 6.28)) for f, a, d in ((r.uniform(4300, 5600), .5, .055), (r.uniform(6100, 7600), .8, .04), (r.uniform(8200, 9900), .5, .028), (r.uniform(11000, 13000), .3, .018))) * (1 - np.exp(-t / .0004)) * .11
def lake(y, seed=1):
    """open air over water: a few faint early echoes and a short soft tail"""
    from scipy.signal import fftconvolve, butter, sosfilt
    r = np.random.default_rng(seed); t = np.arange(int(1.5 * SR)) / SR; h = r.normal(size=(2, len(t))) * np.exp(-t / .33) * .010 * np.minimum(t / .03, 1); h = sosfilt(butter(2, [250, 5200], 'band', fs=SR, output='sos'), h, axis=1); [h.__setitem__((c, int(d * SR)), h[c, int(d * SR)] + g) for c, d, g in ((0, .031, .10), (1, .043, .09), (0, .083, .06), (1, .097, .055), (0, .171, .03), (1, .190, .03))]; return y + np.stack([fftconvolve(y[c], h[c])[:y.shape[1]] for c in (0, 1)])
def write(name, y, peak=None):
    import wave; y = np.atleast_2d(y); y = y if peak is None else y / np.abs(y).max() * peak; q = np.round(np.clip(y, -1, 1) * 32767).astype('<i2').T; w = wave.open(str(O / 'sound' / name), 'wb'); w.setnchannels(q.shape[1]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(q.tobytes()); w.close()
def sound(hits, slide):
    from scipy.signal import butter, sosfilt
    (O / 'sound').mkdir(exist_ok=True); n = int((LAST + .5) * SR); y = np.zeros((2, n)); B = [[tone(f, k, h) for h in (.35, .6, 1.)] for k, f in enumerate(NOTES)]; J = [jingle(k) for k in range(24)]; r = np.random.default_rng(3)
    def put(s, t, g, pan): i = int(t * SR); m = min(len(s), n - i); y[0, i:i + m] += s[:m] * g * np.cos((pan + 1) * np.pi / 4); y[1, i:i + m] += s[:m] * g * np.sin((pan + 1) * np.pi / 4)
    top = max([h[2] for h in hits], default=1); order = (0, 2, 4, 1, 3, 5)
    for t, q, s in hits: e = (s / top) ** .75; put(B[order[q]][0 if e < .45 else 1 if e < .75 else 2], t, .25 + .75 * e, .55 * np.cos(q * np.pi / 3))
    for q in range(6):
        for i in np.nonzero(r.random(len(slide)) < np.clip(slide[:, q] - 1.1, 0, 4) * 6 / RATE)[0]: put(J[r.integers(24)], i / RATE + r.random() / RATE, r.uniform(.25, .8) * min(1, slide[i, q] / 4), .5 * np.cos(q * np.pi / 3))
    y = lake(y); write('chime.wav', y, .80); [write(f'bell_{k}.wav', B[k][2], .8) for k in range(6)]; [write(f'jingle_{k}.wav', s, .5) for k, s in enumerate(J[:4])]
    t = np.arange(n) / SR; e = breath(t + .45); z = r.normal(size=(2, n)); low, mid, high = (sosfilt(butter(2, b, 'band', fs=SR, output='sos'), z, axis=1) for b in ((70, 260), (300, 1100), (1400, 5200))); s = np.interp(t, np.arange(len(slide)) / RATE, gusts(len(slide), 5, 1.4)); growl = np.sin(2 * np.pi * np.cumsum(58 + 9 * s) / SR) * (1 + .6 * np.sin(2 * np.pi * 23 * t)); w = (low * 2.6 * e ** 1.2 + mid * (1.5 + .7 * s) * e ** 1.6 + high * (.55 + .3 * s) * e ** 2.4) + growl * .22 * e ** 1.5; write('breath.wav', lake(w), .62); return y


if __name__ == '__main__':
    F, hits, slide = run(); json.dump(dict(names=NAMES, meshes=[p['mesh'] for p in L], fps=FPS, blow=[BLOW, LONG_], hits=[[round(float(a), 3), int(b), round(float(c), 1)] for a, b, c in hits], frames=frames(F)), open(O / 'swing.json', 'w')); sound(hits, slide); deg = np.degrees(np.arctan([np.hypot(*f[0].T) for f in F])); print(len(F), 'pictures;', len(hits), 'strokes, first', round(hits[0][0], 2) if hits else None, 'last', round(hits[-1][0], 2) if hits else None, 'per bell', np.bincount([h[1] for h in hits], minlength=6), 'speed', round(min(h[2] for h in hits)), '-', round(max(h[2] for h in hits)))
    for n in ('hang', 'canopy', 'bell0', 'bell3', 'ball0', 'rod', 'tablet', 'tassel'): d = deg[:, ID[n]]; print(f'{n:8s} before the breath {d[:36].max():5.1f}  most {d.max():5.1f}  at the end {d[-24:].max():5.1f} degrees')
    print('strokes in each second', np.bincount([int(h[0]) for h in hits], minlength=12)); print('tassel end bends', round(max(np.hypot(*f[2]) for f in F), 2), ' canopy turns', round(np.degrees(max(abs(f[1]) for f in F)), 1))
