# 龙舟：船身（立体鳞片）、金边、龙颈龙头（元球雕出头骨与下颌）、龙尾、堂鼓、尾旗，以及桨手/鼓手/舵手的座位空物体。
# 队伍颜色靠材质名在网页里换：TeamHull（带鳞纹）、TeamMain（纯色）、TeamDark（船内）、FlagMat（尾旗）。
import bpy, bmesh, math
from mathutils import Vector
from lib import *
from detail import Parts, lantern   # 船头那对小灯笼和 env 的灯笼同一套（blender/detail.py）

L = 12.0  # 船长
SEATS_X = [-3.3, -1.6, 0.1, 1.8]

def half_beam(u): return 0.66 * max(0.03, math.sin(math.pi * u)) ** 0.55
def depth(u): return 0.08 + 0.46 * max(0.0, math.sin(math.pi * u)) ** 0.4
def top_z(u): return 0.34 + 0.46 * abs(2 * u - 1) ** 4
def u_of(x): return (x + L / 2) / L
SEAT_Z, SOLE = 0.22, -0.235      # 坐面高；外侧脚踩的踏板相对坐面（和 figures.FLOOR 一致）
def inner_wall_y(x, z, wall=0.04):
    u = u_of(x); d = depth(u) - wall; s = max(0.0, min(1.0, (top_z(u) - z) / d)) ** (1 / 0.75)
    return (half_beam(u) - wall) * math.sqrt(1 - s * s)
def seat_y(x, half_hip=0.19):
    """桨手坐在外侧、臀部贴着船舷内壁（在髋高处量内壁，减去半个臀宽）；
    但外侧脚往前蹬（坐面前 0.5–0.76 m、比坐线靠里 3 cm、半脚宽 4.5 cm），船头船尾收窄处脚不能穿出船壳，取两者里小的。"""
    hip = inner_wall_y(x, SEAT_Z + 0.1) - half_hip
    foot = min(inner_wall_y(x + dx, SEAT_Z + SOLE) for dx in (0.5, 0.63, 0.76)) - 0.01 - 0.045 + 0.03
    return min(hip, foot)
def section_pt(u, th):
    w, d, zt = half_beam(u), depth(u), top_z(u)
    s = math.sin(th)
    return Vector((u * L - L / 2, w * math.cos(th), zt - d * (abs(s) ** 0.75)))

