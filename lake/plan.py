# plan.py (uv run --with matplotlib --with numpy python lake/plan.py): draws lake/plan.png, the course, road and stalls on the real lake. Axes as in the game: x along the race (west, from the wide end to the bridge), z towards the camera (north bank); far bank (z < 0) = the real south bank with the road.
import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.patches import Polygon, Rectangle
from course import J, P, game, shore, X1, POLE, ROAD_X, FAR, ROAD, PAVILIONS
if __name__ == '__main__':
    S = {x: shore(x) for x in range(-40, 230, 10)}; print({x: tuple(round(q, 1) if q is not None else None for q in v) for x, v in S.items()})
    f, a = plt.subplots(figsize=(19, 10.5), dpi=100); f.patch.set_facecolor('#e9e4d6'); a.set_facecolor('#b9c39a'); a.add_patch(Polygon(P, fc='#5d8f8c', ec='#3c5a55', lw=2.5, zorder=2))
    for w in J['ways']:
        g = game(w['pts']); T = w['tags']
        if 'building' in T: a.add_patch(Polygon(g, fc='#cfc7b6', ec='#a49c8b', lw=.6, zorder=1))
        elif T.get('highway') in ('footway', 'path', 'steps', 'cycleway', 'pedestrian'): a.plot(g[:, 0], g[:, 1], color='#f3ead2', lw=1.6, zorder=3)
        elif 'highway' in T: a.plot(g[:, 0], g[:, 1], color='#f7f3e8', lw=7, zorder=1); a.plot(g[:, 0], g[:, 1], color='#8d877c', lw=.7, ls='--', zorder=1)
    xs, far = ROAD_X, FAR
    a.plot(xs, ROAD[:, 1], color='#d8b98a', lw=13, solid_capstyle='round', zorder=4); a.text(85, far[41] - 27, 'the old road and stalls, shops behind them', color='#5b3a1c', ha='center', fontsize=15, zorder=9); a.text(70, 45, 'camera side (north bank, path under the trees)', color='#3c4a2a', ha='center', fontsize=15, zorder=9); a.text(-46, 38, 'kayak place', color='#3c4a2a', ha='center', fontsize=14, zorder=9); a.text(250, 48, 'bridge', color='#3c4a2a', ha='center', fontsize=14, zorder=9); a.text(191, -9, 'jetty', color='#3c4a2a', ha='left', fontsize=14, zorder=9)
    for i in range(3, len(xs) - 3, 4): a.add_patch(Rectangle((xs[i] - 1.5, ROAD[i, 1] - 5.8), 3, 2.4, fc='#b8412f', ec='#6e2116', zorder=5))
    for z, c in ((-5, '#b3261e'), (5, '#2e7d4f')): a.plot([0, X1], [z, z], color=c, lw=3, zorder=6); a.annotate('', (X1, z), (X1 - 12, z), arrowprops=dict(arrowstyle='-|>', color=c, lw=3), zorder=6)
    for z in (-10, 0, 10): a.scatter(np.arange(0, X1 + 1, 8), [z] * len(np.arange(0, X1 + 1, 8)), s=16, c='#ffd27a', edgecolors='#9a6a1c', zorder=7)
    a.plot([0, 0], [-11, 11], color='w', lw=4, zorder=6); a.plot([POLE] * 2, [-11, 11], color='#f0c75e', lw=5, zorder=6); a.text(0, 13, 'start', color='w', ha='center', va='top', fontsize=15, zorder=9); a.text(POLE, 13, 'bell chimes', color='#fff1c4', ha='center', va='top', fontsize=15, zorder=9)
    [a.add_patch(Rectangle((x - 3.3, z - 3.3), 6.6, 6.6, angle=t, rotation_point='center', fc='#7d3a2e', ec='#3c1a12', zorder=6)) for x, z, t in PAVILIONS]; a.set_aspect('equal'); a.set_xlim(-62, 268); a.set_ylim(78, -95); a.set_xticks([]); a.set_yticks([]); a.plot([140, 190], [72, 72], color='k', lw=4); a.text(165, 69, '50 m', ha='center', fontsize=13); a.text(-59, 75, 'outline, paths and buildings: © OpenStreetMap contributors', fontsize=10, color='#555')
    f.tight_layout(pad=.4); f.savefig('lake/plan.png')
