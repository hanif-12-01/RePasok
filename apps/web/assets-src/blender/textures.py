"""Siapkan tekstur panggung realistis dari unduhan mentah (lihat docs/landing-aset.md).

  python apps/web/assets-src/blender/textures.py <folder-aset>

Membaca <folder-aset>/tex/*_{diff,nor}.jpg (Poly Haven, CC0) dan menulis <folder-aset>/siap/*.
Papan nama dan kain terpal digambar di sini.
"""
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(sys.argv[1])
OUT = os.path.join(ROOT, "siap")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def load(name, size):
    return Image.open(os.path.join(ROOT, "tex", name + ".jpg")).convert("RGB").resize((size, size), Image.LANCZOS)


def save(name, array):
    Image.fromarray(np.clip(array, 0, 255).astype("uint8")).save(os.path.join(OUT, name + ".png"))


def tint(source, color, contrast=1.0, size=1024, keep=0.0):
    """Warnai ulang: pola terang-gelap foto dipertahankan, rata-ratanya digeser ke `color`."""
    a = np.asarray(load(source + "_diff", size)).astype(float)
    lum = a.mean(axis=2, keepdims=True)
    detail = 1 + (lum / lum.mean() - 1) * contrast
    hue = a / np.maximum(lum, 1)
    hue = hue / hue.mean(axis=(0, 1)) * keep + (1 - keep)
    return detail * hue * np.array(color, float)


def normal(name, source, size=512):
    load(source + "_nor", size).save(os.path.join(OUT, name + "_n.png"))


# nama: (sumber, warna rata-rata, kontras, ukuran, sisa variasi warna)
SURFACES = {
    "aspal": ("asphalt_02", (92, 93, 92), 0.9, 1024, 1),
    "paving": ("interlocking_concrete_pavers", (148, 142, 132), 0.8, 1024, 1),
    "beton": ("concrete_floor_worn_001", (158, 154, 145), 1.6, 1024, 1),
    "lantai": ("large_floor_tiles_02", (188, 185, 176), 0.8, 512, 1),
    "tanah": ("brown_mud_02", (104, 84, 66), 1.0, 512, 1),
    "rumput": ("leafy_grass", (104, 118, 62), 1.1, 1024, 1),
    "dinding_a": ("painted_plaster_wall", (214, 224, 209), 1.3, 512, 1),
    "dinding_b": ("painted_plaster_wall", (228, 217, 194), 1.3, 512, 1),
    "dinding_c": ("painted_plaster_wall", (222, 218, 210), 1.3, 512, 1),
    "seng_a": ("corrugated_iron_03", (150, 156, 154), 2.0, 1024, 1),
    "seng_b": ("corrugated_iron_02", (122, 116, 108), 1.0, 512, 1),
    "atap_gudang": ("corrugated_iron_03", (168, 174, 172), 1.8, 1024, 1),
    "panel_gudang": ("box_profile_metal_sheet", (52, 92, 76), 0.9, 1024, 0.3),
    "rolling": ("painted_metal_shutter", (176, 180, 180), 1.0, 512, 1),
    "kayu": ("plywood", (176, 142, 100), 1.0, 512, 1),
}
for key, (source, color, contrast, size, keep) in SURFACES.items():
    save(key, tint(source, color, contrast, size, keep))
    normal(key, source)


