"""Edge-pad (dilate) each Tripo character texture around that character's own UV islands.

The Tripo atlases pack islands edge to edge (several characters even share one atlas), so bilinear filtering and the
smaller mip levels pull neighbouring dark islands (hair, coats) into faces and hands: dark smudges along cheeks, brows
and fingers. Each <Role>Rigged texture is padded only around the islands its own mesh uses, so bleeding outward cannot
damage another character's copy.

  1. blender -b --python unity/TripoInbox/dump_uvs.py -- unity/Assets/Art/Characters <uv_dir>
  2. python unity/TripoInbox/pad_textures.py <uv_dir> [backup_dir]      (needs numpy, Pillow, SciPy)
Re-run both after tripo_export.py rewrites the textures.
"""
import os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw

CHARACTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Art", "Characters")
PADDING = 24  # px at 2048; mip level 4 still samples inside the padding


def coverage(triangles, size):
    mask = Image.new("L", size, 0); draw = ImageDraw.Draw(mask); w, h = size
    for tri in triangles:
        draw.polygon([(u * w, (1 - v) * h) for u, v in tri], fill=255, outline=255)
    return np.array(mask) > 0


def dilate(pixels, mask, steps):
    """Pixels within `steps` of an island take the colour of the nearest island texel (one distance-transform pass)."""
    from scipy.ndimage import distance_transform_edt
    distance, (iy, ix) = distance_transform_edt(~mask, return_indices=True)
    grow = (~mask) & (distance <= steps)
    out = pixels.copy(); out[grow] = pixels[iy[grow], ix[grow]]
    return out


def main(uv_dir, backup=None):
    for file in sorted(os.listdir(uv_dir)):
        role = os.path.splitext(file)[0]; triangles = np.load(os.path.join(uv_dir, file))
        for kind in ("BaseColor", "Normal"):
            path = os.path.join(CHARACTERS, role, "Textures", f"{role}Rigged_{kind}.png")
            if not os.path.exists(path): continue
            saved = os.path.join(backup, os.path.basename(path)) if backup else None
            if saved and not os.path.exists(saved): os.makedirs(backup, exist_ok=True); shutil.copy2(path, saved)  # first run keeps the original
            image = Image.open(path).convert("RGB"); pixels = np.array(image)
            mask = coverage(triangles, image.size)
            steps = max(1, round(PADDING * image.size[0] / 2048))
            Image.fromarray(dilate(pixels, mask, steps)).save(path)
            print(f"{role} {kind}: {image.size[0]}px, islands cover {mask.mean():.0%}, padded {steps}px")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
