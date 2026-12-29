# bridge.py (blender -b -P lake/bridge.py [-- --look]): the Song bridge at the west end of the lake: out/bridge.fbx, 'bridge'. The wooden "rainbow bridge" of the scroll 清明上河图 (Kaifeng, the city of 金明池): two sets of straight logs woven into an arch without posts in the water, plank deck, red railing, stone ends, four tall posts with cranes (华表).
# X runs along the bridge, 0 = its middle, z 0 = the water; the deck meets the ground at x = +-L, 2.1 m up. Slots wood, stone, plank, red, gilt, white. Point colours as in parts.py: R tone, G worn, B dirt.
import bpy, math, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); sys.path.insert(0, HERE); from net import *; [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; R = np.random.default_rng(11)
SLOTS = ['wood', 'stone', 'plank', 'red', 'gilt', 'white']; WOOD, STONE, PLANK, RED, GILT, WHITE = range(6); L, W, END, RISE = 13.5, 5.0, 2.1, 3.0
deck = lambda x: END + RISE * (1 - np.clip(np.abs(x) / L, 0, 1) ** 2) ** 1.25; slope = lambda x: math.atan((deck(x + .05) - deck(x - .05)) / .1); FOOT = 11.0; under = lambda x: .75 + (deck(0.) - .62 - .75) * (1 - (np.abs(x) / FOOT) ** 2.1)
tilt = lambda a: np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
def along(net, xs, up, half, high, mat, y, col, cut=.01):          # a board following the deck, piece by piece
    for a, b in zip(xs[:-1], xs[1:]): p, q = np.array([a, deck(a)]), np.array([b, deck(b)]); n = np.linalg.norm(q - p); box(net, (-n / 2 - .01, -half, 0), (n / 2 + .01, half, high), mat, col(), cut, tilt(math.atan2(*(q - p)[::-1])), ((a + b) / 2, y, (p[1] + q[1]) / 2 + up))
def log(net, a, b, r, col): t = np.linspace(0, 1, 7)[:, None]; line = a + (b - a) * t; line += R.normal(0, .008, line.shape); tube(net, line, r * np.linspace(1.04, .94, 7) + R.normal(0, .004, 7), 12, WOOD, np.tile(col, (7, 1))); e = unit(b - a); [box(net, (-.02, -r * .62, -r * .62), (.02, r * .62, r * .62), WOOD, (.8, .6, .2, 1), .01, None, p) for p in (a, b)]
def bridge():
    net = Net(); A, B = np.array([-1, -.38, .38, 1]) * FOOT, np.array([-1, -.70, 0, .70, 1]) * FOOT; ribs = np.linspace(-W / 2 + .22, W / 2 - .22, 17)
    for i, y in enumerate(ribs):          # every second rib belongs to the other set
        X = A if i % 2 else B; r = .165 + R.normal(0, .008)
        for a, b in zip(X[:-1], X[1:]): log(net, np.array([a, y, under(a) + (.05 if i % 2 else -.05)]), np.array([b, y, under(b) + (.05 if i % 2 else -.05)]), r, (R.uniform(.2, .8), R.uniform(.2, .6), R.uniform(.2, .6), 1))
    for X, s in ((A[1:-1], -1), (B[1:-1], 1)):          # cross beams bind one set to the other; their ends stick out, painted, with a gilt boss
        for x in X:
            z = under(x) + s * .02 - .27; box(net, (x - .15, -W / 2 - .42, z - .14), (x + .15, W / 2 + .42, z + .14), RED, (.4, .5, .5, 1), .02)
            for sy in (-1, 1): box(net, (x - .19, sy * (W / 2 + .44) - .03, z - .18), (x + .19, sy * (W / 2 + .44) + .03, z + .18), RED, (.7, .4, .2, 1), .015); ball(net, (x, sy * (W / 2 + .47), z), (.10, .05, .10), GILT, (.6, .5, .2, 1), 10)
    for x in np.arange(-10, 10.1, 1.25): z = deck(x) - .16; box(net, (-.07, -W / 2 + .05, -.10), (.07, W / 2 - .05, .06), WOOD, (R.uniform(.2, .6), .3, .5, 1), .01, tilt(slope(x)), (x, 0, z)); [box(net, (x - .08, y - .08, u), (x + .08, y + .08, z - .08), WOOD, (.4, .3, .6, 1), .01) for i, y in enumerate(ribs) for X in ((A if i % 2 else B),) for u in (np.interp(x, X, under(X)) + .10,) if i % 3 == 1 and z - .1 > u + .06]          # short posts from the logs up to the deck
    x = -L          # deck
    while x < L: w = R.uniform(.19, .27); a = slope(x + w / 2); d = w * math.cos(a); box(net, (-w / 2, -W / 2 - R.uniform(.0, .03), -.08), (w / 2, W / 2 + R.uniform(.0, .03), 0), PLANK, (R.uniform(.1, 1), R.uniform(.2, .9), R.uniform(.2, .6), 1), .010, tilt(a), (x + d / 2, 0, deck(x + d / 2) + R.normal(0, .003))); x += d + .010
    for x in np.arange(-L + .6, L - .3, .62): abs(slope(x)) > .10 and box(net, (-.025, -W / 2 + .5, 0), (.025, W / 2 - .5, .028), PLANK, (.2, .8, .3, 1), .008, tilt(slope(x)), (x, 0, deck(x)))          # strips against slipping
    xs = np.linspace(-L, L, 29)
    for sy in (-1, 1):
        y = sy * (W / 2 + .06); along(net, xs, -.34, .035, .36, RED, y, lambda: (R.uniform(.3, .7), .5, .4, 1), .012); along(net, xs, -.02, .06, .05, RED, y, lambda: (.7, .6, .2, 1)); y = sy * (W / 2 - .06)          # fascia, railing
        for up, r in ((1.02, .052), (.62, .034), (.18, .034)): q = np.linspace(-L, L, 80); tube(net, np.stack([q, 0 * q + y, deck(q) + up], -1), np.full(80, r), 8, RED, np.tile([.5, .6 if up > 1 else .3, .2, 1], (80, 1)))
        for x in xs: z = deck(x); box(net, (x - .06, y - .06, z - .05), (x + .06, y + .06, z + 1.17), RED, (R.uniform(.3, .7), .45, .25, 1), .012); ball(net, (x, y, z + 1.25), (.075, .075, .10), GILT, (.5, .6, .2, 1), 10)
        for x in np.arange(-L + .16, L, .161): z = deck(x); box(net, (x - .014, y - .014, z + .18), (x + .014, y + .014, z + .62), RED, (.55, .4, .3, 1), .004)
    H, Y = .42, W / 2 + .95          # the stone ends, course by course, standing back a little with every course
    for sx in (-1, 1):
        for c in range(7):
            z = -1.05 + c * H; b = .035 * c; x0, x1 = 10.55 + b, 13.9; faces = [(0, y0, y0 + d) for y0, d in cut_(-Y + b, Y - b)] + [(s, u, u + d) for s in (-1, 1) for u, d in cut_(x0 + .5, x1)]
            for f, u, v in faces:
                t = (R.uniform(0, 1), R.uniform(.1, .8), .15 + .7 * (c < 3), 1); j = R.uniform(-.012, .012); q = ((x0 + j, u + .006, z + .005), (x0 + .55, v - .006, z + H - .005)) if f == 0 else ((u + .006, f * (Y - b) - (.5 if f > 0 else j), z + .005), (v - .006, f * (Y - b) + (.5 if f < 0 else j), z + H - .005))
                box(net, (min(sx * q[0][0], sx * q[1][0]), q[0][1], q[0][2]), (max(sx * q[0][0], sx * q[1][0]), q[1][1], q[1][2]), STONE, t, .028)
        a, b = sorted((sx * 11.0, sx * 13.8)); box(net, (a, -Y + .4, -1), (b, Y - .4, 1.88), STONE, (.4, .3, .6, 1), .02); box(net, (min(sx * 10.7, sx * 13.95), -Y + .18, 1.86), (max(sx * 10.7, sx * 13.95), -W / 2 - .12, 2.04), STONE, (.6, .4, .2, 1), .03); box(net, (min(sx * 10.7, sx * 13.95), W / 2 + .12, 1.86), (max(sx * 10.7, sx * 13.95), Y - .18, 2.04), STONE, (.6, .4, .2, 1), .03)
        for sy in (-1, 1):          # post with a crane looking up the water
            p = np.array([sx * 13.1, sy * (W / 2 + .55), 2.04]); g = np.linspace(0, 1, 9); tube(net, p + np.stack([0 * g, 0 * g, g * .5], -1), .30 - .10 * g ** 3, 8, STONE, np.tile([.6, .4, .3, 1], (9, 1))); tube(net, p + np.stack([0 * g, 0 * g, .4 + g * 6.4], -1), .125 - .035 * g, 12, RED, np.tile([.5, .5, .2, 1], (9, 1)))
            for z, h in ((5.5, .62), (5.95, .40)): box(net, (-h, -.035, -.09), (h, .035, .09), RED, (.6, .4, .2, 1), .02, None, p + [0, 0, z]); [ball(net, p + [s * h, 0, z], (.13, .05, .13), GILT, (.6, .5, .2, 1), 12) for s in (-1, 1)]
            top = p + [0, 0, 6.8]; tube(net, top + np.stack([0 * g, 0 * g, g * .14], -1), .10 + .14 * g, 14, GILT, np.tile([.5, .5, .2, 1], (9, 1))); [tube(net, top + np.stack([0 * g, 0 * g + s * .05, .12 + g * .34], -1), np.full(9, .012), 6, WOOD, np.tile([.2, .2, .4, 1], (9, 1))) for s in (-1, 1)]
            body = top + [0, 0, .58]; ball(net, body, (.27, .11, .13), WHITE, (.8, .3, .1, 1), 16); n = np.linspace(0, 1, 9); tube(net, body + np.stack([-sx * (.18 + .16 * np.sin(n * 2.4)), 0 * n, .03 + .50 * n], -1), .055 - .025 * n, 8, WHITE, np.tile([.8, .3, .1, 1], (9, 1))); h = body + [-sx * .29, 0, .55]; ball(net, h, (.06, .038, .038), WHITE, (.7, .3, .1, 1), 10); tube(net, h + np.stack([-sx * n * .20, 0 * n, -.02 * n], -1), .016 * (1 - n * .9), 6, WOOD, np.tile([.2, .2, .3, 1], (9, 1))); ball(net, h + [0, 0, .035], (.03, .025, .015), RED, (.8, .2, .1, 1), 8); tube(net, body + np.stack([sx * (.18 + .22 * n), 0 * n, .02 - .12 * n], -1), .085 * (1 - n * .8), 8, WOOD, np.tile([.1, .2, .5, 1], (9, 1)))
    return net.make('bridge', SLOTS)
def cut_(a, b):          # one course cut into stones of different length
    n = max(1, int(round((b - a) / .85))); e = np.linspace(a, b, n + 1); e[1:-1] += R.uniform(-.16, .16, n - 1); return [(e[i], e[i + 1] - e[i]) for i in range(n)]
o = bridge(); save(os.path.join(OUT, 'bridge.fbx'), [o])
if '--look' in sys.argv:
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 12; s.cycles.use_denoising = False; s.render.resolution_x, s.render.resolution_y = 1400, 700; c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); bpy.context.collection.objects.link(c); s.camera = c; c.location = (-7, -26, 2.6); c.rotation_euler = (math.radians(91.5), 0, math.radians(-14)); c.data.lens = 31; w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.6, .7, .85, 1); l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 3.5; l.rotation_euler = (.8, .3, -.4); bpy.context.collection.objects.link(l)
    for m, a, b in (('wood', (.075, .034, .018), (.15, .075, .040)), ('stone', (.16, .15, .13), (.36, .34, .30)), ('plank', (.17, .14, .10), (.36, .32, .25)), ('red', (.16, .012, .006), (.30, .03, .015)), ('gilt', (.5, .3, .08), (.8, .5, .15)), ('white', (.5, .5, .48), (.8, .8, .76))): x = bpy.data.materials[m]; x.use_nodes = True; N = x.node_tree; v = N.nodes.new('ShaderNodeVertexColor'); v.layer_name = 'what'; z = N.nodes.new('ShaderNodeSeparateColor'); y = N.nodes.new('ShaderNodeMix'); y.data_type = 'RGBA'; y.inputs[6].default_value = (*a, 1); y.inputs[7].default_value = (*b, 1); N.links.new(v.outputs[0], z.inputs[0]); N.links.new(z.outputs[0], y.inputs[0]); N.links.new(y.outputs[2], N.nodes['Principled BSDF'].inputs['Base Color'])
    s.render.filepath = os.path.join(OUT, 'bridge.png'); bpy.ops.render.render(write_still=True)
