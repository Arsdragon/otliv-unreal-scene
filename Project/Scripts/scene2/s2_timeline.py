# Scene 2 "Priliv": the timeline of all 9 minutes. Pure Python (no Unreal):  python -I s2_timeline.py
# writes Project/Content/Scene2/Data/priliv.txt (channels) and priliv.bin (float32 rows, 20 per second).
# The game (Source/Scenes/PrilivStory.cpp) and the editor preview (s2_game.apply) read the same table:
#   T|tag  7  relative location (uu) + rotation quaternion      K|tag 1 uniform scale      H|tag 1 visible
#   P|name 1  scalar of MPC_Priliv      V|name 4 vector of MPC_Priliv      L|tag 4 light: intensity, r, g, b
#   X|bias exposure, X|fade black 0..1, X|white white flash 0..1, X|title 0..1, X|focus 0..1 (the look comes back to
#   the story), X|hold 1 = the body is held at the rail with the turn X|body (degrees from the camera), X|recap (the sky light is captured again when the number changes)
# Axes: the viewer looks along +X at the Earth, left is -Y, up is +Z. Celestial things are in km from the viewer
# (1 km = 100 uu, children of the actor Celestial that the game keeps at the camera). "az, el" = degrees to the right and up.
import math, os, struct, sys
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import s2_suit as SU

T0, TEND, DT = -4.0, 560.0, 0.05
KM = 100.0
R_EARTH, R_MOON, D_EARTH = 6371.0, 1737.4, 12370.0
E = (D_EARTH, 0.0, 0.0)
T_BREAK, T_HIT, T_SNAP, T_DEATH = 320.0, 410.0, 395.0, 537.0      # break-up, main impact, the tether breaks, the fragment


# ---------------------------------------------------------------- small maths
def dirv(az, el):
    a, e = math.radians(az), math.radians(el)
    return (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a):
    l = length(a) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)
def azel(v):
    v = norm(v)
    return math.degrees(math.atan2(v[1], v[0])), math.degrees(math.asin(max(-1.0, min(1.0, v[2]))))
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(a, b, x):
    if a == b: return 1.0 if x >= b else 0.0
    t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def lerpv(a, b, t): return tuple(lerp(a[i], b[i], t) for i in range(len(a)))
def keys(t, ks, ease=True):
    """piecewise curve through (time, value) keys, eased between them; value may be a number or a tuple"""
    if t <= ks[0][0]: return ks[0][1]
    for i in range(len(ks) - 1):
        a, b = ks[i], ks[i + 1]
        if t <= b[0]:
            k = smooth(a[0], b[0], t) if ease else (t - a[0]) / (b[0] - a[0])
            return lerpv(a[1], b[1], k) if isinstance(a[1], tuple) else lerp(a[1], b[1], k)
    return ks[-1][1]
def quat(pitch, yaw, roll):
    """the same as FRotator::Quaternion()"""
    p, y, r = (math.radians(v) * 0.5 for v in (pitch, yaw, roll))
    sp, sy, sr, cp, cy, cr = math.sin(p), math.sin(y), math.sin(r), math.cos(p), math.cos(y), math.cos(r)
    return (cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)
def qrot(q, v):
    """turn a vector by a quaternion (x, y, z, w), as FQuat::RotateVector"""
    u = (q[0], q[1], q[2])
    t = mul(cross(u, v), 2.0)
    return add(add(v, mul(t, q[3])), cross(u, t))
def earth_local(d):
    """a world direction -> the Earth's own axes. The Earth actor: yaw 30, then pitch 15 around the world Y (see s2_keys.kf)."""
    c, s = math.cos(math.radians(15)), math.sin(math.radians(15))
    x, y, z = c * d[0] + s * d[2], d[1], -s * d[0] + c * d[2]            # undo the pitch
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    return (c * x + s * y, -s * x + c * y, z)                             # undo the yaw
def pchip(t, ks):
    """monotone cubic through keys (time, value)"""
    n = len(ks)
    if t <= ks[0][0]: return ks[0][1]
    if t >= ks[-1][0]: return ks[-1][1] + (t - ks[-1][0]) * (ks[-1][1] - ks[-2][1]) / (ks[-1][0] - ks[-2][0])
    h = [ks[i + 1][0] - ks[i][0] for i in range(n - 1)]
    d = [(ks[i + 1][1] - ks[i][1]) / h[i] for i in range(n - 1)]
    m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if t <= ks[i + 1][0]:
            s = (t - ks[i][0]) / h[i]
            return ((2 * s ** 3 - 3 * s ** 2 + 1) * ks[i][1] + (s ** 3 - 2 * s ** 2 + s) * h[i] * m[i]
                    + (-2 * s ** 3 + 3 * s ** 2) * ks[i + 1][1] + (s ** 3 - s ** 2) * h[i] * m[i + 1])


