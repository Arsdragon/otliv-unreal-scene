# s2_suit_fp.py — скафандр «Янтарь-4» от первого лица (suit_fp), детализация: геометрия, развёртки, позы.
#   bash tools/bg.sh "fresh(); run('s2_suit_fp.py'); run('d_bake.py', BAKE_ID='suit_fp')"
#   python tools/d_tex.py suit_fp A   (и G, C, H)
#   bash tools/bg.sh "load('suit_fp.blend'); os.environ['D_ID']='suit_fp'; run('d_final.py')"
# Оси зрителя: начало — глаз, вперёд −Y, вверх +Z, влево +X. Все подвижные части — прямые потомки корня suit_fp;
# положения частей во всех позах пишутся в манифест (poses), поза экспорта — p1 (обе руки на поручне).
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Quaternion

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('kit.py', 'uvkit.py', 'partkit.py', 'dkit.py', 's2_shape.py', 's2_suit.py', 's2_suit_parts.py', 's2_suit_body.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
ID = 'suit_fp'
EXP = os.path.join(ROOT, 'export', ID)
os.makedirs(EXP, exist_ok=True)

CLS = {'s_fabric': 1, 's_fabric_grey': 2, 's_hard': 3, 's_ring': 4, 's_bellows': 5, 's_amber': 6, 's_block': 7, 's_panel': 8,
       's_label': 9, 's_metal': 10, 's_rubber': 11, 's_pad': 12, 's_helm': 13, 's_strap': 14, 'g_fabric': 15, 'g_palm': 16,
       'g_tip': 17, 'g_pad': 18, 'g_ring': 19, 'g_lock': 20, 'g_bellows': 21, 'g_cuff': 22, 'g_strap': 23, 'g_dark': 24,
       'g_orange': 25, 's_tether': 26, 'm_chrome': 27, 's_screen': 28, 'm_steel': 29, 'm_alu': 30, 'm_orange': 31, 'c_knob': 32,
       'c_placard': 33, 's_dial': 34, 's_foam': 35,
       'visor_glass': 60, 'visor_filter': 61, 'emissive_indicator': 62, 'glove_light': 63}
_PV = {'s_fabric': (0.80, 0.80, 0.77), 's_fabric_grey': (0.36, 0.37, 0.39), 's_hard': (0.82, 0.82, 0.80), 's_ring': (0.62, 0.64, 0.67),
       's_bellows': (0.07, 0.072, 0.075), 's_amber': (0.80, 0.42, 0.06), 's_block': (0.62, 0.64, 0.65), 's_panel': (0.06, 0.065, 0.07),
       's_label': (0.85, 0.85, 0.82), 's_metal': (0.40, 0.40, 0.42), 's_rubber': (0.03, 0.03, 0.032), 's_pad': (0.42, 0.40, 0.36),
       's_helm': (0.11, 0.115, 0.12), 's_strap': (0.20, 0.21, 0.23), 'g_fabric': (0.78, 0.78, 0.76), 'g_palm': (0.115, 0.12, 0.125),
       'g_tip': (0.085, 0.087, 0.09), 'g_pad': (0.19, 0.20, 0.21), 'g_ring': (0.66, 0.68, 0.70), 'g_lock': (0.30, 0.31, 0.33),
       'g_bellows': (0.075, 0.077, 0.08), 'g_cuff': (0.80, 0.79, 0.76), 'g_strap': (0.20, 0.21, 0.23), 'g_dark': (0.02, 0.02, 0.02),
       'g_orange': (0.80, 0.42, 0.06), 's_tether': (0.78, 0.44, 0.08), 'm_chrome': (0.92, 0.92, 0.92), 's_screen': (0.74, 0.76, 0.72),
       'm_steel': (0.40, 0.40, 0.42), 'm_alu': (0.72, 0.73, 0.74), 'm_orange': (0.80, 0.42, 0.06), 'c_knob': (0.05, 0.05, 0.055),
       'c_placard': (0.85, 0.85, 0.82), 's_dial': (0.86, 0.86, 0.82), 's_foam': (0.04, 0.04, 0.045),
       'visor_glass': (0.8, 0.9, 1.0, 0.10), 'visor_filter': (0.75, 0.50, 0.12, 0.45), 'emissive_indicator': (1.0, 0.62, 0.18),
       'glove_light': (1.0, 0.96, 0.88)}
for _n, _c in _PV.items():
    defmat(_n, _c if len(_c) == 4 else (*_c, 1), metallic=1.0 if _n in ('s_ring', 's_metal', 'g_ring', 'g_lock', 'm_chrome', 'm_steel', 'm_alu') else 0.0,
           rough=0.5, emis=2.0 if _n in ('emissive_indicator', 'glove_light') else 0.0)

LF = L_FORE                              # локоть — шарнир запястья
E1 = Vector(EYE_RAIL)
M1 = Matrix.Translation(E1) @ Matrix.Rotation(math.radians(ROLL), 4, 'X')                 # корень в осях станции: поза у поручня
M2 = Matrix.Translation(Vector(EYE_WORK)) @ Matrix.Rotation(math.radians(90), 4, 'X')     # у сервисной панели
GBASE = Matrix(((0, 0, -1), (0, 1, 0), (1, 0, 0))).transposed()                           # оси хвата в осях зрителя при ρ = 0
POLE = lambda side: Vector((side * 0.7, 0.25, -1.0))
SHV = lambda side: Vector((side * SH[0], SH[1], SH[2]))


def ik2(sh, w, pole):
    d = w - sh
    D = min(d.length, (L_UP + LF) * 0.999)
    u = d.normalized()
    a = (L_UP * L_UP - LF * LF + D * D) / (2 * D)
    h = math.sqrt(max(L_UP * L_UP - a * a, 0.0))
    p = pole - u * pole.dot(u)
    return sh + u * a + p.normalized() * h


def grip_frame(side, rail_pt, kind_F, rho):
    """Матрица кисти в хвате на поручне вдоль X: rho — поворот вокруг поручня (градусы)."""
    Rg = Matrix.Rotation(math.radians(rho), 3, 'X') @ GBASE
    pv = hand_pivot('grip', kind_F)
    D = Matrix.Diagonal((GS, GS, GS * (-1 if side > 0 else 1)))
    M = Rg.to_4x4()
    M.translation = Vector(rail_pt) + Rg @ (D @ pv)
    return M


def free_frame(wrist, f, up):
    f, up = Vector(f).normalized(), Vector(up)
    up = (up - f * up.dot(f)).normalized()
    M = Matrix((-up, -f, up.cross(f))).transposed().to_4x4()
    M.translation = Vector(wrist)
    return M


def hand_F(side, Mh):
    """Направление запястье → локоть в осях хвата для данной постановки кисти."""
    e = ik2(SHV(side), Mh.translation, POLE(side))
    v = Mh.to_3x3().transposed() @ (e - Mh.translation).normalized()
    return Vector((v.x, v.y, -v.z if side > 0 else v.z))


def solve_grip(side, rail_pt, F):
    """Подобрать поворот кисти вокруг поручня так, чтобы предплечье шло вдоль оси раструба перчатки (F)."""
    best = None
    for rho in range(-70, 71, 2):
        Mh = grip_frame(side, rail_pt, F, rho)
        if (Mh.translation - SHV(side)).length > (L_UP + LF) * 0.995:
            continue
        err = hand_F(side, Mh).angle(Vector(F))
        if best is None or err < best[0]:
            best = (err, rho, Mh)
    return best


def arm_mats(side, Mh):
    sh = SHV(side)
    w = Mh.translation
    e = ik2(sh, w, POLE(side))
    return frame_z(sh, e - sh, POLE(side)), frame_z(e, w - e, -(Mh.to_3x3() @ Vector((1, 0, 0))))


def leg_mats(side, tf, ab, kf):
    tf, ab, kf = math.radians(tf), math.radians(ab), math.radians(kf)
    H = Vector((side * HIP[0], HIP[1], HIP[2]))
    td = Vector((side * math.sin(ab), -math.sin(tf) * math.cos(ab), -math.cos(tf) * math.cos(ab)))
    K = H + td * 0.43
    sa = tf - kf
    sd = Vector((side * math.sin(ab) * 0.4, -math.sin(sa), -math.cos(sa))).normalized()
    return frame_z(H, td, (0, math.cos(tf), -math.sin(tf))), frame_z(K, sd, (0, math.cos(sa), -math.sin(sa)))


# ============================== позы ==============================
F_GRIP = Vector((0.2, 0.97, 0.0))
for _ in range(4):                                        # p1: кисть правой руки на поручне, ось раструба — по предплечью
    F_GRIP = hand_F(-1, grip_frame(-1, (-0.23, RAIL_REL[0], RAIL_REL[1]), F_GRIP, -22.0))
F_FREE = Vector((0.1, 0.99, 0.0))
P3R = ((-0.30, -0.40, -0.36), (0.25, -0.9, 0.15), (0, 0, 1))
for _ in range(4):
    F_FREE = hand_F(-1, free_frame(*P3R))
RAIL2 = M2.inverted() @ Vector((0.56, RAIL_Y, RAIL_Z))    # точка поручня для левой руки в позе у панели
g2 = solve_grip(1, RAIL2, F_GRIP)
POSES = {}
for _nm, _hands, _legs in (
        ('p1', dict(L=('grip', grip_frame(1, (0.23, RAIL_REL[0], RAIL_REL[1]), F_GRIP, -22.0)),
                    R=('grip', grip_frame(-1, (-0.23, RAIL_REL[0], RAIL_REL[1]), F_GRIP, -22.0))), (72, 16, 62)),
        ('p1b', None, (110, 16, 45)),
        ('p2', dict(L=('grip', g2[2]), R=('free', free_frame((-0.16, -0.20, -0.12), (0.2, -0.8, 0.1), (0, 0.2, 1)))), (20, 8, 25)),
        ('p3', dict(L=('free', free_frame((0.30, -0.40, -0.36), (-0.25, -0.9, 0.15), (0, 0, 1))), R=('free', free_frame(*P3R))), (48, 14, 55))):
    _hands = _hands or _prev
    _prev = _hands
    ps = {}
    for key, side in (('L', 1), ('R', -1)):
        kind, Mh = _hands[key]
        ua, fa = arm_mats(side, Mh)
        ps['sf_uparm_' + key], ps['sf_forearm_' + key] = ua, fa
        ps['sf_hand_grip_' + key] = Mh if kind == 'grip' else None
        ps['sf_hand_free_' + key] = Mh if kind == 'free' else None
        ps['sf_thigh_' + key], ps['sf_shin_' + key] = leg_mats(side, *_legs)
    POSES[_nm] = ps
print('F_GRIP', [round(v, 3) for v in F_GRIP], 'F_FREE', [round(v, 3) for v in F_FREE], 'p2: поворот хвата %d°, отклонение запястья %.0f°'
      % (g2[1], math.degrees(g2[0])))

# ============================== сборка ==============================
clear_scene()
use_coll(ID)
root = empty(ID, (0, 0, 0), size=0.1)
OBJ, JOINTS = [], []
P1 = POSES['p1']
for side, key in ((1, 'L'), (-1, 'R')):
    for fn, nm in ((build_uparm, 'sf_uparm_'), (build_forearm, 'sf_forearm_'), (build_thigh, 'sf_thigh_'), (build_shin, 'sf_shin_')):
        o = fn(side)
        o.matrix_world = P1[nm + key]
        OBJ.append(o)
    for kind, F in (('grip', F_GRIP), ('free', F_FREE)):
        o, js, lens = build_hand(kind, side, F)
        o.matrix_world = P1['sf_hand_grip_' + key]         # свободная кисть в позе экспорта стоит на месте хвата (скрыть в сцене)
        OBJ.append(o)
        JOINTS += js
        e = marker('glove_light_%s_%s' % (kind, key), (0, 0, 0), size=0.02)
        e.matrix_world = o.matrix_world @ Matrix.Translation(lens)
        set_parent(e, o)
OBJ += build_torso() + build_chest() + build_helmet()
car = build_carabiner()
car.matrix_world = Matrix.Translation(Vector((-0.915 + 0.45, RAIL_REL[0], RAIL_REL[1] - 0.075)))
OBJ.append(car)
marker('helmet_center', CH, (0, -1, 0))
marker('tether_out', (-0.178, -0.218, -0.454), (0, -1, 0))
set_parent(marker('tether_hook', car.matrix_world.translation, (0, 0, -1)), car)
for o in list(bpy.data.collections[ID].all_objects):
    if o is not root and o.parent is None:
        set_parent(o, root)


def tq(M):
    return dict(loc=[round(v, 4) for v in M.translation], quat=[round(v, 5) for v in M.to_quaternion()])


MOVING = {'sf_filter': dict(axis='X через центр шлема (опорная точка детали)', range_deg=[FILTER_OPEN, 0],
                            note='светофильтр: 0° — опущен (закрывает всё стекло), %g° — поднят; в экспорте поднят' % FILTER_OPEN)}
for nm in P1:
    MOVING[nm] = dict(axis='свободно (шарнир в опорной точке)', note='положение в каждой позе — manifest.poses')
cfg = dict(
    title='Скафандр «Янтарь-4» от первого лица', main='suit_body',
    sets={'A': ('suit_body', 'T_SuitBody'), 'B': ('suit_legs', 'T_SuitLegs'), 'FL': ('suit_forearm_L', 'T_SuitForearmL'), 'FR': ('suit_forearm_R', 'T_SuitForearmR'),
          'GL': ('suit_glove_L', 'T_SuitGloveL'), 'GR': ('suit_glove_R', 'T_SuitGloveR'), 'HL': ('suit_glove_free_L', 'T_SuitGloveFreeL'),
          'HR': ('suit_glove_free_R', 'T_SuitGloveFreeR'), 'C': ('suit_chest', 'T_SuitChest'), 'H': ('suit_helmet', 'T_SuitHelmet')},
    set_notes={'A': 'торс и плечи', 'B': 'бёдра и голени с ботинками', 'FL': 'левое предплечье с планшетом (крупный план первого кадра)', 'FR': 'правое предплечье',
               'GL': 'левая кисть в хвате (крупный план первого кадра)', 'GR': 'правая кисть в хвате', 'HL': 'левая свободная кисть', 'HR': 'правая свободная кисть',
               'C': 'грудной блок с пультом, катушка фала, карабин', 'H': 'шлем изнутри и рамка светофильтра'},
    join={'sf_helmet': ['sf_helmet_back'], 'sf_chest': ['sf_chest_panel']},
    specials={'visor_glass': dict(base=(0.85, 0.92, 1.0), alpha=0.05, rough=0.02),
              'visor_filter': dict(base=(0.55, 0.36, 0.08), alpha=0.55, rough=0.05),
              'emissive_indicator': dict(base=(0.9, 0.6, 0.2), emis=(1.0, 0.62, 0.18), strength=3.0),
              'glove_light': dict(base=(0.9, 0.9, 0.85), emis=(1.0, 0.96, 0.88), strength=8.0)},
    origin='глаз зрителя (камера); шлем и торс закреплены на теле, голова внутри шлема поворачивается на ±40°',
    export_pose='p1: обе руки в хвате на поручне, светофильтр поднят; свободные кисти стоят на месте кистей в хвате — скрыть',
    moving=MOVING,
    notes=['Ближняя плоскость отсечения камеры — не больше 3 см: стекло шлема в 14 см от глаза, кромка проёма в 15–20 см.',
           'Проём стекла от глаза: ±68° в стороны, +38° вверх, −72° вниз. Стекло — слот visor_glass (развёртка 0…1 по проёму: можно положить царапины и запотевание).',
           'Кисти: sf_hand_grip_* — хват поручня Ø 34 мм, sf_hand_free_* — расслабленная; в каждой позе показывать ту, что указана в poses, вторую скрыть.',
           'Поручень в позе p1: ось вдоль X, (y; z) = (%.3f; %.3f) от глаза. Поза p2 — у сервисной панели (корень повёрнут ещё на 45° вокруг X, см. eye_work станции).' % RAIL_REL,
           'p1b — как p1, но колени подтянуты: только так ботинки видны через стекло при взгляде вниз.',
           'Карабин sf_carabiner — отдельная деталь; трос фала тянет сцена от метки tether_out (катушка) к метке tether_hook.',
           'Фонари перчаток — слот glove_light, метки glove_light_*; индикаторы на нижней кромке стекла и на пульте — слот emissive_indicator.'],
    extra=dict(axes='оси зрителя (Blender): начало — глаз, вперёд −Y, вверх +Z, влево +X. В glb оси пересчитаны экспортёром в Y вверх',
               poses={p: dict(parts={k: tq(m) for k, m in ps.items() if m is not None}, hidden=[k for k, m in ps.items() if m is None])
                      for p, ps in POSES.items()},
               pose_notes='loc — метры, quat — (w, x, y, z); оси зрителя (Blender), относительно корня suit_fp',
               joints_m=dict(shoulder=list(SH), hip=list(HIP), upper_arm=L_UP, forearm=LF, thigh=0.43, shin=0.42)))
json.dump(cfg, open(os.path.join(EXP, 'final_cfg.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
finish_model(ID, EXP, OBJ, CLS, extra=dict(tex={at: v[1] for at, v in cfg['sets'].items()}, joints=JOINTS, filter_open=FILTER_OPEN, chest=dict(c=list(CHEST_C), uy=list(CHEST_UY)),
                                             helm=dict(center=list(CH), R=RH, A=HELM_A, up=HELM_UP, down=HELM_DN, n=HELM_N)))
