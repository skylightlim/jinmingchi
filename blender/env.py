# 金明池：赛道（x 0→100，龙头到 x=100 夺标），两条泳道 y=+5（赤龙，远）、y=-5（青龙，近）。
# 远岸 y=+25，近岸 y=-30；水心殿在 (190,0)，仙桥连远岸；更远是东京城墙和铁塔。赛道从 x=0 到终点标竿 x=146.2（网页 X1=138 是船身原点）。
# 静态物件按 40 m 的格子各并成一块 Tile*（网页按块视锥剔除），纯色材质并进一张调色板贴图；锦标 Banner0/1、莲花灯 Lotus 单独导出给网页驱动。
# 夜空、月亮、星星、水面也在这里建（sky.py）。
import bpy, bmesh, math, random, os
from mathutils import Vector, Matrix
from lib import *
import sky
from detail import *   # 灯笼、窗、店里、屋脊椽头、街上杂物、码头小船（blender/detail.py）

R = random.Random(7)
LANE = {0: 5.0, 1: -5.0}
HALL_X, POLE_X = 190.0, 146.2   # 水心殿 / 仙桥（赛道加长后从 130 挪过来）；终点标竿（网页 scene3d.js 的 POLE_X）
FAR, NEAR = 25.0, -30.0

def textures():
    gold, red, red2 = (0.78, 0.5, 0.14, 1), (0.45, 0.02, 0.02, 1), (0.6, 0.06, 0.03, 1)
    def brocade(u, v):
        if u < 0.07 or u > 0.93 or v < 0.03 or v > 0.97: return gold
        if u < 0.1 or u > 0.9: return red
        x, y = (u - 0.5) * 3, v * 7
        d = abs((x + y) % 1 - 0.5) + abs((x - y) % 1 - 0.5)
        if abs(d - 0.5) < 0.05: return gold
        if d < 0.16: return gold
        return red2 if d > 0.5 else red
    def lattice(u, v):
        gx, gy = (u * 6) % 1, (v * 5) % 1
        return (0.06, 0.025, 0.01, 1) if gx < 0.14 or gy < 0.14 else (1.0, 0.52, 0.2, 1)
    def stripes(u, v):
        return (0.62, 0.06, 0.04, 1) if int(u * 8) % 2 else (0.9, 0.78, 0.55, 1)
    return image_from_fn('brocade', 64, 128, brocade), image_from_fn('lattice', 64, 64, lattice), image_from_fn('stripes', 64, 16, stripes)

def willow_atlas_texture(size=(1024, 2048)):
    """柳叶贴图（带透明，缓存成 PNG；删了缓存会重画）。左半四列（各 128 px 宽）：一列一根单垂的柳丝，从上到下 3.5 m，
    两侧交错挂着往下斜的细长叶；右半上下两张（512×1024）：一簇七八根垂下来的柳丝（树冠上的叶簇片用）。
    透明处的颜色填成叶子的平均色：mip 一层层缩小时边上不发黑。"""
    import numpy as np
    out = os.path.join(CACHE, 'willow_atlas5.png')
    if os.path.exists(out): return out
    os.makedirs(CACHE, exist_ok=True)
    w, h = size; rng = np.random.default_rng(11)
    alpha = np.zeros((h, w), np.float32); rgb = np.zeros((h, w, 3), np.float32)
    def put(x0, y0, x1, y1, a, c):   # 局部一块：a 覆盖度、c 颜色（越后画的在上面）
        ix, iy = max(0, -x0), max(0, -y0)
        x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(w, x1), min(h, y1)
        if x0 >= x1 or y0 >= y1: return
        source = (slice(iy, iy+y1-y0), slice(ix, ix+x1-x0))
        a = a[source]
        sl = (slice(y0,y1),slice(x0,x1))
        rgb[sl] = rgb[sl] * (1 - a[..., None]) + c[source] * a[..., None]
        alpha[sl] = alpha[sl] * (1 - a) + a
    def leaf(bx, by, dx, dy, L, W, tone, xlim):
        """叶基 (bx,by)，朝 (dx,dy) 方向长 L、最宽半宽 W 的柳叶（行号 y 越小越往下）。"""
        n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; bend = rng.uniform(-0.25, 0.25) * L
        r = int(L + W + 3); X0, Y0 = int(bx) - r, int(by) - r
        X, Y = np.meshgrid(np.arange(X0, X0 + 2 * r) + 0.5, np.arange(Y0, Y0 + 2 * r) + 0.5)
        px, py = X - bx, Y - by; a = px * dx + py * dy; t = np.clip(a / L, 0, 1)
        b = (-px * dy + py * dx) - bend * t * t
        prof = W * np.sin(np.pi * np.clip(t, 0, 1) ** 0.8) ** 0.75 * (1 - 0.25 * t)
        cov = np.clip(prof - np.abs(b) + 0.5, 0, 1) * (a > 0) * (a < L)
        cov *= (X >= xlim[0]) * (X < xlim[1])
        mid = np.clip(1 - np.abs(b) / 0.8, 0, 1) * (t < 0.9)
        base = np.array([0.49, 0.625, 0.26]) * tone + np.array([0.06, 0.02, -0.03]) * rng.uniform(-1, 1)
        c = base[None, None, :] * (0.88 + 0.22 * t[..., None]) * (1 - 0.18 * (np.abs(b) / (prof + 0.5))[..., None])
        c = c + mid[..., None] * np.array([0.12, 0.12, 0.06])
        put(X0, Y0, X0 + 2 * r, Y0 + 2 * r, cov.astype(np.float32), c.astype(np.float32))
    def twig(xs, ys, th0, th1, xlim, leaf_L, leaf_W, step=(20, 30), angle=(0.35, 0.75), keep=1.0):
        """沿折线 (xs, ys)（从上往下）画一根细枝和两侧交错的叶。"""
        m = len(xs)
        for i in range(m - 1):   # 枝
            t = i / (m - 1); th = th0 + (th1 - th0) * t; r = int(th + 2)
            X0, Y0 = int(xs[i]) - r, int(ys[i]) - r
            X, Y = np.meshgrid(np.arange(X0, X0 + 2 * r + 1) + 0.5, np.arange(Y0, Y0 + 2 * r + 1) + 0.5)
            cov = np.clip(th / 2 - np.hypot(X - xs[i], Y - ys[i]) + 0.5, 0, 1) * (X >= xlim[0]) * (X < xlim[1])
            put(X0, Y0, X0 + 2 * r + 1, Y0 + 2 * r + 1, cov.astype(np.float32), np.broadcast_to(np.array([0.40, 0.37, 0.2], np.float32), cov.shape + (3,)))
        i, side = int(rng.uniform(4, 14)), 1 if rng.random() < 0.5 else -1
        while i < m - 3:
            t = i / m; prof = min(1.0, 0.45 + 2.2 * t) * (1 - 0.45 * max(0, t - 0.75) / 0.25)
            if rng.random() < keep:
                ang = side * rng.uniform(*angle); tx, ty = xs[i + 2] - xs[i], ys[i + 2] - ys[i]; n = math.hypot(tx, ty) or 1.0; tx, ty = tx / n, ty / n
                dx, dy = tx * math.cos(ang) - ty * math.sin(ang), tx * math.sin(ang) + ty * math.cos(ang)
                leaf(xs[i], ys[i], dx, dy, leaf_L * prof * rng.uniform(0.85, 1.15), leaf_W * (0.8 + 0.2 * prof) * rng.uniform(0.85, 1.15), rng.uniform(0.77, 1.19), xlim)
            side = -side if rng.random() < 0.75 else side; i += int(rng.uniform(*step))
    for c in range(4):   # 左半：四列单根柳丝，枝从顶上（行 h-1）垂到底
        cx = c * 128 + 64; ph = rng.uniform(0, 6.28); f = rng.uniform(0.8, 1.6)
        ys = np.arange(h - 1, 6, -1.0); xs = cx + rng.uniform(4, 9) * np.sin((h - ys) / h * 6.28 * f + ph)
        twig(xs, ys, 3.0, 1.2, (c * 128 + 2, c * 128 + 126), leaf_L=rng.uniform(55, 78), leaf_W=rng.uniform(3.6, 5.2), step=(8, 20) if c % 2 else (9, 23), angle=(0.1, 0.61), keep=.93)
    for k, (y0, y1) in enumerate(((h // 2, h), (0, h // 2))):   # 右半：两张叶簇
        # 叶簇由同一个枝节分杈，梢头高低、弯向各异。上下两格之间留空，避免缩小时串色。
        for j in range(8):
            offset = (j + rng.uniform(.1,.9) - 4) * 52
            length = int((y1 - y0 - 90) * rng.uniform(.65,1.) * (1 - .16*abs(offset)/210))
            t = np.arange(length) / length
            ys = y1 - 8 - t*length
            xs = 768 + offset*(1 - np.exp(-5*t)) + t*rng.uniform(-19,19)
            xs += 9*np.sin(rng.uniform(5,12)*t)*t + 4*np.sin(t*22)
            twig(xs, ys, 2.8, 1., (518, 1018), leaf_L=rng.uniform(49,65), leaf_W=rng.uniform(3.3,4.9),
                 step=(8,18), angle=(.13,.69), keep=.93)
    m = alpha > 0.5; avg = rgb[m].mean(0) if m.any() else np.array([0.35, 0.5, 0.2])
    rgb = np.where(alpha[..., None] > 0.01, rgb / np.maximum(alpha[..., None], 1e-3), avg)   # 叠在黑底上的颜色除回覆盖度
    rgb = np.clip(rgb, 0, 1)
    im = bpy.data.images.new('tmp_willow', w, h, alpha=True)
    im.pixels.foreach_set(np.concatenate([rgb, alpha[..., None]], -1).astype(np.float32).ravel())
    im.filepath_raw = out; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    return out

def leaf_mat():
    m = bpy.data.materials.get('WillowLeaf')
    if m: return m
    m = mat('WillowLeaf', '#ffffff', 0.7, ds=True); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(willow_atlas_texture(), check_existing=True)
    va = nt.nodes.new('ShaderNodeVertexColor'); va.layer_name = 'Willow'   # 顶点色要接进材质，导出器才会导出 COLOR_0（网页拿它做遮蔽、风摆，见 src/willow.js）
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
    sock = lambda L, n: next(x for x in L if x.name == n and x.type == 'RGBA')
    next(x for x in mx.inputs if x.name == 'Factor' and x.type == 'VALUE').default_value = 1.0
    nt.links.new(t.outputs['Color'], sock(mx.inputs, 'A')); nt.links.new(va.outputs['Color'], sock(mx.inputs, 'B'))
    nt.links.new(sock(mx.outputs, 'Result'), b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    return m

def mats():
    bro, lat, stp = textures()
    return dict(
        stone=tex_mat('Stone', 'japanese_stone_wall', tile=3.0, tint='#c9c0b2', rough=0.85, fac=True), stone2=tex_mat('StoneDark', 'cobblestone_large_01', tile=2.6, tint='#a29b90', rough=0.85),
        ground=tex_mat('Ground', 'grass_ground', tile=4.0, tint='#8c9a80', gain=0.8, rough=0.95),
        plaster=tex_mat('Plaster', 'clay_plaster', tile=2.5, tint='#f2e8d8', rough=0.9, nstr=0.8), roof=tex_mat('RoofTile', 'grey_roof_tiles', tile=2.2, tint='#9aa3a4', rough=0.6, roof=True, nstr=1.2, fac=True),
        red=tex_mat('Lacquer', 'fine_grained_wood', tile=1.2, tint='#d0402e', gain=1.05, rough=0.38, nstr=0.35),
        gold=mat('Gold', '#e2b45a', 0.32, 0.85), wood=tex_mat('Wood', 'dark_wooden_planks', tile=1.5, rough=0.75), leaf=mat('Willow', '#2e4a26', 0.85), curtain=leaf_mat(),
        bark=tex_mat('Bark', 'bark_willow', tile=1.4, tint='#a89a8a', rough=0.95), canopy=mat('Canopy', '#ffffff', 0.8, image=stp, ds=True),
        lantern=mat('Lantern', '#ff5a2a', 0.5, emit='#ff6a30', strength=3.2),
        lamp2=mat('LanternGold', '#ffb347', 0.5, emit='#ffa040', strength=2.6),
        window=mat('Window', '#ffffff', 0.6, emit_image=lat, strength=1.5, ds=True), pagoda=tex_mat('PagodaTile', 'grey_roof_tiles', tile=1.6, tint='#b08860', rough=0.45, roof=True, fac=True),
        city=tex_mat('CityWall', 'japanese_stone_wall', tile=6.0, tint='#9c968e', gain=0.85, rough=0.95, fac=True), silk=mat('Brocade', '#ffffff', 0.6, image=bro, ds=True), silver=mat('Silver', '#dfe3e8', 0.2, 1.0),
        petal=mat('LotusPetal', '#f4a9bc', 0.6, emit='#ff7f9f', strength=0.8), pad=mat('LotusPad', '#2f5a32', 0.7),
        candle=mat('Candle', '#ffd27a', 0.5, emit='#ffc860', strength=6), rope=mat('Rope', '#b02a1a', 0.8),
        jade=mat('GreenGlaze', '#2f6a5a', 0.4), banner=mat('ShoreFlag', '#c8321f', 0.7, ds=True),
        doorglow=mat('DoorGlow', '#ffb870', 0.8, emit='#ff9a4a', strength=1.1, ds=True), board=mat('SignBoard', '#2a1610', 0.45),
        signgold=mat('SignGold', '#f2c46a', 0.35, 0.6, emit='#ffb040', strength=0.7), cloth2=mat('Awning', '#d9c9a3', 0.85, ds=True),
        silk_g=mat('SilkGreen', '#2f7a5c', 0.6, ds=True), silk_y=mat('SilkYellow', '#e0a830', 0.55, ds=True), jar=mat('Jar', '#5a3a22', 0.45),
        stone_wet=tex_mat('StoneWet', 'japanese_stone_wall', tile=3.0, tint='#615b52', gain=0.7, rough=0.3, fac=True),   # 水线上下一圈湿石头
        fruit_r=mat('FruitRed', '#c0402a', 0.5), fruit_y=mat('FruitYellow', '#dca23a', 0.5), fruit_g=mat('FruitGreen', '#6b8a3a', 0.55), bun=mat('Bun', '#eedfc0', 0.85),
        cur_b=mat('CurtainBlue', '#2c3c6a', 0.85, ds=True), cur_w=mat('CurtainWhite', '#e6dac0', 0.85, ds=True), cur_r=mat('CurtainRed', '#9a2a1c', 0.85, ds=True),
        bronze=mat('Bronze', '#6a5a3a', 0.4, 0.8),
    )

# ---------- 建筑部件 ----------
def roof_shell(cx, cy, a0, b0, a1, b1, z0, z1, mats, lift=0.6, K=8, per=12, curve=1.7, cap=False):
    rings = []
    for k in range(K + 1):
        t = k / K; A = a0 + (a1 - a0) * t; B = b0 + (b1 - b0) * t; z = z0 + (z1 - z0) * t ** curve; L = lift * (1 - t) ** 2
        rings.append([Vector((cx + p.x, cy + p.y, p.z)) for p in rect_ring(A, B, z, per, lambda d, L=L: L * (1 - 2 * d) ** 6)])
    bm = bmesh.new(); bm_loft(bm, rings, closed=True, cap1=cap)
    fix_up(bm)
    ob = mesh_obj('Roof', bm, mats, sharp=40); solidify(ob, 0.16)
    return ob

def hip_roof(cx, cy, z0, a, b, h, M, ov=1.0, lift=0.6, out=None, trim=1):
    """庑殿顶。trim：1 加戗脊、走兽、连檐、椽头（近处的店、殿），0 只加戗脊和连檐（后街住家、城楼）。"""
    ra = max(0.3, a - b)
    out.append(roof_shell(cx, cy, a + ov, b + ov, ra, 0.1, z0, z0 + h, M['roof'], lift, cap=True))
    out.append(box('Ridge', (2 * ra + 0.5, 0.3, 0.32), (cx, cy, z0 + h + 0.1), M['roof']))
    for s in (1, -1):  # 鸱吻
        e = Vector((cx + s * (ra + 0.25), cy, z0 + h + 0.15))
        out.append(tube('Chiwen', [e, e + Vector((s * 0.15, 0, 0.35)), e + Vector((-s * 0.1, 0, 0.6))], 0.16, 0.05, M['jade'], sides=6, n=3))
    P = Parts()
    roof_trim(P, cx, cy, a + ov, b + ov, ra, 0.1, z0, z0 + h, M, lift, rafters=trim > 0, beasts=trim > 0)
    # 翼角挂灯
    for sx in (1, -1):
        for sy in (1, -1):
            p = Vector((cx + sx * (a + ov * 0.85), cy + sy * (b + ov * 0.85), z0 - 0.15))
            lantern(P, p + Vector((0, 0, -0.5)), 0.22, M, kind=0, cord=0.3, detail=trim > 0)
    P.emit('RoofTrim', out)

def hall(cx, cy, z, a, b, H, M, out, nx=4, ny=3, glow=True):
    """柱网 + 发光格扇 + 额枋。"""
    xs = [cx - a + 2 * a * i / (nx - 1) for i in range(nx)]; ys = [cy - b + 2 * b * j / (ny - 1) for j in range(ny)]
    for x in xs:
        for y in ys:
            if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1]):
                out.append(cyl('Column', 0.2, H, (x, y, z + H / 2), M['red'], sides=10))
    out.append(box('Beam', (2 * a + 0.5, 2 * b + 0.5, 0.45), (cx, cy, z + H - 0.1), M['red']))
    out.append(box('Bracket', (2 * a + 0.9, 2 * b + 0.9, 0.35), (cx, cy, z + H + 0.25), M['jade']))
    out.append(box('Floor', (2 * a + 0.6, 2 * b + 0.6, 0.2), (cx, cy, z + 0.1), M['stone2']))
    P, G = Parts(), Parts(glow=True)
    for x in xs:
        for y in ys:
            if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1]):
                P.cyl(0.32, 0.18, (x, y, z + 0.29), M['stone2'], sides=10, r2=0.26)                 # 柱础
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):                                       # 雀替：柱头两侧托住额枋
                    if abs(x + d[0] * 0.5 - cx) <= a and abs(y + d[1] * 0.5 - cy) <= b and (abs(x + d[0] * 0.5 - cx) > a - 0.6 or abs(y + d[1] * 0.5 - cy) > b - 0.6):
                        P.box((0.5 if d[0] else 0.12, 0.12 if d[0] else 0.5, 0.16), (x + d[0] * 0.38, y + d[1] * 0.38, z + H - 0.42), M['jade'])
    if glow:
        ai, bi = a - 0.05, b - 0.05
        for side in ((0, -1), (0, 1)):
            for i in range(nx - 1): win_row(P, G, (xs[i] + 0.22, cy + side[1] * bi), (xs[i + 1] - 0.22, cy + side[1] * bi), side, z + 0.4, H - 0.9, 0, M['red'])
        for side in ((1, 0), (-1, 0)):
            for j in range(ny - 1): win_row(P, G, (cx + side[0] * ai, ys[j] + 0.22), (cx + side[0] * ai, ys[j + 1] - 0.22), side, z + 0.4, H - 0.9, 0, M['red'])
        P.emit('HallDetail', out); G.emit('Win', WIN)
    else:
        P.emit('HallDetail', out)
        out.append(box('Walls', (2 * a, 2 * b, H), (cx, cy, z + H / 2), M['plaster']))

