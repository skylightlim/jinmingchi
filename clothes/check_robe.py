"""check_robe.py: does anything of the red outfit (C) poke through? Signed distance in cm of the finished parts to his skin and to each other.
  blender -b --factory-startup -t 4 -P clothes/check_robe.py -- C [Bo]      (after sew.py and regalia.py, or refit.py; about 20 seconds)"""
import sys; from pathlib import Path
import bpy, numpy as np
from mathutils import bvhtree
sys.path.insert(0, str(Path(__file__).resolve().parent)); import sew
WHO = (sys.argv[sys.argv.index('--') + 2:] or ['Kelvin'])[0]; TAG = '' if WHO == 'Kelvin' else '_' + WHO
bpy.ops.wm.read_factory_settings(use_empty=True)
def mesh(k):
    with bpy.data.libraries.load(str(sew.OUT / f"{k.split('_')[0]}{TAG}.blend")) as (a, b): b.objects = [k.split('_')[0] + TAG + ('_sim' if k.endswith('_sim') else '')]
    m = b.objects[0].data; v = np.empty(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', v); m.calc_loop_triangles(); f = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', f); return v.reshape(-1, 3).astype(float) * 100, f.reshape(-1, 3)
def skin(tag):
    v, f = sew.read_bin(sew.MH / f'{WHO}{tag}.bin'); f = f[(f < 24049).all(1)] if tag == '_head' else f; v = v * [1, -1, 1]; a = v[f]; return v, f if np.einsum('ij,ij->i', a[:, 0], np.cross(a[:, 1], a[:, 2])).sum() > 0 else f[:, ::-1]      # faces outwards
tree = lambda v, f: bvhtree.BVHTree.FromPolygons(v.tolist(), f.tolist()); rng = np.random.default_rng(1); bad = 0
def rims(v, f): e, c = sew.edges_of(f); r = np.zeros(len(v), bool); r[np.unique(e[c == 1])] = True; return r
def test(name, pts, below, want=0.0, reach=4.0, most=9000, sign=1, near_rim=False):
    global bad
    v, f = below; t = tree(v, f); r = rims(v, f); pts = pts[rng.permutation(len(pts))[:most]]; s, w = [], []
    for p in pts:
        q, n, i, d = t.find_nearest(p.tolist(), reach)
        if q is None or (not near_rim and r[f[i]].any()): continue
        s.append(sign * float((p - np.array(q)) @ np.array(n))); w.append(p)
    s, w = np.array(s), np.array(w); k = s < want; ok = k.mean() < .002; bad += not ok; print(f"{'ok  ' if ok else 'LOOK'} {name:38s} nearest {s.min():6.2f} cm, wrong {k.mean() * 100:5.2f} % of {len(s)}" + (f', worst at {w[s.argmin()].round(0)}' if k.any() else ''))
def covered(name, v, f, sel, over, reach):
    """from the skin straight outwards one must meet the hat or the boot"""
    global bad
    a = v[f]; fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); n = np.zeros_like(v); [np.add.at(n, f[:, i], fn) for i in range(3)]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; t = tree(*over); ids = np.flatnonzero(sel); w = np.array([v[i] for i in ids if t.ray_cast((v[i] - n[i] * .02).tolist(), n[i].tolist(), reach)[0] is None]); ok = len(w) < .002 * len(ids); bad += not ok; print(f"{'ok  ' if ok else 'LOOK'} {name:38s} bare {len(w) / len(ids) * 100:5.2f} % of {len(ids)}" + (f', for example at {w[len(w) // 2].round(0)}' if len(w) else ''))
body, head = skin('_rest'), skin('_head'); a = body[0][body[1]]; kelvin = sew.read_bin(sew.MH / 'Kelvin_head.bin')[0] * [1, -1, 1]; up = (head[0] - kelvin)[kelvin[:, 2] > 170].mean(0); both = np.r_[body[0], head[0]], np.r_[body[1], head[1] + len(body[0])]
z = np.load(sew.CACHE / 'C2_sim.npz'); robe = (z['xw'], z['fw']) if not TAG else mesh('C2_sim'); C1, C0, hat, belt, boot, gold = (mesh(k) for k in ('C1', 'C0', 'C3', 'C4', 'C5', 'C6'))
test('robe over his skin', robe[0], both); t_, k_ = tree(*robe), tree(*both); seen = np.array([t_.ray_cast(p.tolist(), k_.find_nearest(p.tolist())[1], 4)[0] is None and t_.ray_cast(p.tolist(), -k_.find_nearest(p.tolist())[1], 4)[0] is None for p in C0[0]]); test('white collar and cuffs, where seen, over skin', C0[0][seen], both, want=-.05); test('white skirt under the robe', C1[0], robe, sign=-1); test('white collar and cuffs under the robe', C0[0], robe, want=-.02, sign=-1)
covered('hat over his scalp', *head, (head[0][:, 2] > 172.5 + up[2]) & (head[0][:, 1] > -12 + up[1]), hat, 14); covered('boots over his feet', *body, body[0][:, 2] < 32, boot, 12); test('belt over the robe', belt[0][belt[0][:, 2] > 99], robe, want=-.35); test('gold over the robe', gold[0], robe, want=.02)
print('everything fits' if not bad else f'{bad} to look at')
