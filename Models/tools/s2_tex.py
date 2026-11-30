# s2_tex.py — правила раскраски моделей сцены 2 (подключается из d_tex_rules.py, работает в пространстве имён d_tex.py).
#   python tools/d_tex.py suit_fp A      (и G, C, H)
# Все размеры — метры; координаты — в осях детали (lp), поэтому рисунок не рвётся на стыках островов развёртки.
S2_PAL = {
    's_fabric': ((0.80, 0.80, 0.77), 0.86, 0.0), 's_fabric_grey': ((0.33, 0.34, 0.36), 0.82, 0.0), 's_hard': ((0.82, 0.82, 0.80), 0.35, 0.0),
    's_ring': ((0.60, 0.62, 0.65), 0.34, 1.0), 's_bellows': ((0.070, 0.072, 0.075), 0.62, 0.0), 's_amber': ((0.80, 0.40, 0.055), 0.72, 0.0),
    's_block': ((0.60, 0.62, 0.63), 0.46, 0.0), 's_panel': ((0.045, 0.048, 0.052), 0.52, 0.0), 's_label': ((0.84, 0.84, 0.80), 0.55, 0.0),
    's_metal': ((0.42, 0.42, 0.44), 0.36, 1.0), 's_rubber': ((0.030, 0.030, 0.032), 0.80, 0.0), 's_pad': ((0.40, 0.38, 0.34), 0.92, 0.0),
    's_helm': ((0.105, 0.11, 0.115), 0.66, 0.0), 's_strap': ((0.19, 0.20, 0.22), 0.74, 0.0), 's_tether': ((0.78, 0.42, 0.07), 0.76, 0.0),
    'm_chrome': ((0.93, 0.93, 0.93), 0.05, 1.0), 's_screen': ((0.70, 0.72, 0.68), 0.38, 0.0), 'm_steel': ((0.40, 0.40, 0.42), 0.36, 1.0),
    'm_alu': ((0.72, 0.73, 0.74), 0.30, 1.0), 'm_orange': ((0.80, 0.40, 0.055), 0.48, 0.0), 'c_knob': ((0.05, 0.05, 0.055), 0.50, 0.0),
    'c_placard': ((0.85, 0.85, 0.82), 0.55, 0.0), 's_dial': ((0.86, 0.86, 0.82), 0.45, 0.0), 's_foam': ((0.035, 0.035, 0.04), 0.95, 0.0),
    'g_fabric': ((0.78, 0.78, 0.76), 0.80, 0.0), 'g_palm': ((0.115, 0.12, 0.125), 0.62, 0.0), 'g_tip': ((0.085, 0.087, 0.09), 0.50, 0.0),
    'g_pad': ((0.19, 0.20, 0.21), 0.50, 0.0), 'g_ring': ((0.66, 0.68, 0.70), 0.34, 1.0), 'g_lock': ((0.30, 0.31, 0.33), 0.42, 1.0),
    'g_bellows': ((0.075, 0.077, 0.08), 0.58, 0.0), 'g_cuff': ((0.80, 0.79, 0.76), 0.82, 0.0), 'g_strap': ((0.20, 0.21, 0.23), 0.72, 0.0),
    'g_dark': ((0.02, 0.02, 0.02), 0.90, 0.0), 'g_orange': ((0.80, 0.40, 0.055), 0.62, 0.0)}
INK = np.array((0.03, 0.03, 0.035), np.float32)
PAINT = np.array((0.86, 0.86, 0.82), np.float32)


