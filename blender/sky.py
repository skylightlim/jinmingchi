# 夜空、月亮、星星、水面：以前是网页里用代码现画的（scene3d.js 的 _sky、waterNormals、PlaneGeometry），
# 现在在 Blender 里建好、随 env.glb 导出，网页只负责摆位置和渲染。公式、随机数种子都照搬，样子和以前一样。
# 坐标：three (x, y, z) = Blender (x, -z, y)。
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from lib import link, mat

MOON = np.array([0.25, 0.19, -1.0]); MOON /= np.linalg.norm(MOON)   # three 坐标，和 scene3d.js 的 MOON 一样
WS, HS, R = 32, 16, 1000.0                                            # 天穹：以前的 SphereGeometry(1000, 32, 16)

def bl(p): return Vector((p[0], -p[2], p[1]))

class Rnd:
    """scene3d.js 里的 Park–Miller 随机数（种子相同 → 星星位置、水波和以前一模一样）。"""
    def __init__(self, seed): self.s = seed
    def __call__(self): self.s = self.s * 16807 % 2147483647; return self.s / 2147483647

def js_round(x): return math.floor(x + 0.5)   # JS 的 Math.round

def srgb8(c):
    c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)

def byte_image(name, rgb, colorspace='sRGB'):
    """rgb：H×W×3，0..1 的编码值，第 0 行在下（Blender 的顺序）。不做颜色换算，原样打包。"""
    H, W, _ = rgb.shape
    im = bpy.data.images.new(name, W, H); im.colorspace_settings.name = colorspace
    px = np.concatenate([rgb, np.ones((H, W, 1))], -1).astype(np.float32)
    im.pixels.foreach_set(px.ravel()); im.pack(); return im

# ---------- 天穹 ----------
def sphere_dir(ix, iy):
    """three 的 SphereGeometry 顶点方向（three 坐标）。"""
    u, v = ix / WS, iy / HS
    return np.array([-math.cos(u * 2 * math.pi) * math.sin(v * math.pi), math.cos(v * math.pi), math.sin(u * 2 * math.pi) * math.sin(v * math.pi)])

def sky_color(D):
    """以前夜空着色器的公式。D：N×3 方向（three 坐标）。以前方向是逐顶点算好、在三角形里插值的，片元里没有再归一化
    （三角形中间长度略小于 1，月晕 pow(m,400) 因此弱了不少），这里传进来的也是同样插值的方向，照样不归一化。"""
    zen, hor, warm = np.array([.006, .011, .034]), np.array([.06, .075, .15]), np.array([.2, .1, .07])
    h = np.maximum(D[:, 1], 0)[:, None]
    c = hor + (zen - hor) * h ** .42 + warm * (1 - h) ** 12 * .35
    m = np.maximum(D @ MOON, 0)[:, None]
    return c + np.array([.5, .48, .4]) * m ** 400 + np.array([.06, .07, .1]) * m ** 8

def sky_image(W=1024, H=512):
    """天穹贴图：每个像素按它落在哪个三角形、用重心坐标插值三个顶点的方向，再套公式（和以前逐片元算的一样）。"""
    U = (np.arange(W) + 0.5) / W; Vb = (np.arange(H) + 0.5) / H
    u, vb = np.meshgrid(U, Vb); v = 1 - vb                       # v：three 的 SphereGeometry 参数，从天顶 0 到天底 1
    ix = np.minimum((u * WS).astype(int), WS - 1); iy = np.minimum((v * HS).astype(int), HS - 1)
    s, t = u * WS - ix, v * HS - iy
    up = s >= t                                                   # 格子里的上三角 (a,b,d) / 下三角 (b,c,d)
    dirs = np.array([[sphere_dir(i, j) for i in range(WS + 1)] for j in range(HS + 1)])   # [iy][ix]
    A, B, C, Dd = dirs[iy, ix + 1], dirs[iy, ix], dirs[iy + 1, ix], dirs[iy + 1, ix + 1]
    la = np.where(up, s - t, 0)[..., None]; lb = np.where(up, 1 - s, 1 - t)[..., None]
    lc = np.where(up, 0, t - s)[..., None]; ld = np.where(up, t, s)[..., None]
    Dv = la * A + lb * B + lc * C + ld * Dd
    rgb = sky_color(Dv.reshape(-1, 3)).reshape(H, W, 3)
    return byte_image('SkyGradient', srgb8(rgb))

def dome():
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    V = [[bm.verts.new(bl(sphere_dir(ix, iy) * R)) for ix in range(WS + 1)] for iy in range(HS + 1)]
    def uv(ix, iy):
        off = 0.5 / WS if iy == 0 else -0.5 / WS if iy == HS else 0.0
        return (ix / WS + off, 1 - iy / HS)
    def tri(*ps):   # ps 是 three 的 (a,b,d) / (b,c,d) 顺序（面朝外）；反着建，面朝里，从里面看是正面
        f = bm.faces.new([V[iy][ix] for ix, iy in ps[::-1]])
        for lp, (ix, iy) in zip(f.loops, ps[::-1]): lp[uvl].uv = uv(ix, iy)
    for iy in range(HS):
        for ix in range(WS):
            a, b, c, d = (ix + 1, iy), (ix, iy), (ix, iy + 1), (ix + 1, iy + 1)
            if iy != 0: tri(a, b, d)
            if iy != HS - 1: tri(b, c, d)
    me = bpy.data.meshes.new('SkyDome'); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new('Sky'); m.use_nodes = True; m.use_backface_culling = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = sky_image()
    nt.links.new(tx.outputs['Color'], out.inputs['Surface'])   # 颜色直连输出 → 导出成 KHR_materials_unlit（不受光）
    me.materials.append(m)
    return link(bpy.data.objects.new('SkyDome', me))

