"""cheers_look.py: quick look at the six cheers (cheers.py) without robes, all men side by side: a sheet of pictures and a film.
  blender -b --factory-startup -P clothes/cheers_look.py -- <out without ending> [--frames 0,6,12,...] [--only spear,wave] [--film] [--from front|side|quarter|left] [--robe: with the robes of row_sim.py, out/row/<run>CheerRun.npz]"""
import subprocess, sys, tempfile; from pathlib import Path
import bpy, numpy as np
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE)]; import rowbody
from mathutils import Matrix, Vector
A = sys.argv[sys.argv.index('--') + 1:]; opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d; FLIP = rowbody.FLIP; M = rowbody.M
ALL = (('pump', 'Kelvin', 0), ('spear', 'Bo', 1), ('wave', 'Bo', 0), ('roar', 'Kelvin', 1), ('sticks', 'Kelvin', 0), ('fist', 'Kelvin', 0)); ONLY = opt('--only', '').split(',') if opt('--only') else [a for a, *_ in ALL]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def mesh(nm, v, f, col):
    m = bpy.data.meshes.new(nm); m.from_pydata((v / 100).tolist(), [], f.tolist()); o = bpy.data.objects.new(nm, m); sc.collection.objects.link(o); o.color = (*col, 1); m.shade_smooth(); return o
def put(o, v): o.data.vertices.foreach_set('co', (v / 100).astype(np.float32).ravel()); o.data.update()
def rod(r, z0, z1, col, wide=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=r / 100, depth=(z1 - z0) / 100) if wide is None else bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object
    if wide is not None: o.data.transform(Matrix.Diagonal((wide / 100, .014, (z1 - z0) / 100, 1)))
    o.data.transform(Matrix.Translation((0, 0, (z0 + z1) / 200))); o.color = (*col, 1); return o
RUN = dict(pump='Kelvin_', spear='Bo_Port', wave='Bo_', roar='Kelvin_Port', sticks='Kelvin_Drum', fist='Kelvin_Steer'); men = []; at = 0
for st, who, port in ALL:
    f = M / f'{who}_cheer_{st}.npz'
    if st not in ONLY or not f.exists(): continue
    Z = np.load(f); B = rowbody.Body(who); B.clip('Row'); G = Z['bones']; T = Z['tools']; m = np.diag([-1., 1, 1, 1])
    if port: G = B.mirror(G); T = m @ T @ m
    hb = (M / f'{who}_head.bin').read_bytes(); nv, nt = np.frombuffer(hb, '<i4', 2); H = np.frombuffer(hb, '<f4', nv * 3, 8).reshape(-1, 3).astype(float)[:24049]; hf = np.frombuffer(hb, '<i4', nt * 3, 8 + 12 * nv).reshape(-1, 3); hf = hf[(hf < 24049).all(1)]; hat = np.load(HERE / f"out/row/hat{'' if who == 'Kelvin' else '_' + who}.npy").astype(float) * FLIP
    import bmesh
    b = bmesh.new(); [b.verts.new(p) for p in hat[np.abs(hat[:, 0]) < 11]]; bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.delete(b, geom=[x for x in b.verts if not x.link_faces], context='VERTS'); bmesh.ops.triangulate(b, faces=b.faces); b.verts.index_update(); hv = np.array([p.co[:] for p in b.verts]); hf2 = np.array([[p.index for p in q.verts] for q in b.faces]); b.free()
    low = np.array([0, 0, -78.]) if st == 'fist' else np.zeros(3); shift = np.array([at, 0, 0]) + low; at += 175          # the steersman stands: lowered into the picture
    tools = [[rod(1.7, 0, 70, (.75, .55, .3)), rod(0, 70, 117, (.75, .1, .06), 18)] for _ in T] if len(T) == 1 and st not in ('sticks', 'fist') else [[rod(1.3, 0, 42, (.75, .55, .3))] for _ in T] if st == 'sticks' else [[rod(2.2, 0, 120, (.6, .4, .25))]]
    robe = None
    if '--robe' in A:
        r = HERE / f'out/row/{RUN[st]}CheerRun.npz'; q = np.load(r); C = q['cloth']; e, u, l = (int(q[f'cheer_{k}']) for k in ('end', 'up', 'loop')); robe = mesh('robe', C[e].astype(float) + shift, q['faces'], (.70, .10, .05)), C, e, u + l, l; far = np.linalg.norm(q['bones'][e + 1:e + u + l + 1].astype(float) - G[1:u + l + 1], axis=(2, 3)).max(); print(st, 'robe made on other bones by', round(float(far), 3), '| stretched over 10 %: most', q['stretch'][e:].max().round(1), '% of the cloth')
    men.append((robe, st, B, G, T, H, B.names.index('head'), mesh(st, B.v, B.f[:, ::-1], (.62, .16, .12)), mesh('h', H, hf[:, ::-1], (.8, .58, .45)), mesh('c', hv, hf2, (.06, .06, .07)), hv, tools, shift)); mesh('bench', np.array([[-45, -16, -4], [45, -16, -4], [45, 16, -4], [-45, 16, -4]]) + [at - 175, 0, 0], np.array([[0, 1, 2], [0, 2, 3]]), (.4, .28, .16)) if st != 'fist' else None
sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light, sh.color_type, sh.show_shadows, sh.show_cavity, sh.cavity_type = 'STUDIO', 'OBJECT', True, True, 'BOTH'; sc.display.render_aa = '8'; n = len(men); sc.render.resolution_x, sc.render.resolution_y = int(opt('--px', 300)) * n, int(int(opt('--px', 300)) * 1.45); sc.world = bpy.data.worlds.new('w'); sc.world.color = (.55, .57, .6); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.75 * n if n > 1 else 2.55
mid = Vector(((at - 175) / 200, 0, .62)); eye = dict(front=(0, -9, 1.6), side=(-9, -1.5, 1.6), quarter=(-4.5, -8, 2.2), left=(5, -8, 2.2))[opt('--from', 'front')]; cam.location = mid + Vector(eye); cam.rotation_euler = (-Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); d = Path(tempfile.mkdtemp())
def show(k):
    for robe, st, B, G, T, H, hi, body, head, cap, hv, tools, shift in men:
        i = min(k, len(G) - 1); g = G[i]; put(body, B.skin(g) * FLIP + shift); h = g[hi] @ B.back[hi]; put(head, (H @ h[:3, :3].T + h[:3, 3]) * FLIP + shift); put(cap, (hv @ h[:3, :3].T + h[:3, 3]) * FLIP + shift)
        if robe: o, C, e, last, l = robe; put(o, C[e + (i if i <= last else i + l)].astype(float) + shift)
        for t, parts in zip(T, tools):
            t = t if t.ndim == 2 else t[i]; F = np.diag([1., -1, 1, 1]); W = F @ t @ F; W[:3, 3] = (W[:3, 3] + shift) / 100
            for o in parts: o.matrix_world = Matrix(W.tolist())
    sc.render.filepath = str(d / f'{k:03d}.png'); bpy.ops.render.render(write_still=True); return str(d / f'{k:03d}.png')
fr = range(99) if '--film' in A else [int(x) for x in opt('--frames', '0,6,10,14,18,23,30,36,42,48,54,60,66,72').split(',')]; files = [show(k) for k in fr]; out = A[0]
if '--film' in A: up, lo, dn = files[:18], files[18:78], files[78:]; seq = [files[0]] * 6 + up + lo * 3 + dn + [files[-1]] * 6; [Path(d / f's{i:04d}.png').symlink_to(f) for i, f in enumerate(seq)]; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '24', '-i', str(d / 's%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', f'{out}.mp4'], check=True)
else: subprocess.run(['magick', 'montage', *files, '-tile', f"{opt('--across', 2)}x", '-geometry', '+4+4', '-quality', '88', f'{out}.jpg'], check=True)
print('written', out)
