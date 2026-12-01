# s2_pose_check.py — проверка поз скафандра suit_fp на пересечения деталей (в открытом окне Blender, файл suit_fp_final.blend).
#   POSES = ['p2', 'p1b']; exec(open('C:/UnrealScenes/Models/tools/s2_pose_check.py', encoding='utf-8').read())
# Позу ставит по manifest.poses (как сцена), затем для пар деталей ищет пересекающиеся треугольники (BVHTree.overlap)
# и наименьший зазор между вершинами. Печатает по строке на пару.
import bpy, json, os
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

_MAN = json.load(open('C:/UnrealScenes/Models/export/suit_fp/manifest.json', encoding='utf-8'))
_PAIRS = [('sf_thigh_L', 'sf_chest'), ('sf_thigh_R', 'sf_chest'), ('sf_shin_L', 'sf_chest'), ('sf_shin_R', 'sf_chest'),
          ('sf_thigh_L', 'sf_torso'), ('sf_thigh_R', 'sf_torso'), ('sf_thigh_L', 'sf_thigh_R'), ('sf_shin_L', 'sf_shin_R'),
          ('sf_forearm_L', 'sf_chest'), ('sf_forearm_R', 'sf_chest'), ('sf_hand_free_R', 'sf_chest'), ('sf_hand_grip_L', 'sf_chest')]


def _pose(p):
    d = _MAN['poses'][p]
    for nm, t in d['parts'].items():
        o = bpy.data.objects.get(nm)
        if o:
            o.matrix_world = Matrix.Translation(Vector(t['loc'])) @ Quaternion(t['quat']).to_matrix().to_4x4()
    bpy.context.view_layer.update()
    return set(d['hidden'])


def _bvh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = o.evaluated_get(dg).to_mesh()
    mw = o.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    o.evaluated_get(dg).to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys), verts


def check(p):
    hidden = _pose(p)
    out = []
    cache = {}
    for a, b in _PAIRS:
        if a in hidden or b in hidden or a not in bpy.data.objects or b not in bpy.data.objects:
            continue
        for n in (a, b):
            if n not in cache:
                cache[n] = _bvh(bpy.data.objects[n])
        (ta, va), (tb, vb) = cache[a], cache[b]
        hits = ta.overlap(tb)
        gap = min((tb.find_nearest(v)[3] for v in va[::7]), default=9.0)
        out.append('%s: %s / %s — пересечений %d, зазор %.1f мм' % (p, a, b, len(hits), gap * 1000))
    return out


for _p in globals().get('POSES', ['p2', 'p1b']):
    print('\n'.join(check(_p)))
_pose('p1')                                                # вернуть позу экспорта
