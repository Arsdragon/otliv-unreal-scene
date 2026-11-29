# s2_sheet_b.py — листы детализации сцены 2 из кадров shots/_tmp/S2B_<id>_<вид>.png (Pillow):
#   python tools/s2_sheet_b.py suit_fp        ->  shots/S2B_sheet_<id>.png
import os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(ROOT, 'shots', '_tmp')
F = lambda size, bold=False: ImageFont.truetype(r'C:\Windows\Fonts\%s' % ('segoeuib.ttf' if bold else 'segoeui.ttf'), size)
SHEETS = {
    'suit_fp': ('Сцена 2 «Прилив» · детализация — скафандр «Янтарь-4» от первого лица (suit_fp)',
                'Кадры Cycles с экспортными текстурами. Камера в глазу, поле зрения 90° (если не указано иное). Поручень и Земля — заглушки.', 3,
                [('fp_fwd', '1. Первый кадр: обе руки на поручне'), ('fp_left', '2. Левое предплечье с планшетом и перчатка (поле 60°)'),
                 ('ext_glove', '3. Перчатка на поручне, вид со стороны'), ('fp_down40', '4. Голова вниз 40°: пульт, колени подтянуты'),
                 ('fp_chest', '5. Пульт грудного блока (поле 60°, поза 3)'), ('ext_chest', '6. Грудной блок спереди: шильдик, катушка фала'),
                 ('fp_right40', '7. Голова вправо 40°: обод, уплотнение, накладки'), ('fp_up40', '8. Вверх 40°: замок и кромка светофильтра'),
                 ('fp_free', '9. Свободный полёт (поза 3)')]),
    'mayak_relay': ('Сцена 2 «Прилив» · детализация — блок ретранслятора БР-2 и рабочее место (mayak_relay)',
                    'Кадры Cycles с экспортными текстурами. Крышка откинута, модуль А3 выдвинут. Земля — заглушка; скафандра в кадрах нет.', 3,
                    [('fp_rail', '1. От поручня (eye_rail), взгляд вправо-вниз, поле 80°'), ('fp_work', '2. С места работы (eye_work), 38 см, поле 90°'),
                     ('fp_mod', '3. Модули А2 и А3 крупно (поле 50°)'), ('fp_conn', '4. Разъёмы и жгуты (поле 50°)'),
                     ('ext_block', '5. Блок на оголовке мачты'), ('ext_rail', '6. Выносной поручень и кольцо фала'),
                     ('ext_door', '7. Крышка сервисной панели изнутри'), ('ext_back', '8. Сторона к Земле: антенные решётки, рупор')]),
}


def sheet(ID):
    title, sub, cols, tiles = SHEETS[ID]
    w = 1280 if cols <= 2 else 860
    ims = []
    for v, cap in tiles:
        p = os.path.join(TMP, 'S2B_%s_%s.png' % (ID, v))
        if os.path.exists(p):
            im = Image.open(p).convert('RGB')
            ims.append((im.resize((w, int(im.height * w / im.width)), Image.LANCZOS), cap))
    h = max(im.height for im, _ in ims)
    rows = (len(ims) + cols - 1) // cols
    W, H = 30 + cols * (w + 20) + 10, 112 + rows * (h + 52) + 10
    s = Image.new('RGB', (W, H), (226, 228, 230))
    d = ImageDraw.Draw(s)
    d.text((30, 16), title, font=F(40, True), fill=(38, 42, 48))
    d.text((32, 68), sub, font=F(23), fill=(95, 100, 108))
    for k, (im, cap) in enumerate(ims):
        x, y = 30 + (k % cols) * (w + 20), 112 + (k // cols) * (h + 52)
        s.paste(im, (x, y))
        d.rectangle([x, y, x + w - 1, y + im.height - 1], outline=(150, 155, 162), width=2)
        d.text((x + 2, y + im.height + 6), cap, font=F(24), fill=(38, 42, 48))
    out = os.path.join(ROOT, 'shots', 'S2B_sheet_%s.png' % ID)
    s.save(out)
    print('saved', out, s.size)


for a in sys.argv[1:]:
    sheet(a)