# ---------------------------------------------------------------- the Sun and the straight path of the Moon
SUN = dirv(-128.0, 24.0)
ALPHA = 38.0
HIT_WANT = (-36.0, 8.0)            # the main impact: degrees to the left and up from the middle of the Earth's disc


def _hit_dir(az, el):
    v = dirv(180 + az, el)
    return (v[0], -v[1], v[2])


def _path():
    """The Moon flies along a straight line: from the Sun's side, 3500 km from the viewer at the nearest point, into the
    visible side of the Earth. The plane of the path holds the Sun's direction (the Moon covers the Sun). ALPHA = the angle
    between the Sun and the nearest point: at 57 degrees the eclipse is far away (9000 km) but the line strikes the middle
    of the Earth's disc; at 38 it strikes the left part (the column of ejecta rises over the limb) and the eclipse is
    close: 6000 -> 3500 km, ending just before the nearest point. The turn of the plane is fitted to the wanted impact."""
    e1 = norm(cross(SUN, (0, 0, 1))); e2 = cross(SUN, e1)
    a = math.radians(ALPHA)
    best = None
    for i in range(1440):
        f = math.radians(i * 0.25)
        w = add(mul(e1, math.cos(f)), mul(e2, math.sin(f)))
        C = add(mul(SUN, math.cos(a)), mul(w, math.sin(a)))
        u = add(mul(SUN, -math.sin(a)), mul(w, math.cos(a)))
        # where the line P = 3500 C + x u meets the Earth's surface
        oc = sub(mul(C, 3500.0), E)
        b, c = dot(oc, u), dot(oc, oc) - R_EARTH ** 2
        if b * b - c < 0: continue
        x = -b - math.sqrt(b * b - c)
        if x < 0: continue
        h = norm(sub(add(mul(C, 3500.0), mul(u, x)), E))
        err = math.degrees(math.acos(clamp(dot(h, _hit_dir(*HIT_WANT)), -1, 1)))
        if best is None or err < best[0]: best = (err, C, u, x, h)
    return best


_ERR, PC, PU, X_HIT, HIT = _path()
# distance along the line from the nearest point, km: 2:10 14 000 km away; 2:32 the Sun goes behind the Moon; 3:00 it comes out;
# 3:08 the nearest point, 3500 km; 4:30 fractures at 4500 km; 5:20 break-up at 5500 km; 6:50 the main body strikes
T_NEAR = 188.0
XKEYS = [(-4.0, -62000.0), (0.0, -60000.0), (130.0, -13555.0), (152.0, -4920.0), (180.0, -540.0), (T_NEAR, 0.0),
         (270.0, 2828.0), (T_BREAK, 4243.0), (T_HIT, X_HIT), (T_HIT + 60, X_HIT + 1200.0)]


def moon_pos(t):
    return add(mul(PC, 3500.0), mul(PU, pchip(t, XKEYS)))


# ---------------------------------------------------------------- the three main bodies, impacts
_S1 = norm(cross(PU, (0, 0, 1))); _S2 = cross(PU, _S1)
def moon_q(t):
    """the Moon turns slowly; after the break-up the pieces keep the turn it had"""
    t = min(t, T_BREAK)
    return quat(8.0, azel(moon_pos(t))[0] + 200.0 + t * 0.35, -12.0)


def _spread():
    """centres of mass of the pieces in radii of the Moon (Models/export/moon_break/manifest.json: 3 bodies and 33 pieces;
    without it the blocks of stage A), in Unreal's axes"""
    import json
    d = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'Models', 'export'))
    f = os.path.join(d, 'moon_break', 'manifest.json')
    if os.path.exists(f): sp = {b['name']: b['cen'] for b in json.load(open(f, encoding='utf-8'))['bodies']}
    else: sp = json.load(open(os.path.join(d, '_stageA', 'manifest.json'), encoding='utf-8'))['files']['moon_break.glb']['spread']
    return {k: (v[0], -v[1], v[2]) for k, v in sp.items()}


SPREAD = _spread()
Q_BREAK = moon_q(T_BREAK)
# the main bodies: when and where they strike (degrees left/right and up/down from the middle of the Earth's disc)
BODIES = [('moon_main_01', T_HIT, None), ('moon_main_02', T_HIT + 34.0, (-54.0, -6.0)), ('moon_main_03', T_HIT + 72.0, (-14.0, 30.0))]
CHUNKS = sorted(k for k in SPREAD if k.startswith('moon_chunk'))


def _com(name):
    return qrot(Q_BREAK, mul(SPREAD[name], R_MOON))        # from the Moon's centre to the centre of mass of the piece, km


def body_pos(i, t):
    """where the pivot of the main body is (its centre of mass flies straight to the place of its impact)"""
    name, te, hit = BODIES[i]
    start = add(moon_pos(T_BREAK), _com(name))
    end = add(E, mul(HIT if hit is None else _hit_dir(*hit), R_EARTH))
    k = clamp((t - T_BREAK) / (te - T_BREAK)) ** 1.2
    return sub(lerpv(start, end, k), _com(name))


