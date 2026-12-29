"""under.py: what she wears under the blue coat: bodice A1 (抹胸), pleated skirt A2 (百迭裙) and slippers A0. Built directly around her body from the measures in outfits.json:
the coat covers nearly all of it, so no cloth simulation; the coat itself then falls on these shapes (sew.py takes the layers below from cache/A1_sim.npz, A2_sim.npz).
  blender -b --factory-startup -t 4 -P clothes/under.py -- A [--shots front,three_quarter,back] [--px 900] [--coat]        seconds
Units cm, she faces -Y, her left is +X. phi: angle around her, 0 = front, 90 = her left."""
import bpy, json, math, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sew
from sew import arg, log, smooth
bpy.ops.wm.read_factory_settings(use_empty=True)
B = sew.load_body(); V = B['v']; trunk = V[(B['wa_l'] < .35) & (B['wa_r'] < .35)]; CY = -2.2; TAU = 2 * math.pi; D2 = np.radians(np.arange(0, 360, 2.)); G = next(o for o in sew.D['outfits'] if o['id'] == 'A'); rng = np.random.default_rng(7)
LIGHT = '--light' in sys.argv          # fewer rows and columns for the game (bank.py loop): the same shapes, written to cache/A012_light.npz
TOP1, TOP2, BAND, HEM = 123.5, 108., 12., 4.5          # upper edge of the bodice, of the skirt; height of the waistband; hem above the ground


def hull(z, half=1.0):
    """how far her outline reaches in every direction, as a cloth pulled around it would see it"""
    q = trunk[np.abs(trunk[:, 2] - z) < half][:, :2] - [0, CY]; h = np.array([(q @ [math.sin(a), -math.cos(a)]).max() for a in D2]); c = np.cos(D2[:, None] - D2[None]); return np.where(c > .05, h[None] / np.maximum(c, .05), 1e9).min(1)
def at(R, phi): return np.interp(np.mod(phi, TAU), np.r_[D2, TAU], np.r_[R, R[0]])
LEVELS = np.arange(3., 126., 1.); H = np.array([hull(z) for z in LEVELS]); k_ = np.array([1, 2, 3, 2, 1.]); k_ /= k_.sum()
H = np.apply_along_axis(lambda x: np.convolve(np.pad(x, 2, 'edge'), k_, 'valid'), 0, H)
def body(phi, z):
    i = np.clip((z - LEVELS[0]), 0, len(LEVELS) - 1.001); j = i.astype(int); f = i - j; P = np.mod(phi, TAU) / math.radians(2); a = P.astype(int) % len(D2); b = (a + 1) % len(D2); g = P - np.floor(P); lay = lambda q: H[q, a] * (1 - g) + H[q, b] * g; return lay(j) * (1 - f) + lay(j + 1) * f
def noise(phi, z, lam, seed):          # soft irregularity: a few waves around her and along the height
    r = np.random.default_rng(seed); return sum(np.sin(n * phi + r.uniform(0, 6.3) + z / (lam * r.uniform(.7, 1.6))) * w for n, w in zip(r.integers(2, 9, 5), (.3, .25, .2, .15, .1)))


def sheet(phi, z, r, u, v, slot, close=True):
    """grid (rows, columns) of radii -> points, faces with their slot, weave coordinates; columns run around her"""
    m, n = r.shape; X = np.stack([r * np.sin(phi), CY - r * np.cos(phi), z], -1).reshape(-1, 3); i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing='ij'); a = (i * n + j).ravel(); q = np.stack([a, a + n, a + n + 1, a + 1], 1); return dict(X=X, F=q, S=np.asarray(slot)[i.ravel()], uv=np.stack([u, v], -1).reshape(-1, 2), rows=m, cols=n)


