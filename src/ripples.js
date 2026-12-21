import * as THREE from 'three';

// 桨叶入水、出水在水面推开的一圈圈涟漪（真改水面的坡度，倒影和高光跟着扭；river-detail.js 的 bladeRings 是画在水面上的浪线，两个一起用）。
// 每帧把还活着的涟漪画进一张跟着船走的小贴图：RG = 水面坡度（世界 x、z 方向），B = 桨落下那点的白沫。
// sierra-water.js 的 lakeNormal 按世界坐标读这张图。涟漪留在落桨的地方，船往前走，后面留下一串圈
const LIFE = 2.6;                      // 秒：一圈涟漪活多久
const SPAN = [96, 30];                 // 贴图盖住的水面（米）：沿赛道 96 m（船后 60 m、船前 36 m），横向 30 m（三条船时两边的泳道也盖住）
const SIZE = [1024, 320];              // 约 9 cm 一个像素，一个波长（0.5 m）五个多像素

export function paddleRipples(renderer, max = 256) {
  const rt = new THREE.WebGLRenderTarget(SIZE[0], SIZE[1], { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: false });
  const rect = new THREE.Vector4(0, -SPAN[1] / 2, 1 / SPAN[0], 1 / SPAN[1]);   // x0, z0, 1/宽, 1/高
  const clock = { value: 0 };
  const geo = new THREE.InstancedBufferGeometry(); geo.copy(new THREE.PlaneGeometry(2, 2)); geo.instanceCount = max;
  const rip = new THREE.InstancedBufferAttribute(new Float32Array(max * 4).fill(-99), 4); rip.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('rip', rip);
  const mat = new THREE.ShaderMaterial({
    uniforms: { clock, rect: { value: rect } },
    depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    vertexShader: /* glsl */ `
      attribute vec4 rip;            // 落点 x、z，开始时刻，力度
      uniform float clock; uniform vec4 rect;
      varying vec2 d; varying float age, amp;
      void main() {
        age = clock - rip.z; amp = rip.w;
        if (age < 0.0 || age > ${LIFE.toFixed(2)}) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }   // 死了的不画
        float R = 0.25 + 0.8 * age + 3.0 * (0.22 + 0.12 * age);                                              // 这一刻波包最外沿
        vec2 c = rip.xy - vec2(0.12 * age, 0.0);                                                             // 跟着水慢慢往后漂（和浪线一样）
        d = position.xy * R;
        vec2 uv = (c + d - rect.xy) * rect.zw;
        gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      varying vec2 d; varying float age, amp;
      void main() {
        float r = length(d), R = 0.25 + 0.8 * age, s = 0.22 + 0.12 * age, u = (r - R) / s, k = 12.566;   // 波长 0.5 m
        float A = amp * 0.16 * exp(-1.5 * age) / sqrt(1.0 + R);                                              // 越扩越弱
        float e = exp(-u * u), ph = k * (r - R);
        float dh = A * e * (-2.0 * u / s * cos(ph) - k * sin(ph));                                           // 高度沿半径的导数
        vec2 slope = r > 1e-3 ? d / r * dh : vec2(0.0);
        float foam = amp * 0.7 * exp(-2.6 * age) * exp(-r * r / 0.12);
        gl_FragColor = vec4(slope, foam, 0.0);
      }`,
  });
  const mesh = new THREE.Mesh(geo, mat); mesh.frustumCulled = false;
  const scene = new THREE.Scene(); scene.add(mesh);
  const cam = new THREE.Camera();
  let next = 0, lastAt = -99, dirty = true; const cc = new THREE.Color();
  const uniforms = { rippleTex: { value: rt.texture }, rippleRect: { value: rect } };
  return {
    uniforms,
    add(x, z, power) {
      rip.setXYZW(next, x, z, clock.value, Math.min(1.2, power)); rip.needsUpdate = true;
      next = (next + 1) % max; lastAt = clock.value;
    },
    // 每帧：t 场景时钟，cx 船队在哪（贴图跟着走）
    update(t, cx) {
      clock.value = t; rect.x = cx - 60;
      const live = t - lastAt < LIFE + 0.1;
      if (!live && !dirty) return;                       // 没有活着的涟漪：清过一次就不再画
      const prev = renderer.getRenderTarget(), ca = renderer.getClearAlpha(); renderer.getClearColor(cc);
      renderer.setRenderTarget(rt); renderer.setClearColor(0x000000, 0); renderer.clear(true, false, false);
      if (live) renderer.render(scene, cam);
      renderer.setRenderTarget(prev); renderer.setClearColor(cc, ca);
      dirty = live;
    },
    dispose() { rt.dispose(); geo.dispose(); mat.dispose(); },
  };
}
