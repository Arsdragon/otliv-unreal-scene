# s2_relay.py — блок ретранслятора БР-2 станции «Маяк» с рабочим местом (mayak_relay), детализация: геометрия и развёртки.
#   bash tools/bg.sh "fresh(); run('s2_relay.py'); run('d_bake.py', BAKE_ID='mayak_relay')"
#   python tools/d_tex.py mayak_relay A   (и R, M, D)
#   bash tools/bg.sh "load('mayak_relay.blend'); os.environ['D_ID']='mayak_relay'; run('d_final.py')"
# Оси и начало координат — как у станции (s2_shape.py): X вдоль фермы, Z вдоль мачты. Блок стоит на оголовке мачты,
# сервисная панель — грань +Z (z = 6,0). В модель входят оголовок мачты (z > 4,72), выносной поручень и подкос.
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('kit.py', 'uvkit.py', 'partkit.py', 'dkit.py', 's2_shape.py', 's2_station.py', 's2_suit.py', 's2_suit_parts.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
ID = 'mayak_relay'
EXP = os.path.join(ROOT, 'export', ID)
os.makedirs(EXP, exist_ok=True)
CLS = {'r_paint': 1, 'r_mli': 2, 'r_metal': 3, 'r_rail': 4, 'r_array': 5, 'r_bay': 6, 'r_module': 7, 'r_plate': 8, 'r_conn': 9,
       'r_cable': 10, 'r_clamp': 11, 'r_rubber': 12, 'r_label': 13, 'r_amber': 14, 'r_truss': 15, 'r_steel': 16, 'r_door': 17,
       'emissive_indicator': 62}
_PV = {'r_paint': (0.80, 0.80, 0.78), 'r_mli': (0.78, 0.56, 0.18), 'r_metal': (0.60, 0.62, 0.64), 'r_rail': (0.78, 0.60, 0.22),
       'r_array': (0.16, 0.17, 0.18), 'r_bay': (0.10, 0.105, 0.11), 'r_module': (0.36, 0.38, 0.40), 'r_plate': (0.70, 0.72, 0.72),
       'r_conn': (0.50, 0.52, 0.46), 'r_cable': (0.035, 0.035, 0.04), 'r_clamp': (0.10, 0.22, 0.42), 'r_rubber': (0.03, 0.03, 0.032),
       'r_label': (0.86, 0.86, 0.82), 'r_amber': (0.80, 0.42, 0.06), 'r_truss': (0.58, 0.60, 0.63), 'r_steel': (0.40, 0.40, 0.42),
       'r_door': (0.80, 0.80, 0.78), 'emissive_indicator': (0.3, 1.0, 0.4)}
for _n, _c in _PV.items():
    defmat(_n, (*_c, 1), metallic=1.0 if _n in ('r_metal', 'r_rail', 'r_conn', 'r_truss', 'r_steel') else 0.0, rough=0.5,
           emis=2.0 if _n == 'emissive_indicator' else 0.0)
BW, BD, BH = BLOCK
Z1 = BLOCK_Z1
Z0 = Z1 - BH
BAY = (0.62, 0.42, 0.14)                 # проём сервисной панели: X, Y, глубина
ZF = Z1 - BAY[2]                         # дно ниши
MOD = (0.17, 0.21, 0.115)                # сменный модуль
MOD_X, MOD_Y = (0.20, 0.0, -0.20), -0.085     # А1 — слева для работающего (он смотрит вдоль −Z, верх кадра — к −Y)
A3_OUT = 0.055                           # модуль А3 выдвинут (идёт замена)
DOOR_OPEN = 110.0


def quad(bm, pts, mi=0):
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mi
    return f


def U(pts, r, m, sides=8):
    return pipe('_', pts, r, m, sides=sides)


def build_housing():
    bm = bmesh.new()
    w, d, bw, bd = BW / 2, BD / 2, BAY[0] / 2, BAY[1] / 2
    o = [(-w, -d), (w, -d), (w, d), (-w, d)]
    i = [(-bw, -bd), (bw, -bd), (bw, bd), (-bw, bd)]
    bt = bmesh.new()                                      # верхняя кромка вокруг проёма — отдельная карта высокой плотности (надпись, вид с 38 см)
    quad(bm, [(x, y, Z0) for x, y in reversed(o)])
    for k in range(4):
        (x0, y0), (x1, y1) = o[k], o[(k + 1) % 4]
        quad(bm, [(x0, y0, Z0), (x1, y1, Z0), (x1, y1, Z1), (x0, y0, Z1)])
        (u0, v0), (u1, v1) = i[k], i[(k + 1) % 4]
        quad(bt, [(x0, y0, Z1), (x1, y1, Z1), (u1, v1, Z1), (u0, v0, Z1)])
    top = part([bm_obj(bt, '_', 'r_paint', None)], 'rb_top', 'M', angle=66.0, dens=2.0)
    P = [bm_obj(bm, '_', 'r_paint', None)]                # обход граней задан наружу; recalc на несвязных гранях ненадёжен
    e = 0.018
    for sx in (-1, 1):                                    # уголки каркаса по рёбрам
        for sy in (-1, 1):
            P.append(box('_', (e, e, BH + 0.004), (sx * (w - e / 2 + 0.003), sy * (d - e / 2 + 0.003), (Z0 + Z1) / 2), bevel=0.003, mat_name='r_metal'))
    for z in (Z1 - e / 2 + 0.003, Z0 + 0.275):
        for sy in (-1, 1):
            P.append(box('_', (BW, e, e), (0, sy * (d - e / 2 + 0.003), z), bevel=0.003, mat_name='r_metal'))
        for sx in (-1, 1):
            P.append(box('_', (e, BD, e), (sx * (w - e / 2 + 0.003), 0, z), bevel=0.003, mat_name='r_metal'))
    for sx, sy, n in [(1, 0, 5), (-1, 0, 5), (0, 1, 7), (0, -1, 7)]:      # винты верхней рамы
        for k in range(n):
            t = (k + 0.5) / n - 0.5
            p = (sx * (w + 0.003) if sx else t * BW * 0.9, sy * (d + 0.003) if sy else t * BD * 0.86, Z1 - e / 2 + 0.003)
            P.append(hexbolt(p, (sx, sy, 0), d=0.009, h=0.003, m='r_steel'))
    c = 0.012                                             # комингс проёма под уплотнение крышки
    for sy in (-1, 1):
        P.append(box('_', (BAY[0] + 2 * c, c, 0.008), (0, sy * (bd + c / 2), Z1 + 0.004), bevel=0.002, mat_name='r_metal'))
    for sx in (-1, 1):
        P.append(box('_', (c, BAY[1], 0.008), (sx * (bw + c / 2), 0, Z1 + 0.004), bevel=0.002, mat_name='r_metal'))
    P.append(box('_', (BW + 0.024, BD + 0.024, 0.262), (0, 0, Z0 + 0.134), bevel=0.016, segs=3, mat_name='r_mli'))       # ЭВТИ на нижней половине
    P.append(box('_', (0.62, 0.62, 0.02), (0, 0, Z0 - 0.012), bevel=0.004, mat_name='r_metal'))
    for sx in (-1, 1):                                    # плоские антенные решётки на грани к Земле
        P += [box('_', (0.372, 0.012, 0.300), (sx * 0.2, -d - 0.006, Z1 - 0.165), bevel=0.003, mat_name='r_metal'),
              box('_', (0.350, 0.022, 0.280), (sx * 0.2, -d - 0.020, Z1 - 0.165), bevel=0.005, mat_name='r_array')]
    zc = Z1 - 0.15                                        # рупор на грани −X
    P += [box('_', (0.012, 0.11, 0.11), (-w - 0.006, 0, zc), bevel=0.003, mat_name='r_metal'),
          cyl('_', (-w - 0.012, 0, zc), (-w - 0.07, 0, zc), 0.028, 20, 'r_metal'),
          revolve('_', [(0.030, -0.07), (0.092, -0.20), (0.098, -0.20), (0.034, -0.066)], 28, 'X', (-w, 0, zc), 'r_metal', closed=True, cap=False)]
    # оголовок мачты, жгут вниз, подкос поручня (в одной карте с корпусом: две квадратные карты в атласе ложатся хуже одной)
    P.append(truss('_', 4.72, Z0 - 0.02, MAST_W, 1, axis='Z', mat_name='r_truss'))
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.append(cyl('_', (sx * 0.25, sy * 0.25, Z0 - 0.09), (sx * 0.25, sy * 0.25, Z0 - 0.02), 0.034, 14, 'r_metal', bevel=0.004))
    P.append(U([(0.06, 0.318, Z0 + 0.30), (0.05, 0.322, Z0 + 0.02), (0.10, 0.29, Z0 - 0.10), (0.215, 0.215, Z0 - 0.30), (0.215, 0.215, 4.72)], 0.019, 'r_cable', 10))
    for z in (Z0 - 0.33, Z0 - 0.52):
        P.append(cyl('_', (0.215, 0.215, z), (0.215, 0.215, z + 0.012), 0.023, 12, 'r_clamp'))
    P.append(cyl('_', (RAIL_X1 - 0.02, RAIL_Y, RAIL_Z), (0.25, -0.25, 4.75), 0.014, 12, 'r_truss'))
    P.append(cyl('_', (0.25, -0.25, 4.735), (0.25, -0.25, 4.765), 0.036, 14, 'r_metal'))
    return [part(P, 'rb_housing', 'A', angle=66.0), top]


def build_rails():
    ry, rz = RAIL_Y, RAIL_Z
    P = [cyl('_', (RAIL_X0, ry, rz), (RAIL_X1, ry, rz), 0.017, 28, 'r_rail'),
         cyl('_', (RAIL_X1, ry, rz), (RAIL_X1 + 0.028, ry, rz), 0.0235, 20, 'r_metal', bevel=0.004),
         cyl('_', (RAIL_X1 - 0.05, ry, rz), (RAIL_X1 - 0.005, ry, rz), 0.0225, 20, 'r_metal', bevel=0.003),
         cyl('_', (RAIL_X0 - 0.012, ry, rz), (RAIL_X0 + 0.05, ry, rz), 0.0225, 20, 'r_metal', bevel=0.003),
         cyl('_', (RAIL_X0 + 0.02, ry, Z1 + 0.008), (RAIL_X0 + 0.02, ry, rz - 0.02), 0.015, 16, 'r_rail'),
         cyl('_', (RAIL_X0 + 0.02, ry, Z1), (RAIL_X0 + 0.02, ry, Z1 + 0.012), 0.034, 20, 'r_metal', bevel=0.003)]
    P += bolt_circle((RAIL_X0 + 0.02, ry, Z1 + 0.012), (0, 0, 1), 0.026, 4, d=0.009, h=0.004, m='r_steel')
    xr = 0.45                                             # кольцо под карабин фала
    P += [cyl('_', (xr - 0.012, ry, rz), (xr + 0.012, ry, rz), 0.0215, 20, 'r_metal', bevel=0.003),
          box('_', (0.012, 0.014, 0.022), (xr, ry, rz - 0.028), bevel=0.003, mat_name='r_metal'),
          torus('_', (xr, ry, rz - 0.058), 0.021, 0.0048, 'Y', 'r_steel', segs=24)]
    for parts in (rail((-0.33, 0.30, Z1 - 0.03), (0.33, 0.30, Z1 - 0.03), (0, 0.06, 0.03), mat_name='r_rail'),):
        P += parts
    for x in (-0.28, 0.28):
        P.append(box('_', (0.036, 0.008, 0.036), (x, 0.304, Z1 - 0.03), bevel=0.003, mat_name='r_metal'))
    return part(P, 'rb_rails', 'R', angle=66.0)


def build_bay():
    bm = bmesh.new()
    bw, bd = BAY[0] / 2, BAY[1] / 2
    i = [(-bw, -bd), (bw, -bd), (bw, bd), (-bw, bd)]
    quad(bm, [(x, y, ZF) for x, y in i])
    for k in range(4):
        (x0, y0), (x1, y1) = i[k], i[(k + 1) % 4]
        quad(bm, [(x0, y0, Z1), (x1, y1, Z1), (x1, y1, ZF), (x0, y0, ZF)])
    P = [bm_obj(bm, '_', 'r_bay', None)]                  # нормали ниши — ВНУТРЬ (так задан обход); recalc вывернул бы их наружу
    for x in (-0.30, -0.10, 0.10, 0.30):                  # направляющие модулей
        P.append(box('_', (0.012, MOD[1] + 0.02, 0.10), (x, MOD_Y, ZF + 0.05), bevel=0.002, mat_name='r_metal'))
    P.append(box('_', (0.15, 0.17, 0.012), (MOD_X[2], MOD_Y, ZF + 0.006), bevel=0.002, mat_name='r_metal'))            # кросс-плата под А3
    for k in range(2):
        P.append(box('_', (0.11, 0.022, 0.018), (MOD_X[2], MOD_Y - 0.04 + 0.08 * k, ZF + 0.02), bevel=0.003, mat_name='r_conn'))
    ys, yc = 0.085, 0.150                                 # планка разъёмов, скоба с хомутами, гермовводы в стенке
    LB = [box('_', (0.60, 0.060, 0.024), (0, ys, ZF + 0.012), bevel=0.003, mat_name='r_metal')]      # планка с подписями Х1…Х6 — карта высокой плотности
    P.append(box('_', (0.60, 0.018, 0.034), (0, yc, ZF + 0.017), bevel=0.003, mat_name='r_metal'))
    for k in range(6):
        x = -0.25 + 0.1 * k
        zt = ZF + 0.024
        P += [box('_', (0.034, 0.034, 0.004), (x, ys, zt + 0.002), bevel=0.001, segs=1, mat_name='r_conn'),
              cyl('_', (x, ys, zt), (x, ys, zt + 0.020), 0.0135, 18, 'r_conn'),
              cyl('_', (x, ys, zt + 0.010), (x, ys, zt + 0.032), 0.0170, 18, 'r_conn', bevel=0.002),
              cyl('_', (x, ys, zt + 0.032), (x, ys, zt + 0.050), 0.0115, 14, 'r_conn', r1=0.0085),
              U([(x, ys, zt + 0.048), (x, ys + 0.004, zt + 0.074), (x, ys + 0.034, zt + 0.074), (x, yc, ZF + 0.046), (x, yc + 0.03, ZF + 0.062), (x, bd + 0.002, ZF + 0.075)],
                0.0068, 'r_cable'),
              box('_', (0.022, 0.020, 0.020), (x, yc, ZF + 0.044), bevel=0.006, segs=3, mat_name='r_clamp'),
              cyl('_', (x, bd - 0.014, ZF + 0.075), (x, bd, ZF + 0.075), 0.013, 14, 'r_conn')]
        P += [cyl('_', (x - 0.017 * s, ys + 0.017 * t, zt + 0.004), (x - 0.017 * s, ys + 0.017 * t, zt + 0.0058), 0.0026, 6, 'r_steel')
              for s in (-0.78, 0.78) for t in (-0.78, 0.78)]
    # таблички — на стенке +Y над гермовводами: стенку −Y целиком закрывают модули (зазор 16 мм)
    LB += [box('_', (0.20, 0.002, 0.044), (-0.19, bd - 0.0012, Z1 - 0.027), mat_name='r_label'),                        # табличка блока
           box('_', (0.050, 0.002, 0.030), (0.24, bd - 0.0012, Z1 - 0.030), mat_name='r_amber')]
    P += [cyl('_', (0.285, -0.17, ZF), (0.285, -0.17, ZF + 0.03), 0.014, 14, 'r_conn'),                                   # технологическая розетка с крышкой
          cyl('_', (0.285, -0.17, ZF + 0.03), (0.285, -0.17, ZF + 0.038), 0.016, 14, 'r_amber', bevel=0.002),
          U([(-0.305, 0.19, ZF + 0.004), (-0.28, 0.17, ZF + 0.02), (-0.25, 0.115, ZF + 0.026)], 0.004, 'r_steel', 6)]    # шина заземления
    return [part(P, 'rb_bay', 'M', angle=66.0), part(LB, 'rb_bay_labels', 'M', angle=66.0, dens=3.0)]


def build_module(k, name):
    """Сменный модуль в осях станции на своём месте; опорная точка — центр лицевой плиты. Вынимается вдоль +Z."""
    x, y, zt = MOD_X[k], MOD_Y, Z1 - 0.015
    w, d, h = MOD
    face = part([box('_', (w + 0.008, d + 0.008, 0.004), (x, y, zt + 0.002), bevel=0.001, segs=1, mat_name='r_plate')],
                name + '_face', 'N', angle=66.0, dens=3.0)                     # лицевая плита с подписями — карта высокой плотности
    P = [box('_', (w, d, h), (x, y, zt - h / 2), bevel=0.003, mat_name='r_module'),
         U([(x - 0.050, y - 0.045, zt + 0.004), (x - 0.050, y - 0.045, zt + 0.030), (x, y - 0.045, zt + 0.034), (x + 0.050, y - 0.045, zt + 0.030),
            (x + 0.050, y - 0.045, zt + 0.004)], 0.0052, 'r_metal', 8)]
    for sy in (-1, 1):                                    # невыпадающие винты
        P += [cyl('_', (x - 0.068 * sy, y + sy * (d / 2 - 0.014), zt + 0.004), (x - 0.068 * sy, y + sy * (d / 2 - 0.014), zt + 0.011), 0.0085, 12, 'r_steel', bevel=0.0015),
              box('_', (0.012, 0.0022, 0.0015), (x - 0.068 * sy, y + sy * (d / 2 - 0.014), zt + 0.0115), mat_name='r_bay')]
    P += [cyl('_', (x + 0.062, y + 0.082, zt + 0.004), (x + 0.062, y + 0.082, zt + 0.0075), 0.0062, 12, 'r_steel'),
          cyl('_', (x + 0.062, y + 0.082, zt + 0.0075), (x + 0.062, y + 0.082, zt + 0.0085), 0.0042, 12, 'emissive_indicator'),
          cyl('_', (x + 0.040, y + 0.082, zt + 0.004), (x + 0.040, y + 0.082, zt + 0.010), 0.0050, 10, 'r_conn')]
    for s in range(7):                                    # рёбра охлаждения по бокам (только выступающая часть)
        for sx in (-1, 1):
            P.append(box('_', (0.005, 0.004, h - 0.03), (x + sx * (w / 2 + 0.0015), y - 0.09 + 0.03 * s, zt - h / 2 - 0.008), mat_name='r_module'))
    ob = part(P, name, 'N', angle=66.0)
    set_origin(ob, (x, y, zt))
    set_origin(face, (x, y, zt))
    return [ob, face]


def build_door():
    """Крышка сервисной панели в закрытом положении; опорная точка — ось петель (край −X). Открывается вокруг +Y... на −DOOR_OPEN."""
    w, d, t = 0.648, 0.448, 0.012
    hx = -BAY[0] / 2 - 0.014
    zc = Z1 + 0.008 + t / 2
    cx = hx + 0.007 + w / 2
    P = [box('_', (w, d, t), (cx, 0, zc), bevel=0.003, mat_name='r_door'),
         box('_', (w - 0.05, d - 0.05, 0.004), (cx, 0, zc - t / 2 - 0.002), mat_name='r_metal')]
    for sy in (-1, 1):                                    # рамка жёсткости и уплотнение на внутренней стороне
        P += [box('_', (w - 0.03, 0.016, 0.014), (cx, sy * (d / 2 - 0.023), zc - t / 2 - 0.009), bevel=0.002, mat_name='r_metal'),
              box('_', (w - 0.016, 0.008, 0.006), (cx, sy * (d / 2 - 0.010), zc - t / 2 - 0.003), bevel=0.002, mat_name='r_rubber')]
    for sx in (-1, 1):
        P += [box('_', (0.016, d - 0.06, 0.014), (cx + sx * (w / 2 - 0.023), 0, zc - t / 2 - 0.009), bevel=0.002, mat_name='r_metal'),
              box('_', (0.008, d - 0.02, 0.006), (cx + sx * (w / 2 - 0.010), 0, zc - t / 2 - 0.003), bevel=0.002, mat_name='r_rubber')]
    P.append(box('_', (0.25, 0.33, 0.0016), (cx + 0.02, 0, zc - t / 2 - 0.0048), mat_name='r_label'))                     # памятка на внутренней стороне (строки вдоль Y)
    for sx in (-0.72, 0.0, 0.72):                         # четвертьоборотные замки по краям
        for sy in (-1, 1):
            p = (cx + sx * w / 2 * 1.0 * (0.92 if sx else 1), sy * (d / 2 - 0.022), zc + t / 2)
            P += [cyl('_', p, (p[0], p[1], p[2] + 0.004), 0.011, 14, 'r_steel', bevel=0.0015),
                  box('_', (0.016, 0.003, 0.0015), (p[0], p[1], p[2] + 0.0045), mat_name='r_bay', rot=(0, 0, 35))]
    P += [box('_', (0.12, 0.022, 0.012), (cx + w / 2 - 0.05, 0, zc + t / 2 + 0.016), bevel=0.004, mat_name='r_rail'),      # ручка крышки
          cyl('_', (cx + w / 2 - 0.10, 0, zc + t / 2), (cx + w / 2 - 0.10, 0, zc + t / 2 + 0.012), 0.006, 8, 'r_rail'),
          cyl('_', (cx + w / 2 - 0.0, 0, zc + t / 2), (cx + w / 2 - 0.0, 0, zc + t / 2 + 0.012), 0.006, 8, 'r_rail')]
    for sy in (-0.13, 0.13):                              # петли
        P += [cyl('_', (hx, sy - 0.035, zc), (hx, sy + 0.035, zc), 0.0085, 12, 'r_steel'),
              box('_', (0.03, 0.06, 0.004), (hx + 0.018, sy, zc + t / 2 + 0.002), bevel=0.001, segs=1, mat_name='r_steel')]
    ob = part(P, 'rb_door', 'D', angle=66.0)
    set_origin(ob, (hx, 0, zc))
    return ob


if __name__ == '__main__':
    clear_scene()
    use_coll(ID)
    root = empty(ID, (0, 0, 0), size=0.2)
    OBJ = build_housing() + [build_rails()] + build_bay()
    mods = [build_module(k, 'rb_module_A%d' % (k + 1)) for k in range(3)]
    for o in mods[2]:
        o.location.z += A3_OUT
    door = build_door()
    door.rotation_euler = (0, math.radians(-DOOR_OPEN), 0)
    OBJ += [o for m in mods for o in m] + [door]
    marker('eye_rail', EYE_RAIL, sc2st(0, -1, 0))
    marker('eye_work', EYE_WORK, (0, 0, -1))
    marker('tether_ring', (0.45, RAIL_Y, RAIL_Z - 0.075), (0, 0, -1))
    marker('panel_center', (0, 0, Z1), (0, 0, 1))
    for o in list(bpy.data.collections[ID].all_objects):
        if o is not root and o.parent is None:
            set_parent(o, root)
    cfg = dict(
        title='Блок ретранслятора БР-2 станции «Маяк» с рабочим местом', main='relay',
        sets={'A': ('relay_body', 'T_RelayBody'), 'R': ('relay_rails', 'T_RelayRails'), 'M': ('relay_bay', 'T_RelayBay'),
              'N': ('relay_modules', 'T_RelayModules'), 'D': ('relay_door', 'T_RelayDoor')},
        join={'rb_housing': ['rb_top'], 'rb_bay': ['rb_bay_labels'], 'rb_module_A1': ['rb_module_A1_face'],
              'rb_module_A2': ['rb_module_A2_face'], 'rb_module_A3': ['rb_module_A3_face']},
        set_notes={'A': 'корпус, ЭВТИ, антенные решётки, рупор, оголовок мачты, подкос', 'R': 'выносной поручень (в руках зрителя в первом кадре), стойка, кольцо фала, поручень блока',
                   'M': 'ниша сервисной панели: разъёмы, жгуты, таблички и верхняя кромка корпуса вокруг проёма (крупный план с 30 см)',
                   'N': 'три сменных модуля с лицевыми плитами (крупный план с 30 см)', 'D': 'крышка сервисной панели с обеих сторон'},
        specials={'emissive_indicator': dict(base=(0.2, 0.8, 0.3), emis=(0.25, 1.0, 0.35), strength=4.0)},
        origin='оси и начало координат станции «Маяк»: X вдоль фермы, Z вдоль мачты; блок на оголовке мачты, сервисная панель z = 6,0 м',
        export_pose='крышка сервисной панели откинута на %g°, модуль А3 выдвинут на %g мм (идёт замена)' % (DOOR_OPEN, A3_OUT * 1000),
        moving={'rb_door': dict(axis='Y (петли на краю −X)', range_deg=[-DOOR_OPEN, 0], note='крышка сервисной панели: 0 — закрыта, −%g° — откинута' % DOOR_OPEN),
                'rb_module_A3': dict(axis='сдвиг вдоль +Z', range_m=[0, 0.16], note='сменный модуль: 0 — на месте, в экспорте выдвинут на %g м; дальше 0,13 м выходит из ниши' % A3_OUT),
                'rb_module_A1': dict(axis='сдвиг вдоль +Z', range_m=[0, 0.16], note='сменный модуль (на месте)'),
                'rb_module_A2': dict(axis='сдвиг вдоль +Z', range_m=[0, 0.16], note='сменный модуль (на месте)')},
        notes=['В сцене станция накренена на 45° вокруг X: метка eye_rail — глаз зрителя у поручня (ось +Y метки — взгляд на Землю), eye_work — глаз над панелью.',
               'Выносной поручень Ø 34 мм: ось вдоль X от x = %.2f до %.2f, (y; z) = (%.3f; %.3f). Кольцо под карабин фала — метка tether_ring.' % (RAIL_X0, RAIL_X1, RAIL_Y, RAIL_Z),
               'Оголовок мачты входит в эту модель до z = 4,72 м; ниже мачту продолжает mayak_station.',
               'Индикаторы модулей — слот emissive_indicator (зелёные; у выдвинутого А3 сцена может погасить).'],
        extra=dict(axes='оси станции (Blender): X вдоль фермы, Z вдоль мачты, метры. В glb оси пересчитаны экспортёром в Y вверх'))
    json.dump(cfg, open(os.path.join(EXP, 'final_cfg.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    finish_model(ID, EXP, OBJ, CLS, extra=dict(tex={at: v[1] for at, v in cfg['sets'].items()},
                                                 relay=dict(z1=Z1, z0=Z0, bw=BW, bd=BD, bay=list(BAY), mod=list(MOD), mod_x=list(MOD_X), mod_y=MOD_Y, a3=A3_OUT,
                                                            rail=[RAIL_X0, RAIL_X1, RAIL_Y, RAIL_Z])))