def balustrade(cx, cy, a, b, z, M, out, h=0.9, step=1.6, gap=None):
    for (x0, y0), (x1, y1) in (((cx - a, cy - b), (cx + a, cy - b)), ((cx + a, cy - b), (cx + a, cy + b)), ((cx + a, cy + b), (cx - a, cy + b)), ((cx - a, cy + b), (cx - a, cy - b))):
        L = math.hypot(x1 - x0, y1 - y0); n = max(1, round(L / step))
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            if gap and gap(x, y): continue
            out.append(box('Baluster', (0.14, 0.14, h), (x, y, z + h / 2), M['red']))
        mid = ((x0 + x1) / 2, (y0 + y1) / 2); ang = math.atan2(y1 - y0, x1 - x0)
        if gap and gap(*mid):
            continue
        out.append(box('Rail', (L, 0.1, 0.1), (mid[0], mid[1], z + h), M['red'], rot=(0, 0, ang)))
        out.append(box('Rail2', (L, 0.06, 0.06), (mid[0], mid[1], z + h * 0.45), M['red'], rot=(0, 0, ang)))

WIN = []      # 窗扇网格（detail.win_row 的 G）：按格子另并成 TileG*（带 Glow 顶点色）
WILLOW = []   # 柳叶网格单独收着：按格子另并成 TileW*（带顶点色、自定义法线，不和别的网格并在一起）

