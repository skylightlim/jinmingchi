# course.py: the race on the real lake, shared by plan.py and land.py. Only numpy. Axes as in the game, metres: x along the race (west, from the wide end to the bridge), z towards the camera (north bank), 0 = middle between the two lanes; the start line is x = 0.
import json, math, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); J = json.load(open(os.path.join(HERE, 'lake.json'))); need, length, deg, off, s0 = next(b for b in J['best'] if b[0] == 20); _t = math.radians(deg); _d, _n = np.array([math.cos(_t), math.sin(_t)]), np.array([-math.sin(_t), math.cos(_t)])
START = s0 + length - 22                                    # 22 m of open water behind the start line
def game(p): p = np.asarray(p, float); s, o = p @ _d, p @ _n; return np.stack([START - s, -(o - off)], -1)
P = game(J['P']); X1, POLE = 138, 138 + 10.4
def shore(x):                                              # far and near edge of the water that contains the race line
    z = sorted(a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1]) for a, b in zip(P, np.roll(P, -1, 0)) if (a[0] - x) * (b[0] - x) < 0); return max([q for q in z if q < 0], default=None), min([q for q in z if q > 0], default=None)
ROAD_X = np.arange(-20, 166, 2.0); _k = np.hanning(15); _k /= _k.sum(); FAR = np.convolve(np.pad(np.array([shore(x)[0] for x in ROAD_X], float), 7, 'edge'), _k, 'valid'); ROAD = np.stack([ROAD_X, FAR - 13 - 14 * np.exp(-((ROAD_X - 20) / 14) ** 2)], -1)          # middle of the old game's road, 13 m from the water; behind the pavilion on the south-east lawn
PAVILIONS = [(20., -57.1, 8.), (266.4, 19.6, 38.), (251.7, 7.7, 35.), (205., -15., 20.)]; JETTY = (190.2, 0.6, 98.); BRIDGE = (243.6, 28.9, 90.)          # x, z, turn in degrees; the first three from the roofs on the satellite picture (Google Maps, 27 Dec), the last one and the jetty from the Street View spheres
