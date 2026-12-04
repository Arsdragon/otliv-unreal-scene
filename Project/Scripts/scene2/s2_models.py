# Scene 2: the detailed models of the models chat (Models/export/<id>/, accepted by the director 2026-12-01) in place of
# the stage A blocks (and the broken Moon). Run inside the editor after s2_build / s2_game have made the level:
#   import s2_models as SM; SM.run()          then G.reload_table(); G.apply(t) and look through CAM_Game
# The actors get the same tags as the blocks had (StationRoot, WingRPivot, WingR, SuitRoot, SuitP1, SuitP3, DebrisRoot, Hero),
# so the story table drives them unchanged. The assets of stage A stay in /Game/Scene2/Models (the director: keep them until
# the detailed ones have passed a run); the new ones go to /Game/Scene2/ModelsD.
import os, json, math
import unreal
import s2_build as B, s2_game as G
from s1u import EAS, find

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
ST = unreal.MaterialSamplerType
MP = unreal.MaterialProperty
XDIR = os.path.join(B.ROOT, 'Models', 'export')
DD = B.D + '/ModelsD'
KEEP = unreal.AttachmentRule.KEEP_WORLD


def manifest(name):
    return json.load(open(os.path.join(XDIR, name, 'manifest.json'), encoding='utf-8'))


def _imp(name, folder=None):
    """a glb of Models/export/<name>/ as actors of the level (folder M_<name>); returns {label: actor} and the top actors"""
    folder = folder or 'M_' + name
    for a in G.in_folder(folder): EAS.destroy_actor(a)
    before = set(a.get_name() for a in EAS.get_all_level_actors())
    G.e_import.import_glb(os.path.join(XDIR, name, name + '.glb'), DD + '/' + name)
    new = [a for a in EAS.get_all_level_actors() if a.get_name() not in before]
    names = set(a.get_name() for a in new)
    for a in new:
        a.set_folder_path(folder)
        if a.root_component: a.root_component.set_mobility(G.MOV)
    top = [a for a in new if a.get_attach_parent_actor() is None or a.get_attach_parent_actor().get_name() not in names]
    return {a.get_actor_label(): a for a in new}, top


def _clear(folders, roots):
    """removes the stage A actors; things attached to their roots from elsewhere (not removed) are returned by root name"""
    gone = set()
    for f in folders:
        for a in G.in_folder(f): gone.add(a.get_name())
    keep = {}
    for r in roots:
        a = find(r)
        if a is None: continue
        for c in a.get_attached_actors():
            if c.get_name() not in gone: keep.setdefault(r, []).append(c)
    for f in folders:
        for a in G.in_folder(f): EAS.destroy_actor(a)
    return keep


def _reattach(keep, root_name, root):
    for c in keep.get(root_name, []):
        G.attach(c, root); print('  kept on', root_name, ':', c.get_actor_label())


# ---------------------------------------------------------------- the station, the relay block, the wreck

def station(keep):
    r = unreal.MathLibrary.make_rotation_from_axes(unreal.Vector(0, -1, 0), unreal.Vector(0.70710678, 0, 0.70710678), unreal.Vector(-0.70710678, 0, 0.70710678))
    mine = unreal.Transform(unreal.Vector(483.05, 91.5, -471.48), r, unreal.Vector(1, 1, 1))      # as for stage A: eye_rail is the same point
    st = G.empty('StationRoot', 'Station')
    _reattach(keep, 'StationRoot', st)
    acts = {}
    for name in ('mayak_station', 'mayak_relay'):       # the relay block is drawn in the station's own axes (mark relay_mount)
        a, top = _imp(name)
        acts.update(a)
        for t in top:
            t.set_actor_transform(unreal.MathLibrary.compose_transforms(t.get_actor_transform(), mine), False, False)
            G.attach(t, st)
    print('station parts:', sorted(acts.keys()))
    wings = [a for l, a in acts.items() if l.startswith('wing')]
    if wings:
        wr = max(wings, key=lambda a: a.get_actor_location().y)             # the wing on the viewer's right is the one torn off
        pv = G.empty('WingRPivot', 'Station')
        pv.set_actor_transform(wr.get_actor_transform(), False, False)                # not under the root: as with stage A
        G.attach(wr, pv); G.tag(wr, 'WingR')
        print('torn wing:', wr.get_actor_label(), wr.get_actor_location())
    if 'rb_housing' in acts: print('relay housing at', acts['rb_housing'].get_actor_location(), '- the panel is about a metre below the eye')