def _willow_whips(bm, col, uvl, C, Rc, rng, s, twigs, hem, n_whip, n_card):
    """柳丝和树冠叶簇（都是带透明贴图的面片，贴图 willow_atlas_texture：左半四列单根柳丝，右半两张叶簇）。
    顶点色（网页 src/willow.js 用）：R 遮蔽（树冠里面暗）、G 离挂点的距离 / 3.5 m（风吹摆动的权重）、B 在这根柳丝上走了几成（梢头渐隐）。
    法线：从树冠中心（椭球）往外，正反两面都用它：整棵树像一团有体积的叶子受光，不是一片片纸。"""
    lens = [sum((q[i + 1] - q[i]).length for i in range(len(q) - 1)) for q in twigs]; tot = sum(lens)
    def at_twig():
        r = rng.uniform(0, tot)
        for q, L in zip(twigs, lens):
            if r <= L: break
            r -= L
        t = 1 - rng.random() ** 1.25   # 偏向枝梢
        f = t * (len(q) - 1); i = min(int(f), len(q) - 2)
        return q[i].lerp(q[i + 1], f - i)
    normals = []
    def vert(p, ao, sway, tip):
        v = bm.verts.new(p); v[col] = (ao, sway, tip, 1.0)
        d = p - C; normals.append(Vector((d.x / Rc.x, d.y / Rc.y, d.z / Rc.z)).normalized()); return v
    up = Vector((0, 0, 1))
    tips = [max(q, key=lambda p: p.z) for q in twigs]
    for k in range(n_whip):
        crown = k < len(tips)*2
        p0 = tips[k % len(tips)] if crown else at_twig()
        od = Vector((p0.x - C.x, p0.y - C.y, 0)); rho = od.length
        od = od.normalized() if rho > 1e-3 else Vector((1, 0, 0)); sd = Vector((-od.y, od.x, 0))
        fr = min(1.0, rho / Rc.x)
        # 外侧细枝垂成长帘，留出树干旁的空间。按实际落差控制梢头高度。
        L = min(rng.uniform(1.75, 3.65) * s * (.56 + .55*fr), p0.z - hem - rng.uniform(0, .68) * s)   # 每根各在不同高度停住：下摆参差，不是剪齐的一条线
        if L < 0.45: continue
        A = rng.uniform(.26, .69) * s; lam = rng.uniform(.13, .27); ph = rng.uniform(0, 6.28); cur = rng.uniform(0.035, 0.115)
        rise = rng.uniform(0.12, 0.38) * s * (0.6 + 0.4 * min(1.0, max(0.0, (p0.z - C.z) / Rc.z + 0.5)))   # 柳丝离枝先往上、往外拱一下再垂下来（越高处的拱得越高，把主枝盖住）
        if crown:
            rise = rng.uniform(1.1,1.57)*s*(1.36-.82*fr)
            lam = .16
            A = rng.uniform(.59,1.06)*s
            if k%2: od,sd = -od,-sd
            # 内冠细梢有各自的朝向，向外拱出后才顺重力垂下。
            angle = rng.uniform(-1.5,1.5)
            od = od*math.cos(angle) + sd*math.sin(angle)
            sd = Vector((-od.y, od.x, 0))
        phi0 = rng.uniform(-1.45, 1.45); tw = rng.uniform(-1.05, 1.05); W = rng.uniform(.18, .235) * s; c = rng.randrange(4)
        u0, u1 = c * 0.125 + 0.004, c * 0.125 + 0.121
        ao0 = (.58 + .42 * fr ** .8) * rng.uniform(.86,1.)
        # 长枝整段缩放 UV，避免末几节都取到贴图底部同一行，拉出直线。
        uv_length = max(3.5, (L + .48*A + rise) / .996)
        rows = []
        n = 8
        for i in range(n + 1):
            t = (i/n)**(1.93 if crown else 1.32)
            d = L*t
            e = 1 - math.exp(-d / lam)
            arch = rise*e*(1-t)**(1.48 if crown else 1.)
            q = p0 + od*(A*e) + sd*(cur*math.sin(2.2*d+ph)*e) + up*(arch-d*t**.22)
            phi = phi0 + tw*d
            w = (sd*math.cos(phi) + od*math.sin(phi)) * (.5*W*(1-.37*t**3))
            ao = ao0 * (1 - .24*(1-fr)*t)
            wind = min(1, d/3.5)
            rows.append((vert(q-w,ao,wind,t),vert(q+w,ao,wind,t),1-(d + .48*A*e + rise*e)/uv_length))
        for i in range(n):
            f = bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
            for lp, uv in zip(f.loops, ((u0, rows[i][2]), (u1, rows[i][2]), (u1, rows[i + 1][2]), (u0, rows[i + 1][2]))): lp[uvl].uv = uv
    # 每个枝梢先托起一蓬短枝，从实木连接点向上、向外拱起再垂落。
    # 按弧长分 UV，扭转叶簇时保持两侧宽度；根部固定在枝上。
    for k in range(n_card):
        p0 = tips[k % len(tips)] if k < 2*len(tips) else at_twig()
        rho = math.hypot(p0.x-C.x, p0.y-C.y)
        fr = min(1.,rho/Rc.x)
        az = math.atan2(p0.y-C.y,p0.x-C.x) + rng.uniform(-1.65,1.65)
        if k < len(tips) and k % 2: az += math.pi
        fd = Vector((math.cos(az), math.sin(az), 0))
        sd = Vector((-fd.y,fd.x,0))
        W = rng.uniform(.76,1.13)*s
        reach = rng.uniform(.38,.86)*s
        rise = rng.uniform(.22,.76)*s*(1.41-.88*fr)
        H = min(rng.uniform(.95,1.96)*s, p0.z-hem-.08*s)
        if H < .2: continue
        phi = rng.uniform(-.85,.85)
        roll = rng.uniform(-.52,.52)
        v1 = rng.choice((.5,1.))
        ao = (.75+.25*fr)*rng.uniform(.88,1.)
        n = 8
        rows = []
        for i in range(n+1):
            t = i/n
            a = t*math.pi*.5
            q = p0 + fd*reach*math.sin(a) + up*(rise*math.sin(math.pi*t)*(1-t)**.5*1.4 - H*t**2.8)
            w = (sd*math.cos(phi*t)+fd*math.sin(phi*t)+up*roll*(1-t)) * (.5*W*(.42+.58*math.sin(math.pi*t)**.75))
            length = rows[-1][2]+(q-rows[-1][0]).length if rows else 0.
            rows.append((q,w,length))
        verts = []
        for q,w,length in rows:
            t = length/rows[-1][2]
            tone = ao*(1-.21*t*t)
            verts.append((vert(q-w,tone,min(1.,length/3.5),0.),vert(q+w,tone,min(1.,length/3.5),0.),v1-.5*t))
        for a,b in zip(verts,verts[1:]):
            f = bm.faces.new((a[0],a[1],b[1],b[0]))
            for lp,uv in zip(f.loops,((.504,a[2]),(.996,a[2]),(.996,b[2]),(.504,b[2]))): lp[uvl].uv = uv
    return normals

def willow(x, y, s, M, out):
    """垂柳：树干根部隆起几条根，沿干分成 5～7 根主枝，主枝拱上去再弯下来，分出细枝；
    细枝上挂几百根单根柳丝（一根一条扭着的窄带子，带透明贴图），远岸的柳丝最低离地 2.25 m（树下站人），树冠上半加些叶簇片。
    随机数用自己的一串（种子从 R 抽一次），R 照旧抽满 497 次：后面房子、店铺的随机位置和原来一样。树干根部 (x, y) 和半径照旧（网页 market.js 的 TRUNKS 是照这个写死的）"""
    start_index = len(out)
    rng = random.Random(R.random())
    for _ in range(496): R.random()
    far = y > 0; hem = 0.9 + (2.25 if far else 0.7)
    lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3) + (-0.22 if far else 0.22), 0)) * s   # 往水那边歪一点
    up = Vector((0,0,1))
    base = Vector((x,y,.9))
    phase = rng.uniform(0,math.tau)
    drift = Vector((math.cos(phase),math.sin(phase),0))
    fork = base + lean + up*rng.uniform(2.12,2.65)*s
    # 连续起伏的根颈和扭干。各条纵棱从地面向上旋入分叉。
    trunk = [base-up*.36, base-drift*.04, base.lerp(fork,.37)+drift*.16,
             base.lerp(fork,.76)-drift*.105, fork]
    path = catmull(trunk,5)
    rings = []
    for i,(c,r) in enumerate(zip(path,lerp_list([.42,.335,.255,.212,.182],len(path)))):
        t = i/(len(path)-1)
        ring = []
        for j in range(24):
            a = math.tau*j/24
            flute = .085*math.cos(5*a-4*t+phase) + .05*math.sin(8*a-3*t)
            ring.append(c + Vector((math.cos(a),math.sin(a),0))*r*s*(1+flute))
        rings.append(ring)
    bm = bmesh.new()
    bm_loft(bm,rings,cap0=True,cap1=True,uv_scale=(2.1,1.35))
    out.append(mesh_obj('Trunk',bm,M['bark'],sharp=0))
    TRUNK_PTS.append((x,y,.34*s))
    for k in range(5):
        a = (math.tau*k - phase)/5
        d = Vector((math.cos(a),math.sin(a),0))
        side = Vector((-d.y,d.x,0))
        out.append(tube('Root',[base+d*.64*s-up*.09,base+d*.35*s+up*.07,
                        trunk[2]+d*.19*s+side*.10*s,trunk[3]+side*.095*s],
                        .055*s,.034*s,M['bark'],sides=8,n=4,rmid=.103*s))
    twigs = []
    nl = rng.randint(5,7)
    for k in range(nl):
        a = phase + k*math.tau/nl + rng.uniform(-.27,.27)
        d = Vector((math.cos(a),math.sin(a),0))
        side = Vector((-d.y,d.x,0))
        # 几支从主干半腰起，沿干向上分开。内冠高、外冠下弯。
        start = (trunk[2] if k == 0 else trunk[3] if k%2 else fork)
        L = rng.uniform(1.55,2.45)*s
        crest = fork + d*(L*.65) + up*rng.uniform(1.55,2.22)*s
        pts = [start, start.lerp(crest,.44) - d*.22 + side*.13,
               crest-d*.39+side*.13, crest+d*.27-up*.08,
               fork + d*L + up*rng.uniform(.81,1.43)*s]
        out.append(tube('Limb',pts,.138*s,.026*s,M['bark'],sides=9,n=4,rmid=.084*s))
        path = catmull(pts,4)
        twigs.append(path[6:])
        for j in range(6):
            q0 = path[6+j*2]
            a2 = a + (-1 if j%2 else 1)*rng.uniform(.36,1.58)
            d2 = Vector((math.cos(a2),math.sin(a2),0))
            l2 = rng.uniform(.64,1.29)*s
            q = [q0, q0 + d2*l2*.48 + up*rng.uniform(.2,.53)*s,
                 q0 + d2*l2 + up*rng.uniform(-.4,.15)*s]
            out.append(tube('Twig',q,.038*s,.007*s,M['bark'],sides=5,n=3))
            twigs.append(catmull(q,3))
    # 先按树合并木质部分，避免建城时同时维护数千根小枝。
    out[start_index:] = [join(out[start_index:], 'WillowWood')]
    C = fork + up*.98*s
    Rc = Vector((2.72*s,2.72*s,1.87*s))
    bm = bmesh.new(); uvl = bm.loops.layers.uv.verify(); col = bm.verts.layers.float_color.new('Willow')
    nrm = _willow_whips(bm, col, uvl, C, Rc, rng, s, twigs, hem, n_whip=int(448 * s), n_card=int(138 * s))
    ob = mesh_obj('Curtain', bm, M['curtain'], smooth=True, sharp=0)
    ob.data.normals_split_custom_set_from_vertices(nrm)
    WILLOW.append(ob)

