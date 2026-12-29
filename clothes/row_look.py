"""row_look.py: looks at a paddling robe from row_sim.py: numbers for the last stroke and a sheet of quick pictures.
  blender -b --factory-startup -t 6 -P clothes/row_look.py -- plain [--frames 0,4,8,12,16,20] [--views side,front,over]     -> clothes/out/row/<name>.jpg (about half a minute)"""
import json, math, subprocess, sys; from pathlib import Path
import bpy, numpy as np
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent / 'boat')]; import rowbody
from mathutils import Matrix, Vector; from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index('--') + 1:]; opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d; name = A[0]; O = HERE / 'out/row'; Z = np.load(O / f'{name}.npz'); C, F = Z['cloth'], Z['faces']; start, k0, n = int(Z['start']), int(Z['k0']), int(Z['n']); B = rowbody.Body(str(Z['who'])); B.clip('Row'); last = len(C) - 1 - n; FLIP = rowbody.FLIP; Z = {k: Z[k] for k in Z.files}
if Z.get('port', False): C = C * [-1, 1, 1]; F = F[:, ::-1]; FLIP = FLIP * [-1, 1, 1]; Z['bodyfaces'] = Z['bodyfaces'][:, ::-1]; [Z.update({k: Z[k] * [-1, 1, 1] if k.endswith('_v') else Z[k][:, ::-1]}) for k in list(Z) if k.startswith('boat_')]          # a port paddler is looked at in the mirror, so numbers and pictures compare with the other side
W = np.array(json.loads((rowbody.M / 'retarget_Rower_Row_tools.json').read_text())['tools']['paddle']); PM = rowbody.matrices({i: w for i, w in enumerate(W)}, range(len(W))); WATER = -12.
def shaft(i): m = PM[(k0 + i) % n]; p = m[:3, 3] * FLIP; d = m[:3, 2] * FLIP; return p, d
def skin(i): return B.skin(Z['bones'][i].astype(float)) * FLIP
def signed(P, v, f, reach):
    t = BVHTree.FromPolygons(v.tolist(), f.tolist()); r = np.full(len(P), reach)
    for i, p in enumerate(P.tolist()):
        h = t.find_nearest(p, reach)
        if h[0] is not None: r[i] = (P[i] - np.array(h[0])) @ np.array(h[1])
    return r
bf = Z['bodyfaces']; bf = bf[(bf < len(B.v)).all(1)]; rows = []
if 'stretch' in Z: print('stretched over 10 %, share of the cloth:', Z['stretch'][[20, 40, 50, 60, 73]].round(1).tolist(), '| last stroke', Z['stretch'][-n:].min().round(1), 'to', Z['stretch'][-n:].max().round(1), '| repeats to', np.percentile(np.linalg.norm(C[-1].astype(float) - C[-1 - n], axis=1), [50, 95]).round(1), 'cm')
for s in range(0, n, 3):
    i = last + s; X = C[i].astype(float); p, d = shaft(i - start); t = BVHTree.FromPolygons(X.tolist(), F.tolist()); hits, at, far = 0, p + d * 1., 116.
    while far > 0:
        h = t.ray_cast(at.tolist(), d.tolist(), far)
        if h[0] is None: break
        hits += 1; at = np.array(h[0]) + d * .05; far = 116 - (at - p) @ d
    b = signed(X, skin(i), bf, 3.); r = signed(X, Z['boat_rail_v'].astype(float), Z['boat_rail_f'], 3.); w = signed(X, Z['boat_planks_v'].astype(float), Z['boat_planks_f'], 2.); e = np.linalg.norm(X[F[:, 0]] - X[F[:, 1]], axis=1)
    out = X[:, 0] < Z['boat_rail_v'][:, 0].min(); rows.append([s, (b < -.1).mean() * 100, -b.min(), -r.min(), -w.min(), (X[X[:, 0] < Z['boat_rail_v'][:, 0].min(), 2] < WATER).sum(), X[out, 2].min() - WATER if out.any() else 99, hits, out.mean() * 100])
print('frame | % of cloth inside him | deepest cm | in the rail cm | in the planks cm | outboard points under water | lowest outboard cloth above water cm | cloth layers across the paddle | % of cloth outside the boat'); [print(' '.join(f'{x:8.1f}' for x in r)) for r in rows]
if '--numbers' in A: sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; mats = {}
def mesh(nm, v, f, col, smooth=True):
    m = bpy.data.meshes.new(nm); m.from_pydata((v / 100).tolist(), [], f.tolist()); o = bpy.data.objects.new(nm, m); sc.collection.objects.link(o); o.color = (*col, 1); m.shade_smooth() if smooth else None; return o
