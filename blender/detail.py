# 细节零件（env.py 用）。远看像发亮的长方形的，是以前一整块发光的窗格和店门：这里换成
#  · 窗：一间间的格扇 / 槛窗，一扇一格贴图（五种棂格、窗纸、窗后的人影、花瓶、盆景），
#    每个顶点存这间屋的灯照到窗纸多亮（顶点色 Glow，网页里只乘自发光，见 src/lanterns.js winMat）：
#    灯在屋里某处，近的几扇亮、远的暗，有的屋灯暗、有的没点灯
#  · 店门：门洞里一间亮着灯的铺面（后墙货架、挂画或门帘、两边墙、柜台、顶棚），门槛、门帘、开着的门扇
#  · 灯笼：有骨的圆灯笼、长灯笼、六角宫灯；上下盖、提绳、穗子；绸面贴图中间亮两头暗、骨条暗、有字
#  · 屋顶的戗脊、套兽、走兽、连檐、椽头；街上的木桶、箱子、麻袋、推车、长凳、水缸、盆景；码头石阶、系船桩、小船
# 很多小零件攒进一个 bmesh（Parts）再出一个物体：几万个零件不用建几万个 Blender 物体。
# 贴图用 numpy 画，存成 JPEG 放在 tex/cache/out/（导出时原样拷进 GLB，build.py 的 cap_images 不缩这里的图）；
# 删了缓存会重画，改了画法要改文件名里的版本号。
# 随机数用自己的 D：不碰 env.py 的 R（树、店、房子的位置和以前一样，网页 market.js 有写死的树干位置）。
import bpy, bmesh, math, random, os
import numpy as np
from mathutils import Vector, Matrix
from lib import *

D = random.Random(2026)
OUT_TEX = os.path.join(CACHE, 'out')

# ---------- 零件攒成一块网格 ----------
class Parts:
    def __init__(self, glow=False):
        self.bm = bmesh.new(); self.uv = self.bm.loops.layers.uv.verify(); self.mats = []
        self.glow = self.bm.verts.layers.float_color.new('Glow') if glow else None

    def mi(self, m):
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)

    def _tag(self, verts, m, smooth=False):
        k = self.mi(m)
        for f in {f for v in verts for f in v.link_faces}: f.material_index = k; f.smooth = smooth

    @staticmethod
    def _mat4(loc, size=(1, 1, 1), rz=0.0, ry=0.0, rx=0.0):
        return (Matrix.Translation(Vector(loc)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X')
                @ Matrix.Diagonal((size[0], size[1], size[2], 1.0)))

    def box(self, size, loc, m, rz=0.0, ry=0.0, rx=0.0):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=self._mat4(loc, size, rz, ry, rx), calc_uvs=True); self._tag(r['verts'], m)

    def cyl(self, r, h, loc, m, sides=8, r2=None, rz=0.0, ry=0.0, rx=0.0, smooth=True, cap=True):
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h,
                                    matrix=self._mat4(loc, (1, 1, 1), rz, ry, rx), calc_uvs=True)
        self._tag(res['verts'], m, smooth)

    def sphere(self, r, loc, m, scale=(1, 1, 1), seg=8, rings=5, rz=0.0):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=1.0, matrix=self._mat4(loc, (r * scale[0], r * scale[1], r * scale[2]), rz), calc_uvs=True)
        self._tag(res['verts'], m, True)

    def tube(self, pts, r0, r1, m, sides=6, n=3, rmid=None, squash=(1, 1)):
        path = catmull(pts, n) if len(pts) > 2 else [Vector(pts[0]).lerp(Vector(pts[1]), t / n) for t in range(n + 1)]
        ctrl = [r0, rmid, r1] if rmid is not None else [r0, r1]
        V = sweep(self.bm, path, lerp_list(ctrl, len(path)), sides, squash=squash)
        self._tag([v for ring in V for v in ring], m, True)

    def quad(self, pts, uvs, m, glow=None, smooth=False):
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        f = self.bm.faces.new(vs); f.material_index = self.mi(m); f.smooth = smooth
        for lp, uv in zip(f.loops, uvs): lp[self.uv].uv = uv
        if glow is not None and self.glow is not None:
            for v, g in zip(vs, glow): v[self.glow] = (g, g, g, 1.0)
        return f

    def grid(self, P, UV, m, G=None, smooth=False):
        """P、UV（、G）是 [行][列] 的点阵：连成四边面（同一行相邻、上下相邻）。"""
        V = [[self.bm.verts.new(Vector(p)) for p in row] for row in P]
        if G is not None and self.glow is not None:
            for vr, gr in zip(V, G):
                for v, g in zip(vr, gr): v[self.glow] = (g, g, g, 1.0)
        k = self.mi(m)
        for i in range(len(P) - 1):
            for j in range(len(P[0]) - 1):
                f = self.bm.faces.new((V[i][j], V[i][j + 1], V[i + 1][j + 1], V[i + 1][j])); f.material_index = k; f.smooth = smooth
                for lp, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))): lp[self.uv].uv = UV[a][b]
        return V

    def emit(self, name, out, sharp=35, parent=None, coll=None):
        if not self.bm.faces: self.bm.free(); return None
        me = bpy.data.meshes.new(name); self.bm.normal_update(); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        if hasattr(me, 'set_sharp_from_angle'): me.set_sharp_from_angle(angle=math.radians(sharp))
        ob = link(bpy.data.objects.new(name, me), coll); out.append(ob)
        if parent: ob.parent = parent
        return ob

# ---------- numpy 画图的小工具（像素坐标，x 往右、y 往上；第 0 行是贴图下沿，和 UV 的 v 一样）----------
def _aa(d, w=1.0): return np.clip(0.5 - d / w, 0.0, 1.0)            # 有符号距离（里面为负）→ 覆盖率
def _ell(X, Y, cx, cy, rx, ry): return (np.hypot((X - cx) / rx, (Y - cy) / ry) - 1.0) * min(rx, ry)
def _rect(X, Y, x0, y0, x1, y1): return np.maximum(np.maximum(x0 - X, X - x1), np.maximum(y0 - Y, Y - y1))
def _lines(x, p, off=0.0): return np.abs((x - off + p / 2) % p - p / 2)   # 到最近一条线（off + k·p）的距离
def _seg(X, Y, ax, ay, bx, by, r):
    bx_, by_ = bx - ax, by - ay; L2 = bx_ * bx_ + by_ * by_ or 1.0
    h = np.clip(((X - ax) * bx_ + (Y - ay) * by_) / L2, 0, 1)
    return np.hypot(X - ax - bx_ * h, Y - ay - by_ * h) - r
def _paint(img, cov, col): img[:] = img * (1 - cov[..., None]) + np.asarray(col, np.float32) * cov[..., None]

def save_jpg(name, rgb, q=88):
    os.makedirs(OUT_TEX, exist_ok=True); path = os.path.join(OUT_TEX, name + '.jpg')
    H, W = rgb.shape[:2]; im = bpy.data.images.new('tmp_' + name, W, H)
    px = np.concatenate([np.clip(rgb, 0, 1).astype(np.float32), np.ones((H, W, 1), np.float32)], -1)
    im.pixels.foreach_set(px.ravel()); im.filepath_raw = path; im.file_format = 'JPEG'; im.save(quality=q)
    bpy.data.images.remove(im); return path

