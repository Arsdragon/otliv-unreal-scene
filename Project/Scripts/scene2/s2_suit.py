# Scene 2: the arms and legs of the suit, part by part, for the story table (channels T|S_<part>, H|S_<hand>).
# The user's fix of 2026-12-01 and the director's notes on draft4: until the tether breaks the right glove holds the rail,
# its fist turned along the bar; the arm reaches it by a two-bone IK (shoulder - elbow - wrist, suit_fp joints_m).
# The left glove holds the rail while the body faces the Earth, and goes down out of the frame while the body is turned
# to the Moon. Every change of grip moves the arm in about half a second. After the tether breaks: the free pose p3.
# Maths in the viewer's axes of the models chat (Blender: forward -Y, left +X, up +Z, metres); the channels are relative to
# the root of suit_fp in Unreal: location (x, -y, z) * 100, quaternion mirrored in y: (w, x, y, z) -> (-x, y, -z, w).
import json, math, os

_M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'Models', 'export', 'suit_fp', 'manifest.json'), encoding='utf-8'))
P1, P3 = _M['poses']['p1']['parts'], _M['poses']['p3']['parts']
UA, FA = _M['joints_m']['upper_arm'], _M['joints_m']['forearm']
PARTS = ['sf_uparm_L', 'sf_forearm_L', 'sf_hand_grip_L', 'sf_hand_free_L', 'sf_uparm_R', 'sf_forearm_R', 'sf_hand_grip_R', 'sf_hand_free_R',
         'sf_thigh_L', 'sf_shin_L', 'sf_thigh_R', 'sf_shin_R']
HANDS = ['sf_hand_grip_L', 'sf_hand_free_L', 'sf_hand_grip_R', 'sf_hand_free_R']
RAIL_Y, RAIL_Z = -0.560, -0.235            # the rail's axis in pose p1, from the eye (manifest notes)


def v_add(a, b): return tuple(x + y for x, y in zip(a, b))
def v_sub(a, b): return tuple(x - y for x, y in zip(a, b))
def v_mul(a, k): return tuple(x * k for x in a)
def v_dot(a, b): return sum(x * y for x, y in zip(a, b))
def v_len(a): return math.sqrt(v_dot(a, a))
def v_norm(a): l = v_len(a) or 1e-9; return v_mul(a, 1.0 / l)
def v_cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def q_mul(a, b):                       # (w, x, y, z)
    w1, x1, y1, z1 = a; w2, x2, y2, z2 = b
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)
def q_rot(q, v):
    w, x, y, z = q; u = (x, y, z)
    t = v_mul(v_cross(u, v), 2.0)
    return v_add(v_add(v, v_mul(t, w)), v_cross(u, t))
def q_between(a, b):
    """the shortest turn taking the direction a to the direction b"""
    a, b = v_norm(a), v_norm(b); c = v_cross(a, b); d = v_dot(a, b)
    if d < -0.9999: return (0.0, 0.0, 0.0, 1.0)
    q = (1.0 + d, c[0], c[1], c[2]); l = math.sqrt(sum(x * x for x in q)); return tuple(x / l for x in q)
def q_slerp(a, b, k):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0: b = tuple(-x for x in b); d = -d
    if d > 0.9995: q = tuple(x + (y - x) * k for x, y in zip(a, b))
    else:
        th = math.acos(d); s = math.sin(th)
        q = tuple(x * math.sin((1 - k) * th) / s + y * math.sin(k * th) / s for x, y in zip(a, b))
    l = math.sqrt(sum(x * x for x in q)); return tuple(x / l for x in q)


def _arm(side, wrist, pole, q_hand_extra):
    """two-bone IK: the shoulder stays, the wrist goes to `wrist`, the elbow bends towards `pole`.
    Returns {part: (loc, quat)} for the upper arm, the forearm and both hands of the side"""
    up, fo, hg, hf = 'sf_uparm_' + side, 'sf_forearm_' + side, 'sf_hand_grip_' + side, 'sf_hand_free_' + side
    S, E0, W0 = tuple(P1[up]['loc']), tuple(P1[fo]['loc']), tuple(P1[hg]['loc'])
    d = v_sub(wrist, S); dl = min(v_len(d), UA + FA - 0.005)
    u = v_norm(d); wrist = v_add(S, v_mul(u, dl))
    pv = v_sub(pole, S); pv = v_norm(v_sub(pv, v_mul(u, v_dot(pv, u))))
    ca = max(-1.0, min(1.0, (UA * UA + dl * dl - FA * FA) / (2.0 * UA * dl)))
    E = v_add(S, v_add(v_mul(u, UA * ca), v_mul(pv, UA * math.sqrt(1.0 - ca * ca))))
    qu = q_mul(q_between(v_sub(E0, S), v_sub(E, S)), tuple(P1[up]['quat']))
    qf = q_mul(q_between(v_sub(W0, E0), v_sub(wrist, E)), tuple(P1[fo]['quat']))     # the shortest turn of its own: no twist from the upper arm
    qh = q_mul(q_hand_extra, tuple(P1[hg]['quat']))
    return {up: (S, qu), fo: (E, qf), hg: (wrist, qh), hf: (wrist, qh)}


