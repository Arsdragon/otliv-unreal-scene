# Sound of scene 2 "Priliv" in layers: everything the cosmonaut hears is inside the suit (there is no sound in vacuum).
# Makes layers/*.wav (loops, one-shots, music) and layers/layers.json - the table the game follows by the story clock S.
#   python -I s2_layers.py            everything
#   python -I s2_layers.py --table    only the table (the files stay as they are)
# The voice lines are made by s2_voice.py (run it first). The whole mix as the game will play it: s2_sim.py.
import sys, os, json, math
import numpy as np
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import s2_dsp as D
from s2_dsp import SR

OUT = os.path.join(ROOT, 'layers')
PI2 = 2.0 * math.pi
T_SNAP, T_HIT, T_DEATH, T_END = 395.0, 410.0, 537.0, 558.0        # as in Project/Scripts/scene2/s2_timeline.py
LOOP, MUS = 24.0, 48.0
# The whole mix is lifted so that the lines of the suit are as loud as the lines of scene 1 in the game (-14.7 dB rms per
# channel while the voice speaks; measured on Audio/scene1/layers/line_*.wav x their gains). It is inside every gain of the table.
MASTER = 2.09
NL, NM, XF = int(LOOP * SR), int(MUS * SR), SR
FILES = {}


def rng(seed): return np.random.default_rng(20261130 + seed)
def rms(x): return math.sqrt(max(float(np.mean(np.asarray(x, dtype=np.float64) ** 2)), 1e-20))
def to_rms(x, level_db): return x * (D.db(level_db) / rms(x))
def to_peak(x, peak): return x * (peak / max(float(np.abs(x).max()), 1e-9))
def st(x, delay_ms=0.0): return np.stack([x, np.roll(x, int(delay_ms * 0.001 * SR))], axis=1)


def save(name, x, group, loop=False, pan=0.0):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1: x = D.pan2(x, pan).astype(np.float64)        # one-shots are stereo files with their place inside: the game plays them as they are
    pk = D.write_wav(os.path.join(OUT, name + '.wav'), x)
    FILES[name] = dict(group=group, seconds=round(len(x) / SR, 3), channels=1 if x.ndim == 1 else 2, rms_db=round(D.rms_db(x), 1), peak=round(pk, 3))
    if loop: FILES[name]['seam'] = round(D.seam(x), 2)
    return x


# ------------------------------------------------------------------ loops of the suit and of the station
def loop_fan():
    """the fan of the suit: air in the ducts and a soft hum of the motor"""
    n = NL + XF
    air = signal.sosfilt(D.bp(250.0, 2200.0, 2), D.noise(rng(11), n, 'pink', 2), axis=0)
    air = D.loopable(air, XF)
    t = np.arange(NL) / SR
    air *= (0.85 + 0.15 * np.sin(PI2 * t / 8.0))[:, None]
    hum = 0.5 * np.sin(PI2 * 118.0 * t) + 0.22 * np.sin(PI2 * 236.0 * t + 0.7) + 0.08 * np.sin(PI2 * 354.0 * t + 1.9)
    hum *= 1.0 + 0.06 * np.sin(PI2 * 23.5 * t)
    return to_rms(air / rms(air) + (hum / rms(hum))[:, None] * 0.55, -20.0)


def loop_pump():
    """the coolant pump: a soft low beat every second and a half"""
    y = np.zeros(NL); m = int(0.5 * SR); tt = np.arange(m) / SR
    p = np.sin(PI2 * 52.0 * tt) * np.exp(-tt / 0.09) * (1.0 - np.exp(-tt / 0.004)) + 0.25 * np.sin(PI2 * 104.0 * tt) * np.exp(-tt / 0.05)
    for k in range(16): y[int(k * 1.5 * SR):int(k * 1.5 * SR) + m] += p
    return to_rms(st(y), -26.0)