def _cached(*names):
    paths = [os.path.join(OUT_TEX, n + '.jpg') for n in names]
    return paths if all(os.path.exists(p) for p in paths) else None

def _char(ch, em, sq=1.0):
    """一个字的覆盖率（行 0 在下），宽度乘 sq（贴到圆面上横向会被拉开，先压窄）。"""
    S = int(em * 1.3); c = text_cover(ch, S, S, S / 2, S / 2, em)[::-1]
    if sq != 1.0:
        W2 = max(1, int(S * sq)); xs = np.linspace(0, S - 1, W2)
        c = np.stack([np.interp(xs, np.arange(S), row) for row in c])
    return c

def _stamp(img_cov, c, cx, cy):
    """把覆盖率 c 叠进 img_cov（取大），c 的中心放在 (cx, cy)。"""
    h, w = c.shape; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    H, W = img_cov.shape; xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa < xb and ya < yb: img_cov[ya:yb, xa:xb] = np.maximum(img_cov[ya:yb, xa:xb], c[ya - y0:yb - y0, xa - x0:xb - x0])

# ---------- 窗：贴图集 ----------
WA_C, WA_R, WA_CW, WA_CH = 8, 2, 256, 512     # 8 列 × 2 行，一格 256×512：下一行（v 0–0.5）格扇（下半截是绦环板、裙板），上一行槛窗
WIN_S = 2.0                                   # 窗纸自发光强度（再乘 Glow）
SPECS = [[('grid', None), ('vbar', None), ('diamond', None), ('ice', None), ('grid', 'person'), ('brick', None), ('vbar', 'vase'), ('diamond', 'plant')],
         [('grid', None), ('vbar', None), ('ice', None), ('brick', None), ('diamond', 'person'), ('grid', 'plant'), ('vbar', None), ('ice', 'person')]]

def _lattice(pat, X, Y, Wl, Hl, rng):
    if pat == 'grid':
        px, py = Wl / max(3, round(Wl / 30)), Hl / max(3, round(Hl / 34)); d = np.minimum(_lines(X, px), _lines(Y, py))
    elif pat == 'vbar':
        px = Wl / max(4, round(Wl / 21)); d = _lines(X, px)
        for f in (1 / 3, 2 / 3): d = np.minimum(d, np.abs(Y - Hl * f))
    elif pat == 'diamond':
        d = np.minimum(_lines(X + Y, 44.0), _lines(X - Y, 44.0)) / math.sqrt(2)
    elif pat == 'brick':   # 步步锦一类：横棂一道道，竖棂一排排错开
        py, px = Hl / max(4, round(Hl / 27)), Wl / max(2, round(Wl / 54)); row = np.floor(Y / py)
        d = np.minimum(_lines(Y, py), _lines(X - (row % 2) * px / 2, px))
    else:                  # 冰裂纹：随机点的 Voronoi 边
        n = max(8, int(Wl * Hl / 1700)); pts = []                     # 种子点彼此至少隔 26 px：挨太近的两个点之间会糊成一片
        for _ in range(n * 60):
            q = rng.uniform([-16, -16], [Wl + 16, Hl + 16])
            if all((q[0] - o[0]) ** 2 + (q[1] - o[1]) ** 2 > 26 ** 2 for o in pts): pts.append(q)
            if len(pts) >= n: break
        P = np.array(pts)
        dd = np.sqrt((X[..., None] - P[:, 0]) ** 2 + (Y[..., None] - P[:, 1]) ** 2); dd.sort(-1); d = (dd[..., 1] - dd[..., 0]) / 2
    d = np.minimum(d, np.minimum(np.minimum(X, Wl - X), np.minimum(Y, Hl - Y)) - 2.0)   # 仔边：棂格区四周一圈
    return _aa(d - 2.6)    # 棂条宽约 5 px

def _silhouette(kind, X, Y, Wl, Hl, rng):
    cx = Wl * rng.uniform(0.4, 0.6); s = np.full(X.shape, 1e9, np.float32)
    if kind == 'person':      # 坐着的人：头、发髻、肩、身子
        hy = Hl * rng.uniform(0.38, 0.5)
        s = np.minimum(s, _ell(X, Y, cx, hy, 21, 24)); s = np.minimum(s, _ell(X, Y, cx + rng.uniform(-6, 6), hy + 24, 10, 9))
        s = np.minimum(s, _ell(X, Y, cx, hy - 56, 58, 38))
        s = np.minimum(s, _rect(X, Y, cx - 50, -10, cx + 50, hy - 52))
        s = np.minimum(s, _rect(X, Y, cx - 7, hy - 34, cx + 7, hy - 16))
    elif kind == 'vase':      # 花瓶插花
        s = np.minimum(s, _ell(X, Y, cx, Hl * 0.2, 30, 38)); s = np.minimum(s, _rect(X, Y, cx - 8, Hl * 0.2, cx + 8, Hl * 0.2 + 52))
        top = (cx, Hl * 0.2 + 50)
        for k in range(4):
            a = rng.uniform(0.35, 2.8); L = rng.uniform(50, 110); e = (top[0] + math.cos(a) * L, top[1] + math.sin(a) * L)
            s = np.minimum(s, _seg(X, Y, *top, *e, 2.2))
            for t in (0.5, 0.8, 1.0): s = np.minimum(s, _ell(X, Y, top[0] + (e[0] - top[0]) * t, top[1] + (e[1] - top[1]) * t, 7, 7))
    else:                     # 盆景
        s = np.minimum(s, _rect(X, Y, cx - 28, -10, cx + 28, 44))
        for k in range(7):
            a = 0.5 + k * (2.14 / 6) + rng.uniform(-0.12, 0.12); L = rng.uniform(70, 130)
            ca, sa = math.cos(a), math.sin(a); u = (X - cx) * ca + (Y - 44) * sa; w = -(X - cx) * sa + (Y - 44) * ca
            s = np.minimum(s, (np.hypot((u - L / 2) / (L / 2), w / 9) - 1) * 9)
    return _aa(s, 6.0)

