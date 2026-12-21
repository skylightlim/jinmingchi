// 每个人一张自己的脸（看客、候场走动的人、记者区、船上的桨手鼓手舵手共用）。
// 人都是同一副写实身体（Blender 里男、女各一个），在 Blender 雕好的脸上，再用顶点着色器按「这个人的种子」把头脸推一推——
//   头的宽窄长短、颧骨、下颌角、下巴前后宽窄、鼻梁高低、鼻头大小翘塌、鼻翼宽窄、嘴宽、唇厚、眉弓、额头、耳朵招不招风、两眼间距、
//   下半张脸长短、胖瘦（腮）、年纪（下颌松下来）；眼睑、眉形和嘴角随神态变化。法线按位移场的雅可比矩阵一起转（光照跟着脸形走）。
//   脸形的主要变化（头的长宽、下半张脸高低、嘴往前、下巴高低前后、额头、鼻子长短高低、两眼高低间距、嘴宽……）取自形体模型：
//   Anny 人体模型（NAVER LABS Europe）里 MakeHuman 的 78 个脸部修形随机组合成 4000 张脸，按正脸加权做主成分分析取前 12 个（占八成变化），
//   存成头部坐标里的三维网格（models/faces.bin，tools/faces/ 的脚本生成）；每人按种子给 12 个权重。手调的只留颧骨、下颌角、鼻翼、唇厚这些细处和胖瘦、年纪、神态。
// 颜色也按人变：肤色深浅冷暖（干活的晒得黑、仕女白）、两颊和鼻头的红、眼下的暗、唇色（仕女点绛唇，有的额上贴花钿）、
//   发色（黑、深棕，上了年纪花白）、胡子（八字须、山羊须、短络腮、连鬓须、胡茬）。
// 皮肤还换了光照：光在皮下散开，明暗交界处偏红、背光一侧不死黑（「包裹」漫反射，每个颜色通道包得不一样）。
// 头部坐标系：两眼中点为原点，x 朝前、y 朝上、z 朝人的右手，单位米（成年男性的尺寸；女性、小孩按眼距缩放）。
// 量自 Human Base Meshes 的写实男性（blender/realhuman.py）：眼球心 z ±0.033、鼻尖 (0.042, -0.035)、上唇 (0.033, -0.064)、
//   下巴 (0.022, -0.112)、下颌角约 (-0.035, -0.088, ±0.05)、耳 (-0.078, -0.02, ±0.08)、头顶 y 0.11、后脑 x -0.16。
import * as THREE from 'three';

// 材质底色（线性，和 Blender 里 realhuman.materials() 一样）：看客身上「皮肤头发等」烘成顶点色，按颜色认出哪是皮肤、头发、眉毛
const lin = (h) => new THREE.Color(h).toArray().map((v) => v.toFixed(5)).join(', ');   // THREE.Color 读十六进制时已经转成线性
const C_SKIN = lin('#e7b79d'), C_LIP = lin('#bd7166'), C_HAIR = lin('#15100d'), C_BROW = lin('#2b1f17'), C_EYE = '#d8cfc4';

// 种类：x 女性，y 小孩，z 留胡子的几率，w 年纪偏移
const KIND = {
  Scholar: [0, 0, 0.42, 0.14], Worker: [0, 0, 0.24, 0.05], Lady: [1, 0, 0, -0.08], Boy: [0, 1, 0, -1], Girl: [1, 1, 0, -1],
  Press: [0, 0, 0.18, -0.12], Anchor: [1, 0, 0, -0.15], Rower: [0, 0, 0.11, -0.12], Drummer: [0, 0, 0.36, 0.12], Steersman: [0, 0, 0.52, 0.25],
};
// 肤色偏移（-1 黑 … 1 白）：干活的、划船的晒得黑，仕女白；头发能不能变色（书生的幞头、鸭舌帽和头发一个颜色，那几种只改鬓角）
const TONE = { Scholar: 0.1, Worker: -0.4, Lady: 0.5, Boy: 0.1, Girl: 0.3, Press: -0.05, Anchor: 0.35, Rower: -0.45, Drummer: -0.35, Steersman: -0.55 };
const CAPPED = { Scholar: 1, Press: 1 };

