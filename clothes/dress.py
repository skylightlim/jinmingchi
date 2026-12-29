#!/usr/bin/env python3
"""dress.py: pictures of the whole outfit B on Kelvin's own body and head in Blender (a look before Unreal).
  blender -b --factory-startup -t 6 -P clothes/dress.py -- B [--parts B2,B3,B4,B5,B5T] [--shots front,three_quarter,back,waist,head,nape] [--px 700] [--samples 40]
A part without a finished .blend is shown as its plain draped cloth."""
import sys, math
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sew
from sew import arg, log
bpy.ops.wm.read_factory_settings(use_empty=True)
B = sew.load_body(); sc = bpy.context.scene
def plain(n, col, rough):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    return m
def smooth_all(o): o.data.polygons.foreach_set('use_smooth', np.ones(len(o.data.polygons), bool))
skin = plain('skin', (.42, .26, .17), .5)
raw = arg('--raw') is not None
for tag in ('_rest', '_head'):                                  # his real skin, not the closed shape the cloth is draped on
    v, f = sew.read_bin(sew.MH / f'{sew.PERSON}{tag}.bin'); v = v * [1, -1, 1]; f = f[:, ::-1]
    if tag == '_head': f = f[(f < 24049).all(1)]
    o = sew.new_obj('kelvin' + tag, v / 100, f); smooth_all(o); o.data.materials.append(skin)
for k in arg('--parts', 'B2,B3,B4,B5,B5T').split(','):
    p = sew.OUT / f'{k}.blend'; c = sew.CACHE / f'{k}_sim.npz'
    if p.exists() and not (raw and c.exists()):
        with bpy.data.libraries.load(str(p)) as (src, dst):
            dst.objects = [n for n in src.objects if n in (k, k + '_stitches')]
        for o in dst.objects: sc.collection.objects.link(o)
    else:
        z = np.load(c); o = sew.new_obj(k, z['xw'] / 100, z['fw']); smooth_all(o)
        g = next(g for u in sew.D['outfits'] for g in u['garments'] if g['id'] == k)['pieces'][0]['fabric']; o.data.materials.append(plain(g, sew.lin(sew.FAB[g]['tint_hex']), .8))
bpy.ops.mesh.primitive_plane_add(size=30); bpy.context.object.data.materials.append(plain('floor', (.30, .30, .31), .8))
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .60, .66, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .35
rig = bpy.data.objects.new('lights', None); sc.collection.objects.link(rig)
for loc, e, size, col in (((-3.3, -1.6, 2.6), 230, .6, (1, .95, .88)), ((2.8, -2.6, 1.8), 45, 1.6, (.85, .92, 1)), ((1.2, 2.8, 2.6), 95, 1.0, (1, .97, .92))):
    l = bpy.data.lights.new('a', 'AREA'); l.energy, l.size, l.color = e, size, col
    o = bpy.data.objects.new('a', l); o.location = loc; o.parent = rig; o.rotation_euler = (Vector((0, 0, 1.05)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
r, cy, px = sc.render, sc.cycles, int(arg('--px', 700))
r.engine, cy.device, cy.samples, cy.use_denoising, cy.max_bounces = 'CYCLES', 'CPU', int(arg('--samples', 40)), True, 4
sc.view_settings.view_transform = 'AgX'
S = dict(front=((0, 0, .95), (0, -5.2, 1.2), 70, 1.6), three_quarter=((0, 0, .95), (3.2, -4.0, 1.4), 70, 1.6), back=((0, 0, .95), (0, 5.2, 1.3), 70, 1.6),
         waist=((.02, -.1, 1.0), (.35, -1.6, 1.15), 70, 1.1), head=((0, 0, 1.70), (-.75, -1.25, 1.72), 85, 1.1), nape=((0, 0, 1.62), (.7, 1.35, 1.75), 75, 1.1), chest=((0, -.05, 1.38), (-.4, -1.3, 1.5), 75, 1.1),
         side=((0, 0, .95), (-5.2, 0, 1.2), 70, 1.6), hat=((0, 0, 1.76), (-.9, -1.3, 1.80), 85, .8), hat_side=((0, 0, 1.76), (1.6, 0, 1.78), 85, .8), hat_back=((0, 0, 1.76), (.25, 1.6, 1.8), 85, .8), belt=((0, -.1, .98), (0, -1.5, 1.05), 75, .7), feet=((0, -.05, .14), (-.9, -1.4, .45), 75, .7))
for n in arg('--shots', 'front,back').split(','):
    at, frm, cam.lens, k = S[n]
    rig.rotation_euler = (0, 0, math.pi * .92 if n in ('back', 'nape', 'hat_back') else 0)
    co.location = frm; co.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler()
    r.resolution_x, r.resolution_y = px, int(px * k); r.filepath = str(Path(arg('--dir', str(sew.OUT))) / f'rower_{n}.png'); bpy.ops.render.render(write_still=True); log('picture', n)