def window_atlas():
    names = ('win_base_v2', 'win_emit_v2')
    c = _cached(*names)
    if c: return c
    rng = np.random.default_rng(5); W, H = WA_C * WA_CW, WA_R * WA_CH
    base = np.zeros((H, W, 3), np.float32); emit = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:WA_CH, 0:WA_CW].astype(np.float32) + 0.5
    wood, wood_hi, paper = np.array([0.22, 0.085, 0.045]), np.array([0.36, 0.15, 0.08]), np.array([0.82, 0.76, 0.62])
    tints = [(1.0, 0.74, 0.45), (1.0, 0.68, 0.38), (1.0, 0.8, 0.56), (0.98, 0.63, 0.33)]
    fx, fy = 0.07 * WA_CW, 0.03 * WA_CH
    for r in range(WA_R):
        for c in range(WA_C):
            pat, sil = SPECS[r][c]
            lo, hi = (0.40 if r == 0 else 0.03) * WA_CH, 0.97 * WA_CH
            Xl, Yl, Wl, Hl = xx - fx, yy - lo, WA_CW - 2 * fx, hi - lo
            inl = ((Xl > 0) & (Xl < Wl) & (Yl > 0) & (Yl < Hl)).astype(np.float32)
            bars = _lattice(pat, Xl, Yl, Wl, Hl, rng); op = inl * (1 - bars)
            grain = 0.88 + 0.12 * np.sin(xx * 0.9 + rng.uniform(0, 6)) * np.sin(yy * 0.05 + rng.uniform(0, 6))
            B = wood[None, None, :] * grain[..., None]
            if r == 0:   # 格扇下半截：绦环板（0.31–0.38）、裙板（0.045–0.29），起线和当中一个如意团花
                for y0, y1 in ((0.31, 0.38), (0.045, 0.29)):
                    _paint(B, _aa(np.abs(_rect(xx, yy, fx + 7, y0 * WA_CH + 6, WA_CW - fx - 7, y1 * WA_CH - 6)) - 1.4), wood_hi)
                cyq = 0.167 * WA_CH; _paint(B, _aa(np.abs(_ell(xx, yy, WA_CW / 2, cyq, 50, 40)) - 2.0), wood_hi)
                _paint(B, _aa(_ell(xx, yy, WA_CW / 2, cyq, 16, 12)), wood_hi)
            fib = 1 + 0.035 * np.sin(xx * 0.23 + rng.uniform(0, 6)) * np.sin(yy * 0.11 + rng.uniform(0, 6)) + 0.02 * np.sin(yy * 0.6 + xx * 0.05)
            _paint(B, op * 1.0, paper)
            B = np.where(op[..., None] > 0, B * fib[..., None], B)
            vig = 0.8 + 0.2 * np.clip(np.sin(np.pi * Xl / Wl), 0, 1) ** 0.6 * np.clip(np.sin(np.pi * Yl / Hl), 0, 1) ** 0.4
            for f in (1 / 3, 2 / 3): vig = vig * (1 - 0.07 * _aa(np.abs(Yl - Hl * f) - 1.0))   # 糊纸的接缝
            E = np.array(tints[(c + r * 3) % 4], np.float32)[None, None, :] * (op * vig * fib)[..., None]
            if sil: E *= (1 - 0.72 * _silhouette(sil, Xl, Yl, Wl, Hl, rng))[..., None]
            base[r * WA_CH:(r + 1) * WA_CH, c * WA_CW:(c + 1) * WA_CW] = B
            emit[r * WA_CH:(r + 1) * WA_CH, c * WA_CW:(c + 1) * WA_CW] = E
    return save_jpg(names[0], base, 88), save_jpg(names[1], emit, 90)

def win_mat():
    m = bpy.data.materials.get('WinPaper')
    if m: return m
    pb, pe = window_atlas()
    m = mat('WinPaper', '#ffffff', 0.75, ds=True); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tb = nt.nodes.new('ShaderNodeTexImage'); tb.image = bpy.data.images.load(pb, check_existing=True)
    te = nt.nodes.new('ShaderNodeTexImage'); te.image = bpy.data.images.load(pe, check_existing=True)
    va = nt.nodes.new('ShaderNodeVertexColor'); va.layer_name = 'Glow'   # 顶点色要接进材质导出器才导出 COLOR_0（网页里它只乘自发光）
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
    sock = lambda L, n: next(x for x in L if x.name == n and x.type == 'RGBA')
    next(x for x in mx.inputs if x.name == 'Factor' and x.type == 'VALUE').default_value = 1.0
    nt.links.new(tb.outputs['Color'], sock(mx.inputs, 'A')); nt.links.new(va.outputs['Color'], sock(mx.inputs, 'B'))
    nt.links.new(sock(mx.outputs, 'Result'), b.inputs['Base Color'])
    nt.links.new(te.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = WIN_S
    return m

def room_light(kind):
    """一间屋的灯：返回 f(s, zf)（s 沿这一间 0..1，zf 窗高 0..1）→ 窗纸亮度。店铺一层（kind 0）都亮；楼上、住家有暗的、没点灯的。"""
    if kind == 0: L = D.uniform(0.72, 1.0)
    else:
        q = D.random(); L = D.uniform(0.55, 1.0) if q < 0.74 else D.uniform(0.18, 0.42) if q < 0.92 else D.uniform(0.02, 0.07)
    sl, hl, wl = D.uniform(0.1, 0.9), D.uniform(0.2, 0.55), D.uniform(0.3, 0.7)
    return lambda s, zf: L * (0.3 + 0.7 * math.exp(-((s - sl) / wl) ** 2 - ((zf - hl) / 0.8) ** 2))

def win_row(P, G, p0, p1, n_out, z0, h, kind, fm, lw=0.72, sill=False, depth=0.07, light=None, posts=True):
    """一间的窗：p0→p1（世界 xy）的窗面，n_out 朝外；kind 0 格扇（带裙板）/ 1 槛窗。窗扇进 G（带 Glow），框进 P（材质 fm）。"""
    a, b = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0)); d = b - a; L = d.length
    if L < 0.2: return
    t = d / L; no = Vector((n_out[0], n_out[1], 0)).normalized()
    if Vector((t.y, -t.x, 0)).dot(no) < 0: a, b, d, t = b, a, -d, -t      # 窗扇的正面朝外（d × z 朝 n_out）
    rz = math.atan2(t.y, t.x)
    n = max(1, round(L / lw)); f = light or room_light(kind); zs = (0.0, 0.45, 1.0)
    for i in range(n):
        s0, s1 = i / n, (i + 1) / n; c = D.randrange(WA_C); k = D.uniform(0.88, 1.06)
        ua, ub = (c + 0.012) / WA_C, (c + 0.988) / WA_C
        if D.random() < 0.5: ua, ub = ub, ua
        va, vb = (kind + 0.006) / WA_R, (kind + 0.994) / WA_R
        Pp = [[a + d * s + Vector((0, 0, z0 + h * z)) for s in (s0, s1)] for z in zs]
        UV = [[(u, va + (vb - va) * z) for u in (ua, ub)] for z in zs]
        GG = [[min(1.0, f(s, z) * k) for s in (s0, s1)] for z in zs]
        G.grid(Pp, UV, win_mat(), GG)
        if 0 < i: P.box((0.04, depth * 0.6, h), a + d * s0 + no * (depth * 0.3) + Vector((0, 0, z0 + h / 2)), fm, rz=rz)
    c = a + d * 0.5 + no * (depth * 0.5)
    for z in (z0 - 0.03, z0 + h + 0.03): P.box((L + 0.1, depth, 0.07), c + Vector((0, 0, z)), fm, rz=rz)
    if posts:
        for s in (0, 1): P.box((0.08, depth, h + 0.12), a + d * s + no * (depth * 0.5) + Vector((0, 0, z0 + h / 2)), fm, rz=rz)
    if sill: P.box((L + 0.24, 0.16, 0.05), a + d * 0.5 + no * 0.08 + Vector((0, 0, z0 - 0.09)), fm, rz=rz)