for k, c in (('planks', (.36, .22, .12)), ('rail', (.42, .06, .04)), ('bench', (.45, .30, .17)), ('floor', (.33, .24, .15))): mesh(k, Z[f'boat_{k}_v'].astype(float), Z[f'boat_{k}_f'], c, False)
wv = np.array([[-140, -170, WATER], [float(Z['boat_rail_v'][:, 0].min()) + 6, -170, WATER], [float(Z['boat_rail_v'][:, 0].min()) + 6, 90, WATER], [-140, 90, WATER]]); mesh('water', wv, np.array([[0, 1, 2], [0, 2, 3]]), (.10, .22, .25), False)
robe = mesh('robe', C[0].astype(float), F, (.62, .07, .05)); man = mesh('man', skin(0), B.f[:, ::-1], (.72, .52, .40)); head, hf = np.fromfile(rowbody.M / f"{Z['who']}_head.bin", '<f4', 24049 * 3, offset=8).reshape(-1, 3).astype(float), None; hb = (rowbody.M / f"{Z['who']}_head.bin").read_bytes(); nv, nt = np.frombuffer(hb, '<i4', 2); hf = np.frombuffer(hb, '<i4', nt * 3, 8 + 12 * nv).reshape(-1, 3); hf = hf[(hf < 24049).all(1)]; hi = B.names.index('head'); hh = mesh('head', head * FLIP, hf[:, ::-1], (.72, .52, .40))
bpy.ops.mesh.primitive_cylinder_add(radius=.017, depth=1.17, location=(0, 0, 0)); rod = bpy.context.object; rod.color = (.75, .55, .3, 1); bpy.ops.mesh.primitive_cube_add(size=1); blade = bpy.context.object; blade.scale = (.18, .014, .47); blade.color = (.75, .1, .06, 1)
sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light, sh.color_type, sh.show_shadows, sh.show_cavity, sh.cavity_type = 'STUDIO', 'OBJECT', True, True, 'BOTH'; sc.display.render_aa = '8'; sc.render.resolution_x = sc.render.resolution_y = int(opt('--px', 520)); sc.world = bpy.data.worlds.new('w'); sc.world.color = (.55, .57, .6); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = float(opt('--lens', 60))
AT = [float(x) for x in opt('--at', '-15,-42,30').split(',')]; V = dict(arm=(-260, -250, 70), side=(-420, -60, 60), front=(-150, -400, 90), over=(-200, -160, 330), back=(-190, 360, 120), inside=(330, -170, 130)); views = opt('--views', 'side,front,over').split(','); fr = [int(x) for x in opt('--frames', '0,4,8,12,16,20').split(',')]; files = []
def put(m, v): m.data.vertices.foreach_set('co', (v / 100).astype(np.float32).ravel()); m.data.update()
for s in fr:
    i = min(last + s, len(C) - 1) if '--from0' not in A else s; put(robe, C[i]); put(man, skin(i)); G = Z['bones'][i].astype(float) @ np.linalg.inv(B.rest); put(hh, (head @ G[hi][:3, :3].T + G[hi][:3, 3]) * FLIP); p, d = shaft(i - start); q = Vector(d).to_track_quat('Z', 'Y'); rod.location = Vector((p + d * 58.5) / 100); rod.rotation_euler = q.to_euler(); side = np.cross(d, [0, -1, 0]); side /= np.linalg.norm(side); R = np.stack([side, np.cross(d, side), d], 1); blade.matrix_world = Matrix.Translation(((p + d * 93.5) / 100).tolist()) @ Matrix(R.tolist()).to_4x4() @ Matrix.Diagonal((.18, .014, .47, 1)); hide = i < start; rod.hide_render = blade.hide_render = hide
    for w in views: e = Vector(V[w]) / 100; t = Vector(AT) / 100; cam.location = e; cam.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler(); f = O / f'_{name}_{s:02d}_{w}.png'; sc.render.filepath = str(f); bpy.ops.render.render(write_still=True); files.append((w, f))
subprocess.run(['magick', 'montage', *[str(f) for w in views for v, f in files if v == w], '-tile', f'{len(fr)}x{len(views)}', '-geometry', '+4+4', '-quality', '88', str(O / f'{name}.jpg')], check=True); [f.unlink() for _, f in files]; print('sheet', O / f'{name}.jpg')
