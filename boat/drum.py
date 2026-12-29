"""drum.py: the drum, its stand and the two sticks, from boat/spec.json, in real shapes (nothing painted that should cast a shadow) -> boat/out/drum.blend, drum.fbx, drum_*.png, drum_mesh.npz for check_drum.py
Textures first: boat/paint_drum.py. Run: blender -b --factory-startup -t 6 -P boat/drum.py -- [--shots three_quarter,top,...] [--px 1300] [--samples 96]
Spec axes: x bow, y up, z starboard, cm. Blender: X = x, Y = -z, Z = y, metres; origin of the drum on the deck at spec x 345, y 4."""
import bmesh, bpy, json, math, sys
import numpy as np
from pathlib import Path
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent)); from shapes import grid, join, revolve, sweep
H = Path(__file__).resolve().parent; O = H / 'out'; O.mkdir(exist_ok=True); S = json.loads((H / 'spec.json').read_text()); D, ST = S['drum'], S['drum_stand']; T = H / 'textures'
A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; arg = lambda n, d: A[A.index(n) + 1] if n in A else d
R = np.random.default_rng(5); CX, DECK = D['centre_x'], ST['deck_y']; TOP, BOT, TH = D['skin_top_y'], D['body_bottom_y'], D['skin_thickness']; Y0, Y1 = BOT, TOP - TH; RH, RG, N = D['body_radius_at_head'], D['body_radius_greatest'], D['staves']
parts = []                                                                                        # name, vertices (cm: x to bow, y to port, z up, from the drum's axis and y = 0 of the spec), faces, uv per vertex, material, wear


def rb(y):                                                                                        # radius of the barrel at a height
    t = np.clip((np.asarray(y, float) - Y0) / (Y1 - Y0), 0, 1); return RH + (RG - RH) * (1 - np.abs(2 * t - 1) ** 2.3)


def add(name, v, f, uv, mat, wear=0.): v = np.asarray(v, float); parts.append((name, v, [tuple(int(i) for i in q) for q in f], np.asarray(uv, float), mat, np.broadcast_to(np.asarray(wear, float), len(v)).copy()))


def on_side(th, y, out=0.): r = rb(y) + out; return np.stack([r * np.cos(th), r * np.sin(th), np.broadcast_to(y, np.shape(r))], -1)


def body():
    k = N * 14; th = np.linspace(0, 2 * np.pi, k + 1); y = np.linspace(Y1, Y0, 73); phi = ((th / (2 * np.pi) * N) % 1 - .5) * 2 * np.pi / N; flat = 1 - .30 * (1 - np.cos(np.pi / N) / np.cos(phi)) - .30 * (1 - np.cos(np.pi / N)) * 0
    edge = np.minimum((th / (2 * np.pi) * N) % 1, 1 - (th / (2 * np.pi) * N) % 1) * 2 * np.pi * 30 / N; dip = -.09 * np.exp(-(edge / .22) ** 2)
    r = rb(y)[:, None] * (.30 * np.cos(np.pi / N) / np.cos(phi) + .70)[None] / (.30 * 1 + .70) + dip; P = np.stack([r * np.cos(th), r * np.sin(th), np.broadcast_to(y[:, None], r.shape)], -1); uv = np.stack(np.broadcast_arrays(th[None] / (2 * np.pi), (y[:, None] - Y0) / (Y1 - Y0)), -1); add('drum_body', P.reshape(-1, 3), grid(P, flip=True), uv.reshape(-1, 2), 'body')


