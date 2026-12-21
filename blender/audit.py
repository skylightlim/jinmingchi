# 检查人物动作合不合人体：blender -b models/src/figures.blend -P blender/audit.py -- [--json 报告.json] [--rigs RowerRig,...] [--clips Rower.Row,...]
# （npm run models:check 把 figures、crowd 都查一遍）
# 每副骨架、每个片段、每一帧：
#   1. 关节角度和人体活动范围（anatomy.ROM）比 —— 解剖中立位 = 刚建好骨架时的站姿（.blend 里的文本块 anat_<骨架名>，limbs.setup 写的）：
#      脊柱各段、颈、头的屈伸/侧屈/旋转；胸锁关节；肩（抬臂、肱骨旋转）；肘（屈伸、铰链外的偏转）；前臂旋前旋后；腕；手指各节；
#      髋（屈伸、内收外展、旋转）；膝（屈伸、内外翻、胫骨旋转）；踝（跖屈背屈、内外翻、绕小腿轴转）；跖趾。
#   2. 手臂穿进身体：手、前臂、上臂远端的网格点有没有陷进躯干、头颈的表面以下（> 1 cm 算穿）。
#   3. 跳变：相邻两帧某根骨头转了 > 40°（手指 > 60°）。
# 超出范围的给出最大超出量和哪一帧；没有超的不列。
import bpy, sys, math, json
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anatomy as A
from limbs import wrist0

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
deg = math.degrees
TOL = 3.0          # 度：超出活动范围这么多以内不算（量的方法本身的误差）
PEN = 0.010        # 米：陷进去超过这么多算穿模
PEN_UPPER = 0.035  # 上臂内侧贴着胸廓侧面：真人这里是软组织互相压扁，蒙皮网格会互相陷进 2–3 cm，看不出来；超过 3.5 cm 才算
POP, POP_FINGER = 40.0, 60.0
FINGERS = ('index', 'middle', 'ring', 'pinky')
TORSO = ('hips', 'spine', 'chest', 'upper_chest', 'neck', 'head')
NOT_SURFACE = ('Hair', 'Straw', 'Hat', 'Eye', 'Iris', 'Limbus', 'Pupil', 'Brow', 'Lip', 'Veil', 'Flower')
SPINE = [('spine', 'hips', 'lumbar'), ('chest', 'spine', 'thor_lo'), ('upper_chest', 'chest', 'thor_hi'), ('neck', 'upper_chest', 'neck'),
         ('head', 'neck', 'head'), ('head', 'upper_chest', 'cervical')]
R = A.ROM

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi
def twist(q, axis): return wrap(2 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w))
def rot(axis, a): return Matrix.Rotation(a, 3, axis)
def orth(M): return M.to_quaternion().normalized().to_matrix()
def frame(a, b):
    a = a.normalized(); b = (b - a * b.dot(a)).normalized(); return Matrix((a, b, a.cross(b))).transposed()
def decompose(Dm, t_ax, a1, a2):
    """Dm = T(t_ax, τ)·R(a1, α)·R(a2, β)（limbs.decompose 一样，τ 取绝对值小的解）。"""
    v = Dm @ a2; a1p = a1 - t_ax * a1.dot(t_ax)
    A_, B_, C_ = v.dot(t_ax) * a1.dot(t_ax), v.dot(a1p), v.dot(t_ax.cross(a1p))
    R_ = math.hypot(B_, C_)
    if R_ < 1e-9: tau = 0.0
    else:
        dl = math.atan2(C_, B_); g = math.acos(max(-1.0, min(1.0, -A_ / R_)))
        tau = min((wrap(dl + g), wrap(dl - g)), key=abs)
    Rp = rot(t_ax, -tau) @ Dm
    u = Rp @ a2; al = math.atan2(a1.cross(a2).dot(u), a2.dot(u))
    u2 = rot(a1, -al) @ Rp @ a1; be = math.atan2(a2.cross(a1).dot(u2), a1.dot(u2))
    return tau, al, be
def hinge(J, d0, ax):
    """J：下一节相对上一节的转动（站姿坐标）；d0 下一节静止方向；ax 铰链轴。返回 (屈曲角变化, 偏出铰链平面, 绕自身轴扭转)，度。"""
    q = J.to_quaternion(); tw = twist(q, d0)
    d = J @ d0; off = math.asin(max(-1, min(1, d.dot(ax)))) - math.asin(max(-1, min(1, d0.dot(ax))))
    p0, p1 = (d0 - ax * d0.dot(ax)).normalized(), (d - ax * d.dot(ax)).normalized()
    fl = math.atan2(p0.cross(p1).dot(ax), p0.dot(p1))
    return deg(fl), deg(off), deg(tw)
