# S9 (v1.3, walking), the editor side. Run inside the editor after a re-import of the ship or the wreck:
#   import s9_walk; s9_walk.tunnel_cap(); s9_walk.collision()
# 1. tunnel_cap(): the part ext_tunnel (the ramp niche of the hull) had a blind inner end - 28 triangles in the plane
#    y = -200 cm (mesh space) right behind the airlock hatch. With the hatch open one looked at a closed wall and the
#    camera went "through a closed door" (user, 2026-11-28). The end is cut out of the static mesh.
# 2. collision(): the player collides with the hull, the landing gear and the wreck by their triangles
#    ("complex as simple"). Everything else is switched off at run time (OtlivWalk.cpp, SetupCollision); the airlock, the
#    ramp and the seabed are boxes made there.
# The walking itself (story clock, pawn, bot, log) is C++: Project\Source\Scenes\OtlivWalk.*; the path table comes from
# s9_route.py. Tests in the editor game:  story = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.OtlivStory)[0];
# story.debug_setup('follow', 108.0); story.debug_state().  In the build: Project\Scripts\check_walk.ps1.
import unreal

EAL = unreal.EditorAssetLibrary
TUNNEL = '/Game/Scene1/Chaika/Ext/chaika_ext/StaticMeshes/ext_tunnel.ext_tunnel'
SOLID = ('ext_hull', 'ext_gear', 'wr_')
NOT_SOLID = ('wr_panel', 'wr_storage')


def tunnel_cap():
    sm = unreal.load_asset(TUNNEL)
    d = sm.get_static_mesh_description(0)
    n = 0
    for i in range(d.get_polygon_count() * 3 + 64):
        pid = unreal.PolygonID(i)
        if not d.is_polygon_valid(pid): continue
        ps = [d.get_vertex_position(v) for v in d.get_polygon_vertices(pid)]
        if min(p.y for p in ps) > -200.5:
            d.delete_polygon(pid); n += 1
    if n:
        sm.build_from_static_mesh_descriptions([d], False, False)
        EAL.save_loaded_asset(sm, False)
    return n, sm.get_num_triangles(0)


def collision():
    import s1u
    done = []; seen = set()
    for a in s1u.EAS.get_all_level_actors():
        if not isinstance(a, unreal.StaticMeshActor): continue
        m = a.static_mesh_component.static_mesh
        if not m or m.get_name() in seen: continue
        n = m.get_name()
        if n.startswith(SOLID) and not n.startswith(NOT_SOLID):
            seen.add(n)
            bs = m.get_editor_property('body_setup')
            if bs.get_editor_property('collision_trace_flag') != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                bs.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                m.modify(); EAL.save_loaded_asset(m, False)
            done.append(n)
    return done
