"""Punjab Police court escort: black shirt and cap, khaki trousers (traditional uniform; restored in 2019).

Run after tripo_export.py (it rewrites the textures):
  blender -b --python police_uv.py      -> police_lower.json (UV polygons of the legs, arms excluded)
  python police_uniform.py <police_lower.json>
Only navy uniform cloth is recoloured; the badge, belt, skin and shoes are untouched.
"""
import colorsys, json, sys
from PIL import Image, ImageDraw

TEXTURE = r"D:\fyp\unity\Assets\Art\Characters\PoliceOfficer\Textures\PoliceOfficerRigged_BaseColor.png"
KHAKI_HUE, KHAKI_SAT = 0.11, 0.38

lower = json.load(open(sys.argv[1]))["polys"]
image = Image.open(TEXTURE).convert("RGB"); w, h = image.size
mask = Image.new("L", (w, h), 0); draw = ImageDraw.Draw(mask)
for poly in lower: draw.polygon([(u * w, (1 - v) * h) for u, v in poly], fill=255)
px, mk = image.load(), mask.load(); shirt = trousers = 0
for y in range(h):
    for x in range(w):
        r, g, b = px[x, y]; hue, sat, val = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if not (0.52 < hue < 0.75 and sat > 0.12 and val < 0.6): continue
        if mk[x, y]: rgb = colorsys.hsv_to_rgb(KHAKI_HUE, KHAKI_SAT, min(1, 0.28 + val * 1.35)); trousers += 1
        else: rgb = colorsys.hsv_to_rgb(hue, sat * 0.15, val * 0.45); shirt += 1
        px[x, y] = tuple(int(c * 255) for c in rgb)
image.save(TEXTURE)
print("shirt/cap px", shirt, "trouser px", trousers)
