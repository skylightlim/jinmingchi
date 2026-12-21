import * as T from 'three';

// One seamless, mipmapped tile. Channels store mottling, wood fibres,
// interlaced thread heights and minute pits. No per-model texture uploads.
function reliefTile() {
  const n = 256, pixels = new Uint8Array(n*n*4);
  let seed = 2137;
  const random = () => ((seed = Math.imul(seed,1664525)+1013904223 >>> 0) / 4294967296);
  const field = Float32Array.from({length:n*n},random);
  const at = (x,y) => field[(x&255)+((y&255)<<8)];
  function noise(x,y,k) {
    const i = Math.floor(x), j = Math.floor(y);
    const f = x-i, g = y-j;
    const read = (a,b) => at((a%k+k)%k,(b%k+k)%k);
    return (1-g)*((1-f)*read(i,j)+f*read(i+1,j))+g*((1-f)*read(i,j+1)+f*read(i+1,j+1));
  }
  for (let y=0;y<n;y++) for (let x=0;x<n;x++) {
    const u=x/n, v=y/n, i=4*(x+y*n);
    const broad=noise(u*8,v*8,8), coarse=noise(u*32,v*32,32);
    const warp=Math.cos(u*64*Math.PI), weft=Math.cos(v*64*Math.PI);
    const fibre = v*128+3*broad+Math.sin(2*Math.PI*u);
    pixels[i]=255*(.52*broad+.29*coarse+.19*random());
    pixels[i+1]=255*(.55*noise(u*8,fibre/16,8)+.3*noise(u*16,fibre/8,16)+.15*Math.abs(Math.sin(fibre*Math.PI)));
    // Alternate the top thread at each crossing, with small variations in yarn thickness.
    const over=.5+.5*Math.cos(32*Math.PI*u)*Math.cos(32*Math.PI*v);
    pixels[i+2]=128+84*(over*warp+(1-over)*weft)+20*(coarse-.5);
    pixels[i+3]=255*random();
  }
  const map=new T.DataTexture(pixels,n,n);
  map.wrapS=map.wrapT=T.RepeatWrapping;
  map.magFilter=T.LinearFilter; map.minFilter=T.LinearMipmapLinearFilter;
  map.generateMipmaps=true; map.needsUpdate=true;
  return map;
}

const finishes = [
  [/DrumSkin/, 'hide'],
  [/Stone|Ground|CityWall|Plaster|Tile/, 'masonry'],
  [/Wood|Board|Bamboo|Bark|Stool|Blind|TeamDark|Straw/, 'timber'],
  [/Lacquer|TeamHull|TeamMain|TeamScale|DrumRed/, 'lacquer'],
  [/Rope/, "cord"],
  [/^(Cloth|HDBody|HDTunic|HDPants)$/, 'linen'],
  [/^(CrewSash|HDAccent)$/, 'silk'],
  [/FlagMat|Brocade|Cloth|Awn|Tunic|Pants|Accent|HDRed/, 'textile'],
  [/Steel|Gold|Iron/, 'metal'],
  [/Lantern|WinPaper|Candle|ShopInterior/, 'paper'],
  [/Leaf|Canopy|Lotus|Fruit|Peach|Pear|Orange|Plum|Melon|Haw/, 'botanical'],
  [/Bowl|Clay|Sugar|Tea/, 'glaze'],
  [/Bing|Bun|Meat|Wonton|Rest|Palette|HDInk|HDCoal/, 'matte'],
];