def hide(name, top):
    """one skin: flat, rounded over the rim, pulled down the side to a hand-cut edge, puckered between the nails"""
    k = 55 * 10; th = np.linspace(0, 2 * np.pi, k + 1); cut = D['skin_lap_down_side'] + .16 * np.sin(5 * th + 1) + .12 * np.sin(13 * th) + .07 * np.sin(31 * th + 2); r1 = 1.2; rs = np.linspace(0, 27.0, 40); rows, arc = [], []; rng = np.sin(55 * th)
    for r in rs: rows.append((np.full(k + 1, r), np.full(k + 1, -.10 * (1 - (r / 27) ** 2)))); arc.append(np.full(k + 1, r))
    rim = RH + TH; ang = np.linspace(0, np.pi / 2, 9)[1:]
    for a in ang: rows.append((27.0 + (rim - 27.0) * np.sin(a) + 0 * th, -(1 - np.cos(a)) * (rim - 27.0) + 0 * th)); arc.append(np.full(k + 1, 27.0 + a * (rim - 27.0)))
    z0 = -(rim - 27.0); L = np.linspace(0, 1, 15)[1:]
    for t in L: d = (cut + z0) * t; z = z0 - d; h = Y1 + TH + z if top else Y0 - TH - z; pk = .10 * rng * np.exp(-((-z - 4.0) / 1.7) ** 2); rows.append((rb(h) + TH + pk - .06 * np.exp(-((-z - 3.) / .5) ** 2) * (rng < -.6), z)); arc.append(27.0 + np.pi / 2 * (rim - 27.0) + d)
    for g in (.55, 1.05): rows.append((rows[len(rs) + len(ang) + len(L) - 1][0] - TH * g, rows[len(rs) + len(ang) + len(L) - 1][1] + (.04 if g < 1 else .03))); arc.append(arc[len(rs) + len(ang) + len(L) - 1] + TH * g)      # the thickness of the cut edge
    r = np.array([a for a, _ in rows]); z = np.array([b for _, b in rows]); s = np.array(arc); zz = TOP + z if top else (Y0 - TH) - z; P = np.stack([r * np.cos(th), r * np.sin(th), zz], -1); uv = np.stack([.5 + s * np.cos(th) / 69.2, .5 + s * np.sin(th) / 69.2], -1); add(name, P.reshape(-1, 3), grid(P, flip=not top), uv.reshape(-1, 2), 'skin')


def nails():
    q = D['nails']; hd = q['head_diameter'] / 2; prof = np.array([[1, 0], [1.0, .10], [.93, .22], [.80, .36], [.60, .48], [.34, .56], [.0, .59]]) * hd; M = []; k = 14; n = int(round(2 * np.pi * RH / q['spacing']))
    for top in (1, 0):
        for row, d in enumerate((q['first_row_below_top'], q['second_row_below_top'])):
            for i in range(n):
                t = (i + .25 + .5 * row + R.normal(0, .035)) * 2 * np.pi / n; y = TOP - d + R.normal(0, .06) if top else Y0 - TH + d + R.normal(0, .06); out = TH if row == 0 else TH * .55; c = on_side(np.array(t), np.array(y), out - .05); e = np.array([np.cos(t), np.sin(t), 0]); slope = (rb(y + .5) - rb(y - .5)); nrm = e - np.array([0, 0, slope]) + R.normal(0, .05, 3); nrm /= np.linalg.norm(nrm); a = np.cross([0, 0, 1.], nrm); a /= np.linalg.norm(a); b = np.cross(nrm, a)
                ph = np.linspace(0, 2 * np.pi, k + 1) + R.random(); g = 1 + R.normal(0, .025); P = c + prof[:, None, :1] * g * (np.cos(ph)[None, :, None] * a + np.sin(ph)[None, :, None] * b) + prof[:, None, 1:] * nrm; o = R.random(2); uv = np.stack(np.broadcast_arrays(o[0] + prof[:, :1] * np.cos(ph) / 12, o[1] + prof[:, :1] * np.sin(ph) / 12), -1); M.append((P.reshape(-1, 3), grid(P), uv.reshape(-1, 2), 0.))
    v, f, u, w = join(*M); add('drum_nails', v, f, u, 'brass', w); print(len(M), 'nails')