export const FACE_VS_PARS = /* glsl */`
uniform vec4 uFaceFrame;   // 两眼中点（模型静止姿势坐标）、头的缩放
uniform vec4 uFaceKind;    // 女性、小孩、留胡子的几率、年纪偏移
uniform vec4 uFaceKind2;   // x 肤色偏移，y 头发能整个变色（0：只改鬓角）
#ifndef FACE_INSTANCED
uniform float uFaceSeed;
uniform float uFaceJoy;
#endif
varying vec3 vFaceQ;       // 头部坐标（没推之前的，脸上画胡子、唇色用）
varying vec4 vFaceA;       // x 胡子样式，y 胡子浓淡，z 唇色，w 脸红
varying vec4 vFaceB;       // rgb 肤色乘子，w 花白
varying vec3 vFaceM;       // 这一点是不是：x 皮肤、y 头发、z 眉毛
varying vec3 vFaceH;       // 发色（胡子、眉毛也用它）
#ifdef FACE_TEX
uniform sampler2D map;
#endif
// WebGL2 整数哈希，同一张脸在不同精度、不同着色程序间保持一致。
float fH(float s, float k) {
  uint h = floatBitsToUint(s) ^ (floatBitsToUint(k) * 2654435769u);
  h ^= h >> 16u; h *= 2246822519u; h ^= h >> 13u; h *= 3266489917u; h ^= h >> 16u;
  return float(h >> 8u) / 16777216.0;
}
float fP(float s, float k) { return fH(s, k) + fH(s, k + 0.371) - 1.0; }   // -1..1，中间多两头少
float fG(vec3 d, vec3 r) { vec3 t = d / r; return exp(-dot(t, t)); }
uniform highp sampler3D uFaceGrid;   // 脸形主成分网格：每格 S 张 RGBA，第 j 个分量是第 j/3 个主成分的第 j%3 个坐标（1 个标准差的位移，米）
uniform vec4 uFaceGridLo;            // 网格起点（头部坐标）、1/格距
uniform vec4 uFaceGridN;             // nx ny nz、每格几张
void faceModeW(float s, out float w[12]) { for (int k = 0; k < 12; k++) w[k] = 1.58 * fP(s, 60.0 + float(k)); }   // 收窄极端的头宽、眼距和颌骨组合
vec3 faceModes(vec3 q, float w[12]) {
  vec3 g = (q - uFaceGridLo.xyz) * uFaceGridLo.w;
  if (any(lessThan(g, vec3(0.0))) || any(greaterThan(g, uFaceGridN.xyz - 1.0))) return vec3(0.0);
  vec2 uv = (g.xy + 0.5) / uFaceGridN.xy; float nz = uFaceGridN.z, zc = g.z + 0.5, Z = nz * uFaceGridN.w;
  float c[36];
  for (int k = 0; k < 9; k++) { vec4 t = texture(uFaceGrid, vec3(uv, (float(k) * nz + zc) / Z)); c[4 * k] = t.x; c[4 * k + 1] = t.y; c[4 * k + 2] = t.z; c[4 * k + 3] = t.w; }
  vec3 d = vec3(0.0);
  for (int k = 0; k < 12; k++) d += w[k] * vec3(c[3 * k], c[3 * k + 1], c[3 * k + 2]);
  return d * smoothstep(-0.2, -0.14, q.y) * (1.0 - 0.32 * uFaceKind.y);   // 脖子往下淡掉；小孩脸上的差别小些
}
// 眼睛一带整块跟着眼球心走：网格粗，眼睑和后面的眼球取到的位移不一样的话眼球会陷进去、眼裂变形。me = 两个眼球心处的位移
vec3 faceModesE(vec3 q, float w[12], vec3 meL, vec3 meR) {
  vec3 d = faceModes(q, w); float we = fG(vec3(q.x, q.y, abs(q.z) - 0.033), vec3(0.026, 0.02, 0.024));
  return mix(d, q.z < 0.0 ? meL : meR, smoothstep(0.25, 0.75, we));
}
// 参考脸（references/ 里 36 张女星正脸的平均、宋代男装图里 7 位男子的平均；只取比例，不照任何一个人；参考图不在仓库里）。
// 用同一个脸部标志点模型（MediaPipe Face Landmarker）量参考照片和游戏里正面渲染的脸，按两眼距离归一后比：
//   游戏里的女性眉毛低 22%、鼻子短 15%、嘴高 11%、唇薄 3 成、人中长、下巴长而宽；男性眉低 22%、鼻短 11%、嘴高 9%。
// 这里按测量差补回七八成（照片里不少人在笑，嘴宽只补一半）。w：成年女性、成年男性（小孩不动）。
vec3 faceIdeal(vec3 q, vec3 m, vec3 L, float wf, float wm) {
  if (wf + wm < 0.001) return vec3(0.0);
  vec3 D = vec3(0.0);
  float front = smoothstep(-0.075, -0.025, q.x);                       // 耳朵、后脑不动
  // 下半张脸往下拉长：鼻底、嘴、下巴各下移，下巴底下到脖子渐渐收回
  float yn = mix(.0032, .0055, wf / (wf + wm)), ym = mix(.0035, .0028, wf / (wf + wm)), yc = mix(.003, -.001, wf / (wf + wm));   // 女：鼻底下移多、上唇少（人中短），下巴往上收一点（下巴不那么长）
  float y = -q.y, drop = y < .042 ? yn * smoothstep(.012, .042, y) : y < .072 ? mix(yn, ym, (y - .042) / .03) : y < .11 ? mix(ym, yc, (y - .072) / .038) : yc * (1. - smoothstep(.11, .16, y));
  D.y -= drop * front;
  // 眉毛连眉骨一起抬高（眼睑褶也带上去一点，眼睛显得更开）
  D.y += mix(.0063, .0056, wf / (wf + wm)) * fG(m - vec3(.016, .021, .031), vec3(.022, .0125, .028)) * front;
  // 女性：唇更饱满（上唇往上、下唇往下各厚一点，往前翘），嘴角略往外；下巴收窄（瓜子脸），下颌线往里收
  // 唇缝（女 y = -0.0676）不动：上唇从唇缝往上撑、下唇往下撑，嘴不会张开一条缝
  float lipZ = 1. - smoothstep(.016, .028, m.z), lipX = smoothstep(.012, .024, q.x);
  float upT = smoothstep(-.0676, -.0615, q.y) * (1. - smoothstep(-.058, -.049, q.y));
  float loT = smoothstep(-.0676, -.0745, q.y) * (1. - smoothstep(-.084, -.094, q.y));
  D += wf * lipZ * lipX * (vec3(0., .0016, 0.) * upT + vec3(0., -.0016, 0.) * loT);
  D.x += wf * lipZ * .0010 * (fG(q - vec3(.031, -.064, 0.), vec3(.006, .004, .016)) + fG(q - vec3(.029, -.078, 0.), vec3(.007, .005, .015)));
  D.z += wf * L.z * .0024 * fG(m - vec3(.022, -.072, .025), vec3(.009, .007, .007));
  D.z -= wf * L.z * .0048 * fG(m - vec3(.012, -.104, .022), vec3(.022, .016, .016));
  D.z -= wf * L.z * .0034 * fG(m - vec3(-.012, -.094, .044), vec3(.022, .02, .02));
  D.z -= wf * L.z * (.0026 * fG(m - vec3(-.035, -.088, .05), vec3(.022, .022, .02)) + .0012 * fG(m - vec3(.0, -.072, .05), vec3(.02, .018, .016)));   // 下颌角、下颊往里收
  D.x -= wf * .0012 * fG(q - vec3(.018, -.112, 0.), vec3(.016, .012, .03));           // 下巴尖不往前戳
  return D;
}
float fAge(float s) { return uFaceKind.y > 0.5 ? 0.0 : clamp(0.32 + 0.5 * fP(s, 22.0) + uFaceKind.w, 0.0, 1.0); }
float fBeard(float s) {   // 0 没有 1 胡茬 2 八字须 3 八字须加山羊须 4 短络腮 5 连鬓须
  if (uFaceKind.x > 0.5 || uFaceKind.y > 0.5) return 0.0;
  float a = fAge(s), r = fH(s, 26.0);
  if (r > uFaceKind.z * (0.55 + 0.9 * a)) return fH(s, 27.5) < 0.35 ? 1.0 : 0.0;
  float t = fH(s, 27.0) + a * 0.45;
  return t < 0.3 ? 2.0 : t < 0.62 ? 3.0 : t < 0.92 ? 4.0 : 5.0;
}
uniform float uFaceTime;
varying vec3 vExpression;
varying vec2 vGaze;  // 眨眼、眼裂高度变化、年龄
vec3 faceField(vec3 q, float s, float joy) {
  vec3 m = vec3(q.x, q.y, abs(q.z)), L = vec3(0.0, 0.0, q.z < 0.0 ? -1.0 : 1.0);
  float fem = uFaceKind.x, age = fAge(s), fat = fP(s, 10.0) + 0.3 * age;
  vec3 hc = vec3(-0.055, 0.0, 0.0);
  float wHead = 1.0 - smoothstep(0.75, 1.05, length((q - hc) / vec3(0.125, 0.15, 0.105)));   // 整个头，到脖子淡出
  // 头的长宽、下半张脸、下巴、鼻子长短高低、嘴、额头、耳朵、两眼间距：faceModes（修形的主成分）。这里只剩它带得少的细处
  vec3 D = vec3(0.0);
  D += L * 0.0027 * fP(s, 3.0) * fG(m - vec3(-0.01, -0.015, 0.062), vec3(0.04, 0.03, 0.03));                                 // 颧骨宽窄
  D += (L * (0.0036 * fP(s, 4.0) - 0.002 * fem) + vec3(0.0, -0.0018 * fP(s, 5.0), 0.0)) * fG(m - vec3(-0.035, -0.088, 0.05), vec3(0.035, 0.03, 0.03));   // 下颌角
  D += L * 0.0018 * fP(s, 8.0) * fG(m - vec3(0.016, -0.108, 0.015), vec3(0.016));                                            // 下巴宽窄（方、尖）
  D += vec3(0.002, 0.0, 0.003 * L.z) * 0.6 * fP(s, 9.0) * fG(m - vec3(0.012, -0.025, 0.045), vec3(0.02, 0.018, 0.02));             // 颧骨高低
  D += vec3(0.0015, -0.001 * age, 0.0045 * L.z) * fat * fG(m - vec3(0.004, -0.062, 0.042), vec3(0.026, 0.024, 0.02));              // 腮：胖瘦
  D += vec3(0.0018 * fP(s, 11.0), -0.0012 * fP(s, 12.0), 0.0) * fG(q - vec3(0.042, -0.036, 0.0), vec3(0.018, 0.016, 0.014)); // 鼻头翘塌
  D += L * 0.0022 * fP(s, 13.0) * fG(m - vec3(0.027, -0.042, 0.016), vec3(0.012, 0.01, 0.01));                               // 鼻翼宽窄
  D += vec3(0.0018 * fP(s, 15.0), 0.0, 0.0) * fG(q - vec3(0.033, -0.073, 0.0), vec3(0.012, 0.012, 0.022));                   // 唇厚薄
  D += vec3(0.0025 * (0.5 * fP(s, 17.0) + 0.5 - fem), 0.0, 0.0) * fG(m - vec3(0.018, 0.02, 0.026), vec3(0.015, 0.012, 0.03)); // 眉弓（男的高些）
  D += (vec3(0.0, -0.004, 0.0) + L * 0.0015) * age * fG(m - vec3(0.0, -0.095, 0.045), vec3(0.03, 0.02, 0.022));            // 上了年纪：下颌松下来
  // 整张脸的长宽、两颊和下颌一起变，眼球、眉毛和发际线也跟着走。
  float child = uFaceKind.y;
  float lower = smoothstep(0.0, 0.08, -q.y);
  D *= 1.0 - 0.32 * child;
  D.z += q.z * lower * (-0.04 * child) * wHead;                                     // 小孩：下半张脸窄、短
  D.y -= .176 * q.y * child * fG(q - vec3(0.,-.086,0.), vec3(.105,.125,.104));
  D += child * (L*.005 + vec3(.003,0.,0.)) * fG(m - vec3(.002,-.071,.041),vec3(.042,.031,.024));
  D.x -= child * 0.007 * fG(q - vec3(0.04,-0.036,0.),vec3(0.025,0.023,0.02));
  D += child * (L * 0.003 + vec3(0.004,0.,0.)) * fG(m - vec3(0.008,-0.045,0.043),vec3(0.03,0.04,0.023));
  float eye = fG(m - vec3(0.008,0.,0.033),vec3(0.03,0.018,0.02));
  // 小孩的眼眶和颅顶相对大，眉弓、下颌还没长开。眼球和眼睑一起缩放。
  D += eye * vec3(0.,q.y,m.z-.033) * vec3(0.,.12,.105) * child * vec3(1.,1.,L.z);
  D.x -= child * .004 * fG(m - vec3(.018,.024,.032),vec3(.024,.019,.028));
  D.y += child * .009 * smoothstep(.02,.086,q.y);
  D.y += (m.z - 0.033) * 0.12 * fP(s,37.0) * eye;
  // 放松眉心，降低过高的眉峰。幼童的眉色和眉弓更浅。
  D.y += (.0025 * fP(s,38.) + .0012 * joy + (m.z-.033) * .18 * fP(s,39.)
       - .0015 - .003 * fem * (1.-child) + .0018 * (1.-smoothstep(.016,.034,m.z)))
       * fG(m - vec3(0.013,0.019,0.034),vec3(0.022,0.011,0.027));
  // 上下唇休息时自然贴近，颊侧的嘴角仍可随表情升起。
  float seam = q.y + mix(.0714, .0676, fem*(1.-child)) + .002*child;
  D.y -= .51 * seam * fG(vec3(q.x-.023,seam,q.z),vec3(.011,.005,.021));
  float smile = .0016 + .0016 * fP(s,40.) + child * .0006 + .0035 * joy;
  D.y += smile * fG(m - vec3(0.022,-0.071,0.025),vec3(0.022,0.014,0.014));
  D += vec3(0.002,0.003,0.) * joy * fG(m - vec3(0.015,-0.043,0.037),vec3(0.025));
  D += faceIdeal(q, m, L, fem * (1. - child), (1. - fem) * (1. - child));
  return D;
}
`;

