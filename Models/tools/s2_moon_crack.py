# s2_moon_crack.py — расколотая Луна (moon_break), новый рисунок разломов. Обычный Python (numpy, scipy, Pillow), Blender не нужен:
#   python tools/s2_moon_crack.py draft        # быстрый черновик (20–30 с)
#   python tools/s2_moon_crack.py final [зерно] # в полном качестве (1–2 мин, до 1 ГБ памяти)
# Выход: export/moon_break/moon_break.npz (тела: вершины, грани, нормали, развёртка), moon_break.json (состав и размеры),
#        T_MoonBreak_CrackMask.png (маска трещин), shots/_tmp/S2B_moon_crack_preview.png (быстрый просмотр без Blender).
# Объекты Blender, glb и манифест делает tools/s2_moon_break2.py.
#
# Как устроено. Рисунок задаёт одна функция labels(p): точка шара (R = 1) -> код тела. Очаг — точка F на стороне,
# обращённой к Земле (+X модели — центр видимой стороны). Через F внутрь идёт наклонная ось тройного стыка; три главных
# разлома — полуплоскости вокруг неё, закрученные и искажённые шумом (искажается пространство, а не готовая сетка).
#   0–2     три главных тела;
#   10      «пробка» в самом очаге, 11… — мелкие сколы первого кольца, 30… — клинья-плиты зоны дробления: секторы между
#           радиальными трещинами, у каждого свой радиус и своя глубина (ровного кольца нет);
#   100…    линзы-отщепы вдоль главных разломов и острова на ветвях: вытянуты вдоль трещины, сходятся к ней острыми
#           концами; размеры по степенному закону — три большие, остальные мелкие, чаще у очага.
# Сетка: точки на сфере (густо у трещин, редко вдали) и внутри шара -> тетраэдры Делоне; код тетраэдра — по его центру.
# Граница тел идёт по граням тетраэдров: излом неровный сам по себе, тела сходятся без щелей (вершины общие).
# Маска рисуется по тем же рёбрам сетки, поэтому совпадает с геометрией; волосяные трещины — только в маске: это пути,
# которые растут от стыков и от разломов внутрь тел, ветвятся и обрываются.
# Серый тон маски — порядок появления: 1,0 — первые (у очага), 0,1 — последние, 0 — трещины нет.
import os, sys, json, math, time
import numpy as np
from scipy.spatial import Delaunay, cKDTree
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(ROOT, 'export', 'moon_break')
TMP = os.path.join(ROOT, 'shots', '_tmp')
os.makedirs(EXP, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
MODE = sys.argv[1] if len(sys.argv) > 1 else 'draft'
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 2911
Q = {'draft': dict(smin=0.020, grid=104, W=2048), 'final': dict(smin=0.009, grid=176, W=4096)}[MODE]
R_KM = 1737.4
FOCUS = (12.0, 8.0)                      # очаг: долгота, широта (градусы); +X — центр стороны, обращённой к Земле
TILT, AX_AZ = 14.0, 205.0                # наклон оси тройного стыка от направления «в центр» и азимут наклона:
                                         # ось выходит на обратной стороне в 152° от очага — там второй, слабый очаг
B = np.array((55.0, 160.0, 330.0))       # главные разломы: углы полуплоскостей вокруг оси (объёмы тел ≈ 44 / 32 / 24 %)
N_SECT2 = 5                              # радиальные трещины второго очага (вместе с тремя главными)
TWIST = 14.0                             # закрутка разломов вдоль оси, градусы
N_SECT = 8                               # радиальные трещины зоны дробления (вместе с тремя главными)
N_LENS, N_ISLE = 13, 3                   # линзы вдоль разломов (из них острова на ветвях)
T0 = time.time()


def log(*a):
    print('[%5.1f с]' % (time.time() - T0), *a, flush=True)


def unit(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def vnoise(p, freq, seed, octaves=2):
    """Плавный 3D-шум −1…1."""
    p = np.asarray(p, np.float64)
    out = np.zeros(len(p))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        q = p * (freq * 2 ** o) + (seed * 17.31 + o * 3.7)
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * (3 - 2 * f)

        def h(dx, dy, dz):
            n = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791) ^ (seed * 2654435761 + o * 97)
            n = (n ^ (n >> 13)) * 1274126177
            return ((n >> 7) & 0xFFFF) / 65535.0
        x0 = h(0, 0, 0) * (1 - f[:, 0]) + h(1, 0, 0) * f[:, 0]
        x1 = h(0, 1, 0) * (1 - f[:, 0]) + h(1, 1, 0) * f[:, 0]
        x2 = h(0, 0, 1) * (1 - f[:, 0]) + h(1, 0, 1) * f[:, 0]
        x3 = h(0, 1, 1) * (1 - f[:, 0]) + h(1, 1, 1) * f[:, 0]
        y0 = x0 * (1 - f[:, 1]) + x1 * f[:, 1]
        y1 = x2 * (1 - f[:, 1]) + x3 * f[:, 1]
        out += amp * (y0 * (1 - f[:, 2]) + y1 * f[:, 2])
        tot += amp
        amp *= 0.5
    return out / tot * 2 - 1


def vnoise3(p, freq, seed, octaves=2):
    return np.stack([vnoise(p, freq, seed + k, octaves) for k in range(3)], 1)


# ============================================================ рисунок разломов
rng = np.random.default_rng(SEED)
_lo, _la = math.radians(FOCUS[0]), math.radians(FOCUS[1])
A = np.array((math.cos(_la) * math.cos(_lo), math.cos(_la) * math.sin(_lo), math.sin(_la)))     # очаг F (на поверхности)
E1 = unit(np.cross(A, (0, 0, 1.0)))
E2 = np.cross(A, E1)
_az, _ti = math.radians(AX_AZ), math.radians(TILT)
AX = unit(-A * math.cos(_ti) + (E1 * math.cos(_az) + E2 * math.sin(_az)) * math.sin(_ti))       # ось тройного стыка
G1 = unit(np.cross(AX, A))
G2 = np.cross(AX, G1)

SB = list(B)                                              # границы секторов зоны дробления
for _ in range(600):
    c = rng.uniform(0, 360)
    if len(SB) < N_SECT and min(abs((c - b + 180) % 360 - 180) for b in SB) > 24:
        SB.append(c)
SB = np.sort(np.array(SB))
NS = len(SB)
SW = (np.roll(SB, -1) - SB) % 360.0                       # ширина секторов
_ad = lambda deg: np.cos(np.radians(deg))[:, None] * G1 + np.sin(np.radians(deg))[:, None] * G2
MS = _ad(SB + SW / 2 - 0.6 * TWIST + rng.uniform(-25, 25, NS))      # дальний край плиты — прямой косой скол (нормаль к нему)
M1 = _ad(SB + SW / 2 - 0.6 * TWIST + rng.uniform(-30, 30, NS))      # то же для сколов у очага
R0 = 0.040                                                # «пробка» в очаге
R1 = rng.uniform(0.07, 0.22, NS)                          # сколы у очага
HAS_OUT = rng.random(NS) > 0.2
HAS_OUT[np.argsort(rng.random(NS))[:6]] = True
ROUT = np.where(HAS_OUT, 0.20 + 0.34 * rng.random(NS) ** 1.8, R1)      # плиты: у каждого сектора свой радиус
DM = 0.035 + 0.40 * ROUT                                  # и своя глубина
INNER_ID = np.zeros(NS, np.int64)
for i in range(1, NS):
    INNER_ID[i] = INNER_ID[i - 1] + (rng.random() > 0.35) # соседние сколы местами слиты
RMAX = float(ROUT.max())
# --- второй, слабый очаг: там, где ось стыка выходит на обратную сторону (приливное растяжение симметрично).
# Три главных разлома сходятся и здесь; вокруг — клинья поменьше и мелкие сколы, пробки нет.
E = unit(A + 2 * math.cos(_ti) * AX)
SB2 = list(B)
for _ in range(600):
    c = rng.uniform(0, 360)
    if len(SB2) < N_SECT2 and min(abs((c - b + 180) % 360 - 180) for b in SB2) > 30:
        SB2.append(c)
SB2 = np.sort(np.array(SB2))
NS2 = len(SB2)
SW2 = (np.roll(SB2, -1) - SB2) % 360.0
_tw2 = TWIST * math.sin(1.9 * 2 * math.cos(_ti) + 0.7)
MS2 = _ad(SB2 + SW2 / 2 - _tw2 + rng.uniform(-25, 25, NS2))
M12 = _ad(SB2 + SW2 / 2 - _tw2 + rng.uniform(-30, 30, NS2))
R12 = rng.uniform(0.04, 0.10, NS2)
HAS2 = rng.random(NS2) > 0.2
HAS2[np.argsort(rng.random(NS2))[:3]] = True
ROUT2 = np.where(HAS2, 0.13 + 0.20 * rng.random(NS2) ** 1.5, R12)
DM2 = 0.03 + 0.38 * ROUT2
RMAX2 = float(ROUT2.max())
LENS = []


def t_of(p):
    """Время появления трещины в точке поверхности, 0…0,6: фронт идёт от главного очага и, с задержкой, от второго."""
    pf, pe = np.arccos(np.clip(p @ A, -1, 1)), np.arccos(np.clip(p @ E, -1, 1))
    return np.minimum(0.50 * (pf / math.pi) ** 0.85, 0.10 + 0.55 * (pe / math.pi) ** 0.85)


def away_dir(p):
    """Касательное направление «от ближайшего по времени очага» — туда растут трещины."""
    pf, pe = np.arccos(np.clip(p @ A, -1, 1)), np.arccos(np.clip(p @ E, -1, 1))
    c = np.where((0.50 * (pf / math.pi) ** 0.85 <= 0.10 + 0.55 * (pe / math.pi) ** 0.85)[:, None], A, E)
    return unit(p * np.einsum('ij,ij->i', p, c)[:, None] - c)


def warp(p):
    return p + 0.085 * vnoise3(p, 1.3, 1, 2) + 0.028 * vnoise3(p, 5.0, 4, 2) + 0.007 * vnoise3(p, 18.0, 7, 1)


def coords(p):
    pw = warp(p)
    q = pw - A
    s = q @ AX
    perp = q - s[:, None] * AX
    th = (np.degrees(np.arctan2(perp @ G2, perp @ G1)) + TWIST * np.sin(1.9 * s + 0.7)) % 360.0
    return pw, q, np.linalg.norm(perp, axis=1), th


def main_of(th):
    return np.where((th >= B[0]) & (th < B[1]), 0, np.where((th >= B[1]) & (th < B[2]), 1, 2)).astype(np.int32)


def _labels(p):
    pw, q, rho, th = coords(p)
    dep = np.maximum(1.0 - np.linalg.norm(p, axis=1), 0.0)
    lab = main_of(th)
    n1 = vnoise(p, 5.0, 21, 2)
    n3 = vnoise(pw, 7.0, 23, 2)
    pn = unit(pw)
    for j, z in enumerate(LENS):                          # линзы-отщепы: берут только своё главное тело
        xc = pn @ z['c']
        a, b = np.arctan2(pn @ z['u'], xc), np.arctan2(pn @ z['n'], xc)
        val = (a / z['L']) ** 2 + (b / z['w']) ** 2 + (dep / z['D']) ** 2
        lab[(xc > 0.2) & (val < (1 + 0.28 * n3) ** 2) & (lab == z['host'])] = 100 + j
    rF = np.linalg.norm(q, axis=1)
    zone = rF < RMAX * 2.4
    if zone.any():                                        # зона дробления у очага
        idx = (np.searchsorted(SB, th[zone], 'right') - 1) % NS
        r, d, nz = rF[zone], dep[zone] * (1 + 0.3 * n1[zone]), n3[zone]
        pz = q[zone] - (q[zone] @ AX)[:, None] * AX
        # плита — клин между двумя радиальными трещинами; дальний край — прямой косой скол (не дуга), кромка толстая
        ro = ROUT[idx] * (1 + 0.15 * n1[zone])
        ch = np.einsum('ij,ij->i', pz, MS[idx])
        bowl = HAS_OUT[idx] & (ch < ro) & (r < 2.0 * ro) & (d < DM[idx] * (1 - 0.6 * np.clip(ch / ro, 0, 1) ** 2))
        r1 = R1[idx] * (1 + 0.3 * nz)
        inner = (np.einsum('ij,ij->i', pz, M1[idx]) < r1) & (r < 1.7 * r1) & (d < 0.012 + 0.5 * R1[idx])
        plug = (r < R0 * (1 + 0.6 * nz)) & (d < 0.055)
        zl = lab[zone]
        zl[bowl] = 30 + idx[bowl]
        zl[inner] = 11 + INNER_ID[idx[inner]]
        zl[plug] = 10
        lab[zone] = zl
    qe = pw - E
    rE = np.linalg.norm(qe, axis=1)
    zone = rE < RMAX2 * 2.4
    if zone.any():                                        # второй очаг: то же, но слабее
        idx = (np.searchsorted(SB2, th[zone], 'right') - 1) % NS2
        r, d, nz = rE[zone], dep[zone] * (1 + 0.3 * n1[zone]), n3[zone]
        pz = qe[zone] - (qe[zone] @ AX)[:, None] * AX
        ro = ROUT2[idx] * (1 + 0.15 * n1[zone])
        ch = np.einsum('ij,ij->i', pz, MS2[idx])
        bowl = HAS2[idx] & (ch < ro) & (r < 2.0 * ro) & (d < DM2[idx] * (1 - 0.6 * np.clip(ch / ro, 0, 1) ** 2))
        r1 = R12[idx] * (1 + 0.3 * nz)
        inner = (np.einsum('ij,ij->i', pz, M12[idx]) < r1) & (r < 1.7 * r1) & (d < 0.012 + 0.5 * R12[idx])
        zl = lab[zone]
        zl[bowl] = 60 + idx[bowl]
        zl[inner] = 50 + idx[inner]
        lab[zone] = zl
    return lab


def labels(p, step=250000):
    p = np.asarray(p, np.float64)
    return np.concatenate([_labels(p[k:k + step]) for k in range(0, len(p), step)]) if len(p) else np.zeros(0, np.int32)


def make_lenses():
    """Линзы вдоль главных разломов: центр — на следе разлома, большая ось — вдоль него (± поворот), сдвиг в одну сторону."""
    S = unit(rng.normal(size=(300000, 3)))
    th, rho, rF, rE = [], [], [], []
    for k in range(0, len(S), 100000):
        pw, q, r_, t_ = coords(S[k:k + 100000])
        th.append(t_), rho.append(r_), rF.append(np.linalg.norm(q, axis=1)), rE.append(np.linalg.norm(pw - E, axis=1))
    th, rho, rF, rE = np.concatenate(th), np.concatenate(rho), np.concatenate(rF), np.concatenate(rE)
    psi = np.arccos(np.clip(S @ A, -1, 1))
    on = [(np.abs((th - b + 180) % 360 - 180) * (math.pi / 180) * rho < 0.012) & (rF > RMAX + 0.06) & (rE > RMAX2 + 0.05) for b in B]
    for j in range(N_LENS):
        big, isle = j < 3, j >= N_LENS - N_ISLE
        L = (0.50, 0.36, 0.27)[j] if big else 0.06 * (0.24 / 0.06) ** (rng.random() ** 1.3)
        k = j % 3 if big else int(rng.integers(3))
        pt = rng.uniform(1.0, 2.1) if big else min(0.55 + rng.exponential(0.75), 2.4)
        cand = np.nonzero(on[k])[0]
        C = S[cand[np.argmin(np.abs(psi[cand] - pt))]]
        u = unit(np.cross(unit(np.cross(AX, C - A)), C))
        if u @ (C - A) < 0:
            u = -u
        n = np.cross(C, u)
        w = L * rng.uniform(0.26, 0.42)
        D = min(w * rng.uniform(0.8, 1.3), 0.30)
        al = rng.uniform(-0.38, 0.38)
        dl = (1 if rng.random() < 0.5 else -1) * w * (rng.uniform(1.5, 2.4) if isle else rng.uniform(0.1, 0.6))
        Cc = unit(C + dl * n)
        u2 = math.cos(al) * u + math.sin(al) * n
        u2 = unit(u2 - Cc * (u2 @ Cc))
        host = int(main_of(coords((Cc * 0.97)[None])[3])[0])
        LENS.append(dict(c=Cc, u=u2, n=np.cross(Cc, u2), L=L, w=w, D=D, host=host))


# ============================================================ точки и тетраэдры
def dist_field():
    """Расстояние до ближайшей границы тел на сетке вокселей (для густоты точек)."""
    n = Q['grid']
    ax = (np.arange(n) + 0.5) / n * 2.1 - 1.05
    X, Y, Z = np.meshgrid(ax, ax, ax, indexing='ij')
    ins = X * X + Y * Y + Z * Z < 1.0
    G = np.full((n, n, n), -1, np.int16)
    G[ins] = labels(np.stack([X[ins], Y[ins], Z[ins]], 1))
    I = np.zeros((n, n, n), bool)
    for a in range(3):
        s0, s1 = [slice(None)] * 3, [slice(None)] * 3
        s0[a], s1[a] = slice(0, n - 1), slice(1, n)
        df = (G[tuple(s0)] != G[tuple(s1)]) & (G[tuple(s0)] >= 0) & (G[tuple(s1)] >= 0)
        I[tuple(s0)] |= df
        I[tuple(s1)] |= df
    vox = 2.1 / n
    return (ndimage.distance_transform_edt(~I) * vox).astype(np.float32), vox, n


def sample_points():
    DF, vox, n = dist_field()
    log('поле расстояний %d^3' % n)

    def dist(p):
        i = np.clip(((p + 1.05) / 2.1 * n).astype(np.int64), 0, n - 1)
        return np.maximum(DF[i[:, 0], i[:, 1], i[:, 2]] - 1.2 * vox, 0.0)
    smin, smax_s, smin_i, smax_i = Q['smin'], Q['smin'] * 4.0, Q['smin'] * 1.8, 0.15
    kept = [np.array(((0, 0, 1.0), (0, 0, -1.0)))]        # вершины точно в полюсах: развёртка там не рвётся
    tree = cKDTree(kept[0])

    def add(P, h):
        nonlocal tree
        if tree is not None and len(P):
            P = P[tree.query(P)[0] > 0.6 * h]
        if len(P):
            kept.append(P)
            tree = cKDTree(np.concatenate(kept))
        return len(P)
    lv = 0
    while True:                                           # поверхность: спираль Фибоначчи нескольких уровней густоты
        h = smin * 2 ** lv
        last = h * 2 > smax_s * 1.01
        N = int(4 * math.pi / (0.866 * h * h))
        i = np.arange(N) + 0.5
        z = 1 - 2 * i / N
        r = np.sqrt(1 - z * z)
        ph = i * (math.pi * (3 - math.sqrt(5)))
        P = unit(np.stack([r * np.cos(ph), r * np.sin(ph), z], 1) + rng.uniform(-0.22 * h, 0.22 * h, (N, 3)))
        s = np.clip(smin + 0.5 * dist(P), smin, smax_s)
        P = P[((s >= h) | (lv == 0)) & ((s < 2 * h) | last)]
        add(P, h)
        lv += 1
        if last:
            break
    ns = sum(len(k) for k in kept)
    lv = 0
    while True:                                           # объём: решётки со сдвигом, густо у границ и у поверхности
        h = smin_i * 2 ** lv
        last = h * 2 > smax_i
        m = int(math.ceil(2.0 / h))
        got = []
        for k0 in range(0, m, max(1, int(1.2e6 / (m * m)))):
            kz = np.arange(k0, min(m, k0 + max(1, int(1.2e6 / (m * m)))))
            ii, jj, kk = np.meshgrid(np.arange(m), np.arange(m), kz, indexing='ij')
            P = (np.stack([ii.ravel(), jj.ravel(), kk.ravel()], 1) + 0.5 + rng.uniform(-0.3, 0.3, (ii.size, 3))) * h - 1.0
            rr = np.linalg.norm(P, axis=1)
            P, rr = P[rr < 1.0], rr[rr < 1.0]
            s = np.clip(smin_i * (1 + 4 * (1 - rr)) + 0.5 * dist(P), None, smax_i)
            got.append(P[((s >= h) | (lv == 0)) & ((s < 2 * h) | last) & (rr < 1 - 0.55 * s)])
        add(np.concatenate(got), h)
        lv += 1
        if last:
            break
    P = np.concatenate(kept)
    log('точек: %d на поверхности, %d внутри' % (ns, len(P) - ns))
    return P, ns


def clean(lab, nbr, vol):
    """Каждое тело — один связный кусок: отколовшиеся тетраэдры и тела-крошки отдаём соседу с самой большой общей границей."""
    m = len(lab)
    for _ in range(6):
        i, k = np.nonzero(nbr >= 0)
        j = nbr[i, k]
        same = lab[i] == lab[j]
        nc, comp = connected_components(coo_matrix((np.ones(int(same.sum()), bool), (i[same], j[same])), shape=(m, m)), directed=False)
        cv = np.bincount(comp, vol, nc)
        cl = np.zeros(nc, np.int64)
        cl[comp] = lab
        best = {}
        for c in np.argsort(-cv):
            best.setdefault(int(cl[c]), c)
        keep = np.zeros(nc, bool)
        for l, c in best.items():
            keep[c] = cv[c] > 2.5e-5                      # тело меньше ~60 км в поперечнике — не тело
        bad = ~keep[comp]
        if not bad.any():
            break
        d = ~same & bad[i] & keep[comp[j]]
        key = comp[i[d]] * 100000 + lab[j[d]]
        uq, cnt = np.unique(key, return_counts=True)
        o = np.argsort(cnt)
        to = np.full(nc, -1, np.int64)
        to[uq[o] // 100000] = uq[o] % 100000              # последним записывается самый частый сосед
        mv = bad & (to[comp] >= 0)
        lab[mv] = to[comp[mv]]
    return lab


def relax(lab, S, NB, P, it=3):
    """Срезать «зубцы»: тетраэдр, у которого площадь граней к чужому телу больше, чем к своему, переходит к этому телу.
    Граница от этого выпрямляется и на поверхности, и в изломах (грань на внешней поверхности считается своей)."""
    OPP = np.array(((1, 2, 3), (0, 3, 2), (0, 1, 3), (0, 2, 1)))
    t = P[S[:, OPP]]                                      # (тетраэдр, грань, вершина, xyz)
    ar = 0.5 * np.linalg.norm(np.cross(t[:, :, 1] - t[:, :, 0], t[:, :, 2] - t[:, :, 0]), axis=2)
    moved = 0
    for _ in range(it):
        ln = np.where(NB >= 0, lab[NB], lab[:, None])
        own = (ar * (ln == lab[:, None])).sum(1)
        sk = (ar[:, None, :] * (ln[:, None, :] == ln[:, :, None])).sum(2)      # площадь к телу, что за гранью k
        sk[ln == lab[:, None]] = -1.0
        k = sk.argmax(1)
        best = sk[np.arange(len(lab)), k]
        go = best > own
        lab = np.where(go, ln[np.arange(len(lab)), k], lab)
        moved += int(go.sum())
    log('срезано зубцов: %d' % moved)
    return lab


def build():
    make_lenses()
    P, ns = sample_points()
    tri = Delaunay(P, qhull_options='Qbb Qc QJ')          # QJ обязателен: точки точно на сфере без него считаются в 50 раз дольше
    assert tri.simplices.max() < len(P)                   # (а с Qz в ответ попадает добавленная «точка на бесконечности»)
    S, NB = tri.simplices, tri.neighbors
    log('тетраэдров: %d' % len(S))
    v = P[S]
    vol = np.abs(np.einsum('ij,ij->i', v[:, 1] - v[:, 0], np.cross(v[:, 2] - v[:, 0], v[:, 3] - v[:, 0]))) / 6.0
    cen = v.mean(1)
    lab = labels(cen)
    flat = np.nonzero((S < ns).all(1))[0]                 # плоские тетраэдры из четырёх точек поверхности — «чешуйки»:
    for t in flat:                                        # отдаём телу под ними, иначе на поверхности останется лоскут без толщины
        nb = NB[t][NB[t] >= 0]
        nb = nb[~np.isin(nb, flat)]
        if len(nb):
            lab[t] = lab[nb[np.argmax(vol[nb])]]
    lab = clean(lab, NB, vol)
    lab = clean(relax(lab, S, NB, P), NB, vol)
    ln = np.where(NB >= 0, lab[NB], -1)
    i, k = np.nonzero(ln != lab[:, None])
    OPP = np.array(((1, 2, 3), (0, 3, 2), (0, 1, 3), (0, 2, 1)))
    F = S[i[:, None], OPP[k]]
    nrm = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    flip = np.einsum('ij,ij->i', nrm, P[S[i, k]] - P[F[:, 0]]) > 0
    F[flip] = F[flip][:, ::-1]
    ok = np.linalg.norm(nrm, axis=1) > 1e-12              # вырожденные грани плоских тетраэдров не нужны
    F, i, k = F[ok], i[ok], k[ok]
    fl, outer = lab[i], NB[i, k] < 0
    return smooth(P, F, fl, outer, ns), F, fl, outer, lab, vol, cen


def crack_edges(P, F, fl, outer):
    """Рёбра внешней поверхности, по которым сходятся разные тела: концы и коды тел по обе стороны."""
    HT, HL = F[outer], fl[outer]
    e = np.concatenate([HT[:, (0, 1)], HT[:, (1, 2)], HT[:, (2, 0)]])
    el = np.tile(HL, 3)
    key = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * len(P) + np.maximum(e[:, 0], e[:, 1])
    o = np.argsort(key, kind='stable')
    k0, k1 = o[0::2], o[1::2]
    cr = el[k0] != el[k1]
    return e[k0[cr], 0], e[k0[cr], 1], el[k0[cr]], el[k1[cr]]


def smooth(P, F, fl, outer, ns, it=4, lam=0.4):
    """Убрать «пилу» тетраэдров: линии трещин сглаживаются вдоль себя по сфере (стыки стоят), изломы — по своим соседям.
    Вершины у тел общие, поэтому тела по-прежнему сходятся без щелей."""
    n = len(P)
    ea, eb = crack_edges(P, F, fl, outer)[:2]
    one = np.ones(2 * len(ea))
    Ac = coo_matrix((one, (np.concatenate([ea, eb]), np.concatenate([eb, ea]))), shape=(n, n)).tocsr()
    line = np.bincount(np.concatenate([ea, eb]), minlength=n) == 2
    line[:2] = False                                      # полюса не двигать
    FI = F[~outer]
    ei = np.concatenate([FI[:, (0, 1)], FI[:, (1, 2)], FI[:, (2, 0)]])
    Ai = coo_matrix((np.ones(2 * len(ei)), (np.concatenate([ei[:, 0], ei[:, 1]]), np.concatenate([ei[:, 1], ei[:, 0]]))), shape=(n, n)).tocsr()
    Ai.data[:] = 1.0
    deg = np.maximum(np.asarray(Ai.sum(1)).ravel(), 1.0)
    inner = np.zeros(n, bool)
    inner[np.unique(FI)] = True
    inner[:ns] = False
    HT = F[outer]
    sarea = lambda X: np.einsum('ij,ij->i', np.cross(X[HT[:, 1]] - X[HT[:, 0]], X[HT[:, 2]] - X[HT[:, 0]]), unit(X[HT].mean(1)))
    held = 0
    for _ in range(it):
        Q_ = P.copy()
        Q_[inner] = P[inner] + lam * ((Ai @ P)[inner] / deg[inner, None] - P[inner])
        Q_[line] = unit(P[line] + lam * ((Ac @ P)[line] / 2.0 - P[line]))
        back = np.unique(HT[sarea(Q_) < 0.25 * sarea(P)])   # шаг сплющил или вывернул треугольник — эти вершины в этом шаге стоят
        Q_[back] = P[back]
        held += len(back)
        P = Q_
    log('сглаживание границ: вершин линий %d, вершин изломов %d, придержано %d' % (line.sum(), inner.sum(), held))
    return P


# ============================================================ тела
def bodies(P, F, fl, outer, lab, vol, cen):
    codes = np.unique(lab)
    bv = {int(c): float(vol[lab == c].sum()) for c in codes}
    order = sorted((c for c in bv if c < 3), key=lambda c: -bv[c]) + sorted((c for c in bv if c >= 3), key=lambda c: -bv[c])
    out, meta, nm, nc = {}, [], 0, 0
    for c in order:
        if c < 3:
            nm += 1
            name = 'moon_main_%02d' % nm
        else:
            nc += 1
            name = 'moon_chunk_%02d' % nc
        sel = fl == c
        uq, inv = np.unique(F[sel], return_inverse=True)
        V, f, ou = P[uq], inv.reshape(-1, 3), outer[sel]
        fn = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])
        vn = np.zeros_like(V)
        for a in range(3):
            np.add.at(vn, f[~ou, a], fn[~ou])
        vn, fu = unit(vn), unit(fn)
        N = vn[f]                                         # изломы: сглажено, но острые рёбра остаются гранёными
        hard = np.einsum('ijk,ik->ij', N, fu) < 0.45
        N[hard] = np.repeat(fu[:, None, :], 3, 1)[hard]
        N[ou] = unit(V[f[ou]])                            # внешняя поверхность — нормали сферы
        uv = np.zeros((len(f), 3, 2))
        vo = V[f[ou]]
        u = np.arctan2(vo[..., 1], vo[..., 0]) / (2 * math.pi) + 0.5
        pole = np.abs(vo[..., 2]) > 0.999999              # вершина в полюсе берёт долготу у двух других вершин грани
        for r_ in np.nonzero(pole.any(1))[0]:
            ub = u[r_, ~pole[r_]]
            if abs(ub[0] - ub[1]) > 0.5:
                ub = np.where(ub < 0.5, ub + 1.0, ub)
            u[r_, ~pole[r_]], u[r_, pole[r_]] = ub, ub.mean()
        wrap = (u.max(1) - u.min(1)) > 0.5
        u[wrap] = np.where(u[wrap] < 0.5, u[wrap] + 1.0, u[wrap])
        uv[ou, :, 0] = u
        uv[ou, :, 1] = np.arcsin(np.clip(vo[..., 2] / np.maximum(np.linalg.norm(vo, axis=-1), 1e-9), -1, 1)) / math.pi + 0.5
        ax = np.abs(fu[~ou]).argmax(1)                    # изломы: проекция по главной оси грани, плитка R/2
        vi = V[f[~ou]]
        ua, va = np.array((1, 0, 0))[ax], np.array((2, 2, 1))[ax]
        uv[~ou, :, 0] = np.take_along_axis(vi, ua[:, None, None].repeat(3, 1), 2)[..., 0] * 2.0
        uv[~ou, :, 1] = np.take_along_axis(vi, va[:, None, None].repeat(3, 1), 2)[..., 0] * 2.0
        m = lab == c
        cm = (cen[m] * vol[m, None]).sum(0) / bv[c]
        ext = V.max(0) - V.min(0)
        kind = 'главное тело' if c < 3 else ('пробка очага' if c == 10 else 'скол у очага' if c < 30 else 'плита зоны дробления' if c < 50
                                             else 'скол у второго очага' if c < 60 else 'плита второго очага' if c < 100
                                             else 'остров на ветви' if c - 100 >= N_LENS - N_ISLE else 'отщеп вдоль разлома')
        out[name] = dict(V=V.astype(np.float32), F=f.astype(np.int32), M=(~ou).astype(np.uint8), N=N.astype(np.float32), UV=uv.astype(np.float32))
        meta.append(dict(name=name, code=int(c), kind=kind, volume_pct=round(bv[c] / (4 / 3 * math.pi) * 100, 3),
                         size_km=int(round(float(ext.max()) * R_KM)), eq_diam_km=int(round(2 * (bv[c] * 3 / (4 * math.pi)) ** (1 / 3) * R_KM)),
                         cen=[round(float(x), 4) for x in cm], triangles=int(len(f)), outer_triangles=int(ou.sum())))
    return out, meta


