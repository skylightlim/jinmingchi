import { Vector4 } from 'three';
import { makeWind } from '../vendor/sierra-water/capillary.js';
import { periods } from '../vendor/sierra-water/spectrum.js';

// Patch v1.2.1 Race preset with Dusk highlights. Jinmingchi owns the race and clock.
export const waterSettings = Object.freeze({
  scene: 'race', light: 'dusk', wind: 30, clarity: 115, flow: 30, polar: false,
});

// Lake branch of Sierra's optics.js, adapted to the flat race course.
// RG carries the swell slopes, BA the short waves. Both use world metres.
const lakeShader = count => `
uniform vec4 course[${count}];
uniform float speed[${count}];
float foam;
uniform sampler2D sierraWind;
uniform sampler2D rippleTex;
uniform vec4 rippleRect;
uniform float windForce;
uniform float drift;
vec3 lakeNormal(vec2 p) {
  vec2 world = p;
  p.x += drift;
  vec2 swell = texture2D(sierraWind, p / ${periods[0]}).rg - 0.5;
  vec2 q = p + .16 * swell;
  vec2 ripple = texture2D(sierraWind, q / ${periods[1]}).ba - .5;
  mat2 rotation = mat2(.891,.454,-.454,.891);
  vec2 fine = texture2D(sierraWind, rotation * (q + .061 * ripple) / .962).ba - .5;
  mat2 chop = mat2(.2079,.9781,-.9781,.2079);
  vec2 crossSea = texture2D(sierraWind, chop * (q + .124 * ripple + .016 * fine) / 2.67).ba - .5;
  vec2 slope = .73 * swell + .48 * ripple + .32 * transpose(chop) * crossSea + .19 * fine;
  slope *= windForce;
  foam = 0.;
  for (int i=0; i<${count}; ++i) {
    vec2 offset = world - course[i].xy;
    vec2 forward = course[i].zw, side = vec2(-forward.y, forward.x);
    float aft = 4.45 - dot(offset,forward), across = dot(offset,side);
    if (aft < -.5 || aft > 22. || abs(across)>6. || speed[i]<.01) continue;
    float energy = speed[i]*smoothstep(-.5,.6,aft)*(1.-smoothstep(4.,22.,aft));
    float d = abs(across) - .35 - .21*aft + .36*ripple.x;
    float width = .2+.046*aft;
    float crest = energy*exp(-abs(d)/width);
    slope += (side*sign(across)+.21*forward)*crest*.29*sin(d*14.+.5);
    float bubbles = smoothstep(.01,.17,fine.x+ripple.y+.06);
    foam += crest*(.06+.62*bubbles)*(1.-smoothstep(1.,10.,aft));
  }
  vec2 ruv = (world - rippleRect.xy) * rippleRect.zw;   // 桨推开的涟漪（ripples.js）
  if (ruv.x > 0. && ruv.x < 1. && ruv.y > 0. && ruv.y < 1.) { vec3 rp = texture2D(rippleTex, ruv).rgb; slope += rp.rg; foam += rp.b; }
  return normalize(vec3(slope.x, 1., slope.y));
}`;

export function sierraWater(renderer, gpu, material, plain, count, ripples) {
  const optics = lakeShader(count);
  const course = new Float32Array(count*4), speed = new Float32Array(count);
  const software = /swiftshader|llvmpipe/i.test(gpu);
  const wind = makeWind(renderer, true, software);
  const { wind: strength, clarity, light, polar, flow } = waterSettings;
  const uniforms = {
    course: { value: course }, speed: { value: speed },
    sierraWind: { value: wind.texture }, windForce: { value: strength / 100 }, drift: { value: 0 },
    ...(ripples?.uniforms ?? { rippleTex: { value: null }, rippleRect: { value: new Vector4() } }),   // 没有涟漪：矩形是 0，水面那段直接跳过
  };
  Object.assign(material.uniforms, uniforms);
  material.uniforms.sunColor.value.set({ morning: 0xfff3dc, noon: 0xffffff, dusk: 0xffce92 }[light]);
  material.uniforms.waterColor.value.multiplyScalar(100 / clarity);
  plain.color.multiplyScalar(100 / clarity);
  plain.envMapIntensity = polar ? .45 : 1;
  material.fragmentShader = optics + material.fragmentShader
    .replace(/vec4 noise = getNoise[^;]+;\s*vec3 surfaceNormal = [^;]+;/,
      'vec3 surfaceNormal = lakeNormal(worldPosition.xz);')
    .replace('vec3 albedo = mix(', 'vec3 albedo = vec3(.49,.68,.78)*foam + mix(')
    .replace('sunColor * diffuseLight * 0.3', 'sunColor * diffuseLight * 0.04')
    .replace('vec3( 0.1 ) + reflectionSample * 0.9',
      'vec3( 0.01 ) + reflectionSample * ' + (polar ? '0.38' : '0.85'));

  // Minimum quality skips the mirror pass but shares the same moving surface.
  const mask = plain.onBeforeCompile;
  plain.onBeforeCompile = (shader, r) => {
    mask(shader, r);
    Object.assign(shader.uniforms, uniforms);
    shader.fragmentShader = optics + shader.fragmentShader.replace('#include <normal_fragment_maps>',
      'normal = normalize(mat3(viewMatrix) * lakeNormal(vWP.xz)); totalEmissiveRadiance += vec3(.49,.68,.78)*foam;');
  };
  plain.customProgramCacheKey = () => 'sierra-hull-mask';
  let time = 0;
  function update(dt, boats = []) {
    boats.forEach((b,i) => {
      course[4*i] = b.x; course[4*i+1] = b.z;
      course[4*i+2] = Math.cos(b.yaw); course[4*i+3] = -Math.sin(b.yaw);
      speed[i] += (Math.min(1, Math.abs(b.v)/5) - speed[i]) * (1-Math.exp(-4*dt));
    });
    time += dt;
    // Convert discharge to approximate current over a 60 m wide, 4 m deep channel.
    uniforms.drift.value = time * flow / (60 * 4);
    wind.update(time);
  }
  update(0);
  return update;
}
