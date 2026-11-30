# s2_suit_parts.py — детали скафандра «Янтарь-4» (сцена 2, детализация). Выполняется из s2_suit_fp.py
# после kit.py, uvkit.py, partkit.py, dkit.py, s2_shape.py, s2_suit.py (в общем пространстве имён).
# Звенья строятся в своих осях: начало — шарнир, звено уходит вдоль −Z; +Y — тыльная сторона («спина» звена).
GS = 1.22                                # перчатка выхода крупнее перчатки пилота (pilot_gloves.py)
L_HAND_RAIL = 0.017 / GS                 # полуось поручня в осях хвата


def sleeve(L, r0, r1, mat_name='s_fabric', seed=0.0, wr=0.003, n=36, z0=0.0, bulge=()):
    """Мягкая оболочка звена со складками: от z = −z0 до −(z0 + L)."""
    m = max(8, int(L / 0.011))
    rings = []
    for k in range(m + 1):
        t = k / m
        h = z0 + L * t
        r = r0 + (r1 - r0) * t + sum(a * math.exp(-((h - hc) / hw) ** 2) for hc, hw, a in bulge)
        e = math.sin(math.pi * t) ** 0.5
        ring = []
        for j in range(n):
            a = 2 * math.pi * j / n
            w = wr * e * (0.55 * math.sin(3 * a + 41 * h + seed) + 0.30 * math.sin(5 * a - 73 * h + 1.3 * seed)
                          + 0.28 * math.sin(2 * a + 150 * h + 2.1 * seed))
            ring.append(((r + w) * math.cos(a), (r + w) * math.sin(a), -h))
        rings.append(ring)
    return loft('_', rings, closed=True, cap0=False, cap1=False, mat_name=mat_name, smooth=60)


def band(h0, h1, r, t=0.004, mat_name='s_ring', segs=40):
    """Кольцо (пояс) вокруг оси Z между z = −h0 и −h1, наружный радиус r."""
    c = min(t * 0.5, (h1 - h0) * 0.25)
    return revolve('_', [(r - t, -h0), (r - c, -h0), (r, -h0 - c), (r, -h1 + c), (r - c, -h1), (r - t, -h1)], segs, 'Z', (0, 0, 0),
                   mat_name, closed=True, cap=False)


def conv_ball(c, R, ribs=7, mat_name='s_bellows', segs=28):
    """Шарнир-гофра: шар с кольцевыми складками вокруг оси Z."""
    prof = [(0.0, R)]
    for k in range(1, 40):
        th = math.pi * k / 40
        rr = R * (1 + 0.035 * math.cos(2 * ribs * th))
        prof.append((rr * math.sin(th), rr * math.cos(th)))
    prof.append((0.0, -R))
    return revolve('_', prof, segs, 'Z', c, mat_name)


def frame_z(origin, down, y_hint):
    """Матрица звена: начало origin, −Z вдоль down, +Y — ближайшая к y_hint."""
    Z = -Vector(down).normalized()
    Y = Vector(y_hint) - Z * Z.dot(Vector(y_hint))
    Y.normalize()
    M = Matrix((Y.cross(Z), Y, Z)).transposed().to_4x4()
    M.translation = Vector(origin)
    return M


def part(parts, name, atlas, angle=58.0, dens=1.0, M=None):
    ob = merge(parts, name)
    shade(ob, 50)
    smart_uv(ob, atlas, angle=angle, dens=dens)
    if M is not None:
        ob.matrix_world = M
    return ob


# ------------------------------------------------------------------ руки и ноги
def build_uparm(side):
    P = [band(0.045, 0.072, 0.0775, 0.007), sleeve(0.275, 0.069, 0.063, seed=1.0 + side, z0=0.03),
         band(0.140, 0.190, 0.0725, 0.005, 's_amber'), band(0.282, 0.302, 0.0705, 0.006),
         conv_ball((0, 0, -L_UP), 0.0665)]
    return part(P, 'sf_uparm_' + ('L' if side > 0 else 'R'), 'A')


