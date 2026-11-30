# s2_tex_relay.py — раскраска блока ретранслятора БР-2 (mayak_relay); подключается из d_tex_rules.py после s2_tex.py.
#   python tools/d_tex.py mayak_relay A      (и R, M, D)
# Надписи в нише и на плитах модулей читаются с места работы (метка eye_work): строка идёт к −X, верх строки — к −Y.
R2_PAL = {
    'r_paint': ((0.80, 0.80, 0.78), 0.42, 0.0), 'r_door': ((0.80, 0.80, 0.78), 0.42, 0.0), 'r_mli': ((0.86, 0.60, 0.20), 0.24, 1.0),
    'r_metal': ((0.62, 0.64, 0.66), 0.38, 1.0), 'r_rail': ((0.80, 0.60, 0.22), 0.34, 1.0), 'r_array': ((0.13, 0.14, 0.15), 0.62, 0.0),
    'r_bay': ((0.085, 0.09, 0.095), 0.46, 1.0), 'r_module': ((0.30, 0.32, 0.34), 0.42, 1.0), 'r_plate': ((0.68, 0.70, 0.70), 0.50, 0.0),
    'r_conn': ((0.46, 0.48, 0.40), 0.36, 1.0), 'r_cable': ((0.030, 0.030, 0.035), 0.55, 0.0), 'r_clamp': ((0.07, 0.19, 0.42), 0.62, 0.0),
    'r_rubber': ((0.030, 0.030, 0.032), 0.80, 0.0), 'r_label': ((0.86, 0.86, 0.82), 0.50, 0.0), 'r_amber': ((0.80, 0.42, 0.06), 0.50, 0.0),
    'r_truss': ((0.60, 0.62, 0.65), 0.36, 1.0), 'r_steel': ((0.42, 0.42, 0.44), 0.34, 1.0)}
UW, VW = (-1, 0, 0), (0, -1, 0)                         # строка и верх строки для взгляда с места работы
MOD_TXT = (('А1', 'ПРИЁМНИК', 'БР-2.01.100'), ('А2', 'ГЕТЕРОДИН', 'БР-2.01.200'), ('А3', 'УСИЛИТЕЛЬ', 'БР-2.01.300'))