def rings():
    q = D['rings']; y = q['height_y']; P_, I_ = [], []
    for i in range(q['count']):
        t0 = (i + .5) * 2 * np.pi / q['count']; rr = float(rb(y)); ph = np.linspace(0, 2 * np.pi, 97); lobe = 5.0 * (.70 + .30 * np.abs(np.cos(2 * ph)) ** .7) * (1 + .05 * np.abs(np.cos(2 * ph)) ** 24)
        prof = [(1, .0), (1, .20), (.965, .27), (.90, .27), (.875, .20), (.60, .20), (.42, .24), (.34, .40), (.26, .62), (.14, .74), (.0, .76)]; a = np.array([[s * lobe * np.cos(ph), s * lobe * np.sin(ph), np.full(97, h)] for s, h in prof]).transpose(0, 2, 1); P = on_side(t0 + a[..., 0] / rr, y + a[..., 1], a[..., 2] - .03); P_.append((P.reshape(-1, 3), grid(P), (a[..., :2] / 12 + .3 * i).reshape(-1, 2), 0.))
        e = np.array([np.cos(t0), np.sin(t0), 0]); side = np.array([-np.sin(t0), np.cos(t0), 0]); up = np.array([0, 0, 1.])
        for a in np.arange(4) * np.pi / 2:                                                       # a rivet on every petal
            c = on_side(np.array(t0 + 3.7 * np.cos(a) / rr), np.array(y + 3.7 * np.sin(a)), .17); k = np.linspace(0, 2 * np.pi, 13); pr = np.array([[.42, 0], [.40, .13], [.28, .25], [0, .30]]); Q = c + pr[:, None, :1] * (np.cos(k)[None, :, None] * side + np.sin(k)[None, :, None] * up) + pr[:, None, 1:] * e; P_.append((Q.reshape(-1, 3), grid(Q), np.full((52, 2), .4) + Q.reshape(-1, 3)[:, 1:] / 12, 0.))
        rod = q['rod'] / 2; big = q['ring_diameter'] / 2 - rod; hang = y - .15; k = np.linspace(-.25 * np.pi, 1.25 * np.pi, 20); ec = e * (rr + 1.15); I_.append(sweep(ec + up * hang + .88 * (np.cos(k)[:, None] * 0 * side + np.cos(k - np.pi / 2)[:, None] * e + np.sin(k - np.pi / 2)[:, None] * up), np.full(20, .30), 10, up=side))      # the eye: a bent staple
        c = np.linspace(0, 2 * np.pi, 65)[:-1]; lean = math.atan2(.55, 2 * big); dn = -up * math.cos(lean) + e * math.sin(lean) * .2; ctr = ec + e * .15 + up * (hang - .30) + dn * (big - .0); I_.append(sweep(ctr + big * (np.cos(c)[:, None] * side - np.sin(c)[:, None] * dn), np.full(64, rod), 14, up=e, closed=True))
    v, f, u, w = join(*P_); add('drum_plates', v, f, u, 'brass', w); v, f, u, w = join(*I_); add('drum_rings', v, f, u, 'iron', w)