def loop_static():
    """radio: an empty channel, hiss that fades and crackles"""
    n = NL + XF; r = rng(13); t = np.arange(n) / SR
    x = signal.sosfilt(D.bp(1500.0, 5500.0, 2), r.standard_normal((n, 2)), axis=0)
    x *= (0.55 + 0.45 * D.vnoise(t, 0.7, 3))[:, None]
    c = np.zeros(n)
    for s in r.integers(0, n - 2000, 140):
        m = int(r.integers(200, 1500)); c[s:s + m] += r.standard_normal(m) * np.exp(-np.arange(m) / (m / 5.0)) * r.uniform(0.5, 2.5)
    c = signal.sosfilt(D.bp(800.0, 7000.0, 1), c)
    x += c[:, None] * np.array([1.0, 0.8])
    y = to_rms(D.loopable(x, XF), -22.0)
    return 0.3 * np.tanh(y / 0.3)                  # the tallest crackles are rounded off: the hiss may be loud without clipping


def loop_groan():
    """the station pulled by the tide: slow groans of the truss, heard through the gloves and the tether (low and dull)"""
    n = NL + XF; r = rng(14); t = np.arange(n) / SR
    drive = D.noise(r, n, 'brown') * (np.clip(D.vnoise(t, 0.35, 5) * 1.6 - 0.5, 0.0, 1.0) ** 2 + 0.15)
    y = np.zeros(n)
    for f, q, g in ((47.0, 18, 1.0), (71.0, 25, 0.8), (93.0, 30, 0.6), (138.0, 35, 0.5), (211.0, 40, 0.3), (322.0, 30, 0.15)):
        y += g * signal.sosfilt(D.reson(f, q), drive)
    y = D.loopable(signal.sosfilt(D.lp(420.0, 2), y), XF)
    return to_rms(st(y, 11.0), -20.0)


def loop_heater():
    """the heater of the shell in the Moon's shadow: a quiet electric hum"""
    t = np.arange(NL) / SR
    y = np.sin(PI2 * 100.0 * t) + 0.5 * np.sin(PI2 * 200.0 * t + 1.0) + 0.33 * np.sin(PI2 * 300.0 * t + 2.0) + 0.12 * np.sin(PI2 * 500.0 * t)
    y *= 1.0 + 0.1 * np.sin(PI2 * t / 4.0)
    return to_rms(st(y), -30.0)


# ------------------------------------------------------------------ music: slow pads, exact loops of 48 s
def q(f): return round(f * MUS) / MUS            # a whole number of cycles in the loop


def pad(notes, seed, harm, detune=(-3, 0, 4)):
    """a chord of soft voices; every voice is detuned by whole cycles per loop, so the slow beats close exactly"""
    t = np.arange(NM) / SR; r = rng(seed); L = np.zeros(NM); R = np.zeros(NM)
    for f, g in notes:
        for dc in detune:
            fv = q(f) + dc / MUS
            for h, hg in enumerate(harm, 1):
                if fv * h > 9000.0: continue
                s = hg * g * np.sin(PI2 * fv * h * t + r.uniform(0, PI2))
                s *= 0.75 + 0.25 * np.sin(PI2 * int(r.integers(1, 5)) * t / MUS + r.uniform(0, PI2))     # every partial breathes
                a = (r.uniform(-0.7, 0.7) + 1.0) * math.pi / 4.0
                L += s * math.cos(a); R += s * math.sin(a)
    return np.stack([L, R], axis=1)


A1, E2, A2, C3, E3, G3, A3, Bb3, B3, C4, Cs4, E4, F4, A4, B4, C5, E5, A5, B5, E6 = (
    55.0, 82.41, 110.0, 130.81, 164.81, 196.0, 220.0, 233.08, 246.94, 261.63, 277.18, 329.63, 349.23, 440.0, 493.88, 523.25, 659.26, 880.0, 987.77, 1318.51)