def shoulder_lim(v, s):
    elev = math.acos(max(-1.0, min(1.0, -v.z))); pl = deg(math.atan2(v.x, s * v.y))
    if -20 <= pl <= 135: lim = 180
    elif pl > 135: lim = 180 - 140 * min(1.0, (pl - 135) / 45)
    elif pl >= -90: lim = 60 + 120 * ((pl + 90) / 70) ** 1.5
    else: lim = 60 - 20 * min(1.0, (-90 - pl) / 60)
    return deg(elev), min(180, lim), pl

class Rig:
    def __init__(self, rig):
        self.rig = rig; an = json.loads(bpy.data.texts['anat_' + rig.name].as_string()); self.an = an
        self.N = {n: Matrix(m) for n, m in an['rest'].items()}
        self.bones = [b.name for b in rig.data.bones]
        self.prop = {n for n in self.bones if n not in self.N or n in ('root',) or n.startswith(('stick', 'paddle', 'oar', 'motor', 'prop', 'cord'))}
        self.fax = {}
        for k in 'LR':
            if f'hand.{k}' not in self.N: continue
            h, w, n = (Vector(v) for v in an[f'hand.{k}'])
            for f in FINGERS:
                d0 = self.N[f'{f}.01.{k}'] @ Y; d0 = (d0 - n * d0.dot(n)).normalized(); self.fax[f, k] = d0.cross(n).normalized()
            b1, b2 = rig.data.bones[f'thumb.02.{k}'], rig.data.bones[f'thumb.03.{k}']; hb = rig.data.bones[f'hand.{k}']
            td = (b2.tail_local - b1.head_local).normalized(); pc = hb.head_local + h * (0.6 * hb.length) + n * 0.02
            self.fax['thumb', k] = td.cross((pc - b1.head_local).normalized()).normalized()
    def Q(self, n): return orth(self.rig.pose.bones[n].matrix.to_3x3()) @ self.N[n].inverted()
    def measure(self):
        """这一帧的各关节角度：{量名: (数值, 下限, 上限)}（度）。"""
        an, out, Q = self.an, {}, {n: self.Q(n) for n in self.N if n in self.rig.pose.bones}
        def put(name, v, lo, hi): out[name] = (v, lo, hi)
        for c, p, key in SPINE:
            if c not in Q or p not in Q: continue
            e = (Q[p].inverted() @ Q[c]).to_euler('YXZ'); L = R[key]
            put(f'{key}.flex', deg(e.y), -L['ext'], L['flex']); put(f'{key}.lat', deg(e.x), -L['lat'], L['lat']); put(f'{key}.rot', deg(e.z), -L['rot'], L['rot'])
        for k, s in (('L', 1.0), ('R', -1.0)):
            uc, cl, ua, fa, hd = Q['upper_chest'], Q[f'clavicle.{k}'], Q[f'upper_arm.{k}'], Q[f'forearm.{k}'], Q[f'hand.{k}']
            c0 = self.N[f'clavicle.{k}'] @ Y; c = uc.inverted() @ cl @ c0
            put(f'sc.elev.{k}', deg(math.asin(max(-1, min(1, c.z))) - math.asin(max(-1, min(1, c0.z)))), -R['sc']['depr'], R['sc']['elev'])
            put(f'sc.protr.{k}', deg(math.atan2(c.x, s * c.y) - math.atan2(c0.x, s * c0.y)), -R['sc']['retr'], R['sc']['protr'])
            u0 = self.N[f'upper_arm.{k}'] @ Y
            elev, lim, pl = shoulder_lim(uc.inverted() @ (ua @ u0), s)
            put(f'shoulder.elev.{k}', elev, 0, lim)
            put(f'shoulder.er.{k}', -s * deg(twist((cl.inverted() @ ua).to_quaternion(), u0)), -R['shoulder']['ir'], R['shoulder']['er'])
            ax = Vector(an[f'elbow.{k}']); f0 = self.N[f'forearm.{k}'] @ Y
            fl, off, tw = hinge(ua.inverted() @ fa, f0, ax)
            w0 = (f0 - ax * f0.dot(ax)).normalized(); psi0 = math.atan2(u0.cross(w0).dot(ax), u0.dot(w0))
            put(f'elbow.flex.{k}', deg(psi0) + fl, -R['elbow']['hyper'], R['elbow']['flex']); put(f'elbow.off.{k}', off, -8, 8)
            h, w, n = (Vector(v) for v in an[f'hand.{k}'])
            tau, al, be = decompose(fa.inverted() @ hd, f0, h.cross(n).normalized(), h.cross(w).normalized())
            put(f'forearm.pron.{k}', s * (tw + deg(tau)) + deg(an[f'pron0.{k}']), -R['forearm']['sup'], R['forearm']['pron'])
            fl0, dv0 = (deg(x) for x in wrist0(an, k))      # 静止姿势里手已经偏的角度：按解剖中立位量
            put(f'wrist.flex.{k}', deg(al) + fl0, -R['wrist']['ext'], R['wrist']['flex']); put(f'wrist.dev.{k}', deg(be) + dv0, -R['wrist']['ulnar'], R['wrist']['radial'])
            for f in FINGERS + ('thumb',):
                ax = self.fax[f, k]
                for i in (1, 2, 3):
                    b = f'{f}.0{i}.{k}'; par = f'hand.{k}' if i == 1 else f'{f}.0{i - 1}.{k}'
                    if f == 'thumb' and i == 1:
                        put(f'thumb.cmc.{k}', deg((Q[par].inverted() @ Q[b]).to_quaternion().angle), 0, max(R['thumb_cmc'].values()) + 10); continue
                    d0 = self.N[b] @ Y; F = frame(ax, d0); e = (F.inverted() @ (Q[par].inverted() @ Q[b]) @ F).to_euler('YZX')
                    j = ('mcp', 'pip', 'dip')[i - 1] if f != 'thumb' else ('', 'thumb_mcp', 'thumb_ip')[i - 1]
                    put(f'{f}.{j}.flex.{k}', deg(e.x), -R[j]['hyper'], R[j]['flex_pinky'] if (f, j) == ('pinky', 'mcp') else R[j]['flex'])
                    put(f'{f}.{j}.side.{k}', deg(e.z), -(R[j].get('abd', 8)), R[j].get('abd', 8)); put(f'{f}.{j}.twist.{k}', deg(e.y), -10, 10)
            # 腿
            hp, th, sh, ft, to = Q['hips'], Q[f'thigh.{k}'], Q[f'shin.{k}'], Q[f'foot.{k}'], Q[f'toe.{k}']
            t0 = self.N[f'thigh.{k}'] @ Y; v = hp.inverted() @ (th @ t0)
            put(f'hip.flex.{k}', deg(math.atan2(v.x, -v.z)), -R['hip']['ext'], R['hip']['flex'])
            put(f'hip.abd.{k}', deg(math.atan2(s * v.y, math.hypot(v.x, v.z))), -R['hip']['add'], R['hip']['abd'])
            put(f'hip.ir.{k}', s * deg(twist((hp.inverted() @ th).to_quaternion(), t0)), -R['hip']['er'], R['hip']['ir'])
            kx = Vector(an[f'knee.{k}']); s0 = self.N[f'shin.{k}'] @ Y
            fl, off, tw = hinge(th.inverted() @ sh, s0, kx)
            w0 = (s0 - kx * s0.dot(kx)).normalized(); psi0 = math.atan2(t0.cross(w0).dot(kx), t0.dot(w0))
            put(f'knee.flex.{k}', deg(psi0) + fl, -R['knee']['hyper'], R['knee']['flex']); put(f'knee.varus.{k}', off, -8, 8)
            kf = max(0.0, min(1.0, (deg(psi0) + fl - 10) / 80))
            apf, fh = (Vector(v) for v in an[f'ankle.{k}'])
            tau, al, be = decompose(sh.inverted() @ ft, s0, apf, fh)
            dl = R['ankle']['dorsi'] + max(0.0, min(1.0, (deg(psi0) + fl) / 60)) * (R['ankle']['dorsi_bent'] - R['ankle']['dorsi'])
            put(f'ankle.plantar.{k}', deg(al), -dl, R['ankle']['plantar'])
            put(f'ankle.inv.{k}', -s * deg(be), -R['ankle']['ev'], R['ankle']['inv'])
            rl = R['ankle']['rot'] + R['knee']['tib_rot'] * kf
            put(f'leg.rot.{k}', deg(tau) + tw, -rl, rl)      # 脚绕小腿轴（距下、跗中）+ 胫骨旋转
            tq = (ft.inverted() @ to); a = twist(tq.to_quaternion(), apf)
            put(f'mtp.flex.{k}', deg(a), -R['mtp']['ext'], R['mtp']['flex'])
            put(f'mtp.off.{k}', deg(angle_off(tq, apf)), 0, 10)
        return out
