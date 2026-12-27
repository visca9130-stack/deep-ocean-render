"""voice.py <model> <voice_dir> <work_dir>: several takes per line, checked by speech recognition; keeps the clearest. Logs scores only."""
import sys, json, re, difflib, numpy as np, soundfile as sf, torch, librosa
M, D, W = sys.argv[1:4]; SH = int(sys.argv[4]) if len(sys.argv) > 4 else 0; NS = int(sys.argv[5]) if len(sys.argv) > 5 else 1
L = json.load(open(f'{D}/lines.json')); REF = f'{W}/ref.wav'; N = 5
from faster_whisper import WhisperModel
if M == 'turbo':
    from chatterbox.tts_turbo import ChatterboxTurboTTS as T; m = T.from_pretrained(device='cpu')
    gen = lambda t, k: m.generate(t, temperature=(.5, .6, .7, .8, .8)[k])
elif M == 'v3':
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS as T; m = T.from_pretrained(device='cpu', t3_model='v3')
    gen = lambda t, k: m.generate(t, language_id='en', exaggeration=.4, cfg_weight=.5, temperature=(.5, .6, .7, .7, .8)[k])
else:
    from chatterbox.tts import ChatterboxTTS as T; m = T.from_pretrained(device='cpu')
    gen = lambda t, k: m.generate(t, exaggeration=.4, cfg_weight=.5, temperature=(.5, .6, .7, .7, .8)[k])
m.prepare_conditionals(REF, exaggeration=.4)
w = WhisperModel('medium.en', device='cpu', compute_type='int8')
NUM = {'2': 'two', '4': 'four', '8': 'eight'}
norm = lambda s: re.sub('[^a-z]', '', re.sub(r'\b[248]\b', lambda x: NUM[x[0]], s.lower()))
emb = lambda a: m.ve.embeds_from_wavs([a], sample_rate=16000).mean(axis=0)
r = emb(librosa.load(REF, sr=16000)[0]); parts = []; rep = []
for i, t in enumerate(L):
    if i % NS != SH: continue
    best = None
    for k in range(N):
        torch.manual_seed(100 * i + k); a = gen(t, k).squeeze(0).numpy().astype('float32'); b = librosa.resample(a, orig_sr=m.sr, target_sr=16000)
        ws = [x for s in w.transcribe(b, word_timestamps=True, beam_size=5)[0] for x in s.words]; heard = ''.join(x.word for x in ws)
        acc = difflib.SequenceMatcher(None, norm(t), norm(heard), autojunk=False).ratio(); p = [x.probability for x in ws] or [0]
        e = emb(b); sim = float(e @ r / np.linalg.norm(e) / np.linalg.norm(r)); s = 3 * acc + float(np.mean(p)) + .5 * min(p) + sim
        rep.append(dict(line=i, take=k, acc=round(acc, 3), clear=round(float(np.mean(p)), 3), worst=round(min(p), 3), sim=round(sim, 3), sec=round(len(a) / m.sr, 1), heard=heard)); print(i, k, round(acc, 3), round(sim, 3), flush=True)
        if best is None or s > best[0]: best = (s, a, k)
    rep.append(dict(line=i, kept=best[2])); parts += [best[1], np.zeros(int(m.sr * .5), dtype='float32')]; sf.write(f'{W}/report/line{i:02d}.wav', best[1], m.sr)
sf.write(f'{W}/report/{M}.wav', np.concatenate(parts), m.sr); json.dump(rep, open(f'{W}/report/{M}.json', 'w'))