def prefix_mask(g, pre):
    ids = [i for i, n in enumerate(g['names']) if n.startswith(pre)]
    return np.isin(g['obj'], ids)


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def stitch(base, H, m, d, along, w=0.0045, pitch=0.0042, col=(0.60, 0.60, 0.58)):
    """Шов: валик по линии d = 0 и две строчки по бокам. m — вес текселей; d — поперёк шва, along — вдоль (метры)."""
    H += m * np.exp(-(d / 0.0028) ** 2) * 0.0005
    for s in (-1, 1):
        row = np.exp(-((d - s * w) / 0.0006) ** 2) * (np.sin(along * 2 * np.pi / pitch) > -0.2)
        H += m * row * 0.00025
        base += (np.array(col, np.float32) - base) * (m * row * 0.55)[:, None]
    H -= m * np.exp(-((np.abs(d) - w * 1.9) / 0.002) ** 2) * 0.0002


def put_text(g, base, obj, text, c, u, v, h, col=PAINT, only=None, align='c', k=1.0):
    """Надпись краской: c — центр (или левый край при align='l'), u — направление строки, v — верх строки (оси детали)."""
    if obj not in g['names']:
        return
    img = text_img(text)
    w = h * img.shape[1] / img.shape[0]
    c = np.array(c, np.float32) + (np.array(u, np.float32) * (w / 2) if align == 'l' else 0)
    m, cv = decal_text(g, obj, text, c, u, v, h, depth=0.012)
    if only is not None:
        cv = cv * only[m]
    base[m] += (np.array(col, np.float32) - base[m]) * (np.clip(cv, 0, 1) * k)[:, None]


ARM_ATL = ('FL', 'FR', 'GL', 'GR', 'HL', 'HR', 'GF')      # предплечья и кисти: у каждой детали свой атлас


