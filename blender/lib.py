# 建模工具函数：材质、放样、扫掠管、元球、简单几何。单位米，Blender 坐标 X 向前、Z 向上。
import bpy, bmesh, math
from mathutils import Vector, Matrix, Quaternion

def lin(h):
    h = h.lstrip('#'); out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out

def mat(name, color='#ffffff', rough=0.6, metal=0.0, emit=None, strength=1.0, image=None, emit_image=None, ds=False):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = not ds
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit), 1)
        b.inputs['Emission Strength'].default_value = strength
    if image is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = image
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if emit_image is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = emit_image
        nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = strength
    return m

def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob); return ob

def mesh_obj(name, bm, mats, parent=None, smooth=True, sharp=50, coll=None):
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    for p in me.polygons: p.use_smooth = smooth
    if smooth and sharp and hasattr(me, 'set_sharp_from_angle'): me.set_sharp_from_angle(angle=math.radians(sharp))
    ob = link(bpy.data.objects.new(name, me), coll)
    if parent: ob.parent = parent
    return ob

def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0), coll=None):
    e = link(bpy.data.objects.new(name, None), coll); e.empty_display_size = 0.15
    if parent: e.parent = parent
    e.location = loc; e.rotation_euler = rot
    return e

def catmull(pts, n=8):
    """Catmull-Rom 插值，返回加密后的点列（首尾外推）。"""
    P = [Vector(p) for p in pts]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2]); return out

def lerp_list(vals, n_out):
    """把控制值线性插值到 n_out 个。"""
    out = []
    for i in range(n_out):
        t = i / (n_out - 1) * (len(vals) - 1); k = min(int(t), len(vals) - 2); f = t - k
        out.append(vals[k] * (1 - f) + vals[k + 1] * f)
    return out

def bm_loft(bm, rings, closed=True, cap0=False, cap1=False, uv_scale=(1, 1), uvl=None):
    """相邻截面连成四边面；返回顶点表。rings 每圈点数相同。"""
    V = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0]); m = len(rings)
    uvl = uvl or bm.loops.layers.uv.verify()
    for i in range(m - 1):
        for j in range(n if closed else n - 1):
            j2 = (j + 1) % n
            f = bm.faces.new((V[i][j], V[i][j2], V[i + 1][j2], V[i + 1][j]))
            uvs = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            for lp, (a, b) in zip(f.loops, uvs):
                lp[uvl].uv = (a / (m - 1) * uv_scale[0], b / (n if closed else n - 1) * uv_scale[1])
    for vs in ([list(reversed(V[0]))] if cap0 else []) + ([V[-1]] if cap1 else []):   # 端盖：按盖面平面投影 UV，密度和侧面一圈一致（以前全是 0,0：一个纯色点）
        f = bm.faces.new(vs); f.normal_update(); n = f.normal
        per = sum((vs[i].co - vs[i - 1].co).length for i in range(len(vs))); k = uv_scale[1] / per if per > 1e-9 else 1.0
        c = sum((v.co for v in vs), Vector()) / len(vs); e1 = vs[0].co - c; e1 = e1 - n * e1.dot(n)
        e1 = e1.normalized() if e1.length > 1e-9 else n.orthogonal().normalized(); e2 = n.cross(e1)
        for lp in f.loops: d = lp.vert.co - c; lp[uvl].uv = (d.dot(e1) * k, d.dot(e2) * k)
    return V

def sweep(bm, path, radii, sides=10, cap0=True, cap1=True, squash=(1, 1), uv_scale=(1, 1), up_hint=None):
    """沿路径扫一根管子；radii 与 path 同长；用平行移动标架避免扭转。"""
    path = [Vector(p) for p in path]; n = len(path)
    T = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    a = Vector(up_hint) if up_hint else (Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0)))
    N = (a - T[0] * a.dot(T[0])).normalized(); frames = []
    for i in range(n):
        if i:
            v = T[i - 1].cross(T[i])
            if v.length > 1e-6:
                ang = math.acos(max(-1, min(1, T[i - 1].dot(T[i])))); N = Quaternion(v.normalized(), ang) @ N
        B = T[i].cross(N); frames.append((N.copy(), B))
    rings = []
    for i in range(n):
        Nn, B = frames[i]; r = radii[i]
        rings.append([path[i] + Nn * math.cos(2 * math.pi * k / sides) * r * squash[0] + B * math.sin(2 * math.pi * k / sides) * r * squash[1] for k in range(sides)])
    return bm_loft(bm, rings, closed=True, cap0=cap0, cap1=cap1, uv_scale=uv_scale)