def bodice():
    c = np.r_[np.linspace(-math.pi, -.24, 40), np.linspace(-.2, .2, 27), np.linspace(.24, math.pi, 40)] if LIGHT else np.linspace(-math.pi, math.pi, 361); tile = 7.0; st = 2.4 if LIGHT else .8; rows = np.r_[TOP1 - .6, TOP1 - .15, TOP1, TOP1 - .3, np.arange(TOP1 - 1, TOP1 - 5.99, -st), TOP1 - 6.0, TOP1 - 6.12, np.arange(TOP1 - 7, 99, -st)]; Z, P = np.meshgrid(rows, c, indexing='ij')
    s = P * 14.0; deep = TOP1 - Z; R = body(P, Z) + .45
    fold = np.clip((2.5 - np.abs(s)) / .35, 0, 1) * .38 * np.where(deep < 10, 1, np.exp(-(deep - 10) / 5)); band = np.where((deep < 6.05), .16, 0.)          # the centre pleat, stitched down for 10 cm; the border strip lies on top
    pull = np.exp(-((deep - 9) / 7) ** 2) * noise(P * 1.0, Z, 2.2, 3) * .16 * np.clip(np.abs(s) / 6, .25, 1); R = R + fold + band + np.where(deep > 6.1, pull, pull * .35); R[0] -= .55; R[1] -= .3
    slot = np.where(np.arange(len(rows) - 1) < np.searchsorted(-rows[3:], -(TOP1 - 6.05)) + 3 - 1, 1, 0); g = sheet(P, Z, R, s / tile, Z / tile, slot); g['paint'] = np.stack([s / 30, 1 + (Z - TOP1) / 6], -1).reshape(-1, 2); return g


def skirt():
    BACK = 18 if LIGHT else 46; count, share = 28, 56 / 68 * TAU; one = share / count; prof = np.array([0, .09, .2, .34, .5, .66, .78, .86, .915, .95, .975, .99]); lift = np.array([.0, .10, .24, .42, .62, .82, .94, 1., .93, .62, .25, .05]); prof, lift = (prof[[0, 2, 4, 6, 7, 9, 11]], lift[[0, 2, 4, 6, 7, 9, 11]]) if LIGHT else (prof, lift)          # one pressed fold: it climbs slowly and drops at its edge, to her left
    c = np.r_[np.concatenate([-share / 2 + one * (i + prof) for i in range(count)]), np.linspace(share / 2, TAU - share / 2, BACK)]; idx = np.r_[np.repeat(np.arange(count), len(prof)), np.full(BACK, -1)]; up = np.r_[np.tile(lift, count), np.zeros(BACK)]
    zs = np.r_[TOP2 - .7, TOP2 - .12, TOP2, TOP2 - .3, np.arange(TOP2 - 1.2, TOP2 - BAND + .5, -5. if LIGHT else -1.2), TOP2 - BAND, TOP2 - BAND - .12, (np.r_[TOP2 - BAND - np.array([.6, 1.4, 2.6, 4.5, 7, 10, 14]), np.arange(TOP2 - BAND - 20, HEM + 5, -7.)] if LIGHT else np.arange(TOP2 - BAND - 1, HEM + 2.4, -1.15)), HEM + 2., HEM + 1.9, HEM + 1., HEM + .1, HEM, HEM + .15, HEM + 1.6]; Z, P = np.meshgrid(zs, c, indexing='ij'); low = np.clip((TOP2 - BAND - Z) / (TOP2 - BAND - HEM), 0, 1); hang = Z < TOP2 - BAND
    base = np.maximum.accumulate(np.where(LEVELS[::-1, None] < 101, H[::-1], 0), 0)[::-1]; keep = H.copy(); H[:] = np.where(LEVELS[:, None] < 96, base, H); wide = body(P, Z); H[:] = keep          # below the hip the cloth falls straight down
    amp_ = rng.uniform(.72, 1.28, count + 1); amp_[-1] = 0; drift = np.cumsum(rng.normal(0, .5, count + 1)); drift -= np.linspace(drift[0], drift[-1], count + 1)
    P2 = P + np.where(hang, low ** 1.3 * (np.radians(1.1) * np.interp(idx, np.arange(count), drift[:count]) + np.radians(1.6) * noise(P, Z, 26, 5)), 0); depth = .28 + 1.75 * low ** .8
    R = wide + .75 + np.where(hang, 4.3 * low ** 1.25 + .5 * np.clip(low * 14, 0, 1) + (up - .35) * depth * amp_[idx] * np.clip(low * 9, .5, 1) + .55 * low * noise(P, Z, 30, 9), 0); R += np.where(hang, 0, .10 * noise(P, Z, 3, 4) + .12)
    R[0] -= .5; R[1] -= .22; R[-1] -= .35; R[-2] -= .28; n = len(zs); b = int(np.argmax(zs < TOP2 - BAND - .05)); slot = np.zeros(n - 1, int); slot[:b - 1 + 1] = 1; h = n - 8; slot[h:h + 4] = 2; flat = np.r_[np.repeat(np.arange(count), len(prof)) * 5.5 + np.tile(prof, count) * 5.5, 154 + np.linspace(0, 44, BACK)]          # cm along the flat cloth: four panels, 198
    g = sheet(P2, Z, R, np.broadcast_to(flat, Z.shape) / 26.1, Z / 26.6, slot); g['paint'] = np.stack([np.broadcast_to(flat, Z.shape) / 10, np.clip((Z - HEM) / 2, 0, 1)], -1).reshape(-1, 2); return g