def angle_off(M, ax):
    q = M.to_quaternion(); t = twist(q, ax); return (q @ Quaternion(ax, -t)).angle

class Skin:
    """人物网格：躯干和头颈的表面（BVH）、手臂上要查的点。"""
    def __init__(self, rig):
        obs = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
        self.ob = max(obs, key=lambda o: len(o.data.vertices)) if obs else None
        if not self.ob: return
        ob = self.ob; names = {g.index: g.name for g in ob.vertex_groups}
        dom = []
        for v in ob.data.vertices:
            gs = [(g.weight, names[g.group]) for g in v.groups if g.weight > 0]
            dom.append(max(gs)[1] if gs else None)
        self.dom = dom
        self.torso_v = {i for i, g in enumerate(dom) if g in TORSO}
        mats = [(m.name if m else '') for m in ob.data.materials]
        skip = lambda i: any(w in mats[i] for w in NOT_SURFACE) if i < len(mats) else False      # 头发、草帽、眼睛这些不是身体表面（帽檐下面不算“身体里”）
        self.M = rig.matrix_world.inverted() @ ob.matrix_world
        segs = [(rig.data.bones[f'upper_arm.{k}'].head_local, rig.data.bones[f'upper_arm.{k}'].tail_local) for k in 'LR']
        def near_arm(p):   # 静止姿势里套在上臂外面的（袖子）：衣服的袖子主要权重在胸上，可手臂本来就在袖子里
            c = self.M @ p.center
            for a, b in segs:
                ab = b - a; t = max(0.0, min(1.0, (c - a).dot(ab) / ab.length_squared))
                if (c - (a + ab * t)).length < 0.075: return True
            return False
        spine = [rig.data.bones[n] for n in TORSO]
        def outward(p):    # 法线背着脊柱朝外（衣服有厚度，里层的面法线朝里，不算身体表面）
            c = self.M @ p.center; best = None
            for b in spine:
                a, ab = b.head_local, b.tail_local - b.head_local; t = max(0.0, min(1.0, (c - a).dot(ab) / ab.length_squared)); d = c - (a + ab * t)
                if best is None or d.length < best.length: best = d
            return (self.M.to_3x3() @ p.normal).dot(best) > 0
        self.polys = [list(p.vertices) for p in ob.data.polygons
                      if not skip(p.material_index) and all(i in self.torso_v for i in p.vertices) and not near_arm(p) and outward(p)]
        arm = {}
        for i, g in enumerate(dom):
            if not g or '.' not in g: continue
            b, k = g.rsplit('.', 1)[0].split('.')[0], g[-1]
            if b in ('forearm', 'hand') + FINGERS + ('thumb',) or b == 'upper_arm': arm.setdefault(k, []).append((i, b))
        self.arm = arm
        self.rig = rig
    def check(self):
        """返回 {侧: (最深陷进多少 m, 哪一部分)}。"""
        if not self.ob: return {}
        dg = bpy.context.evaluated_depsgraph_get(); oe = self.ob.evaluated_get(dg); me = oe.to_mesh()
        co = [self.M @ v.co for v in me.vertices]; oe.to_mesh_clear()
        bvh = BVHTree.FromPolygons(co, self.polys)
        # 袖根附近的衣褶会随动作翻面。用当前姿势的脊柱判断内外，避免把躯干外的点算成穿模。
        spine = [(self.rig.pose.bones[n].head.copy(), self.rig.pose.bones[n].vector.copy()) for n in TORSO]
        def outward(q, normal):
            offsets = [q - a - ab * max(0.0, min(1.0, (q - a).dot(ab) / ab.length_squared)) for a, ab in spine]
            return normal.dot(min(offsets, key=lambda d: d.length_squared)) > 0
        out = {}
        for k, vs in self.arm.items():
            sh = self.rig.pose.bones[f'upper_arm.{k}'].head
            worst = (0.0, None, None)
            for i, b in vs:
                p = co[i]
                if b == 'upper_arm' and (p - sh).length < 0.16: continue     # 肩、腋窝附近本来就贴着躯干
                q, nrm, fi, dist = bvh.find_nearest(p, 0.08)
                if q is None: continue
                d = (p - q).dot(nrm)
                if d < -0.85 * dist and dist > worst[0] and outward(q, nrm):                     # 最近点在面内部（顺着法线往里）才算；落在躯干这片网格边上的不算
                    worst = (dist, b, self.dom[self.polys[fi][0]])
            out[k] = worst
        return out