def chunk_pos(j, t):
    name = CHUNKS[j]
    tau = max(0.0, t - T_BREAK)
    h = (math.sin(j * 12.9898) * 43758.5453) % 1.0
    return add(moon_pos(t), add(mul(norm(_com(name)), (9.0 + 15.0 * h) * tau), mul(PU, (-4.0 + 26.0 * ((h * 7.3) % 1.0)) * tau)))


BODY_END = [b[1] for b in BODIES]
# small impacts on the visible side: time, degrees to the left/right and up/down from the middle of the disc
IMPACTS = [(342, -30, 2), (350, -44, 14), (356, -20, -12), (363, -38, -4), (371, -12, 10), (379, -50, 4), (388, -26, 20), (396, -6, -22),
           (428, -40, -18), (436, 4, 24), (446, -14, -30), (462, 16, 6), (478, -2, 36), (495, 26, -14), (512, 10, -4)]
def _to_azel(h):
    return math.degrees(math.atan2(-h[1], h[0])) - 180.0, math.degrees(math.asin(clamp(h[2], -1, 1)))


IMPACTS += [(BODIES[1][1],) + BODIES[1][2], (BODIES[2][1],) + BODIES[2][2]]      # the other two bodies strike too
CHAPTERS = [(0, 'dark'), (12, 'the filter goes up'), (25, 'the Earth'), (50, 'station'), (130, 'the Moon behind'), (150, 'eclipse'), (180, 'the pass'), (220, 'tides'), (270, 'fractures'),
            (320, 'break-up'), (370, 'debris reach us'), (395, 'tether broken'), (410, 'main impact'), (470, 'alone'), (515, 'the fragment'),
            (537, 'death'), (545, 'title'), (558, 'story-end')]
WARM = [20.0, 162.0, 205.0, 300.0, 335.0, 372.0, 412.0, 425.0, 500.0, 536.0]          # states shown under the black screen before 0:00
HERO_DIR = dirv(38.0, 20.0)        # the last fragment comes from there: right of the Earth, lit by the Sun behind the viewer


# ---------------------------------------------------------------- the viewer: where the body looks, where it is
def front(age):
    """radius of the front of the main impact, radians from the point of the impact: the edge of the side we see (1.35)
    is reached a minute after the impact, then it goes on slowly round the planet"""
    if age <= 60.0: return 1.35 * (max(age, 0.0) / 60.0) ** 0.85
    return 1.35 + 0.55 * (1.0 - math.exp(-(age - 60.0) / 40.0))


def station_ypr(t):
    """the station's own turn (pitch, yaw, roll): pulled by the tide, then broken off"""
    sway = smooth(200, 215, t) * (1 - smooth(300, 330, t))
    tb = max(0.0, t - 386.0)
    return (0.5 * sway * math.sin(t * 0.8) + 1.4 * tb, 0.3 * sway * math.sin(t * 0.5) + 2.3 * tb, 0.6 * sway * math.sin(t * 0.6 + 1.0) + 0.9 * tb)


def station_pos(t):
    tb = max(0.0, t - 386.0)
    return (22.0 * tb + 0.4 * tb * tb, -6.0 * tb, -9.0 * tb)


# The user's fix of 2026-12-01 (SCENE2.md) and the director's notes on draft4: until the tether breaks the right glove holds
# the rail. From 2:10 the body turns with the story camera to face the Moon (the Moon in the middle of the visor, the head
# about 0), pivoting round the right fist, which slides 60 cm along the rail away from the relay block; at 3:58 it is back.
GRIP_R = (56.0, 25.37, -23.5)        # the right fist on the rail in the body's axes (Unreal: forward, right, up), cm


HOOK0 = (56.0, 46.5, -31.0)          # the hook of the carabiner on the ring at rest, station's frame (cm, from the game's log)
RING0 = (61.4, 46.5, -28.9)          # the tether ring of mayak_relay (0.45, -0.148, 6.112 m) in the station's frame, cm
# sparks of the small debris striking the truss, 6:12-6:34: second, place in the station's frame (cm)
SPARKS = [(372.5, (70.0, -30.0, -22.0)), (374.3, (95.0, -10.0, -30.0)), (376.8, (60.0, -45.0, -24.0)), (378.2, (80.0, 55.0, -25.0)),
          (380.5, (110.0, 80.0, -40.0)), (382.1, (65.0, 40.0, -15.0)), (384.6, (90.0, 65.0, -30.0)), (387.0, (75.0, 30.0, -24.0)),
          (389.4, (75.0, -5.0, -24.0)), (392.2, (100.0, 10.0, -35.0))]     # along the rail and the relay block, where the camera looks
