# shore.py (blender -b -P lake/shore.py [-- --look]; light, runs anywhere): what grows and lies at the water's edge (29 Dec): out/reeds.fbx (four clumps of reeds with brown cattails, 0.9 to 1.5 m), out/lotus.fbx (three rafts of lotus leaves, 1.8 m across, one or two pink flowers and buds; 荷), and their places:
# out/reeds.bin, out/lotuses.bin, out/edge.bin (more of plants.py's mossy stones, half in the water), same records as land.py: float32 x, y, z (cm, Unreal axes), turn, size, tilt x, tilt y, kind. out/shore.png with --look.
# Solid leaves, no cut-out pictures. Point colours: R shade of the leaf, G root 0 to tip 1 (lotus: middle 0 to rim 1), B what it is: 0 leaf, .5 dry or stalk, 1 cattail or petal.
# The shore's line is land.py's own (its first lines are run again here), so everything stands where the ground meets the water. Free of plants: the quay, the jetty, the bridge, the pavilions' views, and the race: nothing within 4 m of the outer lantern posts.
import bpy, math, os, sys, struct, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path.insert(0, HERE); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
UP = np.array([0, 0, 1.])
class Mesh:
    def __init__(s): s.V, s.F, s.C = [], [], []
    def add(s, v, f, c): b = len(s.V); s.V += [tuple(p) for p in v]; s.F += [tuple(b + i for i in q) for q in f]; s.C += [tuple(x) for x in c]
    def done(s, name, smooth=True):
        me = bpy.data.meshes.new(name); me.from_pydata(s.V, [], s.F); me.update(); q = np.fromiter((l.vertex_index for l in me.loops), int, len(me.loops)); c = me.color_attributes.new('what', 'BYTE_COLOR', 'CORNER'); c.data.foreach_set('color', np.c_[np.array(s.C, 'f'), np.ones(len(s.C), 'f')][q].ravel()); smooth and me.shade_smooth(); me.materials.append(bpy.data.materials.get('plant') or bpy.data.materials.new('plant')); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def tube(m, way, r, n, col):          # along points, radius for each
    way = np.array(way); T = np.gradient(way, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); a = np.cross(T, [.3, 1, .1]); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(T, a); g = np.arange(n) / n * 2 * math.pi
    v = [way[i] + r[i] * (math.cos(t) * a[i] + math.sin(t) * b[i]) for i in range(len(way)) for t in g]; m.add(v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(way) - 1) for j in range(n)], [col(i / (len(way) - 1)) for i in range(len(way)) for _ in g])
def reeds(k):          # stems start 45 cm under the water
    R = np.random.default_rng(40 + k); m = Mesh(); high = (.95, 1.2, 1.45, 1.1)[k]; wide = (.34, .42, .50, .60)[k]
    for _ in range((46, 58, 70, 64)[k]):
        r, a = wide * math.sqrt(R.uniform()), R.uniform(0, 6.283); root = np.array([r * math.cos(a), r * math.sin(a), -.45]); L = high * R.lognormal(-.08, .20) + .45; w = R.uniform(.007, .0125); yaw = a + R.normal(0, .9); out = np.array([math.cos(yaw), math.sin(yaw), 0]); side = np.array([-out[1], out[0], 0]); lean = R.uniform(.03, .30); fold = R.uniform() < .16; tone, dry = R.uniform(), .5 * (R.uniform() < .20); v, c = [], []; S = 8
        for i in range(S + 1):
            t = i / S; bend = lean * (t + 2.2 * t ** 3); 
            if fold and t > .72: bend += (t - .72) * 3.2
            p = root + (UP * math.cos(min(bend, 1.5)) + out * math.sin(min(bend, 1.5))) * L * t; q = w * (1 - t ** 3) + .0006; twist = side * math.cos(1.1 * t + tone * 3) + out * math.sin(1.1 * t + tone * 3); v += [p - twist * q, p + twist * q]; c += [(tone, t, dry if t < .8 else max(dry, .25))] * 2
        m.add(v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(S)], c)
    for _ in range((4, 6, 8, 5)[k]):          # cattails
        r, a = wide * .7 * math.sqrt(R.uniform()), R.uniform(0, 6.283); L = high * R.uniform(.92, 1.18); d = np.array([math.cos(a), math.sin(a), 0]) * R.uniform(.02, .12); at = lambda z: np.array([r * math.cos(a), r * math.sin(a), 0]) + d * (max(z, 0) / L) ** 2 * L + UP * z; tone = R.uniform()
        tube(m, [at(z) for z in np.linspace(-.45, L, 6)], [.0042] * 6, 4, lambda t: (tone, t, .5)); h = R.uniform(.11, .17); tube(m, [at(z) for z in (L - .012, L, L + h * .1, L + h * .5, L + h * .9, L + h, L + h + .008)], [.003, .008, .0125, .0135, .0125, .008, .002], 7, lambda t: (tone, t, 1.)); tube(m, [at(L + h), at(L + h + .06), at(L + h + .11)], [.0024, .002, .0008], 3, lambda t: (tone, 1, .5))
    return m.done(f'reeds_{k}')
