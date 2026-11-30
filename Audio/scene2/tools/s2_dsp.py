# Small helpers for the sound of scene 2. The synthesis toolkit of scene 1 (Audio/scene1/tools/dsp.py) is used as it is;
# here are only the things scene 2 needs on top: seamless loops, WAV writing of short files, levels.
import os, sys, math, wave
import numpy as np
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'scene1', 'tools'))
from dsp import SR, F32, bp, lp, hp, reson, vnoise, db, pan2, read_wav          # noqa: F401  (scene 1 toolkit)


def write_wav(path, x, bits=24):
    """mono (n,) or stereo (n, 2) float -> PCM WAV; returns the peak"""
    x = np.asarray(x, dtype=np.float64); ch = 1 if x.ndim == 1 else x.shape[1]
    w = wave.open(path, 'wb'); w.setnchannels(ch); w.setsampwidth(bits // 8); w.setframerate(SR)
    if bits == 16: w.writeframes(np.clip(np.round(x * 32767.0), -32768, 32767).astype('<i2').tobytes())
    else:
        v = np.clip(np.round(x * 8388607.0), -8388608, 8388607).astype('<i4')
        w.writeframes(v.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
    w.close()
    return float(np.abs(x).max()) if x.size else 0.0


def rms_db(x):
    return 10.0 * math.log10(max(float(np.mean(np.asarray(x, dtype=np.float64) ** 2)), 1e-20))


def loopable(x, fade):
    """a seamless loop from a longer take: the tail of `fade` samples is cross-faded (equal power) into the head.
    x has n + fade samples (along axis 0) -> n samples."""
    n = len(x) - fade
    k = np.linspace(0.0, 1.0, fade)
    shape = (-1,) + (1,) * (x.ndim - 1)
    out = x[:n].astype(np.float64).copy()
    out[:fade] = out[:fade] * np.sin(k * math.pi / 2).reshape(shape) + x[n:].astype(np.float64) * np.cos(k * math.pi / 2).reshape(shape)
    return out


def seam(x):
    """how well a loop closes: the jump from the last sample to the first against the largest step inside the loop"""
    x = np.asarray(x, dtype=np.float64)
    step = np.abs(np.diff(x, axis=0)).max()
    return float(np.abs(x[0] - x[-1]).max() / max(step, 1e-12))


def noise(rng, n, color='white', ch=None):
    x = rng.standard_normal(n if ch is None else (n, ch))
    if color == 'pink':
        x = signal.lfilter([0.049922035, -0.095993537, 0.050612699, -0.004408786], [1.0, -2.494956002, 2.017265875, -0.522189400], x, axis=0) * 6.0
    elif color == 'brown':
        x = signal.lfilter([0.02], [1.0, -0.997], x, axis=0) * 3.5
    return x


def env_ar(n, a, r):
    """attack / release envelope over n samples (seconds)"""
    t = np.arange(n) / SR; d = n / SR
    return np.minimum(1.0, t / max(a, 1e-4)) * np.minimum(1.0, (d - t) / max(r, 1e-4))