def slippers():
    out = []
    for s in (1, -1):
        q = V[(V[:, 0] * s > 0) & (V[:, 2] < 8)]; c = q[:, :2].mean(0); w, E = np.linalg.eigh(np.cov((q[:, :2] - c).T)); ax = E[:, 1] * (-1 if E[1, 1] > 0 else 1); sd = np.array([-ax[1], ax[0]]); A, S = (q[:, :2] - c) @ ax, (q[:, :2] - c) @ sd; a = np.linspace(A.min() - .5, A.max() + 1.6, 44); u = (a - a[0]) / (a[-1] - a[0]); rows = []
        for i, x in enumerate(a):
            m = np.abs(A - np.clip(x, A.min() + .6, A.max() - .6)) < .9; lo, hi, t = S[m].min() - .4, S[m].max() + .4, q[m, 2].max() + .4; k = math.sqrt(max(0., 1 - max(0, (u[i] - .7) / .305) ** 2.2)) * math.sqrt(max(0., 1 - max(0, (.12 - u[i]) / .122) ** 2)); mid = (lo + hi) / 2; half = max(.18, (hi - lo) / 2 * k); rise = 2.3 * float(smooth(np.array((u[i] - .74) / .3))) ** 1.4; top = rise + min(6.6, max(1.0, t * (.4 + .6 * k))); rows.append((x, mid, half, rise, top))
        t = np.linspace(0, TAU, 33); X = []
        for x, mid, half, rise, top in rows: p = lambda f: np.sign(f) * np.abs(f) ** .75; l = mid + p(np.cos(t)) * half; h = (rise + top) / 2 + p(np.sin(t)) * (top - rise) / 2; X.append(np.c_[c + ax * x + sd * l[:, None], h])
        X = np.array(X); m, n = X.shape[:2]; i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing='ij'); f = (i * n + j).ravel(); q4 = np.stack([f, f + 1, f + n + 1, f + n], 1); sole = X[:, :, 2].reshape(-1)[q4].mean(1) < np.repeat([r[3] for r in rows][:-1], n - 1) + .75; out.append(dict(X=X.reshape(-1, 3), F=q4, S=np.where(sole, 1, 0), uv=X.reshape(-1, 3)[:, :2] / 14.))
    n = len(out[0]['X']); return dict(X=np.r_[out[0]['X'], out[1]['X']], F=np.r_[out[0]['F'], out[1]['F'] + n], S=np.r_[out[0]['S'], out[1]['S']], uv=np.r_[out[0]['uv'], out[1]['uv']])


