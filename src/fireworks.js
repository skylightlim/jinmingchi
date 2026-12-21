import * as THREE from 'three';

// 冲线后的烟花，用 three.quarks 0.16（vendor/quarks，MIT）画：水面升起一颗拖尾的火流星，到顶炸开一团拖尾的火花，花瓣快灭时末梢闪一圈白星。
// 场景就绪后才在后台载入（不拖慢开场）；没载到时 scene3d 还用原来的圆点火花。烟花也照常倒映在水里（水的倒影把整个场景再画一遍）
const RISE = 0.9;      // 秒：火流星升到顶
const PULL = 4.2;      // m/s²：火花往下坠（比重力小：火花有阻力、还在烧）

function strip(w, h, f) {   // 小贴图：f(u, v) -> 0..1 的亮度（白色，透明度 = 亮度）
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'), im = g.createImageData(w, h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const a = f((x + 0.5) / w, (y + 0.5) / h), i = (y * w + x) * 4; im.data[i] = im.data[i + 1] = im.data[i + 2] = 255; im.data[i + 3] = Math.round(255 * Math.max(0, Math.min(1, a))); }
  g.putImageData(im, 0, 0); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export async function loadFireworks(scene) {
  const Q = await import('../vendor/quarks/three.quarks.esm.js');
  const batch = new Q.BatchedRenderer(); batch.name = '烟花'; scene.add(batch);
  const add = { blending: THREE.AdditiveBlending, transparent: true, depthWrite: false };
  // 尾巴：横着中间亮两边软，顺着尾巴从尾梢（u=0）到头（u=1）渐亮
  const trail = new THREE.MeshBasicMaterial({ ...add, side: THREE.DoubleSide, map: strip(64, 16, (u, v) => (1 - (2 * v - 1) ** 2) * (0.15 + 0.85 * u ** 1.2)) });
  const V4 = (c, k) => new Q.Vector4(c.r * k, c.g * k, c.b * k, 1);
  const fadeOut = (hold) => new Q.Gradient([[new Q.Vector3(1, 1, 1), 0], [new Q.Vector3(1, 1, 1), 1]], [[1, 0], [1, hold], [0, 1]]);
  const down = () => new Q.ApplyForce(new Q.Vector3(0, -1, 0), new Q.ConstantValue(PULL));
  const pending = [];
  let clock = 0;
  function system(o, at, behaviors = [], rotX = 0) {
    const ps = new Q.ParticleSystem({ looping: false, autoDestroy: true, worldSpace: true, emissionOverTime: new Q.ConstantValue(0), ...o });
    for (const b of behaviors) ps.addBehavior(b);
    ps.emitter.position.copy(at); ps.emitter.rotation.x = rotX; scene.add(ps.emitter); ps.emitter.updateMatrixWorld(true); batch.addSystem(ps); return ps;   // 发射时就用它的世界矩阵：马上更新，不等下一次渲染
  }
  function burst(p, color) {
    system({ duration: 0.1, startLife: new Q.IntervalValue(1.3, 1.9), startSpeed: new Q.IntervalValue(6.5, 9.5), startSize: new Q.IntervalValue(0.07, 0.12),
      startColor: new Q.ConstantColor(V4(color, 4)), emissionBursts: [{ time: 0, count: new Q.ConstantValue(96), cycle: 1, interval: 0.01, probability: 1 }],
      shape: new Q.SphereEmitter({ radius: 0.15, thickness: 1, arc: Math.PI * 2 }), material: trail, renderMode: Q.RenderMode.Trail,
      rendererEmitterSettings: { startLength: new Q.ConstantValue(18), followLocalOrigin: false } },
    p, [down(), new Q.SpeedOverLife(new Q.PiecewiseBezier([[new Q.Bezier(1, 0.62, 0.5, 0.45), 0]])), new Q.ColorOverLife(fadeOut(0.55))]);
    pending.push({ at: clock + 1.15, fn: () => system({ duration: 0.35, startLife: new Q.IntervalValue(0.2, 0.45), startSpeed: new Q.IntervalValue(1.5, 2.5), startSize: new Q.IntervalValue(0.08, 0.14),
      startColor: new Q.ConstantColor(new Q.Vector4(4.5, 4.2, 3.6, 1)), emissionBursts: [{ time: 0, count: new Q.ConstantValue(40), cycle: 1, interval: 0.01, probability: 1 }],
      shape: new Q.SphereEmitter({ radius: 7.2, thickness: 0.25, arc: Math.PI * 2 }), material: trail, renderMode: Q.RenderMode.Trail,
      rendererEmitterSettings: { startLength: new Q.ConstantValue(5), followLocalOrigin: false } },
    p.clone().add(new THREE.Vector3(0, -2.4, 0)), [new Q.ColorOverLife(fadeOut(0.3))]) });   // 末梢的白星（花瓣这时已经坠了两米多）
  }
  return {
    batch,
    // 从 p 正下方的水面升起，RISE 秒后在 p 炸开；onBurst 那一刻回调（放响声）
    launch(p, color, onBurst) {
      const from = new THREE.Vector3(p.x + (Math.random() - 0.5), 0.3, p.z), h = p.y - from.y, v0 = h / RISE + PULL * RISE / 2;
      system({ duration: 0.05, startLife: new Q.ConstantValue(RISE), startSpeed: new Q.ConstantValue(v0), startSize: new Q.ConstantValue(0.06),
        startColor: new Q.ConstantColor(new Q.Vector4(3, 2.0, 0.9, 1)), emissionBursts: [{ time: 0, count: new Q.ConstantValue(1), cycle: 1, interval: 0.01, probability: 1 }],
        shape: new Q.ConeEmitter({ radius: 0.01, angle: 0.02, thickness: 1, arc: Math.PI * 2 }), material: trail, renderMode: Q.RenderMode.Trail,
        rendererEmitterSettings: { startLength: new Q.ConstantValue(9), followLocalOrigin: false } }, from, [down()], -Math.PI / 2);   // 锥形发射器朝本地 +Z 发，转成朝上
      pending.push({ at: clock + RISE, fn: () => { burst(p, color); onBurst?.(p); } });
    },
    update(dt) {
      clock += dt;
      for (let i = pending.length - 1; i >= 0; i--) if (pending[i].at <= clock) { const f = pending[i].fn; pending.splice(i, 1); f(); }
      batch.update(dt);
    },
  };
}
