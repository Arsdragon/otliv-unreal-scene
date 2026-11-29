# s2_moon_break.py — расколотая Луна (moon_break): семена разломов и геометрия. Выполняется после kit.py и s2_moon.py.
# Геометрия и маска трещин строятся из одного списка семян (shots/_tmp/S2A_moon.json на этапе A).


def moon_seeds(seed=11, n_chunks=20):
    """Семена обычной диаграммы Вороного (R = 1) и метки тел: 0–2 — три главных тела, 3… — куски.
    Главные тела — клинья вокруг оси тройного стыка; их границы держат пары семян по обе стороны каждого разлома,
    куски — семена у поверхности на самих разломах."""
    rnd = random.Random(seed)
    lon, lat = math.radians(12), math.radians(8)          # тройной стык разломов — на видимой стороне (+X — центр диска)
    a = Vector((math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)))
    e1 = a.cross(Vector((0, 0, 1))).normalized()
    e2 = a.cross(e1)
    o = e1 * 0.10 + e2 * 0.06
    B = (20.0, 185.0, 300.0)                              # разломы: углы полуплоскостей вокруг оси стыка
    hs = [math.cos(math.radians(b)) * e1 + math.sin(math.radians(b)) * e2 for b in B]
    jit = lambda k: Vector((rnd.uniform(-k, k), rnd.uniform(-k, k), rnd.uniform(-k, k)))

    def label(p):
        q = p - o
        ang = math.degrees(math.atan2(q.dot(e2), q.dot(e1))) % 360
        return 0 if B[0] <= ang < B[1] else (1 if B[1] <= ang < B[2] else 2)
    seeds, labels = [], []
    for h in hs:
        n = a.cross(h)
        pts = []
        for _ in range(900):
            q = o + a * rnd.uniform(-1, 1) + h * rnd.uniform(0.10, 1.0)
            if q.length < 0.96 and all((q - p).length > 0.30 for p in pts):
                pts.append(q)
        for q in pts:
            q = q + n * rnd.uniform(-0.04, 0.04)
            for sg in (-1, 1):
                sp = q + n * (sg * 0.17) + jit(0.03)
                if sp.length < 0.99:
                    seeds.append(sp)
                    labels.append(label(sp))
    cand = []
    for _ in range(8000):
        u = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        q = u - o
        if min([abs(q.dot(a.cross(h))) for h in hs if q.dot(h) > 0] or [9.0]) < 0.05:
            cand.append((-0.45 * u.dot(a) + rnd.uniform(0, 1.0), u))
    cand.sort(key=lambda t: t[0])
    chunks = []
    for _, u in cand:
        if all((u - c).length > 0.30 for c in chunks):
            chunks.append(u)
        if len(chunks) >= n_chunks:
            break
    for i, u in enumerate(chunks):
        seeds.append(u * 0.92)
        labels.append(3 + i)
    return seeds, labels, a


def moon_break(R, center, seeds, labels, sub=5, prefix='moon'):
    """Луна, расколотая по диаграмме Вороного: ячейки одного тела сливаются, грани между ними убираются.
    Внутренние грани — материал 1; внешняя поверхность — развёртка под равнопромежуточную карту
    (u = долгота, v = широта; +X — долгота 0)."""
    base = bmesh.new()
    bmesh.ops.create_icosphere(base, subdivisions=sub, radius=R)
    S_ = [s * R for s in seeds]
    bodies = {}
    for i, si in enumerate(S_):
        bm = base.copy()
        nb = bm.faces.layers.int.new('nb')
        for f in bm.faces:
            f[nb] = -1
        for j in sorted((j for j in range(len(S_)) if j != i), key=lambda j: (S_[j] - si).length_squared):
            if not bm.faces:
                break
            ret = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=R * 1e-7, plane_co=(S_[j] + si) / 2,
                                         plane_no=S_[j] - si, clear_outer=True, clear_inner=False)
            edges = [e for e in ret['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
            if edges and bm.faces:
                for f in bmesh.ops.edgeloop_fill(bm, edges=edges, mat_nr=1, use_smooth=False)['faces']:
                    f[nb] = j
        if bm.faces:
            inner = [f for f in bm.faces if f[nb] >= 0 and labels[f[nb]] == labels[i]]
            if inner:
                bmesh.ops.delete(bm, geom=inner, context='FACES')
            me = bpy.data.meshes.new('_cell')
            bm.to_mesh(me)
            bodies.setdefault(labels[i], []).append(me)
        bm.free()
    base.free()
    out = []
    for lb in sorted(bodies):
        bm = bmesh.new()
        for me in bodies[lb]:
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=R * 2e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            if f.material_index == 0:
                us = [math.atan2(l.vert.co.y, l.vert.co.x) / (2 * math.pi) + 0.5 for l in f.loops]
                if max(us) - min(us) > 0.5:
                    us = [u + 1.0 if u < 0.5 else u for u in us]
                for l, u in zip(f.loops, us):
                    l[uv].uv = (u, math.asin(max(-1.0, min(1.0, l.vert.co.z / R))) / math.pi + 0.5)
            else:
                f.smooth = False
        cen = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        ob = bm_obj(bm, '%s_%s_%02d' % (prefix, 'main' if lb < 3 else 'chunk', lb + 1 if lb < 3 else lb - 2),
                    [('moon_a', 'moon_b', 'moon_c')[lb] if lb < 3 else 'moon_surf', 'moon_frac'], 40.0)
        ob.location = center
        ob['cen'] = list(cen / R)
        out.append((lb, ob))
    return out
