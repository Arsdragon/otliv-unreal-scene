# s2_sheet_a.py — листы этапа A сцены 2 из кадров shots/_tmp/S2A_*.png (обычный Python + Pillow + numpy):
#   python tools/s2_sheet_a.py [1 2 3]
# Итог: shots/S2A_sheet1_station.png, S2A_sheet2_first_person.png, S2A_sheet3_moon.png.
import os, sys, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2_shape as SH

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, 'shots', '_tmp')
OUT = os.path.join(ROOT, 'shots')
META = json.load(open(os.path.join(TMP, 'S2A_meta.json'), encoding='utf-8'))
INK, DIM, RED, LINE = (38, 42, 48), (95, 100, 108), (168, 52, 36), (150, 155, 162)


def F(size, bold=False):
    return ImageFont.truetype(r'C:\Windows\Fonts\%s' % ('segoeuib.ttf' if bold else 'segoeui.ttf'), size)


def paper(w, h):
    g = np.linspace(234, 216, h).reshape(h, 1, 1).repeat(w, 1).repeat(3, 2).astype(np.uint8)
    return Image.fromarray(g)


def text_bg(d, xy, text, font, fill, anchor='la', bg=None):
    if bg is not None:
        x0, y0, x1, y1 = d.textbbox(xy, text, font=font, anchor=anchor)
        d.rectangle([x0 - 4, y0 - 2, x1 + 4, y1 + 2], fill=bg)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)


def tile(sheet, d, name, x, y, w, caption='', dark=False, src=None):
    im = Image.open(src or os.path.join(TMP, 'S2A_%s.png' % name))
    if im.mode == 'RGBA':
        bg = paper(*im.size)
        bg.paste(im, (0, 0), im)
        im = bg
    im = im.convert('RGB')
    h = int(round(im.height * w / im.width))
    sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))
    d.rectangle([x, y, x + w - 1, y + h - 1], outline=LINE, width=2)
    m = META.get(name, {})
    P = lambda p: (x + p[0] * w, y + p[1] * h)
    col = (255, 214, 150) if dark else RED
    lab_bg = (20, 20, 22) if dark else (226, 228, 230)
    f = F(22)
    for a, b, t in m.get('dims', []):
        A, B = P(a), P(b)
        dx, dy = B[0] - A[0], B[1] - A[1]
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * 9, dx / L * 9
        d.line([A, B], fill=col, width=2)
        for q in (A, B):
            d.line([(q[0] - nx, q[1] - ny), (q[0] + nx, q[1] + ny)], fill=col, width=2)
        text_bg(d, ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2), t, f, col, 'mm', lab_bg)
    for a, b, t in m.get('arrows', []):
        A, B = P(a), P(b)
        dx, dy = B[0] - A[0], B[1] - A[1]
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        d.line([A, B], fill=col, width=3)
        d.polygon([B, (B[0] - ux * 18 - uy * 7, B[1] - uy * 18 + ux * 7), (B[0] - ux * 18 + uy * 7, B[1] - uy * 18 - ux * 7)], fill=col)
        text_bg(d, (B[0] + ux * 8, B[1] + uy * 8 + (14 if uy > 0.3 else 0)), t, f, col, 'lm' if ux >= 0 else 'rm', lab_bg)
    for p, t in m.get('marks', []):
        A = P(p)
        d.ellipse([A[0] - 5, A[1] - 5, A[0] + 5, A[1] + 5], outline=col, width=2)
        text_bg(d, (A[0] + 10, A[1] - 2), t, f, INK if not dark else col, 'lm', lab_bg)
    if caption:
        d.text((x + 2, y + h + 6), caption, font=F(24), fill=INK)
    return h


def new_sheet(w, h, title, sub):
    s = paper(w, h)
    d = ImageDraw.Draw(s)
    d.text((30, 18), title, font=F(44, True), fill=INK)
    d.text((32, 74), sub, font=F(24), fill=DIM)
    return s, d


def notes(d, x, y, lines, size=24, w=None):
    for ln in lines:
        bold = ln.startswith('#')
        d.text((x, y), ln.lstrip('#'), font=F(size, bold), fill=INK if bold else (58, 62, 68))
        y += int(size * 1.42)
    return y