def _meteors(seed=11):
    import random
    rnd = random.Random(seed); out = []; t = 322.0
    while t < 408.0:
        out.append((t, rnd.uniform(-55.0, 40.0), rnd.uniform(-32.0, 32.0))); t += rnd.uniform(0.35, 0.75)
    return out
METEORS = _meteors()                 # (the end second, degrees left/right and up/down from the middle of the disc)


def turn_w(t):
    return smooth(129.0, 131.0, t) * (1.0 - smooth(232.0, 238.0, t))


def body_turn(t):
    """the body's turn at the rail (yaw, pitch), degrees from facing the Earth"""
    w = turn_w(t)
    if w <= 0.0: return 0.0, 0.0
    p, y, r = cam_ypr(t)
    return y * w, p * w


def slide(t):
    return keys(t, [(130, 0.0), (133, -60.0), (232, -60.0), (238, 0.0)])      # the fist slides left first: the eye keeps off the block


def eye_at_rail(t):
    """the eye while the hands hold the rail: carried by the station, swung round the right fist when the body turns"""
    b, c = body_turn(t)
    g = (GRIP_R[0], GRIP_R[1] + slide(t), GRIP_R[2])
    e = sub(g, qrot(quat(c, b, 0.0), GRIP_R))
    return add(station_pos(t), qrot(quat(*station_ypr(t)), e))


def rail_in_body(t):
    """the rail's direction in the viewer's axes of the models chat (None while the body faces the Earth)"""
    b, c = body_turn(t)
    if abs(b) < 0.01 and abs(c) < 0.01: return None
    q = quat(c, b, 0.0)
    d = qrot((-q[0], -q[1], -q[2], q[3]), (0.0, 1.0, 0.0))
    return (-d[1], -d[0], d[2])


# the boulders: closest at tc (s), miss km, size m, the side they pass on (azimuth, elevation), km/s along the swarm
BOULDERS = [(330.0, 9.0, 2200.0, -30.0, 12.0, 1.2), (345.0, 6.0, 900.0, 25.0, -8.0, 1.5), (380.0, 1.5, 350.0, -15.0, 4.0, 1.0),
            (360.0, 3.0, 120.0, 40.0, 10.0, 2.0), (372.0, 0.8, 30.0, -40.0, -6.0, 1.5)]


def hero_dist(th):
    """cm from the viewer, th seconds before the end: 600 m/s from afar; the last second it looms slowly and fills the frame
    (its centre from 33 m at 0.7 s to 26 m: the rock is 40 m, its near face comes to 6 m and covers all), so its relief and
    fracture are seen before the white flash (the director, 2026-12-02)"""
    if th >= 20.0: return 2500.0 + 6.0e4 * th
    ks = [(0.0, 2600.0), (0.3, 2800.0), (0.7, 3300.0), (1.0, 5000.0), (2.0, 16000.0), (6.0, 300000.0), (20.0, 1202500.0)]
    for (a0, d0), (a1, d1) in zip(ks, ks[1:]):
        if th <= a1:
            k = (max(th, 0.0) - a0) / (a1 - a0)
            return math.exp(math.log(d0) + (math.log(d1) - math.log(d0)) * k)
    return 2500.0 + 6.0e4 * th


def cam_pos(t):
    if t < T_SNAP: return eye_at_rail(t)
    tau = t - T_SNAP
    k = 25.0 * (1 - math.exp(-tau / 25.0)) * 0.7 + tau * 0.3            # thrown off, then a slow drift
    return add(eye_at_rail(T_SNAP), (-190.0 * k, 60.0 * k, 85.0 * k))   # cm


def cam_ypr(t):
    maz, mel = azel(moon_pos(t))
    haz, hel = azel(HERO_DIR)
    base = keys(t, [(0, (0.0, 0.0, 0.0)), (50, (0.0, 0.0, 0.0)), (58, (-3.0, 5.0, 0.0)), (100, (-3.0, -3.0, 0.0)), (108, (0.0, 14.0, 0.0)),
                    (119, (0.0, 16.0, 0.0)), (128, (0.0, 0.0, 0.0)), (130, (0.0, 0.0, 0.0)), (137, (0.0, -100.0, 0.0)), (215, (0.0, -60.0, 0.0)),
                    (236, (0.0, -26.0, 0.0)), (300, (0.0, -22.0, 0.0)), (372, (0.0, -17.0, 0.0)), (377, (-5.0, 38.0, 0.0)), (385, (-5.0, 40.0, 0.0)),
                    (391, (-10.0, 22.0, 0.0)), (393, (-38.0, 10.0, 0.0)), (T_SNAP, (-40.0, 8.0, 0.0)),     # from 6:33 down to the chest and the tether
                    (408, (-1.0, -388.0, 0.0)), (505, (-1.0, -384.0, 0.0)),
                    (517, (hel, haz - 360.0, 0.0)), (TEND, (hel, haz - 360.0, 0.0))])
    track = keys(t, [(130, 0.0), (137, 1.0), (212, 1.0), (236, 0.0)])     # 1 = the body follows the Moon
    pitch = lerp(base[0], mel * 0.85 - 1.0, track)
    yaw = lerp(base[1], maz + 4.0, track)
    roll = 0.0
    if T_SNAP < t < 410:                       # the spin after the tether breaks, damped by the suit
        k = math.sin(math.pi * (t - T_SNAP) / (410 - T_SNAP))
        roll = 28.0 * k * math.sin((t - T_SNAP) * 1.7); pitch += 16.0 * k * math.sin((t - T_SNAP) * 1.1 + 1.0)
    if t >= 410: roll = 3.0 * math.sin((t - 410) * 0.05)
    pitch += 0.5 * math.sin(t * 0.9) + 0.3 * math.sin(t * 0.37)          # breathing
    yaw += 0.4 * math.sin(t * 0.23)
    return pitch, yaw, roll