const treatments = {
  hide: `
    vec2 drum = vFinish.xz-vec2(3.45,0.);
    float r = length(drum);
    float border = min(abs(r-.246),abs(r-.199));
    float petals = abs(r-.222-.014*cos(24.*atan(drum.y,drum.x+.00001)));
    float d = min(border,petals);
    float ink = 1.-smoothstep(.001,.003+fwidth(r),d);
    diffuseColor.rgb *= mix(vec3(1.),vec3(.52,.092,.032),ink*(.84+.28*mottle));
    diffuseColor.rgb *= 1.+.23*mottle-.17*(1.-smoothstep(.0,.135,r));
    relief=.047*(fine.a-.5);`,
  masonry: `
    float pores = max(0.,.45-fine.r);
    float damp = (1.-smoothstep(.08,1.55,vFinish.w+.48*base.r))*.68;
    diffuseColor.rgb *= mix(vec3(.68,.77,.74),vec3(1.),1.-damp) * (1.+.56*mottle-.54*pores);
    roughnessFactor += .25*mottle-.34*damp;
    relief = .14*(fine.r-.5)+.045*(fine.a-.5);`,
  timber: `
    float wood = base.g-.5;
    diffuseColor.rgb *= vec3(1.,.97,.91)*(1.+.68*wood+.26*mottle);
    roughnessFactor += .28*wood;
    relief = .12*wood+.04*(fine.g-.5);`,
  lacquer: `
    diffuseColor.rgb *= 1.+.17*mottle+.13*(fine.g-.5);
    roughnessFactor += .16*mottle+.08*(fine.a-.5);
    relief = .035*(fine.g-.5);`,
  cord: `
    float twist = base.g + fine.g - 1.;
    diffuseColor.rgb *= 1.+.46*twist;
    relief = .19*twist;`,
  linen: `
    // Measure local compression after skinning. The area ratio cancels perspective
    // foreshortening. Creases deepen on the inside of a bent elbow or knee.
    float restArea = length(cross(dFdx(vFinish.xyz), dFdy(vFinish.xyz)));
    float area = length(cross(dFdx(vViewPosition), dFdy(vViewPosition)));
    float compression = 1.-smoothstep(.58,.95,area/max(restArea,1e-10));
    float rim = pow(1.-clamp(abs(dot(normal,normalize(vViewPosition))),0.,1.), 3.);
    float yarn = fine.b-.5;
    float puckers = (base.g-.5) * compression;
    diffuseColor.rgb *= 1.+clothMask*(.22*yarn+.19*mottle+.28*puckers-.095*compression);
    diffuseColor.rgb += clothMask * rim * (.022 + .09*diffuseColor.rgb);
    roughnessFactor += clothMask * (.11*yarn+.08*mottle-.10*rim);
    relief = clothMask * (.095*yarn+.48*puckers+.045*mottle);`,
  silk: `
    float gloss = pow(1.-clamp(abs(dot(normal,normalize(vViewPosition))),0.,1.),2.);
    diffuseColor.rgb *= 1.+.12*mottle+.16*(fine.b-.5);
    diffuseColor.rgb += gloss*(.035+.21*diffuseColor.rgb);
    roughnessFactor = .54+.08*mottle-.13*gloss;
    relief = .08*(fine.b-.5);`,
  textile: `
    float yarn = fine.b-.5;
    diffuseColor.rgb *= 1.+clothMask*(.23*yarn+.23*mottle);
    roughnessFactor += clothMask*(.13*yarn+.08*mottle);
    // Interlocking lozenges with a four-petal center. Fade before the
    // threads become sub-pixel, including on distant instanced spectators.
    vec2 repeatUV = plane*7.;
    float widthPx = length(fwidth(repeatUV));
    vec2 cell = abs(fract(repeatUV)-.5);
    float diamond = abs(cell.x+cell.y-.45);
    float petal = abs(length(vec2(max(cell.x,cell.y)-.15,min(cell.x,cell.y)))-.095);
    float stitch = (1.-smoothstep(.012,.03+widthPx,min(diamond,petal)))
                 * (1.-smoothstep(.055,.23,widthPx))*clothMask;
    diffuseColor.rgb += stitch*(.19*diffuseColor.rgb + vec3(.032,.017,.004));
    roughnessFactor -= .14*stitch;
    relief = clothMask*.14*yarn+.065*stitch;`,
  metal: `
    float oxide = smoothstep(.56,.84,base.r+.16*(fine.a-.5));
    diffuseColor.rgb *= mix(vec3(1.),vec3(.52,.69,.53),oxide);
    roughnessFactor += oxide*.26+.13*(fine.g-.5);
    relief = .07*(fine.g-.5);`,
  paper: `
    float pulp = .31*mottle+.18*(fine.g-.5);
    diffuseColor.rgb *= 1.+pulp;
    totalEmissiveRadiance *= 1.+pulp;
    relief = .052*(fine.b-.5);`,
  botanical: `
    diffuseColor.rgb *= vec3(1.+.35*mottle,1.+.25*mottle,1.+.12*mottle);
    roughnessFactor += .17*mottle;
    relief = .06*(fine.r-.5);`,
  glaze: `
    roughnessFactor = mix(.24,.42,base.r);
    diffuseColor.rgb *= 1.+.24*mottle;
    float crazing = 1.-smoothstep(.006,.025+fwidth(fine.r),abs(fine.r-.46));
    crazing *= 1.-smoothstep(.002,.012,length(fwidth(plane)));
    diffuseColor.rgb *= 1.-.15*crazing;
    roughnessFactor += .1*crazing;
    relief = .034*(fine.a-.5)-.018*crazing;`,
  matte: `
    diffuseColor.rgb *= 1.+.105*mottle;
    roughnessFactor += .11*mottle;
    relief = .026*(fine.a-.5);`,
};

export const finishKey = name => finishes.find(([re])=>re.test(name))?.[1] ?? "none";
let tile;
export function finishModel(mat, shader) {
  if (!mat.isMeshStandardMaterial) return;
  const merged=shader.fragmentShader.includes('varying float vCloth;');
  const kind=merged ? 'linen' : finishKey(mat.name);
  if (kind === "none") return;
  const mask=merged ? 'vCloth' : mat.name==='HDBody' ? 'step(.5,vPart)*step(vPart,2.5)' : '1.';
  shader.uniforms.uFinish={value:tile ??= reliefTile()};
  // Bind grain to rest positions so it follows skinned limbs and swaying branches.
  shader.vertexShader='varying vec4 vFinish;\n'+shader.vertexShader.replace('void main() {',`void main() {
    vFinish = vec4(position, (modelMatrix*vec4(position,1.)).y);`);
  shader.fragmentShader='varying vec4 vFinish; uniform sampler2D uFinish;\n'+shader.fragmentShader.replace(
    '#include <lights_physical_fragment>', `
    vec2 plane = vec2(vFinish.x+.57*vFinish.z,vFinish.y+.41*vFinish.z);
    #if defined(USE_MAP)
      ${kind==='linen'?'plane = vMapUv * .25;':''}
    #endif
    vec4 base = texture2D(uFinish,plane*${kind==='masonry'?'.365':'1.28'});
    vec4 fine = texture2D(uFinish,plane*${kind==='linen'||kind==='silk'?'13.0':kind==='textile'?'5.0':'3.25'});
    float mottle = base.r-.5;
    float clothMask = ${mask};
    float relief = 0.;
    ${treatments[kind]}
    roughnessFactor = clamp(roughnessFactor,.10,1.);
    vec3 dx = dFdx(-vViewPosition), dy = dFdy(-vViewPosition);
    vec3 a = cross(dy,normal), b = cross(normal,dx);
    float det = dot(dx,a);
    vec3 slope = (a*dFdx(relief)+b*dFdy(relief))*sign(det)/max(abs(det),1e-9);
    normal = normalize(normal-slope*min(.003,.17/max(.001,length(slope))));
    #include <lights_physical_fragment>`);
}