def tube(name, pts, r0, r1, mats, sides=10, n=6, parent=None, rmid=None, squash=(1, 1), up_hint=None, coll=None, uv_scale=(1, 1)):
    path = catmull(pts, n) if len(pts) > 2 else [Vector(pts[0]).lerp(Vector(pts[1]), t / n) for t in range(n + 1)]
    ctrl = [r0, rmid, r1] if rmid is not None else [r0, r1]
    bm = bmesh.new(); sweep(bm, path, lerp_list(ctrl, len(path)), sides, squash=squash, up_hint=up_hint, uv_scale=uv_scale)
    return mesh_obj(name, bm, mats, parent, coll=coll)

def box(name, size, loc=(0, 0, 0), mats=None, parent=None, rot=(0, 0, 0), bevel=0.0, coll=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', profile=0.5)
    ob = mesh_obj(name, bm, mats, parent, smooth=bool(bevel), coll=coll); ob.location = loc; ob.rotation_euler = rot
    return ob

def cyl(name, r, h, loc=(0, 0, 0), mats=None, parent=None, sides=16, r2=None, rot=(0, 0, 0), coll=None, cap=True):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=sides, radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = mesh_obj(name, bm, mats, parent, sharp=35, coll=coll); ob.location = loc; ob.rotation_euler = rot
    return ob

def sphere(name, r, loc=(0, 0, 0), mats=None, parent=None, scale=(1, 1, 1), seg=16, rings=10, coll=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts: v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    ob = mesh_obj(name, bm, mats, parent, sharp=0, coll=coll); ob.location = loc
    return ob

def metaball_mesh(name, elements, mats, resolution=0.035, threshold=0.6, parent=None, coll=None):
    """elements: (type, co, radius, size(xyz), rot_euler, negative)。转成网格后返回。"""
    mb = bpy.data.metaballs.new(name + '_mb'); mb.resolution = resolution; mb.render_resolution = resolution; mb.threshold = threshold
    ob = link(bpy.data.objects.new(name, mb), coll)
    for typ, co, r, size, rot, neg in elements:
        e = mb.elements.new(); e.type = typ; e.co = co; e.radius = r; e.use_negative = neg
        if typ in ('ELLIPSOID', 'CAPSULE', 'CUBE', 'PLANE'):
            e.size_x, e.size_y, e.size_z = size
        e.rotation = Matrix.Rotation(rot[0], 4, 'X').to_quaternion() @ Matrix.Rotation(rot[1], 4, 'Y').to_quaternion() @ Matrix.Rotation(rot[2], 4, 'Z').to_quaternion() if rot else Quaternion()
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target='MESH')
    ob = bpy.context.view_layer.objects.active; ob.name = name; ob.data.name = name
    ob.data.materials.clear()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): ob.data.materials.append(m)
    for p in ob.data.polygons: p.use_smooth = True
    if parent: ob.parent = parent
    return ob

def decimate(ob, ratio):
    """按边塌缩减面。物体上有 'nodec' 顶点组（比如发际线那一圈）的，组里的点不动；减完把这个组删掉（不是骨骼权重）。"""
    md = ob.modifiers.new('dec', 'DECIMATE'); md.ratio = ratio
    vg = ob.vertex_groups.get('nodec')
    if vg: md.vertex_group = 'nodec'; md.invert_vertex_group = True; md.vertex_group_factor = 1000.0
    apply_mods(ob)
    if vg: ob.vertex_groups.remove(ob.vertex_groups['nodec'])

def apply_mods(ob):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    for md in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)

def solidify(ob, t, offset=-1):
    md = ob.modifiers.new('sol', 'SOLIDIFY'); md.thickness = t; md.offset = offset; apply_mods(ob)

def one_uv(ob):
    """只留一层 UV、统一叫 UVMap：合并网格时只有同名的层会合在一起（bmesh 建的层叫 Float2、world_uv 建的叫 UVMap），
    名字不同就分成两层，导出只用第一层，另一些零件的 UV 就丢了（龙头鳞片曾经因此成了噪点）。"""
    me = ob.data
    if not me.uv_layers: me.uv_layers.new(name='UVMap'); return
    keep = next((l.name for l in me.uv_layers if l.active_render), me.uv_layers[0].name)
    for n in [l.name for l in me.uv_layers if l.name != keep]: me.uv_layers.remove(me.uv_layers[n])
    me.uv_layers[keep].name = 'UVMap'

