# Scene 2 "Priliv": prepares the level for the game (run inside the Unreal Editor, after s2_build and s2_keys):
#   import s2_game as G; G.setup(); G.apply(205.0)  -> shoot the camera CAM_Game;  G.game_mode()  (needs the compiled module)
# The game does not use labels: every actor the timeline moves gets a tag (see the channels in s2_timeline.py).
# apply(t) puts the level into the state of the table at the story time t - the same rows the game reads.
import math, os, random, struct
import unreal
import s2_build as B, s2_keys as K, s2_timeline as TL
from s1u import EAS, find, spawn
import s1u

EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
KM = B.KM
KEEP = unreal.AttachmentRule.KEEP_WORLD


def tag(a, name):
    a.tags = [unreal.Name(name)]
    return a


def attach(a, parent):
    a.attach_to_actor(parent, '', KEEP, KEEP, KEEP, False)


def empty(label, folder, parent=None, loc=(0, 0, 0)):
    a = spawn(unreal.StaticMeshActor, label, loc, (0, 0, 0), folder)
    a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    a.set_actor_scale3d(unreal.Vector(1, 1, 1))
    if parent: attach(a, parent)
    return tag(a, label)


def in_folder(name):
    return [a for a in EAS.get_all_level_actors() if str(a.get_folder_path()) == name]


def materials():
    c = B.mpc()
    # fragments of the swarm: every instance flies by itself in the vertex shader. Custom data of the instance:
    # 0..2 velocity km/s, 3 life s (it reaches the Earth), 4 delay s (the edge of the Moon crumbles before the break-up)
    m = B.mu.new_mat('M_FragSwarm', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, False, B.D + '/Mat')
    m.set_editor_property('used_with_instanced_static_meshes', True)
    g = B.mu.G(m)
    out = g.custom('float3 n = normalize(N); float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);\n'
                   'return 0.15 * (SunCol.rgb * SunCol.a * saturate(dot(n, normalize(L))) + EarthShine.rgb * EarthShine.a * saturate(dot(n, TE)));',
                   [('N', g.node(unreal.MaterialExpressionVertexNormalWS)), ('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor')),
                    ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')), ('EarthShine', g.mpc(c, 'EarthShine'))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    vel = g.node(unreal.MaterialExpressionPerInstanceCustomData3Vector, data_index=0)
    life = g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=3, const_default_value=1.0e6)
    delay = g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=4)
    lp = g.node(unreal.MaterialExpressionPreSkinnedPosition)
    tr = g.node(unreal.MaterialExpressionTransform)
    tr.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    tr.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.link(lp, '', tr, '')
    wpo = g.custom('float tl = SwarmT - Delay;\nif (tl < 0.0 || tl > Life) return -Off;      // not yet flying or already fallen: folded into a point\nreturn Vel * 100.0 * tl;',
                   [('Vel', vel), ('Life', life), ('Delay', delay), ('Off', tr), ('SwarmT', g.mpc(c, 'SwarmT'))])
    g.out(wpo, MP.MP_WORLD_POSITION_OFFSET)
    g.done()
    m = B.mu.new_mat('M_PhHelmet', unreal.MaterialShadingModel.MSM_DEFAULT_LIT, unreal.BlendMode.BLEND_OPAQUE, True, B.D + '/Mat')
    g = B.mu.G(m)
    g.out(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.035, 0.035, 0.04, 1)), MP.MP_BASE_COLOR)
    g.out(g.const(0.55), MP.MP_ROUGHNESS); g.done()
    B._mesh(B.D + '/Mesh/SM_Tube', *B._lathe_buffers(48, 2, lambda v: 1.0), own_normals=False, flip=True)
    print('M_FragSwarm, M_PhHelmet, SM_Tube')