def stand():
    g = ST['ring']; r0, r1, z0, z1 = g['radius'] - g['width'] / 2, g['radius'] + g['width'] / 2, g['bottom_y'], g['bottom_y'] + g['height']; a = np.linspace(np.pi / 2, -np.pi / 2, 9); m = (z0 + z1) / 2
    prof = [(r0 + .3, z1 - TH), (r1 - 1.15, z1 - TH), (r1 - .85, z1 - .20), (r1 - .45, z1 - .20), (r1 - .30, z1 - .35), (r1 - .30, z1 - .75), (r1 - .55, z1 - .90)] + [(r1 - .55 + .50 * np.cos(t), m - .08 + .52 * np.sin(t)) for t in a] + [(r1 - .55, z0 + .62), (r1 - .15, z0 + .50), (r1 - .15, z0 + .12), (r1 - .32, z0), (r0 + .3, z0), (r0, z0 + .3), (r0, z1 - TH - .3), (r0 + .3, z1 - TH)]
    v, f, u, _ = revolve(prof, 180); r = np.hypot(v[:, 0], v[:, 1]); wear = ((r > r1 - .5) & (np.abs(v[:, 2] - m) > .9)) * .7; M = [(v, f, u, wear)]
    legs = [np.array([l['x'] - CX, -l['z']], float) for l in ST['legs']]; la = sorted(np.arctan2(l[1], l[0]) % (2 * np.pi) for l in legs)
    # apron: between two legs a kunmen arch, the ogee opening seen on Song tables and stands
    for i in range(3):
        a0, a1 = la[i], la[(i + 1) % 3] + (2 * np.pi if i == 2 else 0); s = np.linspace(0, 1, 121); t = a0 + (a1 - a0) * s; c = np.abs(2 * s - 1); dep = .75 + 2.35 * c ** 5 + .55 * np.exp(-((c - .62) / .09) ** 2) - .42 * np.exp(-(c / .05) ** 2) + .25 * np.exp(-((c - .16) / .10) ** 2); rad = r1 - 1.0; rows = []
        for rr, zz in ((rad, z0 + .02), (rad, z0 - dep + .22), (rad - .12, z0 - dep), (rad - .95, z0 - dep), (rad - 1.05, z0 - dep + .15), (rad - 1.05, z0 + .02)): rows.append(np.stack([rr * np.cos(t), rr * np.sin(t), np.broadcast_to(zz, t.shape)], -1))
        P = np.array(rows); uv = np.stack(np.broadcast_arrays(P[..., 2] / 12, t[None] * rad / 12), -1); M.append((P.reshape(-1, 3), grid(P, flip=True), uv.reshape(-1, 2), np.repeat([0, .8, .8, 0, 0, 0], 121)))
        bead = np.stack([(rad + .02) * np.cos(t), (rad + .02) * np.sin(t), z0 - dep + .36], -1); M.append((*sweep(bead, np.full(121, .10), 8)[:3], .9))
    top = z0 + .1
    for l in legs:
        e = np.r_[l / np.linalg.norm(l), 0]; h = np.linspace(0, 1, 34); size = ST['legs'][0]['size'] / 2; w = size * (.98 - .30 * np.sin(np.pi * np.clip(h / .86, 0, 1)) ** 1.4 + .10 * np.exp(-((h - .93) / .06) ** 2)); off = .55 * np.sin(np.pi * h) * -1 + .35 * np.exp(-((h - .95) / .10) ** 2); C = np.r_[l, 0] + e * off[:, None] + np.array([0, 0, 1.]) * (top + (DECK - top) * h)[:, None]; v, f, u, _ = sweep(C, np.stack([w, w], 1), 32, up=e, sq=5.0); d = np.zeros(len(v)); q = (np.arange(33) * 8 / 32) % 2; d[:34 * 33] = np.tile(np.where(np.abs(q - 1) < .2, .75, .05), 34) + .2 * np.repeat(h > .85, 33); M.append((v, f, u, np.clip(d, 0, 1)))
    f0 = legs[2]
    for l in legs[:2]:
        a, b = np.r_[l, 0], np.r_[f0, 0]; t = np.linspace(0, 1, 12)[:, None]; C = a + (b - a) * t + [0, 0, DECK + 1 + 1.5]; v, f, u, _ = sweep(C, np.full((12, 2), 1.5), 24, sq=6.0); d = np.zeros(len(v)); d[:12 * 25] = np.tile(np.where(np.arange(25) % 6 == 3, .8, .1), 12); M.append((v, f, u, d))
        for end in (a, b): n = (b - a) / np.linalg.norm(b - a); s = np.array([-n[1], n[0], 0])
    v, f, u, w = join(*M); add('drum_stand', v, f, u, 'stand', w)


def sticks():
    q = D['sticks']; L, rb_ = q['length'], q['ball_radius']; z = TOP + .05
    for i, (x0, y0, ang) in enumerate(((-11, 2, math.radians(196)), (-9, -5, math.radians(171)))):                     # laid on the skin for the picture; each stick is its own object with the grip end at its origin
        h = np.linspace(0, 1, 60); r = q['shaft_radius_grip'] + (q['shaft_radius_tip'] - q['shaft_radius_grip']) * h; r = r * (1 + .10 * np.exp(-((h - .02) / .02) ** 2) - .06 * np.exp(-((h - .06) / .015) ** 2)); r[:4] *= [.55, .85, .97, 1]; C = np.c_[h * (L - 2 * rb_ + 1.0), 0 * h, 0 * h]; wood = sweep(C, r, 24); hh = np.r_[np.repeat(1 - h, 25), 1, 0]; wood = (wood[0], wood[1], np.c_[np.r_[np.tile(np.linspace(0, 1, 25), 60), .5, .5], hh], 0.)
        a = np.linspace(-np.pi / 2, np.pi / 2, 40); g = np.linspace(0, 2 * np.pi, 113); c = L - rb_; B = np.stack([c + rb_ * np.sin(a)[:, None] * np.ones(113), rb_ * np.cos(a)[:, None] * np.cos(g) * (1 + .014 * np.cos(14 * g) * np.abs(np.sin(a))[:, None] ** 3), rb_ * np.cos(a)[:, None] * np.sin(g) * (1 + .014 * np.cos(14 * g) * np.abs(np.sin(a))[:, None] ** 3)], -1); ball = (B.reshape(-1, 3), grid(B), np.stack(np.broadcast_arrays(g / (2 * np.pi), a[:, None] / np.pi + .5), -1).reshape(-1, 2), 0.)
        k = np.linspace(0, 1, 260); wr = 1.30; cord = sweep(np.c_[c - rb_ - 1.1 + 1.7 * k, wr * np.cos(2 * np.pi * 9 * k), wr * np.sin(2 * np.pi * 9 * k)], np.full(260, .11), 6, up=(1, 0, 0)); cs, sn = math.cos(ang), math.sin(ang); tilt = math.asin((rb_ - 1.36) / (L - rb_)); at = np.array([x0, y0, 0]) - np.array([cs, sn, 0]) * (L - rb_)
        rot = np.array([[cs, -sn, 0], [sn, cs, 0], [0, 0, 1]]) @ np.array([[math.cos(tilt), 0, -math.sin(tilt)], [0, 1, 0], [math.sin(tilt), 0, math.cos(tilt)]])
        for nm, (v, f, u, w), mat in (('wood', wood, 'stick'), ('head', ball, 'wrap'), ('cord', cord, 'cord')): add(f'stick{i + 1}_{nm}', (v @ rot.T) + at + [0, 0, z + 1.36], f, u, mat, w)


