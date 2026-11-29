# s2_shots.py — приёмочные кадры моделей сцены 2 (Cycles, без окна): космос, Солнце за спиной, отсвет Земли.
#   bash tools/bg.sh "load('suit_fp_final.blend'); run('s2_shots.py', S2_ID='suit_fp', LIVE_VIEWS=['fp_fwd'])"
# Кадры: shots/_tmp/S2B_<id>_<вид>.png. Оси зрителя: вперёд −Y, вверх +Z, влево +X (для станции — после поворота корня).
import bpy, os, math, json, time
from mathutils import Vector, Matrix, Quaternion

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('shots_kit.py', 's2_shape.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
ID = S2_ID
SAMPLES = globals().get('LIVE_SAMPLES', 48)
SIZE = globals().get('LIVE_SIZE', (1280, 720))
OUT = os.path.join(ROOT, 'shots', '_tmp')
sc = bpy.context.scene
for im in bpy.data.images:
    if im.filepath:
        im.reload()


def emis_mat(name, col, strength, clouds=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength
    em.inputs['Color'].default_value = (*col, 1)
    if clouds:
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 0.035
        nz.inputs['Detail'].default_value = 8.0
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.48, (*col, 1)
        ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.66, (0.85, 0.88, 0.92, 1)
        nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


def space(root_M=Matrix.Identity(4), sun_k=5.0, earth_k=1.3):
    for nm in ('sun', 'earth', 'rail'):                   # повторный запуск в открытом окне: убрать прежние заглушки
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)
    """Чёрный мир, Солнце из-за спины (15° вправо, 20° вверх), Земля 62° по курсу как светящийся шар."""
    w = bpy.data.worlds.new('space')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
    sc.world = w
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy, L.angle = sun_k, math.radians(0.6)
    so = bpy.data.objects.new('sun', L)
    sc.collection.objects.link(so)
    so.rotation_euler = (root_M.to_3x3() @ -Vector(SUN_SC)).to_track_quat('-Z', 'Y').to_euler()
    me = bpy.data.meshes.new('earth')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=300.0 * math.sin(math.radians(EARTH_DEG / 2)))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(emis_mat('earth_x', (0.05, 0.19, 0.52), earth_k, True))
    eo = bpy.data.objects.new('earth', me)
    sc.collection.objects.link(eo)
    eo.location = root_M @ Vector((0, -300, 0))


def metal_mat(name, col, rough=0.35):
    return simple_mat(name, col, rough, 1.0)