// 顶点：在 beginnormal_vertex 之后（蒙皮之前）。FACE_SEED 是这个人的种子（实例化的从实例属性取）。
// 算好位移 faceD（模型坐标），法线按位移场的雅可比矩阵转；位置在后面 begin_vertex 处加上 faceD
export const FACE_VS_NORMAL = /* glsl */`
vec3 faceD = vec3(0.0);
{
  float fs = FACE_SEED;
  vec3 q = (position - uFaceFrame.xyz) / uFaceFrame.w; vFaceQ = q;
  #ifndef CROWD_FLATFACE   // 35 m 以外的看客：脸形那几毫米到一厘米的推移不到半个像素，不算（肤色、发色、胡子照样各人不同）
  if (length((q - vec3(-0.05, -0.02, 0.0)) / vec3(0.15, 0.18, 0.13)) < 1.1) {
    #ifdef FACE_INSTANCED
      float joy = crowdJoy();
    #else
      float joy = uFaceJoy;
    #endif
    float fw[12]; faceModeW(fs, fw);
    vec3 meL = faceModes(vec3(0.0, 0.0, -0.033), fw), meR = faceModes(vec3(0.0, 0.0, 0.033), fw);
    vec3 d0 = faceField(q, fs, joy), m0 = faceModesE(q, fw, meL, meR);
    #ifndef CROWD_FAR
    const float h = 0.0015, H = 0.006;   // 主成分网格是三线性插值（格距 1.25 cm），法线按 6 mm 差分，不然格子边上有折痕
    mat3 J = mat3(vec3(1.0, 0.0, 0.0) + (faceField(q + vec3(h, 0.0, 0.0), fs, joy) - d0) / h + (faceModesE(q + vec3(H, 0.0, 0.0), fw, meL, meR) - m0) / H,
                  vec3(0.0, 1.0, 0.0) + (faceField(q + vec3(0.0, h, 0.0), fs, joy) - d0) / h + (faceModesE(q + vec3(0.0, H, 0.0), fw, meL, meR) - m0) / H,
                  vec3(0.0, 0.0, 1.0) + (faceField(q + vec3(0.0, 0.0, h), fs, joy) - d0) / h + (faceModesE(q + vec3(0.0, 0.0, H), fw, meL, meR) - m0) / H);
    objectNormal = normalize(transpose(inverse(J)) * objectNormal);
    #endif
    faceD = (d0 + m0) * uFaceFrame.w;
  }
  #endif
  float period = 2.7 + 3.1 * fH(fs,41.);
  float blinkTime = mod(uFaceTime + period * fH(fs,42.), period);
  float blink = smoothstep(0.,0.075,blinkTime) * (1. - smoothstep(0.09,0.21,blinkTime));
  vExpression = vec3(blink, fP(fs,43.), fAge(fs));
  // 每次眨眼时才略微移开视线，两眼的方向一致。
  float gazePhase = floor((uFaceTime + period * fH(fs,42.) - .08) / period);
  vGaze = vec2(.00085 * fP(fs,45.+mod(gazePhase,11.)), .0004 * fP(fs,80.+mod(gazePhase,13.)));
  float age = fAge(fs), tone = clamp(uFaceKind2.x + 0.64 * fP(fs, 23.0), -1.0, 1.0), hue = fP(fs, 24.0);
  vec3 tint = tone > 0.0 ? mix(vec3(1.0), vec3(1.13, 1.19, 1.23), tone) : mix(vec3(1.0), vec3(0.82, 0.76, 0.72), -tone);
  tint *= mix(vec3(1.0), hue > 0.0 ? vec3(1.04, 0.97, 0.97) : vec3(0.98, 1.0, 0.93), abs(hue));
  vFaceB = vec4(tint, smoothstep(0.5, 0.95, age + 0.25 * fP(fs, 25.0)));
  vFaceA = vec4(fBeard(fs), 0.72 + 0.28 * fH(fs, 29.0), fH(fs, 30.0), fH(fs, 31.0));
}
`;

