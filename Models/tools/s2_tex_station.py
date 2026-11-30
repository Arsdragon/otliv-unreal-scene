# s2_tex_station.py — раскраска станции «Маяк» и набора разрушений (mayak_station, mayak_wreck); подключается из d_tex_rules.py.
#   python tools/d_tex.py mayak_station A   (и B, W, D)        python tools/d_tex.py mayak_wreck A
# Координаты — в осях детали (lp): корпус и ферма лежат в осях станции, крыло — от оси привода, антенна — от привода.
ST_PAL = {
    'st_white': ((0.80, 0.80, 0.78), 0.45, 0.0), 'st_blanket': ((0.78, 0.77, 0.73), 0.86, 0.0), 'st_mli': ((0.86, 0.60, 0.20), 0.24, 1.0),
    'st_frame': ((0.60, 0.62, 0.65), 0.36, 1.0), 'st_rail': ((0.80, 0.60, 0.22), 0.34, 1.0), 'st_cell': ((0.012, 0.020, 0.060), 0.12, 0.0),
    'st_back': ((0.60, 0.58, 0.54), 0.62, 0.0), 'st_rad': ((0.86, 0.86, 0.84), 0.30, 0.0), 'st_dark': ((0.05, 0.05, 0.055), 0.50, 0.0),
    'st_steel': ((0.42, 0.42, 0.44), 0.34, 1.0), 'st_cable': ((0.030, 0.030, 0.035), 0.55, 0.0), 'st_clamp': ((0.07, 0.19, 0.42), 0.62, 0.0),
    'st_amber': ((0.80, 0.42, 0.06), 0.50, 0.0), 'st_dish': ((0.84, 0.84, 0.82), 0.40, 0.0), 'st_hatch': ((0.74, 0.75, 0.74), 0.40, 0.0)}


