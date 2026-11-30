# s2_moon_break2.py — расколотая Луна (moon_break): объекты Blender из расчёта tools/s2_moon_crack.py, материалы,
# экспорт glb / fbx и манифест. Выполняется в Blender (в открытом окне — через MCP или tools/live_run.py):
#   exec(compile(open(f, encoding='utf-8').read(), f, 'exec'), {'__name__': '__main__', '__file__': f})
# Сначала: python tools/s2_moon_crack.py final   ->  export/moon_break/moon_break.npz, moon_break.json, T_MoonBreak_CrackMask.png
# Тела стоят на своих местах, опорная точка каждого — центр Луны. Радиус в файле MR метров (настоящий — 1737,4 км).
import bpy, os, json
import numpy as np

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
ID = 'moon_break'
EXP = os.path.join(ROOT, 'export', ID)
MR = 50.0
MASK = 'T_MoonBreak_CrackMask.png'


def set_look(preview):
    """Материалы. preview=False — простые (для экспорта: сцена ставит свои); True — для приёмочных кадров:
    трещины по маске тёмные с тусклым отсветом, изломы тёмные, жар — только в глубине (ближе к центру Луны)."""
    out = {}
    for name, col, rough in (('moon_surf', (0.42, 0.41, 0.40), 0.92), ('moon_frac', (0.085, 0.075, 0.068), 0.85)):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        o = nt.nodes.new('ShaderNodeOutputMaterial')
        b = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(b.outputs['BSDF'], o.inputs['Surface'])
        b.inputs['Base Color'].default_value = (*col, 1)
        b.inputs['Roughness'].default_value = rough
        out[name] = m
        if not preview:
            continue
        b.inputs['Emission Color'].default_value = (1.0, 0.24, 0.04, 1)
        if name == 'moon_surf':
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(os.path.join(EXP, MASK), check_existing=True)
            t.image.colorspace_settings.name = 'Non-Color'
            on = nt.nodes.new('ShaderNodeMath')           # есть трещина: маска × 5 с отсечкой — мягкий край линии
            on.operation = 'MULTIPLY'
            on.use_clamp = True
            on.inputs[1].default_value = 5.0
            mx = nt.nodes.new('ShaderNodeMixRGB')
            mx.inputs['Color1'].default_value = (*col, 1)
            mx.inputs['Color2'].default_value = (0.012, 0.010, 0.009, 1)
            glow = nt.nodes.new('ShaderNodeMath')         # трещина тёмная; отсвет едва заметный
            glow.operation = 'MULTIPLY'
            glow.inputs[1].default_value = 0.035
            nt.links.new(t.outputs['Color'], on.inputs[0])
            nt.links.new(on.outputs[0], mx.inputs['Fac'])
            nt.links.new(mx.outputs['Color'], b.inputs['Base Color'])
            nt.links.new(on.outputs[0], glow.inputs[0])
            nt.links.new(glow.outputs[0], b.inputs['Emission Strength'])
        else:
            g = nt.nodes.new('ShaderNodeNewGeometry')
            ln = nt.nodes.new('ShaderNodeVectorMath')
            ln.operation = 'LENGTH'
            mr = nt.nodes.new('ShaderNodeMapRange')       # глубина: до 0,78 R от центра жара нет, глубже — тусклый, до 0,4
            mr.inputs['From Min'].default_value = MR * 0.78
            mr.inputs['From Max'].default_value = MR * 0.15
            mr.inputs['To Min'].default_value = 0.0
            mr.inputs['To Max'].default_value = 0.4
            nt.links.new(g.outputs['Position'], ln.inputs[0])
            nt.links.new(ln.outputs['Value'], mr.inputs['Value'])
            nt.links.new(mr.outputs['Result'], b.inputs['Emission Strength'])
    return out