def stall(x, y, M, out, w=4.0, d=2.6):
    """节日彩棚：四柱、条纹布顶、柜台、前檐两盏灯。"""
    for sx in (1, -1):
        for sy in (1, -1):
            out.append(cyl('StallPost', 0.06, 2.6, (x + sx * w / 2, y + sy * d / 2, 0.9 + 1.3), M['wood'], sides=6))
    bm = bmesh.new(); z0, z1 = 0.9 + 2.5, 0.9 + 3.2
    rings = [[Vector((x - w / 2 - 0.2, y - d / 2 - 0.3, z0)), Vector((x - w / 2 - 0.2, y, z1)), Vector((x - w / 2 - 0.2, y + d / 2 + 0.3, z0))],
             [Vector((x + w / 2 + 0.2, y - d / 2 - 0.3, z0)), Vector((x + w / 2 + 0.2, y, z1)), Vector((x + w / 2 + 0.2, y + d / 2 + 0.3, z0))]]
    bm_loft(bm, rings, closed=False, uv_scale=(3, 1)); out.append(mesh_obj('Canopy', bm, M['canopy'], smooth=False))
    out.append(box('Counter', (w - 0.4, 0.6, 0.9), (x, y - d / 2 + 0.4, 0.9 + 0.45), M['wood']))
    P = Parts(); yc = y - d / 2 + 0.4
    for sx in (1, -1):
        p = Vector((x + sx * (w / 2 - 0.1), y - d / 2 - 0.15, z0 - 0.45))
        lantern(P, p, 0.2, M, kind=D.randrange(2), shape=D.choice(('round', 'long')), cord=0.22); LAMPS['LampMid'].append(tuple(p))
    P.box((w - 0.3, 0.66, 0.04), (x, yc, 0.9 + 0.92), M['red'])                                          # 柜台面
    gx = x - w / 2 + 0.5
    while gx < x + w / 2 - 0.5:                                                                          # 柜台上的货
        q = D.random()
        if q < 0.25:   # 一摞蒸笼，顶上几个包子
            for k in range(D.randint(2, 4)): P.cyl(0.21, 0.1, (gx, yc, 0.9 + 0.99 + k * 0.105), M['cloth2'], sides=12)
            gx += 0.5
        elif q < 0.5:  # 一堆果子
            col = D.choice((M['fruit_r'], M['fruit_y'], M['fruit_g']))
            for k in range(D.randint(5, 9)):
                a = D.uniform(0, 6.28); rr = D.uniform(0, 0.16) * (1 if k < 6 else 0.4)
                P.sphere(0.055, (gx + math.cos(a) * rr, yc + math.sin(a) * rr * 0.8, 0.9 + 1.0 + (0.08 if k >= 6 else 0)), col, seg=6, rings=4)
            P.cyl(0.24, 0.05, (gx, yc, 0.9 + 0.965), M['cloth2'], sides=10, r2=0.2)
            gx += 0.55
        elif q < 0.7:  # 罐
            for k in range(D.randint(1, 3)): P.sphere(0.1, (gx + k * 0.22, yc + D.uniform(-0.1, 0.1), 0.9 + 1.05), D.choice((M['jar'], M['jade'], M['bun'])), scale=(1, 1, 1.25), seg=8, rings=5)
            gx += 0.6
        elif q < 0.85: # 一摞碗
            for k in range(D.randint(3, 6)): P.cyl(0.09, 0.04, (gx, yc, 0.9 + 0.96 + k * 0.035), M['bun'], sides=10, r2=0.12)
            gx += 0.35
        else:          # 几匹布
            for k in range(D.randint(2, 3)): P.cyl(0.08, 0.45, (gx, yc - 0.12 + k * 0.17, 0.9 + 1.02), D.choice((M['silk'], M['silk_g'], M['silk_y'], M['cur_b'])), sides=8, ry=math.pi / 2)
            gx += 0.55
    P.box((w - 0.8, 0.5, 0.75), (x, y + d / 2 - 0.45, 0.9 + 0.375), M['wood'])                          # 后面的货架桌
    for k in range(D.randint(2, 4)): crate(P, x + D.uniform(-w / 2 + 0.7, w / 2 - 0.7), y + d / 2 - 0.45, M, s=0.4, z=0.9 + 0.75, rz=D.uniform(-0.3, 0.3))
    for sy, yy in ((-1, y - d / 2 - 0.3), (1, y + d / 2 + 0.3)):                                          # 棚檐一圈垂下的帷幔
        P.quad([(x - w / 2 - 0.2, yy, z0 - 0.28), (x + w / 2 + 0.2, yy, z0 - 0.28), (x + w / 2 + 0.2, yy, z0 + 0.02), (x - w / 2 - 0.2, yy, z0 + 0.02)],
               [(0, 0), (3, 0), (3, 0.25), (0, 0.25)], M['canopy'])
        P.quad([(x + w / 2 + 0.2, yy, z0 - 0.28), (x - w / 2 - 0.2, yy, z0 - 0.28), (x - w / 2 - 0.2, yy, z0 + 0.02), (x + w / 2 + 0.2, yy, z0 + 0.02)],
               [(3, 0), (0, 0), (0, 0.25), (3, 0.25)], M['canopy'])
    for k in range(D.randint(2, 4)):                                                                     # 檐下挂着的葫芦、干货
        hx = x + D.uniform(-w / 2 + 0.6, w / 2 - 0.6); L = D.uniform(0.35, 0.7)
        P.cyl(0.008, L, (hx, y - d / 2 - 0.05, z0 - 0.3 - L / 2), M['rope'], sides=4)
        for j in range(D.randint(1, 3)):
            zz = z0 - 0.3 - L - j * 0.2; col = D.choice((M['fruit_y'], M['jar'], M['bun']))
            P.sphere(0.07, (hx, y - d / 2 - 0.05, zz), col, seg=6, rings=4); P.sphere(0.045, (hx, y - d / 2 - 0.05, zz + 0.09), col, seg=6, rings=4)
    P.emit('StallDetail', out)

def lamp_post(x, y, dy, M, out, h=3.4, mat_key='lantern', shape='round'):
    P = Parts()
    P.cyl(0.21, 0.28, (x, y, 0.9 + 0.14), M['stone2'], sides=8, r2=0.15, smooth=False)               # 石座
    P.cyl(0.075, h, (x, y, 0.9 + h / 2), M['wood'], sides=8)
    P.box((0.08, 1.0, 0.09), (x, y + dy * 0.4, 0.9 + h - 0.1), M['wood'])
    P.tube([(x, y, 0.9 + h - 0.8), (x, y + dy * 0.5, 0.9 + h - 0.15)], 0.022, 0.022, M['wood'], sides=5, n=1)   # 斜撑
    P.sphere(0.08, (x, y, 0.9 + h + 0.05), M['gold'], scale=(1, 1, 1.3))                               # 柱头
    P.box((0.1, 0.1, 0.06), (x, y + dy * 0.9, 0.9 + h - 0.1), M['gold'])                               # 挑头
    r = 0.27 if shape == 'round' else 0.24; p = Vector((x, y + dy * 0.8, 0.9 + h - 0.62))
    top = 1.5 * r if shape == 'hex' else 1.02 * r
    lantern(P, p, r, M, kind=0 if mat_key == 'lantern' else 1, shape=shape, cord=max(0.02, (0.9 + h - 0.145) - (p.z + top)))
    LAMPS['LampBig'].append(tuple(p))
    P.emit('LampPost', out)

def house(x, y, a, b, h, M, out, face=-1):
    out.append(box('HouseWall', (2 * a, 2 * b, h), (x, y, 0.9 + h / 2), M['plaster']))
    out.append(box('HousePlinth', (2 * a + 0.3, 2 * b + 0.3, 0.4), (x, y, 1.1), M['stone2']))
    wy = y + face * (b + 0.02); n = max(1, int(a // 1.6)); P, G = Parts(), Parts(glow=True)
    for i in range(n):
        wx = x - a + 0.9 + i * (2 * a - 1.8) / (n - 1) if n > 1 else x
        if abs(wx - x) < 1.0: continue                                                                   # 门在当中
        win_row(P, G, (wx - 0.45, wy), (wx + 0.45, wy), (0, face), 0.9 + h * 0.35, h * 0.4, 1, M['wood'], lw=0.45, sill=True)
    for sx in (1, -1):   # 柱、额枋（木构）
        out.append(box('HousePost', (0.24, 0.24, h), (x + sx * (a - 0.05), wy - face * 0.06, 0.9 + h / 2), M['red']))
        P.box((0.22, 0.22, h), (x + sx * (a - 0.05), y - face * (b - 0.06), 0.9 + h / 2), M['red'])                  # 背后两根角柱
        P.box((0.18, 2 * b, 0.26), (x + sx * (a - 0.02), y, 0.9 + h - 0.2), M['red'])                              # 两山的额枋
    out.append(box('HouseBeam', (2 * a + 0.2, 0.22, 0.3), (x, wy - face * 0.06, 0.9 + h - 0.2), M['red']))
    P.box((2 * a + 0.2, 0.2, 0.26), (x, y - face * (b - 0.04), 0.9 + h - 0.2), M['red'])
    P.box((2 * a, 0.08, 0.12), (x, wy + face * 0.03, 0.9 + h * 0.35 - 0.16), M['wood'])                            # 腰串
    zd = 1.3   # 门：门框、门楣上两个门簪、两扇门（门钉、门环）、门槛，门前两级石阶
    for sx in (1, -1):
        P.box((0.12, 0.14, 2.25), (x + sx * 0.66, wy + face * 0.04, zd + 1.125), M['red'])
        P.cyl(0.06, 0.12, (x + sx * 0.3, wy + face * 0.1, zd + 2.32), M['gold'], sides=8, rx=math.pi / 2)
        P.box((0.58, 0.05, 2.1), (x + sx * 0.3, wy + face * 0.0, zd + 1.05), M['wood'])
        for r_ in range(3):
            for c_ in range(3): P.sphere(0.022, (x + sx * (0.12 + c_ * 0.16), wy + face * 0.03, zd + 0.7 + r_ * 0.42), M['gold'], seg=6, rings=4)
        P.cyl(0.07, 0.015, (x + sx * 0.08, wy + face * 0.035, zd + 1.05), M['bronze'], sides=10, rx=math.pi / 2, cap=False)
    P.box((1.5, 0.16, 0.16), (x, wy + face * 0.04, zd + 2.22), M['red'])
    P.box((1.36, 0.12, 0.14), (x, wy + face * 0.04, zd + 0.07), M['wood'])
    yfront = y + face * (b + 0.15)
    P.box((1.7, 0.36, 0.4), (x, yfront + face * 0.18, 0.9 + 0.2), M['stone2']); P.box((1.9, 0.36, 0.2), (x, yfront + face * 0.54, 0.9 + 0.1), M['stone2'])
    out.append(box('HouseDoor', (1.2, 0.02, 2.1), (x, wy - face * 0.02, zd + 1.05), M['board']))                  # 门后的暗
    brackets(x - a + 0.3, x + a - 0.3, wy - face * 0.12, 0.9 + h + 0.02, M, out, step=0.7)
    if R.random() < 0.5:
        for sx in (1, -1):
            q = (x + sx * 0.95, wy + face * 0.35, 0.9 + 2.5)
            lantern(P, q, 0.17, M, kind=0, cord=0.25); LAMPS['LampRow'].append(q)
            P.box((0.05, abs(face * 0.35) + 0.05, 0.05), (q[0], wy + face * 0.17, q[2] + 0.45), M['wood'])
    if R.random() < 0.45:   # 酒旗/招幌
        px = x + R.choice((1, -1)) * (a + 0.4)
        out.append(cyl('ShopPole', 0.05, h + 1.5, (px, wy, 0.9 + (h + 1.5) / 2), M['wood'], sides=6))
        out.append(panel('ShopFlag', (px + 0.05, wy), (px + 0.85, wy), 0.9 + h - 0.6, 1.6, M['banner']))
        P.sphere(0.07, (px, wy, 0.9 + h + 1.55), M['gold'], scale=(1, 1, 1.4))
    P.emit('HouseDetail', out); G.emit('Win', WIN)
    hip_roof(x, y, 0.9 + h, a, b, 1.2 + b * 0.35, M, ov=0.7, lift=0.35, out=out, trim=0)

# ---------- 临水街面：宋式店铺（《清明上河图》那样的楼店、彩楼欢门、招牌）----------
# 招牌字用马善政楷书（和网页标题同一款字，同样借用 qiyu-wusheng-ce 里的源文件；TITLE_TTF 可改）
def text_mesh(txt, loc, size, mats, vertical=True, depth=0.0):
    # 立着的字，正面朝 -y（朝水面）；vertical 时一字一行从上往下。平面字、曲线分段 2：远看和挤出的一样，三角形少六倍
    f = title_font()
    if f is None: print('SIGN: 没找到字体，招牌不写字：', TITLE_TTF); return None
    cu = bpy.data.curves.new('SignText', 'FONT'); cu.body = '\n'.join(txt) if vertical else txt; cu.font = f; cu.size = size
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = depth; cu.space_line = 0.88; cu.resolution_u = 2
    ob = bpy.data.objects.new('SignText', cu); bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0); ob.location = loc; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o2 = bpy.data.objects.new('SignText', me); bpy.context.scene.collection.objects.link(o2); o2.matrix_world = ob.matrix_world.copy()
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); me.materials.append(mats)
    return o2

