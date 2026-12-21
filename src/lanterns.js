import { finishModel, finishKey } from "./surfaces.js";
// 灯笼真的照亮周围：几百盏灯（灯杆、彩棚、欢门、檐下灯笼、亮着的店门、泳道浮灯、终点标竿的灯）各当一盏点光源。
// three 自带的点光源每盏都要在每个像素上算一遍，几百盏画不动；这里按「分格列灯」的办法（Forward+ 那一路）：
//  · 灯的位置、颜色强度写进一张浮点贴图（每盏两格：xyz + 照多远，rgb×强度 + 闪烁相位）
//  · 地面按 4 m 分格，每格列出照得到它的最多 12 盏（按对这格的亮度排，取最亮的），也写进一张贴图
//  · 每个受光材质的片段着色器里，按像素的世界坐标找到所在的格，只算这格列出的几盏：用材质自己的受光函数（RE_Direct），
//    所以皮肤的透光、柳叶的透光、金属的高光都对，和 three 的点光源同一个衰减公式
// 灯不投影子（灯笼的光本来就软，地面、墙上一片暖光就够）。灯的位置来自 env.glb 的点云 LampBig / LampMid / LampRow / LampDoor（blender/env.py 的 LAMPS），
// 浮灯和标竿的灯在 scene3d.js 摆的时候加。所有受光材质在第一次编着色器之前要过一遍 patch（scene3d 载入时整场过一遍；后建的人群在编译前再过一遍）
import * as THREE from 'three';

// 每种灯：强度（坎德拉，和 three 点光源同一单位）、照多远（米，越往外越暗，到这里正好为 0）、颜色
export const KINDS = {
  LampBig: { I: 8, R: 10, c: 0xffb87c },    // 灯杆上的大灯笼、起点灯柱
  LampMid: { I: 5, R: 8, c: 0xffb87c },      // 彩棚、欢门、仙桥栏杆上的灯
  LampRow: { I: 2.4, R: 5.5, c: 0xffb070 },  // 檐下一排小灯笼（每三盏算一盏）、后街门口的灯
  LampDoor: { I: 3.5, R: 7, c: 0xffc08a },     // 店里透出来的光（开着的门）
  Buoy: { I: 2.2, R: 4.5, c: 0xffb87c },     // 泳道浮灯
  Pole: { I: 5, R: 7, c: 0xffb87c },         // 终点标竿上的灯
};
const CELL = 4, K = 12, LW = 256;

const PARS = /* glsl */`
uniform highp sampler2D uLanL;
uniform highp sampler2D uLanG;
uniform vec4 uLanBox;   // 分格的起点 x、z，1/格宽，（空）
uniform float uLanT;    // 时间（闪烁）
uniform float uLanK;    // 总亮度（0 = 全关）
`;
const LOOP = /* glsl */`
#if defined( RE_Direct )
if ( uLanK > 0.0 ) {
  vec3 lanW = ( geometryPosition - viewMatrix[ 3 ].xyz ) * mat3( viewMatrix );   // 像素的世界坐标
  ivec2 lanC = ivec2( floor( ( lanW.xz - uLanBox.xy ) * uLanBox.z ) ), lanS = textureSize( uLanG, 0 );
  if ( lanC.x >= 0 && lanC.y >= 0 && lanC.x * 3 < lanS.x && lanC.y < lanS.y ) {
    for ( int lt = 0; lt < 3; lt ++ ) {
      vec4 ids = texelFetch( uLanG, ivec2( lanC.x * 3 + lt, lanC.y ), 0 );
      if ( ids.x < 0.0 ) break;
      for ( int lj = 0; lj < 4; lj ++ ) {
        float id = lj == 0 ? ids.x : lj == 1 ? ids.y : lj == 2 ? ids.z : ids.w;
        if ( id < 0.0 ) break;
        int ii = int( id + 0.5 );
        ivec2 tc = ivec2( ( ii % ${LW} ) * 2, ii / ${LW} );
        vec4 L0 = texelFetch( uLanL, tc, 0 ), L1 = texelFetch( uLanL, tc + ivec2( 1, 0 ), 0 );
        vec3 d = L0.xyz - lanW; float dist = length( d );
        if ( dist < L0.w ) {
          IncidentLight lan;
          lan.direction = mat3( viewMatrix ) * ( d / dist );
          lan.color = L1.rgb * ( uLanK * ( 1.0 + 0.05 * sin( uLanT * 8.3 + L1.w ) + 0.035 * sin( uLanT * 19.7 + L1.w * 2.7 ) ) * getDistanceAttenuation( max( dist, 0.4 ), L0.w, 2.0 ) );
          lan.visible = true;
          RE_Direct( lan, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
        }
      }
    }
  }
}
#endif
`;

// 窗纸（env.glb 的 WinPaper，blender/detail.py win_row）：顶点色 Glow = 这间屋的灯照到这扇窗多亮（灯在屋里某处，近的几扇亮、远的暗，有的屋没点灯）。
// 只乘自发光：窗纸、木棂本身的颜色（被外面灯笼照到的那部分）不跟着变暗
const WIN_DONE = new WeakSet();
export function winMat(m) {
  if (WIN_DONE.has(m)) return; WIN_DONE.add(m);
  const prev = m.onBeforeCompile, pk = m.customProgramCacheKey;
  m.onBeforeCompile = function (sh, r) {
    prev.call(this, sh, r);
    sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', '')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n#ifdef USE_COLOR\n\ttotalEmissiveRadiance *= vColor.r;\n#endif');
  };
  m.customProgramCacheKey = function () { return pk.call(this) + '|win'; };
}

