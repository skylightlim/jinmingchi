// 飘带的标准答案：网页版用的 three-vrm-springbone 在 node 里跑 10 秒（人前俯后仰、转身、船一窜一窜），每帧记下父骨在哪、球在哪、两节骨头转成什么样。
// 用法：node unreal/Tests/golden-spring.mjs [输出目录]；C++ 那边 core_test 拿去对
import './web.mjs';
import { writeFileSync, mkdirSync } from 'node:fs';
const THREE = await import('three'); const { VRMSpringBoneManager, VRMSpringBoneJoint, VRMSpringBoneCollider, VRMSpringBoneColliderShapeSphere } = await import('../../vendor/springbone/three-vrm-springbone.module.min.js');
const out = process.argv[2] || new URL('./build/golden', import.meta.url).pathname; mkdirSync(out, { recursive: true });
const V = (x, y, z) => new THREE.Vector3(x, y, z), bone = (parent, p, e = [0, 0, 0]) => { const b = new THREE.Bone(); b.position.copy(p); b.rotation.set(...e); parent.add(b); return b; };
const scene = new THREE.Scene(), hips = bone(scene, V(0, .3, 0)), chest = bone(hips, V(0, .35, 0), [0, 0, -.1]), neck = bone(chest, V(0, .2, 0)), head = bone(neck, V(0, .1, 0)), thL = bone(hips, V(.02, -.05, -.1), [0, 0, -1.5]), thR = bone(hips, V(.02, -.05, .1), [0, 0, -1.5]);
const M = new VRMSpringBoneManager(), ball = (b, r, y) => { const c = new VRMSpringBoneCollider(new VRMSpringBoneColliderShapeSphere({ offset: V(0, y, 0), radius: r })); b.add(c); return c; };
const hd = [ball(head, .1, .09), ball(neck, .06, .04)], lp = [ball(thL, .08, .1), ball(thL, .075, .26), ball(thR, .08, .1), ball(thR, .075, .26)], S = [];
const strip = (parent, p, e, set, balls) => { const a = bone(parent, p, e), b = bone(a, V(0, .13, .01), [.1, 0, .2]); S.push({ parent, a, b, set, balls }); };
strip(head, V(-.1, .08, .03), [2.6, .2, .1], { hitRadius: .012, stiffness: .3, gravityPower: .8, dragForce: .32 }, hd); strip(head, V(-.1, .08, -.03), [2.6, -.2, -.1], { hitRadius: .012, stiffness: .3, gravityPower: .8, dragForce: .32 }, hd);
strip(hips, V(.12, .02, .02), [3, .1, .3], { hitRadius: .012, stiffness: .45, gravityPower: 1.1, dragForce: .32 }, lp);
hips.scale.setScalar(1.04); scene.updateMatrixWorld(true);
for (const s of S) for (const j of [new VRMSpringBoneJoint(s.a, s.b, s.set, [{ colliders: s.balls }]), new VRMSpringBoneJoint(s.b, null, s.set, [{ colliders: s.balls }])]) { j.setInitState(); M.addJoint(j); }
const rest = S.map((s) => [...s.a.position.toArray(), ...s.a.quaternion.toArray(), ...s.b.position.toArray(), ...s.b.quaternion.toArray(), s.set.stiffness]), frames = [], q = new THREE.Quaternion(), p = new THREE.Vector3(), k = new THREE.Vector3(); let hit = 0;
for (let f = 0; f < 600; f++) {
  const t = f / 60, row = Math.sin(t * 7), go = 3 * t + .12 * Math.sin(t * 7 + 1);
  hips.position.set(go, .3 + .03 * Math.sin(t * 3), .2 * Math.sin(t)); hips.rotation.set(.05 * Math.sin(t * 2), .4 * Math.sin(t * .8), -.25 * row); chest.rotation.set(0, .2 * Math.sin(t * 5), -.1 - .5 * row); head.rotation.set(.1 * Math.sin(t * 4), .7 * Math.sin(t * 1.7), .3 * row); thL.rotation.z = -1.5 + .3 * row; thR.rotation.z = -1.4 + .3 * row;
  scene.updateMatrixWorld(true); M.update(1 / 60);
  frames.push(S.map((s) => { s.parent.matrixWorld.decompose(p, q, k); const at = s.balls.map((c) => { c.updateWorldMatrix(true, false); return [c.colliderMatrix.elements[12], c.colliderMatrix.elements[13], c.colliderMatrix.elements[14], c.shape.radius]; }); const tip = s.b.getWorldPosition(V(0, 0, 0)); hit += at.some(([x, y, z, r]) => tip.distanceTo(V(x, y, z)) < r + .013); return [...p.toArray(), ...q.toArray(), k.x, ...s.a.quaternion.toArray(), ...s.b.quaternion.toArray(), ...at.flat()]; }));
}
writeFileSync(out + '/spring.json', JSON.stringify({ rest, frames })); console.log(`3 条飘带 × 600 帧，碰到球的有 ${hit} 次`);
