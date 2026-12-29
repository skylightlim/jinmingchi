// 龙舟的物理。船身是 Rapier（https://github.com/dimforge/rapier）里的一个刚体：质量、转动惯量、动量都由它积分；
// 水和人给船的力在这里算，每一小步加一次：
//   浮力：船头、船尾、两舷四个点像弹簧一样托着（吃得越深托得越多，带阻尼），水面有几道小浪；
//   阻力：往前走 c1·v + c2·v|v|（停了桨船还滑出去几米），横着走、原地打转的阻力大（船底龙骨）；
//   桨：每一桨从入水到出水，在那支桨叶的位置往前推，力按半个正弦起落，推力在重心下面，所以船头跟着微微抬一下。
//       推多大由「比分该到哪」定：入水那一刻看比分的位置和速度，算这一下要补多少速度——
//       船的位置跟着比分走（差一米以内），每一下桨往前窜一下，停桨就滑行；
//   舵手：把船头摆正、守在自己的水道；候场：拴在起点；开马达回起点：顺着路线带着走（浮沉照算）。
// 莲花灯（floaters）也在这个世界里：每盏一个两公斤的小刚体，只在水面上平移、绕竖轴转。船身有一块和吃水线一样形状的碰撞体，
// 只用来推灯（密度 0，不改船的质量、惯量；灯那么轻，回推船的力可以不计），所以船开过去灯被拨开、彼此挤开，不会穿过去；
// 两岸有墙挡着；水流把灯往 +x 带，被推出自己那片水的灯慢慢漂回去。船和船之间不碰（碰撞分组）。
// 坐标和场景一样：x 沿赛道，y 向上，z 横向；船头朝 +x，船身原点在吃水线上。
import RAPIER from '../vendor/rapier/rapier.mjs';

export const PHY = {
  M: 800,                              // 船 + 六个人（kg）
  I: { x: 140, y: 8150, z: 8100 },     // 转动惯量：绕 x 横摇、绕 y 转向、绕 z 纵摇（约 11 米长、1.2 米宽）
  COM: 0.25,                           // 重心在船身原点上方（米）
  BUOY: [[4.2, 0], [-4.2, 0], [0, 0.55], [0, -0.55]], // 浮力点（船身坐标 x, z），和重心一样高
  WN: 4.4, ZETA: 0.25,                 // 浮沉的固有角频率、阻尼比
  WAVES: [[0.011, 1.15, 0.3], [0.014, 1.6, 2.1], [0.007, 2.1, 4.0]], // 小浪：振幅（米）、角频率、方向
  ROCK: 0.006,                         // 人在船上动，船轻轻横摇（弧度）
  C1: 0.25, C2: 0.06,                  // 往前的阻力（每 kg）：c1·v + c2·v|v|
  LAT: 3, YAWD: 3,                     // 横着走、转向的阻尼（龙骨）
  LANE: 0.8, YAWK: 4,                  // 舵手：回水道中线、摆正船头
  MOOR: [0.8, 1.2],                    // 候场拴在起点：弹簧、阻尼
  TC: 1.6, TS: 2.0,                    // 追比分：位置差几秒补上；比分速度的平滑时间
  BIAS: 0.4,                           // 船瞄着比分后面这么多米：漏了几桨时滑行的船少跑到比分前头，冲线先后和比分一致
  HOLD: 0.9,                           // 比完了输的一船压桨（桨叶竖在水里）把船停住：多出来的阻力（每秒）
  JMIN: 0.08,                          // 每拍全队至少给的速度（m/s）：停过桨、船滑到比分前头了，再划也还是往前走一点
  ROLL: 0.012,                         // 单边划桨带出的一点横摇（力臂，米）
  TRACK: [2.5, 3],                     // 开马达回起点：跟路线位置、船头的增益
  H: 1 / 90,                           // 积分步长上限（秒）
};
// 碰撞分组：高 16 位是「我是谁」，低 16 位是「我跟谁碰」
const GB = 1, GL = 2, GW = 4, grp = (me, hit) => (me << 16) | hit;
// 船身在吃水线附近的样子（和 scene3d.js 里藏水面的 inHull 一样：x -6..6，半宽 0.66·sin(πu)^0.55）
function hullPoints() {
  const pts = [];
  for (let i = 0; i <= 12; i++) {
    const u = i / 12, x = -6 + 12 * u, w = 0.66 * Math.pow(Math.max(0.03, Math.sin(Math.PI * u)), 0.55);
    for (const y of [-0.45, 0.35]) for (const z of [-w, w]) pts.push(x, y, z);
  }
  return new Float32Array(pts);
}
const G = 9.81, NB = PHY.BUOY.length;
const KB = (PHY.M * PHY.WN * PHY.WN) / NB, CB = (2 * PHY.ZETA * PHY.M * PHY.WN) / NB, D0 = (PHY.M * G) / (KB * NB);
const KR = PHY.BUOY.reduce((s, [, z]) => s + KB * z * z, 0); // 横摇的回正刚度

