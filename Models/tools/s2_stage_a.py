# s2_stage_a.py — сцена 2, этап A: блок-модели всех четырёх позиций и кадры для листов (Workbench, без окна).
#   bash tools/bg.sh "fresh(); run('s2_stage_a.py')"
#   bash tools/bg.sh "fresh(); run('s2_stage_a.py', S2_VIEWS=['fp_fwd'], S2_MOON=False)"     — часть кадров, без Луны
# Итог: src/s2_stageA.blend, shots/_tmp/S2A_<кадр>.png, shots/_tmp/S2A_meta.json. Листы — python tools/s2_sheet_a.py.
import bpy, bmesh, os, sys, math, json, time
from mathutils import Vector, Matrix, Euler, Quaternion
from bpy_extras.object_utils import world_to_camera_view

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('kit.py', 'shots_kit.py', 's2_shape.py', 's2_station.py', 's2_suit.py', 's2_moon.py', 's2_moon_break.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
VIEWS = globals().get('S2_VIEWS')
DO_MOON = globals().get('S2_MOON', True)
OUT = os.path.join(ROOT, 'shots', '_tmp')
os.makedirs(OUT, exist_ok=True)
T0 = time.time()

clear_scene()
for _n, (_c, _m, _r) in dict(
        clay=((0.6, 0.6, 0.6, 1), 0, 0.6), white=((0.82, 0.82, 0.80, 1), 0, 0.6), mli_gold=((0.80, 0.58, 0.20, 1), 0.7, 0.35),
        cell=((0.62, 0.44, 0.14, 1), 0.8, 0.3), frame=((0.56, 0.58, 0.61, 1), 0.8, 0.4), dark=((0.10, 0.10, 0.11, 1), 0.2, 0.6),
        rail=((0.78, 0.62, 0.22, 1), 0.6, 0.4), radiator=((0.93, 0.93, 0.93, 1), 0, 0.5), label=((0.95, 0.95, 0.92, 1), 0, 0.6),
        suit=((0.86, 0.86, 0.83, 1), 0, 0.8), suit_grey=((0.50, 0.52, 0.55, 1), 0.1, 0.6), amber=((0.86, 0.48, 0.08, 1), 0, 0.6),
        glove=((0.27, 0.28, 0.30, 1), 0, 0.8), glove_back=((0.80, 0.80, 0.77, 1), 0, 0.8), helmet_in=((0.15, 0.15, 0.16, 1), 0, 0.7),
        visor_gold=((0.80, 0.58, 0.15, 0.42), 0.9, 0.1), pad=((0.46, 0.44, 0.41, 1), 0, 0.9), indicator=((0.95, 0.72, 0.28, 1), 0, 0.5),
        earth=((0.15, 0.36, 0.72, 1), 0, 0.9), moon_surf=((0.40, 0.39, 0.38, 1), 0, 0.9), moon_frac=((0.12, 0.11, 0.105, 1), 0, 0.9),
        moon_a=((0.50, 0.49, 0.47, 1), 0, 0.9), moon_b=((0.62, 0.50, 0.36, 1), 0, 0.9), moon_c=((0.36, 0.46, 0.58, 1), 0, 0.9)).items():
    defmat(_n, _c, _m, _r)

# ============================== сборка ==============================
build_station()
build_wreck()
E = Vector(EYE_RAIL)
M1 = Matrix.Translation(E) @ Matrix.Rotation(math.radians(ROLL), 4, 'X')
M2 = Matrix.Translation(Vector(EYE_WORK)) @ Matrix.Rotation(math.radians(90), 4, 'X')
SUITS = dict(
    p1=build_suit('p1', M1, dict(L=('grip', (E.x + 0.23, RAIL_Y, RAIL_Z)), R=('grip', (E.x - 0.23, RAIL_Y, RAIL_Z)), legs=(72, 16, 62))),
    p1b=build_suit('p1b', M1, dict(L=('grip', (E.x + 0.23, RAIL_Y, RAIL_Z)), R=('grip', (E.x - 0.23, RAIL_Y, RAIL_Z)), legs=(110, 16, 45))),
    p2=build_suit('p2', M2, dict(L=('grip', (0.53, RAIL_Y, RAIL_Z)), R=('free', (-0.16, -0.20, -0.12), (0.2, -0.8, 0.1), (0, 0.2, 1)),
                                 legs=(20, 8, 25))),
    p3=build_suit('p3', M1, dict(L=('free', (0.30, -0.40, -0.36), (-0.25, -0.9, 0.15), (0, 0, 1)),
                                 R=('free', (-0.30, -0.40, -0.36), (0.25, -0.9, 0.15), (0, 0, 1)), legs=(48, 14, 55), tether=False)))
use_coll('earth')
FWD = Vector(sc2st(0, -1, 0))
UP = Vector(sc2st(0, 0, 1))
ball('earth', E + FWD * 300.0, 300.0 * math.sin(math.radians(EARTH_DEG / 2)), 'earth', 64)

FR_C, HERO_C, MOON_C, MOONX_C, MOON_RD = Vector((0, 400, 0)), Vector((0, 800, 0)), Vector((0, 1500, 0)), Vector((0, 1900, 0)), 50.0
FRAGS = [('moon_frag_huge_1', 5.0, '140 км', -9.5, True), ('moon_frag_huge_2', 3.6, '95 км', -4.2, True),
         ('moon_frag_huge_3', 2.6, '60 км', -0.4, True), ('moon_frag_mid_1', 1.7, '2,2 км', 2.6, False),
         ('moon_frag_mid_2', 1.3, '900 м', 4.6, False), ('moon_frag_mid_3', 1.0, '350 м', 6.2, False),
         ('moon_frag_small_1', 0.8, '120 м', 7.5, False), ('moon_frag_small_2', 0.6, '30 м', 8.6, False)]
if DO_MOON:
    use_coll('frags')
    for k, (nm, sz, lab, x, sf) in enumerate(FRAGS):
        rr = random.Random(100 + k)
        o = frag(nm, sz, 21 + k * 7, n_planes=12 if sf else 16, surf=sf, sub=5,
                 aspect=(1.0, 0.8, 0.5) if sf else (1.0, rr.uniform(0.65, 0.95), rr.uniform(0.55, 0.85)), top=0.30)
        o.location = FR_C + Vector((x, 0, 0))
        if not sf:
            o.rotation_euler = (rr.uniform(0, 6), rr.uniform(0, 6), rr.uniform(0, 6))
    use_coll('hero')
    hero = frag('moon_frag_hero', 40.0, 77, n_planes=22, surf=False, sub=6, rough=0.06, aspect=(1.0, 0.78, 0.66))
    hero.location = HERO_C
    hero.rotation_euler = (0.4, 0.2, 0.9)
    for cn in ('mayak', 'suit_p1', 'dummy_p1'):
        e = bpy.data.objects.new('inst_' + cn, None)
        e.instance_type = 'COLLECTION'
        e.instance_collection = bpy.data.collections[cn]
        e.location = HERO_C + Vector((36, -2, -8))
        link(e)
    seeds, labels, junction = moon_seeds()
    use_coll('moon')
    cells = moon_break(MOON_RD, MOON_C, seeds, labels)
    use_coll('moon_x')
    for i, ob in cells:
        c = Vector(ob['cen'])
        ob.location = MOON_C + c.normalized() * MOON_RD * 0.012                 # стадия «трещины»: щели 1 %
        x = ob.copy()
        x.location = MOONX_C + c.normalized() * MOON_RD * (0.16 if i < 3 else 0.42)
        link(x)
    json.dump(dict(seeds=[list(s) for s in seeds], labels=labels, bodies=len(cells), junction=list(junction), R_km=MOON_R_KM),
              open(os.path.join(OUT, 'S2A_moon.json'), 'w'))
    print('S2A moon: %d тел из %d семян' % (len(cells), len(seeds)))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'src', 's2_stageA.blend'))
