# s2_suit_body.py — неподвижные части скафандра «Янтарь-4»: торс, грудной блок, шлем изнутри, карабин.
# Выполняется из s2_suit_fp.py после s2_suit_parts.py. Оси зрителя: начало — глаз, вперёд −Y, вверх +Z, влево +X.
CHEST_T, CHEST_F = (-0.06, -0.325), (-0.21, -0.29)       # пульт грудного блока: задняя и передняя кромки (y, z)
CHEST_UY = Vector((0, CHEST_F[0] - CHEST_T[0], CHEST_F[1] - CHEST_T[1])).normalized()
CHEST_C = Vector((0, (CHEST_T[0] + CHEST_F[0]) / 2, (CHEST_T[1] + CHEST_F[1]) / 2))
REEL = (-0.125, -0.50)                                    # ось катушки фала (y, z)


def rr_ring(z, w, d, r, cy=0.11):
    return [(x, cy + y, z) for x, y in rrect(w, d, r, 6)]


def join_into(t, ss):
    with bpy.context.temp_override(active_object=t, object=t, selected_objects=[t] + ss, selected_editable_objects=[t] + ss):
        bpy.ops.object.join()
    return t


def build_torso():
    P = [loft('_', [rr_ring(*s) for s in ((-0.84, 0.44, 0.30, 0.11), (-0.72, 0.47, 0.32, 0.12), (-0.56, 0.52, 0.34, 0.13),
                                          (-0.41, 0.54, 0.34, 0.13), (-0.32, 0.50, 0.31, 0.12), (-0.285, 0.42, 0.28, 0.11))],
              cap0=False, cap1=True, mat_name='s_fabric', smooth=60),
         loft('_', [rr_ring(*s) for s in ((-0.772, 0.462, 0.317, 0.115), (-0.778, 0.492, 0.347, 0.128), (-0.822, 0.492, 0.347, 0.128),
                                          (-0.828, 0.462, 0.317, 0.115))], cap0=False, cap1=False, mat_name='s_ring', smooth=40),
         loft('_', [rr_ring(*s) for s in ((-0.82, 0.44, 0.30, 0.11), (-0.93, 0.42, 0.29, 0.11), (-1.02, 0.34, 0.24, 0.10),
                                          (-1.06, 0.20, 0.16, 0.07))], cap0=False, cap1=True, mat_name='s_fabric', smooth=60),
         revolve('_', [(0.165, 0), (0.200, 0), (0.205, 0.012), (0.205, 0.038), (0.198, 0.046), (0.165, 0.046)], 48, 'Z', (0, 0.08, -0.285),
                 's_ring', closed=True, cap=False)]
    P += bolt_circle((0, 0.08, -0.239), (0, 0, 1), 0.186, 12, d=0.012, h=0.004, m='s_metal')
    for sd in (1, -1):
        sh = Vector((sd * SH[0], SH[1], SH[2]))
        a = Vector((sd * 0.80, -0.35, -0.50)).normalized()
        P.append(conv_ball(sh, 0.094))
        P += place([band(-0.010, 0.018, 0.106, 0.012)], frame_z(sh - a * 0.035, a, (0, 1, 0)))
        P.append(conv_ball((sd * HIP[0], HIP[1], HIP[2]), 0.102))
        P.append(torus('_', (sd * 0.17, -0.052, -0.80), 0.014, 0.003, 'Y', 's_metal'))
        P.append(box('_', (0.030, 0.006, 0.024), (sd * 0.17, -0.058, -0.785), bevel=0.002, mat_name='s_strap'))
    return [part(P, 'sf_torso', 'A')]


