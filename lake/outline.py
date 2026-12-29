# outline.py <osm.json>: Tasik Varsiti (Universiti Malaya) as metres, from OpenStreetMap (way 278003936; "© OpenStreetMap contributors", ODbL: say so in the credits), and the best line for the race. Writes lake.json.
# Course axes as in the game: x along the race (roughly east, from the bridge to the wide end), z towards the south bank (road, stalls, audience), metres; 0,0 = start line between the lanes.
import json, math, sys, numpy as np, cv2
E = {e['id']: e for e in json.load(open(sys.argv[1]))['elements']}; L = E[278003936]['geometry']; la = [p['lat'] for p in L]; lo = [p['lon'] for p in L]; A0, O0 = (min(la) + max(la)) / 2, (min(lo) + max(lo)) / 2; KX, KY = 111320 * math.cos(math.radians(A0)), 110574
m = lambda g: np.array([((p['lon'] - O0) * KX, -(p['lat'] - A0) * KY) for p in g])          # east, south
P = m(L); q = 4; off = 170; img = np.zeros((2 * off * q, 2 * off * q), np.uint8); cv2.fillPoly(img, [np.round((P + off) * q).astype(int)], 1); D = cv2.distanceTransform(img, cv2.DIST_L2, 5) / q
best = []
for need in (11, 12, 13, 14, 15, 17, 20):
    b = (0,)
    for deg in np.arange(-25, 45, .5):
        t = math.radians(deg); d = np.array([math.cos(t), math.sin(t)]); n = np.array([-d[1], d[0]]); s = np.arange(-160, 160, .5)
        for o in np.arange(-60, 60, 1.0):
            p = ((n * o + d * s[:, None] + off) * q).astype(int); ok = D[p[:, 1].clip(0, len(D) - 1), p[:, 0].clip(0, len(D) - 1)] >= need; c = np.diff(np.concatenate([[0], ok, [0]])); a, e = np.where(c == 1)[0], np.where(c == -1)[0]
            if len(a): k = (e - a).argmax(); r = (e[k] - a[k]) / 2; b = max(b, (r, deg, o, s[a[k]]))
    best.append((need, *b)); print('free to each side', need, 'm: straight water', b[0], 'm, angle', b[1], 'offset', b[2])
json.dump(dict(P=P.tolist(), best=[[float(x) for x in b] for b in best], ways=[dict(tags=e.get('tags', {}), pts=m(e['geometry']).tolist()) for e in E.values() if e.get('geometry') and ('highway' in e.get('tags', {}) or 'building' in e.get('tags', {}) or 'man_made' in e.get('tags', {}))]), open('lake/lake.json', 'w'))