def scale_rows(name, surface, rows, columns, height, material, parent, coll):
    """Staggered shields. Surface coordinates run toward the tail and across the skin."""
    bm = bmesh.new()
    # Root sinks into the skin. A convex crown rises to a bevel at the free edge.
    outline = [(-.72, 0), (-.36, -.49), (.24, -.56), (.61, -.36),
               (.88, 0), (.61, .36), (.24, .56), (-.36, .49)]
    for row in range(rows):
        for col in range(columns):
            x = col + .25 + .5 * (row % 2)
            def point(dx, dy, relief):
                p, normal, taper = surface((x + dx) / columns, (row + .5 + dy) / rows)
                return bm.verts.new(p + normal * (height * relief * taper))
            center = point(.24, 0, 1.1)
            rim = [point(dx * .86, dy * .86, .61 + .46 * dx) for dx, dy in outline]
            base = [point(dx, dy, -.22) for dx, dy in outline]
            for i in range(len(outline)):
                bm.faces.new((center, rim[i-1], rim[i]))
                bm.faces.new((rim[i-1], base[i-1], base[i], rim[i]))
            bm.faces.new(base[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mesh_obj(name, bm, material, parent, sharp=55, coll=coll)


def tube_scales(name, points, radii, columns, reverse, material, parent, coll):
    path = catmull(points, 8)
    widths = lerp_list(radii, len(path))
    def surface(t, v):
        f = (.02 + .96 * (1 - t if reverse else t)) * (len(path) - 1)
        i = min(len(path) - 2, max(0, math.floor(f)))
        p = path[i].lerp(path[i+1], f-i)
        tangent = path[i+1] - path[i]
        a = math.tau * v
        normal = Vector((-tangent.z, 0, tangent.x)).normalized() * math.cos(a)
        normal.y = math.sin(a)
        r = widths[i] + (widths[i+1] - widths[i]) * (f-i)
        return p + normal * r, normal, min(1.2, r / .18)
    scale_rows(name, surface, 12, columns, .028, material, parent, coll)


def hull_maps(size=1024):
    """鳞片：灰度底色（网页里乘队色）+ 由鳞片高度场算出的法线贴图，叠一点木纹。结果缓存在 tex/cache。"""
    import numpy as np, os
    out_d, out_n = os.path.join(CACHE, 'hull_diff.jpg'), os.path.join(CACHE, 'hull_nor.png')
    if os.path.exists(out_d) and os.path.exists(out_n): return out_d, out_n
    os.makedirs(CACHE, exist_ok=True)
    u = (np.arange(size) + 0.5) / size; U, Vv = np.meshgrid(u, u); S = 4
    best = np.full(U.shape, 9.0)
    for dy in (0, 1):
        row = np.floor(Vv * S) - dy; off = np.where(row % 2 == 1, 0.5, 0.0); cx = np.floor(U * S + off) - off + 0.5
        for ddx in (-1, 0, 1):
            d = np.hypot(U * S - (cx + ddx), Vv * S - row) / 0.62
            best = np.where((Vv * S >= row) & (d < 1) & (d < best), d, best)
    inside = best < 1
    h = np.where(inside, np.sqrt(np.clip(1 - best ** 2, 0, 1)) * 0.6 + (1 - best) * 0.4, 0.0)
    h *= np.clip((1 - best) / 0.08, 0, 1) * inside
    def load(path):
        im = bpy.data.images.load(path); w, hh = im.size; a = np.empty(w * hh * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
        a = a.reshape(hh, w, 4)
        if w != size: idx = (np.arange(size) * w // size); a = a[idx][:, idx]
        return a
    wd = load(os.path.join(TEX, 'brown_planks_05_diff.jpg')); wl = wd[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32); wl = wl / wl.mean()
    wn = load(os.path.join(TEX, 'brown_planks_05_nor.jpg'))[..., :3] * 2 - 1
    g = np.where(inside, 0.8 + 0.2 * (1 - best) ** 0.5, 0.42); g = np.where(inside & (best > 0.86), 0.3, g)
    g = np.clip(g * (0.88 + 0.12 * wl), 0, 1)
    k = 3.0
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy_ = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-dx + wn[..., 0] * 0.35, -dy_ + wn[..., 1] * 0.35, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    def save(path, rgb, fmt):
        im = bpy.data.images.new('tmp', size, size); px = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), np.float32)], -1)
        im.pixels.foreach_set(px.astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = fmt; im.save(quality=92); bpy.data.images.remove(im)
    save(out_d, np.repeat(g[..., None], 3, -1), 'JPEG'); save(out_n, n * 0.5 + 0.5, 'PNG')
    return out_d, out_n

def scale_texture():
    # 鱼鳞：每格底部为圆心的半圆，边缘一道深线；白色部分在网页里乘上队伍颜色
    def fn(u, v):
        best = 1.0
        for dy in (0, 1):
            row = math.floor(v * 4) - dy
            off = 0.5 if row % 2 else 0.0
            cx = math.floor(u * 4 + off) - off + 0.5
            for ddx in (-1, 0, 1):
                x = cx + ddx; d = math.hypot(u * 4 - x, v * 4 - row)
                if d < 0.62 and v * 4 >= row: best = min(best, d / 0.62)
        if best >= 1.0: g = 0.55
        elif best > 0.86: g = 0.32
        else: g = 0.72 + 0.28 * (best / 0.86) ** 2
        return (g, g, g, 1.0)
    return image_from_fn('scales', 128, 128, fn)

FLOOR_Z = -0.04   # 铺板顶面（桨手外侧脚的踏板就放在板上）
def floor_boards(M, root, coll):
    xs = [x / 20 for x in range(-110, 111)]
    span = [x for x in xs if inner_wall_y(x, FLOOR_Z) > 0.1]
    x0, x1 = span[0], span[-1]
    n = 5; gap = 0.012
    for i in range(n):   # 每条板占内宽的一份（宽度按船身收窄），两头随内壁收成尖
        a, b = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
        rings = []
        for k in range(41):
            x = x0 + (x1 - x0) * k / 40; w = inner_wall_y(x, FLOOR_Z) - 0.004
            ya, yb = a * w + gap / 2, b * w - gap / 2
            rings.append([Vector((x, ya, FLOOR_Z - 0.022)), Vector((x, yb, FLOOR_Z - 0.022)), Vector((x, yb, FLOOR_Z)), Vector((x, ya, FLOOR_Z))])
        bm = bmesh.new(); bm_loft(bm, rings, closed=True, cap0=True, cap1=True, uv_scale=(8, 1)); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh_obj(f'FloorBoard{i}', bm, M['wood'], root, sharp=30, coll=coll)
    # 肋骨：在每条坐板之间，从船底（或铺板）顺着内壁弯到舷边
    for x in [k * 0.42 for k in range(-11, 12)]:
        u = u_of(x); zt = top_z(u) - 0.03; zb = max(FLOOR_Z, zt - (depth(u) - 0.04) + 0.01)
        if zt - zb < 0.08: continue
        for sg in (1, -1):
            pts = [Vector((x, sg * (inner_wall_y(x, z) - 0.012), z)) for z in [zb + (zt - zb) * j / 8 for j in range(9)]]
            tube(f'Rib{x:.2f}{sg}', pts, 0.016, 0.014, M['wood'], sides=5, n=1, parent=root, squash=(1, 0.55), coll=coll)
    # 龙骨盖板：中线上一条深色压条
    box('Keelson', (x1 - x0, 0.05, 0.012), ((x0 + x1) / 2, 0, FLOOR_Z + 0.006), M['dark'], root, coll=coll)

CRATE = dict(x0=-4.52, x1=-3.46, w=0.38, z0=0.12, z1=0.36)   # 舵手脚前的木箱（船身坐标）：比赛时马达就收在里面
def crate(M, root, coll):
    c = CRATE; L = c['x1'] - c['x0']; cx = (c['x0'] + c['x1']) / 2; H = c['z1'] - c['z0']; t = 0.022
    box('CrateBottom', (L, c['w'], t), (cx, 0, c['z0'] + t / 2), M['wood'], root, coll=coll)
    for sg in (1, -1):
        box('CrateSide', (L, t, H), (cx, sg * (c['w'] / 2 - t / 2), c['z0'] + H / 2), M['wood'], root, bevel=0.004, coll=coll)
        box('CrateEnd', (t, c['w'], H), (cx + sg * (L / 2 - t / 2), 0, c['z0'] + H / 2), M['wood'], root, bevel=0.004, coll=coll)
        for k in (0.3, 0.7):   # 铁箍（只包在箱子外面）
            box('CrateBand', (0.03, 0.006, H + 0.004), (c['x0'] + L * k, sg * (c['w'] / 2 + 0.003), c['z0'] + H / 2), M['black'], root, coll=coll)
    for k in range(3):   # 箱底的稻草
        sphere('Straw', 0.11, (c['x0'] + L * (0.2 + 0.3 * k), 0.03 * (k - 1), c['z0'] + 0.04), M['straw'], root, scale=(1.6, 1.1, 0.35), seg=8, rings=5, coll=coll)

def dragon_eye(name, c, r, fwd, M, parent, coll=None, seg=40):
    """龙眼：以视线为极轴的球。金色虹膜（发光，靠瞳孔一圈更亮）、深色外缘、淡金色眼白；一道竖着的黑瞳孔贴在表面上，左上一点眼神光。
    以前是一整个发光的球，瞳孔在球里面看不见，夜里只看得到一团光。"""
    c = Vector(c); fwd = Vector(fwd).normalized(); s1 = Vector((0, 0, 1)).cross(fwd).normalized(); s2 = fwd.cross(s1)   # s2 朝上
    TH = [0, 8, 16, 24, 32, 40, 44, 48, 56, 70, 90, 115, 140, 160, 180]
    band = lambda m: 1 if m < 18 else 0 if m < 40 else 2 if m < 47 else 3     # 材质：0 虹膜 1 内圈 2 外缘 3 眼白 4 瞳孔 5 眼神光
    bm = bmesh.new(); rings = []
    for th in TH:
        t = math.radians(th)
        if th in (0, 180): rings.append([bm.verts.new(c + fwd * (r if th == 0 else -r))])
        else: rings.append([bm.verts.new(c + (fwd * math.cos(t) + (s1 * math.cos(a) + s2 * math.sin(a)) * math.sin(t)) * r) for a in [2 * math.pi * k / seg for k in range(seg)]])
    def face(vs, mi, out):
        f = bm.faces.new(vs); f.material_index = mi; f.normal_update()
        if f.normal.dot(out) < 0: f.normal_flip()
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]; mi = band((TH[i] + TH[i + 1]) / 2)
        for k in range(seg):
            vs = (A[0], B[k], B[(k + 1) % seg]) if len(A) == 1 else (A[k], B[0], A[(k + 1) % seg]) if len(B) == 1 else (A[k], B[k], B[(k + 1) % seg], A[(k + 1) % seg])
            face(vs, mi, sum((v.co for v in vs), Vector()) / len(vs) - c)
    rows, cols = 14, 4                              # 竖瞳：上下尖、中间宽，贴着球面浮 0.6 mm
    grid = [[bm.verts.new(c + (fwd + s2 * (v * 0.8) + s1 * (u * 0.085 * max(0.03, math.sqrt(1 - v * v)))).normalized() * (r + 0.0006))   # 细长的竖瞳（凶）
             for u in [-1 + 2 * j / cols for j in range(cols + 1)]] for v in [-1 + 2 * i / rows for i in range(rows + 1)]]
    for i in range(rows):
        for j in range(cols):
            vs = (grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]); face(vs, 4, sum((v.co for v in vs), Vector()) / 4 - c)
    dl = (s2 * 0.85 + s1 * 0.5).normalized(); t = math.radians(15); n0 = (fwd * math.cos(t) + dl * math.sin(t)).normalized()
    a1 = n0.cross(fwd).normalized(); a2 = n0.cross(a1); p0 = c + n0 * (r + 0.0009)
    face([bm.verts.new(p0 + (a1 * math.cos(2 * math.pi * k / 10) + a2 * math.sin(2 * math.pi * k / 10)) * 0.0065) for k in range(10)], 5, n0)
    return mesh_obj(name, bm, [M['eye'], M['eyein'], M['eyerim'], M['sclera'], M['black'], M['catch']], parent, sharp=0, coll=coll)