def fp(pitch=0.0, yaw=0.0, fov=90.0, M=Matrix.Identity(4)):
    p, y = math.radians(pitch), math.radians(yaw)
    d = Vector((-math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    cam = camera('cam_s2', (0, 0, 0), (0, -1, 0), fov=fov, clip=(0.02, 3000.0))
    cam.matrix_world = M @ d.to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    return cam


def ext(loc, tgt, fov=45.0, M=Matrix.Identity(4), up=(0, 0, 1)):
    loc, tgt = Vector(loc), Vector(tgt)
    cam = camera('cam_s2', (0, 0, 0), (0, -1, 0), fov=fov, clip=(0.02, 3000.0))
    f = (tgt - loc).normalized()
    r = f.cross(Vector(up)).normalized()
    R = Matrix((r, r.cross(f), -f)).transposed().to_4x4()
    cam.matrix_world = M @ Matrix.Translation(loc) @ R
    return cam


JOBS = []                                             # очередь кадров: (имя, подготовка сцены или None, функция камеры)
DONE = os.path.join(OUT, 'live_done.txt')


def run_jobs():
    """Без окна — кадры подряд; в открытом окне — очередь обычных F12 по таймеру (окно не блокируется),
    готовность — файл shots/_tmp/live_done.txt."""
    if os.path.exists(DONE):
        os.remove(DONE)
    st = {'cur': None, 't': 0.0}

    def tick():
        if bpy.app.is_job_running('RENDER'):
            return 2.0
        if st['cur']:
            print('S2B %s %s %.0f с' % (ID, st['cur'], time.time() - st['t']))
            st['cur'] = None
        old = bpy.data.objects.get('cam_s2')
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        if not JOBS:
            open(DONE, 'w', encoding='utf-8').write('done ' + ID)
            return None
        name, prep, fn = JOBS.pop(0)
        if prep:
            prep()
        sc.camera = fn()
        sc.render.filepath = os.path.join(OUT, 'S2B_%s_%s.png' % (ID, name))
        st['cur'], st['t'] = name, time.time()
        if bpy.app.background:
            bpy.ops.render.render(write_still=True)
            return 0.01
        w = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=w, screen=w.screen):
            bpy.ops.render.render('INVOKE_DEFAULT', write_still=True)
        return 3.0
    if bpy.app.background:
        while tick() is not None:
            pass
    else:
        bpy.app.timers.register(tick, first_interval=0.5)
        print('очередь кадров запущена:', len(JOBS))


setup_cycles(SIZE[0], SIZE[1], samples=SAMPLES, bounces=5)
sc.cycles.adaptive_threshold = 0.04
todo = globals().get('LIVE_VIEWS')

if ID == 'suit_fp':
    MAN = json.load(open(os.path.join(ROOT, 'export', ID, 'manifest.json'), encoding='utf-8'))
    space()
    me = bpy.data.meshes.new('rail')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.017, radius2=0.017, depth=1.38)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'Y'), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(metal_mat('rail_x', (0.80, 0.62, 0.25)))
    ro = bpy.data.objects.new('rail', me)
    sc.collection.objects.link(ro)
    ro.location = (0.135, RAIL_REL[0], RAIL_REL[1])

    def pose(p):
        d = MAN['poses'][p]
        for nm, t in d['parts'].items():
            o = bpy.data.objects[nm]
            o.hide_render = False
            o.matrix_world = Matrix.Translation(Vector(t['loc'])) @ Quaternion(t['quat']).to_matrix().to_4x4()
        for nm in d['hidden']:
            bpy.data.objects[nm].hide_render = True
        ro.hide_render = p in ('p2', 'p3')
        car = bpy.data.objects['sf_carabiner']
        car.hide_render = p in ('p2', 'p3')
        bpy.context.view_layer.update()
    VIEWS = {
        'fp_fwd': ('p1', lambda: fp(0)), 'fp_down40': ('p1b', lambda: fp(-40)), 'fp_right40': ('p1', lambda: fp(-16, 40)),
        'fp_left': ('p1', lambda: fp(-24, -26, 60)), 'fp_up40': ('p1', lambda: fp(40)), 'fp_free': ('p3', lambda: fp(-22)),
        'ext_glove': ('p1', lambda: ext((0.36, -0.36, -0.04), (0.22, -0.56, -0.215), 42)),
        'ext_chest': ('p3', lambda: ext((0.10, -0.52, -0.08), (0.0, -0.14, -0.40), 46)),
        'fp_chest': ('p3', lambda: fp(-66, 0, 60)),
    }
    JOBS += [(v, (lambda p=VIEWS[v][0]: pose(p)), VIEWS[v][1]) for v in (todo or VIEWS)]
if ID == 'mayak_relay':
    M1 = Matrix.Translation(Vector(EYE_RAIL)) @ Matrix.Rotation(math.radians(ROLL), 4, 'X')
    M2 = Matrix.Translation(Vector(EYE_WORK)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    space(M1)
    VIEWS = {
        'fp_rail': lambda: fp(-30, 34, 80, M1), 'fp_work': lambda: fp(0, 0, 90, M2), 'fp_mod': lambda: fp(-4, 22, 50, M2),
        'fp_conn': lambda: fp(18, -8, 50, M2),
        'ext_block': lambda: ext((1.75, 1.55, 6.95), (0.30, 0.0, 5.80), 40),
        'ext_rail': lambda: ext((0.95, 0.30, 6.62), (0.62, -0.13, 6.16), 40),
        'ext_back': lambda: ext((-1.35, -1.5, 6.45), (-0.05, 0.0, 5.72), 40),
        'ext_door': lambda: ext((-1.25, 0.75, 6.75), (-0.33, 0.0, 6.12), 40),
    }
    JOBS += [(v, None, VIEWS[v]) for v in (todo or VIEWS)]
run_jobs()