def build_forearm(side):
    P = [band(0.028, 0.050, 0.0715, 0.006), sleeve(0.258, 0.065, 0.058, seed=3.0 + side, z0=0.02, bulge=((0.09, 0.05, 0.004),)),
         band(0.262, 0.288, 0.0665, 0.008), band(0.255, 0.262, 0.0625, 0.004, 'g_bellows')]
    if side > 0:                                          # левая: планшет-памятка на тыле предплечья
        P += [band(0.128, 0.202, 0.0668, 0.003, 's_strap'),
              box('_', (0.108, 0.014, 0.078), (0, 0.070, -0.165), bevel=0.004, mat_name='s_block'),
              box('_', (0.094, 0.002, 0.064), (0, 0.0776, -0.165), mat_name='s_screen'),
              box('_', (0.010, 0.004, 0.006), (-0.040, 0.0772, -0.2005), bevel=0.001, mat_name='s_rubber'),
              box('_', (0.010, 0.004, 0.006), (-0.024, 0.0772, -0.2005), bevel=0.001, mat_name='s_rubber')]
    else:                                                 # правая: зеркальце на ремешке
        P += [band(0.186, 0.214, 0.0655, 0.003, 's_strap'),
              box('_', (0.030, 0.012, 0.030), (0, 0.066, -0.200), bevel=0.003, mat_name='s_block'),
              cyl('_', (0, 0.070, -0.200), (0, 0.076, -0.200), 0.0300, 28, 's_ring'),
              revolve('_', [(0.0, 0.0795), (0.012, 0.0790), (0.022, 0.0775), (0.0272, 0.0760), (0.0272, 0.0755), (0.0, 0.0755)], 28, 'Y',
                      (0, 0, -0.200), 'm_chrome')]
    # своя карта на весь атлас: две квадратные карты в одном атласе занимают только его половину
    return part(P, 'sf_forearm_' + ('L' if side > 0 else 'R'), 'FL' if side > 0 else 'FR')


def build_thigh(side):
    P = [band(0.050, 0.078, 0.1035, 0.008), sleeve(0.375, 0.095, 0.079, seed=5.0 + side, z0=0.03, wr=0.0035, n=40),
         band(0.385, 0.405, 0.0865, 0.006), conv_ball((0, 0, -0.43), 0.0805),
         box('_', (0.024, 0.105, 0.150), (side * 0.092, -0.005, -0.215), bevel=0.008, mat_name='s_fabric'),
         box('_', (0.008, 0.112, 0.052), (side * 0.103, -0.005, -0.166), bevel=0.003, mat_name='s_fabric'),
         box('_', (0.006, 0.030, 0.012), (side * 0.108, -0.005, -0.188), bevel=0.002, mat_name='s_metal')]
    return part(P, 'sf_thigh_' + ('L' if side > 0 else 'R'), 'B')


def build_shin(side):
    """Голень с ботинком: носок смотрит вдоль −Y звена."""
    P = [band(0.030, 0.052, 0.0835, 0.006), sleeve(0.345, 0.075, 0.064, seed=7.0 + side, z0=0.025, wr=0.003),
         band(0.366, 0.390, 0.0705, 0.007), conv_ball((0, 0, -0.42), 0.0625, ribs=5)]
    zb = -0.42
    rings = []                                            # верх ботинка: сечения от пятки к носку
    for y, w, h0, h1 in ((0.090, 0.050, -0.070, -0.012), (0.070, 0.058, -0.082, 0.020), (0.020, 0.064, -0.086, 0.034),
                         (-0.060, 0.066, -0.086, 0.006), (-0.130, 0.066, -0.086, -0.030), (-0.190, 0.060, -0.086, -0.044),
                         (-0.222, 0.044, -0.084, -0.058)):
        hc, hh = (h0 + h1) / 2, (h1 - h0) / 2
        rings.append([(w * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)), y, zb + hc + hh * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a)))
                      for a in (2 * math.pi * j / 20 for j in range(20))])
    P.append(loft('_', rings, closed=True, cap0=True, cap1=True, mat_name='s_fabric_grey', smooth=60))
    P += [box('_', (0.138, 0.320, 0.026), (0, -0.064, zb - 0.097), bevel=0.008, mat_name='s_rubber'),
          box('_', (0.128, 0.085, 0.016), (0, 0.050, zb - 0.116), bevel=0.004, mat_name='s_rubber'),
          box('_', (0.128, 0.150, 0.010), (0, -0.140, zb - 0.113), bevel=0.003, mat_name='s_rubber'),
          box('_', (0.126, 0.062, 0.052), (0, -0.196, zb - 0.062), bevel=0.020, segs=3, mat_name='s_rubber'),
          box('_', (0.132, 0.018, 0.012), (0, -0.030, zb - 0.012), bevel=0.003, mat_name='s_strap'),
          box('_', (0.030, 0.022, 0.014), (side * 0.060, -0.030, zb - 0.014), bevel=0.003, mat_name='s_metal')]
    return part(P, 'sf_shin_' + ('L' if side > 0 else 'R'), 'B')


# ------------------------------------------------------------------ кисти (на основе pilot_gloves.py)
_PG = {}


