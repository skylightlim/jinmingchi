"""./job.sh jobs/review.py 600 with a graphics editor. Photograph a saved person.

out/review.json: {"name", "tag", "wear": {slot: item} or null, "cams": from
face/cams.py}. The cameras are the ones that face/natural.py found for the
three reference photos, so every picture can be laid over its photo.
"""
import math
import os

import json

WIDTH = 2240                                                                                  # twice the size of the sheet, so that lashes and hair are smooth
J = json.load(open(os.path.join(OUT, 'review.json')))
NAME = J['name'] + J.get('tag', '')


def shoot(tag, cam, WIDTH=WIDTH):
    rotation = unreal.MathLibrary.make_rot_from_xz(V(*cam['forward']), V(*cam['up']))
    camera = A.spawn_actor_from_class(unreal.CameraActor, V(*cam['eye']), rotation)
    camera.camera_component.set_field_of_view(cam['fov'])
    camera.camera_component.set_editor_property('constrain_aspect_ratio', False)
    try:
        yield 2
        name = os.path.join(OUT, NAME + '_' + tag + '.png')
        say('photographing', tag, memory())
        unreal.AutomationLibrary.finish_loading_before_screenshot()
        task = unreal.AutomationLibrary.take_high_res_screenshot(WIDTH, WIDTH*5//4, name, camera)
        for _ in range(900):
            if not task or task.is_task_done():
                break
            yield 1
        else:
            raise RuntimeError('Screenshot timed out')
        yield 2
        say('captured', name, memory())
    finally:
        A.destroy_actor(camera)


def studio():
    """the photo light of the reference, from the lamps that mhlib.room made; returns the lamp to remove afterwards"""
    for setting in ['r.Shadow.MaxResolution 1536', 'r.HighResScreenshotDelay 4', 'r.AntiAliasingMethod 2']:
        unreal.SystemLibrary.execute_console_command(None, setting)
    for x in A.get_all_level_actors():
        if isinstance(x, unreal.PostProcessVolume):
            settings = x.get_editor_property('settings')
            settings.set_editor_property('auto_exposure_bias', .28)
            x.set_editor_property('settings', settings)
        if isinstance(x, unreal.RectLight):
            at = x.get_actor_location()
            comp = x.get_component_by_class(unreal.LightComponent)
            if at.x < 0:                                              # the key: soft, in front and well above, so that brow, nose and chin throw a shadow as in the photo
                key = V(-22, 150, 262)
                x.set_actor_location_and_rotation(key, unreal.MathLibrary.find_look_at_rotation(key, V(0, 0, 146)), False, False)
                comp.set_editor_property('source_width', 120)
                comp.set_editor_property('source_height', 80)
                comp.set_intensity(9.0)
            elif at.y > 0:
                comp.set_editor_property('specular_scale', .4)
                comp.set_intensity(1.5)
        if isinstance(x, unreal.SkyLight):
            x.get_component_by_class(unreal.SkyLightComponent).set_intensity(.30)
    # Soft bounce on the visible cheek and under the jaw.
    bounce = light(unreal.RectLight, V(-158, 14, 117), V(0, 0, 141), 1.3, 165, (1, .94, .9))
    fill = bounce.get_component_by_class(unreal.LightComponent)
    fill.set_editor_property('cast_shadows', False)
    fill.set_editor_property('specular_scale', .08)
    return bounce


def work():
    bounce = studio()
    c = unreal.load_asset('/Game/Face/' + J['name'])
    if not c or not S.try_add_object_to_edit(c):
        raise RuntimeError('Could not open ' + J['name'])
    try:
        with open(os.path.join(OUT, J['name'] + '_landmarks.json')) as f:
            saved = json.load(f)
        current = [[p.x, p.y, p.z] for p in S.get_face_landmarks(c)]
        if len(saved) != len(current) or any(abs(x-y) > .001 for a,b in zip(saved,current) for x,y in zip(a,b)):
            raise ValueError('The reopened person failed the landmark check')
        say('verified', len(saved), 'saved landmarks')
        for slot, item in (J.get('wear') or {}).items():
            wear(c, slot, item)
        S.assemble_for_preview(c)
        yield 2
        actor = S.spawn_meta_human_actor(c)
        try:
            yield 5
            with open(os.path.join(HERE, 'jobs', 'look.py')) as f:
                exec(f.read().split('def work():')[0], globals())
            face_points(actor, os.path.join(OUT, NAME + '_points.bin'))
            for tag in ('front', 'three', 'side', 'front'):              # hair appears a few seconds late in a fresh editor, so the first picture is taken again
                yield from shoot(tag, J['cams'][tag])
        finally:
            A.destroy_actor(actor)
    finally:
        close_person(c)
        A.destroy_actor(bounce)
    yield tidy()