def mus_calm(): return to_rms(pad([(A2, 1.0), (E3, 0.8), (B3, 0.6), (Cs4, 0.5), (E4, 0.4)], 21, (1.0, 0.4, 0.18, 0.07)), -20.0)
def mus_low(): return to_rms(pad([(A1, 1.0), (E2, 0.55), (A1 / 2, 0.35)], 23, (1.0, 0.5, 0.2, 0.1, 0.05), (-2, 0, 3)), -20.0)
def mus_minor(): return to_rms(pad([(A2, 1.0), (C3, 0.7), (E3, 0.7), (G3, 0.5), (C4, 0.4)], 24, (1.0, 0.55, 0.3, 0.16, 0.08)), -20.0)
def mus_after(): return to_rms(pad([(A4, 1.0), (E5, 0.6), (A3, 0.3)], 27, (1.0, 0.05), (-2, 0, 2)), -20.0)


def mus_air():
    """high and light: three thin notes and a breath of air above them"""
    y = pad([(E5, 1.0), (A5, 0.7), (B5, 0.5), (E6, 0.3)], 22, (1.0, 0.08), (-2, 0, 3))
    air = D.loopable(signal.sosfilt(D.bp(3000.0, 7000.0, 1), D.noise(rng(28), NM + XF, 'pink', 2), axis=0), XF)
    return to_rms(y / rms(y) + air / rms(air) * 0.12, -20.0)


def mus_tension():
    """close seconds rubbing against each other, with a slow tremble"""
    y = pad([(A3, 1.0), (Bb3, 0.9), (E4, 0.7), (F4, 0.7), (B4, 0.45), (C5, 0.45)], 25, (1.0, 0.45, 0.22, 0.1))
    t = np.arange(NM) / SR
    return to_rms(y * (0.8 + 0.2 * np.sin(PI2 * 5.25 * t))[:, None], -20.0)


def mus_swell():
    """the tide: a low bowed tone that comes and goes four times in a loop and gets brighter on every crest"""
    t = np.arange(NM) / SR; env = np.sin(math.pi * t / 12.0) ** 2; r = rng(26); L = np.zeros(NM); R = np.zeros(NM)
    for dc, pan in ((-2, -0.5), (0, 0.0), (3, 0.5)):
        fv = q(A1) + dc / MUS
        for h in range(1, 11):
            s = np.sin(PI2 * fv * h * t + r.uniform(0, PI2)) / h * (0.15 + 0.85 * env) ** (1.0 + 0.45 * h)
            a = (pan + 1.0) * math.pi / 4.0
            L += s * math.cos(a); R += s * math.sin(a)
    return to_rms(np.stack([L, R], axis=1), -20.0)


# ------------------------------------------------------------------ one-shots
def inside(x):
    """close to the ear inside the helmet: no highs of an open room, one short reflection from the glass"""
    y = signal.sosfilt(D.lp(5000.0, 1), x)
    s = int(0.0031 * SR); y[s:] += 0.2 * y[:-s]
    return y


def breath(kind, r):
    tin, tout, gap, band = {'calm': ((1.0, 1.2), (1.4, 1.7), 0.18, 1.0), 'mid': ((0.68, 0.8), (0.86, 1.0), 0.10, 1.15),
                            'heavy': ((0.42, 0.5), (0.5, 0.62), 0.05, 1.3)}[kind]
    n1, n2, g = int(r.uniform(*tin) * SR), int(r.uniform(*tout) * SR), int(gap * SR)
    a = np.linspace(0.0, 1.0, n1); b = np.linspace(0.0, 1.0, n2)
    inh = signal.sosfilt(D.bp(700.0 * band, 3200.0, 2), r.standard_normal(n1)) * np.sin(math.pi * a ** 0.7) ** 1.2
    exh = signal.sosfilt(D.bp(350.0 * band, 1800.0, 2), r.standard_normal(n2)) + 0.5 * signal.sosfilt(D.bp(150.0, 420.0, 2), r.standard_normal(n2))
    if kind == 'heavy': exh += 0.6 * signal.sosfilt(D.reson(520.0, 3.0), exh)
    exh *= (1.0 - b) ** 1.2 * (1.0 - np.exp(-b * 14.0))
    y = np.concatenate([0.7 * inh / rms(inh), np.zeros(g), exh / rms(exh)])
    y = to_rms(inside(y), {'calm': -30.0, 'mid': -27.0, 'heavy': -24.0}[kind])
    c = {'calm': 0.12, 'mid': 0.16, 'heavy': 0.20}[kind]
    return c * np.tanh(y / c)                      # no tall peaks: a heavy breath may be loud without clipping