def join(objs, name):
    """合并网格（保留各自材质），用于减少 draw call。"""
    objs = [o for o in objs if o.type == 'MESH']
    for o in objs: one_uv(o)
    for o in bpy.context.view_layer.objects:
        if o: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); ob = bpy.context.view_layer.objects.active; ob.name = name; ob.data.name = name
    return ob

def image_from_fn(name, w, h, fn):
    """fn(u, v) -> (r, g, b, a) 线性值；生成并打包贴图。"""
    img = bpy.data.images.new(name, w, h, alpha=True); px = [0.0] * (w * h * 4)
    for y in range(h):
        for x in range(w):
            c = fn((x + 0.5) / w, (y + 0.5) / h); i = (y * w + x) * 4; px[i:i + 4] = c
    img.pixels = px; img.pack(); img.alpha_mode = 'STRAIGHT'
    return img

def rect_ring(a, b, z, per_side, lift=None):
    """矩形一圈的点（半边长 a×b），lift(t_corner) 给翼角起翘。"""
    pts = []
    corners = [(a, b), (-a, b), (-a, -b), (a, -b)]
    for k in range(4):
        (x0, y0), (x1, y1) = corners[k], corners[(k + 1) % 4]
        for i in range(per_side):
            t = i / per_side; x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
            d = min(t, 1 - t) if True else 0
            zz = z + (lift(d) if lift else 0)
            pts.append(Vector((x, y, zz)))
    return pts

def panel(name, p0, p1, z0, h, mats, uv=(1, 1), coll=None):
    """竖直四边形（带 UV），从 p0 到 p1（xy），高 h。"""
    a, b = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    bm = bmesh.new(); bm_loft(bm, [[a + Vector((0, 0, z0)), a + Vector((0, 0, z0 + h))], [b + Vector((0, 0, z0)), b + Vector((0, 0, z0 + h))]], closed=False, uv_scale=uv)
    return mesh_obj(name, bm, mats, smooth=False, coll=coll)

def fix_up(bm, probe=(0, 0, 1)):
    """开放曲面统一法线，并让朝上的面朝外。"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    f = max(bm.faces, key=lambda f: f.calc_center_median().z)
    if f.normal.dot(Vector(probe)) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)

# ---------- 贴图材质（Poly Haven CC0，blender/tex/）----------
import os
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex')
CACHE = os.path.join(TEX, 'cache')

def _img(path, noncolor=False):
    im = bpy.data.images.load(path, check_existing=True)
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    return im

def tinted(tex, tint=None, gain=1.0, sat=1.0):
    """diffuse 乘上颜色（在 sRGB 里乘，sat<1 先去饱和），另存一份 JPEG 缓存。"""
    src_path = os.path.join(TEX, f'{tex}_diff.jpg')
    if tint is None and gain == 1.0 and sat == 1.0: return src_path
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, f'{tex}_{(tint or "#ffffff").lstrip("#")}_{gain:.2f}_{sat:.2f}.jpg')
    if not os.path.exists(out):
        import numpy as np
        src = bpy.data.images.load(src_path); w, h = src.size
        px = np.empty(w * h * 4, np.float32); src.pixels.foreach_get(px); px = px.reshape(-1, 4)
        if sat != 1.0:
            l = px[:, :3] @ np.array([0.299, 0.587, 0.114], np.float32); px[:, :3] = l[:, None] + (px[:, :3] - l[:, None]) * sat
        c = np.array([int((tint or '#ffffff').lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
        px[:, :3] = np.clip(px[:, :3] * c * gain, 0, 1)
        im = bpy.data.images.new('tmp_tint', w, h); im.pixels.foreach_set(px.ravel())
        im.filepath_raw = out; im.file_format = 'JPEG'; im.save(quality=88)
        bpy.data.images.remove(im); bpy.data.images.remove(src)
    return out

def tint_factor(path, tint, gain):
    """tinted() 是在 sRGB 编码值上乘颜色；换成「原图 × 线性颜色系数」时，系数取两者平均线性颜色之比（整体亮度、色调一样）。"""
    import numpy as np
    im = bpy.data.images.load(path); w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    px = px.reshape(-1, 4)[::5, :3]
    c = np.array([int((tint or '#ffffff').lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32) * gain
    lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    return lin(np.clip(px * c, 0, 1)).mean(0) / lin(px).mean(0)

def tex_mat(name, tex, tile=2.0, tint=None, gain=1.0, sat=1.0, rough=0.75, metal=0.0, nstr=1.0, ds=False, roof=False, diff=None, nor=None, fac=False):
    """贴图材质：tile = 一张图铺多少米（world_uv 用），roof=True 让瓦垄顺着坡。
    fac=True：不另存调过色的图，用原图 × 颜色系数（导出成 baseColorFactor）——同一张图配几种颜色时只导出一份。"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = mat(name, '#ffffff', rough, metal, ds=ds); nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage')
    if fac and diff is None and sat == 1.0 and (tint is not None or gain != 1.0):
        src = os.path.join(TEX, f'{tex}_diff.jpg'); t.image = _img(src); f = tint_factor(src, tint, gain)
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
        ins = {s.identifier: s for s in mx.inputs}; outs = {s.identifier: s for s in mx.outputs}
        ins['B_Color'].default_value = (float(f[0]), float(f[1]), float(f[2]), 1.0)
        nt.links.new(t.outputs['Color'], ins['A_Color']); nt.links.new(outs['Result_Color'], b.inputs['Base Color'])
        print('TINTFAC', name, tex, [round(float(x), 3) for x in f])
    else:
        t.image = _img(diff or tinted(tex, tint, gain, sat)); nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = _img(nor or os.path.join(TEX, f'{tex}_nor.jpg'), True)
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
    nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if tile: m['tile'] = tile
    if roof: m['roof'] = True
    return m

