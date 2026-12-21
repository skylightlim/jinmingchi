# 下载建模用的 CC0 贴图（Poly Haven）到 blender/tex/。只需跑一次：python3 blender/fetch_tex.py
# 网页运行时不需要这些文件（贴图已打进 models/*.glb），只有重新跑 Blender 脚本时才用。
import json, os, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'tex'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'jmc-build'}
WANT = {'grey_roof_tiles': '2k', 'japanese_stone_wall': '2k', 'cobblestone_large_01': '2k', 'clay_plaster': '1k', 'grass_ground': '1k',
        'fine_grained_wood': '1k', 'bark_willow': '1k', 'brown_planks_05': '1k', 'rough_linen': '1k', 'dark_wooden_planks': '1k'}
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
for aid, res in WANT.items():
    files = json.loads(get(f'https://api.polyhaven.com/files/{aid}'))
    for key, tag in (('Diffuse', 'diff'), ('nor_gl', 'nor')):
        out = os.path.join(OUT, f'{aid}_{tag}.jpg')
        if not os.path.exists(out): open(out, 'wb').write(get(files[key][res]['jpg']['url']))
    print('ok', aid)
hdr = os.path.join(HERE, '..', 'models', 'night_sky.hdr')
if not os.path.exists(hdr):
    open(hdr, 'wb').write(get(json.loads(get('https://api.polyhaven.com/files/kloppenheim_02_puresky'))['hdri']['2k']['hdr']['url'])); print('ok night_sky.hdr')
# 写实人体参考：Blender Studio「Human Base Meshes」v1.4.1（CC0），解剖比例和骨骼都从这里量（anatomy.py / realhuman.py）
ref = os.path.join(HERE, 'ref', 'human_base_meshes_bundle.blend')
if not os.path.exists(ref):
    import io, zipfile
    os.makedirs(os.path.dirname(ref), exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(get('https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip')))
    name = next(n for n in z.namelist() if n.endswith('.blend') and 'human_base_meshes' in n.lower())
    open(ref, 'wb').write(z.read(name)); print('ok', os.path.basename(ref))
