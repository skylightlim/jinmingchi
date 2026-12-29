# crew.py: saves one of Epic's own men as a member of the crew: /Game/Crew/<name>. Runs without graphics. Then jobs/retarget.py ("character": "/Game/Crew/<name>") and jobs/rowbody.py.
# out/crew.json: {"who": "Kelvin", "clips": ["Row", "Ready"]}
import json
def work():
    n = json.load(open(os.path.join(OUT, 'crew.json')))['who']; at = f'/Game/Crew/{n}'
    if not LIB.does_asset_exist(at): c = LIB.duplicate_asset(f'{MH}/Presets/{n}', at); yield 3; say('saved', at, LIB.save_asset(at, False)); c = None
    else: say(at, 'is there already')
    json.dump(dict(character=at, people=['Rower']), open(os.path.join(OUT, 'retarget.json'), 'w')); yield tidy()
