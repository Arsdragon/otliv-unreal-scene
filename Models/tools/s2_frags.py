# s2_frags.py — осколки Луны, детализация: moon_frags (3 огромных + 5 глыб) и moon_frag_hero (осколок-убийца, 40 м).
# Выполняется в Blender; какую модель строить — переменная FRAG_ID ('moon_frags' или 'moon_frag_hero'):
#   FRAG_ID = 'moon_frags'; exec(compile(open(f, encoding='utf-8').read(), f, 'exec'), {'__name__': '__main__', '__file__': f, 'FRAG_ID': FRAG_ID})
# Дальше обычный конвейер: d_bake.py (BAKE_ID) -> python tools/d_tex.py <id> A (и B) -> d_final.py (D_ID) -> s2_shots.py.
# Форма: выпуклый многогранник из плоскостей излома (крупные грани и мелкие сколы), вершины икосферы натянуты на него
# по лучам, поэтому тело звёздное; поверх — слоистость, раковистые волны от точек удара, выкрошенные рёбра, шум.
# У огромных осколков грань +Z — старая поверхность Луны с кратерами.
# Развёртка — «кубом» по направлению из центра (6 клеток), рисунок в текстуре идёт по 3D-координатам и на стыках не рвётся.
import bpy, bmesh, math, os, sys, json, random
import numpy as np
from mathutils import Vector, Matrix

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
for _f in ('kit.py', 'uvkit.py', 'partkit.py', 'dkit.py'):
    exec(compile(open(os.path.join(TOOLS, _f), encoding='utf-8').read(), _f, 'exec'))
ID = globals().get('FRAG_ID') or os.environ.get('FRAG_ID', 'moon_frags')
EXP = os.path.join(ROOT, 'export', ID)
os.makedirs(EXP, exist_ok=True)
CLS = {'moon_surf': 1, 'moon_frac': 2}
defmat('moon_surf', (0.40, 0.39, 0.38, 1), rough=0.92)
defmat('moon_frac', (0.12, 0.11, 0.105, 1), rough=0.85)
# имя, наибольший габарит в файле (м), настоящий размер, место в ряду по X, есть ли старая поверхность, плоскостей,
# подразбиение икосферы (в Blender N даёт 20·4^(N−1) треугольников: 6 — 20 480, 7 — 81 920)
FRAGS = [('moon_frag_huge_1', 5.0, '140 км', -13.0, True, 16, 6), ('moon_frag_huge_2', 3.6, '95 км', -6.0, True, 15, 6),
         ('moon_frag_huge_3', 2.6, '60 км', -1.0, True, 14, 6), ('moon_frag_mid_1', 1.7, '2,2 км', 3.0, False, 20, 6),
         ('moon_frag_mid_2', 1.3, '900 м', 6.0, False, 19, 6), ('moon_frag_mid_3', 1.0, '350 м', 8.6, False, 18, 6),
         ('moon_frag_small_1', 0.8, '120 м', 10.8, False, 17, 6), ('moon_frag_small_2', 0.6, '30 м', 12.6, False, 16, 6)]


def vn(p, freq, seed, octaves=3):
    """Плавный 3D-шум −1…1 (numpy)."""
    p = np.asarray(p, np.float64)
    out = np.zeros(len(p))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        q = p * (freq * 2 ** o) + (seed * 17.31 + o * 3.7)
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * (3 - 2 * f)

        def h(dx, dy, dz):
            n = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791) ^ (seed * 2654435761 + o * 97)
            n = (n ^ (n >> 13)) * 1274126177
            return ((n >> 7) & 0xFFFF) / 65535.0
        x0 = h(0, 0, 0) * (1 - f[:, 0]) + h(1, 0, 0) * f[:, 0]
        x1 = h(0, 1, 0) * (1 - f[:, 0]) + h(1, 1, 0) * f[:, 0]
        x2 = h(0, 0, 1) * (1 - f[:, 0]) + h(1, 0, 1) * f[:, 0]
        x3 = h(0, 1, 1) * (1 - f[:, 0]) + h(1, 1, 1) * f[:, 0]
        y0 = x0 * (1 - f[:, 1]) + x1 * f[:, 1]
        y1 = x2 * (1 - f[:, 1]) + x3 * f[:, 1]
        out += amp * (y0 * (1 - f[:, 2]) + y1 * f[:, 2])
        tot += amp
        amp *= 0.5
    return out / tot * 2 - 1


