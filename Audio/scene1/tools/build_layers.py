# Sound of scene 1 "Otliv" in layers, for the walking part of the game (v1.3, user's edit 2026-11-28).
# In the game the walk no longer runs by seconds: the "story clock" S waits for the player or hurries after him, so one
# fixed mix cannot be played there. This script takes the same generators the mix was made of (build_ambience, build_fx,
# build_music) and the voice stem, and writes everything the game needs to play the walk (S = 113.0 ... 390.5) live:
#   - loops with a level that depends on S: wind, running water, the far wave, rain; the chords of the music (they hold
#     as long as needed: every partial makes a whole number of periods in the loop, so the seam is exact);
#   - one-shots the game triggers itself: steps (by the player's own steps), breaths, glass notes and the pulse of the
#     music, the drone's signals, the beacon of the wreck, thunder, the scene at the niche (one piece, the clock runs by
#     time there), the lines of the board and the two "hurry" phrases cut from them;
#   - the fixed mix before the walk (pre.wav) and after it (post.wav);
#   - layers.json: the table "what sounds when" (levels by S, events, rules).
# Levels: every file is normalised; the numbers in layers.json already contain the balance of the stems and the master
# gain of mix_v3, so "file x number" is the level it had in the mix (before the limiter).
#   python -I build_layers.py            -> Audio\scene1\layers\*.wav, layers.json
import sys, os, json, math, wave
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from scipy import signal
import dsp
from dsp import SR, F32, curve, vnoise, tt, bp, lp, hp, reson, Filt, Noise, Phase, pan2, Reverb
import build_ambience as BA
import build_fx as BF
import build_music as BM

ROOT = dsp.ROOT
OUT = os.path.join(ROOT, 'layers')
MIX = json.load(open(os.path.join(ROOT, 'mix_v3.json'), encoding='utf-8'))
MASTER = 10.0 ** (MIX['master_gain_db'] / 20.0)
TRIM = 10.0 ** (MIX['stems_trim_db'] / 20.0)
G = MIX['gains']
WALK0, WALK1, HOLD = 113.0, 390.5, 389.5          # the walk in story seconds; after HOLD the outdoor levels are held
GRID = np.arange(WALK0, 391.0 + 1e-6, 1.0)
GH = np.minimum(GRID, HOLD)
PRE_END, POST_START = 116.0, 388.5
LINES_WALK = {5: 120.0, 6: 180.0, 7: 230.0, 8: 260.0, 9: 290.0, 10: 315.0, 11: 330.0}
CH = 6 * SR
FILES = {}                                          # name -> info (for the report)


def wav(name, x, peak=0.7):
    """writes a normalised 24-bit WAV; returns k: true signal = file * k"""
    x = np.asarray(x, dtype=np.float64)
    pk = float(np.abs(x).max()); k = pk / peak if pk > 0 else 1.0
    y = x / k
    w = wave.open(os.path.join(OUT, name + '.wav'), 'wb'); w.setnchannels(1 if y.ndim == 1 else y.shape[1]); w.setsampwidth(3); w.setframerate(SR)
    v = np.clip(np.round(y * 8388607.0), -8388608, 8388607).astype('<i4')
    w.writeframes(v.reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, :3].tobytes()); w.close()
    FILES[name] = {'seconds': round(len(y) / SR, 2), 'channels': 1 if y.ndim == 1 else 2, 'rms_db': round(20 * math.log10(max(float(np.sqrt((y ** 2).mean())), 1e-9)), 1)}
    return k


def render(obj, seconds, t_from=200.0):
    n = int(seconds * SR); buf = np.zeros((n, 2), dtype=F32); i0 = int(t_from * SR)
    for a in range(0, n, CH):
        m = min(CH, n - a); obj.render(buf[a:a + m], i0 + a, m)
    return buf


def loop(y, T, X):
    """y of T+X seconds -> a seamless loop of T seconds (the tail is folded into the head with an equal-power fade)"""
    n = int(T * SR); m = int(X * SR); out = y[:n].copy()
    u = np.linspace(0.0, math.pi / 2, m)[:, None] if y.ndim == 2 else np.linspace(0.0, math.pi / 2, m)
    out[:m] = y[:m] * np.sin(u) + y[n:n + m] * np.cos(u)
    return out