print('S2A built in %.0f s' % (time.time() - T0))

# ============================== кадры ==============================
META = {}
if VIEWS and os.path.exists(os.path.join(OUT, 'S2A_meta.json')):
    META = json.load(open(os.path.join(OUT, 'S2A_meta.json')))
BLACK = (0.004, 0.004, 0.006)


def cam_axes(name, loc, target, up=(0, 0, 1), fov=None, ortho=None, clip=(0.05, 5000.0)):
    loc, target = Vector(loc), Vector(target)
    cam = camera(name, loc, (0, -1, 0), fov=fov, ortho=ortho, clip=clip)
    f = (target - loc).normalized()
    r = f.cross(Vector(up)).normalized()
    cam.matrix_world = Matrix.Translation(loc) @ Matrix((r, r.cross(f), -f)).transposed().to_4x4()
    return cam


def shot(name, cam, colls, size, bg=None, dims=(), marks=(), arrows=()):
    if VIEWS and name not in VIEWS:
        return
    sc = bpy.context.scene
    setup_workbench(size[0], size[1])
    sc.render.film_transparent = bg is None
    sc.render.image_settings.color_mode = 'RGBA' if bg is None else 'RGB'
    if bg is not None:
        sc.world.color = bg
    show_only(colls)
    sc.camera = cam
    bpy.context.view_layer.update()

    def pj(p):
        v = world_to_camera_view(sc, cam, Vector(p))
        return [round(v.x, 4), round(1 - v.y, 4)]
    META[name] = dict(size=list(size), dims=[[pj(a), pj(b), t] for a, b, t in dims], marks=[[pj(p), t] for p, t in marks],
                      arrows=[[pj(a), pj(b), t] for a, b, t in arrows])
    sc.render.filepath = os.path.join(OUT, 'S2A_%s.png' % name)
    bpy.ops.render.render(write_still=True)