export class Lanterns {
  constructor() {
    this.pts = []; this.done = new WeakSet();
    this.U = { uLanL: { value: null }, uLanG: { value: null }, uLanBox: { value: new THREE.Vector4() }, uLanT: { value: 0 }, uLanK: { value: 1 } };
  }
  add(x, y, z, kind, gain = 1) { const k = KINDS[kind]; this.pts.push({ x, y, z, I: k.I * gain, R: k.R, c: new THREE.Color(k.c), kind }); }
  // env.glb 里的灯位点云：读完从场景里拿掉
  fromEnv(root) {
    const v = new THREE.Vector3(); root.updateMatrixWorld(true);
    for (const kind of ['LampBig', 'LampMid', 'LampRow', 'LampDoor']) {
      const o = root.getObjectByName(kind); if (!o?.geometry) { console.warn('[jmc] env.glb 里没有灯位点云', kind); continue; }
      const a = o.geometry.attributes.position;
      for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld); this.add(v.x, v.y, v.z, kind); }
      o.removeFromParent(); o.geometry.dispose();
    }
  }
  build() {
    const P = this.pts, n = P.length; if (!n) return;
    const LH = Math.ceil(n / LW), L = new Float32Array(LW * 2 * LH * 4);
    P.forEach((p, i) => L.set([p.x, p.y, p.z, p.R, p.c.r * p.I, p.c.g * p.I, p.c.b * p.I, (i * 2.399) % 6.283], (Math.floor(i / LW) * LW * 2 + (i % LW) * 2) * 4));
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const p of P) { x0 = Math.min(x0, p.x - p.R); x1 = Math.max(x1, p.x + p.R); z0 = Math.min(z0, p.z - p.R); z1 = Math.max(z1, p.z + p.R); }
    const nx = Math.ceil((x1 - x0) / CELL), nz = Math.ceil((z1 - z0) / CELL), cells = Array.from({ length: nx * nz }, () => []);
    P.forEach((p, i) => {
      for (let cz = Math.max(0, Math.floor((p.z - p.R - z0) / CELL)); cz <= Math.min(nz - 1, Math.floor((p.z + p.R - z0) / CELL)); cz++)
        for (let cx = Math.max(0, Math.floor((p.x - p.R - x0) / CELL)); cx <= Math.min(nx - 1, Math.floor((p.x + p.R - x0) / CELL)); cx++) {
          const bx = x0 + cx * CELL, bz = z0 + cz * CELL, dx = Math.max(bx - p.x, 0, p.x - bx - CELL), dz = Math.max(bz - p.z, 0, p.z - bz - CELL), h = Math.hypot(dx, dz);
          if (h >= p.R) continue;
          const d2 = h * h + (p.y - 1.5) ** 2, f = (1 - (h / p.R) ** 4) ** 2;   // 这盏灯对这格最近处（人那么高）有多亮，按它排
          cells[cz * nx + cx].push([p.I * f / Math.max(d2, 0.25), i]);
        }
    });
    const G = new Float32Array(nx * 3 * nz * 4).fill(-1); let full = 0, most = 0;
    cells.forEach((c, j) => { c.sort((a, b) => b[0] - a[0]); most = Math.max(most, c.length); if (c.length > K) full++; c.slice(0, K).forEach(([, i], s) => { G[j * K + s] = i; }); });
    const tex = (data, w, h) => { const t = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.FloatType); t.minFilter = t.magFilter = THREE.NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; return t; };
    this.U.uLanL.value = tex(L, LW * 2, LH); this.U.uLanG.value = tex(G, nx * 3, nz); this.U.uLanBox.value.set(x0, z0, 1 / CELL, 0);
    console.info(`[jmc] 灯笼光：${n} 盏，${nx}×${nz} 格，一格最多 ${most} 盏照到（${full} 格超过 ${K} 盏，只算最亮的 ${K} 盏）`);
  }
  // 给一个受光材质加上灯笼光（原来的 onBeforeCompile 照旧先跑；同一个材质只加一次）
  patch(mat) {
    if (this.done.has(mat) || !(mat.isMeshStandardMaterial || mat.isMeshLambertMaterial || mat.isMeshPhongMaterial || mat.isMeshToonMaterial)) return;
    this.done.add(mat);
    const U = this.U, prev = mat.onBeforeCompile, pk = mat.customProgramCacheKey, base = pk === THREE.Material.prototype.customProgramCacheKey ? prev.toString() : null;
    mat.onBeforeCompile = function (sh, r) {
      prev.call(this, sh, r);
      finishModel(mat, sh);
      Object.assign(sh.uniforms, U);
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + PARS).replace('#include <lights_fragment_end>', LOOP + '\n#include <lights_fragment_end>');
    };
    mat.customProgramCacheKey = () => (base ?? pk.call(mat)) + "|lan|" + finishKey(mat.name);
  }
  patchScene(root) { root.traverse((o) => { if (o.material) for (const m of [].concat(o.material)) this.patch(m); }); }
}