def wreck(seed=3):
    import random
    acts, top = _imp('mayak_wreck')
    dr = G.empty('DebrisRoot', 'Debris')
    rnd = random.Random(seed)
    n = 0
    for l in sorted(acts):
        if not l.startswith('wreck'): continue
        v = G.K.dirv(rnd.uniform(-70, 70), rnd.uniform(-32, 30)); dist = rnd.uniform(350, 3200)
        acts[l].set_actor_location_and_rotation(unreal.Vector(v[0] * dist, v[1] * dist, v[2] * dist),
                                                unreal.Rotator(rnd.uniform(-180, 180), rnd.uniform(-180, 180), rnd.uniform(-180, 180)), False, False)
        G.attach(acts[l], dr); n += 1
    for t in top:
        if not t.get_actor_label().startswith('wreck'): G.attach(t, dr)
    print('wreck pieces:', n)


# ---------------------------------------------------------------- the suit: one glb (pose p1), the pose p3 is set from the manifest

def _bl(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)       # Blender (m, the viewer's axes) -> the import (cm, y mirrored)


QMAPS = {'mirror y': lambda w, x, y, z: unreal.Quat(-x, y, -z, w), 'as is': lambda w, x, y, z: unreal.Quat(x, y, z, w),
         'mirror y b': lambda w, x, y, z: unreal.Quat(x, -y, z, w)}


def _rel(a, root):
    return unreal.MathLibrary.make_relative_transform(a.get_actor_transform(), root.get_actor_transform())


def _qerr(q1, q2):
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, d)))


def suit(keep):
    M = manifest('suit_fp')
    su = G.empty('SuitRoot', 'Suit')
    _reattach(keep, 'SuitRoot', su)
    mine = unreal.Transform(unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, -90), unreal.Vector(1, 1, 1))       # yaw -90: forward to +X
    # SuitP2: the body turns to the Moon round the right glove (SCENE2.md, 2026-12-01): the right arm holds as in p1, the left
    # arm is free - the free right arm of the manifest's p2 mirrored (the suit is symmetric: x -> -x, quat (w, x, -y, -z))
    p1, p2 = M['poses']['p1']['parts'], M['poses']['p2']['parts']
    mir = lambda v: {'loc': [-v['loc'][0], v['loc'][1], v['loc'][2]], 'quat': [v['quat'][0], v['quat'][1], -v['quat'][2], -v['quat'][3]]}
    p2m = {n: v for n, v in p1.items() if not n.endswith('_L')}
    p2m.update({n[:-1] + 'L': mir(p2[n]) for n in ('sf_uparm_R', 'sf_forearm_R', 'sf_hand_free_R')})
    p2m.update({n: p1[n] for n in ('sf_thigh_L', 'sf_shin_L')})
    POSES = dict(M['poses'], p2m={'parts': p2m, 'hidden': ['sf_hand_grip_L', 'sf_hand_free_R']})
    qmap = None
    for pose, tagname in (('p1', 'SuitP1'), ('p2m', 'SuitP2'), ('p3', 'SuitP3')):
        acts, top = _imp('suit_fp', 'M_suit_fp_' + pose)
        root = acts.get('suit_fp') or top[0]
        P = POSES[pose]
        if qmap is None:                       # how the import turned the axes: find it on the export pose p1 itself
            p1 = M['poses']['p1']['parts']
            best = None
            for k, f in QMAPS.items():
                el = max((_rel(acts[n], root).translation - _bl(v['loc'])).length() for n, v in p1.items() if n in acts)
                eq = max(_qerr(_rel(acts[n], root).rotation, f(*v['quat'])) for n, v in p1.items() if n in acts)
                print('  axes %-10s: max %.2f cm, %.2f deg' % (k, el, eq))
                if best is None or eq < best[0]: best = (eq, el, k)
            qmap = QMAPS[best[2]]
            print('  the parts of the export pose come back within %.2f cm and %.2f deg (%s)' % (best[1], best[0], best[2]))
        if pose != 'p1':
            for n, v in P['parts'].items():
                if n not in acts: print('  no part', n); continue
                rel = unreal.Transform(_bl(v['loc']), qmap(*v['quat']).rotator(), acts[n].get_actor_scale3d())
                acts[n].set_actor_transform(unreal.MathLibrary.compose_transforms(rel, root.get_actor_transform()), False, False)
        topn = set(t.get_name() for t in top)
        hid = ['sf_visor'] if pose == 'p1' else list(P.get('hidden', [])) + ['sf_visor']   # p1 keeps both pairs of hands: the table drives it
        for n in hid:     # the glass in front of the eye is left out for now: no fog or scratches yet
            if n in acts: EAS.destroy_actor(acts.pop(n))
        pg = G.empty(tagname, 'Suit', su)
        for t in [a for a in acts.values() if a.get_name() in topn]:
            if True:
                t.set_actor_transform(unreal.MathLibrary.compose_transforms(t.get_actor_transform(), mine), False, False)
                G.attach(t, pg)
        for a in acts.values():
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            if c: c.set_cast_shadow(True)
        if pose == 'p1':                  # the arms and legs of the table (s2_suit.py): T|S_<part>, H|S_<hand>
            for n, a in acts.items():
                if n.startswith('sf_') and n not in ('sf_visor',): G.tag(a, 'S_' + n)
        print('suit pose', pose, sorted(acts.keys()))