def paint_relay(g):
    base, rough, metal = palette(g, R2_PAL)
    H = np.zeros(len(base), np.float32)
    lp = g['lp']
    ao = load_ao(g)
    R = LAY['relay']
    z1, z0 = R['z1'], R['z0']
    q = lp + g['obj'][:, None].astype(np.float32) * 0.371
    x, y, z = lp[:, 0], lp[:, 1], lp[:, 2]
    nf, nm, nb = vnoise(q, 1800, 71, 2), vnoise(q, 150, 72, 3), vnoise(q, 18, 73, 3)
    pnt = cls_mask(g, 'r_paint', 'r_door', 'r_plate').astype(np.float32)
    met = cls_mask(g, 'r_metal', 'r_rail', 'r_truss', 'r_steel', 'r_conn', 'r_module', 'r_bay').astype(np.float32)
    # --- краска: «апельсиновая корка», редкие сколы до металла, следы микрочастиц
    H += pnt * (nf - 0.5) * 0.00006
    chip = pnt * sstep(0.80, 0.90, vnoise(q, 85, 74, 3)) * sstep(0.45, 0.70, vnoise(q, 14, 75, 2))
    base += (np.array((0.42, 0.43, 0.44), np.float32) - base) * (0.8 * chip)[:, None]
    metal += chip * 0.8
    H -= chip * 0.00012
    pit = pnt * (vnoise(q, 1100, 76, 1) > 0.955)
    base *= (1 - 0.45 * pit)[:, None]
    base *= (1 + pnt * (nb - 0.5) * 0.05)[:, None]
    # --- металл: анодировка, потёртости, тонкие риски
    scuff = met * sstep(0.62, 0.86, vnoise(q, 170, 77, 2))
    rough += met * ((vnoise(q, 650, 78, 2) - 0.5) * 0.12 + scuff * 0.12)
    base *= (1 + met * ((vnoise(q, 260, 79, 2) - 0.5) * 0.08 + scuff * 0.10))[:, None]
    H += met * (vnoise(q, 900, 80, 1, stretch=(0.15, 1, 1)) - 0.5) * 0.00003
    if ATL == 'A':
        mli = cls_mask(g, 'r_mli').astype(np.float32)                        # ЭВТИ: мятая золотистая плёнка, прострочка, заплаты ленты
        cr = vnoise(q, 42, 81, 4)
        H += mli * ((cr - 0.5) * 0.0042 + np.abs(vnoise(q, 150, 82, 3) - 0.5) * 0.0020)
        rough += mli * ((nm - 0.5) * 0.16 + np.abs(cr - 0.5) * 0.25)
        base *= (1 + mli * (cr - 0.5) * 0.30)[:, None]
        st = np.zeros(len(base), np.float32)
        for a, b in ((x, z), (y, z)):                                        # простёжка: один раз, даже где сетки двух проекций совпали
            ln = np.minimum(np.abs((a / 0.118) % 1.0 - 0.5), np.abs(((b - z0) / 0.118) % 1.0 - 0.5)) * 0.118
            st = np.maximum(st, mli * sstep(0.0022, 0.0006, ln) * (np.sin((a + b) * 2 * np.pi / 0.006) > -0.3))
        H -= st * 0.0006
        base *= (1 - 0.25 * st)[:, None]
        tape = mli * sstep(0.60, 0.66, vnoise(q * np.array((1, 1, 6), np.float32), 9, 83, 1)) * sstep(0.5, 0.6, vnoise(q, 5, 84, 1))
        base += (np.array((0.93, 0.74, 0.34), np.float32) - base) * (0.6 * tape)[:, None]
        rough += tape * 0.12
        arr = cls_mask(g, 'r_array').astype(np.float32)                      # антенные решётки: сетка излучателей под радиопрозрачной крышкой
        cell = np.minimum(np.abs((x / 0.035) % 1.0 - 0.5), np.abs((z / 0.035) % 1.0 - 0.5)) * 0.035
        H -= arr * sstep(0.0012, 0.0004, cell) * 0.00025
        base *= (1 + arr * (sstep(0.006, 0.010, cell) * 0.10 + (nm - 0.5) * 0.08))[:, None]
        o = 'rb_housing'
        hx = R['bw'] / 2 + 0.0005
        side = (cls_mask(g, 'r_paint') & obj_mask(g, o)).astype(np.float32)
        put_text(g, base, o, 'БР-2', (hx, 0.0, z1 - 0.115), (0, 1, 0), (0, 0, 1), 0.085, INK, side, k=0.92)
        # атлас корпуса редкий (≈ 600 пикс/м): надписи крупные, в две строки
        put_text(g, base, o, 'БЛОК РЕТРАНСЛЯТОРА', (hx, 0.0, z1 - 0.200), (0, 1, 0), (0, 0, 1), fit_h('БЛОК РЕТРАНСЛЯТОРА', 0.026, 0.50), INK, side, k=0.9)
        put_text(g, base, o, 'СТАНЦИЯ «МАЯК»', (hx, 0.0, z1 - 0.240), (0, 1, 0), (0, 0, 1), fit_h('СТАНЦИЯ «МАЯК»', 0.026, 0.50), INK, side, k=0.9)
    if ATL == 'R':
        o = 'rb_rails'
        rl = cls_mask(g, 'r_rail').astype(np.float32)
        ry, rz, x0, x1 = R['rail'][2], R['rail'][3], R['rail'][0], R['rail'][1]
        main = rl * (np.hypot(y - ry, z - rz) < 0.02)
        wear = main * sstep(0.30, 0.0, np.minimum(np.abs(x - 0.685), np.abs(x - 1.145)) / 0.22) * (0.5 + 0.5 * vnoise(q, 60, 85, 2))
        base += (np.array((0.74, 0.70, 0.60), np.float32) - base) * (0.35 * wear)[:, None]      # вытертая руками анодировка
        rough -= wear * 0.10
        dm = (0.5 - np.abs(((x - x0) / 0.25) % 1.0 - 0.5)) * 0.25             # расстояние до ближайшей метки (кольца через 25 см)
        mark = main * sstep(0.004, 0.003, dm)
        base *= (1 - 0.86 * mark)[:, None]
        metal *= (1 - mark)
        n = np.array((0, 0.378, 0.926), np.float32)                           # к глазу eye_rail; между метками 0,86 и 1,11 и между ладонями
        put_text(g, base, o, 'ПОРУЧЕНЬ РМ-1 · 900 Н', (0.975, ry + n[1] * 0.017, rz + n[2] * 0.017), (-1, 0, 0), (0, -0.926, 0.378), 0.0105, INK, main, k=0.9)
    if ATL == 'M':
        bay = 'rb_bay'
        bayf = (cls_mask(g, 'r_bay') & obj_mask(g, bay)).astype(np.float32)
        streak = bayf * sstep(0.55, 0.85, vnoise(q, 40, 86, 3, stretch=(1, 1, 5)))
        base += (np.array((0.20, 0.21, 0.22), np.float32) - base) * (0.35 * streak)[:, None]
        zf = z1 - R['bay'][2]
        bd = R['bay'][1] / 2
        ys = 0.085
        lb = 'rb_bay_labels'                                                  # планка разъёмов и таблички — карта высокой плотности
        strip = (cls_mask(g, 'r_metal') & obj_mask(g, lb)).astype(np.float32)
        conn = (cls_mask(g, 'r_conn') & obj_mask(g, bay)).astype(np.float32)
        # полоса верхней кромки между комингсом (y = −0,222) и уголком каркаса (y = −0,285): строка вдоль X помещается только здесь
        put_text(g, base, 'rb_top', 'ЗОНА РАБОТЫ · ФАЛ НА КОЛЬЦО', (0.0, -0.255, z1 + 0.0005), UW, VW, 0.014, np.array((0.72, 0.36, 0.05), np.float32),
                 obj_mask(g, 'rb_top').astype(np.float32), k=0.9)
        for k in range(6):
            xk = -0.25 + 0.1 * k
            put_text(g, base, lb, 'Х%d' % (6 - k), (xk, ys - 0.0225, zf + 0.0245), UW, VW, 0.0065, INK, strip, k=0.9)
            near = conn * (np.hypot(x - xk, y - ys) < 0.019) * (np.hypot(x - xk, y - ys) > 0.0155)
            H += near * np.sin(np.arctan2(y - ys, x - xk) * 44) * 0.00016                     # накатка гаек разъёмов
        lab = (cls_mask(g, 'r_label') & obj_mask(g, lb)).astype(np.float32)
        yw = bd - 0.0024                                                      # таблички на стенке +Y: верх строки — вниз, к дну ниши
        ud, vd = (-1, 0, 0), (0, 0, -1)                                       # (так строка не перевёрнута для взгляда с eye_work)
        put_text(g, base, lb, 'БЛОК РЕТРАНСЛЯТОРА БР-2', (-0.19, yw, z1 - 0.036), ud, vd, 0.0095, INK, lab)
        put_text(g, base, lb, 'ЗАВ. № 0417 · 27 В · 18 А', (-0.19, yw, z1 - 0.017), ud, vd, 0.0072, INK, lab)
        amb = (cls_mask(g, 'r_amber') & obj_mask(g, lb)).astype(np.float32)
        put_text(g, base, lb, '27 В', (0.24, yw, z1 - 0.030), ud, vd, 0.011, INK, amb)
        cab = cls_mask(g, 'r_cable').astype(np.float32)
        H += cab * (nf - 0.5) * 0.00005
        base += (cab * (np.sin((x * 0.3 + y + z) * 2 * np.pi / 0.09) > 0.985) * 0.5)[:, None]   # маркировка кабелей
    if ATL == 'N':
        rough += cls_mask(g, 'r_module') * (nm - 0.5) * 0.1
        for k, (tid, tname, tnum) in enumerate(MOD_TXT):
            o = 'rb_module_A%d_face' % (k + 1)                # лицевая плита — отдельная карта высокой плотности
            if o not in g['names']:
                continue
            m = obj_mask(g, o)
            pl = (m & cls_mask(g, 'r_plate')).astype(np.float32)
            ll = lp[m]
            edge = sstep(0.0007, 0.0002, np.abs(rrect_sdf(ll[:, 0], ll[:, 1], R['mod'][0] - 0.006, R['mod'][1] - 0.006, 0.006)))
            base[m] += (INK - base[m]) * (edge * pl[m] * 0.85)[:, None]
            put_text(g, base, o, tid, (0.030, -0.080, 0.0042), UW, VW, 0.024, INK, pl)          # левее невыпадающего винта (0,068; −0,091)
            put_text(g, base, o, tname, (0.0, -0.012, 0.0042), UW, VW, cap_h(tname, 0.0118), INK, pl)
            put_text(g, base, o, tnum, (0.0, 0.010, 0.0042), UW, VW, 0.0068, INK, pl, k=0.85)
            put_text(g, base, o, 'РАБОТА', (0.062, 0.066, 0.0042), UW, VW, 0.0046, INK, pl, k=0.85)
            put_text(g, base, o, 'КОНТР', (0.034, 0.066, 0.0042), UW, VW, 0.0046, INK, pl, k=0.85)
            amber = np.array((0.72, 0.36, 0.05), np.float32)
            put_text(g, base, o, 'ВЕРХ', (-0.052, -0.084, 0.0042), UW, VW, 0.0062, amber, pl, k=0.9)
            dx, dy = ll[:, 0] + 0.068, ll[:, 1] + 0.084                       # стрелка-треугольник остриём к −Y (знака ▲ в шрифте нет)
            tri = (np.abs(dy) < 0.003) & (np.abs(dx) < 0.6 * (dy + 0.003))
            base[m] += (amber - base[m]) * (tri * pl[m] * 0.9)[:, None]
    if ATL == 'D':
        o = 'rb_door'
        dr = (cls_mask(g, 'r_door')).astype(np.float32)
        top = dr * (wn_local(g, o, (0, 0, 1)) > 0.7)
        amber = np.array((0.72, 0.36, 0.05), np.float32)
        put_text(g, base, o, 'БР-2', (0.331, -0.105, 0.0065), UW, VW, 0.060, INK, top, k=0.92)
        put_text(g, base, o, 'СЕРВИСНАЯ ПАНЕЛЬ', (0.331, -0.040, 0.0065), UW, VW, 0.019, INK, top, k=0.9)
        put_text(g, base, o, 'НЕ ОТКРЫВАТЬ ПОД НАПРЯЖЕНИЕМ', (0.331, 0.045, 0.0065), UW, VW, 0.013, amber, top, k=0.92)
        hz = top * sstep(0.004, 0.003, np.abs(np.abs(y) - 0.185)) * (((x + y) / 0.03) % 1.0 < 0.5) * (x > 0.03) * (x < 0.63)
        base += (amber - base) * (0.9 * hz)[:, None]                                        # предупредительная кайма по краям
        lab = cls_mask(g, 'r_label').astype(np.float32)
        u, v, zc = (0, 1, 0), (1, 0, 0), -0.0124                             # памятка 0,25 (X) × 0,33 (Y) с центром x = 0,351
        steps = ('1  СНЯТЬ ПИТАНИЕ: РАЗЪЁМ Х1', '2  ОТВЕРНУТЬ ДВА ВИНТА МОДУЛЯ', '3  ВЫНУТЬ МОДУЛЬ ЗА РУЧКУ', '4  НОВЫЙ МОДУЛЬ — ДО УПОРА',
                 '5  ЗАТЯНУТЬ ВИНТЫ, ПОДАТЬ ПИТАНИЕ')
        put_text(g, base, o, 'ПОРЯДОК ЗАМЕНЫ МОДУЛЯ', (0.452, 0.0, zc), u, v, fit_h('ПОРЯДОК ЗАМЕНЫ МОДУЛЯ', 0.014, 0.29), INK, lab)
        hs = min(fit_h(t, 0.011, 0.29) for t in steps) * 0.86                 # одна высота букв на все строки
        for k, t in enumerate(steps):
            put_text(g, base, o, t, (0.410 - 0.034 * k, -0.148, zc), u, v, cap_h(t, hs), INK, lab, 'l', 0.9)
        idx = np.nonzero(lab > 0)[0]
        ln = (np.abs(lp[idx, 0] - 0.435) < 0.0007) & (np.abs(lp[idx, 1]) < 0.148)
        base[idx[ln]] = INK
        rub = cls_mask(g, 'r_rubber').astype(np.float32)
        H += rub * (nf - 0.5) * 0.0001
    occ = np.clip((0.85 - ao) / 0.5, 0, 1)
    base *= (1 - 0.18 * occ * pnt)[:, None]
    base *= (0.84 + 0.16 * ao)[:, None]
    write_maps(g, PREFIX, base, np.clip(rough, 0.04, 1), np.clip(metal, 0, 1), H, ao)


def fit_h(text, h, wmax):
    """Высота строки не больше h — такая, чтобы надпись уместилась в ширину wmax (метры)."""
    img = text_img(text)
    return min(h, wmax * img.shape[0] / img.shape[1])


def cap_h(text, h):
    """Высота строки, при которой прописные буквы имеют высоту h: строки с Й и Ё выше обычных, и без поправки их буквы мельче."""
    return h * text_img(text).shape[0] / text_img('Н').shape[0]


def wn_local(g, name, d):
    """Косинус между нормалью текселя и направлением d, заданным в осях детали name."""
    return g['wn'] @ local_dir(g, name, d)
