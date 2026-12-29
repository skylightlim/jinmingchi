# retarget.py: puts the paddling and drumming motion on a MetaHuman body. From motion/Rower.glb, Drummer.glb and Steersman.glb (he stands) it uses the skeleton and the movement, never the body. Runs in the light editor (./run.sh live.py -nullrhi), about 30 s.
# out/retarget.json (may be missing): {"character": a MetaHuman character such as "/Game/Face/<name>", whose own body the motion is made for ("" = the default body of a new one), "people": ["Rower", "Drummer"], "scale": "fit" or a number, "shift": [cm the hips sit further ahead, cm higher] or "fit", "nudge": {"l": [x, y, z], "r": [...]} cm along the hand's own axes, "pictures": [parts of the clip, 0..1], "again": true to import the GLB files again, "folder": "Drummer" to write into a folder of its own below On_<body> and leave the clips that are there alone}
# Never aim at the plugin's /Body/IdentityTemplate/SKM_Body: it is a small template (head joint at 143 cm, arm 46.8 cm). A new character is 155 cm at the head joint with an arm of 53.1 cm, much like the old rower (153 and 52.5), and reaches the real paddle at scale 1.
# If a body's arms are too short, "fit" first moves the hips on the seat (5 cm ahead, 4 cm up at most), then shrinks the motion about the seat by 5 per cent at most. For scale s her actor must be scaled by 1/s to hold the real paddle (written as actor_scale). Still short after that = BAD: she needs longer arms.
# Makes /Game/Motion/<Person>/ (the old skeleton) and /Game/Motion/On_<body>/ (IK rigs, retargeters, MH_* animations; emptied at every run), out/retarget_<clip>.csv (check, one line a frame), out/retarget_<clip>_tools.json (where paddle and sticks are) and out/retarget.txt (the verdict).
import csv, json
MOTION, GLB = '/Game/Motion', os.path.join(os.path.dirname(HERE), 'motion'); CLIPS = dict(Rower=('Row', 'Ready', 'Idle', 'Win'), Drummer=('Drum', 'Idle', 'Win'), Steersman=('Steer',)); SRC, TGT = unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET
SIDES, FINGERS = (('L', 'l', 'Left'), ('R', 'r', 'Right')), ('index', 'middle', 'ring', 'pinky'); SHAFT, STICK, OAR, SKIN, ANKLE = 117.0, 42.0, 309.5, 29.5, 8.5     # cm: paddle, stick and steering oar lengths, drum skin above the seat, the old skeleton's ankle above its sole
# chain, old skeleton's first and last bone, MetaHuman's first and last bone, goal on the last bone. The first three are spread over a different number of bones, all others go bone to bone. The back starts at spine_03, 13 cm above the hips, because the old one first bends 15 cm above them. It must not start at the old 'hips': the engine turns the old chain by whatever the bone below the new chain did (FKChainsOp.cpp, DecodePose), so the tilt of the hips would count twice and throw her shoulders 25 cm off at the catch.
CHAINS = [('Spine', 'spine', 'upper_chest', 'spine_03', 'spine_05', None), ('Neck', 'neck', 'neck', 'neck_01', 'neck_02', None), ('Head', 'head', 'head', 'head', 'head', None)]
for S_, s_, side_ in SIDES:
    CHAINS += [(side_ + 'Clavicle', f'clavicle_{S_}', f'clavicle_{S_}', f'clavicle_{s_}', f'clavicle_{s_}', None), (side_ + 'Arm', f'upper_arm_{S_}', f'hand_{S_}', f'upperarm_{s_}', f'hand_{s_}', side_ + 'HandIK'), (side_ + 'Leg', f'thigh_{S_}', f'foot_{S_}', f'thigh_{s_}', f'foot_{s_}', side_ + 'FootIK'), (side_ + 'Toe', f'toe_{S_}', f'toe_{S_}', f'ball_{s_}', f'ball_{s_}', None)]
    CHAINS += [(side_ + f.capitalize(), f'{f}_01_{S_}', f'{f}_03_{S_}', f'{f}_01_{s_}', f'{f}_03_{s_}', None) for f in FINGERS + ('thumb',)]
