# bamboo.py (blender -b -P lake/bamboo.py [-- --look]): three clumps of bamboo as at the west end of Tasik Varsiti (Bambusa vulgaris: close culms, 7 to 11 m, tips hanging over, orange-green stems): out/bamboo.fbx. Solid leaves for Nanite. Colours: R shade, G along (0 foot, 1 tip), B dry or old. Slots bamboo_culm, bamboo_leaf.
import bpy, math, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path.insert(0, HERE); from net import *; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; UP = np.array([0, 0, 1.])
def leaves(net, R, p, d, tone):          # p, d: where and which way n leaves go; each folded along its rib, hanging at the tip
    n = len(p); l = R.uniform(.15, .28, n); w = l * R.uniform(.055, .075, n); s = unit(np.cross(d, UP + R.normal(0, .35, (n, 3)))); up = np.cross(s, d); V, C, U = [], [], []; dry = (R.uniform(0, 1, n) < .05) * R.uniform(.5, 1, n)
    for q, ww in ((0, .25), (.35, 1.), (1., 0.)):
        c = p + d * (l * q)[:, None] - UP * (l * .30 * q * q)[:, None]
        for k in ((c - s * (w * ww)[:, None] + up * (w * ww * .35)[:, None], c + s * (w * ww)[:, None] + up * (w * ww * .35)[:, None]) if ww else (c,)): V.append(k); C.append(np.stack([np.clip(tone + R.uniform(-.25, .25, n), 0, 1), np.full(n, q), dry, np.ones(n)], -1)); U.append(np.stack([np.full(n, .5), l * q], -1))
    V, C, U = (np.stack(x, 1).reshape(-1, x[0].shape[-1]) for x in (V, C, U)); net.add(V, [tuple(b * 5 + i for i in f) for b in range(n) for f in ((0, 1, 3, 2), (2, 3, 4))], 1, C, U)
def clump(k, culms, high, wide):
    R = np.random.default_rng(90 + k); net = Net()
    for i in range(culms):
        g = i * 2.39996 + R.normal(0, .3); rad = wide * math.sqrt((i + .5) / culms); way = np.array([math.cos(g), math.sin(g), 0]); foot = way * rad * .9; h = high * R.uniform(.72, 1.06); n = int(h / .28); u = np.linspace(0, 1, n * 3 + 1); lean = (.10 + .35 * rad / wide) * R.uniform(.7, 1.4); hang = R.uniform(.55, 1.25)
        ang = math.pi / 2 - lean * .5 - lean * .5 * u - hang * u ** 3.2 * 1.35; d = np.cos(ang)[:, None] * way + np.sin(ang)[:, None] * UP + np.cross(UP, way) * (R.normal(0, .10) * u)[:, None]; line = foot - UP * .1 + np.concatenate([np.zeros((1, 3)), np.cumsum(unit(d)[:-1] * h / (n * 3), 0)]); node_ = (np.arange(n * 3 + 1) % 3 == 0); r = .040 * R.uniform(.75, 1.1) * (1 - .86 * u ** 1.5) + .0035 * node_; age = R.uniform(0, 1)
        tube(net, line, r, 7, 0, np.stack([np.full(len(u), age), u, node_ * 1., np.ones(len(u))], -1)); T = unit(np.gradient(line, axis=0))
        for j in np.flatnonzero(node_ & (u > R.uniform(.22, .42))):          # twigs at every joint, leaves at their ends
            for _ in range(R.integers(3, 7)):
                a = R.uniform(0, 6.283); s = unit(np.cross(T[j], [math.cos(a), math.sin(a), .1])); L = R.uniform(.35, 1.25) * (1 - .35 * u[j]); m = 7; t = np.linspace(0, 1, m)[:, None]; tw = line[j] + (s * .82 + T[j] * .55) * L * t - UP * (.34 * L * t ** 2); tube(net, tw, .0045 * (1 - .7 * t[:, 0]), 4, 0, np.tile([.8, .9, 0, 1], (m, 1))); q = R.integers(12, 23); w = np.sort(R.uniform(.28, 1, q)); e = np.stack([np.interp(w, t[:, 0], tw[:, x]) for x in range(3)], -1); td = unit(tw[-1] - tw[-3]); leaves(net, R, e, unit(td * .6 + R.normal(0, .55, (q, 3)) - UP * .38), R.uniform(.25, .75))
    o = net.make(f'bamboo_{k}', ('bamboo_culm', 'bamboo_leaf')); return o
L = [clump(0, 26, 9.5, .95), clump(1, 18, 7.6, .75), clump(2, 34, 11., 1.25)]; save(os.path.join(OUT, 'bamboo.fbx'), L)
if '--look' in sys.argv:
    for i, o in enumerate(L): o.location.x = (0, 7.5, -8)[i]
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 14; s.cycles.use_denoising = False; s.render.resolution_x, s.render.resolution_y = 1200, 720; c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); bpy.context.collection.objects.link(c); s.camera = c; c.location = (0, -21, 2.0); c.rotation_euler = (math.radians(98), 0, 0); c.data.lens = 27; w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .68, .85, 1); l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 4; l.rotation_euler = (.7, .4, .5); bpy.context.collection.objects.link(l)
    for m, a, b in (('bamboo_leaf', (.05, .12, .02), (.13, .24, .04)), ('bamboo_culm', (.24, .13, .03), (.12, .17, .04))): x = bpy.data.materials[m]; x.use_nodes = True; N = x.node_tree; v = N.nodes.new('ShaderNodeVertexColor'); v.layer_name = 'what'; z = N.nodes.new('ShaderNodeSeparateColor'); y = N.nodes.new('ShaderNodeMix'); y.data_type = 'RGBA'; y.inputs[6].default_value = (*a, 1); y.inputs[7].default_value = (*b, 1); N.links.new(v.outputs[0], z.inputs[0]); N.links.new(z.outputs[0], y.inputs[0]); N.links.new(y.outputs[2], N.nodes['Principled BSDF'].inputs['Base Color'])
    s.render.filepath = os.path.join(OUT, 'bamboo.png'); bpy.ops.render.render(write_still=True)