def paint_station(g):
    base, rough, metal = palette(g, ST_PAL)
    H = np.zeros(len(base), np.float32)
    lp, wn = g['lp'], g['wn']
    ao = load_ao(g)
    q = lp + g['obj'][:, None].astype(np.float32) * 0.371
    x, y, z = lp[:, 0], lp[:, 1], lp[:, 2]
    nf, nm, nb = vnoise(q, 900, 91, 2), vnoise(q, 60, 92, 3), vnoise(q, 5, 93, 3)
    f32 = lambda m: m.astype(np.float32)
    pnt = f32(cls_mask(g, 'st_white', 'st_hatch', 'st_dish', 'st_rad'))
    met = f32(cls_mask(g, 'st_frame', 'st_rail', 'st_steel'))
    # --- краска: разнотон, редкие сколы, следы микрочастиц
    base *= (1 + pnt * ((nb - 0.5) * 0.07 + (nm - 0.5) * 0.03))[:, None]
    chip = pnt * sstep(0.82, 0.92, vnoise(q, 40, 94, 3)) * sstep(0.5, 0.75, vnoise(q, 7, 95, 2))
    base += (np.array((0.42, 0.43, 0.44), np.float32) - base) * (0.7 * chip)[:, None]
    metal += chip * 0.7
    H -= chip * 0.0002
    pit = pnt * (vnoise(q, 520, 96, 1) > 0.962)
    base *= (1 - 0.4 * pit)[:, None]
    # --- металл: анодировка, потёртости
    scuff = met * sstep(0.62, 0.86, vnoise(q, 80, 97, 2))
    rough += met * ((vnoise(q, 300, 98, 2) - 0.5) * 0.12 + scuff * 0.12)
    base *= (1 + met * ((vnoise(q, 120, 99, 2) - 0.5) * 0.08 + scuff * 0.10))[:, None]
    # --- ЭВТИ: мятая золотистая плёнка, простёжка
    mli = f32(cls_mask(g, 'st_mli'))
    if mli.any():
        cr = vnoise(q, 22, 101, 4)
        H += mli * ((cr - 0.5) * 0.006 + np.abs(vnoise(q, 80, 102, 3) - 0.5) * 0.003)
        rough += mli * ((nm - 0.5) * 0.16 + np.abs(cr - 0.5) * 0.25)
        base *= (1 + mli * (cr - 0.5) * 0.30)[:, None]
        st = np.minimum(np.abs((x / 0.19) % 1.0 - 0.5), np.abs(((np.arctan2(y, z) * 1.2) / 0.19) % 1.0 - 0.5)) * 0.19
        st = mli * sstep(0.004, 0.001, st)
        H -= st * 0.001
        base *= (1 - 0.25 * st)[:, None]
    # --- чехлы из ткани: стёжка ромбом, плетение
    bl = f32(cls_mask(g, 'st_blanket'))
    if bl.any():
        ar = np.arctan2(y, z) * 1.2
        d1, d2 = np.abs(((x + ar) / 0.12) % 1.0 - 0.5) * 0.12, np.abs(((x - ar) / 0.12) % 1.0 - 0.5) * 0.12
        sq = bl * sstep(0.004, 0.001, np.minimum(d1, d2))
        H += bl * ((nf - 0.5) * 0.0002 + np.minimum(d1, d2) * 0.05) - sq * 0.0008
        base *= (1 - 0.18 * sq)[:, None]
        base *= (1 + bl * (nm - 0.5) * 0.06)[:, None]
    ink = np.array((0.04, 0.04, 0.045), np.float32)
    amber = np.array((0.72, 0.36, 0.05), np.float32)
    if ID == 'mayak_station' and ATL == 'A':              # --- корпус: швы панелей и крепёж, надписи
        o = 'mayak_body'
        rr, ang = np.hypot(y, z), np.arctan2(y, z)
        hull = f32(cls_mask(g, 'st_white') & obj_mask(g, o)) * (np.abs(rr - 1.2) < 0.012) * (np.abs(x) < 1.76)
        sx = np.abs(((x + 0.11) / 0.575) % 1.0 - 0.5) * 0.575                # кольцевые швы
        sa = np.abs((np.degrees(ang) / 45.0 + 0.5) % 1.0 - 0.5) * math.radians(45.0) * 1.2      # продольные швы, через 45°
        seam = hull * sstep(0.004, 0.0015, np.minimum(sx, sa))
        H -= seam * 0.0008
        base *= (1 - 0.5 * seam)[:, None]
        along = np.where(sx < sa, ang * 1.2, x)
        riv = hull * sstep(0.026, 0.018, np.minimum(sx, sa)) * (np.minimum(sx, sa) > 0.010) * (np.abs((along / 0.115) % 1.0 - 0.5) < 0.06)
        base *= (1 - 0.35 * riv)[:, None]
        H += riv * 0.0004
        for a in (-40.0, 140.0):                          # название: на скате к зрителю (читается от мачты) и на обратном боку снизу
            n = np.array((0, math.sin(math.radians(a)), math.cos(math.radians(a))), np.float32)
            v = np.array((0, -math.cos(math.radians(a)), math.sin(math.radians(a))), np.float32) * (1 if a < 0 else -1)
            u = np.cross(v, n)
            put_text(g, base, o, 'МАЯК', tuple(n * 1.2005 + np.array((-0.11, 0, 0), np.float32)), tuple(u), tuple(v), 0.26, ink, hull, k=0.92)
        hat = f32(cls_mask(g, 'st_hatch') & obj_mask(g, o))
        put_text(g, base, o, 'ШЛЮЗ', (-1.15, -0.26, 1.8305), (-1, 0, 0), (0, -1, 0), 0.075, ink, hat, k=0.9)
        put_text(g, base, o, 'ОТКРЫВАТЬ ПРИ НУЛЕВОМ ДАВЛЕНИИ', (-1.15, 0.30, 1.8305), (-1, 0, 0), (0, -1, 0), 0.021, amber, hat, k=0.9)
        ring = hat * sstep(0.004, 0.002, np.abs(np.hypot(x + 1.15, y) - 0.40))
        base += (amber - base) * (0.8 * ring)[:, None]
    if ID == 'mayak_station' and ATL == 'B':
        o = 'mb_arms'
        am = f32(cls_mask(g, 'st_amber') & obj_mask(g, o))
        for sg in (-1, 1):
            put_text(g, base, o, 'ПРИВОД КРЫЛА', (sg * 5.1, -0.3455, 0.05), (1, 0, 0), (0, 0, 1), 0.030, ink, am)
            put_text(g, base, o, '27 В · НЕ ВСТАВАТЬ', (sg * 5.1, -0.3455, -0.02), (1, 0, 0), (0, 0, 1), 0.022, ink, am)
    cell = f32(cls_mask(g, 'st_cell'))
    if cell.any():                                        # --- солнечные элементы: сетка 80 × 160 мм, шинки, разнотон по элементам
        ax_, ay_ = np.abs(x), y
        cx, cy = ax_ / 0.0805, ay_ / 0.161
        gx, gy = np.abs(cx % 1.0 - 0.5) * 0.0805, np.abs(cy % 1.0 - 0.5) * 0.161
        gap = cell * sstep(0.0385, 0.0395, np.maximum(gx, gy * 0.5))
        gap = np.maximum(gap, cell * sstep(0.0787, 0.0797, gy))
        idc = np.floor(cx) * 13.0 + np.floor(cy) * 7.0
        tone = (np.sin(idc * 12.9898) * 43758.5453) % 1.0
        base *= (1 + cell * (tone - 0.5) * 0.5)[:, None]
        bus = cell * sstep(0.0016, 0.0008, np.abs(gx - 0.020)) * (1 - gap)
        base += (np.array((0.42, 0.43, 0.45), np.float32) - base) * (0.75 * np.maximum(gap, bus * 0.6))[:, None]
        rough += cell * (gap * 0.3 + (nm - 0.5) * 0.04)
        H -= gap * 0.0003
    bk = f32(cls_mask(g, 'st_back'))
    if bk.any():                                          # --- тыл панелей: подложка, ленты, проводка
        tp = bk * sstep(0.012, 0.009, np.abs((np.abs(x) / 0.355) % 1.0 - 0.5) * 0.355)
        base += (np.array((0.62, 0.42, 0.16), np.float32) - base) * (0.6 * tp)[:, None]
        wr = bk * sstep(0.004, 0.002, np.abs((y / 0.67) % 1.0 - 0.5) * 0.67)
        base *= (1 - 0.6 * wr)[:, None]
        base *= (1 + bk * (nm - 0.5) * 0.08)[:, None]
    rd = f32(cls_mask(g, 'st_rad'))
    if rd.any():                                          # --- радиаторы: трубки и секции
        tb = np.abs(((x + 0.05) / 0.2) % 1.0 - 0.5) * 0.2
        H += rd * np.exp(-(tb / 0.012) ** 2) * 0.0012
        sec = rd * sstep(0.004, 0.002, np.abs(((z + 0.55) / 0.7) % 1.0 - 0.5) * 0.7)
        H -= sec * 0.0006
        base *= (1 - 0.35 * sec)[:, None]
        rough += rd * (nm - 0.5) * 0.08
    dh = f32(cls_mask(g, 'st_dish'))
    if dh.any() and 'station' in LAY and LAY['station'].get('dish'):                    # --- зеркало антенны: швы лепестков и кольцо
        a = np.array(LAY['station']['dish']['axis'], np.float32)
        e1 = np.cross(a, np.array((1, 0, 0), np.float32))
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a, e1)
        rel = lp - a * 0.30
        rr2 = np.hypot(rel @ e1, rel @ e2)
        pa = np.arctan2(rel @ e2, rel @ e1)
        seam = dh * sstep(0.004, 0.002, np.abs((pa / (math.pi / 6) + 0.5) % 1.0 - 0.5) * (math.pi / 6) * rr2) * (rr2 > 0.2)
        seam = np.maximum(seam, dh * sstep(0.004, 0.002, np.abs(rr2 - 0.7)))
        H -= seam * 0.0005
        base *= (1 - 0.35 * seam)[:, None]
    cab = f32(cls_mask(g, 'st_cable'))
    base += (cab * (np.sin((x + y * 0.7 + z) * 2 * np.pi / 0.25) > 0.985) * 0.45)[:, None]         # маркировка кабелей
    if ID == 'mayak_wreck':                               # --- обломки: копоть и рваные края
        burn = sstep(0.55, 0.8, vnoise(q, 3, 111, 3)) * (0.6 + 0.4 * nm)
        base *= (1 - 0.55 * burn)[:, None]
        rough += 0.2 * burn
        metal *= (1 - 0.4 * burn)
    occ = np.clip((0.85 - ao) / 0.5, 0, 1)
    base *= (1 - 0.18 * occ * pnt)[:, None]
    base *= (0.84 + 0.16 * ao)[:, None]
    write_maps(g, PREFIX, base, np.clip(rough, 0.04, 1), np.clip(metal, 0, 1), H, ao)