// 认部位：按材质底色认出哪是皮肤、头发、眉毛（看客「皮肤头发等」烘成顶点色；船上的人是一张色板贴图，按 UV 取色）。
// 接在 FACE_VS_NORMAL 后面。布料部件的顶点色是白的、色板里也没有这几种颜色，不会认错。上色在片段里做（FACE_FS_COLOR）
export const FACE_VS_COLOR = /* glsl */`
{
#ifdef FACE_TEX
  vec3 c0 = textureLod(map, vMapUv, 0.0).rgb;
#else
  vec3 c0 = color.rgb;
#endif
  vec3 q = vFaceQ;
  float eyeBall = step(length(vec3(q.x, q.y, abs(q.z)) - vec3(0.0, 0.0, 0.033)), 0.0135);
  // 唇缘也属于皮肤，Blender 导出时在肤色和唇色间做线性插值。
  vec3 dc = c0 - vec3(${C_SKIN}), dl = vec3(${C_LIP}) - vec3(${C_SKIN});
  float sk = 1.0 - smoothstep(.015, .04, length(dc - dl * clamp(dot(dc, dl) / dot(dl, dl), 0., 1.)));
  float hr = (1.0 - smoothstep(0.0025, 0.0045, distance(c0, vec3(${C_HAIR})))) * (1.0 - eyeBall);
  hr *= uFaceKind2.y > 0.5 ? 1.0 : (1. - smoothstep(0.02, 0.03, q.y)) * smoothstep(-0.085, -0.07, q.x);   // 戴幞头、鸭舌帽的：帽子和头发一个颜色，只改鬓角
  float br = 1.0 - smoothstep(0.004, 0.007, distance(c0, vec3(${C_BROW})));
  vFaceM = vec3(sk, hr, br);
  float fs = FACE_SEED, g = vFaceB.w;
  vec3 hair = fH(fs, 32.0) < 0.3 ? vec3(0.03, 0.017, 0.01) : vec3(0.0085, 0.006, 0.0045);
  vFaceH = mix(hair, vec3(0.32, 0.31, 0.3), g * (0.55 + 0.4 * fH(fs, 33.0)));
}
`;

