# builtlook.py: photographs the assembled men (/Game/Built/<name>, from assemble.py) in the studio room and says how heavy they are. out/builtlook.json: {"who": ["Kelvin"], "lod": 0}
import json
def work():
    J = json.load(open(os.path.join(OUT, 'builtlook.json')))
    for n in J['who']:
        all_ = LIB.list_assets(f'/Game/Built/{n}'); bp = [p for p in all_ if p.split('/')[-1].startswith('BP_')]; say(n, len(all_), 'files; blueprint', bp)
        for p in all_:
            a = unreal.load_asset(p.split('.')[0])
            if isinstance(a, unreal.SkeletalMesh):
                sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem); k = sub.get_lod_count(a); say('  mesh', a.get_name(), 'corners per version', [sub.get_num_verts(a, i) for i in range(k)], 'materials', len(a.get_editor_property('materials')))
        a = A.spawn_actor_from_class(LIB.load_blueprint_class(bp[0].split('.')[0]), V(0, 0, 0), Rt(0, 0, 0)); yield 60
        for c in a.get_components_by_class(unreal.ActorComponent):
            if 'LODSync' in c.get_class().get_name() and J.get('lod', 0) >= 0: c.set_editor_property('forced_lod', J.get('lod', 0))
        say('  parts', [f'{c.get_name()}:{c.get_class().get_name()}' for c in a.get_components_by_class(unreal.PrimitiveComponent)]); yield 200; at = face_of(a); say('  face at', at, memory())
        for name, turn, dist, up in (('front', 0, 110, 0), ('side', 38, 110, 4)): yield from picture(at, dist, turn, f'built_{n}_{name}.png', up, 22, 900, 1125, 60)
        yield from picture(V(at.x, at.y, 95), 520, 12, f'built_{n}_body.png', 10, 24, 700, 1125, 30)
        A.destroy_actor(a); yield tidy()
    say('pictures done', memory())