def paint_suit(g):
    base, rough, metal = palette(g, S2_PAL)
    H = np.zeros(len(base), np.float32)
    lp, wn = g['lp'], g['wn']
    ao = load_ao(g)
    q = lp + g['obj'][:, None].astype(np.float32) * 0.371            # шум в осях детали: рисунок движется вместе со звеном
    x, y, z = lp[:, 0], lp[:, 1], lp[:, 2]
    nf, nm, nb = vnoise(q, 2400, 11, 2), vnoise(q, 170, 12, 3), vnoise(q, 22, 13, 3)
    fab = cls_mask(g, 's_fabric', 's_fabric_grey', 'g_fabric', 'g_cuff', 's_amber', 'g_orange').astype(np.float32)
    web = cls_mask(g, 's_strap', 'g_strap', 's_tether').astype(np.float32)
    met = cls_mask(g, 's_ring', 's_metal', 'g_ring', 'g_lock', 'm_steel', 'm_alu').astype(np.float32)
    rub = cls_mask(g, 's_bellows', 'g_bellows', 's_rubber').astype(np.float32)
    # --- ткань оболочки: плетение, мелкие и крупные складки, разнотон
    H += fab * ((nf - 0.5) * 0.00011 + (nm - 0.5) * 0.00038)
    base *= (1 + fab * ((nb - 0.5) * 0.07 + (nf - 0.5) * 0.05))[:, None]
    limb = (prefix_mask(g, 'sf_uparm') | prefix_mask(g, 'sf_forearm') | prefix_mask(g, 'sf_thigh') | prefix_mask(g, 'sf_shin')).astype(np.float32)
    sl = limb * cls_mask(g, 's_fabric', 's_amber')
    if sl.any():
        fold = vnoise(q, 30, 31, 3, stretch=(0.4, 0.4, 2.4))                 # кольцевые складки рукавов и штанин
        H += sl * (fold - 0.5) * 0.0030
        base *= (1 - sl * np.clip(0.5 - fold, 0, 1) * 0.16)[:, None]
        ang, rr = np.arctan2(y, x), np.hypot(x, y)
        stitch(base, H, sl, wrap(ang + np.pi / 2) * rr, z)                   # продольный шов с ладонной стороны
        for z0 in (-0.112, -0.236):
            stitch(base, H, sl * (prefix_mask(g, 'sf_forearm') | prefix_mask(g, 'sf_shin')), z - z0, ang * rr)
        for z0 in (-0.105, -0.232):
            stitch(base, H, sl * prefix_mask(g, 'sf_uparm'), z - z0, ang * rr)
        stitch(base, H, sl * prefix_mask(g, 'sf_thigh'), z + 0.30, ang * rr)
    tor = obj_mask(g, 'sf_torso').astype(np.float32) * cls_mask(g, 's_fabric')
    if tor.any():
        fold = vnoise(q, 16, 33, 3, stretch=(1.0, 1.0, 2.0))
        H += tor * (fold - 0.5) * 0.0022
        for x0 in (-0.215, 0.215):
            stitch(base, H, tor * (y < 0.11), x - x0, z)
        stitch(base, H, tor, z + 0.64, x)
        stitch(base, H, tor, z + 0.365, x)
    H += web * ((nf - 0.5) * 0.00018 + np.sin((x + y + z) * 2 * np.pi / 0.0016) * 0.00006)
    base *= (1 + web * (nm - 0.5) * 0.10)[:, None]
    # --- металл колец: анодировка, потёртости
    scuff = met * sstep(0.60, 0.86, vnoise(q, 190, 21, 2))
    rough += met * ((vnoise(q, 700, 16, 2) - 0.5) * 0.12 + scuff * 0.14)
    base *= (1 + met * ((vnoise(q, 300, 19, 2) - 0.5) * 0.08 + scuff * 0.10))[:, None]
    # --- гофра и резина
    H += rub * (nf - 0.5) * 0.00008
    base += (rub * (np.clip(ao - 0.55, 0, 1) * 0.05 + (nm - 0.5) * 0.012))[:, None]
    if ATL == 'B':
        sole = prefix_mask(g, 'sf_shin') & cls_mask(g, 's_rubber')
        dn = np.array([local_dir(g, n, (0, 0, -1)) for n in g['names']], np.float32)[g['obj']]
        tread = sole & ((wn * dn).sum(1) > 0.6)
        H -= tread * (np.sin(y * 2 * np.pi / 0.022) > 0.2) * 0.0022
    if ATL in ARM_ATL:
        paint_suit_arms(g, base, rough, metal, H, q, nf, nm, ao)
    if ATL == 'C':
        paint_suit_chest(g, base, rough, metal, H, q, nf, nm)
    if ATL == 'H':
        paint_suit_helmet(g, base, rough, metal, H, q, nf, nm)
    # --- носка: потемнение в складках и стыках, пятна на ткани
    occ = np.clip((0.85 - ao) / 0.5, 0, 1)
    base += (np.array((0.44, 0.42, 0.39), np.float32) - base) * (0.30 * occ * fab)[:, None]
    smudge = fab * sstep(0.56, 0.82, vnoise(q, 48, 17, 3)) * (0.10 if ATL in ARM_ATL else 0.05)
    base += (np.array((0.50, 0.48, 0.45), np.float32) - base) * smudge[:, None]
    base *= (0.84 + 0.16 * ao)[:, None]
    write_maps(g, PREFIX, base, np.clip(rough, 0.04, 1), np.clip(metal, 0, 1), H, ao)


