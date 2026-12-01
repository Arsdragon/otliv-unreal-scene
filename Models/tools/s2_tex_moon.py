# s2_tex_moon.py — раскраска осколков Луны (moon_frags, moon_frag_hero); подключается из d_tex_rules.py.
#   python tools/d_tex.py moon_frags A   (и B)        python tools/d_tex.py moon_frag_hero A   (и B)
# Всё рисуется по 3D-координатам в долях размера осколка (lp / size), поэтому рисунок не рвётся на стыках клеток развёртки.
# Свежий излом — тёмная порода: слои, светлые прожилки, трещины, блёстки сколов. Старая поверхность — серый реголит
# с пятнами и мелкими кратерами; под ней на изломе — светлая полоса раздробленной породы.


def _hash01(ix, iy, seed):
    n = (ix * 73856093) ^ (iy * 19349663) ^ (seed * 83492791 + 1013904223)
    n = (n ^ (n >> 13)) * 1274126177
    return (((n >> 7) & 0xFFFF) / 65535.0).astype(np.float32)


def crater_field(x, y, cell, seed, dens=0.75):
    """Мелкие кратеры на плоскости (x, y): высота (в единицах x, y) и свежие выбросы у вала (0…1)."""
    gx, gy = np.floor(x / cell).astype(np.int64), np.floor(y / cell).astype(np.int64)
    h, fr = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            ix, iy = gx + dx, gy + dy
            r1, r2, r3, r4, r5 = (_hash01(ix, iy, seed + k) for k in range(5))
            rad = cell * (0.10 + 0.34 * r4 ** 2.2)
            d = np.hypot(x - (ix + 0.2 + 0.6 * r1) * cell, y - (iy + 0.2 + 0.6 * r2) * cell) / rad
            ex = r3 < dens
            h += ex * rad * (-0.24 * np.clip(1 - d * d, 0, 1) + 0.055 * np.exp(-((d - 1.0) / 0.2) ** 2))
            fr += ex * (r5 > 0.55) * np.exp(-((d - 1.1) / 0.35) ** 2)
    return h, np.clip(fr, 0, 1)