# ---------- 灯笼 ----------
def lantern_texture():
    c = _cached('lantern_v2')
    if c: return c[0]
    W, H = 1024, 256; img = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5; v = yy / H
    for (x0, x1), base, hot, ink, ch in (((0, 410), (1.0, 0.27, 0.1), (1.0, 0.62, 0.3), (0.12, 0.02, 0.01), '福'),
                                        ((410, 820), (1.0, 0.64, 0.22), (1.0, 0.86, 0.56), (0.55, 0.08, 0.04), '吉')):
        X, V = xx[:, x0:x1] - x0, v[:, x0:x1]; Wr = x1 - x0
        b = 0.3 + 0.7 * np.sin(np.pi * V) ** 1.3                                    # 中间亮、两头暗（蜡烛在当中）
        m = 0.55 * np.sin(np.pi * V) ** 6
        col = np.array(base)[None, None, :] * (1 - m[..., None]) + np.array(hot)[None, None, :] * m[..., None]
        f = 1 - 0.45 * _aa(_lines(X, Wr / 12) - 1.8)                                # 竹骨
        f = f * (0.45 + 0.55 * np.clip(np.minimum(V, 1 - V) / 0.06, 0, 1))
        f = f * (1 + 0.03 * np.sin(yy[:, x0:x1] * 1.7) * np.sin(X * 1.3))           # 绸纹
        cov = np.zeros(X.shape, np.float32); cc = _char(ch, 100, 0.5)
        for cx in (Wr * 0.25, Wr * 0.75): _stamp(cov, cc, cx, H * 0.5)
        rgb = col * (b * f)[..., None]
        rgb = rgb * (1 - cov[..., None]) + np.array(ink)[None, None, :] * (b * cov)[..., None]
        img[:, x0:x1] = rgb
    x0 = 820; X, Y = xx[:, x0:] - x0, yy[:, x0:]; Wp = W - x0                           # 宫灯的绢面：米色、红边、金线、一枝梅
    b = 0.55 + 0.45 * np.exp(-((X - Wp / 2) / (Wp * 0.55)) ** 2 - ((Y - H / 2) / (H * 0.5)) ** 2)
    P = np.array([1.0, 0.86, 0.62])[None, None, :] * b[..., None]
    _paint(P, 1 - _aa(_rect(X, Y, 12, 12, Wp - 12, H - 12)), (0.5, 0.06, 0.03))
    _paint(P, _aa(np.abs(_rect(X, Y, 20, 20, Wp - 20, H - 20)) - 1.5), (0.9, 0.62, 0.22))
    br = [(40, 30), (85, 95), (120, 150), (150, 210)]; br2 = [(85, 95), (140, 110), (170, 120)]
    for pts in (br, br2):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]): _paint(P, _aa(_seg(X, Y, ax, ay, bx, by, 3.0)), (0.22, 0.1, 0.06))
    for (px, py) in ((70, 70), (100, 118), (128, 165), (145, 200), (160, 116), (112, 88), (152, 140)):
        _paint(P, _aa(_ell(X, Y, px, py, 7, 7)), (0.98, 0.52, 0.55))
    img[:, x0:] = P
    return save_jpg('lantern_v2', img, 90)

def lantern_mat():
    m = bpy.data.materials.get('LanternSilk')
    if m: return m
    return mat('LanternSilk', '#ffffff', 0.55, emit_image=bpy.data.images.load(lantern_texture(), check_existing=True), strength=3.0)

def lantern(P, p, r, M, kind=0, shape='round', cord=0.0, tassel=True, detail=None):
    """灯笼，p 是中心：kind 0 红 / 1 黄；shape round 圆、long 长、hex 六角宫灯；cord 往上的提绳长。detail：0 远处的简单版。"""
    lm = lantern_mat(); x, y, z = p; c = Vector(p)
    big = r >= 0.19 if detail is None else bool(detail)
    if shape == 'hex':
        rings = [(0.72, -1.15), (1.0, -0.82), (1.0, 0.82), (0.72, 1.15)]
        for k in range(6):
            a0, a1 = k * math.pi / 3, (k + 1) * math.pi / 3
            Pp = [[c + Vector((math.cos(a) * rr * r, math.sin(a) * rr * r, zz * r)) for a in (a0, a1)] for rr, zz in rings]
            UV = [[(u, (zz + 1.15) / 2.3) for u in (0.81, 0.995)] for rr, zz in rings]
            P.grid(Pp, UV, lm)
        for k in range(6):   # 六根立柱、顶上的冠、底座、六个角上挂穗子
            a = k * math.pi / 3; e = c + Vector((math.cos(a) * r * 1.02, math.sin(a) * r * 1.02, 0))
            P.box((0.03 * r / 0.25, 0.03 * r / 0.25, 1.7 * r), e, M['red'], rz=a)
            tip = c + Vector((math.cos(a) * r * 1.25, math.sin(a) * r * 1.25, 1.22 * r))
            P.tube([e + Vector((0, 0, 0.85 * r)), tip + Vector((0, 0, -0.05 * r)), tip + Vector((math.cos(a) * 0.12 * r, math.sin(a) * 0.12 * r, 0.12 * r))], 0.03 * r, 0.015 * r, M['gold'], sides=4, n=2)
            if big:
                P.cyl(0.07 * r, 0.6 * r, tip + Vector((0, 0, -0.4 * r)), M['rope'], sides=5, r2=0.025 * r)
        P.cyl(0.8 * r, 0.16 * r, c + Vector((0, 0, 1.22 * r)), M['red'], sides=6, smooth=False)
        P.cyl(0.55 * r, 0.22 * r, c + Vector((0, 0, 1.38 * r)), M['gold'], sides=6, r2=0.25 * r, smooth=False)
        P.cyl(0.78 * r, 0.14 * r, c + Vector((0, 0, -1.2 * r)), M['red'], sides=6, smooth=False)
        P.cyl(0.4 * r, 0.25 * r, c + Vector((0, 0, -1.4 * r)), M['gold'], sides=6, r2=0.7 * r, smooth=False)
        zt, zb = 1.5 * r, -1.55 * r
    else:
        hz = 1.05 if shape == 'round' else 1.55
        sides = 24 if big else 12; rings = 8 if big else 5; ribs = 12; rd = 0.035 if big else 0.0
        u0 = 0.0 if kind == 0 else 0.4; Pp, UV = [], []
        for i in range(rings + 1):
            t = i / rings; ph = (0.17 + 0.66 * t) * math.pi; rad = r * math.sin(ph) ** (1.0 if shape == 'round' else 0.45); zz = -hz * r * math.cos(ph)
            row, ruv = [], []
            for j in range(sides + 1):
                th = 2 * math.pi * j / sides; rr = rad * (1 - rd + rd * abs(math.sin(ribs * th / 2)))
                row.append(c + Vector((rr * math.cos(th), rr * math.sin(th), zz))); ruv.append((u0 + 0.4 * j / sides, t))
            Pp.append(row); UV.append(ruv)
        P.grid(Pp, UV, lm, smooth=True)
        if big:
            for j in range(0, sides, 4):
                P.tube([row[j] for row in Pp], .017*r, .017*r, M['gold'], sides=4, n=1)
        re = r * math.sin(0.17 * math.pi) ** (1.0 if shape == 'round' else 0.45); zt = hz * r * math.cos(0.17 * math.pi); zb = -zt
        for zc, s in ((zt, 1), (zb, -1)):   # 上下的盖：黑漆木圈 + 金边
            P.cyl(re * 1.08, 0.13 * r, c + Vector((0, 0, zc + s * 0.05 * r)), M['board'], sides=12 if big else 8)
            if big: P.cyl(re * 1.16, 0.03 * r, c + Vector((0, 0, zc + s * 0.005 * r)), M['gold'], sides=12)
        zt += 0.12 * r; zb -= 0.12 * r
    if cord > 0: P.cyl(0.006 + 0.02 * r, cord, c + Vector((0, 0, zt + cord / 2)), M['rope'], sides=4)
    if tassel:   # 穗子：一个结、一束往下散开的丝
        P.sphere(0.09 * r, c + Vector((0, 0, zb - 0.06 * r)), M['rope'], seg=6, rings=4)
        L = 0.95 * r if shape != 'long' else 1.2 * r
        P.cyl(0.11 * r, L, c + Vector((0, 0, zb - 0.12 * r - L / 2)), M['rope'], sides=6 if big else 4, r2=0.035 * r)

