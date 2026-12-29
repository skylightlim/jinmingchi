"""plan.py <overpass answers.json ...>: the tall buildings of Kuala Lumpur as they really stand round Tasik Varsiti (OpenStreetMap, ODbL: credits) -> city/out/towers.json: name, place in the game's axes (metres: x west along the race, z north), height, outline size, and how high they stand in the sky
Python: ~/.local/opt/hunyuan3d/env/bin/python"""
import json, math, sys
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / 'lake')); from course import game
L = next(e for e in json.load(open(H.parent / 'lake/osm.json'))['elements'] if e['id'] == 278003936)['geometry']; la, lo = [p['lat'] for p in L], [p['lon'] for p in L]; A0, O0 = (min(la) + max(la)) / 2, (min(lo) + max(lo)) / 2; KX, KY = 111320 * math.cos(math.radians(A0)), 110574
def at(lat, lon): return game([[(lon - O0) * KX, -(lat - A0) * KY]])[0]
def num(s):
    try: return float(str(s).split()[0].replace(',', '.').replace('m', ''))
    except ValueError: return 0.
if __name__ == '__main__':
    seen, T = set(), []
    for f in sys.argv[1:]:
        for e in json.load(open(f))['elements']:
            t = e.get('tags', {}); c = e.get('center') or e
            if e['id'] in seen or 'lat' not in c: continue
            seen.add(e['id']); h = num(t.get('height', 0)) or num(t.get('building:levels', 0)) * 3.5; x, z = at(c['lat'], c['lon']); d = math.hypot(x - 60, z); east, north = (c['lon'] - O0) * KX, (c['lat'] - A0) * KY
            T.append(dict(name=t.get('name', ''), id=e['id'], x=round(x), z=round(z), high=round(h), far=round(d), compass=round(math.degrees(math.atan2(east, north)) % 360), up=round(math.degrees(math.atan2(h, d)), 1)))
    T.sort(key=lambda q: -q['up']); json.dump(T, open(H / 'out/towers.json', 'w'), ensure_ascii=False, indent=0); a, b = at(A0, O0), at(A0 + .001, O0); print(len(T), 'towers; north in game axes:', np.round((b - a) / np.hypot(*(b - a)), 2))
    for q in T[:45]: print(f"{q['up']:5.1f} deg up  compass {q['compass']:3d}  {q['far']:6d} m  {q['high']:4d} m high  game x {q['x']:6d} z {q['z']:6d}  {q['name']}")
    print('--- the famous ones')
    for q in T:
        if any(k in q['name'] for k in ('Petronas', 'Merdeka 118', 'Exchange 106', 'Menara Kuala Lumpur', 'KL Tower', 'Telekom', 'TM', 'Four Seasons')): print(q)