# ---------------------------------------------------------------- the fragments of the Moon: textures lit by the parameters

def _tex(name, file, kind):
    """a png of the models chat into DD/<name>/Tex; kind: base (sRGB), normal (OpenGL: green flipped), orm (linear)"""
    dest = DD + '/' + name + '/Tex'
    an = os.path.splitext(file)[0]
    t = unreal.AssetImportTask(); t.filename = os.path.join(XDIR, name, file); t.destination_path = dest
    t.automated = True; t.replace_existing = True; t.save = False
    AT.import_asset_tasks([t])
    tx = EAL.load_asset(dest + '/' + an)
    if kind == 'normal':
        tx.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property('flip_green_channel', True); tx.set_editor_property('srgb', False)
    elif kind == 'orm':
        tx.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS); tx.set_editor_property('srgb', False)
    EAL.save_loaded_asset(tx)
    return tx


LIT = ('float3 n = normalize(Nw); float3 TE = normalize(EarthRel.xyz - MoonRel.xyz);\n'
       'float3 alb = Base.rgb * lerp(1.0, ORM.r, 0.8);\n'
       'return alb * (SunCol.rgb * SunCol.a * saturate(dot(n, normalize(L))) + EarthShine.rgb * EarthShine.a * saturate(dot(n, TE)));')


DETAIL = r'''
// the fine relief of a fresh break (Models/export/rock_detail, the models chat) over the model's own normal map: two samples
// (the second 2.7 times larger and turned by 37 degrees) mixed by a weak noise against a visible repeat; gone beyond 30-50 m
float k = K * (1.0 - smoothstep(3000.0, 5000.0, Depth));
float3 d = normalize(lerp(D1, D2, smoothstep(0.35, 0.65, W)));
return normalize(float3(Nm.xy + d.xy * k, Nm.z));
'''