def make(name, g, slots):
    X, F = g['X'], g['F']; T = X[F]; mid = T.mean(1); N = np.cross(T[:, 2] - T[:, 0], T[:, 3] - T[:, 1]); c = mid * [1, 1, 0] - [0, CY, 0]; F = F if name == 'A0' or (N * c).sum() > 0 else F[:, ::-1]; o = sew.new_obj(name, X / 100, F); me = o.data
    if name == 'A0': import bmesh; b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free()
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.polygons.foreach_set('material_index', g['S']); lv = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', lv)
    for lay, w in (('weave', g['uv']), ('pattern', (g['uv'] - g['uv'].min(0)) / np.ptp(g['uv'], axis=0)), ('paint', g.get('paint', np.zeros_like(g['uv'])))): me.uv_layers.new(name=lay).data.foreach_set('uv', w[lv].astype('f4').ravel())
    for s in slots: me.materials.append(cloth(s))
    return o


def cloth(s):
    m = bpy.data.materials.get(s)
    if m: return m
    m = bpy.data.materials.new(s); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']; key = s.replace('_painted_scroll', ''); f = sew.FAB[key]; d = Path(__file__).parent / 'fabric' / f['texture_folder']; t = {k: n.new('ShaderNodeTexImage') for k in ('diff', 'rough', 'nor_gl')}; tint = [int(f['tint_hex'][i:i + 2], 16) / 255 for i in (1, 3, 5)]; lin = [(c / 12.92 if c < .04045 else ((c + .055) / 1.055) ** 2.4) for c in tint]
    for k, q in t.items(): q.image = bpy.data.images.load(str(next(d.glob(f'*_{k}_2k.*'))), check_existing=True); (k != 'diff') and setattr(q.image.colorspace_settings, 'name', 'Non-Color')
    g = n.new('ShaderNodeRGBToBW'); l.new(t['diff'].outputs[0], g.inputs[0]); r = n.new('ShaderNodeMapRange'); px = np.empty(len(t['diff'].image.pixels), 'f4'); t['diff'].image.pixels.foreach_get(px); mean = float((px.reshape(-1, 4)[::97, :3] @ [.2126, .7152, .0722]).mean()); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = 0, 2 * mean, .55, 1.45; l.new(g.outputs[0], r.inputs[0]); x = n.new('ShaderNodeVectorMath'); x.operation = 'SCALE'; x.inputs[0].default_value = lin; l.new(r.outputs[0], x.inputs[3]); l.new(x.outputs[0], b.inputs['Base Color']); l.new(t['rough'].outputs[0], b.inputs['Roughness']); w = n.new('ShaderNodeNormalMap'); w.inputs[0].default_value = .5; l.new(t['nor_gl'].outputs[0], w.inputs['Color']); l.new(w.outputs[0], b.inputs['Normal']); b.inputs['Sheen Weight'].default_value = .2; return m


PARTS = dict(A1=(bodice, ['luo_red', 'juan_plain+gold_scroll' if LIGHT else 'juan_plain']), A2=(skirt, ['luo_apricot', 'juan_plain', 'juan_plain+gold_scroll' if LIGHT else 'juan_plain']), A0=(slippers, ['luo_red', 'juan_plain'])); made = {}
if LIGHT:
    L = {}
    for k, (f, slots) in PARTS.items():
        g = f(); F = g['F']; T = g['X'][F]; N = np.cross(T[:, 2] - T[:, 0], T[:, 3] - T[:, 1]); F = F if k == 'A0' or (N * (T.mean(1) * [1, 1, 0] - [0, CY, 0])).sum() > 0 else F[:, ::-1]; L.update({f'{k}_X': g['X'], f'{k}_F': np.r_[F[:, [0, 1, 2]], F[:, [0, 2, 3]]], f'{k}_S': np.array(slots)[np.r_[g['S'], g['S']]], f'{k}_uv': g['uv'], f'{k}_paint': g.get('paint', np.zeros_like(g['uv']))}); log(k, 'light:', len(g['X']), 'points', 2 * len(F), 'triangles')
    np.savez_compressed(sew.CACHE / 'A012_light.npz', **L); sys.exit()
