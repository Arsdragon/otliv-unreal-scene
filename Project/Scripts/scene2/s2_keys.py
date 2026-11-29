# Scene 2 "Priliv": grey placeholders (station, hands, fragments) and the five key frames.
#   import s2_keys as K; K.placeholders(); K.swarm(); K.kf(1)   -> then shoot the camera CAM_KF
# The viewer's eyes are at the origin and look along +X at the Earth; left is -Y. Near things are in cm.
# Directions "az, el": degrees from +X to the right (+Y) and up.
import math, random
import unreal
import s2_build as B
from s1u import EAS, find, spawn
import s1u

EAL = unreal.EditorAssetLibrary
SHAPE = '/Engine/BasicShapes/'
KM = B.KM


def dirv(az, el):
    a, e = math.radians(az), math.radians(el)
    return (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))


def _ph(label, shape, mat, loc, size, rot=(0, 0, 0), folder='Station'):
    """a placeholder: basic shape scaled to size (cm); rot = (pitch, yaw, roll)"""
    a = spawn(unreal.StaticMeshActor, label, loc, rot, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(EAL.load_asset(SHAPE + shape))
    c.set_material(0, EAL.load_asset(B.D + '/Mat/' + mat))
    a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    return a


def _rod(label, mat, p0, p1, dia, folder='Station'):
    d = unreal.Vector(p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    ln = d.length()
    r = unreal.MathLibrary.make_rot_from_z(d)
    a = _ph(label, 'Cylinder', mat, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2), (dia, dia, ln), folder=folder)
    a.set_actor_rotation(r, False)
    return a


def placeholders():
    # the truss in front of the viewer, along Y, with a handrail on it
    _ph('ph_truss', 'Cube', 'M_PhGrey', (86, 120, -80), (34, 1900, 34))
    _rod('ph_rail', 'M_PhWhite', (52, -70, -30), (52, 70, -30), 3.4)
    _rod('ph_rail_s1', 'M_PhWhite', (52, -62, -30), (72, -62, -63), 2.4)
    _rod('ph_rail_s2', 'M_PhWhite', (52, 62, -30), (72, 62, -63), 2.4)
    _ph('ph_relay', 'Cube', 'M_PhWhite', (128, 4, -86), (70, 64, 46))
    _ph('ph_relay_lid', 'Cube', 'M_PhGrey', (134, 46, -56), (56, 3, 50), rot=(0, 0, -25))
    # solar wings (gold), the dish looking at the Earth, the base module with the airlock behind us on the left
    _ph('ph_wing_R', 'Cube', 'M_PhGold', (120, 760, -70), (330, 820, 3), rot=(0, 0, 14))
    _ph('ph_wing_L', 'Cube', 'M_PhGold', (120, -960, -70), (330, 820, 3), rot=(0, 0, -14))
    _ph('ph_dish', 'Sphere', 'M_PhWhite', (300, -560, -190), (24, 140, 140))
    _rod('ph_dish_mast', 'M_PhGrey', (86, -560, -80), (290, -560, -190), 9)
    _rod('ph_module', 'M_PhWhite', (-560, -300, -150), (-40, -300, -150), 230)
    _rod('ph_airlock', 'M_PhGrey', (-200, -300, -150), (-200, -150, -150), 130)
    _ph('ph_radiator', 'Cube', 'M_PhWhite', (-360, -300, -360), (300, 4, 200))
    _rod('ph_tether', 'M_PhWhite', (10, 22, -62), (60, 150, -52), 1.2)
    # the viewer's arms and gloves on the handrail
    for s, y in (('L', -1), ('R', 1)):
        _rod('ph_arm_' + s, 'M_PhWhite', (14, 30 * y, -52), (45, 19 * y, -33), 11.5, folder='Hands')
        _ph('ph_glove_' + s, 'Cube', 'M_PhGrey', (50.5, 18 * y, -30.5), (13, 11, 9.5), rot=(-20, 0, 0), folder='Hands')
    # the light of the sky (the Earth) for the metal and the shadows
    sk = spawn(unreal.SkyLight, 'SkyLight', folder='Light')
    sc = sk.light_component
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property('source_type', unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sc.set_intensity(1.0)
    sc.set_editor_property('lower_hemisphere_is_black', False)
    print('placeholders')


def debris(seed=3):
    """pieces of the station around the viewer after it is destroyed (key frame 5)"""
    rnd = random.Random(seed)
    kinds = [('Cube', 'M_PhGold', (140, 260, 3)), ('Cube', 'M_PhGrey', (30, 220, 30)), ('Cube', 'M_PhWhite', (60, 50, 40)),
             ('Cylinder', 'M_PhWhite', (9, 9, 180)), ('Cube', 'M_PhGold', (60, 90, 2)), ('Cube', 'M_PhGrey', (16, 16, 70))]
    for i in range(16):
        sh, mat, sz = kinds[i % len(kinds)]
        az, el, dist = rnd.uniform(-70, 70), rnd.uniform(-32, 30), rnd.uniform(350, 3200)
        v = dirv(az, el)
        k = rnd.uniform(0.6, 1.4)
        _ph('ph_debris_%02d' % i, sh, mat, (v[0] * dist, v[1] * dist, v[2] * dist), (sz[0] * k, sz[1] * k, sz[2] * k),
            rot=(rnd.uniform(-180, 180), rnd.uniform(-180, 180), rnd.uniform(-180, 180)), folder='Debris')
    print('debris')


def _component(actor, cls):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    hs = sds.k2_gather_subobject_data_for_instance(actor)
    p = unreal.AddNewSubobjectParams(parent_handle=hs[0], new_class=cls, blueprint_context=None)
    h, fail = sds.add_new_subobject(p)
    return unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))