def _frag_mat(name, swarm, texs, detail=0.0):
    """unlit rock with its own colour, relief and baked shadow, lit by the Sun and the Earth from the parameters (as M_Frag);
    swarm: every instance flies by itself in the vertex shader (as M_FragSwarm)"""
    c = B.mpc()
    m = B.mu.new_mat(name, unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, False, B.D + '/Mat')
    if swarm: m.set_editor_property('used_with_instanced_static_meshes', True)
    g = B.mu.G(m)
    def tp(pn, sampler):
        n = g.node(unreal.MaterialExpressionTextureSampleParameter2D)
        n.set_editor_property('parameter_name', pn); n.set_editor_property('sampler_type', sampler)
        n.set_editor_property('texture', texs[pn])                                  # the defaults; an instance may set others
        return n
    base = tp('Base', ST.SAMPLERTYPE_COLOR)
    nrm = tp('Normal', ST.SAMPLERTYPE_NORMAL)
    orm = tp('ORM', ST.SAMPLERTYPE_MASKS)
    tr = g.node(unreal.MaterialExpressionTransform)
    tr.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    tr.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if detail > 0.0:            # the texture of the hero is some 32 pixels a metre: in the last seconds it fills the screen
        rd = _tex('rock_detail', 'T_RockDetail_Normal.png', 'normal').get_path_name().split('.')[0]
        uv = g.node(unreal.MaterialExpressionTextureCoordinate)
        tile = g.scalar('DetailTile', 42.7)          # 1 of UV is some 64 m on the hero (2048 px at 32 px/m): a repeat every 1.5 m
        q1 = g.custom('return UV * Tile;', [('UV', uv), ('Tile', tile)], out='f2')
        q2 = g.custom('float2 q = UV * Tile / 2.7; return float2(q.x * 0.7986 - q.y * 0.6018, q.x * 0.6018 + q.y * 0.7986) + 0.31;',
                      [('UV', uv), ('Tile', tile)], out='f2')
        w = g.tex(B.D + '/Tex/T_Noise', ST.SAMPLERTYPE_MASKS, g.custom('return UV * 3.0;', [('UV', uv)], out='f2'))
        dn = g.custom(DETAIL, [('Nm', nrm, 'RGB'), ('D1', g.tex(rd, ST.SAMPLERTYPE_NORMAL, q1), 'RGB'), ('D2', g.tex(rd, ST.SAMPLERTYPE_NORMAL, q2), 'RGB'),
                               ('W', w, 'R'), ('Depth', g.node(unreal.MaterialExpressionPixelDepth)), ('K', g.scalar('Detail', detail))])
        g.link(dn, '', tr, '')
    else:
        g.link(nrm, 'RGB', tr, '')
    out = g.custom(LIT, [('Nw', tr), ('Base', base, 'RGB'), ('ORM', orm, 'RGB'), ('L', g.mpc(c, 'SunDir')), ('SunCol', g.mpc(c, 'SunColor')),
                         ('EarthRel', g.mpc(c, 'EarthRel')), ('MoonRel', g.mpc(c, 'MoonRel')), ('EarthShine', g.mpc(c, 'EarthShine'))])
    g.out(out, MP.MP_EMISSIVE_COLOR)
    if swarm:
        vel = g.node(unreal.MaterialExpressionPerInstanceCustomData3Vector, data_index=0)
        life = g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=3, const_default_value=1.0e6)
        delay = g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=4)
        lp = g.node(unreal.MaterialExpressionPreSkinnedPosition)
        tw = g.node(unreal.MaterialExpressionTransform)
        tw.set_editor_property('transform_source_type', unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
        tw.set_editor_property('transform_type', unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.link(lp, '', tw, '')
        wpo = g.custom('float tl = SwarmT - Delay;\nif (tl < 0.0 || tl > Life) return -Off;\nreturn Vel * 100.0 * tl;',
                       [('Vel', vel), ('Life', life), ('Delay', delay), ('Off', tw), ('SwarmT', g.mpc(c, 'SwarmT'))])
        g.out(wpo, MP.MP_WORLD_POSITION_OFFSET)
    g.done()
    return m


def _mi(name, parent, texs):
    full = B.D + '/Mat/' + name
    mi = EAL.load_asset(full) if EAL.does_asset_exist(full) else AT.create_asset(name, B.D + '/Mat', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, t in texs.items(): MEL.set_material_instance_texture_parameter_value(mi, k, t)
    EAL.save_loaded_asset(mi)
    return mi


def _texset(name, stem):
    return {'Base': _tex(name, stem + '_BaseColor.png', 'base'), 'Normal': _tex(name, stem + '_Normal.png', 'normal'),
            'ORM': _tex(name, stem + '_ORM.png', 'orm')}


def hero(fm):
    acts, top = _imp('moon_frag_hero')
    h = acts.get('frag_hero') or acts.get('moon_frag_hero')
    c = h.get_component_by_class(unreal.StaticMeshComponent)
    c.set_material(0, fm)
    if c.get_num_materials() > 1: c.set_material(1, _mi('MI_FragHeroB', fm, _texset('moon_frag_hero', 'T_MoonFragHeroB')))
    c.set_cast_shadow(False)
    G.tag(h, 'Hero')
    print('hero', h.get_actor_label(), 'slots', c.get_num_materials(), h.get_actor_bounds(False))


def swarm_meshes(tris=1600):
    """the three huge fragments as the shapes of the swarm, in place of SM_Lump0..2: cut down to some 1600 triangles
    (2600 instances) and brought to the size of the lumps, so the timeline and the instances stay as they are"""
    acts, top = _imp('moon_frags')
    out = []
    for k in range(3):
        a = acts['moon_frag_huge_%d' % (k + 1)]
        sm = a.get_component_by_class(unreal.StaticMeshComponent).static_mesh
        dm = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        so = unreal.GeometryScriptSimplifyMeshOptions()
        unreal.GeometryScript_MeshSimplification.apply_simplify_to_triangle_count(dm, tris, so)
        want = EAL.load_asset(B.D + '/Mesh/SM_Lump%d' % k).get_bounds().sphere_radius
        have = sm.get_bounds().sphere_radius
        unreal.GeometryScript_MeshTransforms.scale_mesh(dm, unreal.Vector(want / have, want / have, want / have), unreal.Vector(0, 0, 0), True)
        asset = B.D + '/Mesh/SM_FragHuge%d' % k
        if EAL.does_asset_exist(asset):
            dst = EAL.load_asset(asset)
            unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, dst, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD())
        else:
            o = unreal.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = False; o.enable_nanite = False
            dst, res = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, asset, o)
        EAL.save_loaded_asset(dst)
        print(asset, 'scale %.4f' % (want / have))
        out.append(dst)
    for a in G.in_folder('M_moon_frags'): EAS.destroy_actor(a)                       # only their meshes were needed
    return out


def swarm(meshes, fm_swarm):
    mi = fm_swarm
    host = find('SwarmHost')
    comps = [c for c in host.get_components_by_class(unreal.InstancedStaticMeshComponent)]
    for k, c in enumerate(comps[:3]):
        c.set_static_mesh(meshes[k]); c.set_material(0, mi)
    print('swarm: %d groups now %s' % (len(comps), [m.get_name() for m in meshes]))


def moon_break():
    """the broken Moon of the models chat: 3 main bodies and 33 pieces, pivots in the Moon's centre, 50 m in the file -> 1737.4 km.
    Its fractures (T_MoonBreak_CrackMask.png) are our T_CrackMoon (tex_gen.py moon): the whole Moon cracks along the same lines"""
    acts, top = _imp('moon_break')
    root = find('Celestial')
    for t in top: t.set_actor_scale3d(t.get_actor_scale3d() * (G.TL.R_MOON * G.KM / 5000.0))
    n = 0
    for l, a in sorted(acts.items()):
        if l.startswith('moon_main_'): tg = 'Body%d' % (int(l[-2:]) - 1)
        elif l.startswith('moon_chunk_'): tg = 'Chunk%02d' % int(l[-2:])
        else: continue
        G.attach(a, root)
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        for k, sn in enumerate(c.get_material_slot_names()):          # by the name of the slot: the old surface or the fresh fracture
            c.set_material(k, EAL.load_asset(B.D + '/Mat/' + ('M_MoonInner' if 'frac' in str(sn) else 'M_MoonOuter')))
        c.set_cast_shadow(False)
        G.tag(a, tg); n += 1
    print('moon pieces:', n, '(3 bodies + 33 expected)')


def boulders():
    """the five mid and small boulders of moon_frags in the swarm of the break-up (near layer; the table moves them):
    their meshes brought to 1 m (K = the size in metres), the rock textures, tags Boulder0..4 in the order of BOULDERS"""
    for a in G.in_folder('Boulders'): EAS.destroy_actor(a)
    acts, top = _imp('moon_frags')
    fm = EAL.load_asset(B.D + '/Mat/M_FragD')
    mi = _mi('MI_FragRock', fm, _texset('moon_frags', 'T_MoonFragRock'))
    names = ['moon_frag_mid_1', 'moon_frag_mid_2', 'moon_frag_mid_3', 'moon_frag_small_1', 'moon_frag_small_2']
    for i, n in enumerate(names):
        sm = acts[n].get_component_by_class(unreal.StaticMeshComponent).static_mesh
        dm = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        bx = sm.get_bounding_box(); ext = max(bx.max.x - bx.min.x, bx.max.y - bx.min.y, bx.max.z - bx.min.z)
        k = 100.0 / ext
        unreal.GeometryScript_MeshTransforms.scale_mesh(dm, unreal.Vector(k, k, k), unreal.Vector(0, 0, 0), True)
        asset = B.D + '/Mesh/SM_Boulder%d' % i
        if EAL.does_asset_exist(asset):
            dst = EAL.load_asset(asset)
            unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, dst, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD())
        else:
            o = unreal.GeometryScriptCreateNewStaticMeshAssetOptions(); o.enable_collision = False; o.enable_nanite = False
            dst, res = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, asset, o)
        EAL.save_loaded_asset(dst)
        a = G.empty('Boulder%d' % i, 'Boulders')
        c = a.static_mesh_component
        c.set_static_mesh(dst); c.set_material(0, mi); c.set_cast_shadow(False)
        print('boulder', i, n, 'scale %.4f' % k)
    for a in G.in_folder('M_moon_frags'): EAS.destroy_actor(a)