def heart(r):
    n = int(0.62 * SR); t = np.arange(n) / SR; y = np.zeros(n)
    for t0, f, a in ((0.0, r.uniform(52, 58), 1.0), (r.uniform(0.27, 0.31), r.uniform(66, 74), 0.7)):
        tt = np.clip(t - t0, 0.0, None)
        y += (t >= t0) * a * np.sin(PI2 * f * tt) * np.exp(-tt / 0.055) * (1.0 - np.exp(-tt / 0.006))
    y = signal.sosfilt(D.lp(160.0, 2), y) * D.env_ar(n, 0.001, 0.05)
    return to_peak(y, 0.5)


def visor_servo():
    """the sun filter of the helmet goes up: a small motor for 13 s and a soft stop"""
    d = 13.0; n = int((d + 0.6) * SR); t = np.arange(n) / SR; r = rng(41)
    speed = np.clip(t / 0.4, 0, 1) * np.clip((d - t) / 0.5, 0, 1)
    ph = np.cumsum(180.0 + 150.0 * speed) * PI2 / SR
    y = (np.sin(ph) + 0.5 * np.sin(2 * ph + 1.0) + 0.3 * np.sin(3 * ph) + 0.2 * np.sin(7.3 * ph)) * speed
    y += signal.sosfilt(D.bp(1200.0, 3800.0, 1), r.standard_normal(n)) * speed * 0.25 * (0.6 + 0.4 * np.sin(ph * 0.25))
    tt = np.clip(t - d, 0.0, None)
    y += (t >= d) * (1.6 * np.sin(PI2 * 240.0 * tt) * np.exp(-tt / 0.03) + 0.8 * np.sin(PI2 * 1900.0 * tt) * np.exp(-tt / 0.004))
    return to_peak(inside(signal.sosfilt(D.lp(2500.0, 1), y)), 0.5)


def relay_click():
    n = int(0.14 * SR); t = np.arange(n) / SR; r = rng(42); y = np.zeros(n)
    for t0, a in ((0.0, 1.0), (0.009, 0.45)):
        tt = np.clip(t - t0, 0.0, None); on = t >= t0
        y += on * a * (np.sin(PI2 * 320.0 * tt) * np.exp(-tt / 0.012) + 0.7 * signal.sosfilt(D.bp(1000.0, 5000.0, 1), r.standard_normal(n)) * np.exp(-tt / 0.002))
    return to_peak(inside(y), 0.5)


def creak(r):
    """metal under strain: stick-slip - a train of small jerks that speeds up or slows down and makes the body ring"""
    d = r.uniform(0.8, 2.4); n = int(d * SR); t = np.arange(n) / SR; u = t / d
    if r.random() < 0.35: u = 1.0 - u
    rate = r.uniform(6, 12) * (1.0 + r.uniform(1.5, 3.5) * u ** r.uniform(0.6, 1.6))
    ph = np.cumsum(rate) / SR
    drive = (np.diff(np.floor(ph), prepend=0.0) > 0) * r.uniform(0.6, 1.0, n) + 0.02 * r.standard_normal(n)
    base = r.uniform(70, 130); y = np.zeros(n)
    for k, qq, g in ((1.0, 30, 1.0), (2.1, 40, 0.7), (3.4, 45, 0.45), (5.2, 35, 0.25)):
        y += g * signal.sosfilt(D.reson(base * k, qq), drive)
    y *= D.env_ar(n, 0.08, 0.35) * (0.6 + 0.4 * D.vnoise(t, 3.0, int(base)))
    return to_peak(signal.sosfilt(D.lp(900.0, 2), y), 0.5)