def world_uv(ob):
    """按材质的 tile 给面做世界坐标盒投影 UV；没有 tile 的面（自带 UV 的发光窗格等）不动。"""
    me = ob.data; uvl = (me.uv_layers.active or me.uv_layers.new(name='UVMap')).data
    Mw = ob.matrix_world; N3 = Mw.to_3x3().inverted().transposed()
    info = [((m.get('tile'), bool(m.get('roof', False))) if m else (None, False)) for m in me.materials]
    for poly in me.polygons:
        tile, roof = info[poly.material_index] if poly.material_index < len(info) else (None, False)
        if not tile: continue
        n = (N3 @ poly.normal).normalized(); ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            p = Mw @ me.vertices[me.loops[li].vertex_index].co
            if roof and max(ax, ay) > 0.05:
                if ax > ay: u, v = p.y, -p.x * math.copysign(1, n.x) + p.z
                else: u, v = p.x, -p.y * math.copysign(1, n.y) + p.z
            elif az >= ax and az >= ay: u, v = p.x, p.y
            elif ax >= ay: u, v = p.y, p.z
            else: u, v = p.x, p.z
            uvl[li].uv = (u / tile, v / tile)

# ---------- 合并材质（少 draw call，样子不变）----------
# 网页按名字换成队色的材质单独留着；其余没接贴图的纯色材质排进一张小色板，同一张布纹只是染色不同的几种布并成一个（颜色进顶点色）
import re
import numpy as np
KEEP = r'^(TeamHull|TeamScale|TeamMain|TeamDark|FlagMat|DrumSkin)(\.\d+)?$'

def srgb(c): return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055

def plain(m):
    """纯色材质（BSDF 的输入都没接节点、不透明）→ (底色, 粗糙度, 金属度, 自发光=颜色×强度, 双面)；否则 None。"""
    if m is None or not m.use_nodes or re.match(KEEP, m.name): return None
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    if b is None or len(nt.nodes) > 2 or any(l.to_node == b for l in nt.links): return None
    i = b.inputs; e = i['Emission Strength'].default_value
    if i['Alpha'].default_value < 1: return None
    return (tuple(round(x, 4) for x in i['Base Color'].default_value[:3]), round(i['Roughness'].default_value, 3), round(i['Metallic'].default_value, 3),
            tuple(round(x * e, 4) for x in i['Emission Color'].default_value[:3]) if e > 0 else (0.0, 0.0, 0.0), not m.use_backface_culling)