# ---------------------------------------------------------------- everything at the moment t
def eclipse(t):
    """share of the Sun's disc that the Moon leaves open, 0..1"""
    p = moon_pos(t)
    sep = math.degrees(math.acos(clamp(dot(norm(p), SUN), -1, 1)))
    rm = math.degrees(math.asin(min(1.0, R_MOON / length(p))))
    return smooth(rm - 0.267, rm + 0.267, sep) if t < T_BREAK else 1.0


def state(t):
    s = {}
    mp = moon_pos(t)
    whole = t < T_BREAK
    ecl = eclipse(t)
    dusty = smooth(T_BREAK, 370, t)                     # the dust halo covers the Sun
    after = smooth(T_HIT, T_HIT + 120, t)
    age = t - T_HIT
    # ---- the Moon, the bodies, the swarm, the dust, the column
    s['T|Moon'] = mul(mp, KM) + moon_q(t)
    s['H|Moon'] = (1.0 if whole else 0.0,)
    for i in range(3):
        s['T|Body%d' % i] = mul(body_pos(i, t), KM) + Q_BREAK
        s['H|Body%d' % i] = (1.0 if (not whole and t < BODY_END[i]) else 0.0,)
    for j, name in enumerate(CHUNKS):
        cp = chunk_pos(j, t)
        s['T|Chunk%02d' % (j + 1)] = mul(cp, KM) + Q_BREAK
        s['H|Chunk%02d' % (j + 1)] = (1.0 if (not whole and length(sub(add(cp, _com(name)), E)) > R_EARTH + 150.0) else 0.0,)
    s['T|SwarmHost'] = mul(mp, KM) + quat(0, 0, 0)
    s['T|DustHost'] = mul(mp, KM) + quat(0, 0, 0)
    s['K|DustHost'] = (0.30 + 0.70 * (1 - math.exp(-max(0.0, t - T_BREAK) / 40.0)),)
    s['H|DustHost'] = (1.0 if (t >= T_BREAK - 1.5 and t < T_HIT + 25) else 0.0,)
    s['K|Plume'] = (max(1.0, 3600.0 * (1 - math.exp(-max(0.0, age - 1.0) / 35.0))),)
    s['H|Plume'] = (1.0 if age > 1.5 else 0.0,)
    # ---- parameters of the materials
    s['V|SunDir'] = SUN + (0.0,)
    s['V|EarthRel'] = E + (R_EARTH,)
    s['V|MoonRel'] = mp + (R_MOON if whole else 1.0,)
    sun = keys(t, [(T_BREAK, (1.0, 0.97, 0.92, 1.6)), (370, (1.0, 0.86, 0.66, 1.3)), (T_HIT, (1.0, 0.88, 0.76, 1.15)), (520, (1.0, 0.84, 0.70, 0.95))])
    s['V|SunColor'] = sun
    de = length(sub(mp, E))
    shine = 1.6 * 0.3 * min(1.0, R_EARTH / de) ** 2 * (1.0 - 0.6 * after)
    s['V|EarthShine'] = lerpv((0.50, 0.70, 1.0), (1.0, 0.5, 0.3), after) + (min(0.60, shine * 2.2) * lerp(0.42, 1.0, eclipse(t)),)
    # a little stronger than honest: the night side must read; in the eclipse the disc stays dark as on the approved frame
    s['P|Stars'] = (keys(t, [(130, 0.3), (140, 0.45), (152, 0.7), (180, 0.7), (192, 0.3), (470, 0.3), (510, 0.5)]),)
    s['P|CityLights'] = (0.35,)
    s['P|Eclipse'] = (1.0,)
    s['P|Corona'] = (lerp(0.35, 1.0, ecl),)
    s['P|RimGlow'] = (4.5 * (1.0 - ecl),)
    s['P|CrackWidth'] = (0.60 * smooth(270, T_BREAK, t),)
    s['P|CrackGlow'] = (0.45 * smooth(275, T_BREAK, t),)        # dull, dark red
    s['P|GlobalDust'] = (keys(t, [(T_BREAK, 0.0), (370, 0.10), (T_HIT, 0.2), (520, 0.55)]),)
    s['P|SwarmT'] = (t - T_BREAK,)
    s['P|StoryTime'] = (t,)
    # ---- impacts
    if age >= 0:
        s['V|ImpactDir'] = earth_local(HIT) + (age,)
        s['V|ImpactA'] = (front(age), math.exp(-age / 2.2), min(1.0, age / 3.0), min(1.0, age / 6.0))
    else:
        s['V|ImpactDir'] = earth_local(HIT) + (-1.0,); s['V|ImpactA'] = (0.0, 0.0, 0.0, 0.0)
    slot = [(1.0, 0.0, 0.0, -100.0)] * 8                 # far below -4: the shader skips an empty slot at once
    for i, (ti, az, el) in enumerate(IMPACTS):           # from 4 s before: the fire trail of the fragment comes in first
        if t >= ti - 4.0: slot[i % 8] = earth_local(_hit_dir(az, el)) + (t - ti,)
    s['P|Tide'] = (keys(t, [(215, 0.0), (228, 1.0), (262, 1.0), (275, 0.0)]),)
    sp = [None] * 6                                   # ten strikes on six flashes
    for j, (ts, p0) in enumerate(SPARKS):
        if 0.0 <= t - ts < 0.8: sp[j % 6] = (t - ts, p0)
    for i in range(6):
        a, p0 = sp[i] if sp[i] else (1.0, (0.0, 0.0, -500.0))
        s['T|Spark%d' % i] = p0 + (0.0, 0.0, 0.0, 1.0)
        s['K|Spark%d' % i] = (0.10 * math.exp(-a / 0.15) + 0.001,)
        s['H|Spark%d' % i] = (1.0 if sp[i] else 0.0,)
    met = [(1.0, 0.0, 0.0, -100.0)] * 8               # the fire trails: 5-8 at once on the disc, 5:20-6:50
    for j, (tj, az, el) in enumerate(METEORS):
        if -3.0 <= t - tj <= 0.6: met[j % 8] = earth_local(_hit_dir(az, el)) + (t - tj,)
    for i in range(8): s['V|Met%d' % i] = met[i]
    # the sun filter of the helmet: down (0) at the start, it rises to -75 in 0:14-0:25 (manifest: rotation round X at (0, 0.06, 0))
    fa = math.radians(keys(t, [(0, 0.0), (14.0, 0.0), (25.0, -75.0)]))
    s['T|S_sf_filter'] = (0.0, -6.0, 0.0, -math.sin(fa / 2.0), 0.0, 0.0, math.cos(fa / 2.0))
    for i in range(8): s['V|Imp%d' % i] = slot[i]
    # ---- light on the station, exposure, the screen
    near = 5.0 * ecl * lerp(1.0, 0.55, dusty) * (1.0 - 0.3 * after)
    s['L|SunLight'] = (near,) + sun[:3]
    s['L|EarthLight'] = (lerp(0.45, 0.9, smooth(T_HIT, T_HIT + 30, t)),) + lerpv((0.45, 0.62, 1.0), (1.0, 0.42, 0.20), smooth(T_HIT, T_HIT + 40, t))
    look_back = keys(t, [(130, 0.0), (137, 0.5), (150, 0.5), (180, 0.5), (190, 0.0)])     # away from the Earth the eye opens up
    bias = look_back + 1.5 * (1.0 - ecl) + 0.1 * dusty
    bias += -2.2 * math.exp(-max(0.0, age) / 1.8) * (1.0 if age >= -0.2 else 0.0) - 0.15 * (1.0 if age > 0 else 0.0)    # the visor darkens
    s['X|bias'] = (bias,)
    fade = keys(t, [(0, 1.0), (11.5, 1.0), (14.5, 0.0)]) if t < 60 else (1.0 if t >= T_DEATH + 0.35 else 0.0)
    s['X|fade'] = (fade,)
    white = math.exp(-max(0.0, age) / 0.7) * 0.9 if 0 <= age < 6 else 0.0
    if T_DEATH - 0.05 <= t < T_DEATH + 0.35: white = 1.0
    s['X|white'] = (white,)
    s['X|title'] = (smooth(545, 546.5, t) * (1 - smooth(555, 556.5, t)),)
    s['X|focus'] = (max(keys(t, [(129, 0.0), (130, 1.0), (140, 1.0), (141, 0.0)], False), keys(t, [(407, 0.0), (408, 1.0), (417, 1.0), (418, 0.0)], False),
                        keys(t, [(515, 0.0), (517, 1.0), (TEND, 1.0)], False)),)
    s['X|recap'] = (float(sum(1 for k in (2, 140, 154, 182, 200, 330, 372, 412, 430, 480) if t >= k)),)
    # ---- the viewer
    p, y, r = cam_ypr(t)
    s['T|CAM'] = cam_pos(t) + quat(p, y, r)
    # ---- the station: pulled by the tide, then broken
    s['T|StationRoot'] = station_pos(t) + quat(*station_ypr(t))
    # the suit: both hands on the rail while the body faces the Earth, free pose when it is turned away or flies free
    on_rail = t < T_SNAP
    bt, ct = body_turn(t)
    s['H|SuitP1'] = (1.0,); s['H|SuitP2'] = (0.0,); s['H|SuitP3'] = (0.0,)      # one suit, its arms part by part (s2_suit.py)
    # the tether (SCENE2.md): from the reel on the chest (or the left fist, while the body is turned) to the ring at the rail
    wl = smooth(5.0, 14.0, abs(bt))
    if t < T_SNAP: wl = max(wl, smooth(391.0, 392.5, t))         # 6:31-6:35: the left fist takes the tether, high in the frame, till it breaks
    qb = quat(ct, bt, 0.0)
    e = sub((GRIP_R[0], GRIP_R[1] + slide(t), GRIP_R[2]), qrot(qb, GRIP_R))          # the eye in the station's frame
    rb = qrot((-qb[0], -qb[1], -qb[2], qb[3]), sub(RING0, e))                       # the ring in the body's axes (cm)
    ring_v = (-rb[1] / 100.0, -rb[0] / 100.0, rb[2] / 100.0)                         # ... in the viewer's axes of the models chat (m)
    P, show = SU.pose(rail_in_body(t), wl, smooth(T_SNAP, T_SNAP + 0.5, t), SU.v_sub(ring_v, SU.HOLD_L) if wl > 0.0 else None)
    s.update(SU.channels(P, show))
    gp = SU.v_add(SU.REEL_OUT, SU.v_mul(SU.v_sub(SU.HOLD_L, SU.REEL_OUT), wl))      # where the tether leaves the body
    s['T|TetherGrip'] = SU.to_unreal(gp) + (0.0, 0.0, 0.0, 1.0)
    # the carabiner is clipped again on the rail in front of the turned body (as one moves along a rail in a real EVA), so the
    # tether runs from the chest through the left fist down to the rail in the frame; at 3:58 it goes back to the ring
    ck = smooth(130.5, 133.0, t) * (1.0 - smooth(232.0, 236.0, t))
    s['T|CaraPivot'] = lerpv(HOOK0, (56.0, GRIP_R[1] + slide(t) + 30.0, -27.0), ck) + (0.0, 0.0, 0.0, 1.0)
    dist = SU.v_len(SU.v_sub(ring_v, gp)) * 100.0
    slack = keys(t, [(160, 1.35), (176, 1.03), (214, 1.03), (230, 1.35), (385, 1.35), (393, 1.01)])            # taut in the pass of the Moon (3:00): almost straight; fully taut the cable solver cost two thirds of the frame rate
    s['X|tether'] = (dist * slack + 15.0 if on_rail else 0.0,)
    # while the hands hold the rail the body stays with the station: its turn against the camera's own turn (degrees)
    s['X|hold'] = (1.0 if on_rail else 0.0,)
    sy = station_ypr(t)
    s['X|body'] = (-(y - bt - sy[1]) if on_rail else 0.0,)      # minus the head's own turn inside the helmet
    s['X|bodyp'] = (-(p - ct - sy[0]) if on_rail else 0.0,)
    tw = max(0.0, t - 380.0)                         # the solar wing on the right is torn off: its way from where it was mounted
    s['T|WingR'] = (55.0 * tw, 140.0 * tw, 38.0 * tw) + quat(4.0 * tw, 7.0 * tw, 11.0 * tw)
    td = max(0.0, t - 384.0)
    s['T|DebrisRoot'] = (40.0 * td, -10.0 * td, 6.0 * td) + quat(0.8 * td, 1.1 * td, 0.5 * td)
    s['K|DebrisRoot'] = (0.08 + 0.92 * (1 - math.exp(-td / 9.0)),)
    s['H|DebrisRoot'] = (1.0 if t >= 384.0 else 0.0,)
    md = norm(mp)
    for i, (p0, k) in enumerate((((95.0, -30.0, -52.0), 1.0), ((120.0, 40.0, -58.0), 0.7), ((70.0, 55.0, -60.0), 1.3))):     # loose things float to the Moon
        tl = max(0.0, t - 204.0 - 6.0 * i)
        d = 0.5 * 1.1 * k * tl * tl if tl < 20 else 0.5 * 1.1 * k * 400 + 1.1 * k * 20 * (tl - 20)
        s['T|Loose%d' % i] = add(p0, mul(md, d)) + quat(7.0 * tl * k, 5.0 * tl, 3.0 * tl * k)
    # ---- the last fragment: 40 m, 600 m/s against us, straight at the viewer
    th = T_DEATH - t
    cp = cam_pos(T_DEATH)
    hp = mul(HERO_DIR, hero_dist(th))
    s['T|Hero'] = add(cp, hp) + quat(40.0 * t, 23.0 * t, 31.0 * t)
    # far away it is drawn not smaller than a glint of 4-8 pixels, so it is a point for the first seconds and grows in the last five
    s['K|Hero'] = (max(1.0, 0.003 * length(hp) / 3200.0),)
    s['H|Hero'] = (1.0 if 0.0 < th < 20.0 else 0.0,)
    # ---- five boulders of the break-up (moon_frags, mid and small) pass by in 5:20-6:50, one close to the station at 6:20.
    # They fly in the near layer (cm), so they stay nearer than 11 km: farther the sky layer would cover them wrongly.
    dv = norm(sub(E, moon_pos(T_BREAK)))
    for i, (tc, miss, size, az, el, v) in enumerate(BOULDERS):
        side = norm(sub(dirv(az, el), mul(dv, dot(dirv(az, el), dv))))
        pos = add(cam_pos(min(tc, T_SNAP)), add(mul(side, miss * 1.0e5), mul(dv, v * 1.0e5 * (t - tc))))
        s['T|Boulder%d' % i] = pos + quat(9.0 * t / (1 + i), 13.0 * t / (1 + 0.5 * i), 7.0 * t)
        s['K|Boulder%d' % i] = (size,)                       # the meshes are brought to 1 m (s2_models.boulders)
        s['H|Boulder%d' % i] = (1.0 if T_BREAK < t < T_HIT and length(sub(pos, cam_pos(t))) < 1.1e6 else 0.0,)
    return s