# ---------- 店门里的铺面 ----------
def interior_texture():
    c = _cached('interior_v1')
    if c: return c[0]
    W, H = 1024, 512; rng = np.random.default_rng(9)
    img = np.zeros((H, W, 3), np.float32); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    goods = [(0.45, 0.62, 0.52), (0.42, 0.24, 0.13), (0.86, 0.83, 0.76), (0.62, 0.14, 0.08), (0.17, 0.22, 0.42), (0.78, 0.62, 0.26), (0.3, 0.3, 0.28)]
    def wall(X, Y, Wr, lx, ly):
        b = 0.42 + 0.58 * np.exp(-((X - lx) / (Wr * 0.55)) ** 2 - ((Y - ly) / (H * 0.55)) ** 2)
        tex = 1 + 0.04 * np.sin(X * 0.13 + Y * 0.07) * np.sin(Y * 0.19)
        return np.array([0.66, 0.5, 0.32])[None, None, :] * (b * tex)[..., None], b
    def shelf_goods(A, X, Y, b, x0, x1, ys):
        bb = b[..., None]
        for sy in ys:
            _paint(A, _aa(_rect(X, Y, x0, sy - 16, x1, sy - 2), 8.0) * 0.35, (0, 0, 0))                         # 板下的影子
            x = x0 + rng.uniform(4, 12)
            while x < x1 - 20:
                k = rng.integers(0, 4); col = np.array(goods[rng.integers(0, len(goods))]) * (0.75 + 0.25 * rng.random())
                if k == 0:   # 罐
                    w, h = rng.uniform(12, 20), rng.uniform(22, 40)
                    cov = np.maximum(_aa(_ell(X, Y, x + w, sy + h * 0.45, w, h * 0.45)), _aa(_rect(X, Y, x + w * 0.55, sy + h * 0.8, x + w * 1.45, sy + h)))
                elif k == 1:  # 盒、匣
                    w, h = rng.uniform(16, 34), rng.uniform(12, 30); cov = _aa(_rect(X, Y, x, sy, x + 2 * w * 0.8, sy + h))
                elif k == 2:  # 一摞碗
                    w, h = rng.uniform(14, 20), 0; cov = np.zeros_like(X)
                    for j in range(rng.integers(2, 5)): cov = np.maximum(cov, _aa(_ell(X, Y, x + w, sy + 4 + j * 7, w, 4.5)))
                else:         # 一匹布
                    w, h = rng.uniform(18, 26), rng.uniform(14, 18); cov = _aa(_rect(X, Y, x, sy, x + 2 * w, sy + h) - 4)
                _paint(A, cov, col[None, None, :] * bb)
                x += 2 * w + rng.uniform(3, 10)
            _paint(A, _aa(_rect(X, Y, x0 - 4, sy - 3, x1 + 4, sy + 3)), np.array([0.2, 0.1, 0.055])[None, None, :] * bb)   # 板
    for v, (x0, x1) in enumerate(((0, 410), (410, 820))):
        X, Y = xx[:, x0:x1] - x0, yy[:, x0:x1]; Wr = x1 - x0
        A, b = wall(X, Y, Wr, Wr * rng.uniform(0.35, 0.65), H * 0.8)
        if v == 0:   # 杂货铺：两边三层货架，当中挂一幅字
            shelf_goods(A, X, Y, b, 14, Wr * 0.36, (H * 0.3, H * 0.52, H * 0.74)); shelf_goods(A, X, Y, b, Wr * 0.64, Wr - 14, (H * 0.3, H * 0.52, H * 0.74))
            sx0, sx1, sy0, sy1 = Wr * 0.41, Wr * 0.59, H * 0.3, H * 0.88
            _paint(A, _aa(_rect(X, Y, sx0 - 5, sy0 - 8, sx1 + 5, sy1 + 8)), (0.32, 0.2, 0.1))
            _paint(A, _aa(_rect(X, Y, sx0, sy0, sx1, sy1)), np.array([0.86, 0.8, 0.64]) * 0.95)
            for col_x in (0.35, 0.65):
                y = sy1 - 18
                while y > sy0 + 26:
                    L = rng.uniform(10, 22); cx = sx0 + (sx1 - sx0) * col_x + rng.uniform(-3, 3)
                    _paint(A, _aa(_seg(X, Y, cx - rng.uniform(-5, 5), y, cx + rng.uniform(-5, 5), y - L, rng.uniform(2.0, 3.4))), (0.08, 0.06, 0.05)); y -= L + rng.uniform(5, 12)
        else:        # 酒肆：下面一排排酒瓮，上面一层小罐，当中蓝布门帘写个酒字
            for row, (cy, rr) in enumerate(((H * 0.1, 30), (H * 0.24, 26))):
                for k in range(9):
                    cx = 26 + k * (Wr - 52) / 8 + (row * 14)
                    if Wr * 0.37 < cx < Wr * 0.63: continue
                    _paint(A, _aa(_ell(X, Y, cx, cy + rr, rr * 0.85, rr)), np.array([0.36, 0.2, 0.1]) * rng.uniform(0.8, 1.1))
                    _paint(A, _aa(_ell(X, Y, cx, cy + rr * 1.95, rr * 0.4, rr * 0.18)), (0.7, 0.16, 0.08))   # 红布封口
            shelf_goods(A, X, Y, b, 14, Wr * 0.34, (H * 0.58, H * 0.76)); shelf_goods(A, X, Y, b, Wr * 0.66, Wr - 14, (H * 0.58, H * 0.76))
            dx0, dx1 = Wr * 0.38, Wr * 0.62
            _paint(A, _aa(_rect(X, Y, dx0 - 8, 0, dx1 + 8, H * 0.86)), (0.26, 0.15, 0.08))
            cur = np.array([0.15, 0.2, 0.38]) * (0.8 + 0.2 * np.sin(X * 0.4))[..., None]
            cov = _aa(_rect(X, Y, dx0, H * 0.18, dx1, H * 0.82)) * (1 - _aa(np.abs(X - (dx0 + dx1) / 2) - 1.5))
            A[:] = A * (1 - cov[..., None]) + cur * cov[..., None]
            _paint(A, _aa(_rect(X, Y, dx0, 0, dx1, H * 0.18)), (0.05, 0.035, 0.03))          # 门帘下面露出里间的暗
            cv = np.zeros(X.shape, np.float32); _stamp(cv, _char('酒', 70), (dx0 + dx1) / 2, H * 0.62); _paint(A, cv, (0.9, 0.86, 0.78))
        _paint(A, _aa(_rect(X, Y, -1, -1, Wr + 1, 12)), (0.16, 0.08, 0.04))                       # 踢脚
        img[:, x0:x1] = A
    X, Y = xx[:, 820:] - 820, yy[:, 820:]; Wr = W - 820
    A, b = wall(X, Y, Wr, Wr * 1.0, H * 0.78)
    shelf_goods(A, X, Y, b, 20, Wr - 20, (H * 0.55,))
    _paint(A, _aa(_rect(X, Y, -1, -1, Wr + 1, 12)), (0.16, 0.08, 0.04))
    img[:, 820:] = A
    return save_jpg('interior_v1', img, 88)

