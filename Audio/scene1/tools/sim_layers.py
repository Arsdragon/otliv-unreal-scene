# Offline "player" of the sound layers of the walk (layers.json): renders what the game will play for a given run of the
# story clock, by the same rules the game follows. Two uses:
#   - a check by numbers: with the clock running exactly like the film (S = t) the result must be close to mix_v3
#     in level, band by band (the walk of the old mix is the reference);
#   - previews for listening: the same walk at another pace (a brisk player, a player who stops and lags).
#   python -I sim_layers.py check                    -> the table of differences, layers\check_same_pace.wav
#   python -I sim_layers.py preview <otliv_log.txt> <name>   -> layers\preview_<name>.wav (clock taken from a game log)
#   python -I sim_layers.py preview stops stops      -> a made-up run: stops on the way out, lags on the way back
import sys, os, json, math, wave, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from scipy import signal
import dsp
from dsp import SR, F32, bp, pan2

ROOT = dsp.ROOT; LAY = os.path.join(ROOT, 'layers')
J = json.load(open(os.path.join(LAY, 'layers.json'), encoding='utf-8'))
TL = json.load(open(os.path.join(HERE, 'timeline.json'), encoding='utf-8'))
TRK = np.array([r[:4] for r in TL['track']], dtype=np.float64)                 # t, listener x, y, yaw
DRN = np.array([r for r in TL['track'] if len(r) > 4], dtype=np.float64)       # + distance, bearing, height of the drone
W0, W1 = J['walk']; HOLD = J['hold']
GRID = J['grid_from'] + J['grid_step'] * np.arange(len(J['loops'][0]['gain']))
_cache = {}


def rd(name):
    if name not in _cache:
        x, r = dsp.read_wav(os.path.join(LAY, name + '.wav')); assert r == SR; _cache[name] = x
    return _cache[name]


def st(x): return x if x.shape[1] == 2 else np.repeat(x, 2, axis=1) * 0.7071


def where(S, x, y):
    px = np.interp(S, TRK[:, 0], TRK[:, 1]); py = np.interp(S, TRK[:, 0], TRK[:, 2]); yaw = np.interp(S, TRK[:, 0], TRK[:, 3])
    d = np.hypot(x - px, y - py); b = np.radians(np.degrees(np.arctan2(y - py, x - px)) - yaw)
    return d, 0.85 * np.sin(b)


def near(d, ref, p): return np.minimum(1.0, (ref / np.maximum(d, 0.3)) ** p)


def add(out, i, x, g=1.0):
    if i >= len(out) or i < 0: return
    n = min(len(x), len(out) - i); out[i:i + n] += x[:n] * g