def fix2():
    """the director's notes on draft4: the suit driven part by part, the boulders, the Earth and the Moon materials"""
    import traceback
    keep = _clear(['M_suit_fp_p1', 'M_suit_fp_p2m', 'M_suit_fp_p3', 'Suit'], ['SuitRoot'])
    failed = []
    for name, f in (('suit', lambda: suit(keep)), ('boulders', boulders), ('earth', B.mat_earth), ('moon', B.mat_moon)):
        try: f()
        except Exception:
            failed.append(name); unreal.log_error('s2_models: %s failed: %s' % (name, traceback.format_exc()))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    B.s1u.save()
    print('fix2;', ('FAILED: ' + ', '.join(failed)) if failed else 'all steps done')


def _lit(name, color, rough, two_sided=False, glow=None):
    m = B.mu.new_mat(name, unreal.MaterialShadingModel.MSM_DEFAULT_LIT, unreal.BlendMode.BLEND_OPAQUE, two_sided, B.D + '/Mat')
    g = B.mu.G(m)
    g.out(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*color, 1.0)), MP.MP_BASE_COLOR)
    if glow: g.out(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*glow, 1.0)), MP.MP_EMISSIVE_COLOR)
    g.out(g.const(rough), MP.MP_ROUGHNESS); g.done()
    return m


