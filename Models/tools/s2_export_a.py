# s2_export_a.py — выгрузка блок-моделей этапа A сцены 2 в glb для чернового прогона (без текстур, цвета условные):
#   bash tools/bg.sh "load('s2_stageA.blend'); run('s2_export_a.py')"      ->  export/_stageA/*.glb, manifest.json
import bpy, os, json, math
from mathutils import Vector, Matrix

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
exec(compile(open(os.path.join(TOOLS, 's2_shape.py'), encoding='utf-8').read(), 's2_shape.py', 'exec'))
EXP = os.path.join(ROOT, 'export', '_stageA')
os.makedirs(EXP, exist_ok=True)
MAN = dict(title='Сцена 2 «Прилив»: блок-модели этапа A для чернового прогона', units='метры',
           axes='оси Blender (Z вверх); в glb пересчитаны экспортёром в Y вверх. Опорные точки и размеры ниже — в осях Blender',
           note='Заглушки без текстур: форма, размеры и опорные точки совпадают с будущими детальными моделями (кроме расколотой Луны — её рисунок разломов будет другим).',
           files={})
R3 = lambda v: [round(float(c), 4) for c in v]


def export(fname, objs, info):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=os.path.join(EXP, fname), export_format='GLB', use_selection=True, export_yup=True, export_apply=False,
                              export_texcoords=True, export_normals=True, export_materials='EXPORT', export_cameras=False, export_lights=False,
                              export_extras=False, export_animations=False)
    parts = []
    for o in objs:
        d = dict(name=o.name, pivot=R3(o.matrix_world.translation))
        if o.type == 'MESH':
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            d['bbox_min'], d['bbox_max'] = R3([min(p[i] for p in pts) for i in range(3)]), R3([max(p[i] for p in pts) for i in range(3)])
            d['triangles'] = sum(len(p.vertices) - 2 for p in o.data.polygons)
        else:
            d['marker'] = True
        parts.append(d)
    MAN['files'][fname] = dict(info, size_mb=round(os.path.getsize(os.path.join(EXP, fname)) / 1e6, 2), objects=parts)
    print('EXPORT', fname, len(objs), 'объектов')


def col(name):
    return list(bpy.data.collections[name].all_objects)


# --- скафандр: три позы, начало координат — глаз (оси зрителя: вперёд −Y, вверх +Z, влево +X)
for tag, what in (('p1', 'обе руки на поручне'), ('p2', 'левая на поручне, правая у панели (корень у метки eye_work)'), ('p3', 'свободный полёт, фал оборван')):
    root = bpy.data.objects['suit_%s_root' % tag]
    root.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    export('suit_%s.glb' % tag, col('suit_' + tag), dict(
        what='скафандр от первого лица, поза: ' + what, origin='глаз; вперёд −Y, вверх +Z, влево +X',
        moving={'suit_%s_filter' % tag: 'светофильтр: вращение вокруг X в опорной точке (центр шлема); 0° — опущен, −75° — поднят (в файле поднят)'}))
# --- станция целиком (оси станции: X вдоль фермы, Z вдоль мачты); крылья и антенна — отдельные объекты
for w in ('wing_L', 'wing_R'):
    bpy.data.objects[w].rotation_euler = (0, 0, 0)
export('mayak_station.glb', col('mayak'), dict(
    what='станция «Маяк» целиком', origin='центр модуля; X вдоль фермы, Z вдоль мачты',
    scene_placement='в сцене станция повёрнута вокруг X так, что мачта смотрит назад-вверх под 45°: вектор из осей зрителя (x, y, z) в оси станции = '
                    '(x, y·cos45° − z·sin45°, y·sin45° + z·cos45°)',
    eye_rail=R3(EYE_RAIL), eye_work=R3(EYE_WORK), rail=dict(x=[RAIL_X0, RAIL_X1], y=round(RAIL_Y, 4), z=round(RAIL_Z, 4), radius=0.017),
    moving={'wing_L': 'крыло: вращение вокруг X в опорной точке; в файле 0°, к Солнцу — %.1f°' % -WING_TILT, 'wing_R': 'то же',
            'dish': 'антенна Ø 2,4 м: привод в опорной точке, ось зеркала направлена на Землю',
            'relay_door': 'крышка сервисной панели: петля вдоль Y в опорной точке, в файле откинута на 110°',
            'relay_block': 'блок ретранслятора с выносным поручнем (в детальной версии — отдельная модель mayak_relay)'}))
# --- набор разрушений: разложен в ряд около начала координат
for o in col('wreck'):
    o.location.y -= 60.0
export('mayak_wreck.glb', col('wreck'), dict(what='набор разрушений: оторванное крыло, две секции фермы, 10 мелких обломков',
                                             origin='куски разложены в ряд вдоль X; у каждого своя опорная точка'))
# --- осколки: ряд вдоль X; размеры в файле условные, настоящие — в real_size
REAL = {'moon_frag_huge_1': '140 км', 'moon_frag_huge_2': '95 км', 'moon_frag_huge_3': '60 км', 'moon_frag_mid_1': '2,2 км', 'moon_frag_mid_2': '900 м',
        'moon_frag_mid_3': '350 м', 'moon_frag_small_1': '120 м', 'moon_frag_small_2': '30 м'}
for o in col('frags'):
    o.location.y -= 400.0
export('moon_frags.glb', col('frags'), dict(
    what='осколки Луны: 3 огромных (сторона +Z — старая поверхность с кратерами) и 5 глыб', real_size=REAL,
    origin='ряд вдоль X, опорная точка каждого — его центр; размеры в файле условные (0,6–5 м), масштаб задаёт сцена'))
hero = bpy.data.objects['moon_frag_hero']
hero.location = (0, 0, 0)
export('moon_frag_hero.glb', [hero], dict(what='осколок-убийца, наибольший габарит 40 м (настоящий размер)', origin='центр глыбы'))
# --- расколотая Луна: тела на своих местах, центр Луны — начало координат
MR = 50.0
moon = col('moon')
for o in moon:
    o.location = (0, 0, 0)
export('moon_break.glb', moon, dict(
    what='расколотая Луна: 3 главных тела (moon_main_01…03) и куски (moon_chunk_NN) на своих местах', radius_in_file_m=MR, real_radius_km=MOON_R_KM,
    scale_note='радиус в файле 50 м; настоящий — 1737,4 км (множитель 34 748)', origin='центр Луны; опорные точки всех тел — в центре Луны',
    uv='внешняя поверхность: u = долгота/360 + 0,5 (+X модели — долгота 0, центр видимой стороны), v = широта/180 + 0,5; слот 2 — внутренние грани',
    spread={o.name: R3(o['cen']) for o in moon}, spread_note='spread — центр масс тела в долях радиуса: направление, куда его разносить при распаде',
    temporary='рисунок разломов будет переделан (ветвящиеся трещины от одного очага, куски разного размера): имена и число тел изменятся'))
json.dump(MAN, open(os.path.join(EXP, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('S2 stage A export done:', sorted(MAN['files']))
