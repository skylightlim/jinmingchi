# film.py: a raw .mjpeg of the game -> a small mp4.  blender -b --factory-startup -P film.py -- <in.mjpeg> <out.mp4> [height]
import bpy, sys, os, tempfile
src, out, *h = sys.argv[sys.argv.index('--') + 1:]; h = int(h[0]) if h else 720
d = tempfile.mkdtemp(prefix='jmcfilm'); b = open(src, 'rb').read(); at = 0; names = []
while True:
    a = b.find(b'\xff\xd8\xff', at); e = b.find(b'\xff\xd9\xff\xd8\xff', a + 3) if a >= 0 else -1
    if a < 0: break
    end = e + 2 if e >= 0 else len(b); names.append(f'{len(names):05d}.jpg'); open(os.path.join(d, names[-1]), 'wb').write(b[a:end]); at = end
s = bpy.context.scene; q = s.sequence_editor_create(); st = q.strips.new_image('film', os.path.join(d, names[0]), 1, 1); [st.elements.append(n) for n in names[1:]]
st.frame_final_duration = len(names); w0, h0 = st.elements[0].orig_width or 1920, st.elements[0].orig_height or 1080
r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage = round(h * w0 / h0 / 2) * 2, h, 100; r.fps = 30; s.frame_start, s.frame_end = 1, len(names); st.transform.scale_x = st.transform.scale_y = h / h0
s.view_settings.view_transform = 'Standard'; s.view_settings.look = 'None'; r.image_settings.media_type = 'VIDEO'; r.image_settings.file_format = 'FFMPEG'; f = r.ffmpeg; f.format = 'MPEG4'; f.codec = 'H264'; f.constant_rate_factor = 'HIGH'; f.ffmpeg_preset = 'GOOD'; f.audio_codec = 'NONE'
r.filepath = out; r.use_file_extension = False; bpy.ops.render.render(animation=True); [os.remove(os.path.join(d, n)) for n in names]; os.rmdir(d); print('FILM', len(names), 'pictures', w0, h0, os.path.getsize(out) // 1024, 'KB')