def _p1(label):
    return next((a for a in G.in_folder('M_suit_fp_p1') if a.get_actor_label() == label), None)


def helmet():
    """the inside of the helmet: dark, matte, smooth (the director: the light quilted wall looked like a sofa)"""
    m = _lit('M_HelmetInner', (0.018, 0.018, 0.020), 0.85)
    ind = B.mu.new_mat('M_Indicator', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_OPAQUE, False, B.D + '/Mat')
    g = B.mu.G(ind)            # the small lamps at the lower edge of the visor: calm, one colour, not neon
    g.out(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.20, 0.75, 0.38, 1.0)), MP.MP_EMISSIVE_COLOR); g.done()
    n = 0
    for a in EAS.get_all_level_actors():
        if a.get_actor_label() == 'sf_helmet':
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            names = [str(x) for x in c.get_material_slot_names()]
            for k in range(c.get_num_materials()): c.set_material(k, ind if k < len(names) and 'indicator' in names[k] else m)
            n += 1
    print('helmet inner:', n)


def sparks():
    """small flashes where debris strikes the truss (the table: T/K/H Spark0..5 under the station)"""
    m = B.mu.new_mat('M_Spark', unreal.MaterialShadingModel.MSM_UNLIT, unreal.BlendMode.BLEND_ADDITIVE, False, B.D + '/Mat')
    g = B.mu.G(m)
    out = g.custom('float f = saturate(abs(dot(normalize(N), normalize(V)))); return float3(1.0, 0.72, 0.42) * 40.0 * pow(f, 3.0);',
                   [('N', g.node(unreal.MaterialExpressionVertexNormalWS)), ('V', g.node(unreal.MaterialExpressionCameraVectorWS))])
    g.out(out, MP.MP_EMISSIVE_COLOR); g.done()
    for a in G.in_folder('Sparks'): EAS.destroy_actor(a)
    st = find('StationRoot')
    for i in range(6):
        a = G.empty('Spark%d' % i, 'Sparks', st)
        c = a.static_mesh_component
        c.set_static_mesh(EAL.load_asset(B.D + '/Mesh/SM_Ball')); c.set_material(0, m); c.set_cast_shadow(False)
    print('sparks: 6')


