"""pack.py: the recorded water (record.sh) as one picture for the graphics card, and the hull's outline by height.
water/out/field.exr: 16 cut-outs a row, 256 x 128 each: height (m), foam; water/out/hull.json: half the hull's breadth (cm) at 41 places from stern to bow and 9 heights, to cut the water out of the boat. Run: ~/.local/opt/hunyuan3d/env/bin/python water/pack.py"""
import json, subprocess, sys; from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / 'boat')); from hullform import section
R = json.loads((H / 'out/race.json').read_text()); n = len(R['pictures']); F = np.fromfile(H / 'out/field.bin', 'f4').reshape(n, R['nz'], R['nx'], 4); rows = -(-n // 16); A = np.zeros((rows * R['nz'], 16 * R['nx'], 3), 'f4')
for i, f in enumerate(F): r, c = divmod(i, 16); A[r * R['nz']:(r + 1) * R['nz'], c * R['nx']:(c + 1) * R['nx'], 0] = f[..., 0]; A[r * R['nz']:(r + 1) * R['nz'], c * R['nx']:(c + 1) * R['nx'], 1] = f[..., 3]
np.save(H / 'out/field.npy', A.astype('f2')); subprocess.run(['blender', '-b', '--factory-startup', '--python-expr', f"import OpenImageIO as o, numpy as np; a = np.load(r'{H}/out/field.npy'); s = o.ImageSpec(a.shape[1], a.shape[0], 3, 'half'); s.attribute('oiio:ColorSpace', 'Linear'); q = o.ImageOutput.create(r'{H}/out/field.exr'); q.open(r'{H}/out/field.exr', s); q.write_image(a); q.close()"], check=True, stdout=subprocess.DEVNULL); (H / 'out/field.npy').unlink()
Y = [-15, -8, 0, 5, 10, 15, 22, 30, 40]; T = []
for x in np.linspace(-600, 600, 41): z, y = [np.asarray(a)[0] for a in section(np.array([float(np.clip(x, -599.9, 599.9))]), np.linspace(0, 1, 400))[:2]]; o = np.argsort(y); T.append([round(float(np.interp(h, y[o], np.abs(z[o]))) if y.min() < h - .5 else 0., 1) for h in Y])
(H / 'out/hull.json').write_text(json.dumps(dict(heights=Y, half=T))); print('field', A.shape, 'highest', round(float(F[..., 0].max()), 3), 'most foam', round(float(F[..., 3].max()), 2)); print('amidships', T[20], 'bow', T[37])