def build_chest():
    P = [prism('_', [CHEST_T, CHEST_F, (-0.19, -0.58), (-0.06, -0.58)], -0.15, 0.15, 'X', bevel=0.008, segs=2, mat_name='s_block')]
    L = [box('_', (0.284, 0.136, 0.003), (0, 0, 0.0015), bevel=0.001, segs=1, mat_name='s_panel')]      # в осях пульта: X вправо, Y от себя
    for x in (-0.110, -0.074, 0.074, 0.110):
        L += toggle(x, 0.030, up=(x < 0), guard=True)
    L += [cyl('_', (0, 0.020, 0.003), (0, 0.020, 0.013), 0.034, 36, 's_metal'), cyl('_', (0, 0.020, 0.013), (0, 0.020, 0.0138), 0.0305, 36, 's_dial'),
          cyl('_', (0, 0.020, 0.0138), (0, 0.020, 0.0165), 0.004, 10, 's_metal'),
          box('_', (0.0016, 0.024, 0.0010), (0.006, 0.027, 0.0150), mat_name='m_orange', rot=(0, 0, -38))]
    L += knob(-0.096, -0.036, 0.012) + button(-0.046, -0.036, m='c_knob') + button(-0.022, -0.036, m='m_orange')
    for k in range(3):
        x = 0.040 + 0.024 * k
        L += [cyl('_', (x, -0.036, 0.003), (x, -0.036, 0.0062), 0.0065, 12, 's_metal'),
              cyl('_', (x, -0.036, 0.0062), (x, -0.036, 0.0070), 0.0045, 12, 'emissive_indicator')]
    L += [cyl('_', (sx, sy, 0.003), (sx, sy, 0.0045), 0.0032, 6, 's_metal') for sx in (-0.134, 0.134) for sy in (-0.060, 0.060)]
    panel = part(place(L, frame_M(CHEST_C, (-1, 0, 0), CHEST_UY)), 'sf_chest_panel', 'C', angle=66.0, dens=1.8)
    P += [box('_', (0.125, 0.003, 0.032), (0, -0.2035, -0.400), bevel=0.001, segs=1, mat_name='s_label', rot=(-4, 0, 0)),
          box('_', (0.296, 0.003, 0.020), (0, -0.1995, -0.456), mat_name='s_amber', rot=(-4, 0, 0)),
          cyl('_', (0.090, -0.190, -0.535), (0.090, -0.200, -0.5357), 0.021, 16, 's_metal'),
          cyl('_', (0.090, -0.200, -0.5357), (0.090, -0.222, -0.5372), 0.016, 16, 's_amber')]
    for z, y1 in ((-0.415, 0.02), (-0.500, 0.05)):        # разъёмы шлангов слева и шланги к ранцу
        P += [cyl('_', (0.150, -0.120, z), (0.172, -0.120, z), 0.024, 20, 's_ring'), cyl('_', (0.172, -0.120, z), (0.186, -0.120, z), 0.019, 20, 's_metal'),
              pipe('_', [(0.186, -0.120, z), (0.235, -0.105, z - 0.01), (0.268, -0.03, z - 0.03), (0.275, y1, z - 0.05)], 0.0135, 's_bellows', sides=10)]
    yr, zr = REEL                                         # катушка фала справа
    P += [cyl('_', (-0.150, yr, zr), (-0.158, yr, zr), 0.058, 28, 's_ring'), cyl('_', (-0.199, yr, zr), (-0.205, yr, zr), 0.058, 28, 's_ring'),
          cyl('_', (-0.158, yr, zr), (-0.199, yr, zr), 0.047, 28, 's_tether'), cyl('_', (-0.205, yr, zr), (-0.213, yr, zr), 0.020, 14, 's_metal'),
          box('_', (0.006, 0.034, 0.010), (-0.216, yr, zr + 0.024), bevel=0.002, mat_name='s_amber'),
          box('_', (0.050, 0.022, 0.026), (-0.178, -0.205, zr + 0.046), bevel=0.004, mat_name='s_block'),
          box('_', (0.034, 0.090, 0.003), (-0.178, -0.165, zr + 0.047), mat_name='s_tether')]
    return [part(P, 'sf_chest', 'C', angle=66.0), panel]


def build_carabiner():
    """Карабин фала: начало — вертлюг (сюда приходит трос), петля уходит вдоль +Z."""
    loop = []
    for k in range(24):
        a = 2 * math.pi * k / 24
        loop.append((0.022 * math.cos(a), 0.0, (0.075 if math.sin(a) >= 0 else 0.030) + 0.022 * math.sin(a)))
    P = [tube('_', loop, 0.0055, 's_ring', cyclic=True), cyl('_', (0.022, 0, 0.040), (0.022, 0, 0.064), 0.0072, 12, 'm_orange'),
         cyl('_', (0, 0, -0.004), (0, 0, 0.010), 0.008, 12, 's_metal'), torus('_', (0, 0, -0.012), 0.009, 0.003, 'Y', 's_metal'),
         box('_', (0.022, 0.003, 0.050), (0, 0, -0.044), mat_name='s_tether')]
    return part(P, 'sf_carabiner', 'C')


