// 柳叶的着色（env.glb 的 WillowLeaf：柳丝、叶簇都是带透明贴图的面片，blender/env.py 的 willow / willow_atlas_texture）。
// 顶点色不当颜色用：r 遮蔽（树冠里面暗），g 离挂点的距离 / 3.5 m（风吹摆动的权重），b 在这根柳丝上走了几成（梢头渐隐）。
//  · 风：柳丝越往梢头摆得越开，相邻的柳丝跟着一阵阵风一起摆（相位按位置连续变化，不是各摆各的）
//  · 透明边：MSAA 下用「透明度转覆盖率」（alpha to coverage）：近处把贴图边缘锐化成一像素宽的软边，
//    远处贴图缩小成小 mip，透明度本身就是叶子的覆盖率，原样交给 MSAA 抖出来（不然远处的树越缩越秃）；没有 MSAA 的画质照旧按 0.5 裁
//  · 法线：Blender 里设成从树冠中心往外（像一团叶子），正反两面都用同一个，不按朝向翻
//  · 透光：灯在树冠后面时，叶子透出黄绿的光（往灯的方向看最亮）；正面用包裹漫反射，受光柔和
import * as THREE from 'three';

export const LEAF = {
  uTime: { value: 0 },
  uWind: { value: new THREE.Vector2(0.85, 0.35) },   // 风往哪吹（世界 x、z），长度是强弱
  uA2C: { value: 1 },                                // 1：画进 MSAA 目标（高画质），用覆盖率；0：按 0.5 裁
};

const VS_PARS = /* glsl */`
uniform float uTime;
uniform vec2 uWind;
varying float vLeafVar;
`;
// 瓦片在 Blender 里已经按世界坐标烘好（物体变换是单位阵），position 就是世界坐标
const VS_SWAY = /* glsl */`
{
  // 同一阵风顺着河岸传开。梢头稍晚跟上，枝条两侧受到近乎相同的力。
  float g = clamp(color.g, 0., 1.), w = g * g * 3.5;
  float ph = dot(position.xz, vec2(.19, .08));
  float t = uTime - .42 * g;
  float gust = .56 + .26 * sin(.47 * t - ph) + .12 * sin(.79 * t - 1.8 * ph);
  float bend = .049 * gust + .014 * sin(1.46 * t - 2.1 * ph);
  float crossBend = .008 * sin(1.07 * t - 1.3 * ph + position.y * .23);
  vec2 side = vec2(-uWind.y, uWind.x);
  vec2 shift = uWind * bend + side * crossBend;
  transformed.xz += w * shift;
  transformed.y += (2. / 3.) * w * g * dot(shift, shift);
  vLeafVar = .5 + .25 * sin(ph*4. + position.y) + .25 * sin(dot(position.xz,vec2(-1.3,1.6)));
}
`;
const FS_PARS = /* glsl */`
uniform float uA2C;
varying float vLeafVar;
`;
const FS_COLOR = /* glsl */`
diffuseColor.rgb *= vColor.r * mix(vec3(0.9, 0.95, 0.9), vec3(1.12, 1.06, 0.82), vLeafVar);   // 遮蔽；一片片树叶的色相稍有不同（有的偏黄）
diffuseColor.a *= 1. - smoothstep(.77, 1., vColor.b);   // 梢头随距离平滑淡出
`;
const FS_ALPHA = /* glsl */`
{
  vec2 ts = vec2(textureSize(map, 0)), dx = dFdx(vMapUv * ts), dy = dFdy(vMapUv * ts);
  float lod = max(0.5 * log2(max(max(dot(dx, dx), dot(dy, dy)), 1e-8)), 0.0), far = smoothstep(1.0, 3.5, lod);
  // 细叶子在小 mip 里被平均成很淡的透明度（裁掉就秃了），按 mip 级数补回来；
  // 远处再多补一些：好几层柳丝叠着，覆盖率转出来的抖动图样每层都一样，叠不出更密，只好每层自己密一点
  // 视线贴近平面时长轴会跨过整张贴图。限制增益，避免空隙填满变成整片方块。
  float a = diffuseColor.a * (1.0 + .13 * min(lod, 4.));
  if (uA2C > 0.5) {
    float sharp = clamp((a - alphaTest) / max(fwidth(a), 1e-4) + 0.5, 0.0, 1.0);
    diffuseColor.a = mix(sharp, clamp(a * 1.22, 0., 1.), far);
    if (diffuseColor.a < 0.01) discard;
  } else {
    if (a < mix(alphaTest, 0.3, far)) discard;
    diffuseColor.a = 1.0;
  }
}
`;
const LEAF_LIGHT = /* glsl */`
void RE_Direct_Leaf( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
  float nl = dot( geometryNormal, directLight.direction );
  reflectedLight.directDiffuse += saturate( ( nl + 0.35 ) / 1.35 ) * directLight.color * BRDF_Lambert( material.diffuseColor );
  float fwd = pow( saturate( -dot( geometryViewDir, directLight.direction ) ), 4.0 );
  reflectedLight.directDiffuse += saturate( -nl ) * ( 0.25 + 0.75 * fwd ) * directLight.color * material.diffuseColor * vec3( 0.3, 0.36, 0.12 );
  reflectedLight.directSpecular += saturate( nl ) * directLight.color * BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material ) * 0.6;
}
#undef RE_Direct
#define RE_Direct RE_Direct_Leaf
`;

function sway(sh) {
  Object.assign(sh.uniforms, LEAF);
  sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + VS_PARS)
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + VS_SWAY);
}

// 月光阴影跟着同一根枝条移动，深度图没有 MSAA，按贴图透明度裁切。
export function willowDepth(m) {
  const depth = new THREE.MeshDepthMaterial({
    depthPacking: THREE.RGBADepthPacking, map: m.map, side: THREE.DoubleSide, alphaTest: m.alphaTest, vertexColors: true,
  });
  depth.onBeforeCompile = (sh) => {
    sway(sh);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vLeafTip;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvLeafTip = color.b;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vLeafTip;')
      .replace('#include <alphatest_fragment>', 'diffuseColor.a *= 1. - smoothstep(.77, 1., vLeafTip);\n#include <alphatest_fragment>');
  };
  depth.customProgramCacheKey = () => 'willowLeafDepth';
  return depth;
}

// m：载入后的 WillowLeaf 材质（瓦片合批之前调用：合批后的 BatchedMesh 用的还是这一个）
export function willowMat(m) {
  Object.assign(m, { transparent: false, alphaTest: 0.5, alphaToCoverage: true, side: THREE.DoubleSide, depthWrite: true, vertexColors: true });
  m.onBeforeCompile = (sh) => {
    sway(sh);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + FS_PARS)
      .replace('#include <color_fragment>', FS_COLOR)
      .replace('#include <alphatest_fragment>', FS_ALPHA)
      .replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('normal *= faceDirection;', ''))
      .replace('#include <lights_physical_pars_fragment>', '#include <lights_physical_pars_fragment>\n' + LEAF_LIGHT);
  };
  m.customProgramCacheKey = () => 'willowLeaf';
  return m;
}
