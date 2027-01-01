"""prep.py <content_dir> <ep> <work_dir>: narration (Kokoro), captions, vertical 2K clips, music, timeline. Logs counts only."""
import json, math, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf
from PIL import Image
C, EP, W = sys.argv[1:4]
E = json.load(open(f'{C}/episodes/{EP}/episode.json')); P = f'{C}/public/{EP}'; REP = f'{W}/report'; SRC = f'{W}/src'
for d in [REP, SRC, P + '/media', P + '/voice', P + '/music']: os.makedirs(d, exist_ok=True)
FPS = 30; UA = 'deep-ocean-prep/1.0 (personal project)'
def run(c):
    r = subprocess.run(c, capture_output=True)
    if r.returncode: raise RuntimeError(c[0] + ' failed: ' + r.stderr.decode(errors='replace')[-600:])
    return r.stdout.decode(errors='replace')
def get(u, o): run(['curl', '-sSL', '--fail', '--retry', '5', '--retry-delay', '5', '--retry-all-errors', '-A', UA, '-o', o, u]); return o
def media():
    ex = ThreadPoolExecutor(5)
    # photos keep an image extension so ffmpeg can hold them on screen
    ext = lambda u: 'jpg' if u.lower().endswith(('.jpg', '.jpeg', '.png')) else 'mp4'
    return {k: ex.submit(get, u, f'{SRC}/{k}.{ext(u)}') for k, u in E['clips'].items()}, ex.submit(get, E['music']['url'], f'{SRC}/music.oga')
clips, mus = media()
# narration, one file per section, with sentence timings for captions
V = E['voice']; li = 0
if V.get('engine') == 'files':  # one recorded wav per sentence, in order
    def say(t): return sf.read(f"{C}/voices/{V['id']}/line{li:02d}.wav", dtype='float32')
else:
    from kokoro_onnx import Kokoro
    kk = Kokoro(f'{W}/kokoro.onnx', f'{W}/voices.bin')
    def say(t): return kk.create(t, voice=V['id'], speed=V['speed'], lang=V['lang'])
def trim(a):
    i = np.where(np.abs(a) > 0.008)[0]; return a[max(0, i[0] - 600): i[-1] + 1800] if len(i) else a
def chunks(s, n=5):
    w = s.split(); k = max(1, math.ceil(len(w) / n)); q = len(w) / k
    return [' '.join(w[round(i * q): round((i + 1) * q)]) for i in range(k)]
t = 0; shots = []; eras = []; voice = []; caps = []; words = 0; spoken = 0; xf = E['xfade']
for si, s in enumerate(E['sections']):
    lead = 0.35 if si == 0 else 0.45; parts = []; pos = 0.0
    for sen in s['sentences']:
        while li in E.get('skip', []): li += 1  # recorded lines left out of the final cut
        a, sr = say(sen); li += 1; a = trim(a); L = len(a) / sr
        cs = chunks(sen); tot = sum(len(c) for c in cs); q = pos
        for c in cs:
            d = L * len(c) / tot; caps.append({'from': t + round((lead + q) * FPS), 'dur': max(1, round(d * FPS)), 'text': c}); q += d
        parts += [a, np.zeros(int(sr * V['gap']), dtype=a.dtype)]; pos += L + V['gap']; words += len(sen.split()); spoken += L + V['gap']
    sf.write(f'{P}/voice/{s["id"]}.wav', np.concatenate(parts), sr)
    n = math.ceil((lead + pos) * FPS) + (round(E['tail_seconds'] * FPS) if si == len(E['sections']) - 1 else 0)
    voice.append({'src': f'{EP}/voice/{s["id"]}.wav', 'from': t + round(lead * FPS)})
    if s['name']: eras.append({'from': t + 6, 'dur': min(n - 10, 120), 'num': s['num'], 'name': s['name'], 'sub': s['sub']})
    k = len(s['shots'])
    for j, x in enumerate(s['shots']):
        ws = [y.get('w', 1) for y in s['shots']]; a0, a1 = round(n * sum(ws[:j]) / sum(ws)), round(n * sum(ws[:j + 1]) / sum(ws))
        shots.append({**x, 'id': f'{s["id"]}_{j}', 'from': t + a0, 'dur': a1 - a0})
    vend = t + round((lead + pos - V['gap']) * FPS); t += n