SPREAD = ('Spine', 'Neck', 'Head'); UP = {}                                    # UP: parent of each MetaHuman bone that the seated pose turns
for _, s_, _ in SIDES: UP.update({f'lowerarm_{s_}': f'upperarm_{s_}', f'hand_{s_}': f'lowerarm_{s_}', f'upperarm_{s_}': f'clavicle_{s_}', f'thumb_01_{s_}': f'hand_{s_}', f'thigh_{s_}': 'pelvis', f'calf_{s_}': f'thigh_{s_}', f'foot_{s_}': f'calf_{s_}', f'ball_{s_}': f'foot_{s_}'}); UP.update({f'{f}_metacarpal_{s_}': f'hand_{s_}' for f in FINGERS}); UP.update({f'{f}_01_{s_}': f'{f}_metacarpal_{s_}' for f in FINGERS}); UP.update({f'{f}_0{i}_{s_}': f'{f}_0{i - 1}_{s_}' for f in FINGERS + ('thumb',) for i in (2, 3)})
OLD = ['hips', 'root', 'paddle', 'oar', 'stick_L', 'stick_R', 'spine', 'chest', 'upper_chest', 'neck', 'head'] + [f'{b}_{S_}' for S_, _, _ in SIDES for b in ['clavicle', 'upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe'] + [f'{f}_0{i}' for f in FINGERS + ('thumb',) for i in (1, 2, 3)]]
NEW = ['root', 'pelvis', 'neck_01', 'head'] + [f'spine_0{i}' for i in range(1, 6)] + [f'clavicle_{s_}' for _, s_, _ in SIDES] + list(UP)
# --- sums on plain tuples: a place is (x, y, z) in cm, a turn is (x, y, z, w); mul(a, b) turns by b first, as in Unreal
def add(a, b, k=1.0): return tuple(x + y * k for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def size(a): return math.sqrt(dot(a, a))
def unit(a): n = size(a); return tuple(x / n for x in a)
def mean(ps): return tuple(sum(c) / len(ps) for c in zip(*ps))
def mul(a, b): x, y, z, w = a; p, q, r, s = b; return (w * p + x * s + y * r - z * q, w * q - x * r + y * s + z * p, w * r + x * q - y * p + z * s, w * s - x * p - y * q - z * r)
def inv(q): return (-q[0], -q[1], -q[2], q[3])
def rot(q, v): t = cross(q[:3], v); t = (2 * t[0], 2 * t[1], 2 * t[2]); return add(add(v, t, q[3]), cross(q[:3], t))
def axes(ahead, side):
    """the turn whose x points ahead and whose y points as near to side as it can"""
    x = unit(ahead); y = unit(add(side, x, -dot(side, x))); z = cross(x, y); m = ((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2])); t = m[0][0] + m[1][1] + m[2][2]
    if t > 0: s = 2 * math.sqrt(t + 1); return ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4)
    i = max(range(3), key=lambda k: m[k][k]); j, k = (i + 1) % 3, (i + 2) % 3; s = 2 * math.sqrt(1 + m[i][i] - m[j][j] - m[k][k]); q = [0.0] * 4; q[i] = s / 4; q[j] = (m[j][i] + m[i][j]) / s; q[k] = (m[k][i] + m[i][k]) / s; q[3] = (m[k][j] - m[j][k]) / s; return tuple(q)
def seated(s, t):
    """the MetaHuman's turns in the old skeleton's rest pose (it sits, legs apart, arms hanging), found from bone directions and hinges, so the two skeletons' own bone axes do not matter. Trunk, neck, head and collar bones are upright and relaxed in both and stay. s, t: {bone: (place, turn)}"""
    N, way = {}, lambda X, a, b: sub(X[b][0], X[a][0])
    def put(bone, old, new): N[bone] = mul(mul(axes(*old), inv(axes(*new))), t[bone][1])
    def last(X, a, b): return rot(X[b][1], rot(inv(X[a][1]), way(X, a, b)))      # the fingertip joint has no child: it points the way its parent does
    for S_, s_, _ in SIDES:
        u, f, U, F = way(s, f'upper_arm_{S_}', f'forearm_{S_}'), way(s, f'forearm_{S_}', f'hand_{S_}'), way(t, f'upperarm_{s_}', f'lowerarm_{s_}'), way(t, f'lowerarm_{s_}', f'hand_{s_}'); h, H = cross(u, f), cross(U, F)      # h: the elbow's hinge
        put(f'upperarm_{s_}', (u, h), (U, H)); put(f'lowerarm_{s_}', (f, h), (F, H)); d, a, D, B = way(s, f'hand_{S_}', f'middle_01_{S_}'), way(s, f'index_01_{S_}', f'pinky_01_{S_}'), way(t, f'hand_{s_}', f'middle_01_{s_}'), way(t, f'index_01_{s_}', f'pinky_01_{s_}'); put(f'hand_{s_}', (d, a), (D, B))
        for k in FINGERS + ('thumb',):
            o, n = [f'{k}_0{i}_{S_}' for i in (1, 2, 3)], [f'{k}_0{i}_{s_}' for i in (1, 2, 3)]; x, X = (a, B) if k != 'thumb' else (cross(d, a), cross(D, B))
            put(n[0], (way(s, o[0], o[1]), x), (way(t, n[0], n[1]), X)); put(n[1], (way(s, o[1], o[2]), x), (way(t, n[1], n[2]), X)); put(n[2], (last(s, o[1], o[2]), x), (last(t, n[1], n[2]), X))
        right = lambda b: rot(s[b][1], (1, 0, 0)); level = lambda v: (-v[1], v[0], 0.0); foot = way(t, f'foot_{s_}', f'ball_{s_}')               # the old leg bones' own x is the knee's hinge and points to her right; MetaHuman's right is -x
        put(f'thigh_{s_}', (way(s, f'thigh_{S_}', f'shin_{S_}'), right(f'thigh_{S_}')), (way(t, f'thigh_{s_}', f'calf_{s_}'), (-1, 0, 0))); put(f'calf_{s_}', (way(s, f'shin_{S_}', f'foot_{S_}'), right(f'shin_{S_}')), (way(t, f'calf_{s_}', f'foot_{s_}'), (-1, 0, 0)))
        put(f'foot_{s_}', (way(s, f'foot_{S_}', f'toe_{S_}'), right(f'foot_{S_}')), (foot, level(foot))); flat = unit((foot[0], foot[1], 0)); put(f'ball_{s_}', (rot(s[f'toe_{S_}'][1], (0, 0, 1)), right(f'toe_{S_}')), ((flat[0], flat[1], -.1), level(flat)))
    return N
