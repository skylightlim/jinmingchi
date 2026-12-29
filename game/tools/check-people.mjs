// 检查网页实际加载的 GLB。骨架动画是普通浮点数组，不需要解码 Draco 网格。
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

function check(file, kinds, minClips) {
  const b = readFileSync(new URL('../models/' + file + '.glb', import.meta.url));
  const end = 20 + b.readUInt32LE(12);
  const { nodes, animations, accessors, bufferViews } = JSON.parse(b.subarray(20, end));
  const names = new Set(animations.map(a => a.name));
  assert.ok(names.size >= minClips, file + ' 缺动作片段');
  for (const kind of kinds) {
    const rig = nodes.find(n => n.name === kind + 'Rig');
    assert.ok(rig, kind + ' 缺骨架');
    for (const suffix of file === 'crowd' ? ['', 'Mid', 'Lo', 'Far', 'Vfar'] : ['', 'Mid', 'Lo']) {
      assert.ok(nodes.some(n => n.name === kind + suffix), kind + suffix + ' 缺网格');
    }
    if (file === 'crowd') {
      const speeds = Object.fromEntries(rig.extras.speeds.split(',').map(kv => kv.split(':')));
      for (const action of ['Walk', ...(['Boy', 'Girl'].includes(kind) ? ['Run', 'HoldR'] : ['HoldL'])]) {
        assert.ok(names.has(kind + '.' + action) && Number(speeds[action]) > 0, kind + '.' + action);
      }
    }
  }
  for (const clip of animations) {
    const loop = !['Steersman.Motor', 'Steersman.Drive'].includes(clip.name);
    let joints = 0;
    for (const { target, sampler } of clip.channels) {
      if (target.path !== 'rotation') continue;
      const bone = nodes[target.node].name;
      if (/^(prop|motor|paddle|oar|stick|cord)/.test(bone)) continue;
      const a = accessors[clip.samplers[sampler].output], view = bufferViews[a.bufferView];
      assert.ok(a.componentType === 5126 && a.type === 'VEC4' && !view.byteStride);
      const q = new Float32Array(b.buffer, b.byteOffset + end + 8 + (view.byteOffset || 0) + (a.byteOffset || 0), a.count * 4);
      // 四元数 q 与 -q 是同一个旋转。
      function angle(i, j) {
        let dot = 0;
        for (let k = 0; k < 4; k++) dot += q[i + k] * q[j + k];
        return Math.acos(Math.min(1, Math.abs(dot))) * 360 / Math.PI;
      }
      const limit = /^(thumb|index|middle|ring|pinky)/.test(bone) ? 60 : 40;
      for (let i = 4; i < q.length; i += 4) {
        assert.ok(angle(i - 4, i) <= limit, clip.name + ' ' + bone + ' 跳变，采样点 ' + i / 4);
      }
      if (loop) assert.ok(angle(0, q.length - 4) < 1, clip.name + ' ' + bone + ' 首尾不连续');
      joints++;
    }
    assert.ok(joints, clip.name + ' 缺骨骼旋转');
  }
  console.log('✓ ' + file + '.glb，' + kinds.length + ' 副骨架，' + names.size + ' 个动作片段');
  if (process.argv.includes('--blender')) {
    execFileSync('blender', ['-b', '-noaudio', 'models/src/' + file + '.blend', '--python-exit-code', '1',
      '-P', 'blender/audit.py', '--', '--rigs', kinds.map(k => k + 'Rig').join(','), '--min-clips', String(minClips), '--check'],
    { stdio: 'inherit', env: { ...process.env, ALSOFT_DRIVERS: 'null' } });
  }
}
check('figures', ['Rower', 'Drummer', 'Steersman'], 10);
check('crowd', ['Scholar', 'Lady', 'Worker', 'Boy', 'Girl', 'Anchor', 'Press'], 104);