for k, (f, slots) in PARTS.items():
    g = f(); o = made[k] = make(k, g, slots); T = np.concatenate([np.array([p.vertices[:] for p in o.data.polygons])[:, [0, 1, 2]], np.array([p.vertices[:] for p in o.data.polygons])[:, [0, 2, 3]]]); log(k, len(g['X']), 'points,', len(T), 'triangles, z', g['X'][:, 2].min().round(1), 'to', g['X'][:, 2].max().round(1))
    if k != 'A0': np.savez_compressed(sew.CACHE / f'{k}_sim.npz', v=g['X'], f=T, grp=np.arange(len(g['X'])), xw=g['X'], fw=T, keys=np.array([], dtype=str))
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.export_scene.fbx(filepath=str(sew.OUT / f'{k}.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
    if k != 'A0':                                                 # does her body come through?
        X = g['X']; z = trunk[(trunk[:, 2] > X[:, 2].min() + 1) & (trunk[:, 2] < X[:, 2].max() - 1)]; ph = np.arctan2(z[:, 0], CY - z[:, 1]); rb = np.hypot(z[:, 0], z[:, 1] - CY); P = np.arctan2(X[:, 0], CY - X[:, 1]); RR = np.hypot(X[:, 0], X[:, 1] - CY)
        from scipy.spatial import cKDTree
        t = cKDTree(np.c_[np.cos(P) * 20, np.sin(P) * 20, X[:, 2]]); d, i = t.query(np.c_[np.cos(ph) * 20, np.sin(ph) * 20, z[:, 2]], k=4); gap = RR[i].min(1) - rb; log(k, 'smallest room between body and cloth', round(float(gap.min()), 2), 'cm; points of the body outside', int((gap < 0).sum()))
bpy.ops.wm.save_as_mainfile(filepath=str(sew.OUT / 'A012.blend'), compress=True, relative_remap=True)
shots = arg('--shots', 'front,three_quarter,back')
if shots != 'no':
    if arg('--drape'):                                             # the coat as it just fell (plain sheet, before sewing details)
        z = np.load(sew.CACHE / f"A3_sim{arg('--drape')}.npz"); o = sew.new_obj('drape', z['xw'] / 100, z['fw']); o.data.polygons.foreach_set('use_smooth', np.ones(len(o.data.polygons), bool)); o.data.materials.append(cloth('luo_blue'))
    if '--coat' in sys.argv:
        with bpy.data.libraries.load(str(sew.OUT / 'A3.blend')) as (a, b): b.objects = [x for x in a.objects if x in ('A3', 'A3_stitches')]
        [bpy.context.scene.collection.objects.link(o) for o in b.objects]
    sc = bpy.context.scene; v = B['v'] / 100; man = sew.new_obj('mannequin', v, B['f']); man.data.polygons.foreach_set('use_smooth', np.ones(len(B['f']), bool)); m = bpy.data.materials.new('skin'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.5, .36, .28, 1); man.data.materials.append(m)
    bpy.ops.mesh.primitive_plane_add(size=30); w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.35, .4, .46, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .7
    from mathutils import Vector
    def aim(o, at_): o.rotation_euler = (Vector(at_) - o.location).to_track_quat('-Z', 'Y').to_euler()
    for p, e, s in (((-2.2, -2.8, 2.6), 170, 1.2), ((2.8, -1.2, 1.6), 50, 1.5), ((.8, 3, 2.4), 120, 1.)): d = bpy.data.lights.new('l', 'AREA'); d.energy, d.size = e, s; o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.location = p; aim(o, (0, 0, .9))
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.data.lens = 70; px = int(arg('--px', 900)); sc.render.engine = 'CYCLES'; sc.cycles.samples = int(arg('--samples', 32)); sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'
    for k in shots.split(','): p, at_, r = dict(front=((0, -4.6, 1.2), (0, 0, .78), .62), three_quarter=((2.6, -3.7, 1.25), (0, 0, .78), .62), back=((0, 4.6, 1.2), (0, 0, .78), .62), hem=((.6, -1.6, .5), (0, 0, .25), 1.2), chest=((-.4, -1.5, 1.3), (0, 0, 1.08), 1.))[k]; c.location = p; aim(c, at_); sc.render.resolution_y = px; sc.render.resolution_x = int(px * r); sc.render.filepath = str(sew.OUT / f'A12_{k}.png'); bpy.ops.render.render(write_still=True)
