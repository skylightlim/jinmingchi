"""waterline.py: half the hull's breadth at still water, every 7.5 cm from stern to bow -> track/out/waterline.json; the water is cut out there, or it would stand inside the boat. Run: ~/.local/opt/hunyuan3d/env/bin/python track/waterline.py"""
import json, sys; from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / 'boat')); from hullform import section
out = []
for x in np.linspace(-600, 600, 161): z, y = [np.asarray(a)[0] for a in section(np.array([float(np.clip(x, -599.9, 599.9))]), np.linspace(0, 1, 400))[:2]]; o = np.argsort(y); out.append(round(float(np.interp(10, y[o], np.abs(z[o]))) if y.min() < 9 else 0., 1))
(H / 'out/waterline.json').write_text(json.dumps(out)); print(out[::8])