def pad(m, R, at, r, lift, tone):          # one lotus leaf: a shallow dish with a wavy rim, on the water or on a stalk
    n, rings = 26, (.0, .10, .35, .62, .85, 1.0); ph, tilt, face = R.uniform(0, 6.283, 3), (0. if lift < .05 else R.uniform(.05, .35)), R.uniform(0, 6.283); v, c = [], []; wave = .02 if lift < .05 else .075; ax = np.array([math.cos(face), math.sin(face)])
    for q in rings:
        for j in range(n):
            g = 2 * math.pi * j / n; rr = r * q * (1 + .035 * math.sin(3 * g + ph[0]) + .025 * math.sin(7 * g + ph[1])); x, y = rr * math.cos(g), rr * math.sin(g); z = lift + (.13 * r * (1 - math.cos(q * 1.5)) * (1 if lift > .05 else .10)) + wave * r * q ** 3 * (math.sin(4 * g + ph[2]) + .6 * math.sin(9 * g + ph[0])) - (.05 * r * (1 - q) ** 2 if lift > .05 else 0) + math.tan(tilt) * (x * ax[0] + y * ax[1]); v.append((at[0] + x, at[1] + y, z + .006)); c.append((tone * .7 + .3 * (.5 + .5 * math.cos(g * 21 / 2) ** 8), q, 0))
    m.add(v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)], c)
    if lift > .05: lean = R.normal(0, .06, 2); tube(m, [(at[0] + lean[0] * (1 - t), at[1] + lean[1] * (1 - t), -.35 + (lift - .045 * r + .35) * t) for t in (0, .5, 1)], [.006, .005, .005], 5, lambda t: (tone, t, .5))
def flower(m, R, at, lift, size, open_):
    ph = R.uniform(0, 6.283); tone = R.uniform(.3, 1); base = np.array([at[0], at[1], lift]); lean = R.normal(0, .05, 2); tube(m, [(at[0] + lean[0] * (1 - t), at[1] + lean[1] * (1 - t), -.35 + (lift + .35) * t) for t in (0, .5, 1)], [.006, .005, .006], 5, lambda t: (.4, t, .5))
    for ring_, (count, out_, len_) in enumerate(((8, 1.12, 1.), (7, .72, .95), (5, .34, .82))):
        for j in range(count):
            g = ph + 2 * math.pi * (j + .5 * (ring_ % 2)) / count + R.normal(0, .06); d = np.array([math.cos(g), math.sin(g), 0]); s = np.array([-d[1], d[0], 0]); L = size * len_ * R.uniform(.93, 1.07); w = L * .27; a0 = out_ * open_ + .05; v, c = [], []; S, K = 6, 4
            for i in range(S + 1):
                t = i / S; a = a0 * (1.35 - .75 * t); p = base + (d * math.sin(a) + UP * math.cos(a)) * L * t + d * .012; ww = w * math.sin(math.pi * min(1, .12 + .88 * t) ** .8) ** .8 + .001 if t < 1 else .001
                for k in range(K + 1): u = k / K * 2 - 1; cup = u * u * ww * .55; v.append(p + s * u * ww + (d * -math.cos(a) + UP * math.sin(a)) * cup * -1); c.append((tone, t, 1.))
            m.add(v, [(i * (K + 1) + k, i * (K + 1) + k + 1, (i + 1) * (K + 1) + k + 1, (i + 1) * (K + 1) + k) for i in range(S) for k in range(K)], c)
    if open_ > .6: tube(m, [base, base + UP * size * .16, base + UP * size * .30, base + UP * size * .32], [.008, size * .10, size * .16, .001], 9, lambda t: (.9, .5, .25))
def lotus(k):
    R = np.random.default_rng(70 + k); m = Mesh(); P = []
    for i in range((15, 19, 13)[k]):
        for _ in range(60):
            r = .9 * math.sqrt(R.uniform()); a = R.uniform(0, 6.283); q = (r * math.cos(a), r * math.sin(a)); s = R.uniform(.13, .25) * (1.12 - .3 * r); up = R.uniform() < .45
            if all(math.hypot(q[0] - b[0], q[1] - b[1]) > (s + b[2]) * (.55 if up != b[3] else .88) for b in P): P.append((*q, s, up)); pad(m, R, q, s, R.uniform(.14, .42) if up else 0., R.uniform()); break
    for (x, y, s, o) in ((.12, -.2, .15, .95), (-.35, .3, .12, .22), (.5, .35, .14, .8))[:(2, 3, 1)[k]]: flower(m, R, (x + R.normal(0, .08), y + R.normal(0, .08)), R.uniform(.38, .55), s, o)
    return m.done(f'lotusraft_{k}')
