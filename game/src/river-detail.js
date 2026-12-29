import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import * as T from 'three';

// Follow the two gilded strips from blender/boat.py, leaving the rolled edges exposed.
export function railInlay() {
  const tile = document.createElement('canvas');
  tile.width = 512; tile.height = 96;
  const c = tile.getContext('2d');
  c.fillStyle = '#481c12'; c.fillRect(0, 0, 512, 96);
  c.strokeStyle = '#ffdb82'; c.lineWidth = 5;
  c.fillStyle = c.strokeStyle; for (const y of [5, 91]) c.fillRect(0, y - 2, 512, 4);
  for (let x = 0; x < 512; x += 128) {
    c.save(); c.translate(x + 64, 48);
    for (const sign of [-1, 1]) {
      c.save(); c.scale(sign, sign);
      c.stroke(new Path2D('M-64 0H-49V-32H-8V10H-33V-14H-23 M-49 0V31H0'));
      c.restore();
    }
    c.restore();
  }
  const map = new T.CanvasTexture(tile);
  map.wrapS = T.RepeatWrapping; map.colorSpace = T.SRGBColorSpace; map.anisotropy = 4;
  const pos = [], uv = [], indices = [];
  for (const side of [-1, 1]) for (let i = 3; i <= 53; i++) {
    const u = .004 + .992 * i / 56, s = Math.sin(Math.PI * u);
    const top = .34 + .46 * (2*u-1)**4, d = .08 + .46 * s**.4;
    const k = pos.length / 3;
    for (const a of [.067, .184]) {
      pos.push(u*12-6, top - d*Math.sin(a)**.75, side*(.66*s**.55*Math.cos(a)+.016));
      uv.push((i-3)*.5, a < .1 ? 1 : 0);
    }
    if (i > 3) indices.push(k-2,k-1,k, k,k-1,k+1);
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  geometry.setIndex(indices); geometry.computeVertexNormals();
  const trim = new T.Mesh(geometry, new T.MeshStandardMaterial({
    map, emissiveMap: map, emissive: 0x604124, metalness: .38, roughness: .34, side: T.DoubleSide,
  }));
  trim.name = '回纹镶边'; trim.receiveShadow = true;
  trim.add(bindings()); return trim;
}

// One draw for all oar contacts. Circles stay at the strike as the boat moves on.
export function bladeRings(scene) {
  const count = 64, geo = new T.InstancedBufferGeometry();
  geo.copy(new T.PlaneGeometry(1, 1));
  geo.instanceCount = count;
  const strikes = new T.InstancedBufferAttribute(new Float32Array(count*4), 4);
  geo.setAttribute('strike', strikes);
  const clock = { value: 0 };
  const mat = new T.ShaderMaterial({
    uniforms: { clock }, transparent: true, depthWrite: false,
    vertexShader: `
      attribute vec4 strike; uniform float clock;
      varying vec2 p; varying float fade;
      void main(){
        float t = clamp((clock-strike.z)/1.45,0.,1.);
        fade = strike.w * (1.-t)*(1.-t);
        p = position.xy*vec2(2.,-2.);
        vec2 xz = strike.xy + p*(.16+1.45*t) - vec2(.18*t,0.);
        gl_Position = projectionMatrix*viewMatrix*vec4(xz.x,.012,xz.y,1.);
      }`,
    fragmentShader: `
      varying vec2 p; varying float fade;
      void main(){
        float r = length(p)+.013*sin(17.*p.x+8.*p.y);
        float w = max(.022,fwidth(r));
        float crest = 1.-smoothstep(0.,w*1.7,min(abs(r-.82),abs(r-.59)));
        gl_FragColor = vec4(.52,.72,.86,crest*fade*.62);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new T.Mesh(geo,mat);
  mesh.frustumCulled = false; mesh.name = '桨纹'; scene.add(mesh);
  let next = 0;
  return {
    tick(t) { clock.value = t; },
    add(tip, power) {
      strikes.setXYZW(next, tip.x, tip.z, clock.value, Math.min(1,power));
      strikes.needsUpdate = true; next = (next+1)%count;
    },
  };
}

// The drum and rail dimensions follow blender/boat.py. Batch the cords once
// and share the geometry between all the teams.
function bindings() {
  const cords = [];
  const point = (angle,r,y) => new T.Vector3(3.45+r*Math.cos(angle),y,r*Math.sin(angle));
  for (let k=0;k<28;k++) {
    const points = [];
    for (let j=0;j<=6;j++) {
      const t=j/6, h=(k%2 ? 1-t : t);
      const radius=.325-.029*(2*h-1)**2;
      points.push(point((k+t)*Math.PI/14,radius,.21+h*.315));
    }
    cords.push(new T.TubeGeometry(new T.CatmullRomCurve3(points),8,.004,5,false));
  }
  for (const side of [-1,1]) for (const x of [-3.3,-1.6,.1,1.8,4.25]) {
    const points=[];
    for (let i=0;i<=84;i++) {
      const a=i*Math.PI/6, px=x+(i/84-.5)*.108;
      const y=.36+.46*(px/6)**4;
      const z=.66*Math.cos(Math.PI*px/12)**.55;
      points.push(new T.Vector3(px,y+.038*Math.cos(a),side*(z+.038*Math.sin(a))));
    }
    cords.push(new T.TubeGeometry(new T.CatmullRomCurve3(points),84,.0065,5,false));
  }
  const mesh=new T.Mesh(mergeGeometries(cords),new T.MeshStandardMaterial({
    color:0xd6a162,roughness:.75,emissive:0x231306,
  }));
  mesh.name='鼓绳与绑扎'; mesh.material.name='HempRope'; mesh.receiveShadow=true;
  return mesh;
}