def turned(N, t, b): return N[b] if b in N else t[b][1] if b not in UP else mul(turned(N, t, UP[b]), mul(inv(t[UP[b]][1]), t[b][1]))
def offset(N, t, b): p = UP[b]; return mul(inv(mul(inv(t[p][1]), t[b][1])), mul(inv(turned(N, t, p)), N[b]))        # retarget poses keep reference * offset per bone, in the parent's axes (IKRetargetProcessor.cpp:71)
def knuckles(X, who): return mean([X[f'{f}_01_{who}'][0] for f in FINGERS])
def goals(s, t, N, k, nudge):
    """where the goals sit, along the MetaHuman hand's and foot's own axes: her knuckles go where the old hand's knuckles are (their wrists are 7.6 and 10.7 cm from the knuckles), her soles where the old soles are"""
    R = {}
    for S_, s_, side in SIDES:
        q, old, new = N[f'hand_{s_}'], sub(knuckles(s, S_), s[f'hand_{S_}'][0]), rot(inv(t[f'hand_{s_}'][1]), sub(knuckles(t, s_), t[f'hand_{s_}'][0])); R[side + 'Arm'] = add(sub(tuple(x * k for x in rot(inv(q), old)), new), nudge.get(s_, (0, 0, 0)))
        R[side + 'Leg'] = tuple(x * (t[f'foot_{s_}'][0][2] - k * ANKLE) for x in rot(inv(t[f'foot_{s_}'][1]), (0, 0, 1)))
    return R
# --- the editor's part
def put(o, **kv): [o.set_editor_property(a, b) for a, b in kv.items()]; return o
def plain(x): p, q = x.translation, x.rotation; return ((p.x, p.y, p.z), (q.x, q.y, q.z, q.w))
def names(mesh): return {str(n).lower().replace('.', '_').replace(' ', '_'): str(n) for n in unreal.AnimPoseExtensions.get_bone_names(unreal.AnimPoseExtensions.get_reference_pose(mesh.skeleton))}
def poses(seq, mesh, bones):
    """[{bone: (place, turn)}] for every frame, in the component's space, as the game would show it (the skeleton's own translation settings applied)"""
    E, real = unreal.AnimPoseExtensions, names(mesh); o = put(unreal.AnimPoseEvaluationOptions(), optional_skeletal_mesh=mesh, evaluation_type=unreal.AnimDataEvalType.RAW); R = []; bones = [b for b in bones if b.lower() in real]
    for f in range(unreal.AnimationLibrary.get_num_keys(seq)): p = E.get_anim_pose_at_frame(seq, f, o); R.append({b: plain(E.get_bone_pose(p, real[b.lower()], unreal.AnimPoseSpaces.WORLD)) for b in bones})
    return R