def save(name, objs): bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in objs]; bpy.context.view_layer.objects.active = objs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); print(name, [(o.name, len(o.data.polygons), [round(v, 2) for v in o.dimensions]) for o in objs], os.path.getsize(os.path.join(OUT, name + '.fbx')) // 1024, 'kB')
def places():
    src = open(os.path.join(HERE, 'land.py')).read(); g = {'__file__': os.path.join(HERE, 'land.py'), '__name__': 'shore'}; exec(compile(src[:src.index('def near(x, z)')], 'land.py', 'exec'), g); E, K, n_ = g['E'], g['KIND'], g['n_']; course = g; R = np.random.default_rng(11); n = len(E); W = lambda name, L: (np.array(L, 'f').tofile(os.path.join(OUT, name)), print(name, len(L)))
    keep = [(*course['JETTY'][:2], 6.), (*course['BRIDGE'][:2], 14.)] + [(p[0], p[1], 8.) for p in course['PAVILIONS']]; z_ = 15 + 4.
    free = lambda x, z, more=0.: all(math.hypot(x - a, z - b) > r + more for a, b, r in keep) and not (-14 < x < 152 and abs(z) < z_)
    s = np.arange(n) * .25; wave = lambda lam, seed: sum(np.sin(s * 2 * math.pi / (lam * f) + p) for f, p in zip((1., .61, .37), np.random.default_rng(seed).uniform(0, 6.283, 3))) / 1.8
    beds, pads = wave(17, 3), wave(26, 9); reed, raft, edge = [], [], []
    for i in range(0, n, 1):
        soft = K[i, 0] + K[i, 1]; 
        if K[i, 3] > .3: continue
        put = lambda d, j=0.: E[i] + n_[i] * d + np.array([-n_[i][1], n_[i][0]]) * j
        if beds[i] > .28 and soft > .5:          # reeds stand in beds with open water between them, two or three deep
            for _ in range(int(R.uniform() < .95) + int(R.uniform() < .45)):
                x, z = put(-R.uniform(-.05, .95) * (.5 + beds[i] * .6), R.uniform(-.12, .12)); 
                if free(x, z): reed.append((x * 100, z * 100, R.uniform(-4, 3), R.uniform(0, 360), R.uniform(.78, 1.12) * (.8 + .25 * min(beds[i], 1)), 0, 0, int(R.integers(4))))
        if pads[i] > .35 and i % 3 == 0 and soft > .3:          # lotus in front, up to 4 m out
            for _ in range(1 + int(pads[i] > .8)):
                x, z = put(-R.uniform(1.0, 1.6 + 2.6 * min(1, pads[i]))); 
                if free(x, z, 1.) and all(math.hypot(x - a[0] / 100, z - a[1] / 100) > 1.15 for a in raft): raft.append((x * 100, z * 100, 0., R.uniform(0, 360), R.uniform(.85, 1.15), 0, 0, int(R.integers(3))))
        if R.uniform() < (.34 if beds[i] < .28 else .10):          # stones where no reeds grow, most of them half in the water
            sz = float(np.clip(R.lognormal(-1.55, .5), .08, .62)); x, z = put(R.normal(-.10, .22)); edge.append((x * 100, z * 100, R.uniform(-.25, .12) * sz * 100 + 1, R.uniform(0, 360), sz, *R.normal(0, .18, 2), int(R.integers(6))))
    W('reeds.bin', reed); W('lotuses.bin', raft); W('edge.bin', edge)
RD, LO = [reeds(k) for k in range(4)], [lotus(k) for k in range(3)]; save('reeds', RD); save('lotus', LO); places()
if '--look' in sys.argv:
    S = bpy.context.scene; mt = bpy.data.materials['plant']; mt.use_nodes = True; nt = mt.node_tree; b = nt.nodes['Principled BSDF']; a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'what'; sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(a.outputs[0], sp.inputs[0]); r1, r2 = nt.nodes.new('ShaderNodeValToRGB'), nt.nodes.new('ShaderNodeMix'); r1.color_ramp.elements[0].color, r1.color_ramp.elements[1].color = (.05, .16, .03, 1), (.70, .28, .34, 1); e = r1.color_ramp.elements.new(.5); e.color = (.25, .20, .08, 1); nt.links.new(sp.outputs[2], r1.inputs[0]); nt.links.new(r1.outputs[0], b.inputs['Base Color'])
    for i, o in enumerate(RD): o.location = (i * 1.7, 0, 0)
    for i, o in enumerate(LO): o.location = (i * 2.4, -2.4, 0)
    bpy.ops.mesh.primitive_plane_add(size=40); p = bpy.context.object; w = bpy.data.materials.new('w'); w.use_nodes = True; w.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.02, .03, .03, 1); w.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .15; p.data.materials.append(w)
    bpy.ops.object.light_add(type='SUN', rotation=(.7, .3, .4)); bpy.context.object.data.energy = 3; S.world = S.world or bpy.data.worlds.new('w'); S.world.use_nodes = True; S.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .6, .7, 1); S.world.node_tree.nodes['Background'].inputs[1].default_value = .6
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); S.collection.objects.link(c); S.camera = c; c.location = (2.5, -7.2, 2.6); c.rotation_euler = (1.22, 0, 0); c.data.lens = 34; S.render.engine = 'CYCLES'; S.cycles.samples = 24; S.cycles.device = 'CPU'; S.render.resolution_x, S.render.resolution_y = 1500, 850; S.render.filepath = os.path.join(OUT, 'shore.png'); bpy.ops.render.render(write_still=True)
