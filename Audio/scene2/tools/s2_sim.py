# The sound of scene 2 as the game will play it, by the rules of layers/layers.json - and the checks by numbers
# (nobody of us can listen): levels by chapter, every line against what sounds under it, peaks, loudness.
#   python -I s2_sim.py [--master=1.0] [--out=mix_preview_v1]
# Writes work/sim.f32, <out>.m4a next to the layers folder (for the user's ears) and check_levels.txt.
import sys, os, json, math, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import s2_dsp as D
import dsp                                   # scene 1 toolkit (its folder is put on the path by s2_dsp)
from s2_dsp import SR, F32

opt = dict(a[2:].split('=', 1) for a in sys.argv[1:] if a.startswith('--') and '=' in a)
LAY = os.path.join(ROOT, 'layers')
J = json.load(open(os.path.join(LAY, 'layers.json'), encoding='utf-8'))
MASTER = float(opt.get('master', J.get('master', 1.0)))
NAME = opt.get('out', 'mix_preview_v1')
END = 558.0; N = int(END * SR); CH = 10 * SR
GRID = J['grid_from'] + J['grid_step'] * np.arange(len(J['loops'][0]['gain']))
CHAPTERS = [(0, 'темнота'), (25, 'Земля'), (50, 'станция'), (130, 'Луна позади'), (150, 'затмение'), (180, 'проход'), (220, 'приливы'), (270, 'трещины'),
            (320, 'распад'), (370, 'обломки'), (395, 'фал оборван'), (410, 'удар'), (470, 'одни'), (515, 'осколок'), (537, 'тишина'), (558, '')]
_cache = {}


def wav(name):
    if name not in _cache:
        x, sr = D.read_wav(os.path.join(LAY, name + '.wav')); assert sr == SR
        _cache[name] = x
    return _cache[name]


def stereo(x, pan=0.0):
    if x.shape[1] == 2: return x
    return D.pan2(x[:, 0], pan) if pan else np.repeat(x, 2, axis=1) * 0.7071


def at(curve, S): return float(np.interp(S, GRID, curve))


def schedule():
    """every one-shot of the run: (start sample, file, gain, pan, is it the voice)"""
    r = np.random.default_rng(7); shots = []
    for e in J['events']: shots.append((int(e['S'] * SR), e['file'], e['gain'], e['pan'], False))
    for v in J['voice']: shots.append((int(v['S'] * SR), v['file'], v['gain'], 0.0, True))
    B = J['breath']; S = 0.5; nb = 0
    while S < J['cut_at']:
        rate = at(B['per_min'], S); g = at(B['gain'], S)
        kind = 'heavy' if rate >= B['heavy_from_per_min'] else ('mid' if rate >= B['mid_from_per_min'] else 'calm')
        if g > 0.01: shots.append((int(S * SR), B['sets'][kind][int(r.integers(0, 4))], g, 0.0, False)); nb += 1
        S += 60.0 / max(rate, 1.0)
    H = J['heart']; S = 0.0; nh = 0
    while S < J['cut_at']:
        g = at(H['gain'], S)
        if g <= 0.0: S += 0.25; continue
        shots.append((int(S * SR), H['files'][int(r.integers(0, 3))], g, 0.0, False)); nh += 1
        S += 60.0 / max(at(H['bpm'], S), 30.0)
    shots.sort(key=lambda s: s[0])
    return shots, nb, nh


