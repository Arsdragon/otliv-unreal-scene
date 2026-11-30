# Voice of the suit "Yantar" for scene 2: Piper (ru_RU-dmitri-medium, as in scene 1) reads the table of voice_lines.md,
# then every line is made to sound "inside the helmet" - close and dry, no radio - and saved as layers/line_NN.wav.
#   python -I s2_voice.py --phonemes          only the texts and phonemes.txt (to read the stresses by eye)
#   python -I s2_voice.py [--only=03,11]      synthesis + processing; prints the table of lengths and gaps
#   python -I s2_voice.py --reuse             processing only, from the synthesis already in work/voice
# Piper lies in Downloads/audio/piper (fetched for scene 1 by Audio/scene1/tools/piper_get.sh).
import sys, os, re, json, subprocess
import numpy as np
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import s2_dsp as D
from s2_dsp import SR, F32

PIPER = os.path.join(os.path.dirname(os.path.dirname(ROOT)), 'Downloads', 'audio', 'piper')
PY = os.path.join(PIPER, 'venv', 'Scripts', 'python.exe')
MODEL = os.path.join(PIPER, 'voices', 'ru_RU-dmitri-medium.onnx')
RAW = os.path.join(ROOT, 'work', 'voice'); OUT = os.path.join(ROOT, 'layers')
A = chr(0x301)                                   # the stress mark understood by Piper's phonemizer
STRESS = {'Луны': 'Луны' + A}                    # line 07: was read as the plural "lUny"; the other words were read right
PEAK = 0.34                                      # ceiling of a line at this loudness (crest about 10 dB)
LINE_RMS = 0.10                                  # every line has the same loudness (as in scene 1)
opt = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))
ONLY = set(opt['only'].split(',')) if 'only' in opt else None


def lines():
    out = []
    for l in open(os.path.join(ROOT, 'voice_lines.md'), encoding='utf-8'):
        m = re.match(r'^\|\s*(\d\d)\s*\|\s*(\d+):(\d\d)\s*\|\s*(.+?)\s*\|\s*$', l)
        if m: out.append((m.group(1), int(m.group(2)) * 60 + int(m.group(3)), m.group(4)))
    return out


def spoken(text):
    for w, s in STRESS.items(): text = re.sub(r'(?<![А-Яа-яЁё])' + w + r'(?![А-Яа-яЁё])', s, text)
    return text


def synth(no, text):
    txt = os.path.join(RAW, 'line_%s.txt' % no); wav = os.path.join(RAW, 'line_%s.wav' % no)
    open(txt, 'w', encoding='utf-8').write(spoken(text) + '\n')
    if 'phonemes' in opt: return txt, None
    if 'reuse' in opt and os.path.exists(wav): return txt, wav        # only the processing again
    cmd = [PY, '-I', '-m', 'piper', '-m', MODEL, '-f', wav, '--input-file', txt, '--length-scale', opt.get('length', '1.08'),
           '--noise-scale', '0.5', '--noise-w-scale', '0.333', '--sentence-silence', '0.35']
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0: print(p.stderr.decode('utf-8', 'ignore')[-1500:]); sys.exit(1)
    return txt, wav


def runs(x):
    """(start, end) samples where the voice speaks; pauses shorter than 0.25 s stay inside a run"""
    k = int(0.02 * SR); e = np.sqrt(np.convolve(x.astype(np.float64) ** 2, np.ones(k) / k, mode='same'))
    on = e > max(e.max() * 0.045, 1e-4)
    idx = np.flatnonzero(np.diff(np.concatenate([[0], on.view(np.int8), [0]])))
    out = []
    for a, b in zip(idx[0::2], idx[1::2]):
        if out and a - out[-1][1] < int(0.25 * SR): out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return [(a, b) for a, b in out if b - a > int(0.08 * SR)]


def squeeze(x, keep=0.55):
    """pauses between sentences are cut to `keep` seconds (the synthetic voice waits long on every full stop)"""
    r = runs(x)
    if not r: return x
    out = []; fade = int(0.01 * SR)
    for i, (a, b) in enumerate(r):
        seg = x[max(0, a - int(0.02 * SR)):min(len(x), b + int(0.05 * SR))].copy()
        seg[:fade] *= np.linspace(0, 1, fade, dtype=F32); seg[-fade:] *= np.linspace(1, 0, fade, dtype=F32)
        out.append(seg)
        if i < len(r) - 1: out.append(np.zeros(int(min((r[i + 1][0] - b) / SR, keep) * SR), dtype=F32))
    return np.concatenate(out)