def bring(who, again):
    """the old skeleton and its clips. The GLB is in metres and faces +x (Interchange makes that cm, z up); turned by 90 degrees here so that it faces +y like a MetaHuman"""
    at = f'{MOTION}/{who}'; have = LIB.list_assets(at) if LIB.does_directory_exist(at) else []
    if again or not have:
        FM = unreal.InterchangeForceMeshType; p = put(unreal.InterchangeGenericAssetsPipeline(), use_source_name_for_asset=True, asset_type_sub_folders=False, scene_name_sub_folder=False, import_offset_rotation=Rt(0, 0, 90)); g = lambda o, n: o.get_editor_property(n)
        put(g(p, 'common_meshes_properties'), force_all_mesh_as_type=FM.IFMT_SKELETAL_MESH, bake_meshes=True, import_lods=False, import_sockets=False); put(g(p, 'mesh_pipeline'), import_static_meshes=False, import_skeletal_meshes=True, create_physics_asset=False, import_morph_targets=False)      # the turn only reaches skeleton and clips with bake_meshes (InterchangeSkeletonHelper.cpp:346, InterchangeAnimSequenceFactory.cpp:530)
        put(g(p, 'animation_pipeline'), import_animations=True, import_bone_tracks=True, custom_bone_animation_sample_rate=24); put(g(p, 'common_skeletal_meshes_and_animations_properties'), import_only_animations=False); q = put(g(p, 'material_pipeline'), import_materials=False); put(g(q, 'texture_pipeline'), import_textures=False)      # without 24 the engine guesses the rate from the clip's length
        a = put(unreal.ImportAssetParameters(), is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(p.get_path_name())]); src = unreal.InterchangeManager.create_source_data(os.path.join(GLB, who + '.glb')); unreal.InterchangeManager.get_interchange_manager_scripted().import_asset(at, src, a); have = LIB.list_assets(at)
    X = [unreal.load_asset(x) for x in have]; mesh = next((x for x in X if isinstance(x, unreal.SkeletalMesh)), None); seqs = {c: x for x in X if isinstance(x, unreal.AnimSequence) for c in CLIPS[who] if x.get_name().lower().endswith(c.lower())}; missing = [c for c in CLIPS[who] if c not in seqs]
    if not mesh or missing: raise RuntimeError(f'{who}: import gave {[(x.get_name(), type(x).__name__) for x in X if x]}; missing: ' + ('mesh ' if not mesh else '') + ' '.join(missing))       # CHECK: names of the clips
    return mesh, seqs
def rest(rig, mesh, bones): real, c = names(mesh), unreal.IKRigController.get_controller(rig); return {b: plain(c.get_ref_pose_transform_of_bone(real[b.lower()])) for b in bones if b.lower() in real}
def make(at, name, kind, factory):
    a = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, at, kind, factory)
    if not a: raise RuntimeError(f'could not make {at}/{name}')
    return a
def rig(at, name, mesh, old):
    """an IK rig with our own chains; the MetaHuman's also gets a two-bone solver per hand and foot. They bend elbow and knee where the motion put them and leave the trunk alone, unlike Epic's full-body solver in IK_MH_IKRig"""
    r, real = make(at, name, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory()), names(mesh); c = unreal.IKRigController.get_controller(r); no = [b for x in CHAINS for b in (x[1:3] if old else x[3:5]) if b.lower() not in real]
    if no: raise RuntimeError(f'{mesh.get_name()} has no bones {no}; it has {sorted(real)[:80]}')
    c.set_skeletal_mesh(mesh); c.set_retarget_root(real['hips' if old else 'pelvis'])
    for n, a, b, x, y, goal in CHAINS:
        first, end = (real[a.lower()], real[b.lower()]) if old else (real[x], real[y])
        if goal and not old: i = c.add_solver('/Script/IKRig.IKRigLimbSolver'); c.set_start_bone(first, i); c.add_new_goal(goal, end); c.connect_goal_to_solver(goal, i)
        got = str(c.add_retarget_chain(n, first, end, goal if goal and not old else 'None'))
        if got != n: raise RuntimeError(f'chain {n} came out as {got}')
    return r
def retargeter(at, who, A_, B_):
    r = make(at, 'RTG_' + who, unreal.IKRetargeter, unreal.IKRetargetFactory()); c = unreal.IKRetargeterController.get_controller(r); c.set_ik_rig(SRC, A_); c.set_ik_rig(TGT, B_); c.remove_all_ops()
    ops = {k: c.get_op_name(c.add_retarget_op(f'/Script/IKRig.IKRetarget{k}Op')) for k in ('ScaleSource', 'PelvisMotion', 'FKChains', 'RunIKRig', 'BlendToSource', 'OffsetGoals')}      # the last two run inside RunIKRig; it finds their parent itself (IKRetargeterController.cpp:1713)
    c.auto_map_chains(unreal.AutoMapChainType.EXACT, True); at_ = {k: c.get_index_of_op_by_name(v) for k, v in ops.items()}; m = {str(a): str(b) for a, b in c.get_chain_map(ops['FKChains']).items()}
    if at_['BlendToSource'] > at_['OffsetGoals']: raise RuntimeError(f'the goal steps are in the wrong order: {at_}')
    # CHECK: the exact mapping, and that the retargeter reports ready
    if m != {x[0]: x[0] for x in CHAINS}: raise RuntimeError(f'chains are mapped wrongly: {m}')
    return r, c, (lambda k: c.get_op_controller(c.get_index_of_op_by_name(ops[k])))