def main():
    shots, nb, nh = schedule()
    cut = int(J['cut_at'] * SR)
    lines = [(v['S'], v['S'] + v['seconds'], v['file']) for v in J['voice']]
    os.makedirs(os.path.join(ROOT, 'work'), exist_ok=True)
    raw = os.path.join(ROOT, 'work', 'sim.f32'); f = open(raw, 'wb')
    sec = int(END); p_mix = np.zeros(sec); p_bed = np.zeros(sec); p_voice = np.zeros(sec); pk = np.zeros(sec)
    p_group = {}
    live = []; k = 0; clipped = 0
    fb = dsp.Filt(D.bp(300.0, 4000.0, 2)); fv = dsp.Filt(D.bp(300.0, 4000.0, 2)); s_bed = np.zeros(sec); s_voice = np.zeros(sec)   # the band of speech
    for i0 in range(0, N, CH):
        n = min(CH, N - i0); t = (i0 + np.arange(n)) / SR
        bed = np.zeros((n, 2), dtype=np.float64); voice = np.zeros((n, 2), dtype=np.float64)
        groups = {}
        for L in J['loops']:
            g = np.interp(t, GRID, L['gain'])
            if not g.any(): continue
            x = wav(L['name']); y = x[(i0 + np.arange(n)) % len(x)] * g[:, None]
            bed += y; groups[L['group']] = groups.get(L['group'], 0.0) + y
        while k < len(shots) and shots[k][0] < i0 + n: live.append(shots[k]); k += 1
        keep = []
        for s, name, g, pan, is_voice in live:
            x = wav(name); a = max(s, i0); b = min(s + len(x), i0 + n)
            if b > a:
                y = stereo(x[a - s:b - s], pan) * g
                (voice if is_voice else bed)[a - i0:b - i0] += y
            if s + len(x) > i0 + n: keep.append((s, name, g, pan, is_voice))
        live = keep
        duck = np.ones(n)
        for a, b, _ in lines:
            if b + 0.6 < t[0] or a - 0.2 > t[-1]: continue
            duck = np.minimum(duck, 1.0 - (1.0 - J['duck']) * np.clip((t - a + 0.1) / 0.1, 0, 1) * np.clip((b + 0.5 - t) / 0.5, 0, 1))
        bed *= duck[:, None]
        mix = (bed + voice) * MASTER
        dead = (i0 + np.arange(n)) >= cut
        mix[dead] = 0.0; bed[dead] = 0.0; voice[dead] = 0.0
        clipped += int((np.abs(mix) > 1.0).sum())
        bs = fb(bed) * MASTER; vs = fv(voice) * MASTER
        f.write(mix.astype(F32).tobytes())
        for j in range(n // SR):
            sl = slice(j * SR, (j + 1) * SR); q = i0 // SR + j
            p_mix[q] = np.mean(mix[sl] ** 2); p_bed[q] = np.mean((bed[sl] * MASTER) ** 2); p_voice[q] = np.mean((voice[sl] * MASTER) ** 2); pk[q] = np.abs(mix[sl]).max()
            s_bed[q] = np.mean(bs[sl].astype(np.float64) ** 2); s_voice[q] = np.mean(vs[sl].astype(np.float64) ** 2)
            for gname, y in groups.items():
                if isinstance(y, float): continue
                p_group.setdefault(gname, np.zeros(sec))[q] = np.mean((y[sl] * duck[sl, None] * MASTER) ** 2)
    f.close()

    def dbp(p): return 10.0 * math.log10(max(float(p), 1e-12))
    out = ['Scene 2 sound as the game plays it: master x%.2f, breaths %d, heart beats %d, one-shots %d' % (MASTER, nb, nh, len(shots)), '',
           'chapter                 from   to    mix rms  peak   music   suit  station']
    for (a, name), (b, _) in zip(CHAPTERS[:-1], CHAPTERS[1:]):
        row = '%-22s %5d %5d  %7.1f %6.1f' % (name, a, b, dbp(p_mix[a:b].mean()), 20 * math.log10(max(pk[a:b].max(), 1e-6)))
        for gname in ('music', 'suit', 'station'):
            row += ' %7.1f' % dbp(p_group[gname][a:b].mean()) if gname in p_group else '       -'
        out.append(row)
    out += ['', 'line  start   len   voice rms  under it  voice above  above in 300-4000 Hz  ends before the next']
    worst = 99.0
    for i, (a, b, name) in enumerate(lines):
        ia, ib = int(a), max(int(math.ceil(b)), int(a) + 1)
        v = dbp(p_voice[ia:ib].sum() / max(b - a, 0.1)); u = dbp(p_bed[ia:ib].mean())
        sp = dbp(s_voice[ia:ib].sum() / max(b - a, 0.1)) - dbp(s_bed[ia:ib].mean()); worst = min(worst, sp)
        gap = (lines[i + 1][0] - b) if i + 1 < len(lines) else END - b
        out.append('%s  %6.1f %5.2f  %9.1f %9.1f  %10.1f  %14.1f  %12.1f s%s' % (name[-2:], a, b - a, v, u, v - u, sp, gap, '' if gap > 0.6 else '  !!! OVERLAP'))
    out += ['', 'whole run: peak %.2f dBFS, samples above full scale %d, the weakest line is %.1f dB above what sounds under it in the band of speech' % (
        20 * math.log10(max(pk.max(), 1e-6)), clipped, worst)]
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', raw, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True)
    tail = p.stderr.decode('utf-8', 'ignore').split('Summary:')[-1]
    for key in ('I:', 'LRA:', 'Peak:'):
        for l in tail.splitlines():
            if l.strip().startswith(key): out.append('ffmpeg ebur128  ' + ' '.join(l.split())); break
    silent = [q for q in range(int(J['cut_at'])) if p_mix[q] < 1e-9]
    out.append('seconds of full silence before the cut: %d%s' % (len(silent), (' (%s...)' % silent[:8]) if silent else ''))
    out.append('after the cut at %.0f s: rms %.1f dB (must be silence)' % (J['cut_at'], dbp(p_mix[int(J['cut_at']) + 1:].mean())))
    txt = '\n'.join(out); print(txt)
    open(os.path.join(ROOT, 'check_levels.txt'), 'w', encoding='utf-8').write(txt + '\n')
    m4a = os.path.join(ROOT, NAME + '.m4a')
    p = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', raw, '-c:a', 'aac', '-b:a', '128k', m4a], capture_output=True)
    print('preview:', m4a if p.returncode == 0 else p.stderr.decode('utf-8', 'ignore')[-300:])
    os.remove(raw)


if __name__ == '__main__':
    main()
