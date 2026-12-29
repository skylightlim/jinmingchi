"""textures.py: fetch the CC0 textures named in spec.json from Poly Haven (2k, jpg) into boat/textures/<name>/. Run: python3 boat/textures.py"""
import json, urllib.request, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H = Path(__file__).resolve().parent / 'textures'; UA = {'User-Agent': 'texture-fetch/1.0'}
NAMES = sys.argv[1:] or ['lacquered_cherry_wood', 'leather_white', 'fine_grained_wood', 'dark_wooden_planks']
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
def one(n):
    f = json.loads(get(f'https://api.polyhaven.com/files/{n}')); (H / n).mkdir(parents=True, exist_ok=True); got = []
    for k in ('Diffuse', 'Rough', 'nor_gl', 'Displacement', 'AO'):
        if k not in f: continue
        r = f[k].get('2k', next(iter(f[k].values()))); t = 'jpg' if 'jpg' in r else 'png'; p = H / n / f'{k}.{t}'; b = get(r[t]['url']); p.write_bytes(b); got.append((k, len(b) // 1024))
    return n, got
if __name__ == '__main__':
    with ThreadPoolExecutor(4) as e:
        for r in e.map(one, NAMES): print(*r)