ST = ['mayak', 'suit_p1', 'dummy_p1']
LIMB = FWD * math.cos(math.radians(EARTH_DEG / 2)) - UP * math.sin(math.radians(EARTH_DEG / 2))
T = Vector((0, 0, 2.2))
G = Vector(DISH_G)
shot('st_persp', cam_axes('c', T + Vector(sc2st(6, 28, 13)), T + Vector((0.6, 0, -0.6)), UP, fov=45), ST, (1500, 860),
     dims=[((-12.5, 1.75, 0), (12.5, 1.75, 0), 'размах 25,0 м'), ((0.5, 0.35, 1.15), (0.5, 0.35, 6.0), 'мачта 4,85 м')],
     marks=[(E, 'рабочее место: блок ретранслятора'), (G + Vector((0.9, -1.4, -0.9)), 'антенна Ø 2,4 м'),
            ((9.5, 0.9, 0), 'крыло 6,15 × 2,94 м'), ((-2.3, 0, -0.9), 'модуль Ø 2,4 × 4,6 м')])
shot('st_plan', cam_axes('c', (0, -0.3, 60), (0, -0.3, 0), (0, -1, 0), ortho=27.5), ST, (1650, 600),
     dims=[((-12.5, 2.35, 0), (12.5, 2.35, 0), '25,0 м'), ((6.35, -1.95, 0), (12.5, -1.95, 0), '6,15 м'),
           ((12.95, -1.47, 0), (12.95, 1.47, 0), '2,94'), ((-2.3, 1.65, 0), (2.3, 1.65, 0), '4,6 м'),
           ((-6.0, -0.95, 0), (-2.3, -0.95, 0), '3,7 м')],
     marks=[(E, 'глаз'), (G + Vector((0, -1.6, 0)), 'антенна'), ((-1.15, 0, 1.8), 'шлюз')])
shot('st_side', cam_axes('c', (40, 0.3, 2.9), (0, 0.3, 2.9), UP, ortho=13.5), ST, (900, 900),
     dims=[((0, 0.75, 1.15), (0, 0.75, 6.0), '4,85 м'), ((0, -1.2, -1.75), (0, 1.2, -1.75), 'Ø 2,4 м')],
     marks=[(E, 'глаз')],
     arrows=[(E + FWD * 0.5, E + FWD * 4.2, 'к Земле'), (E + Vector(SUN_ST) * 0.6, E + Vector(SUN_ST) * 3.4, 'Солнце'),
             (E + LIMB * 0.5, E + LIMB * 4.2, 'нижний край Земли')])
