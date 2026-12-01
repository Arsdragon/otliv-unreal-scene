# Scene 2: our own procedural textures (outside the editor):  python -I tex_gen.py
# Output: Project/Saved/scene2_gen (not in git; the imported assets are):
#   T_Noise.png       1024x1024 tileable noise: R large clouds, G middle, B fine
#   T_CrackMoon.png   4096x2048 lat-long map of fractures (from the mask of moon_break; "moon_old": our own 2048x1024): R distance to a main fracture (0 at the line .. 1),
#                     G distance to a fine fracture, B random value of the main block (order of breaking)
#   T_CrackEarth.png  the same with other blocks, for the glowing crust after the main impact
import os, sys
import numpy as np
from PIL import Image
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
OUT = os.path.join(ROOT, 'Saved', 'scene2_gen')


def fbm(n, beta, seed):
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)
    k = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
    k[0, 0] = 1.0
    spec = (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))) / k ** beta
    spec[0, 0] = 0
    a = np.real(np.fft.ifft2(spec))
    lo, hi = np.percentile(a, [1, 99])
    return np.clip((a - lo) / (hi - lo), 0, 1)


def noise():
    ch = [fbm(1024, 1.7, 11), fbm(1024, 1.25, 12), fbm(1024, 0.8, 13)]
    Image.fromarray((np.stack(ch, -1) * 255).astype(np.uint8)).save(os.path.join(OUT, 'T_Noise.png'))
    print('noise')


def sph_points(n, rng):
    v = rng.normal(size=(n, 3))
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)


def warp(d, rng, amp, waves=6, freq=5.0):
    """seamless small displacement of directions on the sphere: a sum of random 3D sine waves"""
    o = np.zeros_like(d)
    for i in range(waves):
        k = rng.normal(size=3).astype(np.float32) * freq * (1.0 + i * 0.7)
        a = rng.normal(size=3).astype(np.float32) / (1.0 + i * 0.7)
        o += np.sin(d @ k + rng.uniform(0, 6.28))[:, None] * a
    d = d + o * amp
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def edge_dist(d, seeds):
    """angle (radians) from every direction to the border between its two nearest seeds; index of the nearest"""
    dots = d @ seeds.T
    idx = np.argpartition(-dots, 1, axis=1)[:, :2]
    a = np.take_along_axis(dots, idx, 1)
    first = np.where(a[:, 0] >= a[:, 1], idx[:, 0], idx[:, 1])
    a1 = np.arccos(np.clip(a.max(1), -1, 1)); a2 = np.arccos(np.clip(a.min(1), -1, 1))
    return (a2 - a1) * 0.5, first


def cracks(name, n_big, n_fine, seed, w=2048, h=1024):
    rng = np.random.default_rng(seed)
    big, fine = sph_points(n_big, rng), sph_points(n_fine, rng)
    val = rng.uniform(0, 1, n_big).astype(np.float32)
    rw1, rw2 = np.random.default_rng(seed + 1), np.random.default_rng(seed + 2)
    out = np.zeros((h, w, 3), np.float32)
    lon = ((np.arange(w) + 0.5) / w - 0.5) * 2 * np.pi
    st1, st2 = rw1.bit_generator.state, rw2.bit_generator.state
    for y0 in range(0, h, 32):
        lat = (0.5 - (np.arange(y0, y0 + 32) + 0.5) / h) * np.pi
        cl, sl = np.cos(lat)[:, None], np.sin(lat)[:, None]
        # the same layout as the sphere mesh of the scene: x = cos(lat)cos(lon), y = -cos(lat)sin(lon), z = sin(lat)
        d = np.stack([cl * np.cos(lon)[None, :], -cl * np.sin(lon)[None, :], sl * np.ones_like(lon)[None, :]], -1).reshape(-1, 3).astype(np.float32)
        rw1.bit_generator.state = st1; rw2.bit_generator.state = st2        # the same waves for every strip
        e1, i1 = edge_dist(warp(d, rw1, 0.05), big)
        e2, _ = edge_dist(warp(d, rw2, 0.02, freq=14.0), fine)
        out[y0:y0 + 32, :, 0] = np.clip(e1 / 0.05, 0, 1).reshape(32, w)      # 1 = 2.9 degrees from the line
        out[y0:y0 + 32, :, 1] = np.clip(e2 / 0.012, 0, 1).reshape(32, w)
        out[y0:y0 + 32, :, 2] = val[i1].reshape(32, w)
    Image.fromarray((out * 255).astype(np.uint8)).save(os.path.join(OUT, name))
    print(name)


def cracks_from_mask(name='T_CrackMoon.png'):
    """the fractures of the models chat (Models/export/moon_break/T_MoonBreak_CrackMask.png, 4096x2048, the same lat-long
    layout as our sphere: grey = the order they open, 1 first .. 0.1 last, 0 = no fracture) in the format the material reads:
    R distance to a fracture (1 = 2.9 degrees), G the same over 0.7 degrees, B order of opening (0 first .. 1 last)"""
    from scipy import ndimage
    m = np.asarray(Image.open(os.path.join(ROOT, '..', 'Models', 'export', 'moon_break', 'T_MoonBreak_CrackMask.png')).convert('L'), np.float32) / 255.0
    h, w = m.shape
    line = m > 0.02
    pad = w // 8                                     # the map wraps round in longitude
    big = np.concatenate([line[:, -pad:], line, line[:, :pad]], 1)
    dist, (iy, ix) = ndimage.distance_transform_edt(~big, return_indices=True)
    dist = dist[:, pad:pad + w]; iy = iy[:, pad:pad + w]; ix = (ix[:, pad:pad + w] - pad) % w
    order = m[iy, ix]
    px = w / 360.0
    out = np.stack([np.clip(dist / (2.9 * px), 0, 1), np.clip(dist / (0.7 * px), 0, 1), np.clip((1.0 - order) / 0.9, 0, 1)], -1)
    Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name))
    print(name, 'from the mask of the models chat, %.2f%% of the surface is a fracture' % (100.0 * line.mean()))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1:] or ['noise', 'moon', 'earth']
    if 'noise' in what: noise()
    if 'moon' in what: cracks_from_mask()
    if 'moon_old' in what: cracks('T_CrackMoon.png', 16, 260, 5)
    if 'earth' in what: cracks('T_CrackEarth.png', 34, 520, 9)