def helmet(x):
    """inside the helmet: a small speaker next to the ear. Wider and drier than the radio of scene 1: band 160-6500 Hz,
    a little presence, light compression, and two very short reflections from the glass (3 and 5 ms) instead of a room"""
    x = x / max(np.sqrt(np.mean(x.astype(np.float64) ** 2)), 1e-6) * 0.08
    x = signal.sosfilt(D.bp(160.0, 6500.0, 2), x)
    x = x + 0.35 * signal.sosfilt(D.reson(2400.0, 1.2), x)
    k = int(0.012 * SR); env = np.sqrt(np.convolve(x ** 2, np.ones(k) / k, mode='same')) + 1e-5
    x = x * np.minimum(1.0, (0.10 / env) ** 0.5)                       # 2:1 above the threshold
    x = np.tanh(x * 5.0) / 5.0
    y = np.zeros(len(x) + int(0.05 * SR))
    y[:len(x)] += x
    for ms, g in ((3.1, 0.22), (5.3, -0.14)):
        s = int(ms * 0.001 * SR); y[s:s + len(x)] += g * signal.sosfilt(D.lp(3500.0, 1), x)
    for _ in range(3):                                                 # the rare tall peaks are rounded off: the line may be loud without clipping
        y *= LINE_RMS / max(np.sqrt(np.mean(y[:len(x)] ** 2)), 1e-9)
        y = PEAK * np.tanh(y / PEAK)
    y *= LINE_RMS / max(np.sqrt(np.mean(y[:len(x)] ** 2)), 1e-9)
    f = int(0.004 * SR); y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    return y.astype(F32)


def main():
    os.makedirs(RAW, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    L = lines(); texts = []; rows = []
    for i, (no, t0, text) in enumerate(L):
        if ONLY and no not in ONLY: continue
        txt, wav = synth(no, text); texts.append((no, txt))
        if wav is None: continue
        x, sr = D.read_wav(wav); x = signal.resample_poly(x[:, 0].astype(np.float64), SR, sr).astype(F32)
        r = runs(x); x = x[max(0, r[0][0] - int(0.03 * SR)):min(len(x), r[-1][1] + int(0.08 * SR))]
        d0 = len(x) / SR
        y = helmet(squeeze(x))
        D.write_wav(os.path.join(OUT, 'line_%s.wav' % no), np.stack([y, y], axis=1) * 0.7071)     # stereo, the same on both sides (as the lines of scene 1)
        room = (L[i + 1][1] - t0) if i + 1 < len(L) else 99.0
        rows.append((no, t0, d0, len(y) / SR, room, float(np.abs(y).max())))
    code = ("import sys, io\nsys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')\nfrom piper import PiperVoice\n"
            "v = PiperVoice.load(sys.argv[1])\n"
            "for a in sys.argv[2:]:\n    k, f = a.split('=', 1)\n    print(k, ' | '.join(''.join(s) for s in v.phonemize(open(f, encoding='utf-8').read().strip())))\n")
    p = subprocess.run([PY, '-I', '-c', code, MODEL] + ['%s=%s' % (k, f) for k, f in texts], capture_output=True)
    if p.returncode == 0 and not ONLY: open(os.path.join(ROOT, 'phonemes.txt'), 'wb').write(p.stdout)
    elif p.returncode != 0: print(p.stderr.decode('utf-8', 'ignore')[-800:])
    if rows:
        print(' no  start  raw s  final s  until next  peak')
        for no, t0, d0, d1, room, pk in rows:
            print(' %s  %5d  %5.2f  %7.2f  %10.1f  %.2f%s' % (no, t0, d0, d1, room, pk, '' if d1 + 0.6 < room else '   !!! DOES NOT FIT'))
        f = os.path.join(RAW, 'lengths.json'); known = json.load(open(f)) if os.path.exists(f) else {}
        known.update({no: round(d1, 2) for no, t0, d0, d1, room, pk in rows}); json.dump(known, open(f, 'w'))


if __name__ == '__main__':
    main()