def material(name):
    m = bpy.data.materials.new('drum_' + name); m.use_nodes = True; t = m.node_tree; n, l = t.nodes, t.links; b = n['Principled BSDF']; img = lambda p, data: (lambda q: (setattr(q, 'image', bpy.data.images.load(str(p), check_existing=True)), data and setattr(q.image.colorspace_settings, 'name', 'Non-Color'), q)[-1])(n.new('ShaderNodeTexImage'))
    def nor(p, k): c = img(p, True); q = n.new('ShaderNodeNormalMap'); q.inputs['Strength'].default_value = k; l.new(c.outputs[0], q.inputs['Color']); l.new(q.outputs[0], b.inputs['Normal'])
    if name in ('body', 'skin', 'iron', 'brass', 'stick', 'wrap'):
        d = T / 'drum'; c = img(d / f'{name}_colour.png', False); o = img(d / f'{name}_orm.png', True); s = n.new('ShaderNodeSeparateColor'); l.new(o.outputs[0], s.inputs[0]); l.new(c.outputs[0], b.inputs['Base Color']); l.new(s.outputs['Green'], b.inputs['Roughness']); l.new(s.outputs['Blue'], b.inputs['Metallic']); nor(d / f'{name}_normal.png', 1.0)
        if name == 'body': b.inputs['Coat Weight'].default_value = .35; b.inputs['Coat Roughness'].default_value = .12
        if name == 'wrap': b.inputs['Sheen Weight'].default_value = .06
        if name == 'skin': b.inputs['Subsurface Weight'].default_value = .18; b.inputs['Subsurface Radius'].default_value = (.010, .005, .003); b.inputs['Subsurface Scale'].default_value = 1.
    else:
        src, tint, rough, k = dict(stand=('lacquered_cherry_wood', (.16, .035, .022), (.20, .42), .5), cord=('fine_grained_wood', (.75, .55, .22), (.4, .6), .2))[name]
        c = img(T / src / 'Diffuse.jpg', False); r = img(T / src / 'Rough.jpg', True); g = n.new('ShaderNodeRGBToBW'); l.new(c.outputs[0], g.inputs[0]); mr = n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = (.03, .25) if name == 'stand' else (.2, .8); mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = .65, 1.25; l.new(g.outputs[0], mr.inputs[0])
        mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value, mx.inputs[7].default_value = (*tint, 1), (.30, .12, .055, 1); at = n.new('ShaderNodeAttribute'); at.attribute_name = 'wear'; no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 60; no.inputs['Detail'].default_value = 6; mu = n.new('ShaderNodeMath'); mu.operation = 'MULTIPLY_ADD'; mu.inputs[1].default_value, mu.inputs[2].default_value = 3.4, -1.10; l.new(no.outputs[0], mu.inputs[0]); mm = n.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.use_clamp = True; l.new(at.outputs['Fac'], mm.inputs[0]); l.new(mu.outputs[0], mm.inputs[1]); l.new(mm.outputs[0], mx.inputs[0])
        vm = n.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'; l.new(mx.outputs[2], vm.inputs[0]); l.new(mr.outputs[0], vm.inputs['Scale']); l.new(vm.outputs[0], b.inputs['Base Color']); rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value, rr.inputs['To Max'].default_value = rough; l.new(r.outputs[0], rr.inputs[0]); l.new(rr.outputs[0], b.inputs['Roughness']); nor(T / src / 'nor_gl.jpg', k)
    return m


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); body(); hide('drum_skin_top', True); hide('drum_skin_bottom', False); nails(); rings(); stand(); sticks(); mats = {}; tri = 0
    for name, v, f, uv, mat, wear in parts:
        me = bpy.data.meshes.new(name); me.from_pydata(((v - [0, 0, DECK]) / 100).tolist(), [], f); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); L = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', L); me.uv_layers.new(name='uv').data.foreach_set('uv', uv[L].astype(np.float32).ravel()); c = me.color_attributes.new('wear', 'FLOAT_COLOR', 'POINT'); c.data.foreach_set('color', np.c_[wear, wear, wear, np.ones(len(wear))].astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
        if name in ('drum_skin_top', 'drum_skin_bottom'): q = max(me.polygons, key=lambda p: p.center.z * (1 if 'top' in name else -1)); assert (q.normal.z > 0) == ('top' in name), name + ' is inside out'      # Unreal does not draw the back of a face
        me.validate(); mats.setdefault(mat, material(mat) if mat not in mats else None); me.materials.append(mats[mat]); tri += sum(len(q) - 2 for q in f)
        if mat in ('stand', 'brass', 'iron', 'skin'):
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
    allv = np.concatenate([p[1] for p in parts if p[0].startswith('drum')]); np.savez_compressed(O / 'drum_mesh.npz', **{p[0]: p[1] for p in parts}); print(tri, 'triangles; drum and stand span', allv.min(0).round(1), allv.max(0).round(1), 'cm')