def grime(h, w, strength=0.16):
    """Noda halus besar dan aliran air vertikal, supaya cat dan kain tidak tampak baru dicetak."""
    blobs = Image.fromarray((rng.random((max(h // 24, 2), max(w // 24, 2))) * 255).astype("uint8")).resize((w, h), Image.BICUBIC)
    drip = Image.fromarray((rng.random((3, max(w // 5, 2))) * 255).astype("uint8")).resize((w, h), Image.BICUBIC)
    fine = rng.random((h, w))
    mix = 0.5 * np.asarray(blobs) / 255 + 0.35 * np.asarray(drip) / 255 + 0.15 * fine
    return 1 - strength * mix[..., None]


def cloth(name, colors):
    size, stripes = 512, 4
    a = np.zeros((size, size, 3))
    for i in range(stripes):
        a[:, i * size // stripes:(i + 1) * size // stripes] = colors[i % len(colors)]
    y, x = np.mgrid[0:size, 0:size]
    weave = 1 + 0.035 * np.sin(x * np.pi / 2)[..., None] + 0.035 * np.sin(y * np.pi / 2)[..., None]
    save(name, a * weave * grime(size, size, 0.3))


cloth("terpal_a", [(112, 178, 146), (226, 224, 208)])
cloth("terpal_b", [(38, 78, 62), (38, 78, 62)])
cloth("terpal_c", [(58, 62, 62), (222, 219, 206)])


def font(size, bold=True):
    for path in ("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",):
        return ImageFont.truetype(path, size)


def sign(name, size, back, ink, title, line):
    w, h = size
    im = Image.new("RGB", size, back)
    d = ImageDraw.Draw(im)
    d.rectangle((10, 10, w - 11, h - 11), outline=ink, width=4)
    d.text((w / 2, h * (0.42 if line else 0.5)), title, font=font(int(h * (0.5 if line else 0.56))), fill=ink, anchor="mm")
    if line:
        d.text((w / 2, h * 0.79), line, font=font(int(h * 0.17), False), fill=ink, anchor="mm")
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    save(name, np.asarray(im).astype(float) * grime(h, w, 0.22))


sign("papan_a", (1024, 176), (38, 104, 78), (244, 240, 222), "TOKO A", "Sembako  ·  Minuman  ·  Kebutuhan harian")
sign("papan_b", (1024, 176), (238, 230, 208), (34, 66, 54), "TOKO B", "Grosir dan eceran")
sign("papan_c", (1024, 176), (52, 58, 58), (240, 234, 214), "TOKO C", "Kelontong keluarga")
sign("papan_gudang", (1024, 128), (240, 237, 226), (30, 70, 56), "GUDANG DISTRIBUTOR", None)


def glb_image(model, index):
    """Gambar ke-`index` di dalam GLB."""
    data = open(os.path.join(ROOT, "model", model + ".glb"), "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    start = 28 + size + view.get("byteOffset", 0)
    return Image.open(io.BytesIO(data[start:start + view["byteLength"]])).convert("RGB")


# daun: latar hitam foto menjadi transparan, warna tepinya diisi hijau supaya tidak bergaris gelap
leaf = np.asarray(glb_image("mango", 3).resize((512, 512), Image.LANCZOS)).astype(float)
cover = np.clip((leaf.max(axis=2) - 14) / 26, 0, 1)
fill = np.where(cover[..., None] > 0.9, leaf, np.array([70, 104, 30.0]))
save("daun", np.dstack([np.clip(fill * 0.82, 0, 255), cover * 255]))
# kardus: dicerahkan, tulisan merek pada model aslinya dihapus
box = np.asarray(glb_image("box", 0)).astype(float).copy()
for x0, x1, y0, y1 in ((122, 164, 48, 68), (284, 326, 48, 68), (0, 44, 68, 88), (158, 200, 68, 88), (204, 244, 184, 204),
                       (330, 368, 184, 204), (0, 44, 202, 222), (110, 152, 202, 222)):
    a, b, c, d = (round(v * 1024 / 368) for v in (x0, x1, y0, y1))
    b = min(b, 1023)
    box[c:d, a:b] = np.median(box[c:d, a:b], axis=(0, 1)) * (1 + 0.03 * rng.standard_normal((d - c, b - a, 1)))
save("kardus", box * np.array([1.58, 1.62, 1.64]))
# WebP tidak mengenal gambar satu kanal; sebagian tekstur model Poly Haven memakainya
for folder, _, files in os.walk(os.path.join(ROOT, "ph")):
    for file in files:
        if file.lower().endswith((".jpg", ".png")):
            path = os.path.join(folder, file)
            with Image.open(path) as image:
                gray = image.convert("RGB") if image.mode in ("L", "I", "I;16", "1") else None
            if gray:
                gray.save(path)
print("tekstur siap:", len(os.listdir(OUT)))
