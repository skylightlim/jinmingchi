# 展示镜头用的 CC0 素材（Poly Haven）：4K 布、木头贴图和一张日落天空。只需跑一次：python3 showcase/fetch.py
import json, os, urllib.request
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'jmc-build'}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
for aid in ('rough_linen', 'fine_grained_wood', 'fabric_pattern_05', 'dark_wooden_planks'):
    files = json.loads(get(f'https://api.polyhaven.com/files/{aid}'))
    for key, tag in (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough')):
        if key not in files: continue
        out = os.path.join(OUT, f'{aid}_{tag}_4k.jpg')
        if not os.path.exists(out): open(out, 'wb').write(get(files[key]['4k']['jpg']['url']))
    print('ok', aid)
hdr = os.path.join(OUT, 'qwantani_sunset_puresky_4k.hdr')
if not os.path.exists(hdr): open(hdr, 'wb').write(get(json.loads(get('https://api.polyhaven.com/files/qwantani_sunset_puresky'))['hdri']['4k']['hdr']['url']))
print('ok sky')
