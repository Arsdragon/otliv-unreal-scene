# Scene 2: prepares the NASA maps for Unreal (outside the editor):  python -I tex_prep.py
# Sources (public domain, NASA; fetched 2026-11-29 into Downloads/nasa, see SOURCES.md there):
#   world.topo.200407.3x21600x10800.jpg   Blue Marble Next Generation, July, NASA Earth Observatory
#     https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography/july/
#   BlackMarble_2016_3km_gray.jpg         Earth at Night 2016, NASA Earth Observatory
#     https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/144000/144897/
#   gebco_08_rev_bath_5400x2700.jpg       bathymetry (NASA Earth Observatory, GEBCO data) -> water mask
#     https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bathymetry/
#   cloud_combined_2048.tif               Blue Marble 2002 clouds, NASA Earth Observatory
#     https://assets.science.nasa.gov/content/dam/science/esd/eo/content-feature/bluemarble/images/
#   cloud_combined_8192.tif               the same clouds at 8K: gone from NASA's servers, taken from the Internet Archive
#     https://web.archive.org/web/20221229154507id_/https://eoimages.gsfc.nasa.gov/images/imagerecords/57000/57747/
#   milkyway_2020_4k.exr                  Deep Star Maps 2020, NASA's Scientific Visualization Studio
#     https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/
#   lroc_color_poles_4k.tif, ldem_16_uint.tif   CGI Moon Kit, NASA's Scientific Visualization Studio
#     https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/
# Output: Downloads/nasa_prepared (not in git): T_EarthDay 8192x4096, T_EarthMasks 4096x2048 (R lights, G water, B depth),
#   T_EarthClouds, T_MoonColor 4096x2048, T_MoonNormal 4096x2048 (R east, G south, DirectX style, slopes x K).
import os, sys
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
SRC = os.path.join(ROOT, 'Downloads', 'nasa')
OUT = os.path.join(ROOT, 'Downloads', 'nasa_prepared')
K_MOON = 2.0          # the slopes of the Moon are doubled in the normal map (the material has its own strength too)


def day():
    im = Image.open(os.path.join(SRC, 'world.topo.200407.3x21600x10800.jpg'))
    im.draft('RGB', (10800, 5400))                 # decode at half size: 175 MB instead of 700
    im = im.convert('RGB').resize((8192, 4096), Image.LANCZOS)
    im.save(os.path.join(OUT, 'T_EarthDay.jpg'), quality=93, subsampling=0)
    print('day', im.size)


def masks():
    li = Image.open(os.path.join(SRC, 'BlackMarble_2016_3km_gray.jpg'))
    li.draft('L', (6750, 3375))
    li = li.convert('L').resize((4096, 2048), Image.LANCZOS)
    ba = Image.open(os.path.join(SRC, 'gebco_08_rev_bath_5400x2700.jpg')).convert('L')
    a = np.asarray(ba, dtype=np.float32)
    print('bath: share <8 = %.3f, share >247 = %.3f, mean %.1f' % ((a < 8).mean(), (a > 247).mean(), a.mean()))
    # land is the flat extreme of the picture (about 29 % of the map): find which end
    land_black = (a < 8).mean() > (a > 247).mean()
    water = (a >= 8) if land_black else (a <= 247)
    depth = a / 255.0 if land_black else 1.0 - a / 255.0          # 0 at the shore .. 1 deep, whichever way the map codes it
    w = Image.fromarray((water * 255).astype(np.uint8)).resize((4096, 2048), Image.LANCZOS)
    d = Image.fromarray((np.clip(depth, 0, 1) * 255).astype(np.uint8)).resize((4096, 2048), Image.LANCZOS)
    Image.merge('RGB', (li, w, d)).save(os.path.join(OUT, 'T_EarthMasks.png'))
    print('masks: land is', 'black' if land_black else 'white', 'water share %.3f' % water.mean())


def clouds():
    # the 8K map is no longer on NASA's servers: the same NASA file from the Internet Archive (copy of 2022-12-29)
    f8 = os.path.join(SRC, 'cloud_combined_8192.tif')
    im = Image.open(f8 if os.path.exists(f8) else os.path.join(SRC, 'cloud_combined_2048.tif'))
    print('clouds', im.mode, im.size)
    im.convert('L').save(os.path.join(OUT, 'T_EarthClouds.jpg'), quality=92)


def milkyway():
    """Deep Star Maps 2020 (NASA SVS): the Milky Way without the stars, linear EXR -> 8-bit with a soft curve (ffmpeg reads EXR)"""
    import subprocess
    tmp = os.path.join(OUT, '_mw.raw')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(SRC, 'milkyway_2020_4k.exr'),
                    '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gbrpf32le', tmp], check=True)
    p = np.fromfile(tmp, dtype='<f4').reshape(3, 2048, 4096)           # planes G, B, R, linear light
    a = np.stack([p[2], p[0], p[1]], -1)
    print('milky way: mean %.5f max %.3f p99.9 %.4f' % (a.mean(), a.max(), np.percentile(a, 99.9)))
    a = np.clip(a / max(np.percentile(a, 99.9), 1e-6), 0, 1) ** (1 / 2.2)   # stored as sRGB, read back as linear in Unreal
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'T_MilkyWay.jpg'), quality=90)
    os.remove(tmp)


def moon():
    im = Image.open(os.path.join(SRC, 'lroc_color_poles_4k.tif'))
    print('moon color', im.mode, im.size)
    im.convert('RGB').save(os.path.join(OUT, 'T_MoonColor.jpg'), quality=95, subsampling=0)
    h = Image.open(os.path.join(SRC, 'ldem_16_uint.tif'))
    print('moon dem', h.mode, h.size)
    a = np.asarray(h, dtype=np.float32) * 0.5                     # metres (the file is in half-metres)
    a = np.asarray(Image.fromarray(a, mode='F').resize((4096, 2048), Image.LANCZOS), dtype=np.float32)
    print('dem m: min %.0f max %.0f' % (a.min(), a.max()))
    R = 1737400.0
    H, W = a.shape
    lat = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
    dx = R * np.maximum(np.cos(lat), 0.02)[:, None] * (2 * np.pi / W)      # metres per pixel, east
    dy = R * (np.pi / H)                                                    # metres per pixel, south
    se = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) / (2 * dx)                  # slope to the east
    ss = np.zeros_like(a)
    ss[1:-1] = (a[2:] - a[:-2]) / (2 * dy)                                  # slope to the south
    nx, ny, nz = -K_MOON * se, -K_MOON * ss, np.ones_like(a)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / ln, ny / ln, nz / ln], -1) * 0.5 + 0.5
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'T_MoonNormal.png'))
    print('moon normal: mean |slope| %.3f, 99%% %.3f' % (np.abs(se).mean(), np.percentile(np.abs(se), 99)))
    # the height map (0..1 = min..max, 19.7 km): the material marches over it for the shadows of the crater rims
    hm = (a - a.min()) / (a.max() - a.min())
    Image.fromarray((hm * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'T_MoonHeight.png'))      # 4096x2048, for the shadows of the relief


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f in (sys.argv[1:] or ['day', 'masks', 'clouds', 'moon', 'milkyway']):
        globals()[f]()