def sheet1():
    s, d = new_sheet(2600, 1590, 'Сцена 2 «Прилив» · этап A · лист 1 — станция «Маяк» (mayak_station)',
                     'Блок-модель: форма, размеры и компоновка. Цвета условные, детализации и текстур ещё нет. Космонавт — для масштаба.')
    y = 116
    h = tile(s, d, 'st_persp', 30, y, 1380, 'Общий вид со стороны Солнца (так станция стоит в сцене: мачта — назад-вверх, к Солнцу)')
    tile(s, d, 'st_side', 1440, y, h, 'Вид сбоку: крен станции 45°, вся станция ниже земного диска')
    notes(d, 1440 + h + 28, y, [
        '#Состав', 'модуль Ø 2,4 × 4,6 м,', 'люк шлюза — к мачте;', 'две ферменные консоли', '0,8 × 0,8 × 3,7 м;',
        'два крыла 6,15 × 2,94 м', 'на приводах (отдельные', 'детали, вращаются);', 'мачта 0,5 × 0,5 м, на ней',
        'блок ретранслятора', '0,83 × 0,60 × 0,60 м;', 'антенна Ø 2,4 м на', 'двухосном приводе;', 'два радиатора 1,6 × 2,8 м;',
        'поручни: консоли, мачта,', 'шлюз, рабочее место.', '', '#Почему так', 'Зритель у блока на', 'оголовке мачты видит',
        'Землю целиком, а всю', 'станцию — внизу-впереди,', 'освещённой стороной', 'к себе.'], 23)
    y += h + 58
    h2 = tile(s, d, 'st_plan', 30, y, 1560, 'План (взгляд вдоль мачты, как видит зритель; вверх по листу — к Земле)')
    tile(s, d, 'wreck', 1620, y, 950, 'Набор разрушений (черновой): оторванное крыло, 2 секции фермы, 10 обломков')
    notes(d, 1620, y + 400, ['#Размах 25,0 м · от модуля до блока ретранслятора 6,0 м',
                             'Крылья, антенна, крышка панели — отдельные детали с осью вращения.'], 23)
    s.save(os.path.join(OUT, 'S2A_sheet1_station.png'))


def sheet2():
    s, d = new_sheet(2600, 1840, 'Сцена 2 «Прилив» · этап A · лист 2 — скафандр «Янтарь-4» от первого лица (suit_fp) и блок ретранслятора',
                     'Камера в глазу, поле зрения 90°, 16:9. Шлем закреплён на теле, голова внутри поворачивается на ±40°. Синий шар — Земля, 62°.')
    y = 116
    h = tile(s, d, 'fp_fwd', 30, y, 1262, '1. Первый кадр: взгляд на Землю, обе руки на поручне. Сверху — кромка поднятого светофильтра', True)
    tile(s, d, 'fp_down40', 1308, y, 1262, '2. Голова вниз на 40°: станция под нами, пульт грудного блока, нижняя кромка стекла', True)
    y += h + 56
    for k, (nm, cap) in enumerate((('fp_legs', '3. Вниз 40°, колени подтянуты'), ('fp_right40', '4. Голова вправо 40°: блок, обод'),
                                   ('fp_up40', '5. Вверх 40°: светофильтр'), ('fp_work', '6. У панели, 38 см (поза 2)'),
                                   ('fp_free', '7. Свободный полёт (поза 3)'))):
        h2 = tile(s, d, nm, 30 + k * 510, y, 498, cap, True)
    y += h2 + 56
    h3 = tile(s, d, 'block_ext', 30, y, 820, 'Блок ретранслятора и выносной поручень рабочего места')
    tile(s, d, 'suit_ext', 880, y, h3, 'Поза 1 со стороны (ранец и шар шлема — макет)')
    notes(d, 880 + h3 + 36, y, [
        '#Шлем', 'Закреплён на теле. Проём стекла от глаза: ±68° в стороны, +38° вверх, −72° вниз — через него',
        'видны руки, пульт грудного блока и станция. Внутри: кромка стекла, уплотнение, подшлемные',
        'накладки по бокам, сверху замок и направляющие светофильтра, оси светофильтра у висков.',
        'Светофильтр — отдельная деталь, ось через центр шлема: 0° — опущен, −75° — поднят.',
        '#Тело', 'Грудной блок: пульт сверху, наклонён к глазам — 4 тумблера с ограждением, манометр, ручка,',
        'шильдики; справа катушка фала, фал идёт к кольцу у поручня. Янтарные полосы на плечах и блоке.',
        'Руки и ноги — жёсткие звенья с шарнирами (плечо, локоть, запястье; бедро, колено), углы поз —',
        'в манифесте; кисти в двух вариантах: хват и свободная.',
        '#Позы', '1 — обе руки на поручне; 2 — левая на поручне, правая у панели (корпус наклонён на 45°',
        'к панели); 3 — свободный полёт, фал оборван.',
        '#Честно', 'Свои ноги через стекло видны, только если подтянуть колени (кадр 3): в обычной позе их',
        'закрывают торс и грудной блок. Индикаторы на нижней кромке стекла видны при взгляде вниз.'], 23)
    s.save(os.path.join(OUT, 'S2A_sheet2_first_person.png'))