def render(t_pts, s_pts, seed=7, with_story=True):
    """t_pts, s_pts: the story clock S at real times t (seconds, from the start of the preview)"""
    dur = t_pts[-1]; n = int(dur * SR); rng = np.random.default_rng(seed)
    tc = np.arange(0, dur, 0.01); Sc = np.interp(tc, t_pts, s_pts)                # control rate 100 Hz
    ts = np.arange(n) / SR; S = np.interp(ts, t_pts, s_pts)
    Sh = np.minimum(S, HOLD)
    def cross(v):                                                                   # the real time when the clock passes v (or None)
        k = np.flatnonzero((Sc[:-1] < v) & (Sc[1:] >= v)); return float(tc[k[0] + 1]) if len(k) else None
    t_in = cross(W0) if Sc[0] < W0 else 0.0; t_out = cross(W1)
    walk = np.zeros(n)                                                              # 0..1: the layers sound
    if t_in is not None:
        walk = np.clip((ts - t_in) / 1.5, 0, 1)
        if t_out is not None: walk *= np.clip(1.0 - (ts - t_out) / 1.5, 0, 1)
    voice = np.zeros((n, 2), dtype=F32); bed = np.zeros((n, 2), dtype=F32); log = []

    # the lines: when the clock passes their time; never one over another
    free = 0.0; talk = np.zeros(n); busy = []
    for v in sorted(J['voice'], key=lambda q: q['S']):
        t0 = cross(v['S'])
        if t0 is None: continue
        t0 = max(t0, free); x = st(rd(v['file'])) * v['gain']; i = int(t0 * SR)
        add(voice, i, x); talk[i:i + len(x)] = 1.0; free = t0 + len(x) / SR + 0.4; busy.append((t0, free))
        log.append('%7.1f  S %.1f  %s' % (t0, v['S'], v['file']))
    # hurry phrases, as the game gives them: on the way out when the clock has been standing 12 s, back when it lags 6 s
    rate = np.gradient(Sc, tc); lag = 0.0; since = 100.0; hurried = []
    for k in range(len(tc)):
        Sk = Sc[k]; since += 0.01
        if any(a0 <= tc[k] < a1 for a0, a1 in busy): since = 0.0          # the pause is counted from the end of ANY line
        back = Sk >= 331.0
        slow = (rate[k] < 0.5 and W0 < Sk < 228.5) or (rate[k] < 0.7 and back and Sk < W1)
        lag = min(lag + 0.01, 40.0) if slow else max(0.0, lag - 0.02)
        if slow and lag > (6.0 if back else 12.0) and since > (16.0 if back else 18.0):
            h = J['hurry']['hurry_back' if back else 'hurry_out']; x = st(rd(h['file'])) * h['gain']; i = int(tc[k] * SR)
            e = tc[k] + len(x) / SR + 0.4
            if any(a0 < e and tc[k] < a1 for a0, a1 in busy): continue                 # never over a line of the story
            add(voice, i, x); talk[i:i + len(x)] = 1.0; busy.append((tc[k], e)); since = 0.0
            log.append('%7.1f  S %.1f  %s' % (tc[k], Sk, h['file']))
    # the bed gives way under a line
    d = signal.lfilter([1 - math.exp(-1 / (0.03 * SR))], [1, -math.exp(-1 / (0.03 * SR))], talk)
    d = np.maximum(d, signal.lfilter([1 - math.exp(-1 / (0.25 * SR))], [1, -math.exp(-1 / (0.25 * SR))], talk))
    duck = (1.0 - (1.0 - J['duck']) * np.clip(d, 0, 1))[:, None].astype(F32)

    # loops by the clock
    for l in J['loops']:
        x = rd(l['name']); g = np.interp(Sh, GRID, l['gain']) * walk
        if g.max() <= 0: continue
        idx = np.arange(n) % len(x); bed += x[idx] * g[:, None].astype(F32)
    # the drone on its track
    dd = np.interp(S, DRN[:, 0], DRN[:, 4]); db = np.radians(np.interp(S, DRN[:, 0], DRN[:, 5]))
    x = rd(J['drone']['file'])[:, 0]; g = J['drone']['gain'] * np.minimum(1.0, J['drone']['ref_m'] / np.maximum(dd, 0.8)) * walk * (S < 397.0)
    bed += pan2((x[np.arange(n) % len(x)] * g).astype(F32), 0.85 * np.sin(db))
    # events by the clock
    for e in J['events']:
        t0 = cross(e['S'])
        if t0 is None: continue
        x = rd(e['file']); i = int(t0 * SR); m = min(len(x), n - i)
        if e['at'] == '2d': add(bed, i, pan2(x[:m, 0], e.get('pan', 0.0)), e['gain'])
        else:
            if e['at'] == 'drone': dist = np.interp(S[i:i + m], DRN[:, 0], DRN[:, 4]); pan = 0.85 * np.sin(np.radians(np.interp(S[i:i + m], DRN[:, 0], DRN[:, 5])))
            else: dist, pan = where(S[i:i + m], e['at'][0], e['at'][1])
            add(bed, i, pan2((x[:m, 0] * e['gain'] * near(dist, e['ref_m'], e['pow'])).astype(F32), pan))
        log.append('%7.1f  S %.1f  %s' % (t0, e['S'], e['file']))
    # the beacon: with every blink of the story clock
    b = J['beacon']; x = rd(b['file'])[:, 0]; kprev = None
    for k in range(len(tc)):
        q = int(Sc[k] // b['every_story_s'])
        if kprev is not None and q != kprev and b['from_S'] <= Sc[k] <= HOLD:
            dist, pan = where(Sc[k], b['at'][0], b['at'][1]); g = b['gain'] * float(near(dist, b['ref_m'], b['pow']))
            if g > 0.0006 * 1.98 * 0.3: add(bed, int(tc[k] * SR), pan2(x * g, float(pan)))
        kprev = q
    # the drone's alarm on the way back: every 1.9 s of real time
    a = J['alarm']; x = rd(a['file'])[:, 0]; t0 = cross(a['from_S'])
    while t0 is not None and t0 < dur and np.interp(t0, tc, Sc) < 392.0:
        Sk = float(np.interp(t0, tc, Sc)); dist = float(np.interp(Sk, DRN[:, 0], DRN[:, 4])); pan = 0.85 * math.sin(math.radians(float(np.interp(Sk, DRN[:, 0], DRN[:, 5]))))
        add(bed, int(t0 * SR), pan2(x * a['gain'] * float(near(dist, a['ref_m'], a['pow'])), pan)); t0 += a['every_s']
    # glass notes at random, the pulse by the tempo of the moment
    B = J['bells']; t = (t_in or 0.0)
    while t_in is not None and t < dur:
        Sk = float(np.interp(t, tc, Sc))
        if Sk >= B['until'] or Sk >= W1: break
        grp = B['bright'] if Sk < B['bright_until'] else B['low']
        f = grp['files'][int(rng.integers(0, len(grp['files'])))]; add(bed, int(t * SR), rd(f), float(rng.uniform(*grp['gain'])) * B['file_k'][f])
        if 'second' in grp and rng.random() < grp['second']['chance']:
            f2 = grp['files'][int(rng.integers(grp['second']['from_index'], len(grp['files'])))]
            add(bed, int((t + float(rng.uniform(*grp['second']['after_s']))) * SR), rd(f2), grp['second']['gain'] * B['file_k'][f2])
        t += float(rng.uniform(*grp['every_s']))
    P = J['pulse']; beat = 0.0; kb = -1
    for k in range(len(tc)):
        Sk = min(Sc[k], HOLD); g = float(np.interp(Sk, GRID, P['gain'])) * (walk[min(int(tc[k] * SR), n - 1)])
        if g <= 0: continue
        beat += float(np.interp(Sk, GRID, P['bpm'])) / 60.0 * 0.01
        if int(beat) != kb:
            kb = int(beat)
            if kb % 8 != 7:
                f = 'pulse_D1' if kb % 16 == 15 else 'pulse_D2'
                add(bed, int(tc[k] * SR), rd(f), g * (1.0 if kb % 4 == 0 else 0.62) * P['file_k'][f])
    # breathing
    Br = J['breath']; t = (t_in or 0.0)
    while t_in is not None and t < (t_out if t_out is not None else dur):
        Sk = min(float(np.interp(t, tc, Sc)), HOLD); pm = float(np.interp(Sk, GRID, Br['per_min'])); cls = 'calm' if pm <= 20 else ('mid' if pm <= 36 else 'heavy')
        f = 'breath_%s_%d' % (cls, int(rng.integers(0, 3))); add(bed, int(t * SR), st(rd(f)), float(np.interp(Sk, GRID, Br['gain'])) * Br['file_k'][f])
        t += 60.0 / pm * (1.0 + 0.06 * float(rng.standard_normal()))
    # steps: the recorded steps, taken when the clock passes them (a standing clock = no steps)
    Sp = J['steps']; dep = np.array(Sp['depth_cm_by_S'])
    for s_t, v, side, rnd in TL['steps']:
        t0 = cross(s_t)
        if t0 is None or not (W0 <= s_t <= W1): continue
        if s_t > 386.6: f = 'step_metal_%d' % int(rng.integers(0, 4)); g = Sp['gain_metal']
        else:
            dcm = float(np.interp(s_t, dep[:, 0], dep[:, 1])); dn = min((45, 25, 10), key=lambda q: abs(q - dcm)); run = v > 3.0
            f = 'step_w%d_%s_%d' % (dn, 'run' if run else 'walk', int(rng.integers(0, 4))); g = (Sp['gain_run'] if run else Sp['gain_walk']) * (0.75 + 0.5 * rnd)
        add(bed, int(t0 * SR), pan2(rd(f)[:, 0] * g * Sp['file_k'][f], 0.25 * side))

    out = voice + bed * duck
    if with_story:
        # the fixed mix before and after, as the game crossfades it
        pre = rd('pre'); k0 = np.interp(0.0, t_pts, s_pts)
        if k0 < W0 and t_in is not None:
            i0 = int(k0 * SR); m = min(len(pre) - i0, n); g = np.clip(1.0 - (ts[:m] - t_in) / 1.5, 0, 1)
            out[:m] += pre[i0:i0 + m] * g[:, None].astype(F32)
        if t_out is not None:
            post = rd('post'); i0 = int((W1 - J['segments']['post']['story_from']) * SR); i = int(t_out * SR); m = min(len(post) - i0, n - i)
            g = np.clip((ts[i:i + m] - t_out) / 1.5, 0, 1); out[i:i + m] += post[i0:i0 + m] * g[:, None].astype(F32)
    return out, log, (t_in, t_out)


def bands(x):
    """level by 10 s windows in four bands, dB"""
    res = []
    for lo, hi in ((25, 150), (150, 600), (600, 2500), (2500, 9000)):
        y = signal.sosfilt(bp(lo, hi, 2), x.mean(axis=1)); w = 10 * SR; m = len(y) // w
        res.append(10 * np.log10(np.maximum((y[:m * w].reshape(m, w) ** 2).mean(axis=1), 1e-12)))
    return np.array(res)


def write(name, x):
    pk, clipped = dsp.write_wav24(os.path.join(LAY, name + '.wav'), [x])
    return pk, clipped


def clock_from_log(path):
    t = []; s = []
    for l in open(path, encoding='utf-8'):
        m = re.match(r'\s*([\d.]+)\s+([\d.]+)\s', l)
        if m: t.append(float(m.group(1))); s.append(float(m.group(2)))
    k = np.flatnonzero(np.array(s) >= 400.0); e = (k[0] + 1) if len(k) else len(t)
    return t[:e], s[:e]


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if mode == 'check':
        x, log, _ = render([0.0, W1 - W0 + 4.0], [W0 - 0.001, W1 + 4.0 - 0.001], with_story=False)
        x = x[:int((W1 - W0 - 1.5) * SR)]
        ref, r = dsp.read_wav(os.path.join(ROOT, 'mix_v3.wav')); ref = ref[int(W0 * SR):int(W0 * SR) + len(x)]
        a = bands(x[int(2 * SR):]); b = bands(ref[int(2 * SR):]); d = a - b
        print('layers minus mix_v3, dB, by 10 s windows (story seconds from %.0f); bands 25-150 / 150-600 / 600-2500 / 2500-9000 Hz' % (W0 + 2))
        for k in range(d.shape[1]):
            print('  %5.0f  ' % (W0 + 2 + 10 * k) + '  '.join('%+5.1f' % v for v in d[:, k]) + '    mix: ' + '  '.join('%6.1f' % v for v in b[:, k]))
        print('mean difference by band: ' + '  '.join('%+.1f' % v for v in d.mean(axis=1)) + '; mean |difference|: ' + '  '.join('%.1f' % v for v in np.abs(d).mean(axis=1)))
        print('peak: layers %.3f, mix %.3f' % (float(np.abs(x).max()), float(np.abs(ref).max())))
        print('written', write('check_same_pace', x))
    else:
        src, name = sys.argv[2], sys.argv[3]
        if src == 'stops':
            # a made-up run: normal pace, a 25 s stop on the way out (S 160), a 30 s lag on the way back, then the story walks him
            t_pts = [0, 5, 52, 77, 77 + 68.5, 250.0, 250 + 30, 250 + 30 + 40, 250 + 30 + 40 + 9]; s_pts = [108, 113, 160, 160, 228.5, 331, 341.5, 390.5, 400]
            t_pts[5] = t_pts[4] + 102.5; t_pts[6] = t_pts[5] + 30; t_pts[7] = t_pts[6] + 40; t_pts[8] = t_pts[7] + 9.5
        else:
            t_pts, s_pts = clock_from_log(src)
        x, log, io = render(t_pts, s_pts)
        print('\n'.join(log)); print('walk from %.1f s to %s s of the preview' % (io[0], io[1]))
        print('written', write('preview_' + name, x), 'seconds', round(len(x) / SR, 1))