# 《清明上河图》《东京梦华录》里的店号
SHOPS = ['孙羊正店', '十千脚店', '香饮子', '赵太丞家', '王家匹帛', '久住王员外家', '茶坊', '新酒', '刘家沉檀', '杨家应症',
         '曹婆婆肉饼', '天之美禄', '李家香铺', '饮子', '正店', '张家酒店', '鹿家包子', '梁家珠子', '丁家素茶', '脚店']
CROWD_SPOTS = []   # 楼上平座栏杆后站人的位置：导出成空物体 CrowdSpotNNN，网页在这些地方实例化看客
LAMPS = {'LampBig': [], 'LampMid': [], 'LampRow': [], 'LampDoor': []}   # 会照亮周围的灯（灯杆、彩棚、欢门、檐下灯笼、亮着的店门）：各导出成一个点云，网页按点打光（src/lanterns.js）
TRUNK_PTS = []     # 柳树干根部 (x, y, 半径)：导出成一个点云 TrunkPts（每点一棵），网页的看客站位让开树干

def huanmen(x, y, w, h, M, out):
    # 彩楼欢门：正店门前用竹木扎起的高架，往上层层收窄，横杆缠满彩帛，顶上插旗，挂灯
    z0 = 1.25
    for sx in (1, -1): out.append(cyl('GatePost', 0.08, h - z0, (x + sx * w / 2, y, (z0 + h) / 2), M['wood'], sides=6))
    tiers = [(z0 + (h - z0) * 0.5, w / 2 + 0.25), (z0 + (h - z0) * 0.7, w / 2 * 0.78), (z0 + (h - z0) * 0.86, w / 2 * 0.52), (h + 0.25, w / 2 * 0.24)]
    wraps = [M['silk'], M['silk_y'], M['silk_g'], M['banner']]
    prev = None
    for k, (z, hw) in enumerate(tiers):
        out.append(tube('GateBar', [(x - hw, y, z), (x + hw, y, z)], 0.05, 0.05, M['wood'], sides=6, n=2))
        n = max(2, round(hw * 2 / 0.45))
        for j in range(n):   # 彩帛一段段缠在横杆上，颜色错开
            xx = x - hw + 2 * hw * (j + 0.5) / n
            out.append(box('GateSilk', (2 * hw / n * 0.82, 0.14, 0.16), (xx, y, z), wraps[(j + k) % 4], rot=(0.3 * (j % 2), 0, 0)))
        if prev:
            for sx in (1, -1): out.append(tube('GateStrut', [(x + sx * prev[1], y, prev[0]), (x + sx * hw, y, z)], 0.035, 0.035, M['wood'], sides=5, n=2))
        prev = (z, hw)
    for sx in (1, -1):   # 斜撑
        out.append(tube('GateBrace', [(x + sx * w / 2, y, z0 + (h - z0) * 0.3), (x + sx * tiers[1][1], y, tiers[1][0])], 0.035, 0.035, M['wood'], sides=5, n=2))
    for j in range(5):   # 从第一层垂下的彩带
        xx = x - tiers[0][1] + 0.3 + (2 * tiers[0][1] - 0.6) * j / 4; L = 1.3 + 0.25 * (j % 2)
        out.append(panel('GateRibbon', (xx - 0.12, y - 0.03), (xx + 0.12, y - 0.03), tiers[0][0] - L, L, wraps[j % 4]))
    for sx in (-1, 0, 1):   # 顶上三面小旗
        px = x + sx * tiers[3][1]
        out.append(cyl('GateFlagPole', 0.025, 1.2, (px, y, tiers[3][0] + 0.6), M['wood'], sides=5))
        out.append(panel('GateFlag', (px, y), (px + 0.5, y), tiers[3][0] + 0.65, 0.5, M['banner'] if sx else M['silk_y']))
    out.append(cyl('GateLampCord', 0.01, 0.4, (x, y - 0.1, tiers[2][0] - 0.2), M['rope'], sides=4))
    P = Parts(); lantern(P, (x, y - 0.1, tiers[2][0] - 0.65), 0.24, M, kind=0, shape='long'); P.emit('GateLamp', out); LAMPS['LampMid'].append((x, y - 0.1, tiers[2][0] - 0.65))

def lantern_row(x0, x1, y, z, ztop, M, out, step=1.0, r=0.13, skip=None):
    # 檐下一排灯笼，挂在一根绳上
    out.append(tube('RowRope', [(x0, y, ztop), (x1, y, ztop)], 0.01, 0.01, M['rope'], sides=4, n=2))
    n = max(1, round((x1 - x0) / step)); lit = []; P = Parts()
    for i in range(n + 1):
        px = x0 + (x1 - x0) * i / n
        if skip and skip[0] < px < skip[1]: continue
        lit.append(px); top = z + r * 1.2
        out.append(cyl('RowCord', 0.008, ztop - top, (px, y, (ztop + top) / 2), M['rope'], sides=4))
        lantern(P, (px, y, z), r, M, kind=0 if i % 3 else 1)
    for k in range(0, len(lit), 3):   # 网页里照亮周围的灯：一排小灯笼每三盏算一盏（放在三盏中间）
        g = lit[k:k + 3]; LAMPS['LampRow'].append((sum(g) / len(g), y, z))
    P.emit('RowLamps', out)

def brackets(x0, x1, y, z, M, out, step=0.55):
    # 斗拱：额枋上一排青绿的斗、红色的拱，撑住屋檐
    n = max(1, round((x1 - x0) / step))
    for i in range(n + 1):
        px = x0 + (x1 - x0) * i / n
        out.append(box('Dou', (0.16, 0.2, 0.1), (px, y, z), M['jade']))
        out.append(box('Gong', (0.36, 0.12, 0.07), (px, y - 0.06, z + 0.085), M['red']))
        out.append(box('Dou2', (0.12, 0.26, 0.08), (px, y - 0.08, z + 0.16), M['jade']))