// 片段：换肤色、发色、眉色，皮肤上画唇色、脸红、眼下的暗、胡子（在 color_fragment 之后）
export const FACE_FS_PARS = /* glsl */`
varying vec3 vFaceQ;
varying vec4 vFaceA;
varying vec4 vFaceB;
varying vec3 vFaceM;
varying vec3 vFaceH;
varying vec3 vExpression;
varying vec2 vGaze;
float fHf(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
float faceSkinMask() { return vFaceM.x; }
float faceBeardMask(vec3 q, float type) {
  if (type < 0.5 || q.x < -0.08) return 0.0;
  vec3 m = vec3(q.x, q.y, abs(q.z));
  float lip = (1. - smoothstep(.005,.011,abs(q.y+.071))) * (1. - smoothstep(.017,.025,m.z)) * smoothstep(.012,.022,q.x);
  float edge = smoothstep(.001,.007,m.z) * (1. - smoothstep(.018,.031,m.z));
  float arch = q.y + .056 + .019 * pow(min(1.,m.z/.031),1.65);
  float must = (1. - smoothstep(.001,.006,abs(arch))) * edge * smoothstep(.010,.024,q.x);
  float chin = fG(q - vec3(.022,-.105,0.),vec3(.025,.019,.016)) * (1. - smoothstep(-.096,-.083,q.y));
  float jaw = -.091 + .045 * smoothstep(.016,.061,m.z);
  float full = (1. - smoothstep(jaw-.014,jaw+.012,q.y)) * smoothstep(-.066,-.042,q.x) * smoothstep(-.138,-.111,q.y);
  full = max(full,fG(m - vec3(-.045,-.033,.067),vec3(.016,.042,.025)));
  float beard = type < 1.5 ? full*.5 : type < 2.5 ? must : type < 3.5 ? max(must,chin) :
                type < 4.5 ? max(full,must) : max(max(must,chin),full*.6);
  return beard * (1. - lip);
}
`;
export const FACE_FS_COLOR = /* glsl */`
float faceBeard = 0.0;
float faceLash = 1.0;
{
  // 梳向发髻的发束，随像素足迹淡出，避免远处闪烁。
  vec3 scalp = vFaceQ + vec3(.06,0.,0.);
  float sweep = atan(scalp.z,scalp.x+.00001) * 138. + 16.*scalp.y;
  float strand = (.11*sin(sweep) + .055*sin(2.3*sweep+1.)) * (1.-smoothstep(.6,3.,fwidth(sweep)));
  diffuseColor.rgb = mix(diffuseColor.rgb, vFaceH * (1.+strand), vFaceM.y);
  if (vFaceM.z > .0) {
    float inner = 1. - smoothstep(.015,.025,abs(vFaceQ.z));
    float softness = .18 * inner + .11 * uFaceKind.y + .05 * uFaceKind.x;
    vec3 brow = mix(vFaceH*2. + vec3(.024,.013,.008), vec3(${C_SKIN}) * vFaceB.rgb, softness);
    diffuseColor.rgb = mix(diffuseColor.rgb,brow,vFaceM.z);
  }
  // 眼睑的轮廓在眼球表面合拢；保留眼球的体积和视线。眼白在上睑下方受遮蔽。
  vec3 socket = vec3(vFaceQ.x,vFaceQ.y,abs(vFaceQ.z) - .033);
  float sk = faceSkinMask();
  if (dot(socket,socket) < .00036 && socket.x > .001) {
    float span = max(0.,1. - pow(min(1.,abs(socket.z)/.014),2.));
    float adultWoman = uFaceKind.x * (1.-uFaceKind.y), adultMan = (1.-uFaceKind.x) * (1.-uFaceKind.y);
    // 参考脸的眼裂比原来高约两成、外眼角上扬约 8°（女）：上睑线抬高、下睑线略低、斜度加大
    float slopeK = .076 + .05*adultWoman + .012*adultMan, slope = slopeK * socket.z;
    float shut = -.0021 * span;
    float topBase = .00315 + .0009*vExpression.y + .0004*uFaceKind.y + .0021*adultWoman - .0005*adultMan;
    float top = mix(topBase*span,shut,vExpression.x) + slope;
    float bot = mix(-(.0051 + .0006*adultWoman)*span,shut,vExpression.x) + slope;
    float lid = max(socket.y-top,bot-socket.y);
    vec3 flesh = vec3(${C_SKIN}) * vFaceB.rgb;
    if (sk < .01) {
      // 同一光源在两眼的同侧形成高光。虹膜外圈较暗，上方被眼睑遮住。
      vec2 pupil = vec2(sign(vFaceQ.z)*(socket.z+.00024),socket.y+.00072-.00056*adultWoman) - vGaze;
      float radius = length(pupil) / .00565;
      float rays = sin(atan(pupil.y,pupil.x+.000001)*39.+radius*5.);
      vec3 iris = vec3(.073,.034,.015) * (1.12-.35*radius+.105*rays);
      iris *= 1.-.63*smoothstep(.80,.98,radius);
      iris = mix(vec3(.003,.002,.002),iris,smoothstep(.37,.45,radius));
      vec3 sclera = vec3(.69,.64,.585) * (1.-.32*smoothstep(.006,.013,abs(socket.z)));
      diffuseColor.rgb = mix(iris,sclera,smoothstep(.94,1.06,radius));
      diffuseColor.rgb *= .52 + .42 * smoothstep(.0,.004,top-socket.y);
      float glint = 1.-smoothstep(.00026,.00105,length(pupil - vec2(.00165,.00175)));
      diffuseColor.rgb += vec3(.65,.62,.55)*glint;
      diffuseColor.rgb = mix(diffuseColor.rgb,flesh*.86,smoothstep(-.0006,.0006,lid));
    }
    // 睫毛线：女性的更浓、更宽（眼线画在上睑缘之上），外眼角拉出一笔上扬的眼尾；下睫毛淡淡一圈
    float dl = socket.y - top;
    float lashLine = (1.-smoothstep(.0003, .00145 + .0011*adultWoman, dl > 0. ? dl : -1.6*dl)) * smoothstep(.0,.55,span);
    float wz = socket.z - .0105, wing = 0.;
    if (adultWoman > .5 && wz > 0. && wz < .0068) {
      float wy = socket.y - (topBase*.4375 + slopeK*.0105) - wz*.42;
      wing = (1.-smoothstep(.0, .0002 + .0011*(1.-wz/.0068), abs(wy))) * (1.-vExpression.x);
    }
    float lower = (1.-smoothstep(.0002,.0009,abs(socket.y-bot))) * span * (.18 + .12*adultWoman);
    faceLash = 1. - (.72 + .16*adultWoman) * max(max(lashLine, wing), lower);
  }
  if (sk > 0.01) {
    vec3 q = vFaceQ, m = vec3(q.x, q.y, abs(q.z));
    // 近景的唇缘在片元上重绘，免得沿减面后三角形的边界上色。
    vec3 c = vec3(${C_SKIN}) * vFaceB.rgb;
    float lidCrease = m.y - .007 + 18.*pow(abs(m.z-.033),2.);
    float socketShade = fG(m-vec3(.011,.005,.034), vec3(.012,.011,.019));
    c *= 1. - socketShade * (.17 + .15*exp(-abs(lidCrease)*660.));
    c *= 1. - .19 * fG(m-vec3(.018,-.049,.014),vec3(.013,.006,.012));
    float front = smoothstep(-0.02, 0.01, q.x);
    float flush = (0.35 + 0.65 * vFaceA.w) * (fG(m - vec3(0.012, -0.035, 0.045), vec3(0.016, 0.016, 0.02)) + 0.6 * fG(q - vec3(0.044, -0.036, 0.0), vec3(0.008)) + 0.5 * fG(m - vec3(-0.078, -0.02, 0.085), vec3(0.02, 0.03, 0.015)));
    c *= mix(vec3(1.0), vec3(1.07, 0.9, 0.9) * (uFaceKind.x > 0.5 && uFaceKind.y < 0.5 ? vec3(1.03, 0.95, 0.98) : vec3(1.0)), clamp(flush * (uFaceKind.x > 0.5 ? 0.62 : 0.55), 0.0, 1.0));
    c *= 1.0 - 0.14 * fG(m - vec3(0.006, -0.017, 0.033), vec3(0.008, 0.005, 0.013)) * (0.6 + vFaceB.w);   // 眼下
    // 上唇有唇峰，口角收尖，沿上下唇接缝加深。颜色在未形变的脸上取样。
    float fem = uFaceKind.x * (1.-uFaceKind.y);
    float u = min(1.,m.z/(.025 + .0026*fem)), arch = 1. - u*u;
    float mouthY = mix(.0714, .0676, uFaceKind.x*(1.-uFaceKind.y)) + .002*uFaceKind.y;
    float line = q.y + mouthY - .001*u*u - .00045*cos(8.*u);
    float height = line > 0. ? .0055 + .0016*fem + .0022*sin(4.3*u) : .0072 + .0016*fem;
    float lipM = (1.-smoothstep(-.0012,.0012,abs(line)-height*arch)) * smoothstep(.009,.018,q.x) * smoothstep(.0,.52,arch);
    vec3 lipC = c * mix(vec3(.67,.38,.38),vec3(.89,.56,.54),vFaceA.z);
    if (fem > .5) {   // 口红：珊瑚、玫瑰、正红三种，整片唇都上色，唇中略深
      vec3 rouge = vFaceA.z < .33 ? vec3(.50,.11,.095) : vFaceA.z < .66 ? vec3(.45,.075,.09) : vec3(.40,.035,.04);
      lipC = mix(lipC, rouge, .84 - .24*smoothstep(.011,.024,m.z));
    }
    c = mix(c,lipC,lipM);
    c *= 1. - .65 * lipM * (1.-smoothstep(.00015,.00145,abs(line)));
    // 口缝中较深的网格收不到直射光。
    float inside = 1. - smoothstep(.021,.027,q.x + .008*u*u);
    c *= 1. - inside * .55 * (1.-smoothstep(.001,.003,abs(line))) * (1.-smoothstep(.7,1.,u)) * front;
    c *= 1. - .11 * fG(m - vec3(.026,-mouthY-.010,.006),vec3(.013,.004,.016));
    float age = vExpression.z;
    float cheekLine = m.z - .018 + .47*(q.y+.047);
    c *= 1. - .22 * age * exp(-abs(cheekLine)*415.) * fG(q-vec3(.021,-.062,0.),vec3(.016,.022,.05));
    c *= 1. - .38 * fG(m - vec3(.032,-.044,.009),vec3(.007,.003,.004));
    if (uFaceKind.x > .5 && uFaceKind.y < .5 && vFaceA.z > .86)
      c = mix(c,vec3(.6,.04,.03),(1.-smoothstep(.0028,.004,length(vec2(q.y-.036,q.z))))*front);
    float bt = vFaceA.x, bm = faceBeardMask(q, bt);
    if (bm > 0.001) {
      float grain = fHf(floor(q * vec3(460.,420.,1280.)));
      vec3 hairC = (vFaceH + .009) * mix(.8, 1.25, grain);
      faceBeard = clamp(bm * vFaceA.y * (bt < 1.5 ? 0.55 : 1.0) * (.92 + .14 * grain), 0.0, 1.0);
      c = mix(c, hairC, faceBeard);
    }
    diffuseColor.rgb = mix(diffuseColor.rgb, c, sk);
    faceBeard *= sk;
  }
  diffuseColor.rgb *= faceLash;
}
`;
export const FACE_FS_ROUGH = 'roughnessFactor = mix(roughnessFactor, 0.85, faceBeard);';

