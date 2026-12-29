# glow.py: lanterns that glow and what their light does (29 Dec, evening): the lantern's silk with the flame's heart in it, the posts lit by their own two lanterns (M_PoleWood, M_PoleGilt), the game's water with long red streaks (M_LakeLive), drops. The game picks them up by name (JmcScreen.cpp: jmc.Heart, jmc.Poles, jmc.Streaks).
# out/glow.json {"only": ["lantern", "poles", "water"]}; without it all three. With graphics.
_g = globals(); exec(compile(open(os.path.join(HERE, 'jobs', 'water.py')).read().split('\ndef work():')[0], 'water.py', 'exec'), _g)
def work():
    f = os.path.join(OUT, 'glow.json'); J = json.load(open(f)) if os.path.exists(f) else {}; only = J.get('only', ['lantern', 'poles', 'water'])
    if 'lantern' in only: yield from make_track('lantern'); forget(); yield tidy()
    if 'poles' in only: yield from poles(); yield tidy()
    if 'water' in only:
        on(WATER, WAT); field = unreal.load_asset(f'{WATER}/field'); foam = texture(os.path.join(WAT, 'textures/foam.png')); yield 5; lake(field, foam, live=True); drop(); yield tidy()
    say('glow done', memory())
