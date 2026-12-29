"""look.py: which towers each camera of the game sees, by the map: turn and height in the picture against the direction the camera looks (nothing hidden yet)"""
import json, math
from pathlib import Path
H = Path(__file__).resolve().parent; T = json.load(open(H / 'out/towers.json'))
# camera places on the lake as in JmcDrone.cpp, in the middle of the race (boat at x 60) and at the ends: at, look at, vertical field
CAM = dict(chase=((45, 4.2, 1.5), (80, .8, 0), 40), wide=((51, 2., 17), (64.5, 1.3, -1.5), 42), crew=((65, 1.9, 8.3), (59, .85, 5), 40), cheer_end=((145, 2.35, 8.1), (137, 1.15, 5), 38), harbor=((16.6, 1.7, 10.6), (6.2, 2.1, -5.4), 40), win=((160, 2.5, 8), (140, 3, -20), 40))
for n, (a, b, f) in CAM.items():
    d = (b[0] - a[0], b[2] - a[2]); yaw = math.atan2(d[1], d[0]); half = math.degrees(math.atan(math.tan(math.radians(f / 2)) * 16 / 9)); s = []
    for q in T:
        dx, dz = q['x'] - a[0], q['z'] - a[2]; r = math.hypot(dx, dz); t = (math.degrees(math.atan2(dz, dx) - yaw) + 180) % 360 - 180; up = math.degrees(math.atan2(q['high'] - a[1], r))
        if abs(t) < half and up > 4: s.append((up, t, q['name'] or q['id'], round(r)))
    print(f'{n:10s} +-{half:.0f} deg:', '; '.join(f'{c} {u:.0f} up at {t:+.0f}' for u, t, c, r in sorted(s, reverse=True)[:9]) or 'nothing over 4 degrees')
