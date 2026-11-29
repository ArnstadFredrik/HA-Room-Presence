"""Lag Room Presence brand-bilder fra MDI home-lightbulb-on-variant.

Pure-Python SVG-path-rasterizer (even-odd scanline) - ingen cairo.
Samme oppskrift som room_climate sin gen_brand_mdi.py, parameterisert.
Kjores i HA-containeren: docker exec -i room-climate-dev-ha python3 - < dev/gen_brand.py
"""
import json, os, subprocess, sys

from PIL import Image, ImageDraw

ICON_NAME = "home-lightbulb"
OUT_DIR = "/config/custom_components/room_presence/brand"

# 1) hent path fra HAs bundlede MDI-sprite
out = subprocess.run(
    ["grep", "-rl", f'"{ICON_NAME}"',
     "/usr/local/lib/python3.14/site-packages/hass_frontend/static/mdi/"],
    capture_output=True, text=True,
).stdout.split()
path = None
for f in out:
    if not f.endswith(".json"):
        continue
    try:
        data = json.load(open(f))
    except Exception:
        continue
    if isinstance(data, dict) and ICON_NAME in data:
        path = data[ICON_NAME]
        break
assert path, f"fant ikke {ICON_NAME}"

import re

def flatten(d):
    """Returner liste av subpath-polygoner."""
    parts = re.findall(r"[MmLlHhVvCcSsZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    idx = 0
    cx = cy = 0.0
    sx = sy = 0.0
    polys = []
    cur = []
    last_c2 = None

    def num():
        nonlocal idx
        v = float(parts[idx]); idx += 1
        return v

    def cmd_ch():
        nonlocal idx
        if idx < len(parts) and parts[idx].isalpha():
            c = parts[idx]; idx += 1
            return c
        return None

    c = None
    while idx < len(parts):
        c = cmd_ch() or c
        if c in ("M", "m"):
            x, y = num(), num()
            if c == "m":
                x += cx; y += cy
            if cur:
                polys.append(cur)
            cur = [(x, y)]
            cx, cy, sx, sy = x, y, x, y
            c = "L" if c == "M" else "l"
        elif c in ("L", "l"):
            x, y = num(), num()
            if c == "l":
                x += cx; y += cy
            cur.append((x, y)); cx, cy = x, y
        elif c in ("H", "h"):
            x = num()
            if c == "h":
                x += cx
            cur.append((x, cy)); cx = x
        elif c in ("V", "v"):
            y = num()
            if c == "v":
                y += cy
            cur.append((cx, y)); cy = y
        elif c in ("C", "c"):
            x1, y1, x2, y2, x, y = (num() for _ in range(6))
            if c == "c":
                x1 += cx; y1 += cy; x2 += cx; y2 += cy; x += cx; y += cy
            STEPS = 24
            for s in range(1, STEPS + 1):
                t = s / STEPS; mt = 1 - t
                bx = mt**3*cx + 3*mt**2*t*x1 + 3*mt*t**2*x2 + t**3*x
                by = mt**3*cy + 3*mt**2*t*y1 + 3*mt*t**2*y2 + t**3*y
                cur.append((bx, by))
            last_c2 = (x2, y2); cx, cy = x, y
        elif c in ("S", "s"):
            x2, y2, x, y = (num() for _ in range(4))
            if c == "s":
                x2 += cx; y2 += cy; x += cx; y += cy
            x1, y1 = (2*cx - last_c2[0], 2*cy - last_c2[1]) if last_c2 else (cx, cy)
            STEPS = 24
            for s in range(1, STEPS + 1):
                t = s / STEPS; mt = 1 - t
                bx = mt**3*cx + 3*mt**2*t*x1 + 3*mt*t**2*x2 + t**3*x
                by = mt**3*cy + 3*mt**2*t*y1 + 3*mt*t**2*y2 + t**3*y
                cur.append((bx, by))
            last_c2 = (x2, y2); cx, cy = x, y
        elif c in ("Z", "z"):
            if cur:
                cur.append((sx, sy)); polys.append(cur); cur = []
            cx, cy = sx, sy
            c = None
    if cur:
        polys.append(cur)
    return polys

polys = flatten(path)
print(f"{len(polys)} subpath(er)")

# 2) even-odd scanline-rasterizer med 2x supersampling
SIZE = 512
SS = 2
scale = 15.0
off = (SIZE - 24 * scale) / 2
W = H = SIZE * SS

def to_px(pt):
    return ((pt[0] * scale + off) * SS, (pt[1] * scale + off) * SS)

mask = Image.new("1", (W, H), 0)
px = mask.load()
segs = []
for poly in polys:
    pp = [to_px(p) for p in poly]
    for a, b in zip(pp, pp[1:] + pp[:1]):
        if a[1] != b[1]:
            segs.append((a, b))

for yy in range(H):
    y = yy + 0.5
    xs = sorted(
        a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
        for a, b in segs if (a[1] <= y < b[1]) or (b[1] <= y < a[1])
    )
    for i in range(0, len(xs) - 1, 2):
        x0, x1 = int(xs[i] + 0.5), int(xs[i + 1] + 0.5)
        if x1 > x0:
            for xx in range(max(0, x0), min(W, x1)):
                px[xx, yy] = 1

# 3) badge + ikon
BLUE = (30, 90, 158, 255)
badge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(badge)
d.rounded_rectangle([0, 0, W - 1, H - 1], radius=W // 5, fill=BLUE)
white = Image.new("RGBA", (W, H), (255, 255, 255, 255))
badge.paste(white, (0, 0), mask)
final = badge.resize((SIZE, SIZE), Image.LANCZOS)

os.makedirs(OUT_DIR, exist_ok=True)
final.save(f"{OUT_DIR}/icon.png")
final.resize((1024, 1024), Image.LANCZOS).save(f"{OUT_DIR}/icon@2x.png")
bg = Image.new("RGBA", final.size, BLUE)
bg.alpha_composite(final)
bg.save(f"{OUT_DIR}/logo.png")
bg.resize((1024, 1024), Image.LANCZOS).save(f"{OUT_DIR}/logo@2x.png")
print("brand-bilder oppdatert (MDI " + ICON_NAME + ") -> " + OUT_DIR)
