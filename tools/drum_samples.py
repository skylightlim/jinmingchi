# 下载并裁好大屏用的鼓声：Freesound 上 sazanami12 录的「Chinese Bass Drum Dagu」（中国大鼓），CC0 公有领域。
# 每段只有一击：鼓心重/轻、鼓边重/轻。裁成同样的格式：击打瞬间放在文件开头后 PRE 秒，留 2.4 秒尾音、末尾淡出。
# 用法：python3 tools/drum_samples.py   （需要 ffmpeg、numpy、scipy）→ audio/dagu-*.wav
import os, subprocess, tempfile, urllib.request
import numpy as np, scipy.io.wavfile as W

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'audio')
SR, PRE, KEEP, FADE = 44100, 0.004, 2.4, 0.9   # PRE 要和 src/audio.js 里的 PRE 一致
SOUNDS = {   # Freesound 编号 → 文件名
    856549: 'dagu-center-loud', 856550: 'dagu-center-soft',
    856551: 'dagu-edge-loud', 856552: 'dagu-edge-soft',
}

def fetch(sid, tmp):
    url = f'https://cdn.freesound.org/previews/{sid // 1000}/{sid}_17110092-hq.mp3'
    mp3, wav = os.path.join(tmp, f'{sid}.mp3'), os.path.join(tmp, f'{sid}.wav')
    req = urllib.request.Request(url, headers={'User-Agent': 'jinmingchi-build'})
    with urllib.request.urlopen(req) as r, open(mp3, 'wb') as f: f.write(r.read())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-ac', '2', '-ar', str(SR), wav], check=True)
    sr, x = W.read(wav)
    return x.astype(np.float32) / 32768

def trim(x):
    a = np.abs(x).max(1)
    on = int(np.argmax(a > 0.1 * a.max()))          # 第一下超过峰值 10% 的样本 = 击打瞬间
    s = on - int(PRE * SR); y = x[s:s + int(KEEP * SR)].copy()
    n0 = int(0.002 * SR); y[:n0] *= np.linspace(0, 1, n0)[:, None]           # 开头前置的底噪 2 ms 淡入
    nf = int(FADE * SR); y[-nf:] *= (np.cos(np.linspace(0, np.pi, nf)) * 0.5 + 0.5)[:, None]
    return y * (0.89 / np.abs(y).max())              # 峰值 -1 dBFS

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for sid, name in SOUNDS.items():
            y = trim(fetch(sid, tmp))
            W.write(os.path.join(OUT, name + '.wav'), SR, (y * 32767).astype(np.int16))
            print(name, f'{len(y) / SR:.2f}s')