def chains(ctl, field, make_):
    s = ctl.get_settings(); L = []
    for x in s.get_editor_property(field): x = x.copy(); put(x, **make_(str(x.get_editor_property('target_chain_name')))); L.append(x)
    s.set_editor_property(field, L); ctl.set_settings(s)
def pose(c, name, s, t, N):
    """the MetaHuman's retarget pose = the old skeleton's rest pose, so nothing has to be guessed from a T-pose"""
    n = c.create_retarget_pose(name, TGT); hip = lambda X, a, b: mean([X[a][0], X[b][0]]); c.set_retarget_pose_root_offset(n, V(*sub(hip(s, 'thigh_L', 'thigh_R'), hip(t, 'thigh_l', 'thigh_r'))), TGT)
    for b in N: c.set_retarget_pose_bone_rotation_offset(n, b, unreal.Quat(*offset(N, t, b)), TGT)
    c.set_current_retarget_pose(n, TGT)
def settings(ctl, s, t, N, k, J, drop=0.0, shift=(0, 0)):
    x = ctl('ScaleSource'); x.set_settings(put(x.get_settings(), source_scale_factor=k)); chains(ctl('FKChains'), 'chains_to_retarget', lambda n: dict(rotation_mode=unreal.FKChainRotationMode.INTERPOLATED if n in SPREAD else unreal.FKChainRotationMode.ONE_TO_ONE, translation_mode=unreal.FKChainTranslationMode.NONE))
    hip = mean([t['thigh_l'][0], t['thigh_r'][0]]); x = ctl('PelvisMotion'); x.set_settings(put(x.get_settings(), blend_to_source_translation=1.0, translation_offset_local=V(*rot(inv(t['pelvis'][1]), sub(t['pelvis'][0], hip))), translation_offset_global=V(0, *shift)))      # hip joints go exactly where the old ones are; left alone, this op multiplies the hips' movement by the ratio of the two hip heights, 87 : 9 for a seated source (PelvisMotionOp.cpp:226)
    G = goals(s, t, N, k, J['nudge']); chains(ctl('BlendToSource'), 'chains', lambda n: dict(blend_to_source=1.0, translation_alpha=1.0, rotation_alpha=0.0)); chains(ctl('OffsetGoals'), 'chains', lambda n: dict(alpha=1.0, local_translation_offset=V(*G[n]), global_translation_offset=V(0, 0, -drop if n.endswith('Arm') else 0)))
def export(r, A_, B_, seqs, folder):
    i = put(unreal.IKRetargetBatchOperationInputs(), assets_to_retarget=[LIB.find_asset_data(x.get_path_name()) for x in seqs.values()], source_mesh=A_, target_mesh=B_, ik_retarget_asset=r, prefix='MH_', target_path=folder, include_referenced_assets=False); R = unreal.IKRetargetBatchOperation.run_batch_retarget_with_results(i); bad = [(str(x.source_asset.asset_name), x.reason) for x in R if x.status != unreal.IKRetargetBatchAssetStatus.RETARGETED]      # duplicate_and_retarget is deprecated in 5.9 (IKRetargetBatchOperation.h:359)
    if bad: raise RuntimeError(f'not retargeted: {bad}')
    out = {}
    for c, x in seqs.items():
        y = unreal.load_asset(f'{folder}/MH_{x.get_name()}')
        if not y: raise RuntimeError(f'MH_{x.get_name()} is not in {folder}')
        out[c] = y
    return out
def reach(old, new, s, t, N, now):
    """for every frame and arm: the grip, wrist to knuckles, her shoulder in a first try at scale now, the hips, and 98 per cent of the arm's length, an elbow of 157 degrees, the straightest the old rower has"""
    R = []
    for o, n in zip(old, new):
        for S_, s_, _ in SIDES:
            W = mul(mul(o[f'hand_{S_}'][1], inv(s[f'hand_{S_}'][1])), N[f'hand_{s_}']); grip = rot(W, rot(inv(t[f'hand_{s_}'][1]), sub(knuckles(t, s_), t[f'hand_{s_}'][0]))); arm = size(sub(t[f'lowerarm_{s_}'][0], t[f'upperarm_{s_}'][0])) + size(sub(t[f'hand_{s_}'][0], t[f'lowerarm_{s_}'][0])); R.append((knuckles(o, S_), grip, n[f'upperarm_{s_}'][0], o['hips'][0], arm * .98, now))
    return R