def tether_taut():
    """the tether goes tight: a dull jerk and a low string that dies away"""
    n = int(1.4 * SR); t = np.arange(n) / SR
    ph = np.cumsum(55.0 + 7.0 * np.exp(-t / 0.15)) * PI2 / SR
    y = sum(np.sin(h * ph) / h * np.exp(-t * (1.5 + 0.9 * h)) for h in range(1, 7))
    y += 1.5 * np.sin(PI2 * 44.0 * t) * np.exp(-t / 0.05)
    return to_peak(signal.sosfilt(D.lp(600.0, 2), y) * D.env_ar(n, 0.002, 0.2), 0.5)


def hit(r):
    """a piece of the Moon hits the truss: felt in the hands - a thud and a short dull ring"""
    n = int(0.9 * SR); t = np.arange(n) / SR
    y = 1.4 * np.sin(PI2 * r.uniform(70, 110) * t) * np.exp(-t / 0.07)
    for _ in range(3): y += r.uniform(0.2, 0.5) * np.sin(PI2 * r.uniform(240, 800) * t + r.uniform(0, PI2)) * np.exp(-t / r.uniform(0.12, 0.35))
    y += 0.6 * signal.sosfilt(D.bp(300.0, 1500.0, 1), r.standard_normal(n)) * np.exp(-t / 0.006)
    return to_peak(signal.sosfilt(D.lp(1200.0, 2), y) * D.env_ar(n, 0.001, 0.15), 0.5)


def tether_snap():
    """the tether breaks: a crack through the suit, a whip and the carabiner rattling"""
    n = int(0.8 * SR); t = np.arange(n) / SR; r = rng(43)
    y = 1.2 * signal.sosfilt(D.bp(500.0, 3000.0, 2), r.standard_normal(n)) * np.exp(-t / 0.006)
    y += np.sin(np.cumsum(120.0 + 780.0 * np.exp(-t / 0.035)) * PI2 / SR) * np.exp(-t / 0.06)
    y += 1.3 * np.sin(PI2 * 48.0 * t) * np.exp(-t / 0.12)
    for t0, a in ((0.18, 0.35), (0.27, 0.25), (0.41, 0.15)):
        tt = np.clip(t - t0, 0.0, None)
        y += (t >= t0) * a * np.sin(PI2 * 2100.0 * tt) * np.exp(-tt / 0.008)
    return to_peak(inside(signal.sosfilt(D.lp(3000.0, 1), y)) * D.env_ar(n, 0.0005, 0.1), 0.5)


def valve_puff(r):
    """a thruster of the suit: the valve clicks and the gas hisses in the pipe behind the back"""
    n = int(r.uniform(0.18, 0.34) * SR); t = np.arange(n) / SR
    y = signal.sosfilt(D.bp(1800.0, 6000.0, 2), r.standard_normal(n)) * D.env_ar(n, 0.008, 0.06)
    y += 0.8 * np.sin(PI2 * 900.0 * t) * np.exp(-t / 0.004)
    return to_peak(signal.sosfilt(D.lp(4000.0, 1), y), 0.5)


def visor_dim():
    """the sun filter darkens by itself: a short falling tone and a click"""
    n = int(0.3 * SR); t = np.arange(n) / SR
    y = np.sin(np.cumsum(900.0 + 500.0 * np.exp(-t / 0.08)) * PI2 / SR) * D.env_ar(n, 0.01, 0.15) * 0.6
    y += np.sin(PI2 * 2400.0 * t) * np.exp(-t / 0.003)
    return to_peak(inside(y), 0.5)