def audit(rig, clips=None, pen=True):
    ad = rig.animation_data; Rg = Rig(rig); sk = Skin(rig) if pen else None; rep = {}
    tracks = list(ad.nla_tracks)
    for tr in tracks:
        if clips and tr.name not in clips: continue
        for t in tracks: t.mute = t is not tr
        st = tr.strips[0]; f0, f1 = int(st.frame_start), int(st.frame_end)
        worst, pops, prevQ, pens = {}, {}, None, {}
        for f in range(f0, f1 + 1):
            bpy.context.scene.frame_set(f)
            for name, (v, lo, hi) in Rg.measure().items():
                ex = max(lo - v, v - hi)
                if ex > TOL and ex > worst.get(name, (0,))[0]: worst[name] = (round(ex, 1), round(v, 1), f, lo, hi)
            def local(pb):   # 关节角速度：骨头相对父骨头转了多少（髋、根骨相对骨架）；手指末节不会把整只手、整条胳膊的转动也算进来
                M = pb.matrix.to_3x3()
                if pb.parent is not None and pb.name not in ('hips', 'root'): M = pb.parent.matrix.to_3x3().inverted() @ M
                return M.to_quaternion()
            Qs = {n: local(rig.pose.bones[n]) for n in Rg.N if n in rig.pose.bones and n not in Rg.prop}
            if prevQ:
                for n, q in Qs.items():
                    a = deg(prevQ[n].rotation_difference(q).angle); a = min(a, 360 - a); lim = POP_FINGER if n.split('.')[0] in FINGERS + ('thumb',) else POP
                    if a > lim and a > pops.get(n, (0,))[0]: pops[n] = (round(a), f)
            prevQ = Qs
            if sk:
                for k, (d, b, t) in sk.check().items():
                    lim = PEN_UPPER if b == 'upper_arm' and t in ('chest', 'upper_chest', 'spine') else PEN
                    if d > lim and d > pens.get(k, (0,))[0]: pens[k] = (d, f'{b} into {t}', f)
        # 比较时一直用米，只在写报告时换成厘米。
        pens = {k: (round(d * 100, 1), b, f) for k, (d, b, f) in pens.items()}
        rep[tr.name] = dict(frames=(f0, f1), rom=worst, pops=pops, penetration_cm=pens)
    for t in tracks: t.mute = False
    return rep