def _loops(me):
    """每个面的角（loop）序号，按面排；返回 (loop 序号, 所属面)。"""
    n = len(me.polygons); ls = np.empty(n, np.int32); lt = np.empty(n, np.int32)
    me.polygons.foreach_get('loop_start', ls); me.polygons.foreach_get('loop_total', lt)
    off = np.repeat(np.cumsum(lt) - lt, lt); poly = np.repeat(np.arange(n), lt)
    return np.repeat(ls, lt) + (np.arange(len(poly)) - off), poly

def _reslot(me, new_mats, idx):
    """换掉网格的材质槽，idx 是每个面的新槽号；没用到的槽去掉。"""
    used = sorted(set(int(i) for i in idx)); remap = {o: k for k, o in enumerate(used)}
    me.materials.clear()
    for o in used: me.materials.append(new_mats[o])
    me.polygons.foreach_set('material_index', np.array([remap[int(i)] for i in idx], np.int32)); me.update()

def palette(obs, name='Palette', cell=4, cols=8):
    """obs 里所有纯色材质的面换成共用的色板材质（双面的另用 <name>DS）：底色、粗糙度/金属度、自发光各一张小图，
    每种颜色占 cell×cell 像素，面的 UV 全指向自己那格的中心；贴图取最近的像素（同一个三角形 UV 不变，导数为 0，永远取第 0 级 mip）。"""
    keys = []
    for ob in obs:
        for m in ob.data.materials:
            k = plain(m)
            if k and k not in keys: keys.append(k)
    if not keys: return None
    rows = (len(keys) + cols - 1) // cols; W, Hh = cols * cell, rows * cell
    emax = max(max(k[3]) for k in keys)
    def img(nm, fn, noncolor):
        old = bpy.data.images.get(nm)
        if old: bpy.data.images.remove(old)
        im = bpy.data.images.new(nm, W, Hh, alpha=False); px = np.zeros((Hh, W, 4), np.float32); px[..., 3] = 1
        for i, k in enumerate(keys):
            x0, y0 = (i % cols) * cell, (i // cols) * cell; px[y0:y0 + cell, x0:x0 + cell, :3] = fn(k)
        if noncolor: im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(px.ravel()); im.pack(); return im
    base = img(name + 'Base', lambda k: [srgb(c) for c in k[0]], False)
    orm = img(name + 'ORM', lambda k: (1.0, k[1], k[2]), True)
    emi = img(name + 'Emit', lambda k: [srgb(c / emax) for c in k[3]], False) if emax > 0 else None
    made = {}
    def make(ds):
        if ds in made: return made[ds]
        m = bpy.data.materials.new(name + ('DS' if ds else '')); m.use_nodes = True; m.use_backface_culling = not ds
        nt = m.node_tree; b = nt.nodes['Principled BSDF']
        def tex(im):
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; t.interpolation = 'Closest'; return t
        nt.links.new(tex(base).outputs['Color'], b.inputs['Base Color'])
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex(orm).outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], b.inputs['Roughness']); nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])
        if emi:
            nt.links.new(tex(emi).outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emax
        made[ds] = m; return m
    cuv = np.array([((i % cols + 0.5) / cols, (i // cols + 0.5) / rows) for i in range(len(keys))], np.float32)
    for ob in obs:
        me = ob.data; slot = [plain(m) for m in me.materials]
        if not any(slot): continue
        uvl = (me.uv_layers.active or me.uv_layers.new(name='UVMap')).data
        new_mats = list(me.materials) + [make(False), make(True)]; P0 = len(me.materials)
        mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        cell_of = np.array([keys.index(k) if k else -1 for k in slot], np.int32)[mi]
        newi = np.where(cell_of >= 0, np.array([P0 + (1 if k and k[4] else 0) for k in slot], np.int32)[mi], mi)
        li, poly = _loops(me); uv = np.empty(len(me.loops) * 2, np.float32); uvl.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        sel = cell_of[poly] >= 0; uv[li[sel]] = cuv[cell_of[poly[sel]]]; uvl.foreach_set('uv', uv.ravel())
        _reslot(me, new_mats, newi)
    print(f'PALETTE {name}: {len(keys)} colours, {W}x{Hh} px, emissive max {emax:.2f}')
    return keys

def cloth(obs, srcs, name='Cloth', tex='rough_linen', nstr=0.8, rough=0.9, gain=1.0):
    """同一张布纹（tex）只是染色不同的几种材质（srcs：材质名）并成一个：布纹去色，各自的颜色写进顶点色（面角）。
    颜色按整张图的平均（线性）折算：原来那张染色图的平均色 ÷ 去色图的平均色。"""
    neutral = tinted(tex, '#ffffff', gain, 0.0)
    def mean_lin(path):
        im = bpy.data.images.load(path, check_existing=True); w, h = im.size
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(-1, 4)[:, :3]
        return np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4).mean(0)
    n0 = mean_lin(neutral); tint = {}
    for s in srcs:
        m = bpy.data.materials.get(s)
        if not m: continue
        t = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name != 'Non-Color')
        k = mean_lin(bpy.path.abspath(t.image.filepath)) / n0
        if k.max() > 1: print(f'CLOTH {s}: tint {k} > 1, clipped (raise gain)')
        tint[s] = tuple(float(x) for x in np.clip(k, 0, 1)) + (1.0,)
    m = bpy.data.materials.get(name)
    if not m:
        m = mat(name, '#ffffff', rough); nt = m.node_tree; b = nt.nodes['Principled BSDF']
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = _img(neutral)
        ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Color'
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
        nt.links.new(t.outputs['Color'], mx.inputs['A']); nt.links.new(ca.outputs['Color'], mx.inputs['B']); nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = _img(os.path.join(TEX, f'{tex}_nor.jpg'), True)
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nstr
        nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    for ob in obs:
        me = ob.data; names = [x.name.split('.')[0] if x else '' for x in me.materials]
        if not any(nm in tint for nm in names): continue
        col = me.color_attributes.get('Color') or me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
        mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        slot_tint = np.array([tint.get(nm, (1.0, 1.0, 1.0, 1.0)) for nm in names], np.float32)
        li, poly = _loops(me); c = np.ones((len(me.loops), 4), np.float32); c[li] = slot_tint[mi[poly]]
        col.data.foreach_set('color', c.ravel())
        new_mats = list(me.materials) + [m]; P = len(me.materials)
        _reslot(me, new_mats, np.where(np.array([nm in tint for nm in names])[mi], P, mi))
    print('CLOTH', name, {s: tuple(round(x, 3) for x in v[:3]) for s, v in tint.items()})
    return m

def strip_colors(ob, keep=('Color',)):
    """网格上用不到的颜色属性删掉（素材自带的），免得导出成多余的 COLOR_n。"""
    for a in [a for a in ob.data.color_attributes if a.name not in keep]: ob.data.color_attributes.remove(a)

# ---------- 标题字（马善政楷书，和网页标题同一款；借用 qiyu-wusheng-ce 里的源文件，TITLE_TTF 可改）----------
TITLE_TTF = os.environ.get('TITLE_TTF') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'qiyu-wusheng-ce', 'fonts', 'src', 'MaShanZheng-Regular.ttf')
def title_font():
    return bpy.data.fonts.load(TITLE_TTF, check_existing=True) if os.path.exists(TITLE_TTF) else None

def text_cover(txt, W, H, cx, cy, em, ss=4):
    """用 Blender 的文字排版把 txt 变成网格，在 W×H 像素里光栅化成覆盖率（ss×ss 采样抗锯齿）。
    (cx, cy)：字墨框中心的像素坐标（y 朝下）；em：字号（像素）。返回 H×W 的数组（第 0 行在上）。"""
    f = title_font()
    if f is None: print('TEXT: 没找到字体', TITLE_TTF); return np.zeros((H, W), np.float32)
    cu = bpy.data.curves.new('tmpText', 'FONT'); cu.body = txt; cu.font = f; cu.size = 1.0; cu.resolution_u = 8
    ob = bpy.data.objects.new('tmpText', cu); bpy.context.scene.collection.objects.link(ob); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    T = np.array([[v.co[:2] for v in fc.verts] for fc in bm.faces], np.float64); bm.free(); bpy.data.meshes.remove(me)
    lo, hi = T.reshape(-1, 2).min(0), T.reshape(-1, 2).max(0); c = (lo + hi) / 2
    X = ((T[..., 0] - c[0]) * em + cx) * ss; Y = (cy - (T[..., 1] - c[1]) * em) * ss
    Ws, Hs = W * ss, H * ss; inside = np.zeros((Hs, Ws), bool)
    for (xa, xb, xc), (ya, yb, yc) in zip(X, Y):
        d = (xb - xa) * (yc - ya) - (yb - ya) * (xc - xa)
        if abs(d) < 1e-9: continue
        i0, i1 = max(int(min(xa, xb, xc)), 0), min(int(max(xa, xb, xc)) + 1, Ws); j0, j1 = max(int(min(ya, yb, yc)), 0), min(int(max(ya, yb, yc)) + 1, Hs)
        if i0 >= i1 or j0 >= j1: continue
        gx, gy = np.meshgrid(np.arange(i0, i1) + 0.5, np.arange(j0, j1) + 0.5)
        w0 = ((xb - gx) * (yc - gy) - (yb - gy) * (xc - gx)) / d; w1 = ((xc - gx) * (ya - gy) - (yc - gy) * (xa - gx)) / d
        inside[j0:j1, i0:i1] |= (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1)
    return inside.reshape(H, ss, W, ss).mean((1, 3)).astype(np.float32)

def image_rgb(name, rgb, alpha=None):
    """H×W×3（sRGB 0..1，第 0 行在上）存成打包的贴图（导出成 PNG）。"""
    H, W = rgb.shape[:2]; old = bpy.data.images.get(name)
    if old: bpy.data.images.remove(old)
    im = bpy.data.images.new(name, W, H, alpha=alpha is not None)
    a = np.ones((H, W, 1), np.float32) if alpha is None else alpha[..., None].astype(np.float32)
    im.pixels.foreach_set(np.concatenate([rgb.astype(np.float32), a], -1)[::-1].ravel()); im.pack()
    return im

def teams():
    """队名、队色从网页的 src/rules.js 读（TEAMS），两边一致。"""
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'rules.js'), encoding='utf-8').read()
    return [dict(short=s, color=c, light=l) for s, c, l in re.findall(r"short: '(.)', color: '(#[0-9a-fA-F]{6})', light: '(#[0-9a-fA-F]{6})'", src)]

