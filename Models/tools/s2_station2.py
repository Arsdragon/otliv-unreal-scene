# s2_station2.py — станция «Маяк» (mayak_station) и набор разрушений (mayak_wreck), детализация: геометрия и развёртки.
# Выполняется в Blender; модель задаёт переменная STATION_ID ('mayak_station' или 'mayak_wreck'):
#   exec(compile(open(f, encoding='utf-8').read(), f, 'exec'), {'__name__': '__main__', '__file__': f, 'STATION_ID': 'mayak_station'})
# Дальше: d_bake.py (BAKE_ID) -> python tools/d_tex.py <id> <атлас> -> d_final.py (D_ID) -> s2_shots.py.
# Оси станции (s2_shape.py): X вдоль фермы, Z вдоль мачты. Блок ретранслятора с оголовком мачты (z > 4,72) — отдельная
# модель mayak_relay в тех же осях. Имена подвижных частей те же, что в блок-модели: wing_L, wing_R, dish; корпус — mayak_body.
import bpy, bmesh, math, os, sys, json, random
from mathutils import Vector, Matrix

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('kit.py', 'uvkit.py', 'partkit.py', 'dkit.py', 's2_shape.py', 's2_station.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
ID = globals().get('STATION_ID') or os.environ.get('STATION_ID', 'mayak_station')
EXP = os.path.join(ROOT, 'export', ID)
os.makedirs(EXP, exist_ok=True)
CLS = {'st_white': 1, 'st_blanket': 2, 'st_mli': 3, 'st_frame': 4, 'st_rail': 5, 'st_cell': 6, 'st_back': 7, 'st_rad': 8, 'st_dark': 9,
       'st_steel': 10, 'st_cable': 11, 'st_clamp': 12, 'st_amber': 13, 'st_dish': 14, 'st_hatch': 15, 'st_glass': 60, 'emissive_lamp': 62}
_PV = {'st_white': (0.80, 0.80, 0.78), 'st_blanket': (0.78, 0.77, 0.73), 'st_mli': (0.78, 0.56, 0.18), 'st_frame': (0.60, 0.62, 0.65),
       'st_rail': (0.78, 0.60, 0.22), 'st_cell': (0.02, 0.03, 0.09), 'st_back': (0.60, 0.58, 0.54), 'st_rad': (0.86, 0.86, 0.84),
       'st_dark': (0.05, 0.05, 0.055), 'st_steel': (0.42, 0.42, 0.44), 'st_cable': (0.035, 0.035, 0.04), 'st_clamp': (0.10, 0.22, 0.42),
       'st_amber': (0.80, 0.42, 0.06), 'st_dish': (0.84, 0.84, 0.82), 'st_hatch': (0.74, 0.75, 0.74), 'st_glass': (0.02, 0.03, 0.04),
       'emissive_lamp': (1.0, 0.95, 0.85)}
for _n, _c in _PV.items():
    defmat(_n, (*_c, 1), metallic=1.0 if _n in ('st_frame', 'st_rail', 'st_steel') else 0.0, rough=0.5, emis=2.0 if _n == 'emissive_lamp' else 0.0)
HULL_R = MOD_R


def part(P, name, atlas, angle=66.0, dens=1.0):
    ob = merge(P, name)
    shade(ob, 40)
    smart_uv(ob, atlas, angle=angle, dens=dens)
    return ob


def rad(a):
    """Радиальное направление от оси модуля: a — градусы от +Z к +Y."""
    return Vector((0, math.sin(math.radians(a)), math.cos(math.radians(a))))


def pt(x, a, r=HULL_R):
    return Vector((x, 0, 0)) + rad(a) * r


def band(x0, x1, r, m, t=0.02):
    """Пояс вокруг корпуса от x0 до x1, наружный радиус r."""
    return revolve('_', [(r - t, x0), (r, x0 + 0.008), (r, x1 - 0.008), (r - t, x1)], 48, 'X', (0, 0, 0), m, closed=True, cap=False)


def porthole(x, a):
    n, c = rad(a), pt(x, a)
    return [cyl('_', c - n * 0.03, c + n * 0.035, 0.17, 24, 'st_frame', bevel=0.006), cyl('_', c + n * 0.035, c + n * 0.041, 0.125, 24, 'st_glass')] + \
        bolt_circle(c + n * 0.035, n, 0.148, 8, d=0.014, h=0.004, m='st_steel')


def nozzle(c, d, m='st_steel'):
    c, d = Vector(c), Vector(d).normalized()
    return revolve_dir([(0.012, 0.0), (0.016, 0.02), (0.034, 0.075), (0.031, 0.075), (0.012, 0.02)], c, d, m)


def revolve_dir(profile, c, d, m, segs=14):
    ob = revolve('_', profile, segs, 'Z', (0, 0, 0), m, closed=True, cap=False)
    ob.data.transform(Matrix.Translation(c) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4())
    ob.data.update()
    return ob


def build_module():
    P = [revolve('_', [(0, -2.3), (0.55, -2.3), (1.05, -2.05), (1.2, -1.75), (1.2, 1.75), (1.05, 2.05), (0.55, 2.3), (0, 2.3)], 48, 'X', (0, 0, 0), 'st_white')]
    P += [band(-1.79, -1.71, 1.225, 'st_frame', 0.035), band(1.71, 1.79, 1.225, 'st_frame', 0.035), band(-0.64, -0.60, 1.212, 'st_frame'),
          band(0.36, 0.40, 1.212, 'st_frame'), band(0.45, 1.55, 1.214, 'st_mli', 0.024), band(-1.62, -0.69, 1.210, 'st_blanket')]
    for x, a in ((-0.42, -135), (-0.02, -135), (-0.22, 135)):                  # иллюминаторы: два — к Земле
        P += porthole(x, a)
    ax = -1.15                                            # --- шлюз: люк к «зениту», рядом с подножием мачты
    P += [cyl('_', (ax, 0, 0.9), (ax, 0, 1.72), 0.60, 32, 'st_white'), cyl('_', (ax, 0, 1.72), (ax, 0, 1.78), 0.64, 32, 'st_frame', bevel=0.006),
          cyl('_', (ax, 0, 1.78), (ax, 0, 1.83), 0.47, 32, 'st_hatch', bevel=0.01), cyl('_', (ax, 0, 1.83), (ax, 0, 1.86), 0.10, 16, 'st_frame', bevel=0.004),
          cyl('_', (ax, 0, 1.86), (ax, 0, 1.905), 0.018, 10, 'st_steel'), torus('_', (ax, 0, 1.90), 0.15, 0.011, 'Z', 'st_rail', segs=28),
          box('_', (0.14, 0.22, 0.07), (ax - 0.56, 0, 1.80), bevel=0.01, mat_name='st_frame')]
    for k in range(3):
        an = math.radians(90 + 120 * k)
        P.append(cyl('_', (ax, 0, 1.90), (ax + 0.15 * math.cos(an), 0.15 * math.sin(an), 1.90), 0.008, 8, 'st_rail'))
        an2 = math.radians(30 + 120 * k)
        P.append(box('_', (0.07, 0.05, 0.05), (ax + 0.50 * math.cos(an2), 0.50 * math.sin(an2), 1.805), bevel=0.006, mat_name='st_steel', rot=(0, 0, 30 + 120 * k)))
    P += bolt_circle((ax, 0, 1.78), (0, 0, 1), 0.585, 16, d=0.03, h=0.010, m='st_steel')
    for sx in (-1, 1):                                    # фары выхода
        c = Vector((ax + sx * 0.50, 0.44, 1.72))
        P += [cyl('_', c, c + Vector((0, 0, 0.20)), 0.012, 8, 'st_frame'), box('_', (0.08, 0.06, 0.06), c + Vector((0, -0.01, 0.23)), bevel=0.008, mat_name='st_dark'),
              box('_', (0.06, 0.004, 0.04), c + Vector((0, -0.042, 0.23)), mat_name='emissive_lamp')]
    for s in (-1, 1):
        P += rail((ax - 0.4, s * 0.75, 0.94), (ax + 0.4, s * 0.75, 0.94), (0, s * 0.045, 0.055), mat_name='st_rail')
    P += rail((-0.48, 0.3, 1.13), (-0.48, -0.3, 1.13), (0, 0, 0.09), mat_name='st_rail')
    # --- оборудование на корпусе
    # (блок оборудования — на скате +Y: скат −Y, обращённый к зрителю, занят названием станции)
    P += [box('_', (0.7, 0.5, 0.3), (-0.2, 0.75, 1.0), bevel=0.02, mat_name='st_blanket'), cyl('_', (-0.2, 0.62, 1.15), (-0.2, 0.62, 1.19), 0.03, 12, 'st_steel'),
          pipe('_', [(-0.2, 0.62, 1.19), (-0.2, 0.5, 1.26), (-0.22, 0.32, 1.24), (-0.25, 0.25, 1.18)], 0.012, 'st_cable'),
          cyl('_', (0.9, 0, -1.19), (0.9, 0, -1.24), 0.07, 14, 'st_frame'), cyl('_', (0.9, 0, -1.2), (0.9, 0, -2.1), 0.02, 8, 'st_frame'),
          cyl('_', (0.9, 0, -2.1), (0.9, 0, -2.3), 0.02, 14, 'st_white', r1=0.09)]
    for a in (-62, 62):                                   # штыревые антенны
        P += [cyl('_', pt(1.62, a, 1.19), pt(1.62, a, 1.26), 0.03, 10, 'st_frame'), cyl('_', pt(1.62, a, 1.26), pt(1.62, a, 2.15), 0.006, 6, 'st_steel')]
    for a, segs in ((-30, ((-0.5, 0.2), (0.55, 1.25))), (30, ((0.55, 1.25),)), (150, ((-1.5, -0.8), (-0.5, 0.2), (0.55, 1.25))),
                    (-150, ((-1.5, -0.8), (0.55, 1.25)))):
        for x0, x1 in segs:                               # поручни вдоль корпуса
            P += rail(pt(x0, a, 1.215), pt(x1, a, 1.215), rad(a) * 0.065, mat_name='st_rail')
    for sx in (-1, 1):                                    # блоки двигателей ориентации на конусах
        for a in (45, 135, 225, 315):
            n, c = rad(a), pt(sx * 1.95, a, 1.10)
            P += [box('_', (0.16, 0.14, 0.10), c + n * 0.045, bevel=0.012, mat_name='st_dark', rot=(-a, 0, 0)), nozzle(c + n * 0.09, n),
                  nozzle(c + n * 0.05 + Vector((sx * 0.08, 0, 0)), (sx, 0, 0)), nozzle(c + n * 0.05 + n.cross(Vector((1, 0, 0))) * 0.07, n.cross(Vector((1, 0, 0))))]
    P += [cyl('_', pt(-0.25, -90, 1.19), pt(-0.25, -90, 1.24), 0.11, 20, 'st_frame', bevel=0.006), cyl('_', pt(-0.25, -90, 1.24), pt(-0.25, -90, 1.30), 0.035, 12, 'st_steel')]
    return part(P, 'mayak_body', 'A')


def build_arms():
    P = [truss('_', MAST_Z0, 4.72, MAST_W, 5, axis='Z', mat_name='st_frame'), box('_', (0.72, 0.72, 0.05), (0, 0, MAST_Z0 + 0.035), bevel=0.008, mat_name='st_frame')]
    for i in range(5):                                    # мачта: ступени-поручни, жгут в хомутах (выходит к блоку в углу +X +Y)
        z = 1.5 + i * 0.7
        P += rail((-0.17, 0.25, z), (0.17, 0.25, z), (0, 0.075, 0), mat_name='st_rail')
        P.append(cyl('_', (0.215, 0.215, z - 0.1), (0.215, 0.215, z - 0.088), 0.023, 12, 'st_clamp'))
    P.append(pipe('_', [(0.215, 0.215, 1.22), (0.215, 0.215, 3.0), (0.215, 0.215, 4.72)], 0.019, 'st_cable', sides=10))
    for sg in (-1, 1):
        a, b = (ARM0, ARM1) if sg > 0 else (-ARM1, -ARM0)
        P += [truss('_', a, b, ARM_W, 4, axis='X', mat_name='st_frame'), box('_', (0.06, 0.92, 0.92), (sg * (ARM0 + 0.03), 0, 0), bevel=0.01, mat_name='st_frame'),
              box('_', (0.62, 0.62, 0.62), (sg * 3.25, 0, 0), bevel=0.03, segs=3, mat_name='st_mli'),
              box('_', (0.5, 0.66, 0.4), (sg * 5.1, 0, 0), bevel=0.02, mat_name='st_blanket'), box('_', (0.30, 0.02, 0.18), (sg * 5.1, -0.335, 0.02), mat_name='st_amber'),
              pipe('_', [(sg * ARM0, -0.3, -0.36), (sg * 4.0, -0.31, -0.37), (sg * ARM1, -0.3, -0.36)], 0.02, 'st_cable'),
              cyl('_', (sg * ARM1, 0, 0), (sg * WING_X0, 0, 0), 0.22, 24, 'st_frame', bevel=0.012),
              cyl('_', (sg * (WING_X0 - 0.03), 0, 0), (sg * (WING_X0 + 0.02), 0, 0), 0.26, 24, 'st_steel', bevel=0.006),
              box('_', (0.3, 0.3, 0.22), (sg * 5.85, 0, 0.52), bevel=0.02, mat_name='st_dark'), box('_', (1.6, 0.07, 0.16), (sg * 4.15, 0, -0.48), bevel=0.01, mat_name='st_frame')]
        P += bolt_circle((sg * (WING_X0 + 0.02), 0, 0), (sg, 0, 0), 0.225, 10, d=0.03, h=0.01, m='st_steel')
        for k in range(4):
            x0 = ARM0 + 0.12 + k * 0.925
            P += rail((sg * x0, 0.4, 0.4), (sg * (x0 + 0.68), 0.4, 0.4), (0, 0.045, 0.06), mat_name='st_rail')
            P.append(box('_', (0.03, 0.05, 0.05), (sg * (x0 + 0.34), -0.31, -0.365), bevel=0.01, segs=2, mat_name='st_clamp'))
        for d in ((0, 0, 1), (0, 1, 0), (0, -1, 0), (sg, 0, 0)):
            P.append(nozzle(Vector((sg * 5.85, 0, 0.52)) + Vector(d) * (0.11 if d[2] else 0.15), d))
    g = Vector(DISH_G)                                    # привод антенны
    P += [cyl('_', (g.x, -0.4, 0), g, 0.07, 14, 'st_frame'), box('_', (0.3, 0.22, 0.3), g, bevel=0.03, mat_name='st_frame')]
    return part(P, 'mb_arms', 'B')


def build_rads():
    P = []
    for sg in (-1, 1):                                    # радиаторы: панель, коллекторы, подкосы
        x = sg * 4.15
        P += [box('_', (1.6, 0.04, 2.8), (x, 0, -1.95), bevel=0.004, segs=1, mat_name='st_rad'), box('_', (1.64, 0.06, 0.05), (x, 0, -3.36), bevel=0.01, mat_name='st_frame'),
              pipe('_', [(x - 0.74, 0.035, -0.56), (x - 0.74, 0.035, -3.30), (x - 0.60, 0.035, -3.32)], 0.012, 'st_steel'),
              pipe('_', [(x + 0.74, 0.035, -0.56), (x + 0.74, 0.035, -3.30), (x + 0.60, 0.035, -3.32)], 0.012, 'st_steel'),
              cyl('_', (x - 0.55, 0.3, -0.38), (x - 0.55, 0.03, -1.3), 0.012, 8, 'st_frame'), cyl('_', (x + 0.55, 0.3, -0.38), (x + 0.55, 0.03, -1.3), 0.012, 8, 'st_frame')]
    return part(P, 'mb_rads', 'D')


def cell_panel(size, c, rot=None):
    ob = box('_', size, c, mat_name='st_back', rot=rot)
    ob.data.materials.append(mat('st_cell'))
    for p in ob.data.polygons:                            # сторона к Солнцу (+Z панели) — солнечные элементы
        if p.area > size[0] * size[1] * 0.9 and (p.normal.z > 0 if rot is None else p.index == max(
                (q.index for q in ob.data.polygons if q.area > size[0] * size[1] * 0.9), key=lambda i: ob.data.polygons[i].center.z - c[2])):
            p.material_index = 1
    return ob


def wing_parts():
    L = [cyl('_', (WING_X0, 0, 0), (WING_X1, 0, 0), 0.045, 14, 'st_frame'), cyl('_', (WING_X0, 0, 0), (WING_X0 + 0.22, 0, 0), 0.07, 16, 'st_steel', bevel=0.008)]
    for k in range(4):
        xa = WING_X0 + 0.25 + k * 1.47
        for s in (-1, 1):
            L += [cell_panel((1.42, 1.34, 0.018), (xa + 0.71, s * 0.80, 0)), box('_', (1.42, 0.03, 0.03), (xa + 0.71, s * 1.47, 0), mat_name='st_frame'),
                  box('_', (0.05, 0.07, 0.03), (xa + 0.3, s * 0.115, -0.012), bevel=0.006, mat_name='st_steel'),
                  box('_', (0.05, 0.07, 0.03), (xa + 1.12, s * 0.115, -0.012), bevel=0.006, mat_name='st_steel')]
        L.append(cyl('_', (xa - 0.025, -1.48, 0), (xa - 0.025, 1.48, 0), 0.016, 8, 'st_frame'))
    L += [cyl('_', (WING_X1 - 0.03, -1.48, 0), (WING_X1 - 0.03, 1.48, 0), 0.02, 8, 'st_frame'),
          pipe('_', [(WING_X0 + 0.1, 0.06, -0.05), (WING_X0 + 3.0, 0.07, -0.055), (WING_X1 - 0.2, 0.06, -0.05)], 0.008, 'st_cable', sides=6)]
    return L


def build_wings():
    wl = part(wing_parts(), 'wing_L', 'W')
    wr = mirror_x(wl, 'wing_R')                           # правое крыло — зеркальная копия с той же развёрткой (тот же участок атласа)
    shade(wr, 40)
    wr['chart_of'] = 'wing_L'
    set_origin(wl, (WING_X0, 0, 0))
    set_origin(wr, (-WING_X0, 0, 0))
    return wl, wr


def build_dish():
    g, a = Vector(DISH_G), Vector(sc2st(0, -1, 0))        # ось зеркала — к Земле
    D = [revolve('_', [(0, 0), (0.3, 0.025), (0.6, 0.1), (0.9, 0.225), (1.2, 0.4), (1.2, 0.37), (0.9, 0.19), (0.6, 0.06), (0.3, -0.02), (0, -0.045)],
                 48, 'Z', (0, 0, 0), 'st_dish'), torus('_', (0, 0, 0.385), 1.2, 0.014, 'Z', 'st_frame', segs=48)]
    F = Vector((0, 0, 0.95))
    zb = lambda r: 0.2778 * r * r - 0.075
    for k in range(12):                                   # рёбра жёсткости с тыла
        c, s = math.cos(math.radians(30 * k)), math.sin(math.radians(30 * k))
        for r0, r1 in ((0.18, 0.7), (0.7, 1.17)):
            D.append(cyl('_', (r0 * c, r0 * s, zb(r0)), (r1 * c, r1 * s, zb(r1)), 0.012, 6, 'st_frame'))
    for k in range(3):
        an = math.radians(90 + 120 * k)
        D.append(cyl('_', (1.15 * math.cos(an), 1.15 * math.sin(an), 0.37), F, 0.012, 8, 'st_frame'))
    D += [cyl('_', F - Vector((0, 0, 0.14)), F + Vector((0, 0, 0.02)), 0.07, 16, 'st_frame', bevel=0.006),
          cyl('_', F - Vector((0, 0, 0.20)), F - Vector((0, 0, 0.14)), 0.045, 14, 'st_dark', r1=0.07),
          cyl('_', (0, 0, -0.30), (0, 0, -0.03), 0.16, 20, 'st_frame', bevel=0.01), torus('_', (0, 0, zb(0.7)), 0.7, 0.012, 'Z', 'st_frame', segs=36)]
    dish = part(D, 'dish', 'D')
    dish.data.transform(Matrix.Translation(g + a * 0.30) @ Vector((0, 0, 1)).rotation_difference(a).to_matrix().to_4x4())
    dish.data.update()
    set_origin(dish, g)
    return dish


def build_wreck():
    """Набор разрушений: оторванное крыло, две смятые секции фермы, 10 мелких обломков. Разложены в ряд вдоль X у начала координат."""
    rnd = random.Random(5)
    OBJ = []
    spine = [Vector((0, 0, 0)), Vector((2.0, 0, 0.08)), Vector((3.8, 0.1, 0.45)), Vector((5.4, 0.3, 1.25))]
    L = [pipe('_', spine, 0.045, 'st_frame'), cyl('_', (-0.02, 0, 0), (0.2, 0, 0), 0.07, 16, 'st_steel', bevel=0.008)]
    for k in range(4):                                    # оторванное крыло: гнутый лонжерон, 5 панелей из 8, часть вывернута
        t = (k + 0.5) / 4 * 3
        i = min(int(t), 2)
        c = spine[i].lerp(spine[i + 1], t - i)
        for s in (-1, 1):
            if (k, s) in ((1, 1), (2, -1), (3, 1)):
                L.append(box('_', (rnd.uniform(0.25, 0.5), 0.03, 0.03), c + Vector((0, s * 0.2, 0)), mat_name='st_frame', rot=(0, rnd.uniform(-40, 40), rnd.uniform(-60, 60))))
                continue
            L.append(cell_panel((1.3, 1.3, 0.018), tuple(c + Vector((0, s * 0.8, 0))), rot=(rnd.uniform(-30, 30), -12 * k + rnd.uniform(-10, 10), rnd.uniform(-8, 8))))
    L.append(pipe('_', [spine[0], spine[0] + Vector((-0.3, 0.1, -0.2)), spine[0] + Vector((-0.45, 0.35, -0.15)), spine[0] + Vector((-0.75, 0.3, 0.1))], 0.012, 'st_cable'))
    w = part(L, 'wreck_wing', 'A')
    w.location = (-9.5, 0, 0)
    OBJ.append(w)
    for name, n, x0, bend in (('wreck_truss_a', 3, -2.6, 0.45), ('wreck_truss_b', 2, 1.2, -0.3)):      # секции фермы: гнутая и смятая
        t = truss('_', 0, n * 0.925, ARM_W, n, mat_name='st_frame')
        Lx = n * 0.925
        for v in t.data.vertices:
            q = v.co.x / Lx
            v.co.z += bend * Lx * q * q
            v.co.y *= 1 - 0.45 * q * (name[-1] == 'b')
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.006
        extra = [t, pipe('_', [(0.1, -0.3, -0.36), (Lx * 0.5, -0.33, -0.30), (Lx * 0.8, -0.5, -0.1)], 0.02, 'st_cable')]
        if name[-1] == 'a':
            extra += rail((0.12, 0.4, 0.4), (0.8, 0.4, 0.4), (0, 0.045, 0.06), mat_name='st_rail')
        t = part(extra, name, 'A')
        t.location = (x0, 0, 0)
        OBJ.append(t)
    for i in range(10):                                   # мелкие обломки
        kind = i % 5
        rot = (rnd.uniform(0, 360), rnd.uniform(0, 360), rnd.uniform(0, 360))
        if kind == 0:
            P = [cell_panel((rnd.uniform(0.4, 0.9), rnd.uniform(0.3, 0.7), 0.018), (0, 0, 0))]
        elif kind == 1:
            P = [cyl('_', (-rnd.uniform(0.2, 0.5), 0, 0), (rnd.uniform(0.2, 0.5), 0.05, 0.1), 0.024, 10, 'st_frame'), cyl('_', (0.0, 0, 0), (0.25, 0.3, 0.1), 0.014, 8, 'st_frame')]
        elif kind == 2:
            b = box('_', (0.35, 0.3, 0.25), (0, 0, 0), bevel=0.03, segs=3, mat_name='st_mli')
            for v in b.data.vertices:
                v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.03
            P = [b]
        elif kind == 3:
            P = [box('_', (0.5, 0.06, 0.06), (0, 0, 0), mat_name='st_frame'), box('_', (0.06, 0.34, 0.06), (0.22, 0.17, 0), mat_name='st_frame'),
                 cyl('_', (-0.25, 0, 0), (-0.42, 0.1, 0.12), 0.012, 6, 'st_cable')]
        else:
            P = [box('_', (rnd.uniform(0.5, 0.8), 0.02, rnd.uniform(0.3, 0.6)), (0, 0, 0), mat_name='st_rad')] + rail((-0.2, 0.02, 0), (0.2, 0.02, 0), (0, 0.06, 0), mat_name='st_rail')
        ob = part(P, 'wreck_bit_%02d' % i, 'A')
        ob.rotation_euler = tuple(math.radians(r) for r in rot)
        ob.location = (4.2 + (i % 5) * 1.25, -0.9 + (i // 5) * 1.8, 0)
        OBJ.append(ob)
    return OBJ


if __name__ == '__main__':
    clear_scene()
    use_coll(ID)
    root = empty(ID, (0, 0, 0), size=0.5)
    specials = {'st_glass': dict(base=(0.02, 0.03, 0.04), rough=0.06), 'emissive_lamp': dict(base=(0.9, 0.9, 0.85), emis=(1.0, 0.95, 0.85), strength=6.0)}
    if ID == 'mayak_station':
        wl, wr = build_wings()
        OBJ = [build_module(), build_arms(), build_rads(), wl, wr, build_dish()]
        for w in (wl, wr):
            w.rotation_euler = (math.radians(-WING_TILT), 0, 0)
        marker('eye_rail', EYE_RAIL, sc2st(0, -1, 0))
        marker('eye_work', EYE_WORK, (0, 0, -1))
        marker('relay_mount', (0, 0, 4.72), (0, 0, 1))
        cfg = dict(
            title='Станция «Маяк»: базовый модуль со шлюзом, ферма, мачта, два солнечных крыла, антенна, радиаторы', main='station',
            sets={'A': ('station_module', 'T_MayakModule'), 'B': ('station_truss', 'T_MayakTruss'), 'W': ('station_wing', 'T_MayakWing'), 'D': ('station_dish', 'T_MayakDish')},
            set_notes={'A': 'базовый модуль, шлюз, оборудование на корпусе', 'B': 'ферменные консоли, мачта, блоки оборудования, поручни',
                       'W': 'солнечные крылья (левое и правое делят один участок атласа)', 'D': 'антенна и радиаторы'},
            join={'mayak_body': ['mb_arms', 'mb_rads']}, specials=specials,
            origin='центр базового модуля; X вдоль фермы, Z вдоль мачты (оси станции)',
            export_pose='крылья повёрнуты к Солнцу (%.1f° вокруг X), ось антенны направлена на Землю' % -WING_TILT,
            moving={'wing_L': dict(axis='X (опорная точка на оси привода)', note='в файле повёрнуто к Солнцу на %.1f°; 0° — плоскость крыла в плоскости XY станции' % -WING_TILT),
                    'wing_R': dict(axis='X (опорная точка на оси привода)', note='то же'),
                    'dish': dict(axis='привод в опорной точке', note='антенна Ø 2,4 м; в файле ось зеркала направлена на Землю')},
            notes=['В сцене станция накренена на 45° вокруг X (мачта — назад-вверх, к Солнцу): вектор из осей зрителя (x, y, z) в оси станции = (x, y·cos45° − z·sin45°, y·sin45° + z·cos45°).',
                   'Блок ретранслятора с оголовком мачты выше z = 4,72 м — отдельная модель mayak_relay в тех же осях (метка relay_mount).',
                   'Слоты: st_glass — стекло иллюминаторов (без текстуры), emissive_lamp — фары у шлюза.'],
            extra=dict(axes='оси станции (Blender): X вдоль фермы, Z вдоль мачты, метры. В glb оси пересчитаны экспортёром в Y вверх'))
        extra = dict(dish=dict(pivot=list(DISH_G), axis=list(sc2st(0, -1, 0))), wing=dict(x0=WING_X0, x1=WING_X1, tilt=-WING_TILT))
    else:
        OBJ = build_wreck()
        cfg = dict(title='Станция «Маяк»: набор разрушений — оторванное крыло, две секции фермы, 10 мелких обломков', main='wreck',
                   sets={'A': ('wreck', 'T_MayakWreck')}, specials=specials, moving={},
                   origin='куски разложены у начала координат в ряд вдоль X; у каждого своя опорная точка', export_pose='куски лежат раздельно; расставляет и вращает сцена',
                   notes=['wreck_wing — оторванное крыло (опорная точка — корень лонжерона), wreck_truss_a / _b — секции фермы, wreck_bit_00…09 — мелкие обломки.'],
                   extra=dict(axes='оси Blender (Z вверх), метры. В glb оси пересчитаны экспортёром в Y вверх'))
        extra = {}
    for o in list(bpy.data.collections[ID].all_objects):
        if o is not root and o.parent is None:
            set_parent(o, root)
    json.dump(cfg, open(os.path.join(EXP, 'final_cfg.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    finish_model(ID, EXP, OBJ, CLS, extra=dict(tex={at: v[1] for at, v in cfg['sets'].items()}, station=extra))