def tether():
    """the tether: eight pieces of SM_Tube that the game lays every frame along a sagging line from TetherGrip (on the suit:
    the reel, or the left fist while the body is turned; the table moves it) to TetherHook (the hook of the carabiner, which
    stays clipped on the ring of the relay block). The Cable Component was too dear for this laptop (draft7: 5-7 fps)"""
    m = _lit('M_Tether', (0.80, 0.78, 0.72), 0.7, True, (0.05, 0.05, 0.045))   # light, a faint glow: against the Sun it must still read on the black sky
    for a in G.in_folder('Tether'): EAS.destroy_actor(a)
    root, cara, hook = _p1('suit_fp'), _p1('sf_carabiner'), _p1('tether_hook')
    st = find('StationRoot')
    piv = G.empty('CaraPivot', 'Tether', st)               # the carabiner rides on it: the table clips it on the rail while turned
    piv.root_component.set_relative_location(unreal.Vector(56.0, 46.5, -31.0), False, False)
    if cara: cara.attach_to_actor(piv, '', KEEP, KEEP, KEEP, False)
    if hook: G.tag(hook, 'TetherHook')
    grip = G.empty('TetherGrip', 'Tether', root)
    grip.root_component.set_relative_location(unreal.Vector(-17.8, 29.8, -41.4), False, False)     # REEL_OUT of s2_suit
    for i in range(8):
        a = G.empty('TetherSeg%d' % i, 'Tether')
        c = a.static_mesh_component
        c.set_static_mesh(EAL.load_asset(B.D + '/Mesh/SM_Tube')); c.set_material(0, m); c.set_cast_shadow(False)
    reel = G.empty('TetherReel', 'Tether', root)           # the reel on the chest block (marker tether_out)
    reel.root_component.set_relative_location(unreal.Vector(-17.8, 21.8, -45.4), False, False)
    for i in range(4):                                     # the piece reel - left fist, seen while the hand holds the tether
        a = G.empty('TetherSegA%d' % i, 'Tether')
        c = a.static_mesh_component
        c.set_static_mesh(EAL.load_asset(B.D + '/Mesh/SM_Tube')); c.set_material(0, m); c.set_cast_shadow(False)
    print('tether: hook', hook.get_actor_label() if hook else None, 'carabiner', cara.get_actor_label() if cara else None, 'tube',
          EAL.load_asset(B.D + '/Mesh/SM_Tube').get_bounding_box())


def fix3():
    """the director's notes on draft5 and package 2 (tether, helmet, tides, trails, sparks)"""
    import traceback
    failed = []
    for name, f in (('tether', tether),):
        try: f()
        except Exception:
            failed.append(name); unreal.log_error('s2_models: %s failed: %s' % (name, traceback.format_exc()))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    B.s1u.save()
    print('fix3;', ('FAILED: ' + ', '.join(failed)) if failed else 'all steps done')


def run(near=True, frags=True, moon=True):
    import traceback
    keep = _clear((['M_mayak_station', 'M_suit_p1', 'M_suit_p3', 'M_suit_fp_p1', 'M_suit_fp_p2m', 'M_suit_fp_p3', 'M_mayak_wreck', 'Station', 'Suit', 'Debris'] if near else [])
                  + (['M_moon_frag_hero'] if frags else []), ['StationRoot', 'SuitRoot', 'DebrisRoot'] if near else [])
    steps = []
    if near: steps += [('station', lambda: station(keep)), ('suit', lambda: suit(keep)), ('wreck', wreck)]
    if moon: steps += [('moon', lambda: (B.textures(only=['T_CrackMoon']), B.mat_moon(), moon_break()))]
    if frags:
        def hero_step():
            hero(_frag_mat('M_FragD', False, _texset('moon_frag_hero', 'T_MoonFragHeroA'), detail=1.0))
        def swarm_step():
            swarm(swarm_meshes(), _frag_mat('M_FragSwarmD', True, _texset('moon_frags', 'T_MoonFragHuge')))
        steps += [('hero', hero_step), ('swarm', swarm_step)]
    failed = []
    for name, f in steps:          # one failing step does not lose the others
        try: f()
        except Exception:
            failed.append(name); unreal.log_error('s2_models: %s failed: %s' % (name, traceback.format_exc()))
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    B.s1u.save()
    G.reload_table()
    print('detailed models in;', ('FAILED: ' + ', '.join(failed)) if failed else 'all steps done')
    return failed
