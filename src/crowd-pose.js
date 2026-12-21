// 常规动作整段烘成蒙皮矩阵。换动作时两帧可能相差一百多度，直接平均矩阵会缩短手臂。
// 仅对正在换动作且在画面里的看客，在父骨空间插值，再沿骨架求一次整个人的矩阵。
import * as THREE from '../vendor/three.module.min.js';

function texture(width, height) {
  const tex = new THREE.DataTexture(new Float32Array(4 * width * height), width, height, THREE.RGBAFormat, THREE.FloatType);
  tex.needsUpdate = true;
  return tex;
}

function writeBone(out, offset, matrix) {
  const e = matrix.elements;
  for (let j = 0; j < 3; j++, offset += 4) {
    out[offset] = e[j]; out[offset + 1] = e[j + 4]; out[offset + 2] = e[j + 8]; out[offset + 3] = e[j + 12];
  }
}

export class CrowdPose {
  constructor(skeleton, pre, post, frameCount) {
    const { bones, boneInverses } = skeleton;
    this.stride = 10 * bones.length;
    this.local = new Float32Array(frameCount * this.stride);
    this.tex = texture(3 * bones.length, frameCount);
    this.transitions = { value: texture(3 * bones.length, 8) };
    this.joints = bones.map((bone, i) => ({
      bone, i, world: new THREE.Matrix4(), bind: boneInverses[i].clone().multiply(post),
    }));
    const byBone = new Map(this.joints.map(j => [j.bone, j]));
    const ordered = [];
    const visit = j => {
      if (j.parent) return;
      const parent = byBone.get(j.bone.parent);
      if (parent) visit(parent);
      j.parent = parent ? parent.world : pre.clone().multiply(j.bone.parent.matrixWorld);
      ordered.push(j);
    };
    this.joints.forEach(visit);
    this.joints = ordered;
    this.matrix = new THREE.Matrix4();
    this.tmp = new Float32Array(20);
    this.q = new THREE.Quaternion(); this.pos = new THREE.Vector3(); this.scale = new THREE.Vector3();
  }

  capture(row, pre) {
    for (const { bone, i, bind } of this.joints) {
      const k = row * this.stride + i * 10;
      bone.position.toArray(this.local, k);
      bone.quaternion.toArray(this.local, k + 3);
      bone.scale.toArray(this.local, k + 7);
      writeBone(this.tex.image.data, (row * this.joints.length + i) * 12,
        this.matrix.multiplyMatrices(pre, bone.matrixWorld).multiply(bind));
    }
  }

  reserve(count) {
    const tex = this.transitions.value;
    if (count > tex.image.height) {
      this.transitions.value = texture(tex.image.width, THREE.MathUtils.ceilPowerOfTwo(count));
      tex.dispose();
    }
    if (count) this.transitions.value.needsUpdate = true;
  }

  // 取相邻两帧，末帧接回首帧。位置、缩放线性插值，旋转走四元数短弧。
  sample([row, frames], frame, offset) {
    const f = frame % frames, i = Math.floor(f), t = f - i;
    const a = (row + i) * this.stride, b = (row + (i + 1) % frames) * this.stride;
    return { a, b, t, offset };
  }

  blend(row, clipA, frameA, clipB, frameB, t) {
    const { tmp, local, q, pos, scale, matrix } = this;
    const samples = [this.sample(clipA, frameA, 0), this.sample(clipB, frameB, 10)];
    const out = this.transitions.value.image.data;
    for (const { i, parent, world, bind } of this.joints) {
      for (const s of samples) {
        const a = s.a + i * 10, b = s.b + i * 10;
        for (let j = 0; j < 3; j++) {
          tmp[s.offset + j] = THREE.MathUtils.lerp(local[a+j], local[b+j], s.t);
          tmp[s.offset + 7 + j] = THREE.MathUtils.lerp(local[a+7+j], local[b+7+j], s.t);
        }
        THREE.Quaternion.slerpFlat(tmp, s.offset + 3, local, a + 3, local, b + 3, s.t);
      }
      THREE.Quaternion.slerpFlat(tmp, 3, tmp, 3, tmp, 13, t);
      q.fromArray(tmp, 3);
      for (let j = 0; j < 3; j++) {
        pos.setComponent(j, THREE.MathUtils.lerp(tmp[j], tmp[10+j], t));
        scale.setComponent(j, THREE.MathUtils.lerp(tmp[7+j], tmp[17+j], t));
      }
      world.compose(pos, q, scale).premultiply(parent);
      writeBone(out, (row * this.joints.length + i) * 12, matrix.multiplyMatrices(world, bind));
    }
  }
}