def shopfront(x, yf, w, d, floors, M, out, name='', gate=False, awning=False):
    # 临水的铺子，门面朝 -y（水面），yf 是门面那条线。一层开敞：红柱、发光的格扇、开着的门。
    # 两层的：一层前面一道腰檐，楼上挑出平座、围栏杆，檐下挂匾额和一排灯笼，栏杆后站着看赛的人；正店门前扎彩楼欢门。
    # 一层的：门边立竖招牌，前面搭布棚，门口摆酒瓮、箩筐。
    H1, H2 = 3.3, 2.7; z0 = 0.9 + 0.35; a = w / 2; cy = yf + d / 2
    two = floors > 1; zb = z0 + H1 + 0.45; top = zb + H2 if two else z0 + H1
    out.append(box('ShopPlinth', (w + 0.4, d + 0.4, 0.35), (x, cy, 0.9 + 0.175), M['stone2']))
    out.append(box('ShopBack', (w, 0.25, top - z0), (x, yf + d - 0.125, (z0 + top) / 2), M['plaster']))
    for sx in (1, -1): out.append(box('ShopSide', (0.25, d - 0.3, top - z0), (x + sx * (a - 0.125), cy + 0.15, (z0 + top) / 2), M['plaster']))
    nb = max(2, round(w / 2.6)); cols = [x - a + 0.2 + (w - 0.4) * i / nb for i in range(nb + 1)]
    for c in cols: out.append(cyl('ShopCol', 0.13, H1, (c, yf + 0.15, z0 + H1 / 2), M['red'], sides=8))
    door = nb // 2; P, G = Parts(), Parts(glow=True)
    extra = dict(curtain=D.choice((M['cur_b'], M['cur_b'], M['cur_r'])), wine=1 if any(c in name for c in '酒店') else 0)   # 正店、脚店、酒家：店里是酒肆
    for c in cols: P.cyl(0.21, 0.15, (c, yf + 0.15, z0 + 0.075), M['stone2'], sides=10, r2=0.17)                   # 柱础
    full = D.random() < 0.5   # 一层：一半的铺子落地格扇（带裙板），一半槛墙上开槛窗
    for i in range(nb):
        u0, u1 = cols[i] + 0.13, cols[i + 1] - 0.13
        if i == door:
            shop_door(P, u0, u1, yf, z0, H1 - 0.45, d, M, extra); LAMPS['LampDoor'].append(((u0 + u1) / 2, yf - 0.9, z0 + 1.5))
        elif full:
            win_row(P, G, (u0, yf + 0.55), (u1, yf + 0.55), (0, -1), z0 + 0.06, H1 - 0.51, 0, M['red'], lw=0.68)
        else:
            win_row(P, G, (u0, yf + 0.55), (u1, yf + 0.55), (0, -1), z0 + 0.7, H1 - 1.15, 1, M['red'], lw=0.6, sill=True)
            out.append(box('ShopSill', (u1 - u0, 0.3, 0.65), ((u0 + u1) / 2, yf + 0.55, z0 + 0.325), M['wood']))
    out.append(box('ShopBeam', (w + 0.3, 0.3, 0.32), (x, yf + 0.15, z0 + H1 - 0.12), M['red']))
    brackets(x - a + 0.3, x + a - 0.3, yf + 0.1, z0 + H1 + 0.08, M, out)
    if two:
        ez = z0 + H1 + 0.28   # 腰檐：一片斜屋面挑出去，压在平座下面
        bm = bmesh.new(); bm_loft(bm, [[Vector((x - a - 0.5, yf + 0.3, ez + 0.15)), Vector((x - a - 0.5, yf - 1.3, ez - 0.45))], [Vector((x + a + 0.5, yf + 0.3, ez + 0.15)), Vector((x + a + 0.5, yf - 1.3, ez - 0.45))]], closed=False, uv_scale=(w / 2, 1))
        fix_up(bm); eave = mesh_obj('ShopEave', bm, M['roof'], smooth=False); solidify(eave, 0.12); out.append(eave)
        out.append(tube('EaveEdge', [(x - a - 0.5, yf - 1.3, ez - 0.45), (x + a + 0.5, yf - 1.3, ez - 0.45)], 0.07, 0.07, M['roof'], sides=6, n=2))
        out.append(box('Balcony', (w + 0.2, 1.3, 0.16), (x, yf - 0.4, zb - 0.08), M['wood']))   # 平座
        for c in cols: out.append(cyl('UpCol', 0.11, H2, (c, yf + 0.2, zb + H2 / 2), M['red'], sides=8))
        for i in range(nb):   # 楼上一间间的窗，有的放下半截竹帘
            u0, u1 = cols[i] + 0.11, cols[i + 1] - 0.11
            win_row(P, G, (u0, yf + 0.45), (u1, yf + 0.45), (0, -1), zb + 0.2, H2 - 0.55, 1, M['red'], lw=0.62)
            if D.random() < 0.45: blind(P, (u0 + 0.05, yf + 0.45), (u1 - 0.05, yf + 0.45), zb + H2 - 0.3, H2 - 0.55, (0, -1), M, D.choice((0.3, 0.45, 0.6, 0.8)))
        yr = yf - 0.95; n = max(2, round(w / 0.9))
        for i in range(n + 1): out.append(box('BalPost', (0.09, 0.09, 0.95), (x - a + w * i / n, yr, zb + 0.47), M['red']))
        for zz, t in ((0.95, 0.09), (0.5, 0.06), (0.12, 0.08)): out.append(box('BalRail', (w + 0.1, 0.08, t), (x, yr, zb + zz), M['red']))
        for i in range(n):   # 栏板上的格子
            px = x - a + w * (i + 0.5) / n
            out.append(box('BalLat', (w / n * 0.7, 0.04, 0.04), (px, yr, zb + 0.31), M['gold']))
            out.append(box('BalLat', (0.04, 0.04, 0.3), (px, yr, zb + 0.31), M['gold']))
        out.append(box('UpBeam', (w + 0.3, 0.28, 0.3), (x, yf + 0.2, zb + H2 - 0.1), M['red']))
        brackets(x - a + 0.3, x + a - 0.3, yf + 0.15, zb + H2 + 0.1, M, out)
        hip_roof(x, cy, zb + H2 + 0.35, a, d / 2, 1.4 + d * 0.15, M, ov=0.9, lift=0.45, out=out)
        bw = 0.6 + 0.48 * len(name) if name else 0
        if name:   # 匾额：挂在上檐下，平座正中
            zp = zb + H2 - 0.42
            out.append(box('Plaque', (bw + 0.16, 0.1, 0.72), (x, yf - 0.85, zp), M['gold']))
            out.append(box('PlaqueIn', (bw, 0.12, 0.58), (x, yf - 0.86, zp), M['board']))
            for sx in (1, -1): out.append(cyl('PlaqueCord', 0.012, 0.5, (x + sx * bw * 0.4, yf - 0.85, zp + 0.6), M['rope'], sides=4))
            t = text_mesh(name, (x, yf - 0.93, zp - 0.02), 0.4, M['signgold'], vertical=False)
            if t: out.append(t)
        lantern_row(x - a + 0.4, x + a - 0.4, yf - 0.75, zb + H2 - 0.55, zb + H2 + 0.15, M, out, skip=(x - bw / 2 - 0.35, x + bw / 2 + 0.35) if name else None)
        for k in range(R.randint(3, 6)):   # 楼上凭栏看赛的人
            CROWD_SPOTS.append((x - a + 0.6 + (w - 1.2) * R.random(), yf - 0.5 + R.uniform(-0.08, 0.08), zb))
        if gate: huanmen(x, yf - 2.4, min(w - 1.0, 5.0), zb + H2 + 1.6, M, out)
    else:
        hip_roof(x, cy, z0 + H1 + 0.3, a, d / 2, 1.3 + d * 0.15, M, ov=1.1, lift=0.4, out=out)
        lantern_row(x - a + 0.4, x + a - 0.4, yf - 0.85, z0 + H1 - 0.35, z0 + H1 + 0.3, M, out, step=1.4)
        if name:   # 竖招牌，立在门边
            sx = cols[door] - 0.45; L = len(name); cs = min(0.36, 1.9 / L); hh = 0.3 + cs * 1.05 * L
            out.append(box('SignPost', (0.08, 0.08, hh + 0.9), (sx, yf - 0.55, 0.9 + (hh + 0.9) / 2), M['wood']))
            out.append(box('SignBox', (0.52, 0.1, hh), (sx, yf - 0.62, 0.9 + 0.9 + hh / 2), M['board']))
            out.append(box('SignRim', (0.58, 0.08, hh + 0.06), (sx, yf - 0.6, 0.9 + 0.9 + hh / 2), M['gold']))
            t = text_mesh(name, (sx, yf - 0.68, 0.9 + 0.9 + hh / 2), cs, M['signgold'])
            if t: out.append(t)
        if awning:   # 布棚：从檐下斜伸到两根竹竿上
            bm = bmesh.new(); z1 = z0 + H1 - 0.6
            bm_loft(bm, [[Vector((x - a + 0.3, yf - 0.9, z1)), Vector((x - a + 0.3, yf - 2.8, z1 - 0.6))], [Vector((x + a - 0.3, yf - 0.9, z1)), Vector((x + a - 0.3, yf - 2.8, z1 - 0.6))]], closed=False, uv_scale=(w / 2, 1))
            out.append(mesh_obj('Awning', bm, M['canopy'] if R.random() < 0.5 else M['cloth2'], smooth=False))
            for sx in (1, -1): out.append(cyl('AwnPole', 0.04, z1 - 0.6 - 0.9, (x + sx * (a - 0.3), yf - 2.8, 0.9 + (z1 - 0.6 - 0.9) / 2), M['wood'], sides=5))
        for k in range(R.randint(2, 4)):   # 门口的酒瓮、箩筐
            px = x - a + 1 + (w - 2) * R.random(); py = yf - 1.4 - R.random() * 0.9
            if R.random() < 0.6: out.append(sphere('Jar', 0.28, (px, py, 0.9 + 0.3), M['jar'], scale=(1, 1, 1.2), seg=10, rings=7))
            else: out.append(cyl('Basket', 0.3, 0.35, (px, py, 0.9 + 0.17), M['canopy'], sides=10, r2=0.36))
    dx0, dx1 = cols[door] - 0.3, cols[door + 1] + 0.3   # 门前留出来；别的地方靠墙堆些木桶、箱子、麻袋、长凳、水缸、盆景
    for (g0, g1) in ((x - a + 0.5, dx0), (dx1, x + a - 0.5)):
        if g1 - g0 > 0.8: street_props(P, g0, g1 - 0.6, yf - 0.55, M, D.randint(0, 2))
    P.emit('ShopDetail', out); G.emit('Win', WIN)

def pagoda(x, y, M, out, n=13):
    z = 0.9; out.append(cyl('PagodaBase', 6.2, 1.6, (x, y, z + 0.8), M['stone2'], sides=8)); z += 1.6
    P, G = Parts(), Parts(glow=True)
    for i in range(n):
        r = 4.3 - i * 0.2; h = 3.4 - i * 0.08
        out.append(cyl('PagodaBody', r * 0.78, h, (x, y, z + h / 2), M['pagoda'], sides=8))
        for k in range(8):  # 门窗：一层一层错开，窗后有灯
            if (k + i) % 2: continue
            a = math.pi / 8 + k * math.pi / 4; c = Vector((x + math.cos(a) * r * 0.726, y + math.sin(a) * r * 0.726, 0)); t = Vector((-math.sin(a), math.cos(a), 0))
            win_row(P, G, c - t * 0.42, c + t * 0.42, (math.cos(a), math.sin(a)), z + h * 0.4 - 0.5, 1.0, 1, M['red'], lw=0.42)
        for k in range(16):  # 檐下一圈斗拱
            a = k * math.pi / 8
            P.box((0.3, 0.2, 0.22), (x + math.cos(a) * r * 0.82, y + math.sin(a) * r * 0.82, z + h - 0.12), M['jade'], rz=a)
        out.append(cyl('PagodaEave', r * 1.22, 0.7, (x, y, z + h + 0.15), M['pagoda'], sides=8, r2=r * 0.7))
        for k in range(8):   # 檐角的风铃
            a = k * math.pi / 4; q = Vector((x + math.cos(a) * r * 1.2, y + math.sin(a) * r * 1.2, z + h - 0.25))
            P.cyl(0.01, 0.25, q + Vector((0, 0, -0.1)), M['rope'], sides=4); P.cyl(0.1, 0.2, q + Vector((0, 0, -0.32)), M['bronze'], sides=8, r2=0.035)
        for k in range(8):
            a = math.pi / 8 + k * math.pi / 4
            lantern(P, (x + math.cos(a) * r * 1.2, y + math.sin(a) * r * 1.2, z + h - 0.35), 0.2, M, kind=1, detail=0, tassel=False)
        z += h + 0.5
    P.emit('PagodaDetail', out); G.emit('Win', WIN)
    out.append(cyl('Finial', 0.5, 4.5, (x, y, z + 2.2), M['gold'], sides=8, r2=0.06))
    for k in range(4): out.append(sphere('FinialRing', 0.55 - k * 0.08, (x, y, z + 0.8 + k * 0.9), M['gold'], scale=(1, 1, 0.4), seg=10, rings=5))

