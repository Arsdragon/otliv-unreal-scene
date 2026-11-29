# s2_moon.py — осколки Луны и расколотая Луна (сцена 2), блок-модели этапа A.
# Выполняется из s2_stage_a.py после kit.py и s2_shape.py.
import random
from mathutils import noise


def frag(name, size, seed, n_planes=14, surf=True, sub=5, rough=0.05, aspect=(1.0, 0.85, 0.6), top=0.42):
    """Осколок: выпуклый многогранник из случайных плоскостей излома, вершины икосферы «натянуты» на него по лучам.
    surf=True — плоскость 0 (сверху) есть старая поверхность Луны с кратерами. size — наибольший габарит."""
    rnd = random.Random(seed)
    planes = [(Vector((0, 0, 1)), top)] if surf else []
    while len(planes) < n_planes:
        n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        if surf and n.z > 0.25:
            continue
        planes.append((n, rnd.uniform(0.55, 0.95)))
    craters = [(rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), rnd.uniform(0.06, 0.30)) for _ in range(9)] if surf else []
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    bm.verts.index_update()
    off = Vector((seed * 1.37, seed * 0.61, seed * 2.11))
    tag = {}
    for v in bm.verts:
        u = v.co.normalized()
        r, km = 1.5, -1
        for k, (n, d) in enumerate(planes):
            c = n.dot(u)
            if c > 1e-6 and d / c < r:
                r, km = d / c, k
        p = u * r
        nz = noise.fractal(p * 2.3 + off, 1.0, 2.1, 5)
        if surf and km == 0:
            dz = 0.012 * nz
            for cx, cy, cr in craters:
                q = math.hypot(p.x - cx, p.y - cy) / cr
                if q < 1.6:
                    dz += cr * (-0.28 * max(0.0, 1 - q * q) + 0.07 * math.exp(-((q - 1.0) / 0.22) ** 2))
            p.z += dz
        else:
            p += u * (rough * nz)
            if km >= 0:
                p += planes[km][0] * (0.03 * noise.noise(p * 6.0 + off))
        v.co = Vector((p.x * aspect[0], p.y * aspect[1], p.z * aspect[2]))
        tag[v.index] = km
    ext = max(max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3))
    bmesh.ops.scale(bm, vec=Vector((size / ext,) * 3), verts=bm.verts)
    for f in bm.faces:
        f.material_index = 0 if (surf and sum(1 for v in f.verts if tag[v.index] == 0) >= 2) else 1
    return bm_obj(bm, name, ['moon_surf', 'moon_frac'], 30.0)


