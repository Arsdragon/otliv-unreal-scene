# s2_station.py — станция «Маяк» (сцена 2), блок-модель этапа A. Оси станции: X вдоль фермы, Z вдоль мачты.
# Выполняется из s2_stage_a.py после kit.py и s2_shape.py (в общем пространстве имён).
import random


def truss(name, a, b, w, nbay, axis='X', c=(0.0, 0.0), r=0.024, rd=0.014, mat_name='frame'):
    """Ферма квадратного сечения w от a до b вдоль оси; c — центр сечения."""
    h = w / 2
    pt = (lambda t, u, v: (t, c[0] + u, c[1] + v)) if axis == 'X' else (lambda t, u, v: (c[0] + u, c[1] + v, t))
    cs = [(-h, -h), (h, -h), (h, h), (-h, h)]
    L = [cyl('_', pt(a, u, v), pt(b, u, v), r, 8, mat_name) for u, v in cs]
    step = (b - a) / nbay
    for i in range(nbay + 1):
        t = a + i * step
        for k in range(4):
            (u0, v0), (u1, v1) = cs[k], cs[(k + 1) % 4]
            L.append(cyl('_', pt(t, u0, v0), pt(t, u1, v1), rd, 6, mat_name))
            if i < nbay:
                if (i + k) % 2:
                    u0, v0, u1, v1 = u1, v1, u0, v0
                L.append(cyl('_', pt(t, u0, v0), pt(t + step, u1, v1), rd, 6, mat_name))
    return merge(L, name)


def rail(p0, p1, off, r=0.016, mat_name='rail'):
    """Поручень: труба p0–p1, вынесенная на off, на двух стойках."""
    p0, p1, off = Vector(p0), Vector(p1), Vector(off)
    d = (p1 - p0).normalized()
    L = [cyl('_', p0 + off, p1 + off, r, 10, mat_name)]
    for q in (p0 + d * 0.05, p1 - d * 0.05):
        L.append(cyl('_', q, q + off, r * 0.85, 8, mat_name))
    return L


def build_wing(name, sgn):
    L = [cyl('_', (WING_X0, 0, 0), (WING_X1, 0, 0), 0.045, 10, 'frame')]
    for k in range(4):
        xa = WING_X0 + 0.25 + k * 1.47
        for s in (-1, 1):
            L.append(box('_', (1.42, 1.34, 0.02), (xa + 0.71, s * 0.80, 0), mat_name='cell'))
            L.append(box('_', (1.42, 0.03, 0.03), (xa + 0.71, s * 1.47, 0), mat_name='frame'))
        L.append(cyl('_', (xa - 0.025, -1.48, 0), (xa - 0.025, 1.48, 0), 0.016, 6, 'frame'))
    L.append(cyl('_', (WING_X1 - 0.03, -1.48, 0), (WING_X1 - 0.03, 1.48, 0), 0.02, 6, 'frame'))
    ob = merge(L, name if sgn > 0 else '_wing_tmp')
    if sgn < 0:
        m = mirror_x(ob, name)
        bpy.data.objects.remove(ob, do_unlink=True)
        ob = m
    set_origin(ob, (sgn * WING_X0, 0, 0))
    return ob