def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def frag2(name, size, seed, n_planes=16, surf=True, sub=5, aspect=(1.0, 0.85, 0.6), top=0.32):
    """Осколок наибольшим габаритом size с центром в начале координат. Возвращает объект и сведения для художника текстур."""
    rnd = random.Random(seed)
    g3 = lambda: np.array((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
    un = lambda v: v / np.linalg.norm(v)
    Nn, D = ([np.array((0, 0, 1.0))], [top]) if surf else ([], [])
    while len(Nn) < n_planes:
        n = un(g3())
        if surf and n[2] > 0.25:
            continue
        Nn.append(n)
        D.append(rnd.uniform(0.55, 0.92) if len(Nn) < n_planes * 0.6 else rnd.uniform(0.82, 1.04))      # крупные грани, потом мелкие сколы
    Nn, D = np.array(Nn), np.array(D)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    U = np.array([v.co[:] for v in bm.verts])
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    C = U @ Nn.T
    R = np.where(C > 1e-6, D[None] / np.maximum(C, 1e-6), 9.0)
    o2 = np.argsort(R, axis=1)[:, :2]
    km = o2[:, 0]
    r = np.minimum(R[np.arange(len(U)), km], 1.5)
    r2 = R[np.arange(len(U)), o2[:, 1]]
    p = U * r[:, None]
    off = np.array((seed * 1.37, seed * 0.61, seed * 2.11))
    edge = np.exp(-np.maximum(r2 - r, 0) / r / 0.05)      # 1 на ребре между гранями излома
    old = (km == 0) if surf else np.zeros(len(U), bool)
    # --- свежий излом
    s_ax = un(g3())                                       # ось слоистости
    # уступы слоёв: сильно изогнуты и есть только местами — иначе с волнами сколов они складываются в правильную клетку
    fq = (p @ s_ax) / 0.085 + 2.2 * vn(p + off, 1.2, 3, 3)
    y = fq - np.floor(fq)
    hk = (np.sin(np.floor(fq) * 12.9898 + seed * 0.731) * 43758.5453) % 1.0   # уступ дают не все слои, а случайные 40 %: шаг неровный
    lay = (sst(0.0, 0.12, y) - sst(0.5, 0.62, y)) * sst(0.05, 0.45, vn(p + off, 2.0, 8, 2)) * (hk > 0.6) * (0.6 + hk)
    cen = Nn * D[:, None] + np.array([un(np.cross(n, g3())) * rnd.uniform(0.0, 0.35) for n in Nn])
    dist = np.linalg.norm(p - cen[km], axis=1)            # раковистые волны от точки удара на каждой грани
    disp = (0.045 * vn(p + off, 2.3, 1, 3) + 0.016 * vn(p + off, 8.0, 2, 2) + 0.005 * vn(p + off, 26.0, 4, 2)
            + 0.014 * lay * (0.5 + 0.5 * vn(p + off, 3.0, 5, 2))
            + 0.005 * np.sin(2 * math.pi * np.sqrt(dist / 0.02)) * np.exp(-dist / 0.25) * (0.6 + 0.4 * vn(p + off, 4.0, 9, 2))   # волны скола: шаг растёт от точки удара
            - 0.035 * edge * (0.4 + 0.6 * (vn(p + off, 11.0, 6, 2) * 0.5 + 0.5)))
    p = np.where(old[:, None], p, p + U * disp[:, None])
    # --- старая поверхность: пологие неровности и кратеры (мелкие кратеры — в текстуре)
    craters = [(rnd.uniform(-0.75, 0.75), rnd.uniform(-0.75, 0.75), 0.035 * (0.30 / 0.035) ** (rnd.random() ** 2.0)) for _ in range(16)] if surf else []
    dz = 0.012 * vn(p + off, 3.0, 7, 3) - 0.02 * edge
    for cx, cy, cr in craters:
        q = np.hypot(p[:, 0] - cx, p[:, 1] - cy) / cr
        dz += cr * (-0.26 * np.clip(1 - q * q, 0, 1) + 0.06 * np.exp(-((q - 1.0) / 0.2) ** 2))
    p[:, 2] += np.where(old, dz, 0.0)
    p *= np.array(aspect)
    k = size / (p.max(0) - p.min(0)).max()
    p = (p - (p.max(0) + p.min(0)) / 2) * k
    for v, co in zip(bm.verts, p):
        v.co = co
    rim = [v for v in bm.verts if edge[v.index] > 0.3]    # рёбра между гранями: без сглаживания вдоль них идёт «пила» треугольников
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=rim, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for f in bm.faces:
        f.material_index = 0 if sum(1 for v in f.verts if old[v.index]) >= 2 else 1
    ob = bm_obj(bm, name, ['moon_surf', 'moon_frac'], None)
    for pl in ob.data.polygons:
        pl.use_smooth = True
    sv = s_ax / np.array(aspect) * (size / k) / 0.085     # номер слоя в текстуре: (lp / size) · strata
    info = dict(size=size, seed=seed, strata=[float(x) for x in sv], craters=[[cx * aspect[0] * k, cy * aspect[1] * k, cr * k] for cx, cy, cr in craters],
                top_z=float(p[old, 2].mean()) if surf else None)
    return ob, info


def cube_uv(ob, size, atlas, faces=(0, 1, 2, 3, 4, 5), cols=3, keep_only=False):
    """Развёртка «кубом»: клетка — по главной оси направления из центра. faces — какие клетки берёт этот объект
    (0…5: +X, −X, +Y, −Y, +Z, −Z); keep_only — удалить грани остальных клеток (осколок, разделённый на два атласа)."""
    me = ob.data
    n = len(me.polygons)
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3).astype(np.float64)
    lv = np.zeros(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    tri = lv.reshape(n, 3).astype(np.int64)
    dc = co[tri].mean(1)
    ax = np.abs(dc).argmax(1)
    fid = ax * 2 + (dc[np.arange(n), ax] < 0)
    if keep_only:
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(~np.isin(fid, faces))[0]], context='FACES')
        bm.to_mesh(me)
        bm.free()
        me.update()
        return cube_uv(ob, size, atlas, faces, cols)
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    cell, m = size * 0.8, 0.06
    slot = np.full(6, 0)
    for k, f in enumerate(faces):
        slot[f] = k
    d = co[tri]                                           # (грань, вершина, xyz)
    ua, va = np.array((1, 0, 0))[ax], np.array((2, 2, 1))[ax]
    w = np.maximum(np.abs(np.take_along_axis(d, ax[:, None, None].repeat(3, 1), 2)[..., 0]), 1e-6)
    a = np.clip(np.take_along_axis(d, ua[:, None, None].repeat(3, 1), 2)[..., 0] / w, -1.3, 1.3)
    b = np.clip(np.take_along_axis(d, va[:, None, None].repeat(3, 1), 2)[..., 0] / w, -1.3, 1.3)
    col, row = slot[fid] % cols, slot[fid] // cols
    u = (col[:, None] + m + (a * 0.5 + 0.5) * (1 - 2 * m)) * cell
    v = (row[:, None] + m + (b * 0.5 + 0.5) * (1 - 2 * m)) * cell
    me.uv_layers.active.data.foreach_set('uv', np.stack([u, v], -1).reshape(-1).astype(np.float32))
    rows = (len(faces) + cols - 1) // cols
    set_chart(ob, 'mech', cols * cell, rows * cell, atlas)