def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opt = {argv[i]: argv[i + 1] for i in range(0, len(argv) - 1, 2)}
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and ('anat_' + o.name) in bpy.data.texts and o.animation_data]
    if '--rigs' in opt: rigs = [o for o in rigs if o.name in opt['--rigs'].split(',')]
    clips = opt['--clips'].split(',') if '--clips' in opt else None
    if not rigs or ('--rigs' in opt and {r.name for r in rigs} != set(opt['--rigs'].split(','))):
        raise RuntimeError('Missing animated rig or anatomy data')
    full, bad = {}, 0
    for rig in rigs:
        rep = audit(rig, clips, pen=opt.get('--pen', '1') != '0'); full[rig.name] = rep
        for clip, r in rep.items():
            n = len(r['rom']) + len(r['pops']) + len(r['penetration_cm']); bad += n
            print(f'AUDIT {clip} frames {r["frames"][0]}..{r["frames"][1]}: ' + ('ok' if not n else f'{len(r["rom"])} out of range, {len(r["pops"])} jumps, {len(r["penetration_cm"])} arm-into-body'))
            for name, (ex, v, f, lo, hi) in sorted(r['rom'].items(), key=lambda x: -x[1][0]):
                print(f'    {name:28s} {v:+7.1f} deg at frame {f}  (range {lo:+.0f}..{hi:+.0f}, over by {ex:.1f})')
            for name, (a, f) in sorted(r['pops'].items(), key=lambda x: -x[1][0]): print(f'    jump {name:23s} {a} deg at frame {f}')
            for k, (d, b, f) in r['penetration_cm'].items(): print(f'    arm {k}: {b}, {d} cm deep at frame {f}')
    if '--json' in opt: open(opt['--json'], 'w').write(json.dumps(full, indent=1))
    found = {name for rep in full.values() for name in rep}
    print(f'AUDIT TOTAL {bad} problems in {len(rigs)} rigs, {len(found)} clips')
    if not found or (clips and set(clips) != found) or (not clips and not all(full.values())):
        raise RuntimeError('Missing animation clips')
    if '--min-clips' in opt and len(found) < int(opt['--min-clips']):
        raise RuntimeError('Incomplete animation library')
    if bad and '--check' in argv:
        raise RuntimeError(f'{bad} motion problems detected')

if __name__ == '__main__':
    main()