def short(R, k, drop=0.0, shift=(0, 0)): return max(size(sub(sub(add(tuple(x * k for x in kn), (0, -shift[0], -shift[1] - drop)), g), add(sh, h, k - now))) - a for kn, g, sh, h, a, now in R)       # cm missing at scale k with the tool held lower by drop and the hips moved (ahead, up) by shift
def first(ok, tries): return next((x for x in tries if ok(x)), tries[-1])
def check(who, clip, seq, old, new, s, t, k, drop, shift):
    """one line a frame, and the worst of each"""
    low = (0, 0, -drop); fps = (len(old) - 1) / seq.get_play_length(); one = next((x for x in ('paddle', 'oar') if x in old[0]), None); tool = {'l': one, 'r': one} if one else {'l': 'stick_L', 'r': 'stick_R'}; long_ = {'paddle': SHAFT, 'oar': OAR}.get(one, STICK); big = lambda p: tuple(x * k for x in p); hip = lambda X, a, b: mean([X[a][0], X[b][0]]); rows = []; bend = lambda X, a, b, c: 180 - math.degrees(math.acos(max(-1, min(1, dot(unit(sub(X[b][0], X[a][0])), unit(sub(X[c][0], X[b][0]))))))); feet0 = {s_: new[0][f'foot_{s_}'][0] for _, s_, _ in SIDES}
    for f, (o, n) in enumerate(zip(old, new)):
        r = dict(frame=f, time=round(f / fps, 4)); hands = {}
        for S_, s_, _ in SIDES:
            at, q = o[tool[s_]]; at = add(big(at), low); grip = add(big(knuckles(o, S_)), low); way = rot(q, (0, 0, 1)); K = knuckles(n, s_); d = sub(K, at); near = size(add(d, way, -dot(d, way))); D = sub(grip, at); should = size(add(D, way, -dot(D, way))); hands[s_] = n[f'hand_{s_}'][0]        # a bone of the old skeleton points along its own z once imported
            for a, v in zip('xyz', hands[s_]): r[f'hand_{s_}_{a}'] = v
            r.update({f'grip_off_{s_}': size(sub(K, grip)), f'knuckles_to_{tool[s_].split("_")[0]}_{s_}': near, f'the_same_before_{s_}': should, f'elbow_{s_}': bend(n, f'upperarm_{s_}', f'lowerarm_{s_}', f'hand_{s_}'), f'elbow_before_{s_}': bend(o, f'upper_arm_{S_}', f'forearm_{S_}', f'hand_{S_}'), f'tip_{s_}_z': add(at, way, long_ * k)[2], f'foot_{s_}_drift': size(sub(n[f'foot_{s_}'][0], feet0[s_]))})
        r['hands_apart'] = size(sub(hands['l'], hands['r'])); r['hands_apart_before'] = k * size(sub(o['hand_L'][0], o['hand_R'][0])); r['hips_off'] = size(sub(hip(n, 'thigh_l', 'thigh_r'), big(hip(o, 'thigh_L', 'thigh_R')))); rows.append(r)
    with open(os.path.join(OUT, f'retarget_{who}_{clip}.csv'), 'w', newline='') as F: w = csv.DictWriter(F, list(rows[0])); w.writeheader(); w.writerows([{a: round(b, 3) for a, b in r.items()} for r in rows])
    T = {b: [[round(x, 4) for x in (*add(big(o[b][0]), low), *o[b][1])] for o in old] for b in sorted(set(tool.values()))}; json.dump(dict(clip=f'{who}_{clip}', fps=round(fps, 3), scale=k, actor_scale=round(1 / k, 4), about='x, y, z in cm and the turn x, y, z, w in the space of the person before actor_scale; the shaft runs along +z from the top grip', tools=T), open(os.path.join(OUT, f'retarget_{who}_{clip}_tools.json'), 'w'))
    top = lambda *n: max(r[a] for r in rows for a in n); off = top('grip_off_l', 'grip_off_r'); e = [r for r in rows if max(r['grip_off_l'], r['grip_off_r']) > 1]; good = off <= 1 + max([0] + [size(v) for v in CONFIG['nudge'].values()]) and top('foot_l_drift', 'foot_r_drift') <= .5 and top('hips_off') <= size(shift) + .5
    line = f"{'ok ' if good else 'BAD'} {who} {clip}: {len(rows)} frames at {fps:.0f} a second; hands off the grip by {top('grip_off_l'):.1f} / {top('grip_off_r'):.1f} cm at worst ({len(e)} frames over 1 cm); feet drift {top('foot_l_drift', 'foot_r_drift'):.2f}, hips off {top('hips_off'):.2f}; elbows at most {top('elbow_l'):.0f} / {top('elbow_r'):.0f} degrees ({top('elbow_before_l'):.0f} / {top('elbow_before_r'):.0f} before)"
    if drop: line += f'; paddle or sticks held {drop:.1f} cm lower than before so that the arms reach'
    if long_ == STICK and clip == 'Drum': line += '; sticks lowest ' + ' / '.join(f"{min(r[f'tip_{s_}_z'] for r in rows) - SKIN * k:.1f} cm above the skin at frame {min(rows, key=lambda r: r[f'tip_{s_}_z'])['frame']}" for _, s_, _ in SIDES)
    say(line); return line
