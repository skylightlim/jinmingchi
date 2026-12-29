// 岸上的人。crowd.glb 里身体面向 +X，+Y 向上，-Z 向左，长度单位为米。
import * as THREE from '../vendor/three.module.min.js';

// 鞋底比骨架原点略低。按完整档的静止网格量一次，换精度时保持同一高度。
export function soleLift(body) {
  let bottom = 0;
  body?.traverse(m => {
    if (!m.isSkinnedMesh) return;
    const p = m.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) bottom = Math.min(bottom, p.getY(i));
  });
  return -bottom;
}

// 蹬地后趾关节在一帧内从背伸约 28° 回到中立，后脚的鞋尖会扎进地面。
// 多保持一帧，然后用四帧放松。只拷贝有跳变的脚趾轨道，保留原片段和布料烘焙。
export function releaseToes(clip) {
  const tracks = clip.tracks.map(track => {
    if (!/^toe[LR].*\.quaternion$/.test(track.name)) return track;
    const q = new THREE.Quaternion(), next = new THREE.Quaternion(), tmp = new THREE.Quaternion();
    const n = track.times.length - 1; // 24 fps，末帧重复首帧
    if (n < 5 || Math.abs(n - clip.duration * 24) > .01) return track;
    for (let i = 0; i < n; i++) {
      q.fromArray(track.values, 4 * i);
      next.fromArray(track.values, 4 * (i + 1));
      if (q.angleTo(next) < THREE.MathUtils.degToRad(21)) continue;
      // 只平滑回到中立后保持不动的一段，保留蹬地时主动抬趾的关键帧。
      if (next.angleTo(tmp.fromArray(track.values, 4 * ((i + 2) % n))) > .01) continue;
      const out = track.clone();
      for (let j = 1; j <= 4; j++) {
        const w = THREE.MathUtils.smoothstep(j - 1, 0, 4);
        tmp.slerpQuaternions(q, next, w).toArray(out.values, 4 * ((i + j) % n));
      }
      out.values.set(out.values.subarray(0, 4), 4 * n);
      return out;
    }
    return track;
  });
  return new THREE.AnimationClip(clip.name, clip.duration, tracks);
}

// 叠加在原动作上的转身、侧倾。骨骼局部 Y 沿脊柱向上，Z 朝前。
// 混合器会跳过数值不变的轨道。先还原上一帧的底姿，避免转角逐帧累积。
export function turnPose(root, weights) {
  const joints = [];
  root.traverse(bone => {
    if (!bone.isBone) return;
    const name = bone.name.replace(/(?:\.?\d{3})?(?:_\d+)?$/, '');
    const w = weights[name];
    if (w) joints.push({ bone, pose: bone.quaternion.clone(), yaw: w[0], lean: w[1] });
  });
  return joints;
}

export function advancePose(actor, dt, yaw, lean = 0) {
  const { mixer, twist } = actor;
  for (const { bone, pose } of twist) bone.quaternion.copy(pose);
  mixer.update(dt);
  for (const joint of twist) {
    const { bone, pose } = joint;
    pose.copy(bone.quaternion);
    if (joint.yaw) bone.rotateY(yaw * joint.yaw);
    if (joint.lean) bone.rotateZ(-lean * joint.lean);
  }
}