def city_wall(M, out, y0=120.0):
    out.append(box('CityWall', (520, 14, 11), (60, y0 + 7, 0.9 + 5.5), M['city']))
    for i in range(int(520 / 3.2)):
        x = -200 + i * 3.2
        if abs(x - 70) < 9: continue
        out.append(box('Merlon', (1.6, 0.8, 1.2), (x, y0 + 0.4, 0.9 + 11.6), M['city']))
    for x0_ in range(-200, 320, 40):   # 一段一段：城墙灯、马面（隔一段往外凸一座墩台）、墙头的旗
        P = Parts()
        for x in range(-180, 320, 18):
            if not (x0_ <= x < x0_ + 40) or abs(x - 70) < 14: continue
            lantern(P, (x, y0 - 0.4, 0.9 + 12.6), 0.45, M, kind=0, detail=0, cord=0.3)
            P.box((0.1, 0.9, 0.1), (x, y0, 0.9 + 13.25), M['wood'])
        for bx in range(x0_ + 20, x0_ + 40, 45):
            if abs(bx - 70) < 20 or bx > 310: continue
            P.box((8, 5, 11.0), (bx, y0 - 2.5, 0.9 + 5.5), M['city'])
            for k in range(3): P.box((1.6, 0.8, 1.2), (bx - 3 + k * 3, y0 - 4.6, 0.9 + 11.6), M['city'])
            for sx in (-1, 1): P.box((0.8, 4.2, 1.2), (bx + sx * 3.6, y0 - 2.5, 0.9 + 11.6), M['city'])
            P.cyl(0.05, 4.0, (bx, y0 - 4.2, 0.9 + 13.0), M['wood'], sides=5)
            P.quad([(bx + 0.05, y0 - 4.2, 0.9 + 12.6), (bx + 1.5, y0 - 4.2, 0.9 + 12.6), (bx + 1.5, y0 - 4.2, 0.9 + 14.8), (bx + 0.05, y0 - 4.2, 0.9 + 14.8)],
                   [(0, 0), (1, 0), (1, 1), (0, 1)], D.choice((M['banner'], M['silk_y'], M['silk_g'])))
        P.emit('WallDetail', out)
    out.append(box('GateDark', (6, 0.4, 4.6), (70, y0 - 0.1, 0.9 + 2.3), M['board']))
    P = Parts()   # 城门：拱券门洞、门洞里两扇红门（门钉）、券脸一圈石头
    P.cyl(3.0, 0.4, (70, y0 - 0.1, 0.9 + 4.6), M['board'], sides=24, rx=math.pi / 2)
    for k in range(13):
        a = math.pi * k / 12; P.box((0.7, 0.5, 0.45), (70 + math.cos(a) * 3.25, y0 - 0.15, 0.9 + 4.6 + math.sin(a) * 3.25), M['stone2'], ry=-a + math.pi / 2)
    for sx in (-1, 1):   # 两扇门半开着，往外（-y）推开；门钉
        P.box((0.45, 0.5, 4.6), (70 + sx * 3.25, y0 - 0.15, 0.9 + 2.3), M['stone2'])
        hinge = Vector((70 + sx * 2.95, y0 - 0.38, 0)); th = 0.6; dv = Vector((-sx * math.cos(th), -math.sin(th), 0)); nv = Vector((dv.y, -dv.x, 0))
        if nv.y > 0: nv = -nv
        P.box((2.9, 0.15, 4.5), hinge + dv * 1.45 + Vector((0, 0, 0.9 + 2.25)), M['red'], rz=math.atan2(dv.y, dv.x))
        for r_ in range(6):
            for c_ in range(5): P.sphere(0.07, hinge + dv * (0.3 + c_ * 0.58) + nv * 0.09 + Vector((0, 0, 0.9 + 0.55 + r_ * 0.7)), M['gold'], seg=6, rings=4)
    P.emit('CityGate', out)
    for tx in (-150, -85, -20, 140, 205, 270):   # 城墙上的敌楼
        hall(tx, y0 + 4, 0.9 + 11, 3.4, 2.4, 3.0, M, out, nx=3, ny=2)
        hip_roof(tx, y0 + 4, 0.9 + 11 + 3.2, 3.4, 2.4, 2.0, M, ov=1.0, lift=0.5, out=out)
        out.append(cyl('TowerFlagPole', 0.05, 3.4, (tx - 4.2, y0 - 0.2, 0.9 + 12.7), M['wood'], sides=5))
        out.append(panel('TowerFlag', (tx - 4.2, y0 - 0.25), (tx - 2.9, y0 - 0.25), 0.9 + 12.6, 1.7, M['banner']))
    hall(70, y0 + 6, 0.9 + 11, 9, 4.5, 4.2, M, out, nx=6, ny=3)
    hip_roof(70, y0 + 6, 0.9 + 11 + 4.6, 9, 4.5, 3.2, M, ov=1.6, lift=0.8, out=out)

def shore(y, sign, M, out, x0=-200, x1=400, gaps=()):
    """sign=+1 远岸（陆地在 +y），-1 近岸。gaps：栏杆留口的 x 段。"""
    for cx in range(x0, x1, 40):
        P = Parts()
        P.box((40, 0.04, 0.7), (cx + 20, y - sign * 0.02, 0.0), M['stone_wet'])
        if -100 <= cx <= 260: bank_rail(P, cx, cx + 40, y + sign * 0.14, M, gaps=gaps)
        P.emit('ShoreDetail', out)
    w = 300
    out.append(box('Ground', (x1 - x0, w, 0.4), ((x0 + x1) / 2, y + sign * (w / 2 + 0.75), 0.7), M['ground']))
    out.append(box('Embank', (x1 - x0, 1.5, 2.4), ((x0 + x1) / 2, y + sign * 0.75, -0.3), M['stone']))
    out.append(box('Coping', (x1 - x0, 1.7, 0.18), ((x0 + x1) / 2, y + sign * 0.75, 0.95), M['stone2']))
    out.append(box('Promenade', (x1 - x0, 7.0, 0.1), ((x0 + x1) / 2, y + sign * 5.0, 0.92), M['stone2']))

def _zero(ob):
    """合并后原点留在第一块零件上：把物体变换烘进网格，原点回到 (0,0,0)（网页按原点摆）。"""
    ob.data.transform(ob.matrix_basis); ob.matrix_basis = Matrix.Identity(4)

def finish_kit(M):
    """终点和泳道的一套零件，各建一个放在原点，网页按几条船（2 或 3）摆：
    FinishPole 标竿（竿子在泳道中线 +y 侧 1.9 m，横臂伸到泳道正上方）；Banner 锦标（原点是横臂端的挂点，网页里被夺标的船叼走）；Buoy 泳道浮灯。"""
    py = 1.9
    parts = [cyl('BiaoGan', 0.12, 7.4, (0, py, 3.2), M['red'], sides=10)]
    for z in (1.2, 3.0, 4.8, 6.4): parts.append(cyl('PoleBand', 0.14, 0.14, (0, py, z), M['gold'], sides=10))
    parts.append(cyl('PoleFloat', 0.7, 0.5, (0, py, 0.05), M['stone2'], sides=12))
    parts.append(box('PoleArm', (0.14, 2.3, 0.14), (0, py - 1.05, 6.6), M['red']))
    parts.append(sphere('PoleTop', 0.18, (0, py, 7.0), M['gold']))
    parts.append(cyl('SilverBowl', 0.32, 0.22, (0, py, 7.25), M['silver'], sides=16, r2=0.18))
    P = Parts()
    for dx in (-0.6, 0.6):
        lantern(P, (dx, py - 0.2, 5.6), 0.22, M, kind=0, cord=0.12)
        parts.append(box('PoleLampArm', (abs(dx) + 0.1, 0.06, 0.06), (dx / 2, py - 0.2, 6.0), M['wood']))
    for z in (1.2, 3.0, 4.8, 6.4):
        for k in range(10):
            a = math.tau*k/10
            P.sphere(.031, (.14*math.cos(a), py+.14*math.sin(a), z), M['red'])
        for dz in (-.105, .105):
            P.cyl(.128, .025, (0,py,z+dz), M['gold'], sides=16)
    for k in range(12):
        a = math.tau*k/12
        P.sphere(.115, (.24*math.cos(a),py+.24*math.sin(a),7.24), M['gold'], scale=(.55,.55,1.3))
    for z, r, h, key in ((.31,.68,.08,'gold'),(.39,.52,.09,'stone'),(.47,.36,.08,'red'),(.54,.24,.065,'gold')):
        P.cyl(r,h,(0,py,z),M[key],sides=24)
    P.tube([(0,py,5.45),(0,py-.31,6.06),(0,py-1.15,6.6)],.062,.052,M['red'],sides=8,n=6)
    P.emit('PoleLamps', parts)
    pole = join(parts, 'FinishPole'); _zero(pole)
    root = empty('Banner', (0, 0, 6.6))
    fr = [tube('BannerRope', [(0, 0, 0), (0, 0, -1.1)], 0.02, 0.02, M['rope'], sides=4), box('BannerRod', (0.9, 0.06, 0.06), (0, 0, -1.1), M['gold'])]
    for s in (1, -1): fr.append(sphere('RodEnd', 0.06, (s * 0.47, 0, -1.1), M['gold']))
    for s in (-0.25, 0, 0.25): fr.append(tube('Tassel', [(s, 0, -3.15), (s, 0, -3.55)], 0.03, 0.012, M['rope'], sides=4))
    for x in (-.25,0,.25):
        fr.append(sphere('TasselBead',.046,(x,0,-3.2),M['gold']))
        for k in range(6):
            a = math.tau*k/6
            fr.append(tube('SilkThread',[(x,0,-3.21),(x+.046*math.cos(a),.046*math.sin(a),-3.55)],.009,.006,M['red'],sides=4,n=1))
    frame = join(fr, 'BannerFrame'); _zero(frame); frame.parent = root
    bm = bmesh.new(); nx, ny = 4, 10
    bm_loft(bm, [[Vector((-0.38 + 0.76 * i / nx, 0, -1.15 - 2.0 * j / ny)) for j in range(ny + 1)] for i in range(nx + 1)], closed=False)
    mesh_obj('Silk', bm, M['silk'], root, sharp=0)
    P = Parts(); bp = []
    P.cyl(0.22, 0.3, (0, 0, 0.05), M['red'], sides=12); P.cyl(0.235, 0.05, (0, 0, 0.17), M['gold'], sides=12)
    P.cyl(0.028, 0.5, (0, 0, 0.45), M['wood'], sides=6); P.box((0.03, 0.22, 0.03), (0, 0, 0.66), M['wood'])
    for k in range(8):
        a = math.tau*k/8
        P.box((.025,.032,.19),(.217*math.cos(a),.217*math.sin(a),.054),M['gold'],rz=a)
    P.cyl(.231,.028,(0,0,.015),M['gold'],sides=12)
    lantern(P, (0, 0, 0.85), 0.16, M, kind=1, tassel=False)
    P.emit('Buoy', bp); buoy = bp[0]
    return [pole, frame, buoy]

def bridge(M, out, x=130.0, y0=8.0, y1=FAR, z0=1.6, z1=0.95, rise=2.8, w=4.0):
    N = 24
    def at(s): return Vector((x, y0 + (y1 - y0) * s, z0 + (z1 - z0) * s + rise * math.sin(math.pi * s)))
    path = [at(i / N) for i in range(N + 1)]
    rings = [[p + Vector((-w / 2, 0, 0)), p + Vector((w / 2, 0, 0)), p + Vector((w / 2, 0, -0.45)), p + Vector((-w / 2, 0, -0.45))] for p in path]
    bm = bmesh.new(); bm_loft(bm, rings, closed=True); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    out.append(mesh_obj('BridgeDeck', bm, M['stone'], sharp=30))
    for s in (1, -1):
        rail = [p + Vector((s * (w / 2 - 0.1), 0, 0.95)) for p in path]
        out.append(tube('BridgeRail', rail, 0.07, 0.07, M['red'], sides=6, n=2))
        P = Parts()
        for i in range(0, N + 1, 2):
            base = path[i] + Vector((s * (w/2 - .1), 0, 0))
            for z, width, height, key in ((.07,.24,.14,'stone2'),(.16,.20,.04,'gold'),(.86,.17,.035,'gold'),(1,.19,.045,'gold')):
                P.box((width,width,height), base + Vector((0,0,z)), M[key])
            out.append(box('BridgePost', (0.14, 0.14, 1.0), path[i] + Vector((s * (w / 2 - 0.1), 0, 0.5)), M['red']))
            if (i - 2) % 6: P.sphere(0.1, path[i] + Vector((s * (w / 2 - 0.1), 0, 1.06)), M['gold'], scale=(1, 1, 1.3), seg=8, rings=5)
            if i + 2 <= N:   # 两根望柱之间一块栏板：红框、金色的格子
                q0, q1 = path[i] + Vector((s * (w / 2 - 0.1), 0, 0)), path[i + 2] + Vector((s * (w / 2 - 0.1), 0, 0)); dd = q1 - q0
                ry = -math.atan2(dd.z, math.hypot(dd.x, dd.y)); rz = math.atan2(dd.y, dd.x); mid = (q0 + q1) / 2; Lq = dd.length - 0.14
                for zz, hh in ((0.12, 0.06), (0.62, 0.06)): P.box((Lq, 0.07, hh), mid + Vector((0, 0, zz)), M['red'], rz=rz, ry=ry)
                for k in range(4): P.box((0.04, 0.04, 0.44), q0 + dd * ((k + 0.5) / 4) + Vector((0, 0, 0.37)), M['gold'], rz=rz)
                P.box((Lq, 0.04, 0.04), mid + Vector((0, 0, 0.37)), M['gold'], rz=rz, ry=ry)
        for i in range(2, N, 6):
            q = path[i] + Vector((s * (w / 2 - 0.1), 0, 1.35)); lantern(P, q, 0.2, M, kind=1, shape='hex', tassel=False); LAMPS['LampMid'].append(tuple(q))
        P.emit('BridgeDetail', out)
    for s in (0.2, 0.4, 0.6, 0.8):  # 桥墩
        p = at(s); out.append(box('Pier', (w * 0.8, 0.9, p.z + 1.0), (x, p.y, (p.z - 0.45 - 1.0) / 2), M['stone2']))

