"""thin.py: which points of a finished moving robe the camera needs, so that the joys fit into the graphics card twice as smoothly. From <run>_baked.npz and <run>_lods.npz (row_loop.py, row_lods.py: any first try of the same movement) to
clothes/out/row/<run>_thin.npz; with that file there row_loop.py writes only these points: 80000 triangles near, 26000 and 8000 farther away. Run: ~/.local/opt/hunyuan3d/env/bin/python clothes/thin.py Kelvin_Cheer [...]"""
import sys; from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent / 'out/row'
for run in sys.argv[1:]:
    Z, L = np.load(R / f'{run}_baked.npz'), np.load(R / f'{run}_lods.npz'); c = Z['tri'].ravel(); first = np.full(c.max() + 1, -1); first[c[::-1]] = np.arange(len(c))[::-1]          # points are counted anew in every robe, the corners of its triangles are not
    out = {f'{k}{l}': (first[L[f'tri{l}']] if k == 'at' else L[f'{k}{l}']) for l in (1, 2, 3) for k in ('at', 'name', 'uv', 'gold')}; assert all((out[f'at{l}'] >= 0).all() for l in (1, 2, 3)); np.savez_compressed(R / f'{run}_thin.npz', corners=len(c), check=Z['uv'].reshape(-1, 2)[::97], **out); print(run, [len(out[f'at{l}']) for l in (1, 2, 3)], 'triangles')