def _pg():
    """Функции сборки кисти из pilot_gloves.py (без запуска его сборки)."""
    if not _PG:
        ns = dict(globals())
        ns['__name__'] = 'pilot_gloves_lib'
        exec(compile(open(os.path.join(TOOLS, 'pilot_gloves.py'), encoding='utf-8').read(), 'pilot_gloves.py', 'exec'), ns)
        _PG.update(ns)
    return _PG


HAND_CFG = dict(
    grip=dict(a=L_HAND_RAIL, b=L_HAND_RAIL, phi_k=224.0, zs=(0.0375, 0.0125, -0.0125, -0.0350), sleeve=0.09,
              thenar=(-0.0150, 0.0300, 0.0240), thenar_r=(0.0150, 0.0240, 0.0200), thumb_in=(-1, 0, 0),
              thumb=((-0.0170, 0.0320, 0.0290), (0.0000, 0.0420, 0.0560), (0.0240, 0.0300, 0.0680), (0.0310, 0.0030, 0.0660))),
    free=dict(a=0.0330, b=0.0300, phi_k=214.0, zs=(0.0375, 0.0125, -0.0125, -0.0350), sleeve=0.09,
              thenar=(-0.0300, 0.0330, 0.0240), thenar_r=(0.0150, 0.0240, 0.0200), thumb_in=(-1, 0, 0),
              thumb=((-0.0320, 0.0340, 0.0280), (-0.0220, 0.0460, 0.0580), (0.0000, 0.0440, 0.0800), (0.0200, 0.0240, 0.0860))))


def hand_pivot(kind, F):
    """Точка шарнира запястья в осях хвата (без масштаба) — повторяет расчёт hand() из pilot_gloves.py."""
    c = HAND_CFG[kind]
    zc = (c['zs'][0] + c['zs'][3]) / 2
    F = Vector(F).normalized()
    w0 = Vector((-(c['a'] + 0.0172 + 0.001) - 0.0006, 0.070, zc + 0.004))
    return w0 + (Vector((0, 1, 0)) + F).normalized() * 0.020 + F * (0.022 + 0.034)


def build_hand(kind, side, F):
    """Кисть: kind = 'grip' (хват поручня) или 'free'; F — направление от запястья к локтю в осях хвата.
    Сетка — в осях хвата × GS с началом в шарнире запястья; левая — зеркальна по Z хвата. Возвращает (объект, суставы)."""
    pg = _pg()
    j0 = len(pg['JOINTS'])
    cfg = HAND_CFG[kind]
    parts = pg['hand'](cfg, Vector(F).normalized())
    drop = [o for o in parts if o.name.split('.')[0] in ('sleeve', 'cuffband', 'cuffmark', 'inside')]
    parts = [o for o in parts if o not in drop]
    for o in drop:
        bpy.data.objects.remove(o, do_unlink=True)
    zc = (cfg['zs'][0] + cfg['zs'][3]) / 2
    x0 = -(cfg['a'] + 0.0172 + 0.001)
    parts += [box('_', (0.0085, 0.022, 0.028), (x0 - 0.0235, 0.060, zc + 0.001), bevel=0.002, mat_name='g_lock'),   # фонарь перчатки
              box('_', (0.0060, 0.0016, 0.021), (x0 - 0.0235, 0.0488, zc + 0.001), mat_name='glove_light'),
              box('_', (0.0040, 0.060, 0.012), (x0 - 0.0218, 0.014, zc + 0.012), bevel=0.0015, mat_name='g_pad'),     # накладка на костяшках
              box('_', (0.0040, 0.060, 0.012), (x0 - 0.0218, 0.014, zc - 0.012), bevel=0.0015, mat_name='g_pad')]
    pv = hand_pivot(kind, F)
    S = Matrix.Diagonal((GS, GS, GS * (-1 if side > 0 else 1), 1.0)) @ Matrix.Translation(-pv)
    for o in parts:
        o.data.transform(S)
        if side > 0:
            o.data.flip_normals()
        o.data.update()
    ob = part(parts, 'sf_hand_%s_%s' % (kind, 'L' if side > 0 else 'R'), ('H' if kind == 'free' else 'G') + ('L' if side > 0 else 'R'))
    joints = [dict(obj=ob.name, c=list(S @ Vector(j['c'])), t=list((S.to_3x3() @ Vector(j['t'])).normalized()), r=j['r'] * GS)
              for j in pg['JOINTS'][j0:]]
    lens = S @ Vector((x0 - 0.0235, 0.047, zc + 0.001))
    return ob, joints, lens