// 皮肤的光照：漫反射按通道「包裹」（红光在皮下走得远，明暗交界偏红、暗面不死黑），高光照旧。只对皮肤那一块（faceSkinMask）
export const SKIN_LIGHT = /* glsl */`
void RE_Direct_Skin( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
  float ndl = dot( geometryNormal, directLight.direction );
  float dotNL = saturate( ndl );
  vec3 w = vec3( 0.37, 0.235, 0.17 ) * faceSkinMask();   // 不是皮肤的地方 w = 0，就是原来的 dot(N, L)
  vec3 wrap = saturate( ( vec3( ndl ) + w ) / ( 1.0 + w ) );
  reflectedLight.directSpecular += dotNL * directLight.color * BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );
  reflectedLight.directDiffuse += wrap * directLight.color * BRDF_Lambert( material.diffuseColor );
}
#undef RE_Direct
#define RE_Direct RE_Direct_Skin
`;

// ---------- JS ----------
const _m = new THREE.Matrix4(), _v = new THREE.Vector3();
// 从网格里的眼白顶点量出两眼中点和眼距（头的缩放 = 眼距 / 成年人的 6.58 cm，男女基网眼距相同）。
// eyeTest(mesh) → 这个网格的哪些顶点是眼白：看客按顶点色，船上的人整个材质就是眼白
export function faceFrame(root, kind, eyeTest) {
  const acc = [new THREE.Vector3(), new THREE.Vector3()], n = [0, 0];
  root.updateMatrixWorld(true);
  let best = null;
  root.traverse((o) => {
    if (!o.isSkinnedMesh) return;
    const sel = eyeTest(o); if (!sel) return;
    const p = o.geometry.attributes.position, pts = [];
    for (let i = 0; i < p.count; i++) if (sel === true || sel(i)) pts.push(i);
    if (!best || pts.length > best.pts.length) best = { o, pts };
  });
  if (!best || best.pts.length < 8) return null;
  const p = best.o.geometry.attributes.position, c0 = new THREE.Vector3();
  for (const i of best.pts) c0.add(_v.fromBufferAttribute(p, i)); c0.divideScalar(best.pts.length);   // 鼓手、舵手的网格不在原点（建模时就放在船上的位置），按眼白的中心分左右
  for (const i of best.pts) { _v.fromBufferAttribute(p, i); const k = _v.z > c0.z ? 1 : 0; acc[k].add(_v); n[k]++; }
  if (!n[0] || !n[1]) return null;
  _v.subVectors(acc[1].clone().divideScalar(n[1]), acc[0].clone().divideScalar(n[0])).normalize();
  if (Math.abs(_v.z) < 0.97) console.warn('[jmc] 脸：两眼不在左右方向上（人在模型里转过？），脸会推歪', kind, _v.toArray().map((x) => x.toFixed(2)));
  acc[0].divideScalar(n[0]); acc[1].divideScalar(n[1]);
  const c = acc[0].clone().add(acc[1]).multiplyScalar(0.5), sep = acc[0].distanceTo(acc[1]);
  return new THREE.Vector4(c.x, c.y, c.z, sep / 0.0658);
}
// 顶点色是不是眼白
export function eyeWhiteByColor(o) {
  const col = o.geometry.attributes.color; if (!col || /Prop/.test(o.name + (o.parent?.name || ''))) return null;
  const e = new THREE.Color(C_EYE);
  return (i) => Math.abs(col.getX(i) - e.r) + Math.abs(col.getY(i) - e.g) + Math.abs(col.getZ(i) - e.b) < 0.04;
}