def show(mesh, seq, old, who, clip, k, parts):
    """pictures of the bare body with a plain rod for each tool"""
    a = A.spawn_actor_from_object(mesh, V(0, 0, 60), Rt(0, 0, 0)); c = a.get_component_by_class(unreal.SkeletalMeshComponent); c.set_update_animation_in_editor(True); L = seq.get_play_length()
    for part in parts:
        o = old[int(round(part * (len(old) - 1)))]; c.override_animation_data(seq, False, False, part * L, 1.0); rods = []       # CHECK: that the body shows this moment in the editor
        for b in [x for x in ('paddle', 'stick_L', 'stick_R') if x in o]: n = (SHAFT if b == 'paddle' else STICK) * k; q = o[b][1]; p = add(tuple(x * k for x in o[b][0]), rot(q, (0, 0, 1)), n / 2); m = A.spawn_actor_from_object(unreal.load_asset('/Engine/BasicShapes/Cylinder'), V(p[0], p[1], p[2] + 60), unreal.Quat(*q).rotator()); m.set_actor_scale3d(V(.03, .03, n / 100)); rods.append(m)
        yield 10
        for tag, turn in (('front', 25), ('side', 100)): yield from picture(V(0, 25, 85), 420, turn, f'retarget_{who}_{clip}_{int(part * 100):02d}_{tag}.png', settle=12)
        [A.destroy_actor(m) for m in rods]
    A.destroy_actor(a); yield 2