def eye_lid(name, c, r, axis, k, mat_, parent, coll=None, seg=32, rings=8, ro=1.07, ri=1.01):
    """眼睑：以 axis 为极轴的一块球壳（外 ro·r、内 ri·r），盖住眼球上 方向·axis > k 的那部分，边上一圈圆角。
    axis 往龙嘴那边歪，眼睑就是前低后高：眼睛前角被压窄，看着像皱着眉、瞪着人。"""
    c = Vector(c); axis = Vector(axis).normalized(); a1 = axis.orthogonal().normalized(); a2 = axis.cross(a1)
    tmax, ro, ri = math.acos(k), r * ro, r * ri
    bm = bmesh.new()
    def ring(rad, th): return [bm.verts.new(c + (axis * math.cos(th) + (a1 * math.cos(p) + a2 * math.sin(p)) * math.sin(th)) * rad) for p in [2 * math.pi * j / seg for j in range(seg)]]
    po, pi_ = bm.verts.new(c + axis * ro), bm.verts.new(c + axis * ri)
    outer = [ring(ro, tmax * (i + 1) / rings) for i in range(rings)]
    rim = ring((ro + ri) / 2, tmax + 0.6 * (ro - ri) / r)                      # 圆角：边上鼓出去一点
    inner = [ring(ri, tmax * (i + 1) / rings) for i in range(rings)]
    for j in range(seg):
        j2 = (j + 1) % seg
        bm.faces.new((po, outer[0][j], outer[0][j2])); bm.faces.new((pi_, inner[0][j2], inner[0][j]))
        for A, B in zip(outer, outer[1:]): bm.faces.new((A[j], B[j], B[j2], A[j2]))
        for A, B in zip(inner, inner[1:]): bm.faces.new((A[j2], B[j2], B[j], A[j]))
        bm.faces.new((outer[-1][j], rim[j], rim[j2], outer[-1][j2])); bm.faces.new((rim[j], inner[-1][j], inner[-1][j2], rim[j2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, mat_, parent, sharp=0, coll=coll)

def fierce_eye(sd_, c, r, fwd, M, head, coll=None):
    """一只凶一点的龙眼：眼球（dragon_eye）＋ 前低后高的上眼睑（眼睛上沿是一道往龙嘴斜下去的直线，像皱眉瞪人），边上一道金线，
    金线到了后上角往后上方甩成火苗眉；下眼睑只削掉一点前下角。眼睛的切平面坐标：u 朝龙嘴、v 朝上、w 朝外（视线）。"""
    c = Vector(c); fwd = Vector(fwd).normalized()
    front = Vector((1, 0, 0)); front = (front - fwd * front.dot(fwd)).normalized()   # 眼球面上「朝龙嘴」的方向
    up = fwd.cross(front).normalized()
    if up.z < 0: up = -up
    dragon_eye('Eye' + sd_, c, r, fwd, M, head, coll=coll)
    TU, KU = math.radians(42), 0.38      # 上眼睑：往前歪 42°，盖到离眼心 0.38r（眼心上方 0.51r，前角压到眼心下面）
    eye_lid('EyeLidU' + sd_, c, r, up * math.cos(TU) + front * math.sin(TU), KU, M['scale'], head, coll=coll)
    eye_lid('EyeLidD' + sd_, c, r, -up * math.cos(math.radians(20)) + front * math.sin(math.radians(20)), 0.66, M['scale'], head, coll=coll)
    at = lambda u, v, w, k=1.0: c + (front * u + up * v + fwd * w) * r * k
    on_sphere = lambda u, v, k: at(u, v, math.sqrt(max(0.0, 1 - u * u - v * v)), k)
    lid_v = lambda u: (KU - u * math.sin(TU)) / math.cos(TU)                       # 上眼睑边在切平面里是一条直线
    rim = [on_sphere(u, lid_v(u), 1.075) for u in [0.82 - 1.22 * i / 10 for i in range(11)]]   # 从前角（u 0.82）到后上角（u -0.4）
    tube('LidRim' + sd_, rim, 0.0085, 0.0085, M['gold'], sides=6, n=2, parent=head, coll=coll)
    b0 = rim[-1]
    # 火苗眉：粗、扁，贴着头往后上方甩，两道小火舌往上翘
    tube('Brow' + sd_, [b0, at(-0.7, 1.08, 0.62), at(-1.2, 1.28, 0.55), at(-1.75, 1.38, 0.42), at(-2.25, 1.5, 0.3)],
         0.03, 0.003, M['gold'], sides=8, n=5, parent=head, rmid=0.026, squash=(1, 0.42), up_hint=tuple(fwd), coll=coll)
    tube('BrowTine' + sd_, [at(-0.95, 1.2, 0.6), at(-1.2, 1.62, 0.55), at(-1.1, 1.98, 0.45)], 0.016, 0.002, M['gold'], sides=6, n=4, parent=head, squash=(1, 0.45), up_hint=tuple(fwd), coll=coll)
    tube('BrowTine2' + sd_, [at(-1.55, 1.36, 0.5), at(-1.85, 1.72, 0.45), at(-1.8, 2.02, 0.36)], 0.013, 0.002, M['gold'], sides=6, n=4, parent=head, squash=(1, 0.45), up_hint=tuple(fwd), coll=coll)

def flag_mat(team, W=512, H=344):
    """尾旗：队色底、金边、队名一个字（标题字体）。比例同旧版网页画布 256×172（金边 strokeRect(8,8,240,156) 线宽 10，字号 128、中心在 (128, 92)），这里画两倍大。"""
    T = teams()[team]; k = W / 256; c = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    S = 4; yy, xx = (np.mgrid[0:H * S, 0:W * S] + 0.5) / S / k                       # 旧画布坐标
    ring = ((xx >= 3) & (xx <= 253) & (yy >= 3) & (yy <= 169)) & ~((xx > 13) & (xx < 243) & (yy > 13) & (yy < 159))
    ring = ring.reshape(H, S, W, S).mean((1, 3))[..., None]
    # 旧画布 128px 字（textBaseline middle 在 y=92）在 Chromium 里量出的字墨：高 123 px、中心 (128, 96)。
    # Blender 的字号按字体的「上伸 + 下伸」算，比 CSS 的 em 小：这款字要 ×1.316 才是同样大
    txt = text_cover(T['short'], W, H, 128 * k, 96 * k, 128 * 1.316 * k)[..., None]
    rgb = c(T['color']) * np.ones((H, W, 3), np.float32)
    rgb = rgb * (1 - ring) + c('#ffd27a') * ring; rgb = rgb * (1 - txt) + c('#fff4dc') * txt
    m = mat(f'FlagMat{team}', '#ffffff', 0.8, image=image_rgb(f'Flag{team}', rgb), ds=True)
    return m

def flame(name, pts, width, colors, parent, coll):
    """厚薄渐变的彩绘火焰纹。沿曲线分色，背棱迎光。"""
    path = catmull(pts, 5)
    bm = bmesh.new()
    radii = lerp_list([.62*width, width, .77*width, .5*width, .028*width],len(path))
    sweep(bm,path,radii,sides=10,squash=(.39,1),up_hint=(0,1,0))
    for i, face in enumerate(bm.faces):
        row = i // 10
        if row >= len(path)-1:
            face.material_index = 0 if i%10 == 0 else 2
        else:
            t = (row+.5)/(len(path)-1)
            face.material_index = 0 if t < .28 else 1 if t < .72 else 2
    return mesh_obj(name,bm,colors,parent,sharp=0,coll=coll)


def belly(name, pts, widths, M, parent, coll):
    """沿龙颈腹侧排弧形釉片，片根埋入鳞下，边缘包金。"""
    path = catmull(pts,8)
    radius = lerp_list(widths,len(path))
    def ring(t, inset):
        f = t*(len(path)-1)
        i = int(f)
        p = path[i].lerp(path[i+1],f-i)
        axis = (path[i+1]-path[i]).normalized()
        out = Vector((axis.z,0,-axis.x))
        r = radius[i] + (radius[i+1]-radius[i])*(f-i)
        vs = []
        for j in range(11):
            u = j/5-1
            n = out*math.cos(1.07*u) + Vector((0,math.sin(1.07*u),0))
            vs.append(p + n*(r + (.044-inset-.024*u**6)*r/.24) - axis*(.14*r*(1-u*u)))
        return vs
    bm = bmesh.new()
    for k in range(17):
        t = .08+.049*k
        rings = [ring(t+dt,gap) for dt,gap in ((0,.032),(.006,.004),(.022,0),(.046,.005),(.05,.034))]
        bm_loft(bm,rings,closed=False)
    for i,f in enumerate(bm.faces):
        f.material_index = 2 if i%40 < 10 else int((i//40)%4 == 2)
    bmesh.ops.reverse_faces(bm,faces=bm.faces[:])
    ob = mesh_obj(name,bm,[M['ivory'],M['silk'],M['gold']],parent,sharp=42,coll=coll)
    solidify(ob,.008)


def build(coll=None):
    hd, hn = hull_maps()
    M = dict(
        hull=mat('TeamHull', '#db3823', 0.32), scale=tex_mat('TeamScale', None, tile=0.32, rough=0.35, diff=hd, nor=hn, nstr=1.2), main=mat('TeamMain', '#c8321f', 0.4),
        dark=tex_mat('TeamDark', 'dark_wooden_planks', tile=1.2, rough=0.7),
        gold=mat('Gold', '#e2b45a', 0.32, 0.85), wood=tex_mat('Wood', 'fine_grained_wood', tile=0.8, tint='#b08a62', rough=0.6), drum=tex_mat('DrumRed', 'fine_grained_wood', tile=0.6, tint='#d04030', gain=1.1, rough=0.32, nstr=0.4),
        skin=tex_mat('DrumSkin', 'rough_linen', tile=0.5, tint='#f0dcae', sat=0.0, gain=1.15, rough=0.8, nstr=0.6), ivory=mat('Ivory', '#f2e6c8', 0.4), mouth=mat('Mouth', '#5c0f12', 0.6),
        eye=mat('DragonIris', '#ff4a10', 0.25, emit='#ff3c0c', strength=1.7), eyein=mat('DragonIrisIn', '#ffb028', 0.25, emit='#ffa020', strength=2.1),   # 火一样的橙红虹膜、亮黄内圈（凶）
        eyerim=mat('DragonEyeRim', '#3a1606', 0.3), sclera=mat('DragonSclera', '#e2b54e', 0.25), catch=mat('DragonEyeCatch', '#ffffff', 0.2, emit='#fff6e8', strength=2.0),
        black=mat('Black', '#111421', 0.3),
        jade=mat('PeacockGlaze', '#138b8b', .24, .16), blue=mat('CobaltGlaze', '#184377', .26, .13),
        red=mat('CinnabarGlaze', '#e83820', .28, .1), amber=mat('AmberGlaze','#ff9929',.25,.21),
        straw=mat('CrateStraw', '#b8975a', 0.9),
        silk=mat('SilkRed', '#d42a1e', 0.45), board=mat('Board', '#2a1610', 0.45), rope=mat('Rope', '#b02a1a', 0.8),
    )
    root = empty('Boat', coll=coll)
    fire = [M['mouth'],M['red'],M['amber']]
    water = [M['black'],M['blue'],M['jade']]

    # ---- 船身 ----
    N, K = 56, 16
    rings = []
    for i in range(N + 1):
        u = 0.004 + 0.992 * i / N
        rings.append([section_pt(u, math.pi * j / K) for j in range(K + 1)])
    bm = bmesh.new(); bm_loft(bm, rings, closed=False, uv_scale=(40, 5))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mid = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((0, 0, -0.3))).length)
    if mid.normal.z > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    hull = mesh_obj('Hull', bm, [M['main'], M['dark'], M['gold']], root, sharp=0, coll=coll)
    sd = hull.modifiers.new('sol', 'SOLIDIFY'); sd.thickness = 0.04; sd.offset = -1; sd.material_offset = 1; sd.material_offset_rim = 2
    apply_mods(hull)

    for side in (1, -1):
        def flank(t, v):
            u = .933 - .866 * t
            angle = .22 + 1.32 * v
            th = angle if side == 1 else math.pi - angle
            p = section_pt(u, th)
            du = section_pt(u + .001, th) - p
            dv = section_pt(u, th + .001) - p
            return p, du.cross(dv).normalized(), depth(u) / .54
        scale_rows(f'Flank{side}', flank, 6, 66, .032, M['hull'], root, coll)

    # 金线腰带（两舷）
    for side, (a, b) in (('L', (0.05, 0.2)), ('R', (math.pi - 0.05, math.pi - 0.2))):
        rr = []
        for i in range(3, N - 2):
            u = 0.004 + 0.992 * i / N
            p0, p1 = section_pt(u, a), section_pt(u, b); o = Vector((0, 0.012 if side == 'L' else -0.012, 0))
            rr.append([p0 + o, p1 + o])
        bm = bmesh.new(); bm_loft(bm, rr, closed=False)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        f0 = bm.faces[len(bm.faces) // 2]
        if (f0.normal.y > 0) != (side == 'L'): bmesh.ops.reverse_faces(bm, faces=bm.faces)
        mesh_obj('Stripe' + side, bm, M['gold'], root, sharp=0, coll=coll)
        # 舷边圆木
        tube('Rail' + side, [section_pt(0.03 + 0.94 * k / 20, 0 if side == 'L' else math.pi) + Vector((0, 0, 0.02)) for k in range(21)], 0.035, 0.035, M['gold'], sides=6, n=3, parent=root, coll=coll)

        # 青瓷与朱漆相间的回卷水纹嵌在金边下方，留出桨杆的通道。
        for k in range(19):
            pts = []
            for j in range(19):
                t = j/18
                u = .067 + .866*(k+t)/19
                angle = .114 + .038*math.sin(math.tau*t)
                q = section_pt(u,angle if side=='L' else math.pi-angle)
                pts.append(q+Vector((0,.018 if side=='L' else -.018,0)))
            tube('WaveInlay',pts,.013,.013,M['blue'],sides=6,n=1,parent=root,coll=coll)
    # 船底：铺板（几条纵向长板，板间留缝）+ 一道道肋骨顺着内壁弯到船舷
    floor_boards(M, root, coll)
    # 坐板
    for i, x in enumerate(SEATS_X):
        w = half_beam(u_of(x)) * 1.85
        box(f'Thwart{i}', (0.26, w, 0.05), (x, 0, 0.2), M['wood'], root, bevel=0.01, coll=coll)
    box('DrummerThwart', (0.3, half_beam(u_of(4.25)) * 1.7, 0.05), (4.25, 0, 0.26), M['wood'], root, coll=coll)

    # ---- 龙颈 ----
    neck_pts = [(5.0, 0, 0.42), (5.7, 0, 0.8), (6.12, 0, 1.32), (6.26, 0, 1.82), (6.5, 0, 2.14)]
    tube('Neck', neck_pts, 0.27, 0.15, M['main'], sides=14, n=8, parent=root, rmid=0.19, coll=coll, uv_scale=(9, 3))
    tube_scales('NeckScales', neck_pts, (.27, .19, .15), 23, True, M['hull'], root, coll)
    belly('Gorget',neck_pts,(.27,.19,.15),M,root,coll)
    npath = catmull(neck_pts, 8)
    for k, t in enumerate([0.18, 0.3, 0.42, 0.54, 0.66, 0.78, 0.88]):
        i = int(t * (len(npath) - 1)); p = npath[i]; T = (npath[min(i + 1, len(npath) - 1)] - npath[max(i - 1, 0)]).normalized()
        n = Vector((-T.z, 0, T.x)); r = 0.27 + (0.15 - 0.27) * t
        b = p + n*(r*.72)
        flame('SpineFin', [b, b+n*.16-T*.02, b+n*.28-T*.13, b+n*.33-T*.26], .076, water, root, coll)

    # ---- 龙头（元球：阈值 0.3 时可见半径约为 0.67×半径）----
    head = empty('DragonHead', (6.7, 0, 2.3), root, rot=(0, math.radians(8), 0), coll=coll)
    E = 'ELLIPSOID'
    skull = metaball_mesh('Skull', [
        (E, (0, 0, 0.08), 0.45, (1.0, 0.86, 0.8), None, False),
        (E, (0.47, 0, 0.018), 0.62, (1.0, 0.46, 0.34), (0, -0.08, 0), False),
        (E, (0.825, 0, 0.096), 0.248, (0.92, 1.23, 0.89), None, False),
        (E, (0.2, 0.15, 0.25), 0.25, (1.0, 0.48, 0.42), (0, 0, 0.3), False),
        (E, (0.2, -0.15, 0.25), 0.25, (1.0, 0.48, 0.42), (0, 0, -0.3), False),
        ('BALL', (0.02, 0.21, -0.06), 0.2, (1, 1, 1), None, False),
        ('BALL', (0.02, -0.21, -0.06), 0.2, (1, 1, 1), None, False),
        (E, (-0.18, 0, -0.08), 0.32, (1.0, 0.7, 0.7), None, False),
    ], M['hull'], resolution=0.015, threshold=0.3, parent=head, coll=coll)
    decimate(skull, 0.6)
    jaw = metaball_mesh('Jaw', [
        (E, (0.41, 0, -0.285), 0.61, (1.0, 0.43, 0.22), (0, 0.3, 0), False),
        ('BALL', (.13, 0, -.17), .235, (1,1,1), None, False),
        ('BALL', (0.76, 0, -0.4), 0.14, (1, 1, 1), None, False),
    ], M['hull'], resolution=0.015, threshold=0.3, parent=head, coll=coll)
    decimate(jaw, 0.6)
    sphere('MouthInside', 1, (0.48, 0, -0.17), M['mouth'], head, scale=(0.32, 0.093, 0.06), coll=coll)
    for s in (1, -1):
        sd_ = 'L' if s > 0 else 'R'
        fierce_eye(sd_, (0.27, 0.195 * s, 0.15), 0.078, (0.5, 0.85 * s, 0.1), M, head, coll=coll)
        tube('Horn' + sd_, [(-0.05, 0.12 * s, 0.23), (-0.35, 0.2 * s, 0.56), (-0.7, 0.27 * s, 0.7), (-1.0, 0.25 * s, 0.64)], 0.055, 0.008, M['ivory'], sides=8, n=6, parent=head, coll=coll)
        tube('HornTine' + sd_, [(-0.45, 0.22 * s, 0.6), (-0.5, 0.28 * s, 0.76), (-0.44, 0.31 * s, 0.86)], 0.03, 0.006, M['ivory'], sides=6, parent=head, coll=coll)
        # 鼻翼、鼻孔、唇边和卷须。两颊的釉瓣从下颌、耳后交替伸出。
        sphere('NoseWing',.09,(.839,.142*s,.124),M['red'],head,scale=(1.2,.83,1),coll=coll)
        sphere('Nostril',.061,(.867,.194*s,.146),M['black'],head,scale=(1,.36,.71),coll=coll)
        tube('Muzzle',[(.14,.188*s,-.048),(.39,.182*s,-.048),(.69,.164*s,-.042),(.84,.15*s,-.022),(.94,.086*s,.038)],
             .038,.024,M['ivory'],parent=head,coll=coll)
        tube('Lip',[(.14,.19*s,-.072),(.4,.178*s,-.081),(.7,.155*s,-.073),(.88,.118*s,-.031),(.95,.048*s,.026)],
             .022,.009,M['red'],parent=head,coll=coll)
        tube('JawRim',[(.12,.147*s,-.128),(.31,.169*s,-.189),(.55,.15*s,-.273),(.74,.105*s,-.33),(.82,.03*s,-.33)],
             .028,.014,M['ivory'],parent=head,coll=coll)
        tube('Whisker',[(.877,.138*s,.073),(.99,.296*s,.16),(1.07,.444*s,.35),
             (1.26,.52*s,.436),(1.36,.49*s,.526),(1.29,.43*s,.621)],
             .019,.0025,M['mouth'],sides=9,parent=head,coll=coll)
        tube('Ear', [(-.08,.162*s,.084),(-.284,.321*s,.213),(-.415,.34*s,.345)], .085,.005,
             M['black'],parent=head,squash=(.4,1),up_hint=(0,1,0),coll=coll)
        for j in range(7):
            u = j/6
            p = Vector((.16-.31*u,s*(.218+.055*math.sin(u*math.pi)),-.112+.248*u))
            flame('Cheek', [p, p+Vector((-.126,.054*s,-.072+.08*u)),
                  p+Vector((-.218,.091*s,-.104+.14*u)),p+Vector((-.34,.101*s,-.042+.14*u))],
                  .042, [M['jade'],M['blue'],M['ivory']],head,coll)
        for j in range(6):
            u = j/5
            p = Vector((-.09-.053*u, s*(.143+.018*j), .22-.071*j))
            ln = .77+.25*math.sin(u*math.pi)
            flame('Mane',[p,p+Vector((-.21,s*.09,.125-.22*u)),
                   p+Vector((-.54*ln,s*.17,.155-.42*u)),
                   p+Vector((-.79*ln,s*.2,.09-.43*u)),
                   p+Vector((-ln,s*.23,.215-.52*u))],.063,fire,head,coll)
        cyl('Fang' + sd_, 0.03, 0.15, (0.79, 0.112 * s, -0.113), M['ivory'], head, sides=8, r2=0.003, rot=(math.pi, 0.12, 0), coll=coll)
        cyl('LowFang' + sd_, 0.025, 0.1, (0.72, 0.09 * s, -0.299), M['ivory'], head, sides=8, r2=0.003, rot=(0, -0.2, 0), coll=coll)
    for k in range(5):
        x = 0.34 + k * 0.09
        for s in (1, -1):
            cyl(f'Tooth{k}{s}', 0.016, 0.06, (x, 0.131 * s, -0.094), M['ivory'], head, sides=6, r2=0.002, rot=(math.pi, 0, 0), coll=coll)
    tube('Tongue', [(0.2, 0, -0.22), (0.55, 0, -0.27), (0.88, 0, -0.26), (1.02, 0, -0.15)], 0.045, 0.012, M['mouth'], sides=8, parent=head, squash=(1, 0.45), coll=coll)
    for k in range(-3,4):
        dy=.027*k
        b=Vector((.71-.022*abs(k),dy,-.384))
        flame('Beard',[b,b+Vector((-.052,dy,-.16)),b+Vector((-.16,dy,-.215)),
                       b+Vector((-.312,dy,-.22)),b+Vector((-.46,dy,-.31+.027*abs(k)))],.037,
              [M['jade'],M['blue'],M['ivory']],head,coll)

    # ---- 龙尾 ----
    tail_pts = [(-5.0, 0, 0.42), (-5.8, 0, 0.72), (-6.35, 0, 1.25), (-6.5, 0, 1.9), (-6.28, 0, 2.38), (-5.9, 0, 2.48), (-5.68, 0, 2.25), (-5.82, 0, 2.06)]
    tube('Tail', tail_pts, 0.3, 0.05, M['main'], sides=12, n=8, parent=root, rmid=0.2, coll=coll, uv_scale=(10, 3))
    tube_scales('TailScales', tail_pts, (.30, .20, .05), 36, False, M['hull'], root, coll)
    # 扇尾从卷尾外弧扎根，尖端朝外翻卷。与旗杆和舵手操作范围分开。
    path = catmull(tail_pts,8)
    for j in range(11):
        p = path[13+3*j]
        a = math.radians(-29+12.2*j)
        d = Vector((-math.cos(a),0,math.sin(a)))
        t = Vector((math.sin(a),0,math.cos(a)))
        length = .58+.44*math.sin(j*math.pi/10)
        flame('TailFan',[p,p+d*.26,p+d*(.53*length)+t*.104,
              p+d*(.81*length)+t*.055,p+d*length+t*.16],.099,fire,root,coll)
        for side in (-1,1):
            y = Vector((0,side*.16,0))
            flame('TailFin',[p,p+d*.19+y,p+d*.32+y*1.2+t*.14,p+d*.44+y*1.27+t*.28],
                  .054,water,root,coll)

    # ---- 堂鼓 ----
    drum = empty('Drum', (3.45, 0, 0.165), root, coll=coll)   # 鼓面在鼓手坐面上 0.29（约膝高）：鼓手坐着往下打，手臂才自然（见 figures.py drummer）
    bm = bmesh.new(); path = [Vector((0, 0, z)) for z in [0, 0.1, 0.2, 0.3, 0.4]]
    sweep(bm, path, [0.27, 0.31, 0.32, 0.31, 0.27], sides=48, cap0=False, cap1=False)
    mesh_obj('DrumBody', bm, M['drum'], drum, coll=coll)
    cyl('DrumHead', 0.27, 0.01, (0, 0, 0.405), M['skin'], drum, sides=48, coll=coll)
    for z in (0.02, 0.38):
        bm = bmesh.new(); r = 0.275 if z < 0.1 else 0.275
        sweep(bm, [Vector((r * math.cos(a), r * math.sin(a), z)) for a in [2 * math.pi * k / 24 for k in range(25)]], [0.014] * 25, sides=6, cap0=False, cap1=False)
        mesh_obj(f'DrumRing{z}', bm, M['gold'], drum, coll=coll)
    for z in (0.045, 0.36):   # 鼓钉
        for k in range(28):
            a = 2 * math.pi * k / 28; r = 0.315 if 0.1 < z < 0.3 else 0.296
            sphere(f'Stud{z}{k}', 0.012, (r * math.cos(a), r * math.sin(a), z), M['gold'], drum, seg=6, rings=4, coll=coll)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        cyl(f'DrumLeg{k}', 0.025, 0.24, (0.25 * math.cos(a), 0.25 * math.sin(a), -0.06), M['wood'], drum, sides=6, coll=coll)

    # ---- 尾旗 ----
    pole = cyl('FlagPole', 0.03, 3.0, (-5.3, 0, 1.75), M['gold'], root, sides=8, coll=coll)
    sphere('FlagFinial', 0.06, (-5.3, 0, 3.3), M['gold'], root, coll=coll)
    bm = bmesh.new(); W, H, nx, ny = 1.05, 0.7, 12, 6
    rings = [[Vector((-W * i / nx, 0, -H * j / ny)) for j in range(ny + 1)] for i in range(nx + 1)]
    bm_loft(bm, rings, closed=False)
    flag = mesh_obj('Flag0', bm, flag_mat(0), root, smooth=True, sharp=0, coll=coll); flag.location = (-5.33, 0, 3.15)
    uv = flag.data.uv_layers.active.data                                         # 旗面上沿 v=1：贴图正着贴（第 0 行是图的下沿）
    for d in uv: d.uv = (d.uv[0], 1 - d.uv[1])
    for k in (1, 2):   # 另两队的旗（网页只留自己队的；第三条船「金」只在大屏 ?boats=3 时用）
        fk = flag.copy(); fk.data = flag.data.copy(); fk.name = f'Flag{k}'; fk.data.materials[0] = flag_mat(k); link(fk, coll)

    # ---- 座位空物体（网页里把人放上去）----
    for i, x in enumerate(SEATS_X):
        sy = seat_y(x) * (1 if i % 2 else -1)
        empty(f'Seat{i}', (x, sy, SEAT_Z), root, coll=coll)
        box(f'FootBrace{i}', (0.3, 0.11, 0.025), (x + 0.63, sy - 0.03 * (1 if i % 2 else -1), SEAT_Z + SOLE - 0.0125), M['wood'], root, bevel=0.004, coll=coll)   # 外侧脚的踏板
    empty('DrummerSeat', (4.25, 0, 0.28), root, rot=(0, 0, math.pi), coll=coll)
    empty('SteerSpot', (-4.7, 0, 0.15), root, coll=coll)
    crate(M, root, coll)
    bpy.context.view_layer.update()
    for o in root.children_recursive:                                            # 木箱也要（以前在它之前做，木箱没有 UV）
        if o.type == 'MESH' and any(m and m.get('tile') for m in o.data.materials): world_uv(o)
    # ---- 装饰：舷边金钉、龙颈上的红绸花和绸带、颌下红绒球、鼓腰红绸、旗杆穗子、船头一对小灯笼（船头那盏点光源就是它们）----
    P = Parts(); tmp = []
    for th, sgn in ((0.32, 1), (math.pi - 0.32, -1)):
        for k in range(27):
            u = 0.11 + 0.78 * k / 26; q = section_pt(u, th) + Vector((0, 0.012 * sgn, 0))
            P.sphere(0.017, q, M['gold'], seg=6, rings=4)
    c0, tg = Vector((5.88, 0, 1.02)), Vector((0.63, 0, 0.78)).normalized(); uu = Vector((tg.z, 0, -tg.x))   # 龙颈根上一道红绸（离船头那盏点光源远一点，不然照得发白）
    ring = [c0 + (uu * math.cos(2 * math.pi * k / 16) + Vector((0, 1, 0)) * math.sin(2 * math.pi * k / 16)) * 0.255 for k in range(17)]
    P.tube(ring, 0.026, 0.026, M['silk'], sides=6, n=1, squash=(1, 0.5))
    P.box((0.05, 0.84, 0.04), (6.04, 0, 1.53), M['gold'])
    for s_ in (1, -1):
        P.sphere(0.03, (6.04, 0.43 * s_, 1.53), M['gold'], seg=6, rings=4)
        lantern(P, (6.04, 0.4 * s_, 1.3), 0.085, M, kind=0, cord=0.12)
    P.cyl(0.04, 0.03, (-5.3, 0, 3.22), M['gold'], sides=8)
    P.tube([(-5.28, 0, 3.22), (-5.22, 0, 3.2), (-5.21, 0, 3.1)], 0.008, 0.008, M['rope'], sides=4, n=1)
    P.sphere(0.025, (-5.21, 0, 3.08), M['rope'], seg=6, rings=4); P.cyl(0.04, 0.22, (-5.21, 0, 2.94), M['rope'], sides=6, r2=0.012)
    # Paired brass fasteners on each thwart and rail lashings.
    for x in SEATS_X:
        u = u_of(x)
        for side in (-1, 1):
            for dx in (-.086, .086):
                P.cyl(.016,.007,(x+dx,side*half_beam(u)*.79,.226),M['gold'],sides=10)
            for turn in range(5):
                path = []
                for j in range(13):
                    a = math.tau*j/12
                    t = u_of(x+.013*(turn-2)+.009*math.sin(a))
                    rail = section_pt(t,0 if side>0 else math.pi)
                    path.append(rail+Vector((0,.037*math.cos(a),.02+.037*math.sin(a))))
                P.tube(path,.006,.006,M['rope'],sides=5,n=1)
    P.emit('BoatTrim', tmp, parent=root, coll=coll)
    H_ = Parts()   # 龙头坐标里：头顶两角之间扎一朵红绸花（一圈八瓣、当中一个结，两条绸带顺着鬃毛往后飘），颌下三个红绒球
    fc, nr = Vector((0.1, 0, 0.35)), Vector((0.5, 0, 0.87)); e1, e2 = Vector((0, 1, 0)), Vector((-0.87, 0, 0.5))
    H_.sphere(.09,fc-nr*.051,M['silk'],scale=(1.05,1.1,.8),seg=16,rings=10)
    for k in range(8):
        a = 2 * math.pi * k / 8; H_.sphere(0.06, fc + (e1 * math.cos(a) + e2 * math.sin(a)) * 0.075, M['silk'], scale=(0.7, 1.0, 0.45), seg=8, rings=5)
    H_.sphere(0.04, fc + nr * 0.03, M['silk'], seg=8, rings=5)
    for s_ in (1, -1):
        H_.tube([fc + Vector((-0.05, 0.04 * s_, -0.02)), fc + Vector((-0.3, 0.12 * s_, 0.0)), fc + Vector((-0.6, 0.18 * s_, -0.12)), fc + Vector((-0.85, 0.2 * s_, -0.3))], 0.045, 0.04, M['silk'], sides=6, n=3, squash=(0.14, 1))
    for q in ((.51,.11,-.32),(.51,-.11,-.32),(.56,0,-.37)):
        H_.cyl(0.006, 0.12, (q[0], q[1], q[2] - 0.05), M['rope'], sides=4); H_.sphere(0.05, (q[0], q[1], q[2] - 0.14), M['silk'], seg=8, rings=5)
    for k in range(12):
        a = math.tau*k/12
        H_.sphere(.013, fc + nr*.053 + .045*(e1*math.cos(a)+e2*math.sin(a)), M['gold'],seg=8,rings=5)
    H_.sphere(.033, fc+nr*.061, M['gold'],seg=16,rings=8)
    H_.emit('HeadTrim', tmp, parent=head, coll=coll)
    Dm = Parts()   # 鼓的坐标里：鼓腰一道红绸，前面打个结、垂两条
    Dm.tube([Vector((0.327 * math.cos(2 * math.pi * k / 24), 0.327 * math.sin(2 * math.pi * k / 24), 0.2)) for k in range(25)], 0.02, 0.02, M['silk'], sides=6, n=1, squash=(1, 0.45))
    Dm.sphere(0.04, (0.33, 0, 0.2), M['silk'], seg=8, rings=5)
    for s_ in (1, -1): Dm.tube([(0.34, 0.02 * s_, 0.18), (0.36, 0.06 * s_, 0.08), (0.35, 0.08 * s_, -0.02)], 0.025, 0.02, M['silk'], sides=6, n=2, squash=(1, 0.2))
    # Laces follow the barrel under the sash and meet alternate rim studs.
    for k in range(28):
        path = []
        for t, radius in ((0,.296),(.2,.315),(.5,.324),(.8,.315),(1,.296)):
            a = math.tau*(k+t)/28
            path.append((radius*math.cos(a),radius*math.sin(a),.045+.315*(t if k%2 else 1-t)))
        Dm.tube(path,.005,.005,M['ivory'],sides=5,n=2)
    Dm.emit('DrumTrim', tmp, parent=drum, coll=coll)
    empty('HeadTip', (7.75, 0, 2.2), root, coll=coll)   # 夺标时锦标挂这里
    empty('BowLight', (6.6, 0, 1.4), root, coll=coll)
    # 除了尾旗（网页里飘）都并成一个网格，纯色材质再排进色板：两百来个零件 → 七八个 draw call
    parts = [o for o in root.children_recursive if o.type == 'MESH' and o.name not in ('Flag0', 'Flag1', 'Flag2')]
    body = join([hull] + [o for o in parts if o is not hull], 'BoatBody')
    strip_colors(body, ()); palette([body])
    print('BOAT', [m.name for m in body.data.materials], sum(len(p.vertices) - 2 for p in body.data.polygons), 'tris')
    return root