// 色板贴图（船上的人）：UV 落在眼白那格的顶点
export function eyeWhiteByPalette(o) {
  if (o.material?.name !== 'Palette') return null;
  const map = o.material?.map, uv = o.geometry.attributes.uv; if (!map?.image || !uv) return null;
  const img = map.image, W = img.width, H = img.height;
  const cv = new OffscreenCanvas(W, H), cx = cv.getContext('2d'); cx.drawImage(img, 0, 0); const px = cx.getImageData(0, 0, W, H).data;
  const e = [0xd8, 0xcf, 0xc4];
  return (i) => {
    const x = Math.min(W - 1, Math.floor(uv.getX(i) * W)), y = Math.min(H - 1, Math.floor(uv.getY(i) * H)), k = (y * W + x) * 4;
    return Math.abs(px[k] - e[0]) + Math.abs(px[k + 1] - e[1]) + Math.abs(px[k + 2] - e[2]) < 9;
  };
}

export const faceTime = { value: 0 };
// 脸形主成分网格（models/faces.bin）：所有人共用一张三维贴图。没载入时贴图是空的，faceModes 取到 0（只剩手调的那些）
export const faceGrid = { uFaceGrid: { value: null }, uFaceGridLo: { value: new THREE.Vector4(0, 0, 0, 1) }, uFaceGridN: { value: new THREE.Vector4(1, 1, 1, 1) } };
export async function loadFaceGrid(url) {
  const buf = await (await fetch(url)).arrayBuffer(), n = new DataView(buf).getUint32(0, true);
  const H = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
  const t = new THREE.Data3DTexture(new Uint16Array(buf, 4 + n, H.nx * H.ny * H.nz * H.S * 4), H.nx, H.ny, H.nz * H.S);
  t.format = THREE.RGBAFormat; t.type = THREE.HalfFloatType; t.minFilter = t.magFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true;
  faceGrid.uFaceGrid.value = t; faceGrid.uFaceGridLo.value.set(H.lo[0], H.lo[1], H.lo[2], 1 / H.h); faceGrid.uFaceGridN.value.set(H.nx, H.ny, H.nz, H.S);
  return H;
}
export function faceUniforms(kind, frame) {
  const k = KIND[kind] || KIND.Worker;
  return { uFaceTime: faceTime, uFaceFrame: { value: frame }, uFaceKind: { value: new THREE.Vector4(...k) }, uFaceKind2: { value: new THREE.Vector4(TONE[kind] ?? 0, CAPPED[kind] ? 0 : 1, 0, 0) }, ...faceGrid };
}
// 种子：按人的位置定（不动随机数序列，站位、动作挑法都和以前一样）
export const seedAt = (x, z) => { const s = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453; return s - Math.floor(s); };