def smooth_normals(ob):
    """Гладкие нормали по вершинам, закреплённые в сетке: шов между половинами осколка после объединения не виден."""
    me = ob.data
    nr = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('normal', nr)
    me.normals_split_custom_set_from_vertices(nr.reshape(-1, 3).tolist())


if __name__ == '__main__':
    clear_scene()
    use_coll(ID)
    root = empty(ID, (0, 0, 0), size=0.5)
    OBJ, FR = [], {}
    if ID == 'moon_frags':
        for k, (nm, sz, real, x, sf, npl, sub) in enumerate(FRAGS):
            rr = random.Random(100 + k)
            ob, info = frag2(nm, sz, 21 + k * 7, n_planes=npl, surf=sf, sub=sub,
                             aspect=(1.0, 0.8, 0.5) if sf else (1.0, rr.uniform(0.65, 0.95), rr.uniform(0.55, 0.85)), top=0.30)
            smooth_normals(ob)
            cube_uv(ob, sz, 'A' if sf else 'B')
            ob.location = (x, 0, 0)
            info['real'] = real
            FR[nm] = info
            OBJ.append(ob)
        cfg = dict(title='Осколки Луны: 3 огромных (грань +Z — старая поверхность с кратерами) и 5 глыб', main='moon_frags',
                   sets={'A': ('frag_huge', 'T_MoonFragHuge'), 'B': ('frag_rock', 'T_MoonFragRock')},
                   set_notes={'A': 'три огромных осколка: старая поверхность и свежие изломы', 'B': 'пять глыб: свежий излом со всех сторон'},
                   specials={}, moving={}, origin='осколки стоят в ряд вдоль X; опорная точка каждого — его центр',
                   export_pose='размеры в файле условные (0,6–5 м), масштаб задаёт сцена; настоящие размеры — в real_size',
                   notes=['Огромные осколки: грань +Z — старая поверхность Луны (кратеры), остальное — свежий тёмный излом.',
                          'Сетки плотные (по 20 тыс. треугольников на осколок): для роя в сцене нужны уровни детализации (LOD) при импорте.'],
                   extra=dict(real_size={n: f['real'] for n, f in FR.items()}, axes='оси Blender (Z вверх). В glb оси пересчитаны экспортёром в Y вверх'))
    else:
        ob, info = frag2('frag_hero', 40.0, 77, n_planes=26, surf=False, sub=7, aspect=(1.0, 0.78, 0.66))
        smooth_normals(ob)
        ob2 = ob.copy()
        ob2.data = ob.data.copy()
        ob2.name = ob2.data.name = 'frag_hero_b'
        link(ob2)
        cube_uv(ob, 40.0, 'A', faces=(0, 2, 4), cols=2, keep_only=True)        # половина +X, +Y, +Z — атлас A
        cube_uv(ob2, 40.0, 'B', faces=(1, 3, 5), cols=2, keep_only=True)       # половина −X, −Y, −Z — атлас B
        FR['frag_hero'] = FR['frag_hero_b'] = dict(info, real='40 м')      # (имя moon_frag_hero занято корнем модели)
        OBJ += [ob, ob2]
        cfg = dict(title='Осколок-убийца: глыба 40 м (настоящий размер)', main='moon_frag_hero',
                   sets={'A': ('frag_hero_a', 'T_MoonFragHeroA'), 'B': ('frag_hero_b', 'T_MoonFragHeroB')},
                   set_notes={'A': 'половина глыбы со стороны +X, +Y, +Z', 'B': 'половина со стороны −X, −Y, −Z'},
                   specials={}, moving={}, join={'frag_hero': ['frag_hero_b']}, weld=['frag_hero'], origin='центр глыбы',
                   export_pose='наибольший габарит 40 м — настоящий размер', notes=['Свежий тёмный излом со всех сторон; два набора текстур 2048 (≈ 30 пикс/м).'],
                   extra=dict(axes='оси Blender (Z вверх). В glb оси пересчитаны экспортёром в Y вверх'))
    for o in OBJ:
        set_parent(o, root)
    json.dump(cfg, open(os.path.join(EXP, 'final_cfg.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    finish_model(ID, EXP, OBJ, CLS, extra=dict(tex={at: v[1] for at, v in cfg['sets'].items()}, frag=FR))
