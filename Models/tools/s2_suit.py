# s2_suit.py — скафандр «Янтарь-4» от первого лица (сцена 2), блок-модель этапа A.
# Оси зрителя: начало — глаз, вперёд −Y, вверх +Z, влево +X. Выполняется из s2_stage_a.py после kit.py и s2_shape.py.
# Тело сдвинуто назад относительно анатомии (грудь на y = −0,06), иначе торс закрывает всё, что ниже 57° от взгляда.
CH = Vector((0.0, 0.06, 0.0))            # центр сферы шлема
RH = 0.20                                # радиус шлема изнутри
# Шлем закреплён на теле: голова внутри поворачивается на ±40°, дальше доворачивается корпус.
HELM_A, HELM_UP, HELM_DN, HELM_N = 68.0, 38.0, -72.0, 2.5   # проём стекла от глаза: полуширина, верх, низ (градусы), суперэллипс
HELM_E0, HELM_B = (HELM_UP + HELM_DN) / 2, (HELM_UP - HELM_DN) / 2
FILTER_OPEN = -75.0                      # поворот светофильтра вокруг X (через CH): 0 — опущен, −75° — поднят
HEAD_LIMIT = 40.0
L_UP, L_FORE = 0.33, 0.30
SH = (0.27, 0.12, -0.30)                 # плечо (x — для левой руки)
HIP = (0.115, 0.12, -0.95)


def ball(name, c, r, mat_name='suit', seg=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2 + 2, radius=r)
    bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts)
    return bm_obj(bm, name, mat_name, 60.0)


