# s2_rock_detail.py — бесшовная детальная карта рельефа свежего скола лунной породы (rock_detail), только numpy + scipy + Pillow:
#   python tools/s2_rock_detail.py
# Выход: export/rock_detail/T_RockDetail_Normal.png (1024, OpenGL +Y), T_RockDetail_Height.png (16 бит), manifest.json;
#        лист shots/S2B_sheet_rock_detail.png — плитка 4×4 под косым светом.
# Бесшовность — по построению: всё считается на торе (расстояния с переносом, соседи через периодическое KD-дерево,
# шум — через обратное преобразование Фурье), поэтому нет ни швов, ни решётки обычного шума.
# Рельеф: «раковины» — вогнутые сколы двух размеров (нижняя огибающая парабол даёт острые гребни между ними),
# пологие волны внутри крупных раковин, мелкая неровность и зерно.
import os, json, math
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(ROOT, 'export', 'rock_detail')
os.makedirs(EXP, exist_ok=True)
N = 1024
TILE = 1.5                                   # рекомендуемый шаг повтора, м (≈ 0,7 пикс. на мм)
PX = TILE / N
rng = np.random.default_rng(1729)
yy, xx = np.mgrid[0:N, 0:N]
P = np.stack([(xx.ravel() + 0.5) / N, (yy.ravel() + 0.5) / N], 1)       # точки плитки, доли плитки


def spectral(kmin, kmax, beta):
    """Периодический шум со степенным спектром: гармоники от kmin до kmax (в периодах на плитку), стд = 1."""
    k = np.fft.fftfreq(N) * N
    kx, ky = np.meshgrid(k, k)
    kr = np.hypot(kx, ky)
    amp = np.where((kr >= kmin) & (kr <= kmax), np.maximum(kr, 1) ** -beta, 0.0)
    f = (rng.normal(size=(N, N)) + 1j * rng.normal(size=(N, N))) * amp
    h = np.real(np.fft.ifft2(f))
    return (h - h.mean()) / h.std()


def scallops(n, r0, r1, depth, k=8):
    """Раковины: n вогнутых сколов радиусом r0…r1 (м) со случайным вытягиванием; высота — нижняя огибающая
    парабол (острые гребни там, где раковины встречаются). Возвращает высоту (м) и расстояние до центра своей раковины."""
    S = rng.random((n, 2))
    R = (r0 * (r1 / r0) ** rng.random(n) ** 1.6) / TILE                  # больше мелких, меньше крупных
    D = depth * (0.8 + 0.4 * rng.random(n)) * (R * TILE / r1) ** 0.7       # без особо глубоких: они узнаются при повторе
    th = rng.uniform(0, math.pi, n)
    el = rng.uniform(1.0, 1.9, n)                                        # вытянутость раковины
    tree = cKDTree(S, boxsize=1.0)
    _, idx = tree.query(P, k=k)
    best = np.full(len(P), np.inf)
    own = np.zeros(len(P), np.int64)
    rown = np.zeros(len(P))
    for j in range(k):
        i = idx[:, j]
        d = P - S[i]
        d -= np.round(d)
        c, s = np.cos(th[i]), np.sin(th[i])
        a, b = (d[:, 0] * c + d[:, 1] * s) / el[i], (-d[:, 0] * s + d[:, 1] * c) * el[i]
        rr = np.hypot(a, b) / R[i]
        h = -D[i] * (1 - rr ** 2)                                        # дно раковины глубже края
        m = h < best
        best = np.where(m, h, best)
        own = np.where(m, i, own)
        rown = np.where(m, rr, rown)
    return best.reshape(N, N), rown.reshape(N, N), own.reshape(N, N)


big, rbig, obig = scallops(150, 0.06, 0.20, 0.010)
small, _, _ = scallops(900, 0.012, 0.05, 0.0022)
# пологие волны скола внутри крупных раковин — едва заметные: при сильных волнах кольца узнаются в каждой плитке
ph = rng.uniform(0, 2 * math.pi, 150)[obig]
ripple = 0.00015 * np.sin(2 * math.pi * np.sqrt(np.clip(rbig, 0, 3) * 9.0) + ph) * np.exp(-rbig * 1.3)
undul = 0.0025 * spectral(8, 60, 1.6)                                    # пологая неровность (без гармоник масштаба плитки)
fine = 0.00045 * spectral(60, 400, 1.2)                                  # мелкая неровность
grain = np.zeros((N, N))                                                 # зёрна: редкие острые бугорки и ямки по 1–3 пикселя
gi = rng.integers(0, N, (6000, 2))
grain[gi[:, 1], gi[:, 0]] = rng.choice((-1.0, 1.0), 6000) * rng.uniform(0.2, 1.0, 6000)
grain = np.real(np.fft.ifft2(np.fft.fft2(grain) * np.exp(-((np.fft.fftfreq(N)[:, None] * N) ** 2 + (np.fft.fftfreq(N)[None] * N) ** 2) / (2 * 180.0 ** 2))))
grain = 0.0006 * grain / np.abs(grain).max()
H = big + 0.5 * small + ripple + undul + fine + grain
H -= H.mean()