# ---------- 月亮、星星 ----------
def moon():
    """月盘：以前的 CircleGeometry(16, 48)，面朝 three 的 +Z（网页每帧把它摆到相机前方月亮方向、转向相机）。"""
    bm = bmesh.new(); c = bm.verts.new((0, 0, 0))
    ring = [bm.verts.new((16 * math.cos(a), 0, 16 * math.sin(a))) for a in (2 * math.pi * k / 48 for k in range(48))]
    for k in range(48): bm.faces.new((c, ring[(k + 1) % 48], ring[k]))
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    if bm.faces[0].normal.y > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])   # 朝 Blender -Y = three +Z
    me = bpy.data.meshes.new('Moon'); bm.to_mesh(me); bm.free()
    m = mat('Moon', '#000000', 1.0); b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Emission Color'].default_value = (1.0, 2.9 / 3.2, 2.3 / 3.2, 1.0); b.inputs['Emission Strength'].default_value = 3.2   # 以前的 Color(3.2, 2.9, 2.3)
    me.materials.append(m)
    return link(bpy.data.objects.new('Moon', me))

def stars():
    rnd = Rnd(11); pts = []
    while len(pts) < 1600:
        p = np.array([rnd() * 2 - 1, rnd(), rnd() * 2 - 1])
        if np.linalg.norm(p) > 1 or p[1] < 0.06: continue
        pts.append(bl(p / np.linalg.norm(p) * 900))
    me = bpy.data.meshes.new('Stars'); me.from_pydata(pts, [], [])
    me.materials.append(mat('StarDot', '#d8e0ff', 1.0))
    ob = link(bpy.data.objects.new('Stars', me)); ob['points'] = True   # 散点，导出成 POINTS（build.py 里只给 env 开）
    return ob

# ---------- 水面 ----------
def water_normals(size=256):
    """可平铺的水面法线贴图（整数波数的正弦叠加），和以前网页里画的同一张。"""
    rnd = Rnd(3); waves = []
    for i in range(28):
        s = 2 + i * 0.7; kx = js_round((rnd() * 2 - 1) * s); ky = js_round((rnd() * 2 - 1) * s)
        if kx or ky: waves.append((kx, ky, rnd() * 6.283, 1 / math.hypot(kx, ky) ** 1.2))
    g = np.arange(size) / size; u, v = np.meshgrid(g, g)          # [j][i]：u = i/size，v = j/size（以前画布第 j 行）
    dx = np.zeros((size, size)); dy = np.zeros((size, size))
    for kx, ky, ph, a in waves:
        c = a * np.cos(6.283 * (kx * u + ky * v) + ph); dx += c * kx; dy += c * ky
    mx = max(np.abs(dx).max(), np.abs(dy).max())
    nx, ny = -dx / mx * 1.3, -dy / mx * 1.3; l = np.sqrt(nx * nx + ny * ny + 1)
    b = np.clip(np.rint(np.stack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, 1 / l * 0.5 + 0.5], -1) * 255), 0, 255)   # 画布的取整（四舍六入五成双）
    # 以前画布贴图 flipY：画布第 j 行在 v=1-j/size；glTF 贴图不翻转，PNG 第一行在 v=0。
    # Blender 像素第 0 行是 PNG 最后一行 → 第 j 行放画布第 j 行，网页里采到的就和以前一样
    return byte_image('WaterNormals', b / 255, 'Non-Color')

def water():
    """水面：3000 m 见方。网格立在 Blender 的 XZ 面里（three 的 XY 面、法线 +Z，Water 着色器要这样），物体转 -90° 放平。"""
    bm = bmesh.new(); h = 1500.0
    vs = [bm.verts.new(p) for p in ((-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h))]
    f = bm.faces.new(vs); bm.normal_update()
    if f.normal.y > 0: bmesh.ops.reverse_faces(bm, faces=[f])
    uvl = bm.loops.layers.uv.new('UVMap')
    for lp in f.loops: lp[uvl].uv = (lp.vert.co.x / (2 * h) + 0.5, lp.vert.co.z / (2 * h) + 0.5)
    me = bpy.data.meshes.new('WaterPlane'); bm.to_mesh(me); bm.free()
    m = mat('WaterNormals', '#06142a', 0.18, 0.6); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = water_normals()
    nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tx.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    me.materials.append(m)
    ob = link(bpy.data.objects.new('WaterPlane', me)); ob.rotation_euler = (-math.pi / 2, 0, 0)
    return ob

def build():
    return [dome(), moon(), stars(), water()]