def unit(obj):
    obj.gain = lambda t: np.ones(len(t), dtype=F32); obj.t0, obj.t1 = -1e9, 1e9


def r4(a): return [round(float(v), 5) for v in a]


def main():
    os.makedirs(OUT, exist_ok=True)
    J = {'made_from': 'mix_v3', 'walk': [WALK0, WALK1], 'hold': HOLD, 'grid_from': WALK0, 'grid_step': 1.0, 'duck': MIX['duck'],
         'note': 'gain = number to multiply the file by; levels follow the story clock S (seconds), held after "hold"',
         'loops': [], 'events': [], 'voice': []}

    # ------------------------------------------------------------ the fixed mix before and after the walk
    w = wave.open(os.path.join(ROOT, 'mix_v3.wav'), 'rb'); par = w.getparams()
    for name, a, b in (('pre', 0.0, PRE_END), ('post', POST_START, par.nframes / par.framerate)):
        w.setpos(int(a * par.framerate)); raw = w.readframes(int((b - a) * par.framerate))
        o = wave.open(os.path.join(OUT, name + '.wav'), 'wb'); o.setnchannels(par.nchannels); o.setsampwidth(par.sampwidth); o.setframerate(par.framerate)
        o.writeframes(raw); o.close()
        FILES[name] = {'seconds': round(b - a, 2), 'channels': par.nchannels}
    w.close()
    J['segments'] = {'pre': {'file': 'pre', 'story_from': 0.0, 'fade_out': [WALK0, WALK0 + 1.5]},
                     'post': {'file': 'post', 'story_from': POST_START, 'fade_in_s': 1.5}}

    # ------------------------------------------------------------ ambience: beds that sound during the walk
    names = {0: 'air', 11: 'wind_low', 12: 'wind_high', 13: 'wind_whistle', 14: 'water_flow', 15: 'wave_sub', 16: 'wave_low', 17: 'wave_roar', 19: 'rain_hiss'}
    for i, b in enumerate(BA.L):
        if not isinstance(b, BA.Bed): continue
        g = b.gain(GH).astype(np.float64)
        if g.max() < 1e-5: continue
        unit(b); y = loop(render(b, 27.0), 24.0, 3.0)
        nm = 'amb_' + names.get(i, 'bed%d' % i); k = wav(nm, y)
        J['loops'].append({'name': nm, 'group': 'ambience', 'gain': r4(g * G['ambience'] * MASTER * k)})

    # ------------------------------------------------------------ effects that are continuous: babble of running water, drops on the helmet
    for nm, t, r0 in (('fx_water_babble', BF.Ticks(605, [520, 700, 930, 1200, 1500, 1850, 2300, 2800, 3300, 3800], 14, [(280, 0), (300, 40), (331, 110), (389.6, 160), (397.1, 160)],
                                                    [(280, 0), (300, .006), (331, .012), (370, .018), (389.6, .020), (390.0, .008), (396.95, .008), (397.1, 0)]), 110.0),
                      ('fx_rain_drops', BF.Ticks(606, [1800, 2400, 3100, 4000, 5200], 9, [(336, 0), (345, 6), (370, 30), (389.6, 55), (389.8, 0)], [(336, 0), (345, .012), (389.6, .020), (389.9, 0)]), 30.0)):
        g = t.gain(GH).astype(np.float64) * np.sqrt(np.maximum(t.rate(GH).astype(np.float64), 0.0) / r0)
        t.rate = lambda tm, r0=r0: np.full(len(tm), r0, dtype=F32); unit(t)
        y = loop(render(t, 27.0), 24.0, 3.0); k = wav(nm, y)
        J['loops'].append({'name': nm, 'group': 'fx', 'gain': r4(g * G['fx'] * MASTER * k)})

    # ------------------------------------------------------------ music: chords that hold (exact loops), with the hall
    T = 48.0; n = int(T * SR); tm = np.arange(n, dtype=np.float64) / SR
    for idx, nm in ((3, 'mus_major'), (5, 'mus_low'), (6, 'mus_minor'), (8, 'mus_cluster'), (9, 'mus_rub')):
        p = BM.L[idx]; g = p.gain(GH).astype(np.float64); rng = np.random.default_rng(900 + idx)
        dry = np.zeros((n, 2))
        for kk, (f, a, pn) in enumerate(p.v):
            fq = round(f * T) / T                                   # a whole number of periods in the loop
            m0 = max(1, int(round(p.rate * T)))
            wv = sum(c * np.sin(2 * math.pi * (m / T) * tm + rng.random() * 6.283) for m, c in ((m0, 0.6), (2 * m0 + 1, 0.3), (3 * m0 + 2, 0.15)))
            wv = np.clip(0.5 + 0.45 * wv, 0.0, 1.0)                # slow breathing 0..1, periodic
            ph = 2.0 * math.pi * fq * tm + kk * 1.7
            s = (np.sin(ph) + p.bright * np.sin(2 * ph + 0.5) + 0.4 * p.bright * np.sin(3 * ph + 1.1)) * (a * ((1.0 - p.breath) + p.breath * 2.0 * wv))
            dry[:, 0] += s * math.cos((pn + 1) * math.pi / 4); dry[:, 1] += s * math.sin((pn + 1) * math.pi / 4)
        hall = Reverb(3.2, seed=21, lo=120.0, hi=5000.0, pre=0.03)
        two = np.concatenate([dry, dry]).astype(F32); wet = np.concatenate([hall(two[a:a + CH]) for a in range(0, 2 * n, CH)])
        y = dry + 0.55 * wet[n:]                                    # the second pass: the tail of the hall wraps around
        k = wav(nm, y)
        J['loops'].append({'name': nm, 'group': 'music', 'gain': r4(g * G['music'] * MASTER * k)})

    def with_hall(x, tail=4.0):
        x = np.concatenate([np.asarray(x, dtype=F32), np.zeros((int(tail * SR), 2), dtype=F32)])
        hall = Reverb(3.2, seed=21, lo=120.0, hi=5000.0, pre=0.03)
        y = x + 0.55 * hall(x)
        e = np.linspace(1.0, 0.0, int(0.5 * SR))[:, None]; y[-len(e):] *= e
        return y

    # glass notes: the game plays them at random (rules below), like the score did
    notes = {'A4': BM.A4, 'B4': BM.B4, 'D5': BM.D5, 'E5': BM.E5, 'Fs5': BM.Fs5, 'A5': BM.A5, 'B5': BM.B5, 'D6': BM.D6, 'D4': BM.D4}
    kb = {}
    for i, (nm, f) in enumerate(notes.items()):
        kb[nm] = wav('bell_' + nm, with_hall(BM.bell(np.random.default_rng(50 + i), f=f, dur=7.5)))
    m = G['music'] * MASTER
    J['bells'] = {'until': 300.0, 'bright_until': 222.0,
                  'bright': {'files': ['bell_' + x for x in ('A4', 'B4', 'D5', 'E5', 'Fs5', 'A5', 'B5', 'D6')], 'every_s': [5.0, 12.0], 'gain': [round(0.016 * m, 5), round(0.028 * m, 5)],
                             'second': {'chance': 0.35, 'after_s': [0.4, 1.2], 'gain': round(0.012 * m, 5), 'from_index': 2}},
                  'low': {'files': ['bell_' + x for x in ('D4', 'A4', 'D5', 'E5', 'A5')], 'every_s': [9.0, 16.0], 'gain': [round(0.012 * m, 5), round(0.020 * m, 5)]},
                  'file_k': {('bell_' + a): round(b, 5) for a, b in kb.items()}}

    # the pulse of the flight back: one beat is one note; the game counts the beats with the tempo of the moment
    pulse = BM.L[7]; kp = {}
    for nm, f in (('pulse_D2', pulse.f), ('pulse_D1', pulse.f * 0.5)):
        sec = np.arange(int(1.3 * SR)) / SR; x = np.zeros(len(sec))
        for h in range(1, 7): x += (h ** -1.3) * np.sin(2 * math.pi * f * h * sec) * np.exp(-sec * (3.0 + 2.2 * h))
        x *= np.minimum(1.0, sec / 0.006)
        kp[nm] = wav(nm, with_hall(np.stack([x, x], axis=1), tail=3.5))
    J['pulse'] = {'bpm': r4(pulse.bpm(GH)), 'gain': r4(pulse.gain(GH).astype(np.float64) * m), 'file_k': {a: round(b, 5) for a, b in kp.items()},
                  'pattern': 'beat k: level x1 if k%4==0 else x0.62; silent if k%8==7; pulse_D1 if k%16==15 else pulse_D2'}

    # ------------------------------------------------------------ the drone: a loop on the drone itself (the game gives distance and side)
    tn = np.arange(int(13.0 * SR), dtype=np.float64) / SR; x = np.zeros(len(tn))
    for kk, f0 in enumerate((188.0, 197.0, 206.5, 215.0)):
        f = f0 * (1.0 + 0.012 * (vnoise(tn + 300.0, 1.7, 100 + kk) - 0.5)); ph = np.cumsum(f) * (2.0 * math.pi / SR)
        for h in range(1, 8): x += np.sin(h * ph + kk + h) * (h ** -1.0) * math.exp(-0.035 * h * 4.0)
    mono = x * 0.25 + 0.35 * Filt(bp(900, 6000, 1), ch=0)(Noise(301, 'white', ch=0)(len(tn)))
    k = wav('drone_loop', loop(mono, 12.0, 1.0))
    J['drone'] = {'file': 'drone_loop', 'gain': round(0.05 * G['fx'] * MASTER * k, 5), 'ref_m': 1.6, 'rule': 'gain x min(1, ref / max(d, 0.8)); placed on the drone; stops at S 397'}

    # ------------------------------------------------------------ one-shots
    fx = G['fx'] * MASTER
    def shot(name, a): return wav(name, np.asarray(a, dtype=F32))
    steps = {}
    for depth in (45, 25, 10):
        for run in (False, True):
            for v in range(4):
                nm = 'step_w%d_%s_%d' % (depth, 'run' if run else 'walk', v)
                steps[nm] = round(shot(nm, BF.step_water(np.random.default_rng(700 + depth * 10 + v + (5 if run else 0)), depth=float(depth), run=run)), 5)
    for v in range(4):
        nm = 'step_metal_%d' % v; steps[nm] = round(shot(nm, BF.step_metal(np.random.default_rng(760 + v))), 5)
    J['steps'] = {'file_k': steps, 'gain_walk': round(0.042 * fx, 5), 'gain_run': round(0.062 * fx, 5), 'gain_metal': round(0.045 * fx, 5), 'spread': [0.75, 1.25],
                  'depth_cm_by_S': [[113, 45], [280, 45], [310, 25], [370, 10], [391, 9]], 'rule': 'the nearest depth of 45/25/10; "run" above 3 m/s; metal on the ramp and in the airlock'}
    br = {}
    for cls, rate, heavy in (('calm', 17.0, 0.0), ('mid', 30.0, 0.4), ('heavy', 50.0, 1.0)):
        for v in range(3):
            nm = 'breath_%s_%d' % (cls, v); br[nm] = round(shot(nm, BF.breath(np.random.default_rng(800 + v + int(rate)), period=60.0 / rate * 0.92, heavy=heavy)), 5)
    J['breath'] = {'file_k': br, 'per_min': r4(BF.RATE(GH)), 'gain': r4(BF.BLVL(GH).astype(np.float64) / 0.3 * fx),
                   'rule': 'one breath every 60/per_min seconds (+-6%); calm up to 20 per minute, mid up to 36, heavy above'}
    k1 = shot('drone_chirp', np.concatenate([BF.pip(np.random.default_rng(1), f=1760.0, d=0.09, h2=0.2), np.zeros(int(0.09 * SR), dtype=F32),
                                               BF.pip(np.random.default_rng(2), f=2349.0, d=0.09, h2=0.2)]))
    k2 = shot('drone_pip', BF.pip(np.random.default_rng(3), f=2093.0, d=0.09, h2=0.2))
    k3 = shot('drone_alarm', BF.beeps(np.random.default_rng(4), f=1900.0, count=2))
    k4 = shot('beacon_pip', BF.pip(np.random.default_rng(5), f=2960.0, d=0.11, h2=0.15))
    k5 = shot('thunder_far', BF.thunder(np.random.default_rng(6), dur=6.0))
    J['events'] += [{'S': 131.5, 'file': 'drone_chirp', 'gain': round(0.020 * fx * k1, 5), 'at': 'drone', 'ref_m': 3.0, 'pow': 1.0, 'what': 'the drone sets off'},
                    {'S': 166.0, 'file': 'drone_pip', 'gain': round(0.020 * fx * k2, 5), 'at': 'drone', 'ref_m': 3.0, 'pow': 1.0, 'what': 'the drone circles the pilot'},
                    {'S': 376.0, 'file': 'thunder_far', 'gain': round(0.10 * fx * k5, 5), 'at': '2d', 'pan': 0.3, 'what': 'a far roll of thunder'}]
    J['alarm'] = {'file': 'drone_alarm', 'gain': round(0.030 * fx * k3, 5), 'at': 'drone', 'ref_m': 4.0, 'pow': 0.8, 'from_S': 331.5, 'every_s': 1.9, 'what': 'the drone hurries: two beeps'}
    J['beacon'] = {'file': 'beacon_pip', 'gain': round(0.030 * fx * k4, 5), 'at': [BF.BEACON[0], BF.BEACON[1], 1.0], 'ref_m': 8.0, 'pow': 1.2, 'from_S': 150.0,
                   'every_story_s': 1.6, 'what': 'the beacon of the wreck beeps with its blink (the blink follows the story clock)'}

    # the scene at the niche, one piece "at the source" (S 240 ... 297): the arm, the cutter and its sparks, the cover pops
    # and falls into the water, the storage comes out, the drone takes it. The clock runs by time there.
    old_where = BF.where; BF.where = lambda t, x, y: (3.3, 0.0)
    E = dsp.Events()
    E.add(240.0, BF.servo, gain=0.008, dur=6.0, f0=320.0); E.add(272.0, BF.clunk, gain=0.06); E.add(273.42, BF.splash, gain=0.11, size=1.1, bright=0.9)
    E.add(273.1, BF.pip, gain=0.010, f=880.0, d=0.12); E.add(273.28, BF.pip, gain=0.010, f=1320.0, d=0.16)
    E.add(278.0, BF.servo, gain=0.006, dur=14.0, f0=95.0); E.add(294.6, BF.click, gain=0.030); E.add(295.2, BF.click, gain=0.022)
    parts = [E, BF.Cutter(), BF.Ticks(604, [3200, 4300, 5600, 7000], 8, [(250, 0), (250.3, 25), (272, 25), (272.1, 0)], [(250, 0), (250.3, .006), (272, .006), (272.1, 0)])]
    n = int(57.0 * SR); buf = np.zeros((n, 2), dtype=F32); i0 = int(240.0 * SR)
    for a in range(0, n, CH):
        mm = min(CH, n - a)
        for p in parts: p.render(buf[a:a + mm], i0 + a, mm)
    BF.where = old_where
    k = wav('niche_scene', (buf[:, 0] + buf[:, 1]) * 0.7071)
    J['events'].append({'S': 240.0, 'file': 'niche_scene', 'gain': round(fx * k, 5), 'at': [BF.PANEL[0], BF.PANEL[1], 0.84], 'ref_m': 3.3, 'pow': 1.0, 'seconds': 57.0,
                        'what': 'the niche: arm, cutter, the cover falls, the storage is taken (one piece, locked to the clock)'})

    # ------------------------------------------------------------ the voice: lines of the walk and the two "hurry" phrases
    w = wave.open(os.path.join(ROOT, 'stem_voice_v3.wav'), 'rb'); vp = w.getparams()
    def piece(a, b):
        w.setpos(int(a * vp.framerate)); raw = w.readframes(int((b - a) * vp.framerate))
        q = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        x = (q[:, 0].astype(np.int32) | (q[:, 1].astype(np.int32) << 8) | (q[:, 2].astype(np.int8).astype(np.int32) << 16)).astype(np.float64) / 8388608.0
        return x.reshape(-1, vp.nchannels) / TRIM                   # back to the level of the mix
    def active(x, thr_db=-42.0, hop=0.01):
        """per 10 ms: is there speech (level relative to the peak of the line)"""
        h = int(hop * SR); m = len(x) // h; e = np.sqrt((x[:m * h, 0].reshape(m, h) ** 2).mean(axis=1)); return e > e.max() * 10 ** (thr_db / 20.0), h
    texts = dict((int(round(t)), s) for t, s in BF.TL['lines'])
    hurry = {}
    for no, t0 in LINES_WALK.items():
        nxt = min([t for t, _ in BF.TL['lines'] if t > t0 + 0.5] + [t0 + 24.0])        # a line ends before the next one begins
        x = piece(t0 - 0.2, min(t0 + 24.0, nxt - 0.25)); a, h = active(x)
        idx = np.flatnonzero(a); end = (idx[-1] + 1) * h + int(0.35 * SR); start = max(0, idx[0] * h - int(0.05 * SR))
        y = x[start:end].copy(); f = int(0.01 * SR); y[:f] *= np.linspace(0, 1, f)[:, None]; y[-f:] *= np.linspace(1, 0, f)[:, None]
        nm = 'line_%02d' % no; k = wav(nm, y)
        J['voice'].append({'S': t0, 'file': nm, 'gain': round(k, 5), 'seconds': round(len(y) / SR, 2), 'text': texts.get(int(round(t0)), '')})
        if no in (5, 11):
            # the last sentence: after the last pause of at least 0.22 s inside the line. Between the sentences the radio
            # keeps hissing (about -35..-45 dB under the speech), so a pause is "below -30 dB", not "silence"
            sp, _ = active(x, thr_db=-30.0)
            gaps = []; run = 0
            for i in range(idx[0], idx[-1] + 1):
                if not sp[i]: run += 1
                else:
                    if run >= 22: gaps.append((i - run, i))
                    run = 0
            g0, g1 = gaps[-1]
            s0 = max(0, g1 * h - int(0.06 * SR)); z = x[s0:end].copy(); z[:f] *= np.linspace(0, 1, f)[:, None]; z[-f:] *= np.linspace(1, 0, f)[:, None]
            nm2 = 'hurry_out' if no == 5 else 'hurry_back'; k2 = wav(nm2, z)
            hurry[nm2] = {'file': nm2, 'gain': round(k2, 5), 'seconds': round(len(z) / SR, 2), 'pauses_in_line': len(gaps),
                          'text': 'Светляк тебя проводит.' if no == 5 else 'Возвращайся.'}
    w.close()
    J['hurry'] = hurry
    J['rules'] = {'voice': 'a line starts when S passes its time; lines never overlap: the next waits for the end of the previous one plus 0.4 s',
                  'duck': 'while a line sounds, everything else is x%.2f (in ~0.1 s, back in ~0.5 s)' % MIX['duck'],
                  'hurry': 'not sooner than 16 s (way back) or 18 s (way out) after the end of any line, a story line included; never over a line',
                  'handover': 'at S 113 pre fades out over 1.5 s and the layers fade in; when the story takes the camera back the layers fade out and post fades in over 1.5 s'}
    J['files'] = FILES
    json.dump(J, open(os.path.join(OUT, 'layers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%d files, %.1f MB' % (len(FILES), sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) / 1e6))
    for l in J['loops']: print('  loop %-18s max gain %.4f at S %.0f' % (l['name'], max(l['gain']), GRID[int(np.argmax(l['gain']))]))
    for v in J['voice']: print('  line %s  S %.0f  %.2f s' % (v['file'], v['S'], v['seconds']))
    print('  hurry', hurry)


if __name__ == '__main__':
    main()