def interior_mat():
    m = bpy.data.materials.get('ShopInterior')
    if m: return m
    return mat('ShopInterior', '#ffffff', 0.85, emit_image=bpy.data.images.load(interior_texture(), check_existing=True), strength=1.1)

def blind_texture():
    c = _cached('blind_v1')
    if c: return c[0]
    W, H = 256, 256; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    slat = np.array([0.6, 0.46, 0.25])[None, None, :] * (0.85 + 0.15 * np.sin(xx * 0.31 + np.sin(yy * 0.9) * 2))[..., None]
    gap = _aa(np.abs((yy % 8) - 7.5) - 0.9)
    img = slat * (1 - gap[..., None]) + np.array([1.0, 0.72, 0.42])[None, None, :] * gap[..., None]
    for cx in (W * 0.22, W * 0.78): _paint(img, _aa(np.abs(xx - cx) - 1.6), (0.25, 0.12, 0.06))
    return save_jpg('blind_v1', img, 88)

def blind_mat():
    m = bpy.data.materials.get('Blind')
    if m: return m
    return mat('Blind', '#ffffff', 0.8, emit_image=bpy.data.images.load(blind_texture(), check_existing=True), strength=0.45, ds=True)

def blind(P, a, b, z_top, h, no, M, drop):
    """竹帘：从窗顶垂下 drop（0..1）那么长，卷起的部分是一根卷轴。a、b 是窗的两端（世界 xy）。"""
    A, B = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0)); n = Vector((no[0], no[1], 0)) * 0.1; hh = h * drop
    if hh > 0.05:
        P.quad([A + n + Vector((0, 0, z_top - hh)), B + n + Vector((0, 0, z_top - hh)), B + n + Vector((0, 0, z_top)), A + n + Vector((0, 0, z_top))],
               [(0, 0), ((B - A).length / 1.2, 0), ((B - A).length / 1.2, hh / 1.2), (0, hh / 1.2)], blind_mat())
    d = B - A; P.cyl(0.04, d.length + 0.06, A + d * 0.5 + n * 1.2 + Vector((0, 0, z_top - hh)), M['cloth2'], sides=6, ry=math.pi / 2, rz=math.atan2(d.y, d.x))
    for s in (0.2, 0.8): P.box((0.015, 0.015, 0.25), A + d * s + n * 1.3 + Vector((0, 0, z_top - hh - 0.12)), M['rope'])

def shop_door(P, u0, u1, yf, z0, H, d, M, extra):
    """店门洞里的铺面：进深 2.4 m 的一间（后墙货架、两边墙、地板、顶棚），柜台、里头一盏灯、门槛、门帘、靠墙开着的门扇。"""
    w = u1 - u0; cx = (u0 + u1) / 2; y0, y1 = yf + 0.2, yf + min(2.6, d - 0.6); top = z0 + H; im = interior_mat()
    v = extra.get('wine', D.randrange(2)); ua, ub = (0.004 + 0.4 * v, 0.396 + 0.4 * v)   # 后墙：0 杂货（货架、挂字）/ 1 酒肆（酒瓮、门帘写酒）
    if D.random() < 0.5: ua, ub = ub, ua
    P.quad([(u0, y1, z0), (u1, y1, z0), (u1, y1, top), (u0, y1, top)], [(ua, 0), (ub, 0), (ub, 1), (ua, 1)], im)
    P.quad([(u0, y0, z0), (u0, y1, z0), (u0, y1, top), (u0, y0, top)], [(0.805, 0), (0.995, 0), (0.995, 1), (0.805, 1)], im)
    P.quad([(u1, y1, z0), (u1, y0, z0), (u1, y0, top), (u1, y1, top)], [(0.995, 0), (0.805, 0), (0.805, 1), (0.995, 1)], im)
    P.box((w, y1 - y0, 0.05), (cx, (y0 + y1) / 2, z0 - 0.02), M['wood'])
    P.box((w, y1 - y0, 0.06), (cx, (y0 + y1) / 2, top + 0.03), M['board'])
    for k in range(3): P.box((w, 0.1, 0.12), (cx, y0 + (y1 - y0) * (k + 0.5) / 3, top - 0.03), M['wood'])      # 顶棚的梁
    side = D.choice((-1, 1)); cw = w * 0.42; ccx = cx + side * (w / 2 - cw / 2 - 0.1)                         # 柜台
    P.box((cw, 0.5, 0.92), (ccx, y0 + 1.05, z0 + 0.46), M['wood']); P.box((cw + 0.08, 0.58, 0.05), (ccx, y0 + 1.05, z0 + 0.945), M['red'])
    for k in range(D.randint(2, 4)):
        px = ccx + D.uniform(-cw / 2 + 0.12, cw / 2 - 0.12); kk = D.random()
        if kk < 0.4: P.sphere(0.09, (px, y0 + 1.05, z0 + 1.05), M['jar'], scale=(1, 1, 1.2), seg=8, rings=5)
        elif kk < 0.7: P.box((0.18, 0.14, 0.12), (px, y0 + 1.05, z0 + 1.03), D.choice((M['gold'], M['board'], M['jade'])), rz=D.uniform(-0.4, 0.4))
        else: P.cyl(0.1, 0.07, (px, y0 + 1.05, z0 + 1.0), M['cloth2'], sides=8, r2=0.13)
    lantern(P, (cx - side * w * 0.18, y0 + 1.3, top - 0.5), 0.14, M, kind=D.randrange(2), cord=0.3, detail=0)
    P.box((w + 0.1, 0.14, 0.16), (cx, yf + 0.15, z0 + 0.06), M['wood'])                                       # 门槛
    for s in (-1, 1): P.box((0.05, w / 2 - 0.08, H - 0.12), (cx + s * (w / 2 - 0.04), y0 + w / 4, z0 + (H - 0.12) / 2), M['red'])   # 门扇靠墙开着
    cm = extra['curtain']; nst = 3                                                                            # 门帘：三幅
    for k in range(nst):
        sw = (w - 0.1) / nst; P.box((sw - 0.04, 0.02, 0.5), (u0 + 0.05 + sw * (k + 0.5), yf + 0.1, top - 0.26), cm)

