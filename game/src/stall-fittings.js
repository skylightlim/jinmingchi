import * as T from 'three';

// Width and depth from the frames in blender/crowd.py. The market batches
// these with the rest of the stall geometry before the first frame.
const sizes = {
  StallHaw:[2.6,1.8], StallBun:[3,2], StallFruit:[3.2,2], StallSkewer:[3,2],
  StallBing:[2.8,2], StallDrink:[2.8,2], StallSugar:[2.4,1.8], StallWonton:[3,2],
};
const brass = new T.MeshStandardMaterial({name:'HDGold',color:0xe7ac53,metalness:.67,roughness:.31,emissive:0x261404});
const frame = new T.MeshStandardMaterial({name:'HDWood',color:0x562413,roughness:.52});
export function dressStall(stall,name) {
  const [width,depth]=sizes[name], front=depth/2-.041;
  function fit(geometry,material,x,y,z) {
    const mesh=new T.Mesh(geometry,material);
    mesh.position.set(x,y,z); stall.add(mesh); return mesh;
  }
  for (const side of [-1,1]) {
    const x=side*(width/2+.1), z=depth/2+.37;
    for (let i=-3;i<=3;i++) {
      const r=.15*Math.sqrt(1-(i*.25)**2);
      fit(new T.TorusGeometry(r,.005,4,24),frame,x,1.71+i*.045,z).rotation.x=Math.PI/2;
    }
    for (const y of [1.51,1.91])
      fit(new T.TorusGeometry(.077,.009,5,16),brass,x,y,z).rotation.x=Math.PI/2;
    for (const y of [.16,.74]) {
      fit(new T.BoxGeometry(.165,.044,.11),brass,side*width/2,y,depth/2);
      fit(new T.SphereGeometry(.016,8,5),frame,side*width/2,y,depth/2+.055);
    }
  }
  const span=width-.4;
  for (const y of [.1,.77]) {
    fit(new T.BoxGeometry(span,.058,.052),frame,0,y,front);
    fit(new T.BoxGeometry(span,.009,.015),brass,0,y,front+.027);
  }
  for (let i=0;i<4;i++)
    fit(new T.BoxGeometry(.047,.66,.042),frame,(i/3-.5)*span,.435,front);
  for (const x of [-span/3,0,span/3]) {
    const r=span/12;
    fit(new T.TorusGeometry(r,.012,6,32),brass,x,.435,front+.008);
    for (let i=0;i<6;i++) {
      const a=i*Math.PI/3;
      const petal=fit(new T.TorusGeometry(r*.45,.009,5,20),brass,
        x+Math.cos(a)*r*.47,.435+Math.sin(a)*r*.47,front+.012);
      petal.scale.y=.54; petal.rotation.z=a;
    }
    fit(new T.SphereGeometry(.032,10,6),brass,x,.435,front+.014);
  }
}
