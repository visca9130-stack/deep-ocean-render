"""voice.py <stage> <voice_dir> <work_dir>: voice comparison. Logs no text."""
import sys, json, numpy as np, soundfile as sf
S, D, W = sys.argv[1:4]; L = json.load(open(f'{D}/lines.json'))
def join(parts, sr, name):
    sf.write(f'{W}/report/{name}.wav', np.concatenate([x for a in parts for x in (np.asarray(a, dtype='float32'), np.zeros(int(sr * .5), dtype='float32'))]), sr); print(name, 'done')
if S == 'kokoro':
    from kokoro_onnx import Kokoro
    k = Kokoro(f'{W}/kokoro.onnx', f'{W}/voices.bin'); r = [k.create(t, voice='am_michael', speed=0.84, lang='en-us') for t in L]; join([a for a, _ in r], r[0][1], 'michael')
    from faster_whisper import WhisperModel
    m = WhisperModel('small.en', device='cpu', compute_type='int8')
    json.dump([[round(x.start, 2), round(x.end, 2), x.text] for x in m.transcribe(f'{W}/ref.wav')[0]], open(f'{W}/report/ref.json', 'w'))
else:
    import torch; from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device='cpu')
    for name, ex, cfg in [('clone_a', .5, .5), ('clone_b', .35, .3)]:
        torch.manual_seed(7); join([m.generate(t, audio_prompt_path=f'{W}/ref.wav', exaggeration=ex, cfg_weight=cfg).squeeze(0).numpy() for t in L], m.sr, name)