def paint_suit_arms(g, base, rough, metal, H, q, nf, nm, ao):
    lp = g['lp']
    grip = cls_mask(g, 'g_palm', 'g_tip').astype(np.float32)
    peb = sstep(0.52, 0.70, vnoise(q, 900, 15, 1))                           # резина ладони и кончиков пальцев: пупырчатая фактура
    H += grip * peb * 0.00026
    rough += grip * (peb * 0.08 - 0.03)
    scuff = grip * sstep(0.62, 0.82, vnoise(q, 240, 18, 2))
    base += (np.array((0.20, 0.20, 0.21), np.float32) - base) * (0.5 * scuff)[:, None]
    rough += 0.10 * scuff
    gf = cls_mask(g, 'g_fabric').astype(np.float32)
    for j in LAY.get('joints', []):                                          # гофра на суставах пальцев
        idx = np.nonzero(obj_mask(g, j['obj']))[0]
        if not len(idx):
            continue
        d = lp[idx] - np.array(j['c'], np.float32)
        u = d @ np.array(j['t'], np.float32)
        near = (np.linalg.norm(d, axis=1) < j['r'] * 1.9) & (np.abs(u) < 0.0098)
        sel, uu = idx[near], u[near]
        rib = np.cos(uu / 0.0049 * 2 * np.pi) * (1 - (np.abs(uu) / 0.0098) ** 2) * gf[sel]
        H[sel] += rib * 0.00060
        base[sel] *= (1 - 0.14 * np.clip(-rib, 0, 1))[:, None]
    hands = prefix_mask(g, 'sf_hand').astype(np.float32) * gf                # кисть: складки ткани на тыле и швы по бокам пальцев
    H += hands * (vnoise(q, 90, 41, 3) - 0.5) * 0.0010
    scr = cls_mask(g, 's_screen')                                            # планшет-памятка на левом предплечье
    if scr.any():
        base[scr] *= (0.97 + 0.06 * nm[scr])[:, None]
        o, u, v = 'sf_forearm_L', (1, 0, 0), (0, 0, -1)
        put_text(g, base, o, 'ВЫХОД 14 · ЛИСТ 2', (-0.043, 0.0786, -0.1420), u, v, 0.0050, INK, scr, 'l')
        for k, t in enumerate(('1 ШЛЮЗ ЗАКРЫТ', '2 ФАЛ НА КОЛЬЦО', '3 БР-2 ПАНЕЛЬ ОТКР', '4 МОДУЛЬ А3 ЗАМЕНА', '5 КОНТРОЛЬ 27 В', '6 ПАНЕЛЬ ЗАКР')):
            put_text(g, base, o, t, (-0.043, 0.0786, -0.1520 - 0.0078 * k), u, v, 0.0046, INK, scr, 'l', 0.9)
        idx = np.nonzero(scr)[0]
        ln = (np.abs(lp[idx, 2] + 0.1468) < 0.0003) & (np.abs(lp[idx, 0]) < 0.044)
        base[idx[ln]] = INK
    blk = cls_mask(g, 's_block').astype(np.float32)
    rough += blk * (nm - 0.5) * 0.08


