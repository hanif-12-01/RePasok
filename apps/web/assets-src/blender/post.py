"""Turn the render.py passes into the landing WebP files (needs Pillow and numpy).

  python apps/web/assets-src/blender/post.py --in <scratch-dir> --out apps/web/public/landing [--preview]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageFilter

PAGE = (247, 248, 243)  # #F7F8F3
SHADOW = np.array([38, 62, 52], dtype=np.float32)  # soft green-grey instead of neutral black
BUDGET_KB = {"hero-desktop": 350, "hero-mobile": 250, "store-a-low": 200, "store-b-stocked": 200}

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--preview", action="store_true", help="also write composites on the page colour to --in")
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


anchors = {}
for name, budget in BUDGET_KB.items():
    beauty_path = os.path.join(args.src, name + "_beauty.png")
    if not os.path.exists(beauty_path):
        continue
    beauty = np.asarray(Image.open(beauty_path).convert("RGBA"), dtype=np.float32)
    cover = np.asarray(Image.open(os.path.join(args.src, name + "_mask.png")).convert("RGBA"),
                       dtype=np.float32)[..., 3] / 255.0
    rgb, alpha = beauty[..., :3], beauty[..., 3] / 255.0
    h, w = alpha.shape

    # shadow: drop the faint noise floor, soften, and fade out before the frame edge
    shade = np.clip((alpha - 0.03) / (1 - 0.03), 0, 1) * 0.72
    # keep the shadow hugging the model: fade it with distance from the geometry
    near = Image.fromarray((cover * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.035 * w))
    shade *= smoothstep(0.0, 0.42, np.asarray(near, dtype=np.float32) / 255.0)
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)).astype(np.float32)
    shade *= smoothstep(0, 0.035 * w, edge)

    out_alpha = cover + shade * (1 - cover)
    mix = smoothstep(0.0, 1.0, cover)[..., None]
    out_rgb = SHADOW * (1 - mix) + rgb * mix
    out_alpha = np.where(out_alpha < 1.5 / 255, 0, out_alpha)
    out = np.dstack([out_rgb, out_alpha * 255]).round().clip(0, 255).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")

    dest = os.path.join(args.out, name + ".webp")
    for quality in (92, 88, 84, 80, 75, 70):
        img.save(dest, "WEBP", quality=quality, alpha_quality=95, method=6)
        if os.path.getsize(dest) <= budget * 1000:
            break
    print(f"{name}: {img.size[0]}x{img.size[1]} q={quality} {os.path.getsize(dest)} bytes")

    if args.preview:
        bg = Image.new("RGBA", img.size, PAGE + (255,))
        bg.alpha_composite(Image.open(dest).convert("RGBA"))
        bg.convert("RGB").save(os.path.join(args.src, name + "_preview.png"))

    frag = os.path.join(args.src, name + ".anchors.json")
    if os.path.exists(frag):
        with open(frag) as fh:
            anchors[name.split("-", 1)[1]] = json.load(fh)

if anchors:
    path = os.path.join(args.out, "anchors.json")
    merged = {}
    if os.path.exists(path):
        with open(path) as fh:
            merged = json.load(fh)
    merged.update(anchors)
    with open(path, "w", newline="\n") as fh:
        json.dump({k: merged[k] for k in ("desktop", "mobile") if k in merged}, fh, indent=2)
        fh.write("\n")