def body_of(character):
    """the character's own body as a mesh of ours: /Game/Motion/Body/<name>. The character only has it in memory while it is open"""
    n = character.split('/')[-1] if character else 'Default'; at = f'{MOTION}/Body'; to, tmp = f'{at}/{n}', f'{at}/{n}_Tmp'; tools = unreal.AssetToolsHelpers.get_asset_tools()
    if not character and LIB.does_asset_exist(to): return unreal.load_asset(to)
    if character: c = unreal.load_asset(character)
    else: LIB.does_asset_exist(tmp) and LIB.delete_asset(tmp); c = make(at, n + '_Tmp', unreal.MetaHumanCharacter, unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
    if not c or not (S.is_object_added_for_editing(c) or S.try_add_object_to_edit(c)): raise RuntimeError(f'could not open {character or "a new character"}')
    yield 5; a = S.spawn_meta_human_actor(c); yield 10; m = next(x for x in a.get_components_by_class(unreal.SkeletalMeshComponent) if 'body' in x.get_name().lower()).get_skeletal_mesh_asset()
    if LIB.does_asset_exist(to): LIB.delete_asset(to)
    y = tools.duplicate_asset(n, at, m); A.destroy_actor(a); yield 3; close_person(c); yield tidy(); LIB.save_asset(to, False)
    if not character: LIB.delete_asset(tmp)
    if not y: raise RuntimeError(f'could not copy the body to {to}')
    return y
CONFIG = dict(character='', people=['Rower', 'Drummer'], scale='fit', shift='fit', nudge={}, pictures=[], again=False, folder='')
def work():
    f = os.path.join(OUT, 'retarget.json'); CONFIG.update(json.load(open(f)) if os.path.exists(f) else {}); J = CONFIG; n = J['character'].split('/')[-1]; L = []; body = unreal.load_asset(f'{MOTION}/Body/{n}') if J['folder'] and LIB.does_asset_exist(f'{MOTION}/Body/{n}') else (yield from body_of(J['character']))
    at = f'{MOTION}/On_{body.get_name()}' + (f"/{J['folder']}" if J['folder'] else '')
    if LIB.does_directory_exist(at): LIB.delete_directory(at); yield tidy()
    B_ = rig(at, 'IK_' + body.get_name(), body, False); t = rest(B_, body, NEW); say('MetaHuman rig ready: arm', *[round(size(sub(t[f'hand_{s_}'][0], t[f'upperarm_{s_}'][0])), 1) for _, s_, _ in SIDES], 'cm, head joint at', round(t['head'][0][2], 1), memory()); yield 2
    if not (t['hand_l'][0][0] > 10 and t['ball_l'][0][1] > t['foot_l'][0][1]): raise RuntimeError('the MetaHuman body does not face +y')
    for who in J['people']:
        mesh, seqs = bring(who, J['again']); yield 5; A_ = rig(at, 'IK_' + who, mesh, True); s = rest(A_, mesh, OLD); d = lambda a, b: sub(s[b][0], s[a][0]); arm = size(d('upper_arm_L', 'forearm_L')); say(who, 'skeleton: hips', *[round(x, 1) for x in s['hips'][0]], '| upper arm', round(arm, 1), '| left hand', *[round(x, 1) for x in s['hand_L'][0]])
        if abs(arm - 28.6) > .5 or s['hand_L'][0][0] < 20 or (who != 'Steersman' and s['foot_R'][0][1] < 30) or dot(unit(d('thigh_L', 'shin_L')), rot(s['thigh_L'][1], (0, 0, 1))) < .99: raise RuntimeError(f'{who}: size, facing or bone axes are not as expected (28.6 cm upper arm, left hand at x > 20, right foot at y > 30, bones along their own z): ' + str({b: s[b] for b in ('hips', 'hand_L', 'foot_R', 'thigh_L')}))
        r, c, ctl = retargeter(at, who, A_, B_); N = seated(s, t); pose(c, 'Seated', s, t, N); old = {n: poses(x, mesh, OLD) for n, x in seqs.items()}; yield 2; k = 1.0 if J['scale'] == 'fit' else float(J['scale']); settings(ctl, s, t, N, k, J); v = c.validate_retargeter(mesh, body); [say('retargeter:', x) for x in [*v.errors, *v.warnings]]
        if not v.is_ready or len(v.ops_that_cannot_run): raise RuntimeError(f'the retargeter is not ready: {[str(x) for x in v.ops_that_cannot_run]} {[str(x) for x in v.errors]}')
        yield 2
        new = export(r, mesh, body, seqs, at + '/Try'); R = {n: reach(old[n], poses(x, body, NEW), s, t, N, k) for n, x in new.items()}; del new; work_ = [x for n in R if n != 'Win' for x in R[n]]; LIB.delete_directory(at + '/Try'); yield tidy()       # the first try only shows where her shoulders are
        miss = short(work_, k); ways = sorted([(y / 2, z / 2) for y in range(11) for z in range(9)], key=size) if J['shift'] == 'fit' else [tuple(J['shift'])]; shift, k = first(lambda x: short(work_, x[1], 0, x[0]) <= 0, [(w, q) for q in ([1 - i / 200 for i in range(10)] if J['scale'] == 'fit' else [k]) for w in ways]); left = short(work_, k, 0, shift)
        L.append(f"{'BAD ' if left > .05 else ''}{who} on {body.get_name()}: at scale 1 with the old seat the arms are {miss:.1f} cm {'short' if miss > 0 else '(so long enough)'} at worst; made at scale {k:.3f}, hips {shift[0]:.1f} cm ahead and {shift[1]:.1f} cm up" + (f'; scale her actor by {1 / k:.3f} to use the real paddle, drum and boat' if k != 1 else '') + (f'; STILL {left:.1f} cm short' if left > .05 else '')); say(L[-1]); drop = {n: first(lambda d: short(R[n], k, d, shift) <= 0, [i / 2 for i in range(61)]) if n == 'Win' else 0.0 for n in seqs}      # cheering: the tool is simply held a little lower
        done = {}
        for d in sorted(set(drop.values())): settings(ctl, s, t, N, k, J, d, shift); done.update(export(r, mesh, body, {n: x for n, x in seqs.items() if drop[n] == d}, at)); yield 2
        settings(ctl, s, t, N, k, J, 0.0, shift)
        for n, x in done.items(): L.append(check(who, n, x, old[n], poses(x, body, NEW), s, t, k, drop[n], shift)); yield 1
        LIB.save_directory(MOTION, True, True); say(who, 'saved', memory()); yield 2
        if J['pictures']: yield from show(body, done[CLIPS[who][0]], old[CLIPS[who][0]], who, CLIPS[who][0], k, J['pictures'])
    open(os.path.join(OUT, 'retarget.txt'), 'w').write('\n'.join(L) + '\n'); yield tidy()