def _grip(side, bar_dir):
    """the fist on the rail: the rail passes where it does in p1, its direction (viewer's axes) may be turned"""
    W0 = tuple(P1['sf_hand_grip_' + side]['loc'])
    G = (W0[0], RAIL_Y, RAIL_Z)
    b = v_norm(bar_dir)
    if b[0] < 0: b = v_mul(b, -1.0)                  # a fist on a bar is the same turned by 180 degrees: the shorter turn
    qb = q_between((1.0, 0.0, 0.0), b)
    wrist = v_add(G, q_rot(qb, v_sub(W0, G)))
    E0 = tuple(P1['sf_forearm_' + side]['loc'])
    return _arm(side, wrist, v_add(E0, (0.0, 0.05, -0.05)), qb)


HOLD_L = (0.16, -0.46, -0.18)        # the left fist on the tether in front of the chest, low in the frame on the left: the arm almost straight
REEL = (-0.178, -0.218, -0.454)       # the tether reel on the chest block (manifest marker tether_out)
REEL_OUT = (-0.178, -0.298, -0.414)   # where the tether leaves it: 9 cm off, so the two cables never collapse into a point (NaN)


def _hold(side, point, along):
    """the fist round the tether at `point`, the tether running `along`"""
    W0 = tuple(P1['sf_hand_grip_' + side]['loc'])
    G0 = (W0[0], RAIL_Y, RAIL_Z)
    b = v_norm(along)
    if b[0] < 0: b = v_mul(b, -1.0)
    qb = q_between((1.0, 0.0, 0.0), b)
    wrist = v_add(point, q_rot(qb, v_sub(W0, G0)))
    E0 = tuple(P1['sf_forearm_' + side]['loc'])
    S = tuple(P1['sf_uparm_' + side]['loc'])
    sx = 1.0 if side == 'L' else -1.0
    return _arm(side, wrist, v_add(S, (0.25 * sx, 0.02, -0.30)), (1.0, 0.0, 0.0, 0.0))   # the elbow out and down; the fist as on the rail (a turn along the tether curled the arm)


def _low(side):
    """the arm down along the body, the hand relaxed below the frame"""
    sx = 1.0 if side == 'L' else -1.0
    out = _arm(side, (0.30 * sx, -0.06, -0.64), (0.45 * sx, 0.05, -0.42), (1.0, 0.0, 0.0, 0.0))
    up, fo, hg = 'sf_uparm_' + side, 'sf_forearm_' + side, 'sf_hand_grip_' + side
    S, E0, W0 = tuple(P1[up]['loc']), tuple(P1[fo]['loc']), tuple(P1[hg]['loc'])
    E, W = out[fo][0], out[hg][0]
    qd = q_between(q_rot(q_between(v_sub(E0, S), v_sub(E, S)), v_sub(W0, E0)), v_sub(W, E))
    qh = q_mul(qd, q_mul(q_between(v_sub(E0, S), v_sub(E, S)), tuple(P1[hg]['quat'])))      # the hand follows the forearm
    out[hg] = (W, qh); out['sf_hand_free_' + side] = (W, qh)
    return out


def _blend(a, b, k):
    return {n: (tuple(x + (y - x) * k for x, y in zip(a[n][0], b[n][0])), q_slerp(a[n][1], b[n][1], k)) for n in a}


def pose(bar_dir, left_low, free, tether_dir=None):
    """bar_dir: the rail's direction in the viewer's axes (None: as in p1); left_low 0..1 the left arm down;
    free 0..1 the free pose p3 after the tether breaks. Returns {part: (loc, quat)} and {hand: shown}"""
    bar = bar_dir or (1.0, 0.0, 0.0)
    P = {}
    P.update(_grip('R', bar))
    other = _hold('L', HOLD_L, tether_dir) if tether_dir else _low('L')       # while turned: the left hand on the tether
    P.update(_blend(_grip('L', (1.0, 0.0, 0.0)), other, left_low) if left_low < 1.0 else other)
    for n in ('sf_thigh_L', 'sf_shin_L', 'sf_thigh_R', 'sf_shin_R'): P[n] = (tuple(P1[n]['loc']), tuple(P1[n]['quat']))
    show = {'sf_hand_grip_R': True, 'sf_hand_free_R': False, 'sf_hand_grip_L': left_low < 0.5 or bool(tether_dir), 'sf_hand_free_L': left_low >= 0.5 and not tether_dir}
    if free > 0.0:
        F = {n: (tuple(P3[n]['loc']), tuple(P3[n]['quat'])) for n in P3}
        for n in ('sf_hand_grip_L', 'sf_hand_grip_R'): F[n] = F.get(n, P[n])
        for n in ('sf_hand_free_L', 'sf_hand_free_R'):
            F[n] = F.get(n, P[n]); F['sf_hand_grip_' + n[-1]] = F[n]
        P = _blend(P, {n: F.get(n, P[n]) for n in P}, free)
        if free >= 0.5: show = {'sf_hand_grip_R': False, 'sf_hand_free_R': True, 'sf_hand_grip_L': False, 'sf_hand_free_L': True}
    return P, show


def to_unreal(p):
    return (p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)


def channels(P, show):
    """the channels for the table: T|S_<part> relative to the root of suit_fp in Unreal, H|S_<hand>"""
    s = {}
    for n in PARTS:
        (x, y, z), (w, qx, qy, qz) = P[n]
        ref = P1.get(n, P1[n.replace('free', 'grip')])['quat']
        if w * ref[0] + qx * ref[1] + qy * ref[2] + qz * ref[3] < 0: w, qx, qy, qz = -w, -qx, -qy, -qz     # one hemisphere: rows blend well
        s['T|S_' + n] = (x * 100.0, -y * 100.0, z * 100.0, -qx, qy, -qz, w)
    for n in HANDS: s['H|S_' + n] = (1.0 if show[n] else 0.0,)
    return s