# ---------- 屋顶 ----------
def roof_trim(P, cx, cy, a0, b0, a1, b1, z0, z1, M, lift, K=8, per=12, curve=1.7, rafters=True, beasts=True):
    """roof_shell 那片屋面的戗脊（顺着四个翼角的弧线）、角上的套兽和走兽、檐口一圈连檐、檐下一排椽头。"""
    def ring(k):
        t = k / K; return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t, z0 + (z1 - z0) * t ** curve, lift * (1 - t) ** 2
    for sx in (1, -1):
        for sy in (1, -1):
            pts = []
            for k in range(K + 1):
                A, B, z, L = ring(k); pts.append(Vector((cx + sx * A, cy + sy * B, z + L + 0.06)))
            tip = pts[0] + (pts[0] - pts[1]).normalized() * 0.22 + Vector((0, 0, 0.1))
            P.tube([tip] + pts, 0.06, 0.1, M['roof'], sides=6, n=2)
            P.sphere(0.1, tip + Vector((0, 0, 0.02)), M['jade'], scale=(1.3, 1.3, 1), seg=8, rings=5)
            if beasts:
                for k in (1, 2, 3):
                    q = pts[k] + (pts[k + 1] - pts[k]) * 0.3
                    P.sphere(0.06, q + Vector((0, 0, 0.09)), M['jade'], scale=(0.8, 0.8, 1.5), seg=6, rings=4)
    A, B, z, L = ring(0)
    corners = [(A, B), (-A, B), (-A, -B), (A, -B)]
    for k in range(4):
        (xa, ya), (xb, yb) = corners[k], corners[(k + 1) % 4]
        side = [Vector((cx + xa + (xb - xa) * i / per, cy + ya + (yb - ya) * i / per, z - 0.1 + L * (1 - 2 * min(i / per, 1 - i / per)) ** 6)) for i in range(per + 1)]
        P.tube(side, 0.075, 0.075, M['red'], sides=5, n=2)
        if not rafters: continue
        dvec = Vector((xb - xa, yb - ya, 0)); Ls = dvec.length; tdir = dvec / Ls; inward = Vector((-tdir.y, tdir.x, 0))
        if inward.dot(Vector((-(xa + xb) / 2, -(ya + yb) / 2, 0))) < 0: inward = -inward
        rz = math.atan2(inward.y, inward.x); nr = int(Ls / 0.3)
        for i in range(1, nr):
            s = i / nr; d2 = min(s, 1 - s)
            if d2 * Ls < 0.6: continue
            q = Vector((cx + xa + (xb - xa) * s, cy + ya + (yb - ya) * s, z - 0.2 + L * (1 - 2 * d2) ** 6))
            P.box((0.42, 0.075, 0.075), q + inward * 0.24, M['jade'], rz=rz, ry=-0.3)

# ---------- 街上的杂物 ----------
def barrel(P, x, y, M, r=0.28, h=0.7, z=0.9):
    Pp, UV = [], []
    for i, (rr, zz) in enumerate(((0.86, 0), (1.0, 0.5), (0.86, 1))):
        Pp.append([Vector((x + math.cos(2 * math.pi * j / 12) * r * rr, y + math.sin(2 * math.pi * j / 12) * r * rr, z + h * zz)) for j in range(13)])
        UV.append([(j / 12, zz) for j in range(13)])
    P.grid(Pp, UV, M['wood'], smooth=True)
    P.cyl(r * 0.86, 0.03, (x, y, z + h - 0.03), M['wood'], sides=12)
    for zz, rr in ((0.12, 0.93), (0.88, 0.93), (0.4, 1.0), (0.6, 1.0)): P.cyl(r * rr + 0.012, 0.035, (x, y, z + h * zz), M['board'], sides=12)

def crate(P, x, y, M, s=0.5, z=0.9, rz=0.0):
    P.box((s, s * 0.8, s * 0.7), (x, y, z + s * 0.35), M['wood'], rz=rz)
    for dz in (0.1, 0.6): P.box((s + 0.02, s * 0.8 + 0.02, 0.05), (x, y, z + s * dz), M['board'], rz=rz)

def sack(P, x, y, M, z=0.9, rz=0.0):
    P.sphere(0.24, (x, y, z + 0.22), M['cloth2'], scale=(1.0, 0.8, 0.95), seg=10, rings=6, rz=rz)
    P.cyl(0.06, 0.12, (x, y, z + 0.47), M['cloth2'], sides=6, r2=0.1); P.cyl(0.065, 0.03, (x, y, z + 0.43), M['rope'], sides=6)

def bench(P, x, y, M, rz=0.0, L=1.6):
    c, s = math.cos(rz), math.sin(rz)
    P.box((L, 0.3, 0.06), (x, y, 0.9 + 0.45), M['wood'], rz=rz)
    for d in (-L / 2 + 0.15, L / 2 - 0.15):
        for e in (-0.09, 0.09): P.box((0.05, 0.05, 0.43), (x + c * d - s * e, y + s * d + c * e, 0.9 + 0.215), M['wood'], rz=rz)

def vat(P, x, y, M, r=0.45):
    Pp, UV = [], []
    for rr, zz in ((0.62, 0), (0.95, 0.25), (1.0, 0.55), (0.88, 0.9), (0.92, 1.0), (0.8, 0.98)):
        Pp.append([Vector((x + math.cos(2 * math.pi * j / 14) * r * rr, y + math.sin(2 * math.pi * j / 14) * r * rr, 0.9 + 0.8 * r * 1.5 * zz)) for j in range(15)])
        UV.append([(j / 14, zz) for j in range(15)])
    P.grid(Pp, UV, M['jar'], smooth=True)
    P.cyl(r * 0.88, 0.02, (x, y, 0.9 + 0.8 * r * 1.5 * 0.9), M['pad'], sides=14)   # 水面（深绿）

def potted(P, x, y, M, s=1.0):
    P.cyl(0.22 * s, 0.32 * s, (x, y, 0.9 + 0.16 * s), M['jar'], sides=10, r2=0.27 * s)
    for k in range(5):
        a = k * 1.256 + D.uniform(-0.3, 0.3); rr = D.uniform(0.05, 0.16) * s
        P.sphere(D.uniform(0.17, 0.24) * s, (x + math.cos(a) * rr, y + math.sin(a) * rr, 0.9 + (0.45 + D.uniform(0, 0.3)) * s), M['leaf'], scale=(1, 1, 0.85), seg=7, rings=5)