def paint_suit_chest(g, base, rough, metal, H, q, nf, nm):
    lp, o, op = g['lp'], 'sf_chest', 'sf_chest_panel'
    C = np.array(LAY['chest']['c'], np.float32)
    ux, uy = np.array((-1, 0, 0), np.float32), np.array(LAY['chest']['uy'], np.float32)
    un = np.cross(ux, uy)
    P = lambda px, py: C + ux * px + uy * py + un * 0.003
    blk = cls_mask(g, 's_block').astype(np.float32)
    H += blk * (vnoise(q, 1500, 51, 2) - 0.5) * 0.00006                      # «апельсиновая корка» краски
    chip = blk * sstep(0.74, 0.90, vnoise(q, 120, 52, 3)) * sstep(0.80, 0.55, load_ao(g))
    base += (np.array((0.36, 0.36, 0.37), np.float32) - base) * (0.5 * chip)[:, None]
    pan = cls_mask(g, 's_panel') & obj_mask(g, op)
    panf = pan.astype(np.float32)
    rel = lp - C
    px, py = rel @ ux, rel @ uy
    frame_ln = panf * sstep(0.0006, 0.0002, np.abs(rrect_sdf(px, py, 0.268, 0.120, 0.006)))
    base += (PAINT - base) * (frame_ln * 0.8)[:, None]
    for tx, t in ((-0.110, 'ВЕНТ'), (-0.074, 'ОБОГРЕВ'), (0.074, 'СВЯЗЬ'), (0.110, 'СВЕТ')):
        put_text(g, base, op, t, P(tx, 0.052), ux, uy, 0.0056, PAINT, panf)
    for tx, ty, t, h in ((0.0, -0.019, 'ДАВЛЕНИЕ · кПа', 0.0046), (-0.096, -0.058, 'РЕЖИМ', 0.0050), (-0.046, -0.050, 'КОНТР', 0.0040),
                         (-0.022, -0.050, 'СБРОС', 0.0040), (0.040, -0.050, 'О2', 0.0044), (0.064, -0.050, 'СО2', 0.0044), (0.088, -0.050, 'ФАЛ', 0.0044),
                         (0.110, 0.005, 'ВКЛ', 0.0036), (-0.110, 0.005, 'ВКЛ', 0.0036)):
        put_text(g, base, op, t, P(tx, ty), ux, uy, h * 1.15, PAINT, panf)
    dial = cls_mask(g, 's_dial')                                             # шкала манометра
    if dial.any():
        dx, dy = px - 0.0, py - 0.020
        rho, phi = np.hypot(dx, dy), np.degrees(np.arctan2(dx, dy))          # 0° — вверх (от себя), по часовой
        tick = np.zeros(len(base), bool)
        for k in range(-9, 10):
            long = k % 3 == 0
            tick |= (np.abs(wrap(np.radians(phi - k * 15)) * rho) < (0.00045 if long else 0.0003)) & (rho > (0.0205 if long else 0.0235)) & (rho < 0.0275)
        zone = (phi > 90) & (phi < 135) & (rho > 0.0282) & (rho < 0.0298)
        base[dial & zone] = (0.80, 0.30, 0.05)
        base[dial & tick] = INK
    lab = cls_mask(g, 's_label') & obj_mask(g, o)
    labf = lab.astype(np.float32)
    put_text(g, base, o, 'ЯНТАРЬ-4', (0.0, -0.2052, -0.396), (1, 0, 0), (0, -0.069, 0.998), 0.0125, INK, labf)
    put_text(g, base, o, '№ 07 · СТАНЦИЯ «МАЯК»', (0.0, -0.2046, -0.4085), (1, 0, 0), (0, -0.069, 0.998), 0.0050, INK, labf)
    teth = cls_mask(g, 's_tether').astype(np.float32)                        # лента фала: саржевое плетение
    H += teth * np.sin((lp[:, 0] * 1.0 + np.hypot(lp[:, 1], lp[:, 2]) * 0.6) * 2 * np.pi / 0.0021) * 0.00012
    base *= (1 + teth * (np.sin(lp[:, 0] * 2 * np.pi / 0.0105) > 0.82) * -0.35)[:, None]


def paint_suit_helmet(g, base, rough, metal, H, q, nf, nm):
    lp = g['lp']
    hm = LAY['helm']
    c = np.array(hm['center'], np.float32)
    pad = cls_mask(g, 's_pad').astype(np.float32)                            # накладки: стёганая ткань
    rel = lp - c
    u = np.arctan2(-rel[:, 0], -rel[:, 1]) * hm['R']
    v = rel[:, 2]
    qd = np.minimum(np.abs(((u + v) / 0.021) % 1.0 - 0.5), np.abs(((u - v) / 0.021) % 1.0 - 0.5))
    line = pad * sstep(0.07, 0.02, qd)
    H += pad * ((nf - 0.5) * 0.00012 + (vnoise(q, 150, 61, 3) - 0.5) * 0.0005) - line * 0.0009
    base *= (1 - line * 0.22 + pad * (nm - 0.5) * 0.10)[:, None]
    sh = cls_mask(g, 's_helm').astype(np.float32)                            # оболочка: матовая тёмная краска с мелким зерном
    H += sh * (vnoise(q, 1800, 62, 2) - 0.5) * 0.00005
    rough += sh * (nm - 0.5) * 0.10
    base *= (1 + sh * (vnoise(q, 60, 63, 3) - 0.5) * 0.16)[:, None]
    foam = cls_mask(g, 's_foam').astype(np.float32)
    H += foam * (vnoise(q, 1200, 64, 2) - 0.5) * 0.0004