WARM_END = 11.0                    # the black screen of the opening: the shaders are warmed up to this second, then one second of rest


def row_state(t):
    """under the black screen of the opening the scene shows, one after another, the states of its later moments, and the
    camera turns a full circle in each of them: every mesh and material is drawn once before the viewer sees anything"""
    if t >= WARM_END: return state(t)
    k = (t - T0) / (WARM_END - T0) * len(WARM); i = min(len(WARM) - 1, int(k)); u = k - int(k)
    s = state(WARM[i])
    s['T|CAM'] = s['T|CAM'][:3] + quat(35.0 * math.sin(4.0 * math.pi * u), 360.0 * u, 0.0)
    s['X|hold'] = (0.0,); s['X|body'] = (0.0,); s['X|bodyp'] = (0.0,)
    s['X|fade'] = (1.0,); s['X|white'] = (0.0,); s['X|title'] = (0.0,); s['X|focus'] = (0.0,); s['X|recap'] = (0.0,)
    s['P|StoryTime'] = (t,)
    return s


def export(out=None):
    out = out or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Content', 'Scene2', 'Data'))
    os.makedirs(out, exist_ok=True)
    names = sorted(state(0.0).keys())
    n = int(round((TEND - T0) / DT)) + 1
    cols = sum(len(state(0.0)[k]) for k in names)
    last = {}
    with open(os.path.join(out, 'priliv.bin'), 'wb') as f:
        for i in range(n):
            s = row_state(T0 + i * DT)
            row = []
            for k in names:
                v = list(s[k])
                if k[0] == 'T':               # keep the quaternions on one side, so the game can blend the rows
                    q = v[3:]
                    if k in last and sum(a * b for a, b in zip(q, last[k])) < 0: q = [-a for a in q]
                    last[k] = q; v = v[:3] + q
                row += v
            f.write(struct.pack('<%df' % cols, *row))
    with open(os.path.join(out, 'priliv.txt'), 'w', encoding='ascii') as f:
        f.write('%d %d %g %g\n' % (n, cols, DT, T0))
        for k in names: f.write('%s %d\n' % (k, len(state(0.0)[k])))
        for t, nm in CHAPTERS: f.write('C|%s %g\n' % (nm.replace(' ', '_'), t))
    return n, cols, len(names)


if __name__ == '__main__':
    print('path: fit %.1f deg, impact %.0f km from the viewer, x %.0f km, seen at az %.1f el %.1f' % ((_ERR, length(add(mul(PC, 3500.0), mul(PU, X_HIT))), X_HIT) + azel(add(mul(PC, 3500.0), mul(PU, X_HIT)))))
    print('nearest point: az %.1f el %.1f; bodies end at' % azel(PC), ['%.0f' % b for b in BODY_END])
    for t in (130, 140, 152, 166, 180, 188, 205, 232, 270, 320, 370, 409):
        p = moon_pos(t); az, el = azel(p)
        print('  %3d s: %6.0f km, %4.1f deg across, az %6.1f el %5.1f, Sun open %.2f, from the Earth %5.0f km' % (t, length(p), 2 * math.degrees(math.asin(R_MOON / length(p))), az, el, eclipse(t), length(sub(p, E))))
    if 'noexport' not in sys.argv: print('table: rows %d, columns %d, channels %d' % export())