def cart(P, x, y, M, rz=0.0):
    c, s = math.cos(rz), math.sin(rz); R2 = lambda dx, dy: (x + c * dx - s * dy, y + s * dx + c * dy)
    P.box((1.5, 0.9, 0.06), (*R2(0, 0), 0.9 + 0.62), M['wood'], rz=rz)
    for dy in (-0.43, 0.43): P.box((1.5, 0.05, 0.18), (*R2(0, dy), 0.9 + 0.72), M['wood'], rz=rz)
    for dy in (-0.33, 0.33): P.box((1.4, 0.06, 0.06), (*R2(-1.3, dy), 0.9 + 0.52), M['wood'], rz=rz, ry=-0.25)
    for dy in (-0.52, 0.52):
        P.cyl(0.42, 0.06, (*R2(0.15, dy), 0.9 + 0.42), M['wood'], sides=14, rx=math.pi / 2, rz=rz)
        P.cyl(0.08, 0.1, (*R2(0.15, dy), 0.9 + 0.42), M['board'], sides=8, rx=math.pi / 2, rz=rz)
    for k in range(D.randint(1, 3)): sack(P, *R2(D.uniform(-0.5, 0.5), D.uniform(-0.2, 0.2)), M, z=0.9 + 0.65, rz=D.uniform(0, 3))

def street_props(P, x0, x1, y, M, n):
    """门口靠墙的一堆东西（y 是摆放的那条线）。"""
    for k in range(n):
        x = D.uniform(x0, x1); yy = y + D.uniform(-0.15, 0.15); q = D.random()
        if q < 0.25:
            barrel(P, x, yy, M)
            if D.random() < 0.4: barrel(P, x + 0.62, yy + D.uniform(-0.1, 0.1), M, r=0.25, h=0.6)
        elif q < 0.45:
            crate(P, x, yy, M, rz=D.uniform(-0.2, 0.2))
            if D.random() < 0.6: crate(P, x + D.uniform(-0.08, 0.08), yy, M, s=0.42, z=0.9 + 0.35, rz=D.uniform(-0.4, 0.4))
        elif q < 0.6:
            for j in range(D.randint(2, 4)): sack(P, x + j * 0.4, yy + D.uniform(-0.1, 0.1), M, rz=D.uniform(0, 3))
        elif q < 0.72: bench(P, x, yy, M, rz=D.uniform(-0.1, 0.1))
        elif q < 0.84: vat(P, x, yy, M)
        else: potted(P, x, yy, M, D.uniform(0.85, 1.15))

# ---------- 水边 ----------
def steps(P, x, edge, sign, M, w=3.2, n=6):
    """码头石阶：从岸边（edge，岸在 sign 那侧）一级级下到水里，两边矮墙；旁边两根系船木桩。"""
    run = 1.5; top, bot = 0.95, -0.25
    for i in range(n):
        y0 = edge - sign * run * i / n; y1 = edge - sign * run * (i + 1) / n; zt = top - (top - bot) * (i + 1) / n
        P.box((w, abs(y1 - y0) + 0.02, zt + 1.5), (x, (y0 + y1) / 2, (zt - 1.5) / 2), M['stone2'])
    for s in (-1, 1):
        P.box((0.35, run, 1.2), (x + s * (w / 2 + 0.17), edge - sign * run / 2, 0.95 - 0.6 + 0.12), M['stone'])
        P.cyl(0.11, 2.0, (x + s * (w / 2 + 0.9), edge - sign * 0.9, 0.1), M['wood'], sides=8)
        P.cyl(0.13, 0.05, (x + s * (w / 2 + 0.9), edge - sign * 0.9, 0.62), M['rope'], sides=8)

def sampan(P, x, y, M, rz=0.0, lamp=None):
    """小船：尖头方尾的木船身、两三道横梁、竹篷（几道篷骨），船尾挂盏小灯。"""
    c, s = math.cos(rz), math.sin(rz); T = lambda dx, dy, dz: Vector((x + c * dx - s * dy, y + s * dx + c * dy, dz))
    L = 5.6; rings = []
    for i in range(11):
        u = i / 10; dx = -L / 2 + L * u; hw = 0.68 * min(1.0, (1 - u) * 2.2) ** 0.7 * min(1.0, 0.55 + u * 3)
        top = 0.42 + 0.25 * max(0, u - 0.75) / 0.25
        rings.append([T(dx, -hw, top), T(dx, -hw * 0.8, 0.05), T(dx, 0, -0.08), T(dx, hw * 0.8, 0.05), T(dx, hw, top)])
    UV = [[(i / 10 * 3, j / 4) for j in range(5)] for i in range(11)]
    P.grid(rings, UV, M['wood'], smooth=True); P.grid([r[::-1] for r in rings], [u[::-1] for u in UV], M['wood'], smooth=True)   # 里外两面（木头材质是单面的）
    P.box((0.05, 1.3, 0.4), (T(-L / 2 + 0.02, 0, 0.24)), M['wood'], rz=rz)                         # 方尾
    for dx in (-1.6, 0.2, 1.4): P.box((0.12, 1.2, 0.05), T(dx, 0, 0.36), M['wood'], rz=rz)
    for k in range(5):                                                                             # 篷：半圆的竹篷骨，蒙一层篾席
        dx = -1.2 + k * 0.45
        P.tube([T(dx, -0.62, 0.38), T(dx, -0.45, 0.95), T(dx, 0, 1.15), T(dx, 0.45, 0.95), T(dx, 0.62, 0.38)], 0.025, 0.025, M['wood'], sides=4, n=2)
    arc = [(-0.62, 0.38), (-0.45, 0.95), (0, 1.15), (0.45, 0.95), (0.62, 0.38)]
    Pp = [[T(-1.25 + 1.9 * t, dy, dz) for dy, dz in arc] for t in (0, 0.5, 1)]
    UVa = [[(t * 2, j / 4) for j in range(5)] for t in (0, 0.5, 1)]
    P.grid(Pp, UVa, M['board'], smooth=True); P.grid([r[::-1] for r in Pp], [u[::-1] for u in UVa], M['board'], smooth=True)
    P.cyl(0.03, 1.1, T(-2.4, 0, 0.9), M['wood'], sides=5)
    if lamp is not None:
        q = T(-2.4, 0.12, 1.3); lantern(P, (q.x, q.y, q.z), 0.12, M, kind=D.randrange(2), cord=0.12, detail=0); lamp.append((q.x, q.y, q.z))

def bank_rail(P, x0, x1, y, M, gaps=(), step=2.4):
    """岸边石栏杆：望柱（顶上一个莲花头）、扶手、下面一道栏板。望柱在全岸统一的 2.4 m 格上（分段建也接得上）；gaps：留空的 x 段（码头、桥头）。"""
    gap = lambda x: any(g0 - 0.5 < x < g1 + 0.5 for g0, g1 in gaps)
    for k in range(math.ceil(x0 / step), math.ceil(x1 / step)):
        x = k * step
        if gap(x): continue
        P.box((0.18, 0.18, 0.7), (x, y, 0.95 + 0.35), M['stone2'])
        P.sphere(0.12, (x, y, 0.95 + 0.77), M['stone2'], scale=(1, 1, 1.2), seg=8, rings=5)
        if not gap(x + step):
            P.box((step - 0.18, 0.13, 0.09), (x + step / 2, y, 0.95 + 0.6), M['stone2'])
            P.box((step - 0.18, 0.08, 0.32), (x + step / 2, y, 0.95 + 0.22), M['stone2'])