total = t; warn = []
# vertical crops; clips are cut to fit and slowed only if the source runs short
# whole photo across the full width, over a dark blurred copy of itself, so names and wide objects are not cropped away
def wide(x):
    f = clips[x['clip']].result(); need = (x['dur'] + xf) / FPS + 0.3; o = f'{P}/media/{x["id"]}.mp4'; a, b, w, h = x['fit']
    still = f'{W}/{x["id"]}_wide.png'
    run(['ffmpeg', '-v', 'error', '-y', *([] if f.endswith('.jpg') else ['-ss', str(x['ss'])]), '-i', f, '-frames:v', '1', '-filter_complex',
         f"[0:v]setsar=1,split[p][q];[p]crop=iw*{w}:ih*{h}:iw*{a}:ih*{b},hqdn3d=1.5:1.5:0:0,scale=1440:-2:flags=lanczos,unsharp=7:7:0.6[f];"
         f"[q]crop=iw*{w}:ih*{h}:iw*{a}:ih*{b},crop='min(iw,ih*9/16)':ih,scale=270:480,gblur=sigma=14,colorlevels=romax=0.32:gomax=0.32:bomax=0.32,scale=1440:2560:flags=bicubic[g];[g][f]overlay=0:(H-h)*0.4,format=rgb24", still])
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', str(FPS), '-i', still, '-t', f'{need:.2f}', '-vf', 'format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', o])
    run(['ffmpeg', '-v', 'error', '-y', '-i', still, '-frames:v', '1', '-vf', 'scale=270:480', f'{W}/{x["id"]}.jpg'])
    return need
def cut(x):
    if x.get('draw'):  # our own moving drawing, made live by the video builder; only the photo under it is prepared here
        if x.get('clip'): run(['ffmpeg', '-v', 'error', '-y', '-i', clips[x['clip']].result(), '-frames:v', '1', f'{P}/media/{x["id"]}.png'])
        Image.new('RGB', (270, 480), (12, 51, 72)).save(f'{W}/{x["id"]}.jpg'); return 0
    if x.get('fit'): return wide(x)
    f = clips[x['clip']].result(); need = (x['dur'] + xf) / FPS + 0.3; o = f'{P}/media/{x["id"]}.mp4'; sl = x.get('slow', 1)
    run(['ffmpeg', '-v', 'error', '-y', *(['-loop', '1', '-framerate', str(FPS)] if f.endswith('.jpg') else ['-ss', str(x['ss'])]), '-t', f'{need * sl:.2f}', '-i', f, '-an', '-vf',
         f"scale='trunc(iw*sar/2)*2':ih,setsar=1,crop=w='trunc(ih*{x.get('z', 1)}*9/16/2)*2':h='trunc(ih*{x.get('z', 1)}/2)*2':x='min(max(iw*{x['cx']}-ow/2,0),iw-ow)':y='min(max(ih*{x.get('cy', .5)}-oh/2,0),ih-oh)',{f'setpts=PTS/{sl},minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1' if sl < 1 else f'fps={FPS}'},hqdn3d=1.5:1.5:4:4,scale=1440:2560:flags=lanczos,unsharp=7:7:0.6,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=1",
         '-t', f'{need:.2f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', o])
    run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{need / 2:.2f}', '-i', o, '-frames:v', '1', '-vf', 'scale=270:480', f'{W}/{x["id"]}.jpg'])
    return need
with ThreadPoolExecutor(4) as ex: list(ex.map(cut, shots))
M = E['music']; run(['ffmpeg', '-v', 'error', '-y', '-i', mus.result(), '-t', str(total / FPS + 1), '-af', 'loudnorm=I=-16:TP=-2', '-ar', '48000', '-ac', '2', '-b:a', '192k', f'{P}/music/bed.mp3'])
v, vc = M['volume'], M['volume_clear']; tag = round(E['tail_seconds'] * FPS) + 10
tl = {'fps': FPS, 'durationInFrames': total, 'xfade': xf, 'grade': 'contrast(1.06) saturate(1.08)',
      'shots': [{**({'src': f'{EP}/media/{x["id"]}.png' if x.get('clip') else '', 'kind': 'draw', 'name': x['draw'], 'calm': bool(x.get('calm'))} if x.get('draw') else {'src': f'{EP}/media/{x["id"]}.mp4', 'kind': 'vid'}), 'from': x['from'], 'dur': x['dur'], 'move': 'push', 'push': 0.05} for x in shots],
      'eras': eras, 'captions': caps, 'voice': voice,
      'music': [{'src': f'{EP}/music/bed.mp3', 'from': 0, 'dur': total, 'at': [0, 10, vend, vend + 20, total - 30, total], 'vol': [0, v, v, vc, vc, 0]}],
      'endTag': {'text': E['end_tag'], 'credit': E.get('credit', 'Footage: NOAA Ocean Exploration'), 'from': total - tag, 'dur': tag}}
json.dump(tl, open(f'{P}/timeline.json', 'w')); json.dump(tl, open(f'{REP}/timeline.json', 'w'))
sh = Image.new('RGB', (270 * 7, 480 * math.ceil(len(shots) / 7)))
for i, x in enumerate(shots): sh.paste(Image.open(f'{W}/{x["id"]}.jpg'), (270 * (i % 7), 480 * (i // 7)))
sh.save(f'{REP}/proof.jpg', quality=85)
json.dump({'seconds': total / FPS, 'wpm': words / spoken * 60}, open(f'{REP}/info.json', 'w'))
print(f'{len(shots)} shots, {len(voice)} voice parts, {total / FPS:.1f}s')
