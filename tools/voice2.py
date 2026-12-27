"""voice2.py <speak|convert> <voice_dir> <work_dir>: Kokoro speaks every line, then the tone is changed to the target voice. Logs scores only."""
import sys, json, re, difflib, numpy as np, soundfile as sf
S, D, W = sys.argv[1:4]; L = json.load(open(f'{D}/lines.json'))
if S == 'speak':
    from kokoro_onnx import Kokoro
    k = Kokoro(f'{W}/kokoro.onnx', f'{W}/voices.bin')
    for i, t in enumerate(L): a, sr = k.create(t, voice='am_michael', speed=.84, lang='en-us'); sf.write(f'{W}/k{i:02d}.wav', a, sr)
    print(len(L), 'lines spoken'); sys.exit()
import torch, librosa
from chatterbox.vc import ChatterboxVC
from chatterbox.models.voice_encoder import VoiceEncoder
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from faster_whisper import WhisperModel
v = ChatterboxVC.from_pretrained('cpu'); v.set_target_voice(f'{W}/ref.wav')
ve = VoiceEncoder(); ve.load_state_dict(load_file(hf_hub_download('ResembleAI/chatterbox', 've.safetensors'))); ve.eval()
w = WhisperModel('medium.en', device='cpu', compute_type='int8')
norm = lambda s: re.sub('[^a-z]', '', re.sub(r'\b80\b', 'eighty', s.lower()))
emb = lambda f: ve.embeds_from_wavs([librosa.load(f, sr=16000)[0]], sample_rate=16000).mean(axis=0)
r = emb(f'{W}/ref.wav'); sim = lambda f: round(float((e := emb(f)) @ r / np.linalg.norm(e) / np.linalg.norm(r)), 3); rep = []
for i, t in enumerate(L):
    src = f'{W}/k{i:02d}.wav'
    for p in (1, 2):  # the second pass moves the tone closer to the target
        torch.manual_seed(7); o = f'{W}/report/p{p}_line{i:02d}.wav'; sf.write(o, v.generate(src).squeeze(0).numpy(), v.sr); src = o
        ws = [x for s in w.transcribe(o, word_timestamps=True, beam_size=5)[0] for x in s.words]; heard = ''.join(x.word for x in ws); pr = [x.probability for x in ws] or [0]
        rep.append(dict(line=i, take=p, acc=round(difflib.SequenceMatcher(None, norm(t), norm(heard), autojunk=False).ratio(), 3), clear=round(float(np.mean(pr)), 3), worst=round(min(pr), 3), sim=sim(o), base=sim(f'{W}/k{i:02d}.wav'), heard=heard)); print(i, p, rep[-1]['acc'], rep[-1]['sim'], flush=True)
json.dump(rep, open(f'{W}/report/vc.json', 'w'))