def pavilion(M, out, cx=130.0, cy=0.0):
    """水心殿：方台 + 重檐殿。"""
    out.append(box('Platform', (19, 17, 2.8), (cx, cy, 0.2), M['stone']))
    out.append(box('PlatformBase', (20, 18, 1.2), (cx, cy, -0.6), M['stone2']))
    balustrade(cx, cy, 9.3, 8.3, 1.6, M, out, gap=lambda x, y: y > cy + 8 and abs(x - cx) < 2.3)
    for sx in (1, -1):
        for sy in (1, -1):
            lamp_post(cx + sx * 9.0, cy + sy * 8.0, -sy, M, out, h=3.0, mat_key='lamp2', shape='hex')
    z = 1.6
    hall(cx, cy, z, 5.2, 4.0, 4.4, M, out, nx=5, ny=4)
    roof_z = z + 4.4 + 0.45
    out.append(roof_shell(cx, cy, 5.2 + 1.6, 4.0 + 1.6, 4.0, 2.9, roof_z, roof_z + 1.2, M['roof'], lift=0.7))  # 腰檐
    hall(cx, cy, roof_z + 0.9, 3.8, 2.7, 2.3, M, out, nx=4, ny=3)
    hip_roof(cx, cy, roof_z + 0.9 + 2.3 + 0.45, 3.8, 2.7, 2.8, M, ov=1.8, lift=0.85, out=out)

def lotus(M):
    parts = [cyl('Pad', 0.32, 0.03, (0, 0, 0.0), M['pad'], sides=14)]
    for ring, (n, r, tilt, sz) in enumerate(((8, 0.13, -0.55, 1.0), (6, 0.07, -1.0, 0.8))):
        for k in range(n):
            a = 2 * math.pi * (k + 0.5 * ring) / n
            ob = sphere('Petal', 1, (math.cos(a) * r, math.sin(a) * r, 0.06 + ring * 0.03), M['petal'], scale=(0.15 * sz, 0.065 * sz, 0.03), seg=10, rings=5)
            ob.rotation_euler = (0, tilt, a); parts.append(ob)
    parts.append(cyl('Wick', 0.045, 0.1, (0, 0, 0.12), M['candle'], sides=8))
    parts.append(sphere('Flame', 0.05, (0, 0, 0.2), M['candle'], scale=(0.7, 0.7, 1.3), seg=8, rings=5))
    return join(parts, 'Lotus')

TILE, BANDS = 40.0, (-15.0, 48.0, 100.0)   # 格子 40 m 宽；按 y 分四条：近岸 N、水面到临水店铺 F、后街 B、城墙那边 C（C 格 80 m 宽）
# （后街和城墙以前在一条里，地面一块从 y=48 铺到 325，包围球半径一百多米，月光阴影那一遍怎么也剔不掉）
def tile_key(x, y):
    b, w = ('N', TILE) if y < BANDS[0] else ('F', TILE) if y < BANDS[1] else ('B', TILE) if y < BANDS[2] else ('C', 2 * TILE)
    return f'{b}{math.floor(x / w) + 10:02d}'

def build(coll=None):
    M = mats(); out = []; TRUNK_PTS.clear(); CROWD_SPOTS.clear(); WILLOW.clear(); WIN.clear(); D.seed(2026)
    for v in LAMPS.values(): v.clear()
    far_steps, near_steps = (-42.0, 58.0, 108.0, 226.0), (-30.0, 75.0, 125.0, 215.0)   # 码头石阶（让开起点、终点、记者区、仙桥）
    shore(FAR, 1, M, out, gaps=[(x - 2.3, x + 2.3) for x in far_steps] + [(HALL_X - 3.2, HALL_X + 3.2)]); shore(NEAR, -1, M, out, gaps=[(x - 2.3, x + 2.3) for x in near_steps])
    for xs_, edge, sg in ((far_steps, FAR, 1), (near_steps, NEAR, -1)):
        for x in xs_:
            P = Parts(); steps(P, x, edge, sg, M)
            if sg > 0: sampan(P, x + 5.2, edge - 0.95, M, rz=D.uniform(-0.04, 0.04), lamp=LAMPS['LampRow'])   # 远岸码头边拴一条小船
            P.emit('Wharf', out)
    out.append(box('EastGround', (200, 60, 0.4), (330, -2.5, 0.7), M['ground']))
    out.append(box('WestGround', (200, 60, 0.4), (-190, -2.5, 0.7), M['ground']))
    # 岸边柳树与灯杆
    x = -90.0
    while x < 240:
        if not (HALL_X - 8 < x < HALL_X + 8): willow(x + R.uniform(-2, 2), FAR + 3.0 + R.uniform(0, 3), R.uniform(0.85, 1.15), M, out)
        x += R.uniform(7, 11)
    x = -90.0
    while x < 240:
        willow(x + R.uniform(-2, 2), NEAR - 3.0 - R.uniform(0, 3), R.uniform(0.85, 1.15), M, out); x += R.uniform(8, 13)
    for x in range(-84, 240, 8): lamp_post(x, FAR + 1.2, -1, M, out)
    for x in range(-80, 240, 10): lamp_post(x, NEAR - 1.2, 1, M, out)
    # 岸上旗
    for x in range(-60, 220, 24):
        out.append(cyl('FlagPole', 0.06, 7, (x + 4, FAR + 2, 4.4), M['wood'], sides=6))
        out.append(panel('ShoreFlag', (x + 4, FAR + 2), (x + 5.6, FAR + 2), 6.0, 1.8, M['banner']))
    # 起点：两根灯柱
    for ly in (12.5,):  # 只立远侧，近侧那根会挡镜头（三条船时最外那条在 y=10，让开）
        out.append(cyl('StartPole', 0.12, 5, (7.75, ly, 2.0), M['red'], sides=8))
        P = Parts(); lantern(P, (7.75, ly, 4.7), 0.3, M, kind=0, shape='long', tassel=False); P.cyl(0.18, 0.1, (7.75, ly, 4.5), M['gold'], sides=10); P.emit('StartLamp', out); LAMPS['LampBig'].append((7.75, ly, 4.7))
    kit = finish_kit(M)
    pavilion(M, out, cx=HALL_X); bridge(M, out, x=HALL_X)
    # 临水第一排：店铺（有楼的挑出平座，楼上站人；正店门前扎彩楼欢门）
    x, i = -66.0, 0
    while x < 222:
        w = R.uniform(6.5, 12.0)
        if HALL_X - 18 < x + w and x < HALL_X + 20: x = HALL_X + 20; continue           # 仙桥落脚处空出来
        floors = 2 if R.random() < 0.6 else 1
        shopfront(x + w / 2, FAR + 14.5 + R.uniform(-0.3, 0.6), w, R.uniform(6, 8), floors, M, out, name=SHOPS[i % len(SHOPS)],
                  gate=floors > 1 and R.random() < 0.4, awning=floors == 1 and R.random() < 0.7)
        x += w + R.uniform(0.8, 2.6); i += 1
    # 后面的街坊
    for i in range(40):
        x = R.uniform(-80, 230); y = R.uniform(FAR + 25, FAR + 62)
        if HALL_X - 15 < x < HALL_X + 15 and y < FAR + 30: continue
        house(x, y, R.uniform(3, 6), R.uniform(2.5, 4), R.uniform(3, 5.5), M, out)
    for x in range(-40, 235, 23):   # 彩棚，在灯杆与柳树之间
        if HALL_X - 12 < x < HALL_X + 12: continue
        stall(x + R.uniform(-3, 3), FAR + 9.5, M, out)
    city_wall(M, out); pagoda(175, 160, M, out)
    tiles = tile_join(out, tile_key, xs=[TILE * k for k in range(-10, 12)], ys=BANDS, prefix='Tile')
    wtiles = tile_join(WILLOW, tile_key, prefix='TileW')   # 柳叶另并（只有它们带顶点色、自定义法线）
    gtiles = tile_join(WIN, tile_key, prefix='TileG')      # 窗扇另并（带 Glow 顶点色：屋里的灯照到哪扇多亮）
    print('WIN', len(WIN), 'buildings ->', len(gtiles), 'tiles,', sum(len(t.data.polygons) for t in gtiles), 'faces')
    print('WILLOW', len(WILLOW), 'trees ->', len(wtiles), 'tiles,', sum(len(t.data.polygons) for t in wtiles), 'faces')
    for t in tiles + kit: world_uv(t)
    palette(tiles + kit)   # 终点零件和城里共用一张色板
    for t in tiles + kit: purge_loose(t)
    print('TILES', len(tiles), [(t.name, len(t.data.polygons)) for t in tiles])
    for k, p in enumerate(CROWD_SPOTS): empty(f'CrowdSpot{k:03d}', p)
    # 树干位置点云：z 存半径（导出到网页是 y），网页读完就从场景里拿掉
    me = bpy.data.meshes.new('TrunkPts'); me.from_pydata([(x, y, r) for x, y, r in TRUNK_PTS], [], [])
    tp = bpy.data.objects.new('TrunkPts', me); bpy.context.scene.collection.objects.link(tp); tp['points'] = True
    for k, pts in LAMPS.items():   # 灯的位置点云（网页读完就拿掉）
        me = bpy.data.meshes.new(k); me.from_pydata([tuple(p) for p in pts], [], [])
        ob = bpy.data.objects.new(k, me); bpy.context.scene.collection.objects.link(ob); ob['points'] = True
    print('LAMPS', {k: len(v) for k, v in LAMPS.items()})
    lot = lotus(M); lot.location = (0, 0, -50)
    sky.build()
    return tiles