def build_helmet():
    """Шлем изнутри (закреплён на теле): оболочка вокруг проёма, кромка стекла, уплотнение, накладки, механизм светофильтра,
    микрофон, индикаторы; стекло и светофильтр — отдельные детали."""
    def shell(scales, name, dens):
        bm = bmesh.new()
        skin(bm, [[helm_pt(a, e) for a, e in helm_edge(s)] for s in scales], closed=True)
        return bm_obj(bm, name, 's_helm', 50.0, recalc=True)
    H = [shell((1.0, 1.06, 1.2, 1.5), '_', 1.0),
         tube('_', [helm_pt(a, e, RH - 0.003) for a, e in helm_edge(1.0, 120)], 0.0045, 's_ring', cyclic=True, sides=10),
         tube('_', [helm_pt(a, e, RH - 0.008) for a, e in helm_edge(1.05, 120)], 0.0085, 's_rubber', cyclic=True, sides=10)]
    for sd in (-1, 1):
        for az in (77, 91, 105):
            for el in (-24, 6):
                H.append(box('_', (0.046, 0.030, 0.066), helm_pt(sd * az, el, RH - 0.018), bevel=0.011, segs=3, mat_name='s_pad', rot=(0, 0, -sd * az)))
        H.append(cyl('_', CH + Vector((sd * (RH - 0.004), 0, 0)), CH + Vector((sd * (RH - 0.03), 0, 0)), 0.022, 16, 's_ring', bevel=0.003))
        H.append(tube('_', [helm_pt(sd * 30, e, RH - 0.006) for e in range(41, 80, 6)], 0.004, 's_ring'))
    H += [box('_', (0.075, 0.026, 0.022), helm_pt(0, 50, RH - 0.014), bevel=0.004, mat_name='s_ring', rot=(-40, 0, 0)),
          box('_', (0.022, 0.012, 0.012), helm_pt(0, 44.5, RH - 0.02), bevel=0.003, mat_name='s_amber', rot=(-45, 0, 0)),
          box('_', (0.074, 0.010, 0.012), helm_pt(0, HELM_DN + 1.8, RH - 0.006), bevel=0.003, mat_name='s_helm')]
    for az in (-9, 0, 9):
        H.append(box('_', (0.016, 0.0036, 0.0036), helm_pt(az, HELM_DN + 1.8, RH - 0.0125), mat_name='emissive_indicator', rot=(0, 0, -az)))
    m0, m1 = helm_pt(-64, -42, RH - 0.012), Vector((0.030, -0.088, -0.078))
    H += [tube('_', [m0, m0.lerp(m1, 0.5) + Vector((0.01, 0.01, -0.02)), m1], 0.0035, 's_metal'), ball('_', m1, 0.013, 's_foam', 14),
          box('_', (0.020, 0.020, 0.016), m0, bevel=0.004, mat_name='s_helm')]
    helm = part(H, 'sf_helmet', 'H')
    # затылок: кольца оболочки не смыкаются строго сзади — оставалась вертикальная щель, через которую Солнце (оно за спиной)
    # светило внутрь шлема на стекло. Закрываем её сферической крышкой чуть снаружи оболочки.
    RB = RH + 0.004
    cap = revolve('_', [(0.0, RB)] + [(RB * math.sin(math.radians(t)), RB * math.cos(math.radians(t))) for t in range(10, 81, 10)],
                  28, 'Y', tuple(CH), 's_helm', cap=False)
    back = part([shell((1.5, 2.0, 2.7), '_', 0.3), cap], 'sf_helmet_back', 'H', dens=0.3)
    # --- светофильтр: ось вращения — X через центр шлема; стекло фильтра — слот visor_filter, рамка — в атласе шлема
    RF = RH + 0.010
    rings = []
    for j in range(14):
        th = math.radians(-58 + 87 * j / 13)
        rings.append([Vector((-math.sin(math.radians(ps)), -math.cos(math.radians(ps)) * math.cos(th), math.cos(math.radians(ps)) * math.sin(th))) * RF
                      for ps in range(-85, 86, 5)])
    frame = part([tube('_', rings[0], 0.0045, 's_ring', sides=8), tube('_', rings[-1], 0.003, 's_ring', sides=6),
                  tube('_', [r[0] for r in rings], 0.0035, 's_ring', sides=6), tube('_', [r[-1] for r in rings], 0.0035, 's_ring', sides=6),
                  box('_', (0.030, 0.008, 0.010), rings[0][17] + Vector((0, 0.002, 0.004)), bevel=0.002, mat_name='s_ring')], 'sf_filter', 'H', dens=0.6)
    bm = bmesh.new()
    skin(bm, rings, closed=False)
    flt = join_into(frame, [bm_obj(bm, '_', 'visor_filter', 60.0, recalc=True)])
    flt.location = CH
    flt.rotation_euler = (math.radians(FILTER_OPEN), 0, 0)
    # --- стекло: развёртка 0…1 по проёму
    bm = bmesh.new()
    L = bm.loops.layers.uv.verify()
    sc = (0.02, 0.2, 0.4, 0.6, 0.8, 1.0)
    vr, faces = skin(bm, [[helm_pt(a, e, RH + 0.001) for a, e in helm_edge(s)] for s in sc], closed=True, cap0=True)
    ang = {}
    for s, ring in zip(sc, vr):
        for v, (a, e) in zip(ring, helm_edge(s)):
            ang[v] = (0.5 + a / (2 * HELM_A), 0.5 + (e - HELM_E0) / (2 * HELM_B))
    for f in bm.faces:
        for lp in f.loops:
            lp[L].uv = ang[lp.vert]
    return [helm, back, flt, bm_obj(bm, 'sf_visor', 'visor_glass', 60.0, recalc=True)]