def moon_mask(W=1024):
    """Маска разломов в равнопромежуточной проекции из тех же семян, что и геометрия (здесь — проба для листа).
    Значение: 0 — трещины нет; 1,0 — появляется первой … 0,1 — последней."""
    js = json.load(open(os.path.join(TMP, 'S2A_moon.json')))
    sd = np.array(js['seeds'], np.float32)
    lb = np.array(js['labels'])
    H = W // 2
    lon = ((np.arange(W) + 0.5) / W - 0.5) * 2 * np.pi
    lat = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
    lo, la = np.meshgrid(lon, lat)
    p = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)
    pd = ((p[None] - sd[:, None, None, :]) ** 2).sum(-1)
    i0 = pd.argmin(0)
    l0 = lb[i0]
    pd2 = np.where(lb[:, None, None] == l0[None], np.inf, pd)          # ближайшее семя ДРУГОГО тела
    i1 = pd2.argmin(0)
    dist = (np.take_along_axis(pd2, i1[None], 0)[0] - np.take_along_axis(pd, i0[None], 0)[0]) / (2 * np.linalg.norm(sd[i0] - sd[i1], axis=-1))
    line = np.clip(1 - dist / 0.006, 0, 1)
    ang = np.arccos(np.clip(p @ np.array(js['junction'], np.float32), -1, 1)) / np.pi
    order = np.where((l0 < 3) & (lb[i1] < 3), 0.6 * ang, 0.35 + 0.65 * ang)   # сначала разломы между главными телами — от стыка
    mask = line * (1.0 - 0.9 * np.clip(order, 0, 1))
    Image.fromarray((mask * 255).astype(np.uint8)).save(os.path.join(TMP, 'S2A_moon_mask.png'))
    tint = np.array([(128, 125, 120), (158, 128, 92), (92, 117, 148)] + [(84, 82, 80)] * (lb.max() - 2), np.float32)
    rgb = tint[l0] * (0.6 + 0.4 * np.clip(dist / 0.04, 0, 1))[..., None]
    rgb = rgb * (1 - line[..., None]) + (40 + 215 * (mask / np.maximum(line, 1e-6)))[..., None] * line[..., None]
    out = os.path.join(TMP, 'S2A_moon_mask_view.png')
    Image.fromarray(rgb.astype(np.uint8)).save(out)
    rs = np.random.default_rng(1)
    q = rs.normal(size=(200000, 3)).astype(np.float32)
    q *= (rs.random(200000) ** (1 / 3) / np.linalg.norm(q, axis=1))[:, None].astype(np.float32)
    own = lb[np.concatenate([((q[k:k + 20000, None, :] - sd[None]) ** 2).sum(-1).argmin(1) for k in range(0, 200000, 20000)])]
    fr = np.bincount(own, minlength=lb.max() + 1) / len(q)
    dia = 2 * js['R_km'] * fr[3:][fr[3:] > 0] ** (1 / 3)
    return out, js['bodies'], fr[:3] * 100, (dia.min(), dia.max())


def sheet3():
    mv, ncell, fr, dia = moon_mask()
    print('объёмы главных тел, %:', np.round(fr, 1), 'куски, км:', np.round(dia))
    s, d = new_sheet(2600, 1440, 'Сцена 2 «Прилив» · этап A · лист 3 — расколотая Луна (moon_break) и осколки (moon_frag_*)',
                     'Блок-модели: рисунок разломов, состав и размеры. Рельеф изломов, кратеры и текстуры — на этапе детализации.')
    y = 116
    h = tile(s, d, 'moon_asm', 30, y, 690, 'Стадия «трещины»: %d тел, щели 1 %% радиуса' % ncell, True)
    tile(s, d, 'moon_expl', 750, y, 690, 'Разнесено: 3 главных тела (условно тонированы) и куски', True)
    hm = tile(s, d, '', 1470, y, 1000,'Маска разломов, та же развёртка, что у поверхности: чем светлее, тем раньше появляется трещина', True, src=mv)
    notes(d, 1470, y + hm + 50, [
        '#moon_break', 'Радиус 1737,4 км. Три главных тела (%.0f, %.0f и %.0f %% объёма) и %d кусков поперечником %.0f–%.0f км' % (fr[0], fr[1], fr[2], ncell - 3, round(dia[0], -1), round(dia[1], -1)),
        'вдоль линий разломов; тройной стык разломов — на видимой стороне. У каждого тела — внешняя',
        'поверхность (развёртка под карту NASA: u — долгота, v — широта) и внутренние грани (второй материал).',
        'Маска строится из тех же данных, что и геометрия: трещины на целой Луне совпадут со швами.'], 23)
    y += h + 58
    h2 = tile(s, d, 'frags', 30, y, 1640, 'Осколки: 3 огромных (сверху — серая поверхность с кратерами), 5 средних и мелких. Масштаб между собой условный')
    tile(s, d, 'hero', 1700, y, int(h2 * 1200 / 760), 'moon_frag_hero — осколок-убийца, 40 м, рядом «Маяк»')
    s.save(os.path.join(OUT, 'S2A_sheet3_moon.png'))


which = sys.argv[1:] or ['1', '2', '3']
for k in which:
    {'1': sheet1, '2': sheet2, '3': sheet3}[k]()
    print('sheet', k, 'saved')