MOON_BREAK = (9800.0, -11600.0, 900.0)       # km: the breaking Moon at 5:40 (16 500 km at 5:20, then closer to the Earth)


def swarm(seed=7, n=2600):
    """the broken Moon for key frame 4: three main bodies, large pieces, thousands of small ones with a tail to the Earth"""
    rnd = random.Random(seed)
    root = find('Celestial')
    for a in list(EAS.get_all_level_actors()):
        if str(a.get_folder_path()) == 'Swarm': EAS.destroy_actor(a)
    c0 = MOON_BREAK
    hit = (B.EARTH_POS[0] - 5600.0, -2500.0, 500.0)                      # where the main body will strike
    ax = [hit[i] - c0[i] for i in range(3)]
    L = math.sqrt(sum(v * v for v in ax)); ax = [v / L for v in ax]
    # two directions across the axis
    up = (0.0, 0.0, 1.0)
    s1 = (ax[1] * up[2] - ax[2] * up[1], ax[2] * up[0] - ax[0] * up[2], ax[0] * up[1] - ax[1] * up[0])
    n1 = math.sqrt(sum(v * v for v in s1)); s1 = [v / n1 for v in s1]
    s2 = (ax[1] * s1[2] - ax[2] * s1[1], ax[2] * s1[0] - ax[0] * s1[2], ax[0] * s1[1] - ax[1] * s1[0])
    def at(along, a, b):
        return tuple(c0[i] + ax[i] * along + s1[i] * a + s2[i] * b for i in range(3))
    for i, (along, a, b, r) in enumerate(((1500.0, 150.0, 60.0, 980.0), (-650.0, -1250.0, 420.0, 800.0), (-900.0, 1150.0, -520.0, 640.0))):
        m = B._sm('Body%d' % i, 'SM_Body%d' % i, 'M_Moon', at(along, a, b), r, 'Swarm', root,
                  rot=(rnd.uniform(-40, 40), rnd.uniform(-180, 180), rnd.uniform(-40, 40)))
    host = spawn(unreal.StaticMeshActor, 'SwarmHost', folder='Swarm')
    host.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    host.attach_to_actor(root, '', unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
    for k in range(3):
        comp = _component(host, unreal.HierarchicalInstancedStaticMeshComponent)
        comp.set_mobility(unreal.ComponentMobility.MOVABLE)
        comp.set_static_mesh(EAL.load_asset(B.D + '/Mesh/SM_Lump%d' % k))
        comp.set_material(0, EAL.load_asset(B.D + '/Mat/M_Frag'))
        comp.set_cast_shadow(False)
        T = []
        for j in range(n // 3):
            u = rnd.random()
            if u < 0.55:        # the cloud around the bodies
                along, sp = rnd.gauss(0, 1500.0), 1400.0
            else:               # the tail to the Earth: thinner and narrower with the distance
                along = rnd.expovariate(1.0 / 3800.0) + 800.0
                sp = 1100.0 * math.exp(-along / 9000.0) + 250.0
            if along > L * 0.93: along = rnd.uniform(0.0, L * 0.9)
            p = at(along, rnd.gauss(0, sp), rnd.gauss(0, sp * 0.7))
            r = min(260.0, 9.0 / (rnd.random() ** 0.9 + 0.03))           # km: many small, few large
            T.append(unreal.Transform(unreal.Vector(p[0] * KM, p[1] * KM, p[2] * KM),
                                      unreal.Rotator(rnd.uniform(-180, 180), rnd.uniform(-180, 180), rnd.uniform(-180, 180)),
                                      unreal.Vector(r, r * rnd.uniform(0.6, 1.0), r * rnd.uniform(0.5, 0.9))))
        comp.add_instances(T, False, True)
    # dust: soft clouds around the bodies and along the tail
    for i, (along, r, sq) in enumerate(((0.0, 2700.0, (1.35, 1.0, 0.9)), (2600.0, 1500.0, (2.4, 0.8, 0.7)), (5600.0, 1000.0, (3.0, 0.7, 0.6)), (-600.0, 3600.0, (1.0, 1.05, 0.95)))):
        d = B._sm('Dust%d' % i, 'SM_Ball', 'M_DustCloud', at(along, 0, 0), (r * sq[0], r * sq[1], r * sq[2]), 'Swarm', root)
        d.set_actor_rotation(unreal.MathLibrary.make_rot_from_x(unreal.Vector(*ax)), False)
    print('swarm', n)


def _show(folder, on):
    for a in EAS.get_all_level_actors():
        if str(a.get_folder_path()) == folder:
            a.set_is_temporarily_hidden_in_editor(not on)
            a.set_actor_hidden_in_game(not on)


def _earth_local(world_dir):
    """a direction from the Earth's centre, given in the world -> the Earth's own axes (for ImpactDir, Imp0..7)"""
    e = find('Earth')
    v = e.get_actor_transform().inverse_transform_direction(unreal.Vector(*world_dir))
    v.normalize()
    return (v.x, v.y, v.z)


KF = {
    # moon: (az, el, km); cam: (pitch, yaw); sun: (r, g, b, strength); near: strength of the Sun on the station (lux)
    1: dict(t=40, moon=(176, 6, 60000), cam=(-8, 0), sun=(1.0, 0.97, 0.92, 1.6), near=5.0, earthlight=0.45, stars=0.3, bias=0.0,
            show=('Station', 'Hands')),
    2: dict(t=170, moon=(172, 9, 7500), cam=(6, 175), sun=(1.0, 0.97, 0.92, 1.6), near=5.0, earthlight=0.45, stars=0.45, bias=1.3,
            show=('Station',), shine=(0.55, 0.75, 1.0, 0.08), spin=20),
    3: dict(t=195, moon=(-140.3, 20.0, 7900), cam=(13, -139), sun=(1.0, 0.97, 0.92, 1.6), near=0.0, earthlight=0.5, stars=1.0, bias=2.0, corona=0.35,
            show=('Station',), shine=(0.55, 0.75, 1.0, 0.055), eclipse=0.0, spin=26),
    4: dict(t=340, moon=None, cam=(1, -33), sun=(1.0, 0.80, 0.56, 1.15), near=3.0, earthlight=0.42, stars=0.3, bias=0.1,
            show=('Station', 'Swarm'), shine=(0.55, 0.75, 1.0, 0.04), crack=(0.75, 1.0), dust=0.12,
            imps=[(-30, 16, 22.0), (-12, -24, 9.0), (-38, -6, 3.5), (8, 30, 0.6)]),
    5: dict(t=421, moon=None, cam=(-3, -7), sun=(1.0, 0.80, 0.58, 1.15), near=2.6, earthlight=0.9, earthcol=(1.0, 0.42, 0.20), stars=0.35, bias=-0.1,
            show=('Debris', 'Swarm'), shine=(1.0, 0.5, 0.3, 0.04), crack=(0.75, 1.0), dust=0.2,
            impact=((-24, 7), 11.0, (0.42, 0.09, 1.0, 1.0)),
            imps=[(-34, 22, 95.0), (-8, -27, 80.0), (-44, -8, 70.0), (12, 33, 60.0), (30, -12, 48.0), (-16, 40, 30.0), (22, 10, 14.0), (-50, 26, 6.0)]),
}


def kf(n):
    k = KF[n]
    # the Pacific side to the viewer (150 W in the middle), the north tilted 15 degrees to us
    find('Earth').set_actor_rotation(unreal.MathLibrary.compose_rotators(unreal.Rotator(pitch=0, yaw=30, roll=0), unreal.Rotator(pitch=15, yaw=0, roll=0)), False)
    for f in ('Station', 'Hands', 'Debris', 'Swarm'):
        _show(f, f in k['show'])
    moon = find('Moon')
    if k['moon']:
        az, el, dist = k['moon']
        v = dirv(az, el)
        mp = (v[0] * dist, v[1] * dist, v[2] * dist)
        moon.set_actor_location(unreal.Vector(mp[0] * KM, mp[1] * KM, mp[2] * KM), False, False)
        moon.set_actor_rotation(unreal.Rotator(pitch=8, yaw=k.get('spin', 0) + az + 180, roll=-12), False)
    else:
        mp = MOON_BREAK
    moon.set_is_temporarily_hidden_in_editor(k['moon'] is None)
    cam = find('CAM_KF')
    cam.set_actor_location(unreal.Vector(0, 0, 0), False, False)
    cam.get_cine_camera_component().set_editor_property('current_focal_length', k.get('focal', 21.0))     # 81 degrees across
    cam.set_actor_rotation(unreal.Rotator(pitch=k['cam'][0], yaw=k['cam'][1], roll=0), False)
    cw, cg = k.get('crack', (0.0, 0.0))
    par = dict(SunDir=B.sun_dir(), SunColor=k['sun'], EarthRel=(B.EARTH_POS[0], 0, 0, B.R_EARTH), MoonRel=(mp[0], mp[1], mp[2], B.R_MOON),
               EarthShine=k.get('shine', (0.55, 0.75, 1.0, 0.05)), Stars=k['stars'], Eclipse=k.get('eclipse', 1.0), CrackWidth=cw, CrackGlow=cg,
               GlobalDust=k.get('dust', 0.0), StoryTime=k['t'], CityLights=0.35, Corona=k.get('corona', 1.0))
    if 'impact' in k:
        (az, el), age, a = k['impact']
        v = dirv(180 + az, el)            # from the Earth's centre towards the viewer, turned to the left and up
        par['ImpactDir'] = _earth_local((v[0], -v[1], v[2])) + (age,)
        par['ImpactA'] = a
    else:
        par['ImpactDir'] = (-1, 0, 0, -1.0); par['ImpactA'] = (0, 0, 0, 0)
    imps = k.get('imps', [])
    for i in range(8):
        if i < len(imps):
            v = dirv(180 + imps[i][0], imps[i][1])
            par['Imp%d' % i] = _earth_local((v[0], -v[1], v[2])) + (imps[i][2],)
        else:
            par['Imp%d' % i] = (1, 0, 0, -1.0)
    B.setp(**par)
    s = find('SunLight').light_component
    s.set_intensity(k['near']); s.set_light_color(unreal.LinearColor(k['sun'][0], k['sun'][1], k['sun'][2]))
    e = find('EarthLight').light_component
    e.set_intensity(k['earthlight']); e.set_light_color(unreal.LinearColor(*k.get('earthcol', (0.45, 0.62, 1.0))))
    P = find('PPV_Main'); st = P.get_editor_property('settings')
    st.set_editor_property('auto_exposure_bias', k['bias']); P.set_editor_property('settings', st)
    find('SkyLight').light_component.recapture_sky()
    print('key frame', n)