// 水面相对静水面的高度、升降速度
function wave(x, z, t) {
  let h = 0, dh = 0;
  for (const [a, w, th] of PHY.WAVES) {
    const ph = ((w * w) / G) * (x * Math.cos(th) + z * Math.sin(th)) - w * t;
    h += a * Math.sin(ph); dh -= a * w * Math.cos(ph);
  }
  return [h, dh];
}
// 用四元数 q 转向量 (x, y, z)
function rot(q, x, y, z) {
  const tx = 2 * (q.y * z - q.z * y), ty = 2 * (q.z * x - q.x * z), tz = 2 * (q.x * y - q.y * x);
  return { x: x + q.w * tx + (q.y * tz - q.z * ty), y: y + q.w * ty + (q.z * tx - q.x * tz), z: z + q.w * tz + (q.x * ty - q.y * tx) };
}
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const drag = (v) => PHY.C1 * v + PHY.C2 * v * Math.abs(v);
// 船头的水平朝向
function heading(q) { const h = rot(q, 1, 0, 0), l = Math.hypot(h.x, h.z) || 1; return [h.x / l, h.z / l]; }

export class BoatPhysics {
  // starts：每条船起始时船身原点的位置（y = 静水里停稳时的高度）
  static async create(starts) { await RAPIER.init(); return new BoatPhysics(starts); }
  constructor(starts) {
    this.world = new RAPIER.World({ x: 0, y: -G, z: 0 });
    this.boats = starts.map((s, i) => {
      const body = this.world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(s.x, s.y, s.z).setCanSleep(false)
        .setAdditionalMassProperties(PHY.M, { x: 0, y: PHY.COM, z: 0 }, PHY.I, { x: 0, y: 0, z: 0, w: 1 }));
      this.world.createCollider(RAPIER.ColliderDesc.convexHull(hullPoints()).setDensity(0).setFriction(0.2).setCollisionGroups(grp(GB, GL)), body);
      return { body, y0: s.y, drives: [], xs: s.x, vs: 0, mode: null, c: null, rock: i * 2.1 };
    });
    this.floats = [];
  }
  // 莲花灯：items[i] = { x, z, rot, zlo, zhi, sp }，(zlo, zhi) 是它那片水（被推出去了往回漂），sp 是水流速度；r 是灯的半径，banks 是两岸水边的 z
  addFloaters(items, r, banks) {
    for (const z of banks) {
      const wall = this.world.createRigidBody(RAPIER.RigidBodyDesc.fixed().setTranslation(100, 0, z + Math.sign(z) * 1));
      this.world.createCollider(RAPIER.ColliderDesc.cuboid(400, 1, 1).setCollisionGroups(grp(GW, GL)), wall);
    }
    for (const it of items) {
      const body = this.world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(it.x, 0, it.z)
        .setRotation({ x: 0, y: Math.sin(it.rot / 2), z: 0, w: Math.cos(it.rot / 2) })
        .enabledTranslations(true, false, true).enabledRotations(false, true, false).setLinearDamping(0.9).setAngularDamping(1.5).setCanSleep(false));
      this.world.createCollider(RAPIER.ColliderDesc.cylinder(0.12, r).setMass(2).setFriction(0.3).setRestitution(0.15).setCollisionGroups(grp(GL, GB | GL | GW)), body);
      body.setAngvel({ x: 0, y: (it.spin ?? 0.1), z: 0 }, true);
      this.floats.push({ body, it });
    }
  }
  // 灯漂出 x1 就从 x0 再漂进来
  wrapFloaters(x0, x1) {
    for (const F of this.floats) {
      const p = F.body.translation();
      if (p.x > x1) F.body.setTranslation({ x: p.x - (x1 - x0), y: 0, z: p.z }, true);
    }
  }
  readFloater(i) { const b = this.floats[i].body, p = b.translation(), q = b.rotation(); return { x: p.x, z: p.z, yaw: 2 * Math.atan2(q.y, q.w) }; }
  _floatForces() {
    for (const F of this.floats) {
      const b = F.body, p = b.translation(), v = b.linvel(), it = F.it, m = 2;
      const dz = p.z < it.zlo ? it.zlo - p.z : p.z > it.zhi ? it.zhi - p.z : 0;
      b.resetForces(true);
      // 水流：阻尼 0.9/s 下稳在 sp；被推出自己那片水的往回漂（像弹簧，很软）
      b.addForce({ x: m * 0.9 * it.sp, y: 0, z: m * 0.12 * dz - (dz ? m * 0.4 * v.z : 0) }, true);
    }
  }
  // 直接放到某处，停稳、摆正（表演赛被打断、马达回程被跳过）
  place(i, x, z, yaw = 0) {
    const B = this.boats[i], b = B.body;
    b.setTranslation({ x, y: B.y0, z }, true); b.setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) }, true);
    b.setLinvel({ x: 0, y: 0, z: 0 }, true); b.setAngvel({ x: 0, y: 0, z: 0 }, true);
    B.drives.length = 0; B.xs = x; B.vs = 0;
  }
  // 一桨：a..b 是桨叶在水里的时刻（场景时钟），p 是桨叶上的受力点（船身坐标），share 是这一桨占全队的几分之一，pow 是力度
  drive(i, a, b, p, share, pow = 1) { this.boats[i].drives.push({ a, b: Math.max(b, a + 0.12), p, share, pow, J: null }); }
  // 走到场景时刻 t（这一帧 dt 秒）。ctl[i] = { mode, lane, x0, xs, path }：
  //   mode 'race' 比赛（桨推、舵手守道），'free' 滑行（舵手守道），'moor' 拴在 x0，'path' 跟着 path = { x, z, yaw, vx, vz, wy } 走
  //   xs：比分对应的船身位置（只有 race 用）；hold：压桨停船
  step(t, dt, ctl) {
    if (!(dt > 0)) return;
    ctl.forEach((c, i) => {
      const B = this.boats[i];
      if (c.mode === 'race') {
        if (B.mode !== 'race') { B.xs = c.xs; B.vs = 0; }
        B.vs += (c.xs - B.xs - B.vs * dt) / PHY.TS; B.xs = c.xs; // 比分往前走的速度（平滑）
      } else B.drives.length = 0; // 不比赛时桨不推船（比完了在欢呼、歇着）
      B.mode = c.mode; B.c = c;
    });
    const n = Math.max(1, Math.ceil(dt / PHY.H - 1e-6)), h = dt / n;
    this.world.timestep = h;
    for (let s = 0; s < n; s++) {
      const tau = t - dt + h * s;
      for (const B of this.boats) this._forces(B, tau, h, t);
      if (this.floats.length) this._floatForces();
      this.world.step();
    }
    for (const B of this.boats) if (B.drives.length) B.drives = B.drives.filter((d) => d.b > t);
  }
  _forces(B, tau, h, tEnd) {
    const b = B.body, c = B.c, p = b.translation(), q = b.rotation(), v = b.linvel(), w = b.angvel(), M = PHY.M, I = PHY.I;
    b.resetForces(true); b.resetTorques(true);
    const [ux, uz] = heading(q), sx = -uz, sz = ux, yaw = Math.atan2(-uz, ux), vf = v.x * ux + v.z * uz, vl = v.x * sx + v.z * sz;
    // 力和力矩都在这里对重心合好，最后一次交给 Rapier（addForceAtPoint 按 Rapier 存着的重心算力矩，
    // 第一步之前、瞬移之后那个重心还是旧的，会凭空甩出一个大力矩）
    const cm = rot(q, 0, PHY.COM, 0), tm = tau + h / 2;
    let fx = 0, fy = 0, fz = 0, tx = 0, ty = 0, tz = 0;
    // 浮力：每个点吃水越深托得越多，按这个点相对水面的升降速度加阻尼
    for (const [bx, bz] of PHY.BUOY) {
      const r = rot(q, bx, 0, bz), Py = p.y + cm.y + r.y, Px = p.x + cm.x + r.x, Pz = p.z + cm.z + r.z; // r：从重心到这个点
      const vy = v.y + w.z * r.x - w.x * r.z, [hw, dhw] = wave(Px, Pz, tm);
      const f = KB * (B.y0 + PHY.COM + hw - Py + D0) - CB * (vy - dhw);
      if (f > 0) { fy += f; tx -= r.z * f; tz += r.x * f; }
    }
    let tr = KR * PHY.ROCK * Math.sin(0.9 * tm + B.rock); // tr：绕船身纵轴的横摇力矩
    if (c.mode === 'path') {
      // 开马达回起点：水平方向顺着路线（速度跟上，偏了往回拉），浮沉、俯仰、横摇仍是物理
      const P = c.path, k = PHY.TRACK, lag = tEnd - (tau + h);
      b.setLinvel({ x: P.vx + k[0] * (P.x - P.vx * lag - p.x), y: v.y, z: P.vz + k[0] * (P.z - P.vz * lag - p.z) }, true);
      b.setAngvel({ x: w.x, y: P.wy + k[1] * wrap(P.yaw - P.wy * lag - yaw), z: w.z }, true);
    } else {
      const dr = drag(vf);
      fx -= M * (dr * ux + PHY.LAT * vl * sx); fz -= M * (dr * uz + PHY.LAT * vl * sz);
      ty -= I.y * (PHY.YAWD * w.y + PHY.YAWK * wrap(yaw)); // 舵手摆正船头
      fz -= M * PHY.LANE * (p.z - c.lane);                  // 守在水道中线
      if (c.mode === 'moor') fx -= M * (PHY.MOOR[0] * (p.x - c.x0) + PHY.MOOR[1] * v.x);
      if (c.hold) { fx -= M * PHY.HOLD * vf * ux; fz -= M * PHY.HOLD * vf * uz; }
      if (c.mode === 'race') for (const d of B.drives) {
        if (tm < d.a || tm >= d.b) continue;
        const T = d.b - d.a;
        if (d.J === null) d.J = Math.max(PHY.JMIN, Math.max(0, B.vs + (B.xs - PHY.BIAS - p.x) / PHY.TC) - vf + drag(vf) * T) * d.share * d.pow;
        const f = (M * d.J * Math.PI) / (2 * T) * Math.sin((Math.PI * (tm - d.a)) / T), r = rot(q, d.p.x, d.p.y - PHY.COM, d.p.z), Fx = f * ux, Fz = f * uz;
        fx += Fx; fz += Fz; tx += r.y * Fz; ty += r.z * Fx - r.x * Fz; tz -= r.y * Fx; // 推力在桨叶上：对重心的力矩（船头微抬、单边推时船头偏）
        tr -= Math.sign(d.p.z) * f * PHY.ROLL; // 划桨那一侧的人把身子挂在桨上，那一舷微微浮起
      }
    }
    b.addForce({ x: fx, y: fy, z: fz }, true);
    b.addTorque({ x: tx + ux * tr, y: ty, z: tz + uz * tr }, true);
  }
  // 船身原点的位置、朝向（四元数）、船头水平朝向角、往前的速度
  read(i) {
    const b = this.boats[i].body, p = b.translation(), q = b.rotation(), v = b.linvel(), [ux, uz] = heading(q);
    return { x: p.x, y: p.y, z: p.z, q, yaw: Math.atan2(-uz, ux), vf: v.x * ux + v.z * uz };
  }
}