def build_station():
    use_coll('mayak')
    B = []
    add = B.append
    # --- базовый модуль
    add(revolve('_', [(0, -2.3), (0.55, -2.3), (1.05, -2.05), (1.2, -1.75), (1.2, 1.75), (1.05, 2.05), (0.55, 2.3), (0, 2.3)],
                segs=40, axis='X', mat_name='white'))
    for x in (-1.75, 1.75):
        add(cyl('_', (x - 0.04, 0, 0), (x + 0.04, 0, 0), 1.225, 40, 'frame'))
    add(cyl('_', (0.45, 0, 0), (1.55, 0, 0), 1.212, 40, 'mli_gold'))
    add(box('_', (0.7, 0.5, 0.3), (-0.2, -0.75, 1.0), bevel=0.02, mat_name='white'))
    add(cyl('_', (0.9, 0, -1.2), (0.9, 0, -2.1), 0.02, 8, 'frame'))
    add(cyl('_', (0.9, 0, -2.1), (0.9, 0, -2.3), 0.02, 10, 'white', r1=0.09))
    # --- шлюз: люк к «зениту» станции, рядом с подножием мачты
    ax = -1.15
    add(cyl('_', (ax, 0, 0.9), (ax, 0, 1.72), 0.60, 28, 'white'))
    add(cyl('_', (ax, 0, 1.72), (ax, 0, 1.78), 0.64, 28, 'frame'))
    add(cyl('_', (ax, 0, 1.78), (ax, 0, 1.83), 0.47, 28, 'white'))
    add(cyl('_', (ax, 0, 1.83), (ax, 0, 1.86), 0.10, 12, 'frame'))
    add(pipe('_', [(ax - 0.2, 0, 1.86), (ax, 0, 1.93), (ax + 0.2, 0, 1.86)], 0.014, 'rail'))
    for s in (-1, 1):
        B.extend(rail((ax - 0.4, s * 0.75, 0.94), (ax + 0.4, s * 0.75, 0.94), (0, s * 0.045, 0.055)))
    B.extend(rail((-0.48, 0.3, 1.13), (-0.48, -0.3, 1.13), (0, 0, 0.09)))
    # --- мачта ретранслятора
    add(truss('_', MAST_Z0, BLOCK_Z1 - BLOCK[2] + 0.02, MAST_W, 6, axis='Z'))
    for i in range(6):
        z = 1.5 + i * 0.7
        B.extend(rail((-0.17, 0.25, z), (0.17, 0.25, z), (0, 0.075, 0)))
    add(pipe('_', [(-0.2, -0.2, 1.2), (-0.215, -0.215, 3.2), (-0.2, -0.2, 5.4)], 0.018, 'dark'))
    # --- ферменные консоли, оборудование, радиаторы, приводы крыльев
    for sg in (-1, 1):
        a, b = (ARM0, ARM1) if sg > 0 else (-ARM1, -ARM0)
        add(truss('_', a, b, ARM_W, 4, axis='X'))
        add(box('_', (0.62, 0.62, 0.62), (sg * 3.25, 0, 0), bevel=0.03, mat_name='mli_gold'))
        add(box('_', (0.5, 0.66, 0.4), (sg * 5.1, 0, 0), bevel=0.02, mat_name='white'))
        for k in range(4):
            x0 = ARM0 + 0.12 + k * 0.925
            B.extend(rail((sg * x0, 0.4, 0.4), (sg * (x0 + 0.68), 0.4, 0.4), (0, 0.045, 0.06)))
        add(pipe('_', [(sg * ARM0, -0.3, -0.36), (sg * 4.0, -0.31, -0.37), (sg * ARM1, -0.3, -0.36)], 0.02, 'dark'))
        add(cyl('_', (sg * ARM1, 0, 0), (sg * WING_X0, 0, 0), 0.22, 20, 'frame'))
        add(box('_', (1.6, 0.04, 2.8), (sg * 4.15, 0, -1.95), mat_name='radiator'))
        add(box('_', (1.6, 0.07, 0.16), (sg * 4.15, 0, -0.48), mat_name='frame'))
        add(box('_', (0.3, 0.3, 0.22), (sg * 5.85, 0, 0.52), bevel=0.02, mat_name='dark'))       # блок двигателей ориентации
    g = Vector(DISH_G)
    add(cyl('_', (g.x, -0.4, 0), g, 0.07, 12, 'frame'))
    add(box('_', (0.3, 0.22, 0.3), g, bevel=0.03, mat_name='frame'))
    merge(B, 'mayak_body')

    # --- блок ретранслятора на оголовке мачты (сервисная панель — грань +Z)
    bw, bd, bh = BLOCK
    z1 = BLOCK_Z1
    z0 = z1 - bh
    zc = (z0 + z1) / 2
    R = [box('_', (bw, bd, bh), (0, 0, zc), bevel=0.012, mat_name='white'),
         box('_', (bw + 0.012, bd + 0.012, 0.24), (0, 0, z0 + 0.13), bevel=0.01, mat_name='mli_gold'),
         box('_', (0.62, 0.42, 0.012), (0, 0, z1 + 0.001), mat_name='dark')]
    for k in range(3):                                   # сменные модули с ручками и шильдиками
        xm = -0.2 + 0.2 * k
        R.append(box('_', (0.17, 0.25, 0.03), (xm, -0.06, z1 + 0.018), bevel=0.004, mat_name='frame'))
        R.append(pipe('_', [(xm - 0.05, -0.06, z1 + 0.033), (xm, -0.06, z1 + 0.062), (xm + 0.05, -0.06, z1 + 0.033)], 0.006, 'rail'))
        R.append(box('_', (0.12, 0.03, 0.002), (xm, -0.155, z1 + 0.034), mat_name='label'))
    for k in range(6):                                   # ряд разъёмов и жгут в хомутах
        xc = -0.25 + 0.1 * k
        R.append(cyl('_', (xc, 0.14, z1), (xc, 0.14, z1 + 0.035), 0.017, 10, 'rail'))
        R.append(pipe('_', [(xc, 0.14, z1 + 0.035), (xc, 0.17, z1 + 0.06), (xc * 0.5, 0.235, z1 + 0.03), (0.0, 0.31, z1 - 0.05),
                            (0.0, 0.315, z0)], 0.008, 'dark', sides=6))
    for s in (-1, 1):                                    # плоские антенные решётки на грани к Земле
        R.append(box('_', (0.36, 0.03, 0.42), (s * 0.2, -0.315, zc + 0.04), bevel=0.004, mat_name='dark'))
    R.append(cyl('_', (-0.415, 0, zc), (-0.62, 0, zc), 0.05, 12, 'frame', r1=0.10))
    R.extend(rail((-0.33, 0.30, z1 - 0.03), (0.33, 0.30, z1 - 0.03), (0, 0.06, 0.03)))
    # выносной поручень рабочего места: стойка у блока, подкос к мачте, кольцо под карабин фала
    R.append(cyl('_', (RAIL_X0, RAIL_Y, RAIL_Z), (RAIL_X1, RAIL_Y, RAIL_Z), 0.017, 12, 'rail'))
    R.append(cyl('_', (RAIL_X0 + 0.02, RAIL_Y, z1), (RAIL_X0 + 0.02, RAIL_Y, RAIL_Z), 0.015, 8, 'rail'))
    R.append(cyl('_', (RAIL_X1 - 0.02, RAIL_Y, RAIL_Z), (0.25, -0.25, 4.75), 0.014, 8, 'frame'))
    R.append(cyl('_', (RAIL_X1, RAIL_Y, RAIL_Z), (RAIL_X1 + 0.03, RAIL_Y, RAIL_Z), 0.024, 12, 'frame'))
    R.append(pipe('_', [(0.45, RAIL_Y, RAIL_Z - 0.017), (0.47, RAIL_Y, RAIL_Z - 0.06), (0.43, RAIL_Y, RAIL_Z - 0.06),
                        (0.45, RAIL_Y, RAIL_Z - 0.017)], 0.005, 'frame', sides=6))
    relay = merge(R, 'relay_block')
    set_origin(relay, (0, 0, z0))
    ca, sa = math.cos(math.radians(110)), math.sin(math.radians(110))
    door = box('relay_door', (0.64, 0.44, 0.012), (-0.31 + 0.32 * ca, 0, z1 + 0.32 * sa), rot=(0, -110, 0), mat_name='white')
    set_origin(door, (-0.31, 0, z1))

    # --- крылья (отдельные детали, опорная точка на оси привода) и антенна
    wl, wr = build_wing('wing_L', 1), build_wing('wing_R', -1)
    for w in (wl, wr):
        w.rotation_euler = (math.radians(-WING_TILT), 0, 0)
    a = Vector(sc2st(0, -1, 0))                           # ось антенны — к Земле
    D = [revolve('_', [(0, 0), (0.3, 0.025), (0.6, 0.1), (0.9, 0.225), (1.2, 0.4), (1.2, 0.37), (0.9, 0.19), (0.6, 0.06),
                       (0.3, -0.02), (0, -0.045)], segs=40, axis='Z', mat_name='white')]
    F = Vector((0, 0, 0.95))
    for k in range(3):
        an = math.radians(90 + 120 * k)
        D.append(cyl('_', (1.15 * math.cos(an), 1.15 * math.sin(an), 0.37), F, 0.012, 6, 'frame'))
    D.append(cyl('_', F - Vector((0, 0, 0.14)), F + Vector((0, 0, 0.02)), 0.07, 12, 'frame'))
    D.append(cyl('_', (0, 0, -0.30), (0, 0, -0.03), 0.16, 16, 'frame'))
    dish = merge(D, 'dish')
    dish.data.transform(Matrix.Translation(g + a * 0.30) @ Vector((0, 0, 1)).rotation_difference(a).to_matrix().to_4x4())
    set_origin(dish, g)
    # --- метки глаз
    empty('eye_rail', EYE_RAIL, rot=(math.radians(ROLL), 0, 0), size=0.15)
    empty('eye_work', EYE_WORK, rot=(math.radians(90), 0, 0), size=0.15)


