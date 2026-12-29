# tracks.py: Epic's face tracker on many pictures in one go. out/tracks.json: {name: picture} -> added to out/tracks_done.json {name: {curve: [[x, y], ..]}}. Works without graphics.
import json
def work():
    D = os.path.join(OUT, 'tracks_done.json'); R = json.load(open(D)) if os.path.exists(D) else {}
    for n, p in json.load(open(os.path.join(OUT, 'tracks.json'))).items():
        size, px = unreal.PromotedFrameUtils.get_promoted_frame_as_pixel_array_from_disk(p); r = S.track_face_landmarks_from_image(px, size.x, size.y); r = r[0] if isinstance(r, tuple) else r
        R[n] = {str(k): [[q.x, q.y] for q in v.tracking_points] for k, v in (r or {}).items()}; say(n, size.x, size.y, len(R[n]), 'curves'); yield 1
    json.dump(R, open(D, 'w'))