def make_files():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (('suit_fan', loop_fan), ('suit_pump', loop_pump), ('radio_static', loop_static), ('struct_groan', loop_groan), ('heater_hum', loop_heater)):
        save(name, fn(), 'suit' if name != 'struct_groan' else 'station', loop=True)
    for name, fn in (('mus_calm', mus_calm), ('mus_air', mus_air), ('mus_low', mus_low), ('mus_minor', mus_minor), ('mus_swell', mus_swell),
                     ('mus_tension', mus_tension), ('mus_after', mus_after)):
        save(name, fn(), 'music', loop=True)
    for kind, seed in (('calm', 50), ('mid', 60), ('heavy', 70)):
        for i in range(4): save('breath_%s_%d' % (kind, i), breath(kind, rng(seed + i)), 'breath')
    for i in range(3): save('heart_%d' % i, heart(rng(80 + i)), 'breath')
    for i in range(6): save('creak_%d' % i, creak(rng(90 + i)), 'station', pan=-0.5 + 0.2 * i)
    for i in range(5): save('hit_%d' % i, hit(rng(100 + i)), 'station', pan=-0.6 + 0.3 * i)
    for i in range(3): save('valve_puff_%d' % i, valve_puff(rng(110 + i)), 'suit', pan=(-0.6, 0.6, 0.0)[i])
    for name, fn in (('visor_servo', visor_servo), ('relay_click', relay_click), ('tether_taut', tether_taut), ('tether_snap', tether_snap), ('visor_dim', visor_dim)):
        save(name, fn(), 'station' if name.startswith('tether') else 'suit', pan={'relay_click': 0.3, 'tether_taut': -0.2}.get(name, 0.0))


# ------------------------------------------------------------------ the table: levels by the story clock
OFF = -120.0
GRID = np.arange(0.0, T_END + 1.0, 1.0)


def curve_db(pts):
    """(S, dB) points -> gain for every story second (linear between the points in dB; OFF = silent); nothing after the death"""
    g = MASTER * D.db(np.interp(GRID, [p[0] for p in pts], [p[1] for p in pts]))
    g[np.interp(GRID, [p[0] for p in pts], [p[1] for p in pts]) <= OFF + 1.0] = 0.0
    g[GRID >= T_DEATH] = 0.0
    return [round(float(v), 5) for v in g]


def curve(pts, k=1.0):
    v = k * np.interp(GRID, [p[0] for p in pts], [p[1] for p in pts]); v[GRID >= T_DEATH] = 0.0
    return [round(float(x), 3) for x in v]


LOOPS = [   # name, group, what, (S, dB) points. The files are at -20 dB rms (fan, music), see "files" for the others
    ('suit_fan', 'suit', 'вентилятор скафандра', [(0, -20), (409, -20), (411, -23), (536, -23)]),
    ('suit_pump', 'suit', 'насос охлаждения', [(0, -16), (536, -16)]),
    ('radio_static', 'suit', 'радиопомехи', [(100, OFF), (105, -30), (150, -22), (188, -14), (230, -20), (275, -17), (320, -12), (370, -10), (409, -9),
                                             (410, -4), (413, -6), (416, -16), (470, -24), (536, -24)]),
    ('struct_groan', 'station', 'стон фермы через перчатки и фал', [(178, OFF), (185, -22), (195, -12), (205, -10), (215, -14), (236, -13), (270, -16),
                                                                  (320, -15), (370, -12), (385, -9), (394, -8), (395, OFF)]),
    ('heater_hum', 'suit', 'обогрев оболочки в тени Луны', [(152, OFF), (153, OFF), (154, -8), (181, -8), (182, OFF)]),
    ('mus_calm', 'music', 'музыка: тёплый светлый аккорд', [(20, OFF), (22, -30), (30, -16), (60, -12), (130, -13), (180, -18), (230, -26), (250, OFF)]),
    ('mus_air', 'music', 'музыка: высокие тонкие ноты', [(45, OFF), (48, -30), (60, -20), (105, -18), (130, -24), (150, OFF)]),
    ('mus_low', 'music', 'музыка: низкая нота', [(100, OFF), (105, -22), (135, -15), (188, -12), (320, -12), (405, -11), (409, -11), (410, OFF)]),
    ('mus_minor', 'music', 'музыка: тёмный аккорд', [(150, OFF), (153, -28), (160, -20), (188, -14), (270, -14), (320, -13), (405, -12), (409, -12), (410, OFF)]),
    ('mus_swell', 'music', 'музыка: «прилив», низкие волны', [(215, OFF), (218, -28), (225, -18), (270, -15), (320, -13), (370, -11), (405, -10), (409, -10), (410, OFF)]),
    ('mus_tension', 'music', 'музыка: трение близких нот', [(268, OFF), (271, -30), (280, -22), (320, -17), (370, -14), (395, -13), (408, -12), (409, -12), (410, OFF)]),
    ('mus_after', 'music', 'музыка после удара: почти тишина', [(418, OFF), (421, -36), (430, -26), (470, -22), (517, -22), (530, -24), (536, -24)]),
]
BREATH_RATE = [(0, 12), (25, 13), (100, 13), (106, 16), (135, 19), (152, 20), (188, 24), (215, 22), (270, 22), (300, 25), (322, 29), (360, 30), (375, 34),
               (395, 44), (405, 40), (410, 30), (415, 34), (440, 30), (470, 26), (500, 22), (517, 22), (519, 30), (530, 30), (531, 20), (536, 16)]
