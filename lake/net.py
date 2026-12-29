# net.py: building meshes point by point in Blender: Net collects corners, faces, colours (R G B A) and UVs (metres) for one object with several materials; tube, box, plate, ball. Used by palm.py and parts.py.
import bpy, math, numpy as np
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
class Net:
    def __init__(s): s.V, s.F, s.M, s.C, s.U, s.n = [], [], [], [], [], 0
    def add(s, V, F, mat, C, U): s.V.append(V); s.F += [tuple(i + s.n for i in f) for f in F]; s.M += [mat] * len(F); s.C.append(C); s.U.append(U); s.n += len(V)
    def make(s, name, mats):
        V, C, U = (np.concatenate(q) for q in (s.V, s.C, s.U)); me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], s.F); me.update(); q = np.fromiter((l.vertex_index for l in me.loops), int, len(me.loops)); me.color_attributes.new('what', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.clip(C[q], 0, 1).astype('f').ravel()); me.uv_layers.new(name='uv').data.foreach_set('uv', U[q].astype('f').ravel()); [me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in mats]; me.polygons.foreach_set('material_index', s.M); me.shade_smooth(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o
def tube(net, line, r, k, mat, col):          # a round body along a line
    t = unit(np.gradient(line, axis=0)); a = unit(np.cross(t, [.31, .95, .1])); b = np.cross(t, a); g = np.linspace(0, 2 * math.pi, k + 1); n = len(line); V = (line[:, None] + r[:, None, None] * (np.cos(g)[None, :, None] * a[:, None] + np.sin(g)[None, :, None] * b[:, None])).reshape(-1, 3); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    F = [(i * (k + 1) + j, i * (k + 1) + j + 1, (i + 1) * (k + 1) + j + 1, (i + 1) * (k + 1) + j) for i in range(n - 1) for j in range(k)]; net.add(V, F, mat, np.repeat(col, k + 1, 0), np.stack([np.tile(g / 6.283, n), np.repeat(s, k + 1)], -1))
def box(net, lo, hi, mat, col=(.5, .5, 0, 1), cut=.012, spin=None, at=(0, 0, 0), jitter=None):          # a block with broken edges; long side along the grain (U); spin: 3x3 turn, at: shift
    lo, hi = np.array(lo, float), np.array(hi, float); c = np.minimum(cut, (hi - lo) * .3); V, F, U = [], [], []; L = int(np.argmax(hi - lo)); off = np.random.default_rng(int(abs(lo.sum() * 997 + hi.sum() * 131) * 1000) % 2 ** 31).uniform(0, 3, 2)
    for ax in range(3):
        a, b = [k for k in range(3) if k != ax]; a, b = (a, b) if a == L or b != L else (b, a)
        for sg in (0, 1):
            q = []; 
            for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)): p = np.zeros(3); p[ax] = (lo, hi)[sg][ax]; p[a] = (lo[a] + c[a], hi[a] - c[a])[i]; p[b] = (lo[b] + c[b], hi[b] - c[b])[j]; q.append(len(V)); V.append(p); U.append((p[a] + off[0], p[b] + off[1]))
            n = np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]])[ax]; F.append(tuple(q) if (n > 0) == (sg == 1) else tuple(q[::-1]))
    V = np.array(V); mid = (lo + hi) / 2; edges = {}
    for f in F[:6]:
        for k in range(4): x, y = f[k], f[(k + 1) % 4]; sx = tuple(V[x] > mid); sy = tuple(V[y] > mid); edges.setdefault(frozenset((sx, sy)), []).append((x, y))
    for e in edges.values(): (a, b), (c_, d) = e; F.append((b, a, d, c_))
    corner = {}; [corner.setdefault(tuple(v > mid), []).append(i) for i, v in enumerate(V[:24])]
    for k, t in corner.items(): n = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]]) @ (V[t].mean(0) - mid); F.append(tuple(t) if n > 0 else tuple(t[::-1]))
    if jitter is not None: V = V + jitter
    V = V @ np.array(spin).T if spin is not None else V; net.add(V + np.array(at), F, mat, np.tile(np.array(col, float), (len(V), 1)), np.array(U))
def ball(net, at, r, mat, col=(.5, .5, 0, 1), n=12):
    a, b = np.linspace(0, 2 * math.pi, n + 1), np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1); V = np.array([[math.cos(q) * math.cos(p), math.cos(q) * math.sin(p), math.sin(q)] for q in b for p in a]) * np.array(r) + np.array(at); w = n + 1; net.add(V, [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(n // 2) for i in range(n)], mat, np.tile(np.array(col, float), (len(V), 1)), V[:, :2])
def turn(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
def save(path, objs): bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in objs]; bpy.context.view_layer.objects.active = objs[0]; bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, colors_type='LINEAR'); print([(o.name, len(o.data.polygons), [round(v, 2) for v in o.dimensions], [m.name for m in o.data.materials]) for o in objs])
