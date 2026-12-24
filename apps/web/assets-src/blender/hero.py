"""Hero baru RePasok: dua warung tampak depan (rak A menipis, rak B penuh), gudang di belakang.

Tanpa teks di dalam gambar; label dan jadwal dibuat di HTML memakai titik dari anchors.
  blender --background --factory-startup --python apps/web/assets-src/blender/hero.py -- \
      --out <dir> [--shot desktop,mobile] [--scale 0.4] [--samples 24]
Lalu `python flatten.py <dir>` menumpuk hasil di atas warna halaman. Tanpa aset pihak ketiga.
"""
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import render as r  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ARGS = r.ARGS
r.PALETTE.update({"walk": "#DCE0D6", "plot": "#E8EBE2", "road": "#97A19B", "asphalt_mark": "#F4F5EF",
                  "interior_a": "#E9E2D3", "interior_b": "#D9E6DD", "red": "#B74945"})

BG = "#F7F8F3"
SW, SD, SH = r.SW, r.SD, r.SH
FLOOR = r.FLOOR
box, cyl, group = r.box, r.cyl, r.group


# ---------------------------------------------------------------- ground that melts into the page
def faded(key, centre, radii, start=1.0, end=1.45):
    """Material that turns into the flat page colour away from the scene."""
    name = key + "_fade"
    if name in r.MATS:
        return name
    r.PALETTE[name] = r.PALETTE[key]
    m = r.mat(name)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    pos = nt.nodes.new("ShaderNodeNewGeometry")
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (centre[0], centre[1], 0.0)
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = (1 / radii[0], 1 / radii[1], 0.0)
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value = start
    ramp.inputs["From Max"].default_value = end
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = r.rgba(BG)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pos.outputs["Position"], sub.inputs[0])
    nt.links.new(sub.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], ln.inputs[0])
    nt.links.new(ln.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return name


def slab(x0, x1, y0, y1, z0, z1, m, bevel=0.02):
    return box((x0 + x1) / 2, (y0 + y1) / 2, z0, x1 - x0, y1 - y0, z1 - z0, m, bevel)


def ground(centre, radii, road_y):
    fm = lambda key: faded(key, centre, radii)  # noqa: E731
    y0, y1 = road_y
    slab(-40, 50, y1, 60, -0.3, -0.02, fm("walk"), 0.0)
    slab(-40, 50, -40, y0, -0.3, -0.02, fm("walk"), 0.0)
    slab(-40, 50, y0, y1, -0.3, -0.09, fm("road"), 0.0)
    slab(-40, 50, y1, y1 + 0.16, -0.09, 0.03, fm("curb"))
    slab(-40, 50, y0 - 0.16, y0, -0.09, 0.03, fm("curb"))
    # ubin trotoar di depan warung
    step = 1.15
    x = -14.0
    while x < 24:
        y = y1 + 0.16
        while y < y1 + 0.16 + 3 * step:
            slab(x + 0.012, x + step - 0.012, y + 0.012, y + step - 0.012, -0.05, 0.0, fm("plot"), 0.006)
            y += step
        x += step
    x = -20.0
    while x < 30:
        slab(x, x + 0.9, (y0 + y1) / 2 - 0.05, (y0 + y1) / 2 + 0.05, -0.09, -0.082, fm("asphalt_mark"), 0.002)
        x += 1.9


# ---------------------------------------------------------------- shop with shelves you can read
LEVELS = (0.16, 1.02, 1.88)


def rack(length, depth, height, stock, seed, keep=()):
    """Rak sepanjang X lokal, terbuka ke -Y. stock: 'full' atau 'low' (hanya slot di `keep`)."""
    rnd = random.Random(seed)
    for x in (-length / 2, -length / 6, length / 6, length / 2):
        box(x, depth / 2 - 0.03, 0, 0.05, 0.05, height, "charcoal", bevel=0.008)
    for x in (-length / 2, length / 2):
        box(x, -depth / 2 + 0.03, 0, 0.05, 0.05, height, "charcoal", bevel=0.008)
    cols = max(2, round(length / 0.66))
    cw = length / cols
    for li, z in enumerate(LEVELS):
        box(0, 0, z, length + 0.06, depth, 0.06, "wood", bevel=0.012)
        box(0, -depth / 2 - 0.006, z - 0.006, length + 0.07, 0.025, 0.072, "ivory", bevel=0.004)
        for c in range(cols):
            x = -length / 2 + cw * (c + 0.5)
            if stock == "low" and (li, c) not in keep:
                continue
            w = cw * rnd.uniform(0.82, 0.9)
            h = rnd.choice((0.5, 0.56, 0.64))
            shade = rnd.randint(0, 1)
            if stock == "full" and rnd.random() < 0.45:
                h = 0.38
                r.carton(x, -0.02, z + 0.06 + h, w * 0.88, depth * 0.78, 0.32, rnd.uniform(-0.05, 0.05), 1 - shade)
            r.carton(x, rnd.uniform(-0.04, 0.0), z + 0.06, w, depth * 0.86, h, rnd.uniform(-0.03, 0.03), shade)


def awning(accent, stripe, depth=0.55):
    y0, y1 = -SD / 2 - 0.02, -SD / 2 - depth
    z0, z1 = 3.14, 2.98
    w = SW + 0.16
    n = 11
    sw = w / n
    for i in range(n):
        m = accent if stripe is None or i % 2 == 0 else stripe
        x0 = -w / 2 + i * sw
        r.extrude_x([(y0, z0), (y1, z1), (y1, z1 - 0.055), (y0, z0 - 0.055)], x0 + 0.002, x0 + sw - 0.002, m, 0.008)
        box(x0 + sw / 2, y1 - 0.005, z1 - 0.12, sw - 0.012, 0.03, 0.08, m, bevel=0.006)
        o = cyl((x0 + sw / 2, y1 - 0.005, z1 - 0.12), sw / 2 - 0.008, 0.029, m, axis="y", n=24, bevel=0.005)
        o.scale = (1, 0.5, 1)


def light(name, loc, energy, color, size=(3.4, 0.6), tilt=42):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    d.energy, d.color = energy, color
    o = bpy.data.objects.new(name, d)
    r.link(o)
    o.location = loc
    o.rotation_euler = (math.radians(tilt), 0, 0)


MID_BACK = {(0, i) for i in range(6)} | {(1, i) for i in range(4)} | {(2, 1), (2, 2)}
MID_SIDE = {(0, 0), (0, 1), (1, 0)}


def shop(kind, stock=None):
    """kind: 'A' (menipis), 'B' (penuh), 'C' (sedang). stock: None (bawaan) atau 'mid'."""
    accent = {"A": "mint", "B": "forest", "C": "charcoal"}[kind]
    hw, hd, t = SW / 2, SD / 2, 0.18
    inner = "interior_a" if kind == "A" else "interior_b"
    box(0, 0, 0, SW + 0.14, SD + 0.14, FLOOR, "floor")
    box(0, -hd - 0.24, 0, SW - 0.4, 0.34, FLOOR * 0.55, "curb", bevel=0.015)
    box(0, hd - t / 2, FLOOR, SW, t, SH - FLOOR, "ivory")
    box(0, hd - t - 0.006, FLOOR, SW - 2 * t, 0.012, 3.0, inner, bevel=0.002)
    box(-hw + t / 2, -t / 2, FLOOR, t, SD - t, SH - FLOOR, "ivory")
    box(-hw + t + 0.006, -t / 2, FLOOR, 0.012, SD - 2 * t, 3.0, inner, bevel=0.002)
    # sisi kanan terbuka: meja pendek di belakang dan tiang
    box(hw - t / 2, 0.55, FLOOR, t, SD / 2 - 0.3, 0.55, "ivory")
    box(hw - t / 2 + 0.03, 0.55, FLOOR + 0.55, t + 0.14, SD / 2 - 0.26, 0.07, "wood")
    for x in (-hw + 0.1, hw - 0.1):
        box(x, -hd + 0.1, FLOOR, 0.2, 0.2, 2.95 - FLOOR, "ivory")
    box(t / 2, -hd + 0.1, 2.95, SW - t, 0.2, SH - 2.97, "ivory")
    box(hw - 0.1, 0, 2.95, 0.2, SD - 2 * t, SH - 2.97, "ivory")
    cyl((0, -hd + 0.28, 2.85), 0.11, SW - 0.45, "steel", axis="x", n=20)
    box(0, -hd - 0.035, 3.15, SW * 0.66, 0.08, 0.36, accent, bevel=0.025)
    for x0, x1 in ((-hw, -hw + t), (hw - t, hw)):
        r.extrude_x([(-hd, SH - 0.02), (hd, SH - 0.02), (hd, SH + 0.46)], x0, x1, "ivory", 0.012)
    box(0, hd - t / 2, SH - 0.02, SW - 2 * t, t, 0.45, "ivory", bevel=0.012)
    yf, yb = -hd - 0.14, hd + 0.2
    zf, zb = SH - 0.01, SH + 0.53
    r.extrude_x([(yf, zf), (yb, zb), (yb, zb + 0.08), (yf, zf + 0.08)], -hw - 0.16, hw + 0.16, "roof", 0.015)
    length = math.hypot(yb - yf, zb - zf)
    ang = math.atan2(zb - zf, yb - yf)
    for i in range(17):
        x = -hw - 0.05 + i * (SW + 0.1) / 16
        o = cyl((x, (yf + yb) / 2, (zf + zb) / 2 + 0.082), 0.042, length - 0.02, "roof", axis="y", n=12)
        o.rotation_euler = (math.pi / 2 + ang, 0, 0)
    for x in (-hw - 0.17, hw + 0.17):
        r.extrude_x([(yf - 0.01, zf - 0.04), (yb, zb - 0.04), (yb, zb + 0.14), (yf - 0.01, zf + 0.14)],
                    x - 0.035, x + 0.035, accent, 0.012)
    box(0, yf - 0.02, zf - 0.04, SW + 0.4, 0.07, 0.18, accent, bevel=0.012)
    awning(accent, "ivory" if kind == "C" else None)

    warm = (1.0, 0.86, 0.66) if kind == "A" else (1.0, 0.92, 0.8)
    light("shoplight", (0.2, -0.95, 2.82), 42.0 if kind == "A" else 55.0, warm)

    mode = stock or ("low" if kind == "A" else "full")
    back_keep = MID_BACK if mode == "mid" else {(0, 0), (1, 4), (1, 5), (2, 1)}
    side_keep = MID_SIDE if mode == "mid" else {(0, 1)}
    shelf = "full" if mode == "full" else "low"
    with group("back_shelf", (0.12, hd - t - 0.36, FLOOR)):
        rack(3.95, 0.66, 2.62, shelf, 7 + ord(kind), keep=back_keep)
    with group("side_shelf", (-hw + t + 0.33, -0.32, FLOOR), 90):
        rack(1.45, 0.6, 2.62, shelf, 29 + ord(kind), keep=side_keep)

    if mode == "mid":  # sesudah kiriman: tidak ada peti kosong, tidak ada tumpukan di trotoar
        r.pot(-hw - 0.05, -hd - 0.5, 0, 1.0, 0)
    elif kind == "A":
        for i in range(3):  # peti kosong menunggu kiriman
            r.crate(1.15, -0.55, FLOOR + i * 0.235, "leaf2")
        r.gas_cylinder(1.95, -hd - 0.45, 0)
        r.gas_cylinder(2.3, -hd - 0.5, 0)
        r.pot(-hw - 0.05, -hd - 0.5, 0, 1.0, 0)
    elif kind == "B":
        rnd = random.Random(4)
        # stok meluber: tumpukan di lantai toko dan di trotoar
        for ix, iz in ((0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (0, 2)):
            r.carton(0.45 + ix * 0.6, -0.55, FLOOR + iz * 0.46, 0.55, 0.5, 0.44, rnd.uniform(-0.06, 0.06), (ix + iz) % 2)
        r.pallet(2.35, -hd - 0.55, 0.0, 1.15, 0.85)
        for ix, iz in ((-1, 0), (1, 0), (-1, 1), (1, 1), (-1, 2)):
            r.carton(2.35 + ix * 0.28, -hd - 0.55, 0.13 + iz * 0.4, 0.52, 0.62, 0.39, rnd.uniform(-0.07, 0.07), iz % 2)
        r.gallon(-hw + 0.05, -hd - 0.5, 0)
        r.gallon(-hw + 0.45, -hd - 0.55, 0)
    else:
        r.crate(0.95, -0.55, FLOOR, "forest_hi")
        r.gallon(-hw + 0.0, -hd - 0.45, 0)


# ---------------------------------------------------------------- shots
SHOTS = {
    "desktop": dict(
        res=(2400, 1500), lens=85, az=17, el=20, target=(3.6, 0.0, 2.15), width=21.0, shift=(-0.205, 0.045),
        pos={"A": (0.0, 0.0), "B": (5.6, 0.15), "C": (-0.9, 10.8)}, warehouse=(4.8, 13.6),
        fade=((4.4, 3.0), (9.0, 14.5)), road=(-6.0, -3.15),
        vans=(("forest", "ivory", (-3.9, -3.95), 0), ("ivory", "forest", (0.7, 6.4), -65)),
        cards={"A": (0.6, -4.7), "B": (5.9, -5.0), "swap": (3.2, -4.8)},
    ),
    "mobile": dict(
        res=(1080, 1350), lens=105, az=15, el=29, target=(0.35, 3.4, 2.5), width=9.9, shift=(0.0, 0.0),
        pos={"A": (0.0, 0.0), "B": (1.9, 8.4), "C": (-6.9, 15.0)}, warehouse=(-0.2, 21.0),
        fade=((0.5, 6.0), (8.5, 17.0)), road=(-5.6, -3.0),
        vans=(("ivory", "forest", (-2.0, 8.4), -60),),
        cards={"A": (0.9, -2.9), "B": (2.0, 6.0), "swap": (-1.4, 4.2)},
    ),
}


def build(cfg):
    ground(*cfg["fade"], cfg["road"])
    with group("warehouse", (*cfg["warehouse"], 0.0), scale=1.05):
        r.warehouse()
    for k in "ABC":
        with group("shop_" + k, (*cfg["pos"][k], 0.0)):
            shop(k, cfg.get("stock", {}).get(k))
    for body, top, (x, y), rot in cfg["vans"]:
        with group("van", (x, y, -0.09), rot):
            r.van(body, top)
    wx, wy = cfg["warehouse"]
    r.pallet_stack(wx - 5.3, wy - 2.6, 0.0, 2, 3)
    with group("forklift", (wx + 1.4, wy - 3.9, 0.0), 200):
        r.forklift()
    ax, ay = cfg["pos"]["A"]
    bx, by = cfg["pos"]["B"]
    r.tree(bx + 4.0, by + 1.3, 0.0, 1.15)
    r.tree(wx + 5.8, wy - 1.0, 0.0, 1.0)
    r.tree(wx - 6.6, wy + 0.5, 0.0, 0.85)
    r.tree(ax - 3.4, ay + 5.6, 0.0, 0.8)
    r.pot(ax + 2.75, ay + 0.9, 0.0, 0.9, 1)
    r.pot(bx - 2.75, by + 0.9, 0.0, 0.9, 0)


def setup(res, samples):
    r.setup_scene(res, samples)
    sc = bpy.context.scene
    bpy.data.objects.remove(sc.objects["catcher"])  # tanahnya sendiri yang menerima bayangan
    for name in ("key", "fill", "rim"):
        bpy.data.objects.remove(sc.objects[name])
    r.add_light("key", "SUN", (-0.5, -0.55, 0.62), 2.6, (1.0, 0.9, 0.76), size=9)
    r.add_light("fill", "AREA", (0.8, -0.45, 0.4), 1900.0, (0.85, 0.92, 1.0), size=18, dist=32)
    r.add_light("rim", "AREA", (0.3, 0.75, 0.6), 2200.0, (1.0, 0.95, 0.88), size=10, dist=34)
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Strength"].default_value = 0.62


def camera(cfg, res):
    sc = bpy.context.scene
    cam = bpy.data.cameras.new("cam")
    cam.lens = cfg["lens"]
    cam.sensor_width = 36
    cam.sensor_fit = "HORIZONTAL"
    cam.shift_x, cam.shift_y = cfg["shift"]
    cam.clip_end = 500
    fov = 2 * math.atan(18 / cfg["lens"])
    dist = cfg["width"] / (2 * math.tan(fov / 2))
    rot = Matrix.Rotation(math.radians(cfg["az"]), 4, "Z") @ Matrix.Rotation(math.radians(90 - cfg["el"]), 4, "X")
    o = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(Vector(cfg["target"]) + rot @ Vector((0, 0, dist))) @ rot
    sc.camera = o
    bpy.context.view_layer.update()
    return o


def anchors(cfg, cam):
    """Pecahan bingkai (x dari kiri, y dari atas) untuk label dan kartu HTML."""
    sc = bpy.context.scene

    def at(x, y, z):
        p = world_to_camera_view(sc, cam, Vector((x, y, z)))
        return {"x": round(p.x, 4), "y": round(1 - p.y, 4)}

    out = {}
    for k in "AB":
        x, y = cfg["pos"][k]
        out["roof" + k] = at(x, y - SD / 2, SH + 0.55)
        cx, cy = cfg["cards"][k]
        out["card" + k] = at(cx, cy, 0.0)
    cx, cy = cfg["pos"]["C"]
    out["roofC"] = at(cx, cy - SD / 2, SH + 0.55)
    out["swap"] = at(*cfg["cards"]["swap"], 0.0)
    wx, wy = cfg["warehouse"]
    out["warehouse"] = at(wx, wy - 2.4, 4.7)
    return out


def shot(name):
    cfg = SHOTS[name]
    r.reset()
    res = tuple(int(round(v * ARGS.scale)) for v in cfg["res"])
    setup(res, ARGS.samples)
    build(cfg)
    cam = camera(cfg, res)
    with open(os.path.join(ARGS.out, name + ".anchors.json"), "w") as fh:
        json.dump(anchors(cfg, cam), fh, indent=2)
    bpy.context.scene.render.filepath = os.path.join(ARGS.out, name + "_beauty.png")
    bpy.ops.render.render(write_still=True)
    print("DONE", name)


if __name__ == "__main__":
    os.makedirs(ARGS.out, exist_ok=True)
    for n in (SHOTS if ARGS.shot == "all" else ARGS.shot.split(",")):
        shot(n)