def build_wreck(O=(0.0, 60.0, 0.0)):
    """Набор разрушений (черновой): оторванное крыло, две сломанные секции фермы, 10 мелких обломков."""
    use_coll('wreck')
    rnd = random.Random(5)
    O = Vector(O)
    # оторванное крыло: гнутый лонжерон, 5 панелей из 8, часть вывернута
    spine = [Vector((0, 0, 0)), Vector((2.0, 0, 0.08)), Vector((3.8, 0.1, 0.45)), Vector((5.4, 0.3, 1.25))]
    L = [pipe('_', spine, 0.045, 'frame')]
    for k in range(4):
        t = (k + 0.5) / 4 * 3
        i = min(int(t), 2)
        c = spine[i].lerp(spine[i + 1], t - i)
        for s in (-1, 1):
            if (k, s) in ((1, 1), (2, -1), (3, 1)):
                continue
            L.append(box('_', (1.3, 1.3, 0.02), c + Vector((0, s * 0.8, 0)), mat_name='cell',
                         rot=(rnd.uniform(-30, 30), -12 * k + rnd.uniform(-10, 10), rnd.uniform(-8, 8))))
    L.append(pipe('_', [spine[0], spine[0] + Vector((-0.3, 0.1, -0.2)), spine[0] + Vector((-0.45, 0.35, -0.15))], 0.012, 'dark'))
    w = merge(L, 'wreck_wing')
    w.location = O + Vector((-9.5, 0, 0))
    # секции фермы: гнутая и смятая
    for name, n, x0, bend in (('wreck_truss_a', 3, -2.6, 0.45), ('wreck_truss_b', 2, 1.2, -0.3)):
        t = truss(name, 0, n * 0.925, ARM_W, n)
        Lx = n * 0.925
        for v in t.data.vertices:
            q = v.co.x / Lx
            v.co.z += bend * Lx * q * q
            v.co.y *= 1 - 0.45 * q * (name[-1] == 'b')
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.012
        t.location = O + Vector((x0, 0, 0))
    # мелкие обломки
    for i in range(10):
        c = O + Vector((4.2 + (i % 5) * 1.25, -0.9 + (i // 5) * 1.8, 0))
        kind = i % 4
        rot = (rnd.uniform(0, 360), rnd.uniform(0, 360), rnd.uniform(0, 360))
        if kind == 0:
            ob = box('wreck_bit_%02d' % i, (rnd.uniform(0.4, 0.9), rnd.uniform(0.3, 0.7), 0.015), (0, 0, 0), mat_name=rnd.choice(['cell', 'white', 'radiator']), rot=rot)
        elif kind == 1:
            ob = cyl('wreck_bit_%02d' % i, (-rnd.uniform(0.2, 0.5), 0, 0), (rnd.uniform(0.2, 0.5), 0.05, 0.1), 0.024, 8, 'frame')
        elif kind == 2:
            ob = box('wreck_bit_%02d' % i, (0.35, 0.3, 0.25), (0, 0, 0), bevel=0.03, mat_name='mli_gold', rot=rot)
            for v in ob.data.vertices:
                v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.035
        else:
            ob = merge([box('_', (0.5, 0.06, 0.06), (0, 0, 0), mat_name='frame'), box('_', (0.06, 0.34, 0.06), (0.22, 0.17, 0), mat_name='frame'),
                        cyl('_', (-0.25, 0, 0), (-0.42, 0.1, 0.12), 0.012, 6, 'dark')], 'wreck_bit_%02d' % i)
        ob.location = c