// 往一个材质的着色器里加脸。o：{ U 这一种人共用的 uniforms（uFaceFrame、uFaceKind、uFaceKind2，非实例化的再加自己的 uFaceSeed），
//   instanced（种子取实例属性 aLook.w），tex（部位按色板贴图认，不是顶点色），ownPos（调用方自己的蒙皮里加 faceD，不在 begin_vertex 加）}
// 原来的 onBeforeCompile 照旧先跑
export function addFace(mat, o) {
  const prev = mat.onBeforeCompile, pk = mat.customProgramCacheKey, base = pk === THREE.Material.prototype.customProgramCacheKey ? prev.toString() : null;
  mat.onBeforeCompile = function (sh, r) {
    prev.call(this, sh, r);
    if (!o.instanced) sh.uniforms.uFaceJoy = { value: 0 };
    Object.assign(sh.uniforms, o.U);
    let vs = sh.vertexShader;
    vs = vs.replace('#include <common>', '#include <common>\n' + (o.instanced ? '#define FACE_INSTANCED\n#define FACE_SEED aLook.w\n' : '#define FACE_SEED uFaceSeed\n') + (o.tex ? '#define FACE_TEX\n' : '') + FACE_VS_PARS);
    vs = vs.replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + FACE_VS_NORMAL + FACE_VS_COLOR);
    if (!o.ownPos) vs = vs.replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed += faceD;');
    sh.vertexShader = vs;
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec4 uFaceKind;\nfloat fG(vec3 d, vec3 r) { vec3 t = d / r; return exp(-dot(t, t)); }\n' + FACE_FS_PARS)
      .replace('#include <color_fragment>', '#include <color_fragment>\n' + FACE_FS_COLOR)
      .replace('#include <normal_fragment_begin>', FACE_FS_ROUGH + '\n#include <normal_fragment_begin>')
      .replace('#include <lights_physical_pars_fragment>', '#include <lights_physical_pars_fragment>\n' + SKIN_LIGHT);
  };
  mat.customProgramCacheKey = () => (base ?? pk.call(mat)) + '|face' + (o.instanced ? 'I' : '') + (o.tex ? 'T' : '') + (o.ownPos ? 'P' : '');
  return mat;
}