# карта нормалей (OpenGL, +Y вверх): производные с переносом — шов не виден
gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * PX)
gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * PX)
inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
nrm = np.stack((-gx * inv, gy * inv, inv), -1)
Image.fromarray((np.clip(nrm * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(EXP, 'T_RockDetail_Normal.png'))
lo, hi = float(H.min()), float(H.max())
h16 = ((H - lo) / (hi - lo) * 65535 + 0.5).astype(np.uint16)
Image.fromarray(h16).save(os.path.join(EXP, 'T_RockDetail_Height.png'))
slope = np.degrees(np.arctan(np.hypot(gx, gy)))
man = dict(id='rock_detail', title='Детальная карта рельефа свежего скола лунной породы (бесшовная)', size=[N, N],
           files=dict(normal='T_RockDetail_Normal.png', height='T_RockDetail_Height.png'),
           tile_m=TILE, tile_note='рекомендуемый шаг повтора %.1f м (диапазон 1–2 м); на крупных планах осколков — поверх основной карты' % TILE,
           normal_note='OpenGL (+Y): при ручном импорте PNG в Unreal включить Flip Green Channel; наклоны — честные для шага %.1f м' % TILE,
           height_note='16 бит, линейная, 0…65535 = %.1f … %.1f мм' % (lo * 1000, hi * 1000), height_range_mm=[round(lo * 1000, 2), round(hi * 1000, 2)],
           slope_deg=dict(median=round(float(np.median(slope)), 1), p99=round(float(np.percentile(slope, 99)), 1)),
           blend_note='против видимого повтора на больших участках: второй отсчёт той же карты в 2,7 раза крупнее и повёрнутый на 37°, '
                      'смешать по слабому шуму; детальную карту гасить с расстоянием (дальше 30–50 м она не нужна)',
           content='раковины двух размеров (6–20 см и 1–5 см) с острыми гребнями, пологие волны скола, мелкая неровность, зерно')
json.dump(man, open(os.path.join(EXP, 'manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('высота %.1f…%.1f мм, наклон: медиана %.1f°, 99 %% — %.1f°' % (lo * 1000, hi * 1000, man['slope_deg']['median'], man['slope_deg']['p99']))

# лист: плитка 4×4 под косым светом (свет слева-сверху, 22° над поверхностью), без цвета — только рельеф
T = np.tile(nrm, (4, 4, 1))
L = np.array((-math.cos(math.radians(22)) * 0.80, math.cos(math.radians(22)) * 0.60, math.sin(math.radians(22))))
sh = np.clip(T @ L, 0, 1) * 0.92 + 0.08
img = (np.clip(sh, 0, 1) ** (1 / 2.2) * 235).astype(np.uint8)
im = Image.fromarray(img).resize((2048, 2048), Image.LANCZOS).convert('RGB')
sheet = Image.new('RGB', (2048, 2048 + 110), (226, 228, 230))
sheet.paste(im, (0, 110))
d = ImageDraw.Draw(sheet)
F = lambda s, b=False: ImageFont.truetype(r'C:\Windows\Fonts\%s' % ('segoeuib.ttf' if b else 'segoeui.ttf'), s)
d.text((24, 12), 'Сцена 2 «Прилив» · rock_detail — бесшовный рельеф свежего скола, плитка 4×4 под косым светом', font=F(36, True), fill=(38, 42, 48))
d.text((26, 62), 'Одна плитка = %.1f м, 1024 пикс.; участок на листе — %.0f × %.0f м. Свет слева-сверху, 22° над поверхностью. Высоты %.1f…%.1f мм.'
       % (TILE, 4 * TILE, 4 * TILE, lo * 1000, hi * 1000), font=F(24), fill=(95, 100, 108))
out = os.path.join(ROOT, 'shots', 'S2B_sheet_rock_detail.png')
sheet.save(out)
print('лист', out)
