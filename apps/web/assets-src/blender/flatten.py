"""Tumpuk render di atas warna halaman dan simpan WebP. python flatten.py <dir> <dir-keluaran> [awalan]"""
import sys
from pathlib import Path

from PIL import Image

src, out = Path(sys.argv[1]), Path(sys.argv[2])
prefix = sys.argv[3] if len(sys.argv) > 3 else "hero-"
out.mkdir(parents=True, exist_ok=True)
for png in src.glob("*_beauty.png"):
    name = png.name.replace("_beauty.png", "")
    img = Image.open(png).convert("RGBA")
    page = Image.new("RGBA", img.size, (247, 248, 243, 255))
    page.alpha_composite(img)
    target = out / f"{prefix}{name}.webp"
    page.convert("RGB").save(target, "WEBP", quality=88, method=6)
    for kind in ("anchors", "points"):
        meta = src / f"{name}.{kind}.json"
        if meta.exists():
            (out / meta.name).write_text(meta.read_text())
    print(target.name, img.size, target.stat().st_size)
