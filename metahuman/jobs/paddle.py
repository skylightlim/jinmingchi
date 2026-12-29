# paddle.py: brings the rowers' paddle (boat/paddle.py) and the steering oar into Unreal: /Game/Boat/Paddle_<hash>/paddle, M_Paddle. With graphics; jobs/rowfilm.py puts it into the men's hands.
# out/paddle.json {"tools": ["paddle", "oar", "crutch"] (the fork the oar rests in, boat/crutch.py; after the oar), "shots": ["whole", "blade", "back", "grip", "throat"]}: pictures out/<tool>_<shot>.png, blade down. S_: middle of the picture (cm from the grip), distance, turn, camera height, angle, width, height.
import json
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'boat.py')).read().split('\ndef work():')[0], 'boat.py', 'exec'), _g)
S_ = dict(paddle=dict(whole=(58, 240, 24, 20, 21, 900, 1400), blade=(92, 240, 24, 20, 11, 900, 1200), back=(92, 240, 204, 20, 11, 900, 1200), grip=(4, 130, 24, 34, 14, 1200, 900), throat=(70, 130, 24, 20, 14, 1200, 900)),
    oar=dict(blade=(268, 240, 24, 20, 20, 900, 1200), throat=(234, 130, 24, 20, 14, 1200, 900), grip=(10, 130, 24, 34, 14, 1200, 900)))
def work():
    f = os.path.join(OUT, 'paddle.json'); J = json.load(open(f)) if os.path.exists(f) else {}
    for n in J.get('tools', ['paddle']):
        k = 'oar' if n == 'crutch' else n; m = unreal.load_asset(f'{AT}/M_Oar') if n == 'crutch' else layered(n.capitalize(), 'metal', [f'{k}/{k}_{q}.png' for q in ('colour', 'orm', 'normal')]); by = dict(crutch=unreal.load_asset(f'{AT}/M_HullRail'), crutch_nails=unreal.load_asset(f'{AT}/M_Iron')); yield 5; E = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)          # the fork: wood like the rail, rope from the oar's picture
        for x in meshes(n):
            q = x.get_editor_property('nanite_settings')
            if not q.get_editor_property('enabled'): q.set_editor_property('enabled', True); E.set_nanite_settings(x, q, True); yield 3
            [x.set_material(i, by.get(x.get_name(), m)) for i in range(len(x.get_editor_property('static_materials')))]; LIB.save_loaded_asset(x); b = x.get_bounding_box(); say(x.get_path_name(), 'from', [round(v, 1) for v in b.min.to_tuple()], 'to', [round(v, 1) for v in b.max.to_tuple()], 'triangles', x.get_num_triangles(0)); yield 5
            for s in J.get('shots', []):
                z, dist, turn, up, fov, w, h = S_[n][s]; a = A.spawn_actor_from_object(x, V(0, 0, 150 + z)); a.set_actor_rotation(unreal.Rotator(roll=180, pitch=0, yaw=0), False); yield 12          # blade down, as it hangs in the hand
                if s == J['shots'][0]: yield from picture(V(0, 0, 150), dist, turn, 'warmup.png', up, fov, settle=60)
                yield from picture(V(0, 0, 150), dist, turn, f'{n}_{s}.png', up, fov, w, h, settle=45); A.destroy_actor(a); yield 2
        yield tidy()
    say('tools done', memory())