BREATH_GAIN = [(0, 1.0), (385, 1.0), (395, 0.8), (409, 0.8), (410, 0.0), (413, 0.0), (414, 1.0), (536, 1.0)]          # the breath is held at the flash
HEART_BPM = [(380, 96), (395, 120), (405, 132), (410, 136), (440, 120), (470, 104), (485, 100), (517, 100), (530, 124), (536, 132)]
HEART_DB = [(380, OFF), (382, -30), (386, -20), (395, -12), (410, -6), (430, -9), (460, -16), (484, -30), (485, OFF), (517, OFF), (518, -30), (520, -14), (536, -8)]
VOICE_GAIN = 1.1                         # the same level of the lines as in scene 1
VOICE_SHIFT = {'11': 0.8}                # "The tether is broken" waits for the crack of the tether
EVENTS = [(12.0, 'visor_servo', 0.10, 0.0, 'светофильтр шлема поднимается (0:12-0:25)'),
          (153.2, 'relay_click', 0.20, 0.3, 'обогрев включился'), (181.6, 'relay_click', 0.16, 0.3, 'обогрев выключился'),
          (199.5, 'tether_taut', 0.50, -0.2, 'фал натянулся')]
_r = rng(200)
for S, g in ((184, .20), (189, .26), (193.5, .34), (197, .42), (201, .50), (205.5, .50), (209, .42), (213, .34), (224, .26), (233, .24), (241, .30), (252, .26),
             (263, .24), (284, .22), (297, .26), (309, .28), (326, .36), (338, .34), (349, .38), (361, .40), (376, .50), (381, .58), (385.5, .62), (388.8, .66),
             (391.5, .70), (393.6, .74)):
    EVENTS.append((float(S), 'creak_%d' % int(_r.integers(0, 6)), round(g * (0.75 if S >= 320 else 1.0), 3), round(float(_r.uniform(-0.6, 0.6)), 2), 'скрип фермы'))
for S, g in ((372.5, .45), (375.2, .40), (378.0, .60), (380.4, .75), (382.1, .50), (384.0, .65), (386.3, .80), (387.5, .55), (389.2, .70), (390.6, .85),
             (392.0, .65), (393.1, .90), (394.2, .80)):
    EVENTS.append((S, 'hit_%d' % int(_r.integers(0, 5)), round(g * 0.5, 3), round(float(_r.uniform(-0.7, 0.7)), 2), 'удар обломка по ферме (через перчатки)'))