def build():
    info = json.load(open(os.path.join(EXP, ID + '.json'), encoding='utf-8'))
    Z = np.load(os.path.join(EXP, ID + '.npz'))
    col = bpy.data.collections.get(ID)
    if col is None:
        col = bpy.data.collections.new(ID)
        bpy.context.scene.collection.children.link(col)
    for o in list(col.objects):
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    mats = set_look(True)
    objs = []
    for b in info['bodies']:
        nm = b['name']
        F = Z[nm + '_F']
        me = bpy.data.meshes.new(nm)
        me.from_pydata((Z[nm + '_V'].astype(np.float64) * MR).tolist(), [], F.tolist())
        me.materials.append(mats['moon_surf'])
        me.materials.append(mats['moon_frac'])
        me.polygons.foreach_set('material_index', Z[nm + '_M'].astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', Z[nm + '_UV'].reshape(-1).astype(np.float32))
        me.normals_split_custom_set(Z[nm + '_N'].reshape(-1, 3).tolist())
        me.update()
        ob = bpy.data.objects.new(nm, me)
        col.objects.link(ob)
        ob['cen'], ob['kind'] = b['cen'], b['kind']
        objs.append(ob)
    print('moon_break: %d тел, %d треугольников' % (len(objs), info['triangles']))
    return info, objs


def export(info, objs):
    set_look(False)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(EXP, ID + '.glb'), export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=False, export_texcoords=True, export_normals=True, export_tangents=False,
                              export_materials='EXPORT', export_cameras=False, export_lights=False, export_extras=False,
                              export_animations=False)
    bpy.ops.export_scene.fbx(filepath=os.path.join(EXP, ID + '.fbx'), use_selection=True, object_types={'MESH'},
                             apply_scale_options='FBX_SCALE_ALL', mesh_smooth_type='FACE', use_tspace=False, bake_anim=False,
                             path_mode='AUTO', embed_textures=False, add_leaf_bones=False)
    set_look(True)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'src', ID + '.blend'))
    main = [b for b in info['bodies'] if b['code'] < 3]
    ch = [b for b in info['bodies'] if b['code'] >= 3]
    man = dict(
        id=ID, title='Расколотая Луна: %d главных тела и %d кусков на своих местах' % (len(main), len(ch)), units='метры',
        files=dict(glb=ID + '.glb', fbx=ID + '.fbx', mask=MASK, blend='src/%s.blend' % ID),
        size_mb=dict(glb=round(os.path.getsize(os.path.join(EXP, ID + '.glb')) / 1e6, 2), fbx=round(os.path.getsize(os.path.join(EXP, ID + '.fbx')) / 1e6, 2)),
        radius_in_file_m=MR, real_radius_km=info['real_radius_km'], scale_note='радиус в файле %g м; настоящий — 1737,4 км (множитель %d)' % (MR, round(info['real_radius_km'] * 1000 / MR)),
        origin='центр Луны; опорные точки всех тел — в центре Луны', axes='оси Blender (Z вверх); в glb пересчитаны экспортёром в Y вверх. Векторы ниже — в осях Blender',
        uv='внешняя поверхность (слот moon_surf): u = долгота/360 + 0,5 (+X модели — долгота 0, центр стороны, обращённой к Земле), v = широта/180 + 0,5; '
           'изломы (слот moon_frac): проекция по главной оси грани, плитка R/2',
        focus=dict(lon_lat_deg=info['focus_lon_lat'], dir=info['focus_dir'], note='главный очаг: сторона, обращённая к Земле; отсюда трещины расходятся первыми'),
        focus2=dict(lon_lat_deg=info['focus2_lon_lat'], dir=info['focus2_dir'],
                    note='второй, слабый очаг на обратной стороне (её видит зритель после прохода): три главных разлома сходятся и здесь, клинья меньше; трещины от него идут с задержкой'),
        mask=dict(file=MASK, size=info['mask']['size'], cover_pct=info['mask']['cover_pct'],
                  note='та же развёртка, что у внешней поверхности. Серый тон — порядок появления: 1,0 — первые (у главного очага), 0,1 — последние, 0 — трещины нет. '
                       'Линии между телами идут точно по рёбрам сетки; волосяные трещины есть только в маске. Порог в материале: трещина видна, где маска > 1 − 0,9·t, t = 0…1'),
        material_slots=[dict(name='moon_surf', note='старая поверхность: карта Луны + маска трещин (трещина тёмная, отсвет тусклый)'),
                        dict(name='moon_frac', note='свежий тёмный излом; жар тусклый и только в глубине: в приёмочных кадрах он растёт от 0 на расстоянии 0,88 R от центра Луны до полного на 0,25 R')],
        spread_note='cen — центр масс тела в долях радиуса: направление, куда его разносить при распаде; volume_pct — доля объёма Луны; size_km — наибольший габарит',
        triangles=info['triangles'], seed=info['seed'], bodies=info['bodies'])
    json.dump(man, open(os.path.join(EXP, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('EXPORT moon_break: glb %.1f МБ, fbx %.1f МБ' % (man['size_mb']['glb'], man['size_mb']['fbx']))


if __name__ == '__main__':
    _info, _objs = build()
    if globals().get('MOON_EXPORT', True):
        export(_info, _objs)