def paint_frags(g):
    FR = LAY['frag']
    M = len(g['cls'])
    base, rough = np.zeros((M, 3), np.float32), np.full(M, 0.85, np.float32)
    metal, H = np.zeros(M, np.float32), np.zeros(M, np.float32)
    ao = load_ao(g)
    surf, frac = cls_mask(g, 'moon_surf'), cls_mask(g, 'moon_frac')
    ridge = lambda v: 1 - np.abs(2 * v - 1)
    for oi, name in enumerate(g['names']):
        m = g['obj'] == oi
        if not m.any() or name not in FR:
            continue
        fi = FR[name]
        sz, sd = fi['size'], int(fi['seed'])
        q = g['lp'][m] / sz
        qs = q + sd * 0.37
        # решётчатый шум на нормалях проступает сеткой прямых линий по осям детали: поворачиваем его оси и изгибаем
        # координаты более крупным шумом (искажение больше ячейки) — линии решётки перестают быть прямыми и ровными
        th = sd * 0.917
        Rm = np.array(((math.cos(th), -math.sin(th), 0), (math.sin(th) * 0.6, math.cos(th) * 0.6, -0.8), (math.sin(th) * 0.8, math.cos(th) * 0.8, 0.6)), np.float32)
        qr = qs @ Rm.T
        qw = qr + 0.09 * (np.stack([vnoise(qr, 5, 71 + k, 2) for k in range(3)], 1) - 0.5)
        n1, n2, n3, n4 = vnoise(qs, 3, 41, 4), vnoise(qw, 14, 42, 3), vnoise(qw * 1.07, 60, 43, 2), vnoise(qw * 0.93, 240, 44, 2)
        # --- свежий излом
        lay = q @ np.array(fi['strata'], np.float32) + 0.7 * (vnoise(qs, 1.7, 45, 2) * 2 - 1)
        band = vnoise(np.stack([lay * 0.5, np.zeros(len(q), np.float32), np.zeros(len(q), np.float32)], 1) + sd, 1.0, 46, 3)
        col = np.array((0.082, 0.076, 0.071), np.float32) * (0.70 + 0.45 * n1 + 0.35 * (band - 0.5))[:, None]
        col += (n2 - 0.5)[:, None] * np.array((0.012, 0.004, -0.006), np.float32)
        # (линии уровня шума в роли «прожилок» и «трещин» давали червяков и петли — убраны; вместо них россыпи светлых зёрен)
        vein = (vnoise(qs, 330, 47, 1) > 0.9) * sstep(0.5, 0.65, vnoise(qs, 7, 48, 2))
        col += np.array((0.16, 0.155, 0.145), np.float32) * (0.5 * vein)[:, None]
        crack = np.zeros(len(q), np.float32)
        glint = (vnoise(qs, 420, 50, 1) > 0.9) * sstep(0.5, 0.7, n2)                               # блёстки свежих сколов
        # тень на уступах слоёв — только у случайных слоёв и пятнами: линия на каждом слое давала «линованную бумагу»
        hk = (np.sin(np.floor(lay) * 12.9898 + sd * 0.731) * 43758.5453) % 1.0
        ledge = sstep(0.44, 0.5, np.abs((lay - np.floor(lay)) - 0.5)) * (hk > 0.65) * sstep(0.40, 0.70, vnoise(qs, 2, 54, 2))
        col *= (1 - 0.18 * ledge)[:, None]
        rgh = 0.80 + 0.14 * (n3 - 0.5) - 0.38 * glint
        hgt = sz * (0.010 * (n2 - 0.5) + 0.004 * (n3 - 0.5) + 0.0012 * (n4 - 0.5) - 0.002 * crack)
        # старая поверхность — не по треугольникам (их граница идёт «пилой»), а по точке: грань +Z у своей плоскости, нормаль вверх
        sw = np.zeros(len(q), np.float32)
        if fi.get('top_z') is not None:
            sw = (sstep(0.45, 0.68, g['wn'][m][:, 2]) * sstep(0.10, 0.04, (fi['top_z'] - g['lp'][m][:, 2]) / sz)).astype(np.float32)
        s = sw > 0.02
        if s.any():                                       # --- старая поверхность (только огромные осколки, грань +Z)
            cs = np.array((0.36, 0.355, 0.345), np.float32) * ((0.80 + 0.40 * vnoise(qs, 2.2, 51, 3)) * (1 - 0.28 * sstep(0.55, 0.72, vnoise(qs, 1.3, 52, 2))))[:, None]
            hc, fr = np.zeros(len(q), np.float32), np.zeros(len(q), np.float32)
            for cell, sdc in ((0.11, 61), (0.05, 62), (0.022, 63)):
                a_, b_ = crater_field(q[:, 0], q[:, 1], cell, sdc + sd)
                hc += a_
                fr = np.maximum(fr, b_ * (cell / 0.11) ** 0.3)
            cs *= (1 + 0.07 * fr * (0.4 + 0.6 * n2))[:, None]                                     # свежие выбросы чуть светлее
            dz = (fi['top_z'] - g['lp'][m][:, 2]) / sz       # под поверхностью на изломе — светлая полоса раздробленной породы
            reg = sstep(0.035, 0.005, dz) * (0.55 + 0.45 * n2)
            col += (np.array((0.26, 0.25, 0.24), np.float32) - col) * (0.45 * reg)[:, None]
            col = col * (1 - sw)[:, None] + cs * sw[:, None]
            rgh = rgh * (1 - sw) + (0.93 + 0.05 * (n3 - 0.5)) * sw
            hgt = hgt * (1 - sw) + sz * (hc + 0.0012 * (n3 - 0.5) + 0.0005 * (n4 - 0.5)) * sw
        base[m], rough[m], H[m] = col, rgh, hgt
    occ = np.clip((0.9 - ao) / 0.6, 0, 1)
    base *= ((1 - 0.35 * occ) * (0.8 + 0.2 * ao))[:, None]
    write_maps(g, PREFIX, np.clip(base, 0.004, 1), np.clip(rough, 0.2, 1), metal, H, ao)