B0 = Vector((0, 0, BLOCK_Z1 - 0.2))
shot('block_ext', cam_axes('c', B0 + Vector((2.1, 2.0, 1.7)), B0 + Vector((0.42, 0, 0.05)), (0, 0, 1), fov=40), ['mayak'], (1100, 760),
     dims=[((-0.415, 0.34, 5.4), (0.415, 0.34, 5.4), '0,83 м'), ((0.47, -0.30, 6.0), (0.47, 0.30, 6.0), '0,60'),
           ((RAIL_X0, RAIL_Y, RAIL_Z + 0.07), (RAIL_X1, RAIL_Y, RAIL_Z + 0.07), 'поручень 1,38 м')],
     marks=[((-0.42, 0, 6.33), 'крышка панели'), ((0, -0.06, 6.05), 'сменные модули'),
            ((0, 0.14, 6.05), 'разъёмы и жгут')])
SC = E + Vector(sc2st(0, -0.1, -0.75))
shot('suit_ext', cam_axes('c', SC + Vector(sc2st(2.3, -1.9, 0.35)), SC, UP, fov=42), ST, (900, 900),
     marks=[(Vector(M1 @ Vector((0, -0.21, 0.13))), 'светофильтр (поднят)'), (Vector(M1 @ Vector((0, -0.2, -0.33))), 'грудной блок'),
            (Vector(M1 @ Vector((-0.21, -0.13, -0.5))), 'катушка фала')])
WC = Vector((-0.2, 60, 0.3))
shot('wreck', cam_axes('c', WC + Vector((2, -22, 13)), WC, (0, 0, 1), ortho=20.5), ['wreck'], (1650, 560))
FPC = ['mayak', 'suit_p1', 'earth']
shot('fp_fwd', fp_cam('c', SUITS['p1'], 0), FPC, (1280, 720), bg=BLACK)
shot('fp_down40', fp_cam('c', SUITS['p1'], -40), FPC, (1280, 720), bg=BLACK)
shot('fp_legs', fp_cam('c', SUITS['p1b'], -40), ['mayak', 'suit_p1b', 'earth'], (1280, 720), bg=BLACK)
shot('fp_right40', fp_cam('c', SUITS['p1'], -18, 40), FPC, (1280, 720), bg=BLACK)
shot('fp_up40', fp_cam('c', SUITS['p1'], 40), FPC, (1280, 720), bg=BLACK)
shot('fp_work', fp_cam('c', SUITS['p2'], -6, 6), ['mayak', 'suit_p2', 'earth'], (1280, 720), bg=BLACK)
shot('fp_free', fp_cam('c', SUITS['p3'], -22), ['suit_p3', 'earth'], (1280, 720), bg=BLACK)
if DO_MOON:
    shot('frags', cam_axes('c', FR_C + Vector((0, -30, 24)), FR_C + Vector((-1.5, 0, -0.3)), (0, 0, 1), ortho=24.0), ['frags'], (1650, 520),
         marks=[(FR_C + Vector((x, -0.2, -sz * 0.42 - 0.15)), lab) for nm, sz, lab, x, sf in FRAGS])
    shot('hero', cam_axes('c', HERO_C + Vector((25, -90, 40)), HERO_C + Vector((10, 0, -3)), (0, 0, 1), ortho=86.0), ['hero', 'mayak', 'suit_p1', 'dummy_p1'], (1200, 760),
         dims=[(HERO_C + Vector((-20, -3, -19)), HERO_C + Vector((20, -3, -19)), '≈ 40 м')],
         marks=[(HERO_C + Vector((36, -2, -1)), '«Маяк», 25 м')])
    shot('moon_asm', cam_axes('c', MOON_C + Vector((205, 42, 30)), MOON_C, (0, 0, 1), fov=31), ['moon'], (900, 900), bg=BLACK)
    shot('moon_expl', cam_axes('c', MOONX_C + Vector((300, 62, 44)), MOONX_C, (0, 0, 1), fov=31), ['moon_x'], (900, 900), bg=BLACK)
json.dump(META, open(os.path.join(OUT, 'S2A_meta.json'), 'w'), ensure_ascii=False, indent=1)
print('S2A done in %.0f s, кадров: %d' % (time.time() - T0, len(META)))