def tube(name, pts, r, mat_name, cyclic=False, sides=8):
    cu = bpy.data.curves.new(name + '_cu', 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = 1
    cu.bevel_depth = r
    cu.bevel_resolution = max(0, (sides - 4) // 2)
    cu.use_fill_caps = not cyclic
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts):
        q.co = (p[0], p[1], p[2], 1.0)
    sp.use_cyclic_u = cyclic
    tmp = bpy.data.objects.new(name + '_cu', cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.materials.clear()
    me.materials.append(mat(mat_name))
    ob = bpy.data.objects.new(name, me)
    link(ob)
    shade(ob, 40)
    return ob


def helm_pt(az, el, R=RH):
    """Точка шлема по направлению из глаза: az — вправо, el — вверх (градусы)."""
    az, el = math.radians(az), math.radians(el)
    d = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    b = d.dot(CH)
    return d * (b + math.sqrt(b * b - CH.dot(CH) + R * R))


def helm_edge(s=1.0, n=72):
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        ca, sa = math.cos(t), math.sin(t)
        az = HELM_A * math.copysign(abs(ca) ** (2 / HELM_N), ca) * s
        el = HELM_E0 + HELM_B * math.copysign(abs(sa) ** (2 / HELM_N), sa) * s
        out.append((max(-178.0, min(178.0, az)), max(-88.0, min(88.0, el))))
    return out


def ik(sh, w, pole):
    d = w - sh
    D = min(d.length, (L_UP + L_FORE) * 0.999)
    u = d.normalized()
    a = (L_UP * L_UP - L_FORE * L_FORE + D * D) / (2 * D)
    h = math.sqrt(max(L_UP * L_UP - a * a, 0.0))
    p = Vector(pole) - u * Vector(pole).dot(u)
    return sh + u * a + p.normalized() * h


def hand_grip(side, xh, yr, zr, rr=0.017):
    """Кисть в хвате на поручне вдоль X: (yr, zr) — ось поручня. Возвращает детали и точку запястья."""
    L = []
    ro = rr + 0.015
    for dx in (-0.039, -0.013, 0.013, 0.039):
        pts = [(xh + dx, yr + 0.062, zr + 0.046)]
        for th in (55, 95, 135, 180, 225, 262):
            pts.append((xh + dx, yr + ro * math.cos(math.radians(th)), zr + ro * math.sin(math.radians(th))))
        L.append(pipe('_', pts, 0.0125, 'glove', sides=8))
    xt = xh - side * 0.057
    L.append(pipe('_', [(xt, yr + 0.078, zr + 0.022), (xt, yr + 0.046, zr - 0.014), (xt, yr + 0.008, zr - 0.036),
                        (xt, yr - 0.024, zr - 0.030)], 0.014, 'glove', sides=8))
    L.append(box('_', (0.108, 0.088, 0.042), (xh, yr + 0.078, zr + 0.044), bevel=0.012, mat_name='glove_back', rot=(-14, 0, 0)))
    return L, Vector((xh, yr + 0.135, zr + 0.052))


def hand_free(side, W, f, up):
    """Свободная расслабленная кисть: W — запястье, f — вдоль пальцев, up — тыльная сторона."""
    W, f, up = Vector(W), Vector(f).normalized(), Vector(up)
    s = f.cross(up).normalized()
    up = s.cross(f)
    Rm = Matrix((s, f, up)).transposed().to_4x4()
    palm = box('_', (0.105, 0.105, 0.042), (0, 0, 0), bevel=0.012, mat_name='glove_back')
    palm.data.transform(Matrix.Translation(W + f * 0.062) @ Rm)
    L = [palm]
    for dx in (-0.038, -0.013, 0.013, 0.038):
        b = W + f * 0.112 + s * dx
        L.append(pipe('_', [b, b + f * 0.04 - up * 0.006, b + f * 0.072 - up * 0.028, b + f * 0.085 - up * 0.058], 0.0125, 'glove', sides=8))
    t0 = W + f * 0.035 + s * (side * 0.052)
    L.append(pipe('_', [t0, t0 + s * side * 0.03 + f * 0.03 - up * 0.012, t0 + s * side * 0.04 + f * 0.065 - up * 0.03], 0.014, 'glove', sides=8))
    return L, W


def arm(side, wrist):
    sh = Vector((side * SH[0], SH[1], SH[2]))
    el = ik(sh, wrist, (side * 0.7, 0.25, -1.0))
    fa = (wrist - el).normalized()
    ua = (el - sh).normalized()
    return [ball('_', sh, 0.092), cyl('_', sh, el, 0.066, 14, 'suit', r1=0.060), ball('_', el, 0.064),
            cyl('_', sh + ua * 0.14, sh + ua * 0.19, 0.068, 14, 'amber'),
            cyl('_', el, wrist, 0.058, 14, 'suit', r1=0.050), cyl('_', wrist - fa * 0.035, wrist + fa * 0.012, 0.056, 16, 'frame')]


def leg(side, tf, ab, kf):
    """Нога: tf — бедро вперёд от вертикали, ab — развод в сторону, kf — сгиб колена (градусы)."""
    tf, ab, kf = math.radians(tf), math.radians(ab), math.radians(kf)
    H = Vector((side * HIP[0], HIP[1], HIP[2]))
    K = H + Vector((side * math.sin(ab), -math.sin(tf) * math.cos(ab), -math.cos(tf) * math.cos(ab))) * 0.43
    sa = tf - kf
    sd = Vector((side * math.sin(ab) * 0.4, -math.sin(sa), -math.cos(sa))).normalized()
    A = K + sd * 0.42
    ez = -sd
    ey = Vector((0, math.cos(sa), -math.sin(sa)))
    ey = (ey - ez * ey.dot(ez)).normalized()
    Rm = Matrix((ey.cross(ez), ey, ez)).transposed().to_4x4()
    L = [cyl('_', H, K, 0.090, 14, 'suit', r1=0.074), ball('_', K, 0.079), cyl('_', K, A, 0.071, 14, 'suit', r1=0.060),
         cyl('_', A + ez * 0.05, A + ez * 0.01, 0.066, 16, 'frame')]
    for size, off, mt in (((0.125, 0.30, 0.105), 0.045, 'suit_grey'), ((0.135, 0.31, 0.03), 0.105, 'dark')):
        b = box('_', size, (0, 0, 0), bevel=0.012, mat_name=mt)
        b.data.transform(Matrix.Translation(A - ey * 0.075 - ez * off) @ Rm)
        L.append(b)
    return L


def build_suit(tag, M, pose):
    """pose: dict(L=…, R=…, legs=(tf, ab, kf)); рука — ('grip', точка_станции) или ('free', запястье, пальцы, тыл)."""
    Mi = M.inverted()
    use_coll('suit_' + tag)
    root = empty('suit_%s_root' % tag, (0, 0, 0), size=0.1)
    B = []
    add = B.append
    # --- торс, пояс, таз
    add(box('_', (0.52, 0.34, 0.56), (0, 0.11, -0.54), bevel=0.07, segs=3, mat_name='suit'))
    add(revolve('_', [(0.165, 0), (0.197, 0), (0.197, 0.04), (0.165, 0.04)], segs=32, axis='Z', center=(0, 0.08, -0.275),
                mat_name='frame', closed=True, cap=False))
    add(box('_', (0.54, 0.36, 0.045), (0, 0.11, -0.80), bevel=0.015, mat_name='frame'))
    add(box('_', (0.42, 0.30, 0.24), (0, 0.12, -0.91), bevel=0.08, segs=3, mat_name='suit'))
    # --- грудной блок: пульт сверху, наклонён к глазам
    add(prism('_', [(-0.06, -0.325), (-0.21, -0.29), (-0.19, -0.58), (-0.06, -0.58)], -0.15, 0.15, 'X', bevel=0.008, mat_name='suit_grey'))
    zt = lambda y: -0.325 + (-0.06 - y) * (0.035 / 0.15)
    for x in (-0.108, -0.068, 0.068, 0.108):             # тумблеры с ограждением и шильдиками
        y = -0.165
        add(cyl('_', (x, y, zt(y)), (x, y, zt(y) + 0.006), 0.008, 8, 'frame'))
        add(cyl('_', (x, y, zt(y) + 0.006), (x, y - 0.006, zt(y) + 0.028), 0.0042, 6, 'frame'))
        add(box('_', (0.030, 0.011, 0.0015), (x, y + 0.03, zt(y + 0.03) + 0.001), mat_name='label'))
    for x in (-0.088, 0.088):
        add(box('_', (0.072, 0.004, 0.02), (x, -0.186, zt(-0.186) + 0.008), mat_name='frame'))
    add(cyl('_', (0, -0.135, zt(-0.135)), (0, -0.135, zt(-0.135) + 0.012), 0.033, 20, 'frame'))        # манометр
    add(cyl('_', (0, -0.135, zt(-0.135) + 0.012), (0, -0.135, zt(-0.135) + 0.014), 0.028, 20, 'dark'))
    add(cyl('_', (0, -0.085, zt(-0.085)), (0, -0.085, zt(-0.085) + 0.016), 0.013, 12, 'dark'))
    add(box('_', (0.13, 0.002, 0.032), (0, -0.205, -0.40), mat_name='label'))                          # шильдик «ЯНТАРЬ-4»
    add(box('_', (0.30, 0.004, 0.018), (0, -0.197, -0.50), mat_name='amber'))
    # --- катушка фала справа на грудном блоке
    add(cyl('_', (-0.15, -0.125, -0.50), (-0.205, -0.125, -0.50), 0.056, 20, 'frame'))
    add(cyl('_', (-0.158, -0.125, -0.50), (-0.197, -0.125, -0.50), 0.048, 20, 'dark'))
    add(cyl('_', (-0.205, -0.125, -0.50), (-0.222, -0.125, -0.50), 0.014, 8, 'amber'))
    # --- руки
    hands = {}
    for key, side in (('L', 1), ('R', -1)):
        sp = pose[key]
        if sp[0] == 'grip':
            q = Mi @ Vector(sp[1])
            parts, wr = hand_grip(side, q.x, q.y, q.z)
        else:
            parts, wr = hand_free(side, sp[1], sp[2], sp[3])
        B.extend(parts)
        B.extend(arm(side, wr))
    # --- ноги
    for side in (1, -1):
        B.extend(leg(side, *pose['legs']))
    # --- фал: от катушки к кольцу у поручня (в свободном полёте — оборванный конец)
    a0 = Vector((-0.178, -0.18, -0.50))
    if pose.get('tether', True):
        a1 = Mi @ Vector((0.45, RAIL_Y, RAIL_Z - 0.075))
        mid = (a0 + a1) / 2 + Vector((0, 0, -0.10))
        add(pipe('_', [a0, mid, a1], 0.0045, 'amber', sides=6))
        add(pipe('_', [a1, a1 + Vector((0.022, 0, 0.03)), a1 + Vector((0, 0, 0.062)), a1 + Vector((-0.022, 0, 0.03)), a1], 0.005, 'frame', sides=6))
    else:
        add(pipe('_', [a0, a0 + Vector((-0.05, -0.2, 0.05)), a0 + Vector((-0.2, -0.38, 0.22)), a0 + Vector((-0.42, -0.45, 0.2))], 0.0045, 'amber', sides=6))
    body = merge(B, 'suit_%s_body' % tag)
    body.parent = root
    # --- шлем изнутри (закреплён на теле): оболочка вокруг проёма, кромка стекла, уплотнение, накладки, механизм светофильтра
    helm = empty('suit_%s_helm' % tag, (0, 0, 0), size=0.1)
    helm.parent = root
    bm = bmesh.new()
    skin(bm, [[helm_pt(a, e) for a, e in helm_edge(s)] for s in (1.0, 1.06, 1.2, 1.5, 2.0, 2.7)], closed=True)
    H = [bm_obj(bm, '_', 'helmet_in', 50.0, recalc=True),
         tube('_', [helm_pt(a, e, RH - 0.003) for a, e in helm_edge(1.0, 96)], 0.004, 'frame', cyclic=True),       # кромка стекла
         tube('_', [helm_pt(a, e, RH - 0.007) for a, e in helm_edge(1.045, 96)], 0.008, 'dark', cyclic=True)]      # уплотнение
    for sd in (-1, 1):                                    # подшлемные накладки по бокам
        for az in (77, 91, 105):
            for el in (-24, 6):
                H.append(box('_', (0.046, 0.03, 0.066), helm_pt(sd * az, el, RH - 0.018), bevel=0.011, mat_name='pad', rot=(0, 0, -sd * az)))
        H.append(cyl('_', CH + Vector((sd * (RH - 0.004), 0, 0)), CH + Vector((sd * (RH - 0.03), 0, 0)), 0.022, 14, 'frame'))  # ось светофильтра
    H.append(box('_', (0.075, 0.026, 0.022), helm_pt(0, 50, RH - 0.014), bevel=0.004, mat_name='frame', rot=(-40, 0, 0)))      # замок светофильтра
    H.append(box('_', (0.022, 0.012, 0.012), helm_pt(0, 44.5, RH - 0.02), bevel=0.003, mat_name='amber', rot=(-45, 0, 0)))
    for sd in (-1, 1):                                    # направляющие светофильтра
        H.append(tube('_', [helm_pt(sd * 30, e, RH - 0.006) for e in range(41, 80, 6)], 0.004, 'frame'))
    for az in (-9, 0, 9):                                 # индикаторы на нижней кромке стекла
        H.append(box('_', (0.018, 0.004, 0.004), helm_pt(az, HELM_DN - 1.6, RH - 0.006), mat_name='indicator', rot=(0, 0, -az)))
    hm = merge(H, 'suit_%s_helmet' % tag)
    hm.parent = helm
    # --- светофильтр: отдельная деталь, ось вращения — X через центр шлема
    bm = bmesh.new()
    RF = RH + 0.010
    rings = []
    for j in range(12):
        th = math.radians(-58 + 87 * j / 11)             # угол вокруг оси X: нижняя кромка — дуга большого круга через оси
        rings.append([Vector((-math.sin(math.radians(ps)), -math.cos(math.radians(ps)) * math.cos(th), math.cos(math.radians(ps)) * math.sin(th))) * RF
                      for ps in range(-85, 86, 10)])
    skin(bm, rings, closed=False)
    flt = merge([bm_obj(bm, '_', 'visor_gold', 60.0, recalc=True), tube('_', rings[0], 0.004, 'frame')], 'suit_%s_filter' % tag)
    flt.location = CH
    flt.rotation_euler = (math.radians(FILTER_OPEN), 0, 0)
    flt.parent = helm
    root.matrix_world = M
    # --- внешний макет (только для видов со стороны): шар шлема и ранец
    use_coll('dummy_' + tag)
    d = merge([ball('_', CH, 0.235, 'suit', 24), box('_', (0.50, 0.26, 0.78), (0, 0.41, -0.52), bevel=0.05, mat_name='suit'),
               box('_', (0.30, 0.02, 0.20), (0, -0.165, 0.0), bevel=0.008, mat_name='visor_gold')], 'dummy_%s_body' % tag)
    d.parent = root
    return dict(root=root, helm=helm, filter=flt, M=M)


def fp_cam(name, suit, pitch=0.0, yaw=0.0, fov=90.0):
    """Камера в глазу: поворот головы внутри шлема (до ±40°), шлем остаётся на теле. yaw > 0 — вправо."""
    p, y = math.radians(pitch), math.radians(yaw)
    d = Vector((-math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    q = d.to_track_quat('-Z', 'Y')
    cam = camera(name, (0, 0, 0), (0, -1, 0), fov=fov, clip=(0.02, 3000.0))
    cam.matrix_world = suit['M'] @ q.to_matrix().to_4x4()
    return cam