# ---------- 按格子合并静态网格（视锥剔除）----------
def tile_join(objs, keyf, xs=(), ys=(), cut_len=20.0, prefix='Tile'):
    """把静态网格按格子各并成一块：three.js 按块做视锥剔除，主画面、水面倒影、月光阴影三遍都只画看得见的块。
    keyf(x, y) → 格子名。比 cut_len 短的物件按包围盒中心整个归格（曲面不切开，免得切口两边法线断开）；
    长物件（岸、地面、城墙这些大盒子）先在格线 xs / ys 上切开，再按面中心分格。返回各块（名字 prefix+格子名）。"""
    import collections
    groups = collections.defaultdict(list)
    for o in [o for o in objs if o.type == 'MESH']:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        x0, x1 = min(v.x for v in bb), max(v.x for v in bb); y0, y1 = min(v.y for v in bb), max(v.y for v in bb)
        if max(x1 - x0, y1 - y0) < cut_len: groups[keyf((x0 + x1) / 2, (y0 + y1) / 2)].append(o); continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
        for co, no, lines, lo, hi in (((1, 0, 0), (1, 0, 0), xs, x0, x1), ((0, 1, 0), (0, 1, 0), ys, y0, y1)):
            for c in lines:
                if lo + 1e-4 < c < hi - 1e-4:
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(co) * c, plane_no=no)
        bm.faces.ensure_lookup_table(); bm.faces.index_update()
        buckets = collections.defaultdict(set)
        for f in bm.faces: c = f.calc_center_median(); buckets[keyf(c.x, c.y)].add(f.index)
        for k, keep in buckets.items():
            b2 = bm.copy(); b2.faces.ensure_lookup_table(); b2.faces.index_update()
            bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context='FACES')
            me = bpy.data.meshes.new(o.name); b2.to_mesh(me); b2.free()
            for m in o.data.materials: me.materials.append(m)
            groups[k].append(link(bpy.data.objects.new(o.name, me)))
        bm.free(); bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    return [join(groups[k], prefix + k) for k in sorted(groups)]

def purge_loose(ob):
    """删掉没连面的散点/散边：开了「导出散点」（星星要用）时，别的网格里的散点会被导成一个个亮点。"""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS'); bm.to_mesh(ob.data)
    bm.free(); return len(loose)
