"""breath.py: the wind the dragon blows -> chime/out/breath.fbx (breath_mist: puffs, breath_stream: thin curling lines), chime/textures/puff.png (R cloud, G finer cloud that eats it away; four puffs)
Only seeds are in the mesh: where each puff is, how big and how thick, metahuman/jobs/finish.py works out on the graphics card from one number, the seconds since the breath began.
uv = corner of the puff or (along, across) the line, uv 2 = two random numbers, point colour = three more and the kind (a: 0 mist, 1 line). Run: blender -b --factory-startup -P chime/breath.py"""
import sys; from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; O, T = H / 'out', H / 'textures'
def puff(n=512):
    r = np.random.default_rng(8); im = np.zeros((2 * n, 2 * n, 3), 'u1')
    def cloud(cell, slope): f = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None]); a = 1 / (f + 1 / cell) ** slope; a[0, 0] = 0; q = np.fft.irfft2(np.fft.rfft2(r.normal(size=(n, n))) * a, (n, n)); return (q - q.mean()) / q.std()
    y, x = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing='ij'); s = lambda t: (lambda t: t * t * (3 - 2 * t))(np.clip(t, 0, 1))
    for k in range(4): d = np.hypot(x + .10 * cloud(200, 2.4), y + .10 * cloud(200, 2.4)); a = s((1 - d) / .85) * s((1 - np.maximum(abs(x), abs(y))) / .12); a = a * np.clip(.62 + .22 * cloud(220, 2.9), 0, 1); g = np.clip(.5 + .22 * cloud(120, 2.6), 0, 1); j, i = divmod(k, 2); im[j * n:(j + 1) * n, i * n:(i + 1) * n] = np.round(np.stack([np.clip(a, 0, 1), g, 0 * a], -1) * 255)
    return im
def build():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); r = np.random.default_rng(12); im = puff(); h, w = im.shape[:2]; img = bpy.data.images.new('puff', w, h, is_data=True); img.pixels.foreach_set(np.dstack([im, np.full((h, w), 255, 'u1')])[::-1].astype('f4').ravel() / 255); img.update(); img.filepath_raw = str(T / 'puff.png'); img.file_format = 'PNG'; img.save()
    def mesh(name, V, F, U, U2, C):
        m = bpy.data.meshes.new(name); m.from_pydata((V / 100).tolist(), [], F.tolist()); L = np.empty(len(m.loops), int); m.loops.foreach_get('vertex_index', L); m.uv_layers.new(name='uv').data.foreach_set('uv', U[L].astype('f4').ravel()); m.uv_layers.new(name='seed').data.foreach_set('uv', U2[L].astype('f4').ravel()); m.color_attributes.new('wear', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', C.astype('f4').ravel()); o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); o.select_set(True); print(name, len(F), 'squares')
    n = 170; q = np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]); s = np.repeat(np.c_[(np.arange(n) + r.random(n)) / n, r.random((n, 4))], 4, 0); U = np.tile(q, (n, 1)); mesh('breath_mist', np.c_[740 + U[:, 0], 0 * U[:, 0], 190 + U[:, 1]], np.arange(4 * n).reshape(n, 4), U, s[:, :2], np.c_[s[:, 2:], 0 * s[:, 0]])
    n, k = 46, 44; a, b = np.meshgrid(np.linspace(0, 1, k + 1), [0., 1.]); U = np.tile(np.c_[a.ravel(), b.ravel()], (n, 1)); s = np.repeat(np.c_[(np.arange(n) + r.random(n)) / n, r.random((n, 4))], 2 * k + 2, 0); i = np.arange(k); f = np.stack([i, i + 1, i + k + 2, i + k + 1], 1); F = np.concatenate([f + j * (2 * k + 2) for j in range(n)]); mesh('breath_stream', np.c_[740 + U[:, 0], 0 * U[:, 0], 190 + U[:, 1]], F, U, s[:, :2], np.c_[s[:, 2:], 1 + 0 * s[:, 0]])
    bpy.ops.export_scene.fbx(filepath=str(O / 'breath.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='OFF', add_leaf_bones=False, colors_type='LINEAR', use_tspace=False)
build()