EVENTS.append((T_SNAP, 'tether_snap', 0.45, 0.0, 'фал лопнул'))
for i, S in enumerate((398.6, 399.2, 399.9, 400.5, 401.3, 402.2, 403.3, 404.5, 405.9, 407.4)):
    EVENTS.append((S, 'valve_puff_%d' % (i % 3), 0.16, 0.6 if i % 2 else -0.6, 'двигатель скафандра гасит вращение'))
EVENTS.append((409.6, 'visor_dim', 0.16, 0.0, 'светофильтр темнеет сам'))
EVENTS.sort(key=lambda e: e[0])


def make_table():
    sys.path.insert(0, HERE)
    import s2_voice as V
    lengths = json.load(open(os.path.join(ROOT, 'work', 'voice', 'lengths.json')))
    if not FILES:                                    # --table: take the facts about the files from the last table
        FILES.update(json.load(open(os.path.join(OUT, 'layers.json'), encoding='utf-8'))['files'])
    for no, d in lengths.items(): FILES['line_%s' % no] = dict(group='voice', seconds=d, channels=2, rms_db=-23.0)
    J = dict(
        scene=2, made_by='Audio/scene2/tools/s2_layers.py', grid_from=0.0, grid_step=1.0, cut_at=T_DEATH, duck=0.35, master_inside=MASTER,
        note='gain = number to multiply the file by; one value per story second S from grid_from, linear in between; at cut_at everything stops at once',
        loops=[dict(name=n, group=g, what=w, gain=curve_db(p)) for n, g, w, p in LOOPS],
        events=[dict(S=S, file=f, gain=round(g * MASTER, 4), what=w) for S, f, g, p, w in EVENTS],
        voice=[dict(S=t0 + VOICE_SHIFT.get(no, 0.0), file='line_%s' % no, gain=round(VOICE_GAIN * MASTER, 4), seconds=lengths[no], text=text) for no, t0, text in V.lines()],
        breath=dict(sets=dict(calm=['breath_calm_%d' % i for i in range(4)], mid=['breath_mid_%d' % i for i in range(4)], heavy=['breath_heavy_%d' % i for i in range(4)]),
                    mid_from_per_min=19.0, heavy_from_per_min=29.0, per_min=curve(BREATH_RATE), gain=curve(BREATH_GAIN, MASTER)),
        heart=dict(files=['heart_%d' % i for i in range(3)], bpm=curve(HEART_BPM), gain=curve_db(HEART_DB)),
        rules=dict(voice='a line starts when S passes its time; lines never overlap',
                   duck='while a line sounds, everything else is x0.35 (in ~0.1 s, back in ~0.5 s)',
                   breath='one breath every 60 / per_min seconds, a random file of the set chosen by the rate; x gain',
                   heart='one beat every 60 / bpm seconds while its gain is above zero, a random file',
                   events='2D; every file is stereo and carries its own place', cut='at cut_at (the white flash) every sound stops at once; silence to the end'),
        files=FILES)
    json.dump(J, open(os.path.join(OUT, 'layers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=None, separators=(',', ':'))
    return J


if __name__ == '__main__':
    if '--table' not in sys.argv: make_files()
    J = make_table()
    print('loops %d, events %d, lines %d, files %d' % (len(J['loops']), len(J['events']), len(J['voice']), len(J['files'])))
    for n, f in J['files'].items():
        if 'seam' in f: print('  %-13s %5.1f s  rms %6.1f dB  peak %.2f  seam %.2f' % (n, f['seconds'], f['rms_db'], f['peak'], f['seam']))
    mx = {}
    for n, f in J['files'].items():
        if n.startswith('breath_'): mx[n.split('_')[1]] = max(mx.get(n.split('_')[1], 0.0), f['seconds'])
    print('  longest breath: calm %.2f s (period >= %.2f), mid %.2f s (>= %.2f), heavy %.2f s (>= %.2f at 44 per minute)' % (
        mx['calm'], 60 / 19.0, mx['mid'], 60 / 29.0, mx['heavy'], 60 / 44.0))