# ============================================================ маска
class Canvas:
    def __init__(self, W, ss=2):
        self.W, self.H, self.ss = W * ss, W * ss // 2, ss
        self.k = W * ss / 4096.0
        self.im = Image.new('L', (self.W, self.H), 0)
        self.d = ImageDraw.Draw(self.im)
        self.segs = []

    def seg(self, p0, p1, gray, wpx):
        self.segs.append((float(gray), p0, p1, float(wpx)))

    def render(self):
        for gray, p0, p1, wpx in sorted(self.segs, key=lambda t: t[0]):
            lo0, lo1 = math.atan2(p0[1], p0[0]), math.atan2(p1[1], p1[0])
            la0, la1 = math.asin(max(-1, min(1, p0[2]))), math.asin(max(-1, min(1, p1[2])))
            x0, x1 = (lo0 / (2 * math.pi) + 0.5) * self.W, (lo1 / (2 * math.pi) + 0.5) * self.W
            y0, y1 = (0.5 - la0 / math.pi) * self.H, (0.5 - la1 / math.pi) * self.H
            offs = (0,)
            if abs(x1 - x0) > self.W / 2:                 # шов долготы ±180°
                if x0 < x1:
                    x0 += self.W
                else:
                    x1 += self.W
                offs = (0, -self.W)
            cl = max(math.cos((la0 + la1) / 2), 0.2)
            e, n = (x1 - x0) * cl, y1 - y0
            ln = math.hypot(e, n) + 1e-9
            w = wpx * self.k / math.sqrt((e / ln) ** 2 + (n / ln * cl) ** 2)       # поправка толщины на растяжение по широте
            fill, r = int(round(gray * 255)), wpx * self.k / 2
            for o in offs:
                self.d.line([(x0 + o, y0), (x1 + o, y1)], fill=fill, width=max(1, int(round(w))))
                if r >= 1.2:
                    self.d.ellipse([x1 + o - r / cl, y1 - r, x1 + o + r / cl, y1 + r], fill=fill)
        a = np.asarray(self.im, np.float32)               # усреднение: край линии получает меньший тон — без «ступенек»,
        return (a.reshape(self.H // self.ss, self.ss, self.W // self.ss, self.ss).mean((1, 3)) + 0.5).astype(np.uint8)      # а трещина раскрывается от середины


def walk(P0, H0, nsteps, DS=0.008):
    """Волосяные трещины: пути по сфере, которые виляют, тянутся от очага и обрываются на границе своего тела."""
    n = len(P0)
    P, H = P0.copy(), H0.copy()
    reg = labels(unit(P0 + 0.025 * H0) * 0.994)
    off = rng.uniform(-3, 3, (n, 3))
    alive = np.ones(n, bool)
    path, cnt = [P.copy()], np.zeros(n, np.int64)
    for it in range(int(nsteps.max())):
        side = np.cross(P, H)
        away = away_dir(P)
        H = unit(H + (5.0 * vnoise(P + off, 6.0, 31, 2) * DS)[:, None] * side + 0.5 * DS * (away - H))
        Pn = unit(P + DS * H)
        H = unit(H - Pn * np.einsum('ij,ij->i', H, Pn)[:, None])
        alive = alive & (it < nsteps) & (labels(Pn * 0.994) == reg)
        if not alive.any():
            break
        P = np.where(alive[:, None], Pn, P)
        cnt += alive
        path.append(P.copy())
    return np.stack(path, 1), cnt


def rot(P, H, ang):
    return unit(np.cos(ang)[:, None] * H + np.sin(ang)[:, None] * np.cross(P, H))


def mask(P, F, fl, outer):
    W = Q['W']
    cv = Canvas(W)
    HT, HL = F[outer], fl[outer]                          # треугольники внешней поверхности
    ea, eb, la, lb = crack_edges(P, F, fl, outer)
    mid = unit(P[ea] + P[eb])
    tm = t_of(mid)
    hi = np.maximum(la, lb)
    hsh = (hi * 7919 % 97) / 97.0
    tt = tm + np.where(hi < 3, 0.0, np.where(hi < 100, 0.02 + 0.03 * hsh, 0.10 + 0.08 * hsh))
    wd = np.where(hi < 3, 5.0, np.where(hi < 100, 4.0, 3.5))             # толщина в пикселях карты 4096 (1 пиксель ≈ 2,7 км)
    for a, b, t, w in zip(P[ea], P[eb], tt, wd):
        cv.seg(a, b, 1 - 0.9 * min(t, 1.0), w)
    log('рёбер трещин на поверхности: %d' % len(ea))
    # --- волосяные трещины: от стыков трёх тел и от случайных мест на разломах
    vk = np.unique(np.stack([HT.ravel(), np.repeat(HL, 3)], 1), axis=0)
    jv = np.nonzero(np.bincount(vk[:, 0], minlength=len(P)) >= 3)[0]
    jv = jv[rng.random(len(jv)) < 0.6]
    pj = P[jv]
    hj = rot(pj, away_dir(pj), rng.uniform(-0.5, 0.5, len(jv)))
    pe = np.exp(-tm / 0.14) + 0.06                        # чаще у очагов
    ib = rng.choice(len(ea), size=min(110, len(ea)), replace=False, p=pe / pe.sum())
    tb = unit(P[eb[ib]] - P[ea[ib]])
    tb = np.where((np.einsum('ij,ij->i', tb, away_dir(mid[ib])) < 0)[:, None], -tb, tb)
    hb = rot(mid[ib], tb, rng.uniform(0.35, 0.85, len(ib)) * rng.choice((-1, 1), len(ib)))
    # длинные трещины через большие плиты: от каждого очага веером, начинаются за зоной дробления внутри главного тела
    pl, hl, ll = [], [], []
    for Fc, rmax, n, lmin, lmax in ((A, RMAX, 11, 1.3, 2.4), (E, RMAX2, 8, 0.8, 1.7)):
        f1 = unit(np.cross(Fc, (0.3, 0.2, 1.0)))
        f2 = np.cross(Fc, f1)
        for k in range(n):
            al = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / n
            tdir = math.cos(al) * f1 + math.sin(al) * f2
            for rho in np.arange(rmax * 1.2 + 0.08, rmax * 1.2 + 0.7, 0.08):
                p = math.cos(rho) * Fc + math.sin(rho) * tdir
                if labels((p * 0.994)[None])[0] < 3:
                    pl.append(p), hl.append(unit(tdir * math.cos(rho) - Fc * math.sin(rho))), ll.append(rng.uniform(lmin, lmax))
                    break
    P0, H0 = np.concatenate([pj, mid[ib], np.array(pl)]), np.concatenate([hj, hb, np.array(hl)])
    t0 = t_of(P0) + 0.08
    ln0 = np.concatenate([0.06 * (0.8 / 0.06) ** (rng.random(len(pj) + len(ib)) ** 1.6), np.array(ll)])
    total, occ = 0, set()
    for gen in range(3):
        if not len(P0):
            break
        DS = 0.008
        path, cnt = walk(P0, H0, np.maximum(ln0 / DS, 4).astype(np.int64), DS)
        for i in np.argsort(-cnt):                        # трещина обрывается, упёршись в проведённую раньше (длинные — первыми):
            c = int(cnt[i])                               # пересечений крестом не бывает
            if c < 4:
                continue
            cl = np.round(path[i, :c + 1] / 0.008).astype(np.int64) + 200
            ks = cl[:, 0] * 160000 + cl[:, 1] * 400 + cl[:, 2]
            hit = next((s for s in range(5, c + 1) if int(ks[s]) in occ), None)
            if hit is not None:
                c = cnt[i] = hit
            for dx, dy, dz in ((0, 0, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                occ.update((ks[:c + 1] + dx * 160000 + dy * 400 + dz).tolist())
        nP, nH, nt, nl = [], [], [], []
        for i in np.nonzero(cnt >= 4)[0]:
            c = int(cnt[i])
            tl = t0[i] + 0.10 + np.arange(c + 1) * DS * 0.55
            for s in range(c):
                cv.seg(path[i, s], path[i, s + 1], 1 - 0.9 * min(tl[s], 1.0), 2.4 - 0.9 * s / c - 0.25 * gen)
            total += 1
            for _ in range(int(c >= 12 and rng.random() < 0.55) + int(c >= 24 and rng.random() < 0.3) + int(rng.poisson(max(c - 40, 0) / 45.0))):
                s = int(c * rng.uniform(0.25, 0.8))
                nP.append(path[i, s])
                nH.append(rot(path[i, s][None], unit(path[i, s + 1] - path[i, s])[None], np.array([rng.uniform(0.4, 0.9) * rng.choice((-1, 1))]))[0])
                nt.append(tl[s])
                nl.append((c - s) * DS * rng.uniform(0.4, 0.9))
        P0, H0, t0, ln0 = (np.array(nP), np.array(nH), np.array(nt) - 0.10 + 0.04, np.array(nl)) if nP else (np.zeros((0, 3)),) * 4
    log('волосяных трещин: %d' % total)
    m = cv.render()
    Image.fromarray(m).save(os.path.join(EXP, 'T_MoonBreak_CrackMask.png'))
    return m, HT, HL


# ============================================================ быстрый просмотр без Blender
def tint_of(code):
    if code < 3:
        return ((150, 146, 140), (170, 150, 126), (126, 140, 158))[code]
    g = 105 + (code * 7919) % 80
    return (g, g - 3, g - 8)


def preview(P, M, HT, HL, parts, meta):
    Wl = 2048
    lm = Image.new('L', (Wl, Wl // 2), 0)
    d = ImageDraw.Draw(lm)
    codes = sorted(set(int(c) for c in HL))
    lon, lat = np.arctan2(P[:, 1], P[:, 0]), np.arcsin(np.clip(P[:, 2], -1, 1))
    X, Y = (lon / (2 * math.pi) + 0.5) * Wl, (0.5 - lat / math.pi) * Wl / 2
    for t, c in zip(HT, HL):
        x, y = X[t].copy(), Y[t]
        if t.min() < 2:                                   # грань у полюса (вершины 0 и 1): в развёртке это четырёхугольник
            o_ = t[t >= 2]
            xo = X[o_].copy()
            if abs(xo[0] - xo[1]) > Wl / 2:
                xo[xo < Wl / 2] += Wl
            yp = Y[t[t < 2][0]]
            for sh in (0, -Wl):
                d.polygon([(xo[0] + sh, yp), (xo[1] + sh, yp), (xo[1] + sh, Y[o_[1]]), (xo[0] + sh, Y[o_[0]])], fill=codes.index(int(c)) + 1)
            continue
        if x.max() - x.min() > Wl / 2:
            x[x < Wl / 2] += Wl
            d.polygon(list(zip(x - Wl, y)), fill=codes.index(int(c)) + 1)
        d.polygon(list(zip(x, y)), fill=codes.index(int(c)) + 1)
    lm = np.asarray(lm)
    pal = np.array([(0, 0, 0)] + [tint_of(c) for c in codes], np.float32)
    mk = ndimage.maximum_filter(M, size=3 if M.shape[1] > 2048 else 2).astype(np.float32) / 255.0
    T = 600
    sheet = Image.new('RGB', (2 * T + 60, 2 * T + 150), (226, 228, 230))
    dr = ImageDraw.Draw(sheet)
    fnt = lambda s: ImageFont.truetype(r'C:\Windows\Fonts\segoeui.ttf', s)
    main = [m for m in meta if m['code'] < 3]
    ch = [m for m in meta if m['code'] >= 3]
    dr.text((20, 10), 'moon_break · новый рисунок разломов (%s, зерно %d): %d главных тела и %d кусков' % (MODE, SEED, len(main), len(ch)), font=fnt(26), fill=(38, 42, 48))
    dr.text((20, 46), 'главные тела: %s %% объёма · куски: %s км' % (', '.join('%.0f' % m['volume_pct'] for m in main),
                                                                  ', '.join(str(m['size_km']) for m in ch)), font=fnt(17), fill=(95, 100, 108))
    yy, xx = np.mgrid[0:T, 0:T]
    x, y = (xx + 0.5) / T * 2.1 - 1.05, 1.05 - (yy + 0.5) / T * 2.1
    ins = x * x + y * y < 1
    z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    views = (('Сторона очага (к Земле)', A), ('Сбоку, 90° от очага', unit(E1 * 0.9 + E2 * 0.44)), ('Обратная сторона (её видит зритель), второй очаг', -A))
    for k, (cap, c) in enumerate(views):
        r = unit(np.cross((0, 0, 1.0), c))
        u = np.cross(c, r)
        p = x[..., None] * r + y[..., None] * u + z[..., None] * c
        lo, la = np.arctan2(p[..., 1], p[..., 0]), np.arcsin(np.clip(p[..., 2], -1, 1))
        sh = 0.30 + 0.70 * np.clip(p @ unit(c + 0.5 * r + 0.45 * u), 0, 1)
        li = lm[np.clip(((0.5 - la / math.pi) * Wl / 2).astype(int), 0, Wl // 2 - 1), np.clip(((lo / (2 * math.pi) + 0.5) * Wl).astype(int), 0, Wl - 1)]
        mv = mk[np.clip(((0.5 - la / math.pi) * mk.shape[0]).astype(int), 0, mk.shape[0] - 1),
                np.clip(((lo / (2 * math.pi) + 0.5) * mk.shape[1]).astype(int), 0, mk.shape[1] - 1)]
        rgb = pal[li] * sh[..., None]
        on = (mv > 0)[..., None]
        rgb = np.where(on, np.array((70, 28, 8), np.float32) + np.array((185, 200, 190), np.float32) * mv[..., None], rgb)
        rgb = np.where(ins[..., None], rgb, 8)
        x0, y0 = 20 + (k % 2) * (T + 20), 80 + (k // 2) * (T + 34)
        sheet.paste(Image.fromarray(rgb.astype(np.uint8)), (x0, y0))
        dr.text((x0 + 4, y0 + T + 4), cap + ' — светлее: трещина появляется раньше', font=fnt(17), fill=(38, 42, 48))
    # --- разнесённый вид: грани от дальних к ближним
    c = unit(A * 0.75 + E1 * 0.55 + E2 * 0.35)
    r = unit(np.cross((0, 0, 1.0), c))
    u = np.cross(c, r)
    sun = unit(c + 0.6 * r + 0.5 * u)
    tris = []
    for m in meta:
        b = parts[m['name']]
        V = b['V'].astype(np.float64) + np.array(m['cen']) * (0.42 if m['code'] >= 3 else 0.30)
        f = b['F']
        fn = unit(np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]]))
        vis = fn @ c > 0.02
        col = np.where(b['M'][vis, None] == 1, np.array((66, 54, 46), np.float32), np.array(tint_of(m['code']), np.float32)) * (0.28 + 0.72 * np.clip(fn[vis] @ sun, 0, 1))[:, None]
        tv = V[f[vis]]
        tris.append((tv.mean(1) @ c, tv @ r, tv @ u, col))
    dep = np.concatenate([t[0] for t in tris])
    px = (np.concatenate([t[1] for t in tris]) / 1.75 * 0.5 + 0.5) * T
    py = (0.5 - np.concatenate([t[2] for t in tris]) / 1.75 * 0.5) * T
    col = np.concatenate([t[3] for t in tris]).astype(np.uint8)
    im = Image.new('RGB', (T, T), (8, 8, 8))
    d = ImageDraw.Draw(im)
    for i in np.argsort(dep):
        d.polygon([(px[i, 0], py[i, 0]), (px[i, 1], py[i, 1]), (px[i, 2], py[i, 2])], fill=tuple(int(v) for v in col[i]))
    x0, y0 = 20 + (T + 20), 80 + (T + 34)
    sheet.paste(im, (x0, y0))
    dr.text((x0 + 4, y0 + T + 4), 'Разнесено от центра: тёмное — свежие изломы', font=fnt(17), fill=(38, 42, 48))
    out = os.path.join(TMP, 'S2B_moon_crack_preview.png')
    sheet.save(out)
    return out


if __name__ == '__main__':
    P, F, fl, outer, lab, vol, cen = build()
    parts, meta = bodies(P, F, fl, outer, lab, vol, cen)
    M, HT, HL = mask(P, F, fl, outer)
    np.savez_compressed(os.path.join(EXP, 'moon_break.npz'), names=np.array([m['name'] for m in meta]),
                        **{'%s_%s' % (n, k): a for n, b in parts.items() for k, a in b.items()})
    info = dict(mode=MODE, seed=SEED, radius=1.0, real_radius_km=R_KM, focus_lon_lat=list(FOCUS), focus_dir=[round(float(x), 4) for x in A],
                focus2_dir=[round(float(x), 4) for x in E],
                focus2_lon_lat=[round(math.degrees(math.atan2(E[1], E[0])), 1), round(math.degrees(math.asin(E[2])), 1)],
                mask=dict(file='T_MoonBreak_CrackMask.png', size=[int(M.shape[1]), int(M.shape[0])], cover_pct=round(float((M > 0).mean() * 100), 2)),
                triangles=int(sum(m['triangles'] for m in meta)), bodies=meta)
    json.dump(info, open(os.path.join(EXP, 'moon_break.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for m in meta:
        log('%-14s %-22s %6.2f %% объёма, габарит %5d км, треугольников %6d' % (m['name'], m['kind'], m['volume_pct'], m['size_km'], m['triangles']))
    log('всего треугольников %d (внешних %d), маска закрашена на %.2f %%' % (info['triangles'], sum(m['outer_triangles'] for m in meta), info['mask']['cover_pct']))
    log('просмотр:', preview(P, M, HT, HL, parts, meta))
