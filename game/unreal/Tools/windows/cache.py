# 引擎里跑（同目录的 cache.sh 会叫）：把每个模型、每个人、每张贴图读一遍，算好的数据（Nanite、距离场、卡片、压好的贴图）就都进了 DerivedDataCache/DDC.ddp。
# Windows 那台的引擎会自己去读这个文件，不用再算一遍：这里一栋楼要一两分钟、五个多 GB 内存，那台只有 16 GB。
# 5.9 的键里只有内容和引擎的版本，没有平台名（StaticMesh.cpp BuildStaticMeshDerivedDataKeySuffix、SkeletalMesh.cpp BuildDerivedDataKey），Linux 上算的 Windows 认得。着色器两边不一样，不装
import time, unreal
REG = unreal.AssetRegistryHelpers.get_asset_registry(); REG.search_all_assets(True); t0 = time.time(); N, bad = {}, []
def free(p): q = unreal.find_package(p); q and unreal.EditorLoadingAndSavingUtils.unload_packages([q])
def ask(o):                                                    # 要一个得等它算完才答得出的数
    if isinstance(o, unreal.StaticMesh): return max(o.get_num_nanite_triangles(), o.get_num_triangles(0))
    if isinstance(o, unreal.SkeletalMesh): return unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem).get_num_verts(o, 0)
    if isinstance(o, unreal.Texture2D): return o.blueprint_get_size_x()
    return 1
for kind in ('Tex', 'Mesh', 'People', 'Anim'):
    for d in sorted(REG.get_assets_by_path(f'/Game/Jmc/{kind}', recursive=True) or [], key=lambda d: str(d.asset_name)):
        path = str(d.package_name)
        try: k = ask(d.get_asset())
        except Exception as e: k = 0; unreal.log_error(f'[jmc] {path}：{e}')
        N[kind] = N.get(kind, 0) + 1
        if not k: bad.append(path)
        free(path)
    unreal.log(f'[jmc] {kind}：{N.get(kind, 0)} 个，{time.time() - t0:.0f} 秒')
unreal.log(f'[jmc] cache: {sum(N.values())} assets read, {len(bad)} empty {bad[:6]}')
