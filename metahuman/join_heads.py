"""join_heads.py: puts the six men of jobs/water.py together. Only one real MetaHuman fits in this laptop, so the same pictures are filmed once without heads and once for each man; where a man's picture differs from the empty one, his is taken; where two differ, the one that differs more. Only for films made here: the game shows all of them at once.
Writes out/film/Water/<shot>_all_<picture>.png. Run: ~/.local/opt/hunyuan3d/env/bin/python metahuman/join_heads.py <shot> <men in sight, e.g. 5,1,0> [...]"""
import sys; from concurrent.futures import ThreadPoolExecutor; from pathlib import Path
import cv2, numpy as np
D = Path(__file__).resolve().parent / 'out/film/Water'; cv2.setNumThreads(1); ring = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
def join(shot, men, k):
    base = cv2.imread(str(D / f'{shot}_{k}.png')).astype('f4'); his = [cv2.imread(str(D / f'{shot}_m{m}_{k}.png')).astype('f4') for m in men]; d = np.stack([cv2.GaussianBlur(np.abs(h - base).max(2), (0, 0), 1.2) for h in his]); first = np.stack([cv2.GaussianBlur(x, (0, 0), 6) for x in d]).argmax(0); out = base.copy(); share = []
    for i, h in enumerate(his):
        core = cv2.morphologyEx(((d[i] > 14) & (first == i)).astype('u1'), cv2.MORPH_OPEN, ring(3)); n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(core, ring(9))); big = np.isin(lab, [q for q in range(1, n) if st[q, 4] > 150]) & (first == i)          # head, hands and their shadows; single sparks on the water stay as they are
        a = cv2.GaussianBlur(cv2.dilate(big.astype('u1'), ring(5)).astype('f4'), (0, 0), 1.5)[..., None]; out += (h - out) * a; share.append(100 * big.mean())
    cv2.imwrite(str(D / f'{shot}_all_{k}.png'), np.clip(out + .5, 0, 255).astype('u1')); return share
for shot, men in zip(sys.argv[1::2], sys.argv[2::2]):
    men = men.split(','); K = sorted(p.stem.rsplit('_', 1)[1] for p in D.glob(f'{shot}_[0-9]*.png'))
    with ThreadPoolExecutor(8) as ex: R = np.array(list(ex.map(lambda k: join(shot, men, k), K)))
    print(shot, len(K), 'pictures; part of the picture taken from each man, %:', {m: (r.min().round(2), r.max().round(2)) for m, r in zip(men, R.T)})