def _swarm(seed=7, n=2600):
    rnd = random.Random(seed)
    root = find('Celestial')
    for a in in_folder('Swarm'): EAS.destroy_actor(a)
    for i in range(3):
        tag(B._sm('Body%d' % i, 'SM_Body%d' % i, 'M_Moon', (0, 0, 0), TL.BODIES[i][0], 'Swarm', root, rot=(20 * i, 70 * i, 0)), 'Body%d' % i)
    host = empty('SwarmHost', 'Swarm', root)
    u, s1, s2 = TL.PU, TL._S1, TL._S2
    idx = 0
    for k in range(3):
        comp = K._component(host, unreal.InstancedStaticMeshComponent)
        comp.set_mobility(unreal.ComponentMobility.MOVABLE)
        comp.set_static_mesh(EAL.load_asset(B.D + '/Mesh/SM_Lump%d' % k))
        comp.set_material(0, EAL.load_asset(B.D + '/Mat/M_FragSwarm'))
        comp.set_cast_shadow(False)
        comp.set_editor_property('num_custom_data_floats', 5)
        comp.set_editor_property('bounds_scale', 60.0)             # the instances fly far from where they were placed
        T, CD = [], []
        for j in range(n // 3):
            d = TL.norm((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
            p0 = TL.mul(d, TL.R_MOON * (0.35 + 0.6 * rnd.random() ** 0.5))
            kind = rnd.random()
            v = TL.mul(d, rnd.uniform(6.0, 30.0))                                   # apart from the centre, km/s
            delay = 0.0
            if kind < 0.42:   v = TL.add(v, TL.mul(u, rnd.uniform(12.0, 75.0)))     # the tail ahead, to the Earth
            elif kind < 0.50: v = TL.add(v, TL.mul(u, -rnd.uniform(5.0, 25.0)))     # some lag behind
            if rnd.random() < 0.10:                                                 # crumbs from the edge before the break-up
                p0 = TL.mul(d, TL.R_MOON * 1.0); v = TL.add(TL.mul(d, rnd.uniform(4.0, 12.0)), TL.mul(u, rnd.uniform(4.0, 16.0)))
                delay = -rnd.uniform(4.0, 44.0)
            life = 1.0e6
            for q in range(1, 260):                                                 # when it reaches the Earth
                tl = q * 1.0
                p = TL.add(TL.add(TL.moon_pos(TL.T_BREAK + delay + tl), p0), TL.mul(v, tl))
                if TL.length(TL.sub(p, TL.E)) < TL.R_EARTH: life = tl; break
            r = min(210.0, 7.0 / (rnd.random() ** 0.9 + 0.03))
            T.append(unreal.Transform(unreal.Vector(p0[0] * KM, p0[1] * KM, p0[2] * KM),
                                      unreal.Rotator(rnd.uniform(-180, 180), rnd.uniform(-180, 180), rnd.uniform(-180, 180)),
                                      unreal.Vector(r, r * rnd.uniform(0.6, 1.0), r * rnd.uniform(0.5, 0.9))))
            CD.append((v[0], v[1], v[2], life, delay))
        comp.add_instances(T, False, False)
        for i, cd in enumerate(CD):
            for q in range(5): comp.set_custom_data_value(i, q, cd[q], False)
        idx += len(T)
    # dust: soft puffs around the bodies and along the way to the Earth, in their final places; the timeline grows the host
    dh = empty('DustHost', 'Swarm', root)
    def at(along, a, b):
        return tuple(u[i] * along + s1[i] * a + s2[i] * b for i in range(3))
    for i in range(56):
        if i < 40: along, sp, r = rnd.gauss(-300, 1500.0), 1400.0, rnd.uniform(700.0, 1700.0)
        else: along, sp, r = rnd.uniform(800.0, 3200.0), 600.0, rnd.uniform(450.0, 1000.0)
        d = B._sm('Dust%02d' % i, 'SM_Ball', 'M_DustCloud', at(along, rnd.gauss(0, sp), rnd.gauss(0, sp * 0.75)),
                  (r * rnd.uniform(1.0, 1.9), r * rnd.uniform(0.7, 1.0), r * rnd.uniform(0.6, 0.9)), 'Swarm', dh,
                  rot=(rnd.uniform(-90, 90), rnd.uniform(-180, 180), rnd.uniform(-90, 90)))
    print('swarm', idx)


def setup():
    materials()
    root = tag(find('Celestial'), 'Celestial')
    moon = tag(find('Moon'), 'Moon')
    rim = find('MoonRim'); rim.set_actor_location(moon.get_actor_location(), False, False); attach(rim, moon)
    for n in ('SunLight', 'EarthLight', 'SkyLight'): tag(find(n), n)
    _swarm()
    # the column of ejecta: stands on the surface at the main impact
    for a in in_folder('Impact'): EAS.destroy_actor(a)
    d = TL.HIT
    p = TL.add(TL.E, TL.mul(d, TL.R_EARTH * 0.995))
    pl = tag(B._sm('Plume', 'SM_Plume', 'M_Plume', p, 1.0, 'Impact', root), 'Plume')
    pl.set_actor_rotation(unreal.MathLibrary.make_rot_from_z(unreal.Vector(*d)), False)
    # the station: one root that the tide sways and the debris break; the right wing and the tether are on their own
    K.placeholders(); K.debris()
    for a in in_folder('Station') + in_folder('Hands') + in_folder('Debris'):
        a.set_is_temporarily_hidden_in_editor(False); a.set_actor_hidden_in_game(False)
    st = empty('StationRoot', 'Station')
    hr = empty('HandsRoot', 'Hands', st)
    for a in in_folder('Station'):
        lb = a.get_actor_label()
        if lb in ('StationRoot',): continue
        if lb == 'ph_wing_R': tag(a, 'WingR'); continue
        if lb == 'ph_tether': tag(a, 'Tether')
        attach(a, st)
    for a in in_folder('Hands'):
        if a.get_actor_label() != 'HandsRoot': attach(a, hr)
    dr = empty('DebrisRoot', 'Debris')
    for a in in_folder('Debris'):
        if a.get_actor_label() != 'DebrisRoot': attach(a, dr)
    for i, sz in enumerate(((14, 9, 6), (22, 12, 12), (10, 10, 16))):       # loose things that float away to the Moon
        tag(K._ph('Loose%d' % i, 'Cube', 'M_PhWhite' if i != 1 else 'M_PhGrey', (95, -30 + 40 * i, -52), sz, folder='Loose'), 'Loose%d' % i)
    hero = tag(B._sm('Hero', 'SM_Lump0', 'M_Frag', (0, 0, 0), 20.0, 'Hero'), 'Hero')       # 40 m across, real size, near layer
    hero.set_actor_location(unreal.Vector(0, 0, 9.0e6), False, False)
    # the suit: the rim of the helmet (a tube around the line of sight, wider than tall) and the chest pack
    su = empty('SuitRoot', 'Suit')
    h = B._sm('ph_helmet', 'SM_Tube', 'M_PhHelmet', (0, 0, 0), 1.0, 'Suit', su, rot=(-90, 0, 0))
    h.set_actor_location(unreal.Vector(5.0, 0, 0), False, False)
    h.set_actor_scale3d(unreal.Vector(0.19, 0.2375, 0.10))
    h.static_mesh_component.set_cast_shadow(False)
    cp = K._ph('ph_chest', 'Cube', 'M_PhWhite', (24, 0, -40), (16, 30, 22), folder='Suit'); attach(cp, su)
    cam = spawn(unreal.CameraActor, 'CAM_Game', folder='Cameras')
    tag(cam, 'CAM')
    cc = cam.camera_component
    cc.set_editor_property('field_of_view', 81.2); cc.set_editor_property('constrain_aspect_ratio', False)
    s1u.save()
    print('setup done')


def game_mode():
    """the level plays with its own game mode (scene 1 keeps the project's default); needs the compiled module"""
    ws = s1u.world().get_world_settings()
    ws.set_editor_property('default_game_mode', unreal.load_class(None, '/Script/Scenes.PrilivGameMode'))
    s1u.save()
    print('game mode', ws.get_editor_property('default_game_mode'))


# ---------------------------------------------------------------- preview of the table in the editor
_T = {}


def _table():
    if _T: return _T
    d = os.path.join(B.ROOT, 'Project', 'Content', 'Scene2', 'Data')
    lines = open(os.path.join(d, 'priliv.txt')).read().split('\n')
    rows, cols, dt, t0 = lines[0].split()
    _T.update(rows=int(rows), cols=int(cols), dt=float(dt), t0=float(t0), ch=[], data=open(os.path.join(d, 'priliv.bin'), 'rb').read())
    col = 0
    for ln in lines[1:]:
        p = ln.split()
        if len(p) < 2 or p[0][0] == 'C': continue
        _T['ch'].append((p[0][0], p[0][2:], col, int(p[1]))); col += int(p[1])
    _T['tags'] = {str(t): a for a in EAS.get_all_level_actors() for t in a.tags}
    return _T


def reload_table():
    _T.clear()


def _vis(a, on):
    a.set_is_temporarily_hidden_in_editor(not on)
    for c in a.get_attached_actors(): _vis(c, on)


def apply(t, look=(0.0, 0.0)):
    """the state of the table at the story time t (the nearest row); look = (yaw, pitch) of the head, as the mouse would turn it"""
    T = _table()
    i = max(0, min(T['rows'] - 1, int(round((t - T['t0']) / T['dt']))))
    row = struct.unpack_from('<%df' % T['cols'], T['data'], i * T['cols'] * 4)
    par = {}
    for kind, name, col, n in T['ch']:
        v = row[col:col + n]
        a = T['tags'].get(name)
        if kind == 'T' and a:
            a.root_component.set_relative_location_and_rotation(unreal.Vector(v[0], v[1], v[2]), unreal.Quat(v[3], v[4], v[5], v[6]).rotator(), False, False)
        elif kind == 'K' and a: a.root_component.set_relative_scale3d(unreal.Vector(v[0], v[0], v[0]))
        elif kind == 'H' and a: _vis(a, v[0] > 0.5)
        elif kind == 'P': par[name] = float(v[0])
        elif kind == 'V': par[name] = tuple(v)
        elif kind == 'L' and a:
            a.light_component.set_intensity(v[0]); a.light_component.set_light_color(unreal.LinearColor(v[1], v[2], v[3]))
        elif kind == 'X' and name == 'bias':
            P = find('PPV_Main'); st = P.get_editor_property('settings'); st.set_editor_property('auto_exposure_bias', v[0]); P.set_editor_property('settings', st)
    B.setp(**par)
    cam = T['tags']['CAM']
    loc, rot = cam.get_actor_location(), cam.get_actor_rotation()
    T['tags']['Celestial'].set_actor_location(loc, False, False)
    body = max(look[0] - 40.0, min(look[0] + 40.0, 0.0))
    T['tags']['SuitRoot'].set_actor_location_and_rotation(loc, unreal.MathLibrary.compose_rotators(unreal.Rotator(0, 0, body), rot), False, False)
    if look != (0.0, 0.0):
        cam.set_actor_rotation(unreal.MathLibrary.compose_rotators(unreal.Rotator(0, look[1], look[0]), rot), False)
    find('SkyLight').light_component.recapture_sky()
    find('Moon').set_is_temporarily_hidden_in_editor(t >= TL.T_BREAK)
    print('t = %.1f' % (T['t0'] + i * T['dt']))