def export():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=str(O / 'drum.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); (O / 'drum_unreal.json').write_text(json.dumps(dict(origin='on the deck under the middle of the drum: spec x 345, y 4, z 0', axes=S['about']['to_unreal'], textures='boat/textures/drum/<slot>_colour, _orm (R occlusion, G roughness, B metal), _normal (OpenGL: tick Flip Green Channel)', slots='stand, stick, wrap and cord use the Poly Haven set in boat/textures with the tint in drum.py; the vertex colour "wear" shows bare wood on the edges', sticks='stick1_* and stick2_* go to the hands, not to the drum; use Nanite'), indent=1))


def pictures():
    sc = bpy.context.scene; bpy.ops.mesh.primitive_plane_add(size=30); fl = bpy.data.materials.new('floor'); fl.use_nodes = True; fl.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.30, .30, .31, 1); bpy.context.object.data.materials.append(fl); w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .35
    for loc, e, size, col in (((-1.5, -1.7, 2.0), 60, .7, (1, .95, .88)), ((1.9, -1.1, 1.0), 12, 1.2, (.85, .92, 1)), ((.8, 1.9, 1.7), 40, .8, (1, .97, .92))): l = bpy.data.lights.new('a', 'AREA'); l.energy, l.size, l.color = e, size, col; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = (Vector((0, 0, .3)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co; r, cy = sc.render, sc.cycles; r.engine, cy.device, cy.samples, cy.use_denoising = 'CYCLES', 'CPU', int(arg('--samples', 96)), True; cy.max_bounces = 6; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; px = int(arg('--px', 1300))
    shots = dict(three_quarter=((0, 0, .25), (-1.15, -1.75, 1.0), 70, 1.0), top=((-.05, 0, .52), (-.62, -.42, 1.12), 60, .8), side=((0, -.30, .30), (-.22, -1.15, .42), 80, .8), stand=((.02, -.2, .10), (.35, -1.25, .22), 80, .6), game=((0, 0, .27), (-1.9, -1.3, 1.2), 32, .6)); only = arg('--shots', ','.join(shots)).split(',')
    for k in only: at, frm, lens, asp = shots[k]; cam.lens, co.location = lens, frm; co.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler(); r.resolution_x, r.resolution_y = px, int(px * asp); r.filepath = str(O / f'drum_{k}.png'); bpy.ops.render.render(write_still=True); print('picture', r.filepath)


build(); export(); bpy.ops.wm.save_as_mainfile(filepath=str(O / 'drum.blend')) if '--save' in A else None; '--no-pictures' in A or pictures()
