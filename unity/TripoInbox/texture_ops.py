"""Pure-numpy texture operations shared by tripo_export.py (inside Blender) and pad_textures.py (plain Python)."""
import numpy as np


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _blur(weight, radius=2):
    """Box blur so the recolour mask has soft edges instead of per-pixel speckle on noisy JPEG texels."""
    out = weight.copy()
    for axis in (0, 1):
        acc = np.zeros_like(out)
        for d in range(-radius, radius + 1): acc += np.roll(out, d, axis)
        out = acc / (2 * radius + 1)
    return out


def advocate_dress(rgb):
    """Pakistani advocates' court dress on a float RGB image (0..1, H x W x 3): grey suit -> black coat,
    maroon tie -> black tie. Soft thresholds + a blurred mask, so skin, shirt and shading edges are left clean."""
    mx, mn = rgb.max(-1), rgb.min(-1); v = mx; s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]; delta = np.maximum(mx - mn, 1e-6)
    hue = np.where(mx == r, ((g - b) / delta) % 6, np.where(mx == g, (b - r) / delta + 2, (r - g) / delta + 4)) / 6.0
    coat = (1 - _smoothstep(.10, .22, s)) * (1 - _smoothstep(.40, .56, v))
    red = np.maximum(_smoothstep(.90, .94, hue), 1 - _smoothstep(.02, .05, hue))
    tie = red * _smoothstep(.30, .42, s) * (1 - _smoothstep(.36, .50, v))
    coat, tie = _blur(coat), _blur(tie)
    luminance = (rgb @ np.array([.299, .587, .114]))[..., None]
    darken = 1 - .58 * coat[..., None] - .65 * tie[..., None]
    desaturate = np.clip(.4 * coat + .88 * tie, 0, 1)[..., None]
    return np.clip((rgb * (1 - desaturate) + luminance * desaturate) * darken, 0, 1)
