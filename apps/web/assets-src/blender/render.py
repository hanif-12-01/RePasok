"""RePasok landing stills: one procedural miniature world, several cameras.

Run (from the repository root):
  blender --background --factory-startup --python apps/web/assets-src/blender/render.py -- \
      --out <scratch-dir> [--shot all] [--scale 1.0] [--samples 128]
Then run post.py on the same scratch dir. No external assets are used.
"""
import argparse
import json
import math
import os
import random
import sys

import bpy
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- arguments
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--shot", default="all")
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--anchors-only", action="store_true", help="recompute label anchors without rendering")
ARGS = ap.parse_known_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])[0]

# ---------------------------------------------------------------- materials
PALETTE = {
    # lit faces pick up sky and sheen: the albedo sits below #153F35 so the render reads close to it
    "forest": "#0C382C",
    "forest_hi": "#174B3D",
    "ivory": "#F2F3EC",
    "charcoal": "#212B28",
    "mint": "#9DCDB6",
    "amber": "#B76C21",
    "plinth": "#D3D7CC",
    "plot": "#E3E6DD",
    "walk": "#D6DAD0",
    "curb": "#EDEFE8",
    "road": "#7F8983",
    "mark": "#F2F3EC",
    "apron": "#C9CEC4",
    "interior": "#D5E0D8",
    "floor": "#BFC4BA",
    "roof": "#8E9B94",
    "steel": "#C4CBC5",
    "slat": "#AEB9B1",
    "kraft": "#B69370",
    "kraft2": "#A88463",
    "tape": "#D9C9AC",
    "wood": "#A88F73",
    "link": "#74C3A2",
    "leaf": "#4F7F68",
    "leaf2": "#7FAE96",
    "terra": "#C9B8A4",
    "glass": "#2C4A45",
    "tyre": "#252B29",
    "gallon": "#A9D6D2",
    "lamp": "#FFF4DA",
}
ROUGH = {"glass": 0.12, "gallon": 0.2, "steel": 0.45, "tyre": 0.85, "forest": 0.6, "forest_hi": 0.6}
NOISY = {"plot", "walk", "road", "plinth", "apron", "floor"}


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(hexstr):
    h = hexstr.lstrip("#")
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


MATS = {}


def mat(key):
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = rgba(PALETTE[key])
    bsdf.inputs["Roughness"].default_value = ROUGH.get(key, 0.72)
    bsdf.inputs["Specular IOR Level"].default_value = (
        0.5 if key == "glass" else 0.08 if key.startswith("forest") else 0.22)
    if key == "link":  # flat, self-lit: reads as an overlay drawn on the ground
        bsdf.inputs["Emission Color"].default_value = rgba(PALETTE[key])
        bsdf.inputs["Emission Strength"].default_value = 0.35
    if key in NOISY:  # faint mineral grain so large surfaces do not look like plastic
        tc = nt.nodes.new("ShaderNodeNewGeometry")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 4.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(tc.outputs["Position"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    MATS[key] = m
    return m


# ---------------------------------------------------------------- geometry
MESHES = {}
PARENT = [None]


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    if PARENT[0] is not None:
        obj.parent = PARENT[0]
    return obj


class group:
    """Everything created inside the block is parented to a new empty."""

    def __init__(self, name, loc=(0, 0, 0), rot=0.0, scale=1.0):
        self.name, self.loc, self.rot, self.scale = name, loc, rot, scale

    def __enter__(self):
        e = bpy.data.objects.new(self.name, None)
        link(e)
        e.location = self.loc
        e.rotation_euler = (0, 0, math.radians(self.rot))
        e.scale = (self.scale,) * 3
        self.prev = PARENT[0]
        PARENT[0] = e
        return e

    def __exit__(self, *a):
        PARENT[0] = self.prev


def mesh_obj(name, me, loc=(0, 0, 0), bevel=0.0, seg=2, rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, me)
    link(o)
    o.location = loc
    o.rotation_euler = rot
    if bevel > 0:
        md = o.modifiers.new("bev", "BEVEL")
        md.width = bevel
        md.segments = seg
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(40)
        md.harden_normals = True
    return o


def poly_mesh(key, verts, faces, m, smooth=True):
    me = bpy.data.meshes.new(key)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(m))
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.update()
    return me


def box(cx, cy, z0, sx, sy, sz, m, bevel=0.025, rot=(0, 0, 0)):
    """Box centred on (cx, cy), standing on z0."""
    key = ("box", round(sx, 3), round(sy, 3), round(sz, 3), m)
    if key not in MESHES:
        x, y, z = sx / 2, sy / 2, sz / 2
        v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
             (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        MESHES[key] = poly_mesh("box", v, f, m)
    bev = min(bevel, 0.3 * min(sx, sy, sz))
    return mesh_obj("box", MESHES[key], (cx, cy, z0 + sz / 2), bev, rot=rot)


def cyl(c, r, h, m, axis="z", n=24, bevel=0.015, r2=None):
    """Cylinder / cone centred on c."""
    r2 = r if r2 is None else r2
    key = ("cyl", round(r, 3), round(r2, 3), round(h, 3), m, n)
    if key not in MESHES:
        v, f = [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            v.append((r * math.cos(a), r * math.sin(a), -h / 2))
        for i in range(n):
            a = 2 * math.pi * i / n
            v.append((r2 * math.cos(a), r2 * math.sin(a), h / 2))
        for i in range(n):
            j = (i + 1) % n
            f.append((i, j, j + n, i + n))
        f.append(tuple(range(n - 1, -1, -1)))
        f.append(tuple(range(n, 2 * n)))
        MESHES[key] = poly_mesh("cyl", v, f, m)
    rot = {"z": (0, 0, 0), "x": (0, math.pi / 2, 0), "y": (math.pi / 2, 0, 0)}[axis]
    return mesh_obj("cyl", MESHES[key], c, min(bevel, 0.3 * min(r, h)), rot=rot)


def extrude_x(profile, x0, x1, m, bevel=0.02):
    """Prism: a closed (y, z) profile extruded from x0 to x1."""
    n = len(profile)
    v = [(x0, y, z) for y, z in profile] + [(x1, y, z) for y, z in profile]
    f = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    return mesh_obj("prism", poly_mesh("prism", v, f, m), bevel=bevel)


def ball(c, r, m, sz=1.0, sub=3):
    key = ("ico", round(r, 3), m, sub)
    if key not in MESHES:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
        me = bpy.data.meshes.new("ico")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat(m))
        for p in me.polygons:
            p.use_smooth = True
        MESHES[key] = me
    o = mesh_obj("ico", MESHES[key], c)
    o.scale = (1, 1, sz)
    return o


# ---------------------------------------------------------------- small props
def carton(x, y, z, w, d, h, rz=0.0, shade=0):
    m = "kraft" if shade == 0 else "kraft2"
    box(x, y, z, w, d, h, m, bevel=0.022, rot=(0, 0, rz))
    # tape strip over the lid and down the front
    with group("tape", (x, y, z), math.degrees(rz)):
        box(0, 0, h - 0.004, w * 0.2, d + 0.006, 0.012, "tape", bevel=0.003)
        box(0, -d / 2 - 0.001, h * 0.66, w * 0.2, 0.008, h * 0.34, "tape", bevel=0.002)


def pallet(x, y, z, w=1.1, d=0.9):
    for dx in (-w / 2 + 0.07, 0, w / 2 - 0.07):
        box(x + dx, y, z, 0.12, d, 0.09, "wood", bevel=0.01)
    for i in range(5):
        box(x, y - d / 2 + 0.08 + i * (d - 0.16) / 4, z + 0.09, w, 0.14, 0.04, "wood", bevel=0.01)


def pallet_stack(x, y, z, layers=2, seed=1):
    rnd = random.Random(seed)
    pallet(x, y, z)
    for l in range(layers):
        for ix in (-1, 1):
            for iy in (-1, 1):
                if l == layers - 1 and ix == 1 and iy == -1:
                    continue
                carton(x + ix * 0.27, y + iy * 0.21, z + 0.13 + l * 0.37, 0.5, 0.39, 0.36,
                       rnd.uniform(-0.04, 0.04), rnd.randint(0, 1))


def pot(x, y, z, s=1.0, kind=0):
    cyl((x, y, z + 0.17 * s), 0.17 * s, 0.34 * s, "terra" if kind == 0 else "charcoal", r2=0.23 * s)
    cyl((x, y, z + 0.345 * s), 0.2 * s, 0.02, "tyre")
    if kind == 0:
        for dx, dy, dz, r in ((0, 0, 0.55, 0.23), (0.1, -0.06, 0.45, 0.15), (-0.11, 0.05, 0.47, 0.15)):
            ball((x + dx * s, y + dy * s, z + dz * s), r * s, "leaf", sub=2)
    else:
        for i in range(7):
            a = i * 2.4
            cyl((x + 0.07 * s * math.cos(a), y + 0.07 * s * math.sin(a), z + 0.58 * s), 0.035 * s,
                0.5 * s, "leaf2", r2=0.004)


def tree(x, y, z, s=1.0):
    cyl((x, y, z + 0.5 * s), 0.09 * s, 1.0 * s, "wood")
    ball((x, y, z + 1.45 * s), 0.68 * s, "leaf", sz=0.95)
    ball((x + 0.32 * s, y - 0.18 * s, z + 1.15 * s), 0.4 * s, "leaf2")
    cyl((x, y, z + 0.04), 0.42 * s, 0.08, "curb", bevel=0.02)
    cyl((x, y, z + 0.085), 0.34 * s, 0.02, "wood")


def lamp(x, y, z, dx=0.0, dy=-0.5):
    cyl((x, y, z + 1.45), 0.045, 2.9, "charcoal", n=12)
    cyl((x, y, z + 0.1), 0.1, 0.2, "charcoal", n=16)
    box(x + dx / 2, y + dy / 2, z + 2.86, abs(dx) + 0.07, abs(dy) + 0.07, 0.06, "charcoal")
    box(x + dx, y + dy, z + 2.8, 0.3, 0.3, 0.1, "charcoal", bevel=0.03)
    box(x + dx, y + dy, z + 2.78, 0.22, 0.22, 0.03, "lamp", bevel=0.005)


def gas_cylinder(x, y, z):
    cyl((x, y, z + 0.17), 0.14, 0.28, "leaf2", bevel=0.07)
    cyl((x, y, z + 0.03), 0.11, 0.05, "leaf")
    cyl((x, y, z + 0.34), 0.07, 0.07, "leaf", n=16)


def gallon(x, y, z):
    cyl((x, y, z + 0.21), 0.17, 0.42, "gallon", bevel=0.05)
    cyl((x, y, z + 0.465), 0.075, 0.09, "gallon", n=16)
    cyl((x, y, z + 0.525), 0.055, 0.035, "forest_hi", n=16)
    for dz in (0.13, 0.29):
        cyl((x, y, z + dz), 0.176, 0.025, "gallon", bevel=0.008)


def crate(x, y, z, m="forest_hi"):
    box(x, y, z, 0.55, 0.4, 0.04, m, bevel=0.008)
    for dx in (-0.255, 0.255):
        for dz in (0.08, 0.19):
            box(x + dx, y, z + dz, 0.04, 0.4, 0.07, m, bevel=0.008)
    for dy in (-0.18, 0.18):
        for dz in (0.08, 0.19):
            box(x, y + dy, z + dz, 0.55, 0.04, 0.07, m, bevel=0.008)


# ---------------------------------------------------------------- shelving and shops
LEVELS = (0.2, 0.84, 1.48, 2.12)


def shelf_unit(length, depth, height, stock, seed, levels=LEVELS, spots=()):
    """Shelf along local X, open toward -Y, origin on the floor at its centre."""
    rnd = random.Random(seed)
    for x in (-length / 2, 0, length / 2):
        for y in (-depth / 2 + 0.03, depth / 2 - 0.03):
            box(x, y, 0, 0.05, 0.05, height, "charcoal", bevel=0.008)
    lv = [z for z in levels if z < height - 0.1]
    for z in lv:
        box(0, 0, z, length + 0.05, depth, 0.055, "ivory", bevel=0.01)
        box(0, -depth / 2 - 0.004, z - 0.004, length + 0.06, 0.02, 0.063, "steel", bevel=0.004)
    cells = []
    for li, z in enumerate(lv):
        x = -length / 2 + 0.08
        while x < length / 2 - 0.42:
            w = rnd.choice((0.38, 0.44, 0.52))
            if x + w > length / 2 - 0.05:
                w = 0.36
            # keep boxes clear of the middle upright
            if x < 0.04 and x + w > -0.04:
                x = 0.07
                continue
            cells.append((li, z + 0.055, x + w / 2, w))
            x += w + 0.045
    if stock == "full":
        empty = set(rnd.sample(range(len(cells)), max(1, len(cells) // 11)))
    elif stock == "mid":
        empty = set(rnd.sample(range(len(cells)), len(cells) // 2))
    else:  # low: only a handful of neat boxes stay, at chosen (level, position) spots
        empty = set(range(len(cells)))
        for level, frac in spots:
            row = [i for i, c in enumerate(cells) if c[0] == level]
            empty.discard(row[min(len(row) - 1, int(frac * len(row)))])
    for i, (li, z, x, w) in enumerate(cells):
        if i in empty:
            continue
        room = 0.57 if li < len(lv) - 1 else 0.56
        h = rnd.choice((0.3, 0.36, 0.44))
        d = depth - rnd.uniform(0.08, 0.14)
        shade = rnd.randint(0, 1)
        if stock == "full" and rnd.random() < 0.38:
            h = 0.26
            carton(x, 0, z + h, w * 0.86, d * 0.9, min(0.25, room - h), rnd.uniform(-0.05, 0.05), 1 - shade)
        carton(x, rnd.uniform(-0.02, 0.01), z, w, d, h, rnd.uniform(-0.03, 0.03), shade)


SW, SD, SH = 4.6, 2.9, 3.35  # shop width, depth, wall height
FLOOR = 0.12

STYLE = {
    "A": dict(accent="mint", stripe=None, stock="low", seed=11),
    "B": dict(accent="forest", stripe=None, stock="full", seed=23),
    "C": dict(accent="charcoal", stripe="ivory", stock="mid", seed=37),
}


def awning(accent, stripe):
    y0, y1 = -SD / 2 - 0.02, -SD / 2 - 0.7
    z0, z1 = 3.08, 2.9
    w = SW + 0.16
    n = 11
    sw = w / n
    for i in range(n):
        m = accent if stripe is None or i % 2 == 0 else stripe
        x0 = -w / 2 + i * sw
        extrude_x([(y0, z0), (y1, z1), (y1, z1 - 0.055), (y0, z0 - 0.055)], x0 + 0.002, x0 + sw - 0.002, m, 0.008)
        # valance with a shallow scalloped edge
        box(x0 + sw / 2, y1 - 0.005, z1 - 0.13, sw - 0.012, 0.03, 0.09, m, bevel=0.006)
        o = cyl((x0 + sw / 2, y1 - 0.005, z1 - 0.13), sw / 2 - 0.008, 0.029, m, axis="y", n=24, bevel=0.005)
        o.scale = (1, 0.5, 1)  # local Y is world up once the disc faces the street
    for x in (-w / 2 + 0.06, w / 2 - 0.06):  # support brackets
        extrude_x([(y0, 2.7), (y0, 2.65), (y1 + 0.08, z1 - 0.07), (y1 + 0.08, z1 - 0.04)], x - 0.02, x + 0.02,
                  "charcoal", 0.005)


def shop(key):
    st = STYLE[key]
    accent, stock, seed = st["accent"], st["stock"], st["seed"]
    hw, hd = SW / 2, SD / 2
    t = 0.18
    box(0, 0, 0, SW + 0.1, SD + 0.1, FLOOR, "floor")
    box(0, -hd - 0.22, 0, SW - 0.5, 0.34, FLOOR * 0.55, "curb", bevel=0.015)  # entrance step
    # back and left walls (ivory shell, soft mint inside)
    box(0, hd - t / 2, FLOOR, SW, t, SH - FLOOR, "ivory")
    box(0, hd - t - 0.006, FLOOR, SW - 2 * t, 0.012, SH - FLOOR - 0.6, "interior", bevel=0.002)
    box(-hw + t / 2, -t / 2, FLOOR, t, SD - t, SH - FLOOR, "ivory")
    box(-hw + t + 0.006, -t / 2, FLOOR, 0.012, SD - 2 * t, SH - FLOOR - 0.6, "interior", bevel=0.002)
    # right side: counter-height wall, posts, open above
    box(hw - t / 2, -t / 2, FLOOR, t, SD - t, 0.82, "ivory")
    box(hw - t / 2 + 0.03, -t / 2, FLOOR + 0.82, t + 0.14, SD - t + 0.02, 0.07, "wood")
    box(hw - t / 2 + 0.096, -t / 2, FLOOR, 0.02, SD - t - 0.1, 0.2, accent, bevel=0.004)
    box(hw - 0.09, -hd + 0.09, FLOOR, 0.16, 0.16, 2.9 - FLOOR, "ivory")
    box(-hw + 0.09, -hd + 0.09, FLOOR, 0.2, 0.2, 2.9 - FLOOR, "ivory")
    # header beams and rolled-up shutter
    box(t / 2, -hd + 0.09, 2.9, SW - t, 0.18, SH - 2.92, "ivory")
    box(hw - 0.09, 0, 2.9, 0.18, SD - 2 * t, SH - 2.92, "ivory")
    cyl((0, -hd + 0.24, 2.79), 0.11, SW - 0.45, "steel", axis="x", n=20)
    for x in (-hw + 0.23, hw - 0.21):
        box(x, -hd + 0.14, FLOOR, 0.06, 0.08, 2.75, "steel", bevel=0.008)
    # blank sign board in the shop colour
    box(0, -hd - 0.035, 3.07, SW * 0.62, 0.07, 0.34, accent, bevel=0.02)
    box(0, -hd - 0.074, 3.12, SW * 0.56, 0.012, 0.24, st["stripe"] or accent, bevel=0.004)
    # gable infill and mono-pitch corrugated roof
    for x0, x1 in ((-hw, -hw + t), (hw - t, hw)):
        extrude_x([(-hd, SH - 0.02), (hd, SH - 0.02), (hd, SH + 0.46)], x0, x1, "ivory", 0.012)
    box(0, hd - t / 2, SH - 0.02, SW - 2 * t, t, 0.45, "ivory", bevel=0.012)
    yf, yb = -hd - 0.18, hd + 0.2
    zf, zb = SH - 0.01, SH + 0.53
    slope = (zb - zf) / (yb - yf)
    extrude_x([(yf, zf), (yb, zb), (yb, zb + 0.08), (yf, zf + 0.08)], -hw - 0.16, hw + 0.16, "roof", 0.015)
    length = math.hypot(yb - yf, zb - zf)
    ang = math.atan2(zb - zf, yb - yf)
    n = 17
    for i in range(n):
        x = -hw - 0.05 + i * (SW + 0.1) / (n - 1)
        o = cyl((x, (yf + yb) / 2, (zf + zb) / 2 + 0.082), 0.042, length - 0.02, "roof", axis="y", n=12)
        o.rotation_euler = (math.pi / 2 + ang, 0, 0)
    for x in (-hw - 0.17, hw + 0.17):  # verge trim in the shop colour
        extrude_x([(yf - 0.01, zf - 0.04), (yb, zb - 0.04), (yb, zb + 0.14), (yf - 0.01, zf + 0.14)],
                  x - 0.035, x + 0.035, accent, 0.012)
    extrude_x([(yf - 0.05, zf - 0.04), (yf + 0.02, zf - 0.04 + slope * 0.07), (yf + 0.02, zf + 0.14),
               (yf - 0.05, zf + 0.14)], -hw - 0.2, hw + 0.2, accent, 0.012)
    awning(accent, st["stripe"])

    # warm ceiling light so the shelves read from outside
    lamp_data = bpy.data.lights.new("shoplight", "AREA")
    lamp_data.shape = "RECTANGLE"
    lamp_data.size, lamp_data.size_y = 3.2, 0.7
    lamp_data.energy = 38.0
    lamp_data.color = (1.0, 0.9, 0.76)
    lo = bpy.data.objects.new("shoplight", lamp_data)
    link(lo)
    lo.location = (0.1, -0.75, 3.0)
    lo.rotation_euler = (math.radians(38), 0, 0)

    # shelving
    with group("back_shelf", (0.2, hd - t - 0.29, FLOOR)):
        shelf_unit(3.75, 0.5, 2.65, stock, seed,
                   spots=((0, 0.15), (0, 0.3), (1, 0.42), (1, 0.75), (2, 0.1)))
    with group("side_shelf", (-hw + t + 0.29, -0.3, FLOOR), 90):
        shelf_unit(1.55, 0.46, 2.0, stock, seed + 1, spots=((1, 0.6), (2, 0.2)))

    # front props, all local to the shop
    if key == "A":
        pot(-hw - 0.05, -hd - 0.45, 0, 1.0, 0)
        gas_cylinder(hw - 0.3, -hd - 0.45, 0)
        gas_cylinder(hw + 0.05, -hd - 0.42, 0)
        crate(1.0, -0.45, FLOOR, "leaf2")  # empty crates waiting for delivery
        crate(1.04, -0.45, FLOOR + 0.23, "leaf2")
    elif key == "B":
        pot(-hw - 0.05, -hd - 0.45, 0, 1.0, 1)
        pallet(1.15, -0.55, FLOOR, 1.15, 0.8)
        for i, (dx, dz) in enumerate(((-0.3, 0), (0.27, 0), (-0.02, 0.38))):
            carton(1.15 + dx, -0.55, FLOOR + 0.13 + dz, 0.52, 0.45, 0.38, 0.03 * (i - 1), i % 2)
        gallon(hw - 0.25, -hd - 0.45, 0)
        gallon(hw + 0.16, -hd - 0.42, 0)
    else:
        pot(hw + 0.05, -hd - 0.45, 0, 0.95, 0)
        crate(0.95, -0.55, FLOOR, "forest_hi")
        carton(0.95, -0.55, FLOOR + 0.27, 0.42, 0.32, 0.3, 0.05, 0)
        gallon(-hw + 0.0, -hd - 0.45, 0)
    # small stool behind the counter opening
    cyl((1.75, 0.2, FLOOR + 0.42), 0.2, 0.07, "wood")
    for a in range(3):
        cyl((1.75 + 0.12 * math.cos(a * 2.09), 0.2 + 0.12 * math.sin(a * 2.09), FLOOR + 0.2), 0.025, 0.4,
            "charcoal", n=10)


# ---------------------------------------------------------------- warehouse
WW, WD, WH = 8.6, 4.7, 3.9


def warehouse():
    hw, hd = WW / 2, WD / 2
    dock = 0.55
    box(0, 0, 0, WW + 0.14, WD + 0.14, 0.3, "plinth")
    # walls: forest shell; the middle bay is left open
    box(0, hd - 0.1, 0.3, WW, 0.2, WH - 0.3, "forest")
    box(-hw + 0.1, 0, 0.3, 0.2, WD - 0.4, WH - 0.3, "forest")
    box(hw - 0.1, 0, 0.3, 0.2, WD - 0.4, WH - 0.3, "forest")
    doors = (-2.6, 0.0, 2.6)
    dw, dtop = 1.85, 2.85
    edges = [-hw] + [e for d in doors for e in (d - dw / 2, d + dw / 2)] + [hw]
    for i in range(0, len(edges), 2):
        x0, x1 = edges[i], edges[i + 1]
        box((x0 + x1) / 2, -hd + 0.1, 0.3, x1 - x0, 0.2, dtop - 0.3, "forest")
    box(0, -hd + 0.1, dtop, WW, 0.2, WH - dtop, "forest")
    box(0, 0.4, 0.3, WW - 0.4, 0.05, 0.25, "floor")
    for i, d in enumerate(doors):
        for sx in (-1, 1):
            box(d + sx * (dw / 2 + 0.04), -hd - 0.02, dock, 0.09, 0.09, dtop - dock, "ivory", bevel=0.012)
        box(d, -hd - 0.02, dtop, dw + 0.18, 0.09, 0.09, "ivory", bevel=0.012)
        closed_from = 2.35 if i == 1 else dock
        z = closed_from
        while z < dtop - 0.02:
            box(d, -hd + 0.06, z, dw - 0.02, 0.07, min(0.155, dtop - z), "slat", bevel=0.03)
            z += 0.18
        for sx in (-0.62, 0.62):  # dock bumpers
            box(d + sx, -hd - 1.04, 0.14, 0.16, 0.09, 0.3, "tyre", bevel=0.02)
    # inside of the open bay: racking with cartons
    box(0, -hd + 0.95, 0.3, 2.3, 1.5, dock - 0.3, "floor")
    with group("bay_rack", (0.0, -hd + 1.3, dock)):
        shelf_unit(1.9, 0.6, 2.2, "full", 5, levels=(0.12, 0.8, 1.48))
    # loading dock and canopy
    box(0, -hd - 0.5, 0, WW - 0.3, 1.0, dock, "plinth", bevel=0.04)
    box(0, -hd - 0.995, dock - 0.09, WW - 0.34, 0.02, 0.07, "forest_hi", bevel=0.004)
    for i in range(3):  # steps at the left end
        box(-hw + 0.45, -hd - 1.08 - i * 0.2, 0, 0.7, 0.22, dock - (i + 1) * 0.14, "plinth", bevel=0.012)
    box(0, -hd - 0.4, 3.22, WW - 0.5, 0.85, 0.11, "ivory", bevel=0.035)
    for x in (-hw + 0.5, -1.3, 1.3, hw - 0.5):
        extrude_x([(-hd, 3.68), (-hd, 3.62), (-hd - 0.72, 3.33), (-hd - 0.72, 3.38)], x - 0.025, x + 0.025,
                  "charcoal", 0.006)
    # roof, parapet, skylights, vents
    box(0, 0, WH, WW + 0.04, WD + 0.04, 0.1, "steel")
    for sy in (-hd + 0.08, hd - 0.08):
        box(0, sy, WH, WW + 0.16, 0.22, 0.34, "ivory", bevel=0.035)
    for sx in (-hw + 0.08, hw - 0.08):
        box(sx, 0, WH, 0.22, WD - 0.28, 0.34, "ivory", bevel=0.035)
    for x in (-2.7, -0.9, 0.9):
        box(x, 0.25, WH + 0.1, 0.85, 2.7, 0.14, "ivory", bevel=0.04)
        box(x, 0.25, WH + 0.23, 0.65, 2.5, 0.05, "glass", bevel=0.015)
        for y in (-0.55, 0.25, 1.05):
            box(x, y, WH + 0.27, 0.69, 0.05, 0.03, "ivory", bevel=0.006)
    for y in (-0.8, 0.5):
        box(2.9, y, WH + 0.1, 0.9, 0.8, 0.38, "ivory", bevel=0.05)
        cyl((2.9, y, WH + 0.5), 0.27, 0.05, "charcoal")
        cyl((2.9, y, WH + 0.535), 0.07, 0.04, "steel")
    # side windows high on the right wall
    for y in (-1.3, 0.0, 1.3):
        box(hw + 0.005, y, 2.55, 0.05, 0.85, 0.55, "ivory", bevel=0.012)
        box(hw + 0.03, y, 2.61, 0.02, 0.73, 0.43, "glass", bevel=0.004)
    box(hw + 0.012, 0, 0.3, 0.03, WD - 0.1, 0.55, "forest_hi", bevel=0.006)


def office():
    """Small ivory annex beside the warehouse."""
    box(0, 0, 0, 2.1, 3.0, 2.45, "ivory", bevel=0.05)
    box(0, 0, 2.45, 2.25, 3.15, 0.16, "forest", bevel=0.04)
    box(0, 0, 2.61, 1.5, 2.3, 0.06, "steel", bevel=0.02)
    box(-0.45, -1.505, 0.1, 0.72, 0.05, 1.75, "forest_hi", bevel=0.015)
    box(-0.25, -1.545, 0.95, 0.06, 0.04, 0.1, "steel", bevel=0.008)
    box(0.5, -1.51, 0.95, 0.8, 0.05, 0.85, "forest", bevel=0.012)
    box(0.5, -1.54, 1.01, 0.68, 0.02, 0.73, "glass", bevel=0.004)
    box(0.5, -1.56, 1.01, 0.04, 0.02, 0.73, "forest", bevel=0.004)
    for y in (-0.7, 0.55):
        box(1.055, y, 0.95, 0.05, 0.9, 0.85, "forest", bevel=0.012)
        box(1.085, y, 1.01, 0.02, 0.78, 0.73, "glass", bevel=0.004)
        box(1.1, y, 1.01, 0.02, 0.04, 0.73, "forest", bevel=0.004)
    box(-0.45, -1.75, 0, 0.9, 0.45, 0.1, "curb", bevel=0.02)


def forklift():
    box(0, 0, 0.16, 0.95, 0.66, 0.36, "forest_hi", bevel=0.07)
    box(-0.32, 0, 0.52, 0.3, 0.66, 0.2, "forest_hi", bevel=0.06)
    box(-0.08, 0, 0.52, 0.2, 0.3, 0.12, "charcoal", bevel=0.03)
    for x in (-0.3, 0.3):
        for y in (-0.28, 0.28):
            box(x, y, 0.52, 0.04, 0.04, 0.72, "charcoal", bevel=0.006)
    box(0, 0, 1.24, 0.72, 0.66, 0.05, "charcoal", bevel=0.012)
    for x in (-0.3, 0.3):
        for y in (-0.36, 0.36):
            cyl((x, y, 0.17), 0.17, 0.13, "tyre", axis="y", bevel=0.03)
            cyl((x, y * 1.21, 0.17), 0.07, 0.02, "steel", axis="y")
    for y in (-0.2, 0.2):
        box(0.54, y, 0.05, 0.06, 0.07, 1.35, "charcoal", bevel=0.008)
        box(0.82, y, 0.07, 0.56, 0.1, 0.04, "steel", bevel=0.006)
    box(0.56, 0, 0.3, 0.05, 0.52, 0.12, "charcoal", bevel=0.008)


# ---------------------------------------------------------------- van (faces +X)
def van(body, roofm):
    hw = 0.74
    box(-0.02, 0, 0.3, 3.05, 1.36, 0.2, "charcoal", bevel=0.05)
    # cargo body
    box(-0.55, 0, 0.45, 1.98, 2 * hw, 1.32, body, bevel=0.14)
    box(-0.55, 0, 1.76, 1.72, 2 * hw - 0.26, 0.05, roofm, bevel=0.02)
    # cab with a raked windscreen: (x, z) profile extruded across the width
    prof = [(0.45, 0.45), (1.58, 0.45), (1.6, 0.92), (1.26, 1.04), (0.93, 1.64), (0.45, 1.66)]
    n = len(prof)
    v = [(x, -hw + 0.02, z) for x, z in prof] + [(x, hw - 0.02, z) for x, z in prof]
    f = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    mesh_obj("cab", poly_mesh("cab", v, f, body), bevel=0.09, seg=3)
    # windscreen on the raked face
    wx, wz = (1.26 + 0.93) / 2, (1.04 + 1.64) / 2
    ang = math.atan2(1.26 - 0.93, 1.64 - 1.04)
    box(wx + 0.024, 0, wz - 0.24, 0.03, 2 * hw - 0.2, 0.48, "glass", bevel=0.012, rot=(0, -ang, 0))
    for sy in (-hw + 0.006, hw - 0.006):
        prof_w = [(0.57, 1.09), (1.15, 1.09), (0.92, 1.51), (0.57, 1.52)]
        v = [(x, sy - 0.012, z) for x, z in prof_w] + [(x, sy + 0.012, z) for x, z in prof_w]
        f = [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)] + [(3, 2, 1, 0), (4, 5, 6, 7)]
        mesh_obj("win", poly_mesh("win", v, f, "glass"), bevel=0.006)
        box(0.66, sy, 0.94, 0.17, 0.03, 0.045, "charcoal", bevel=0.008)
        box(-0.55, sy * 1.004, 0.62, 1.78, 0.018, 0.09, roofm, bevel=0.004)
        box(-0.2, sy * 1.004, 0.72, 0.014, 0.012, 0.95, "charcoal", bevel=0.002)
        box(1.1, sy * 1.14, 1.08, 0.1, 0.1, 0.18, "charcoal", bevel=0.025)
    box(1.62, 0, 0.3, 0.14, 1.42, 0.24, "charcoal", bevel=0.05)
    box(-1.55, 0, 0.3, 0.12, 1.42, 0.22, "charcoal", bevel=0.04)
    box(1.6, 0, 0.64, 0.03, 0.62, 0.14, "charcoal", bevel=0.012)
    for y in (-0.52, 0.52):
        box(1.595, y, 0.66, 0.04, 0.24, 0.13, "lamp", bevel=0.03)
        box(-1.548, y * 1.18, 0.7, 0.03, 0.12, 0.3, "amber", bevel=0.012)
    box(-1.545, 0, 0.55, 0.012, 0.014, 1.12, "charcoal", bevel=0.002)
    for x in (-0.98, 1.05):
        for y in (-hw + 0.05, hw - 0.05):
            s = 1 if y > 0 else -1
            cyl((x, y - s * 0.012, 0.34), 0.385, 0.2, "charcoal", axis="y", n=32)
            cyl((x, y + s * 0.02, 0.34), 0.33, 0.24, "tyre", axis="y", n=32, bevel=0.06)
            cyl((x, y + s * 0.145, 0.34), 0.17, 0.03, "steel", axis="y", n=24)
            cyl((x, y + s * 0.165, 0.34), 0.06, 0.03, "charcoal", axis="y", n=16)


# ---------------------------------------------------------------- ground
BASE_Z = -0.5  # underside of the platform
PLOT_Z = 0.0  # walkable top
ROAD_Z = -0.09


# Optional (low, high) limits on x + y. With the camera at azimuth 45 these are the left and right
# tips of the platform; trimming them lets the portrait shot use a much larger scale.
CLIP = [None]


def clip_polygon(poly, limit, sign):
    """Keep the part of a 2D polygon where sign * (x + y) <= sign * limit."""
    out = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da, db = sign * (a[0] + a[1] - limit), sign * (b[0] + b[1] - limit)
        if da <= 1e-6:
            out.append(a)
        if (da < -1e-6 and db > 1e-6) or (da > 1e-6 and db < -1e-6):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def rect(x0, x1, y0, y1, z0, z1, m, bevel=0.03):
    if CLIP[0] is not None:
        lo, hi = CLIP[0]
        if x0 + y0 < lo or x1 + y1 > hi:
            poly = clip_polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lo, -1)
            poly = clip_polygon(poly, hi, 1) if len(poly) > 2 else poly
            if len(poly) < 3:
                return None
            n = len(poly)
            v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
            f = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
            f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
            return mesh_obj("slab", poly_mesh("slab", v, f, m), bevel=min(bevel, 0.3 * (z1 - z0)))
    return box((x0 + x1) / 2, (y0 + y1) / 2, z0, x1 - x0, y1 - y0, z1 - z0, m, bevel)


def tiles(x0, x1, y0, y1, m="plot", step=3.6, gap=0.022):
    """A plot made of modular paving tiles."""
    nx = max(1, round((x1 - x0) / step))
    ny = max(1, round((y1 - y0) / step))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    for i in range(nx):
        for j in range(ny):
            rect(x0 + i * dx + gap / 2, x0 + (i + 1) * dx - gap / 2,
                 y0 + j * dy + gap / 2, y0 + (j + 1) * dy - gap / 2, ROAD_Z - 0.02, PLOT_Z, m, 0.025)


def curb(x0, x1, y0, y1):
    rect(x0, x1, y0, y1, ROAD_Z, PLOT_Z + 0.025, "curb", 0.02)


def dashes_x(x0, x1, y):
    x = x0 + 0.35
    while x + 0.6 < x1:
        rect(x, x + 0.6, y - 0.045, y + 0.045, ROAD_Z, ROAD_Z + 0.008, "mark", 0.002)
        x += 1.25


def zebra_y(x0, x1, y0, y1):
    """Crossing bars over a road running along X."""
    y = y0 + 0.2
    while y + 0.18 < y1:
        rect(x0, x1, y, y + 0.18, ROAD_Z, ROAD_Z + 0.01, "mark", 0.002)
        y += 0.36


PX0, PX1, PY0, PY1 = -10.4, 9.8, -9.0, 9.4
FR0, FR1 = -7.7, -5.4  # front road (along X)
BR0, BR1 = -0.5, 1.8  # back road (along X)
SR0, SR1 = -1.9, 0.2  # side road (along Y)


def hero_ground():
    # plinth: two stacked slabs with a fine forest reveal between them
    rect(PX0, PX1, PY0, PY1, BASE_Z, BASE_Z + 0.16, "plinth", 0.07)
    full = CLIP[0]
    if full:
        CLIP[0] = (full[0] + 0.12, full[1] - 0.12)
    rect(PX0 + 0.08, PX1 - 0.08, PY0 + 0.08, PY1 - 0.08, BASE_Z + 0.16, BASE_Z + 0.22, "forest", 0.01)
    CLIP[0] = full
    rect(PX0, PX1, PY0, PY1, BASE_Z + 0.22, ROAD_Z - 0.015, "plinth", 0.07)
    # asphalt
    rect(PX0 + 0.02, PX1 - 0.02, FR0, FR1, ROAD_Z - 0.04, ROAD_Z, "road", 0.004)
    rect(PX0 + 0.02, PX1 - 0.02, BR0, BR1, ROAD_Z - 0.04, ROAD_Z, "road", 0.004)
    rect(SR0, SR1, FR1, BR0, ROAD_Z - 0.04, ROAD_Z - 0.0005, "road", 0.0)
    # plots between roads
    tiles(PX0, PX1, PY0, FR0, "walk", 2.6)
    tiles(PX0, SR0, FR1, BR0)
    tiles(SR1, PX1, FR1, BR0)
    tiles(PX0, PX1, BR1, PY1)
    for x0, x1 in ((PX0, PX1),):
        curb(x0, x1, FR0 - 0.14, FR0)
    curb(PX0, SR0, FR1, FR1 + 0.14)
    curb(SR1, PX1, FR1, FR1 + 0.14)
    curb(PX0, SR0, BR0 - 0.14, BR0)
    curb(SR1, PX1, BR0 - 0.14, BR0)
    curb(PX0, PX1, BR1, BR1 + 0.14)
    curb(SR0 - 0.14, SR0, FR1 + 0.14, BR0 - 0.14)
    curb(SR1, SR1 + 0.14, FR1 + 0.14, BR0 - 0.14)
    dashes_x(PX0, SR0 - 1.0, (FR0 + FR1) / 2)
    dashes_x(SR1 + 0.9, PX1, (FR0 + FR1) / 2)
    dashes_x(PX0, SR0 - 1.0, (BR0 + BR1) / 2)
    dashes_x(SR1 + 0.9, PX1, (BR0 + BR1) / 2)
    y = FR1 + 0.6
    while y + 0.55 < BR0 - 0.4:
        rect((SR0 + SR1) / 2 - 0.045, (SR0 + SR1) / 2 + 0.045, y, y + 0.55, ROAD_Z, ROAD_Z + 0.008, "mark", 0.002)
        y += 1.15
    zebra_y(SR0 - 0.85, SR0 - 0.15, FR0, FR1)
    zebra_y(SR1 + 0.15, SR1 + 0.85, BR0, BR1)


POS = {"warehouse": (-3.9, 6.55), "A": (-6.5, -2.65), "B": (3.7, -2.7), "C": (5.5, 4.8)}


def link_path(points, z):
    """Thin dashed mint overlay: information, not a route for goods."""
    pts = [Vector((x, y, z)) for x, y in points]
    carry = 0.0
    for a, b in zip(pts, pts[1:]):
        d = b - a
        length = d.length
        u = d / length
        s = carry
        while s < length:
            e = min(s + 0.3, length)
            c = a + u * ((s + e) / 2)
            box(c.x, c.y, z, e - s, 0.11, 0.014, "link", bevel=0.004, rot=(0, 0, math.atan2(u.y, u.x)))
            s += 0.5
        carry = s - length
    for p in (pts[0], pts[-1]):
        cyl((p.x, p.y, z + 0.01), 0.2, 0.022, "link")
        cyl((p.x, p.y, z + 0.016), 0.12, 0.022, "curb")
        cyl((p.x, p.y, z + 0.022), 0.06, 0.022, "forest_hi")


def build_hero():
    hero_ground()
    with group("warehouse", (*POS["warehouse"], PLOT_Z)):
        warehouse()
    with group("office", (1.55, 7.0, PLOT_Z)):
        office()
    for k in "ABC":
        with group("shop_" + k, (*POS[k], PLOT_Z)):
            shop(k)
    # distributor yard
    pallet_stack(-9.3, 4.6, PLOT_Z, 2, 3)
    pallet_stack(-9.3, 6.0, PLOT_Z, 1, 4)
    with group("forklift", (-3.3, 2.75, PLOT_Z), 180):
        forklift()
    for x in (0.9, 1.55, 2.2):
        cyl((x, 2.5, 0.27), 0.08, 0.54, "forest_hi", bevel=0.04)
        cyl((x, 2.5, 0.5), 0.084, 0.07, "ivory")
    # vans keep to the left, as on Indonesian roads
    with group("van_forest", (-1.6, FR1 - 0.62, ROAD_Z), 0):
        van("forest", "ivory")
    with group("van_ivory", (7.4, BR0 + 0.62, ROAD_Z), 180):
        van("ivory", "forest")
    # planting and street furniture, kept sparse
    tree(8.8, -4.2, PLOT_Z, 1.0)
    tree(7.1, -4.1, PLOT_Z, 0.72)
    tree(8.1, 7.4, PLOT_Z, 1.0)
    tree(6.4, 8.3, PLOT_Z, 0.8)
    tree(-9.6, 0.1 - 1.1, PLOT_Z, 0.8)
    tree(3.5, 8.5, PLOT_Z, 0.9)
    lamp(-9.55, -4.85, PLOT_Z, 0.0, -0.55)
    lamp(8.9, 2.2, PLOT_Z, 0.0, -0.55)
    for x, y in ((1.0, -0.95), (7.0, -0.95)):
        pot(x, y, PLOT_Z, 0.9, 0)
    # bench beside shop B
    for dx in (-0.55, 0.55):
        box(7.2, -2.1 + dx, 0.0, 0.34, 0.08, 0.36, "charcoal")
    for i in range(3):
        box(7.09 + i * 0.13, -2.1, 0.36, 0.11, 1.4, 0.05, "wood")
    # data links: warehouse to each shop
    z = 0.032
    link_path([(-2.3, 2.9), (-2.3, 2.3), (2.75, 2.3), (2.75, 3.9)], z)
    link_path([(-2.3, 2.3), (-2.3, 0.65), (-3.35, 0.65), (-3.35, -2.5)], z)
    link_path([(-2.3, 0.65), (-0.95, 0.65), (-0.95, -2.7), (0.8, -2.7)], z)


TILE = (-3.45, 3.45, -4.1, 2.25)


def build_store(key):
    """The same shop on its own modular tile."""
    x0, x1, y0, y1 = TILE
    rect(x0, x1, y0, y1, BASE_Z, BASE_Z + 0.16, "plinth", 0.07)
    rect(x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08, BASE_Z + 0.16, BASE_Z + 0.22, "forest", 0.01)
    rect(x0, x1, y0, y1, BASE_Z + 0.22, ROAD_Z - 0.015, "plinth", 0.07)
    rect(x0 + 0.02, x1 - 0.02, y0 + 0.02, -2.85, ROAD_Z - 0.04, ROAD_Z, "road", 0.004)
    curb(x0, x1, -2.85, -2.71)
    tiles(x0, x1, -2.71, y1, "plot", 2.3)
    x = x0 + 0.4
    while x + 0.6 < x1:
        rect(x, x + 0.6, y0 + 0.4, y0 + 0.49, ROAD_Z, ROAD_Z + 0.008, "mark", 0.002)
        x += 1.25
    with group("shop_" + key, (0, 0, PLOT_Z)):
        shop(key)


# ---------------------------------------------------------------- scene, lights, camera
def reset():
    MESHES.clear()
    MATS.clear()
    PARENT[0] = None
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_light(name, kind, direction, energy, color, size=None, dist=30.0):
    l = bpy.data.lights.new(name, kind)
    l.energy = energy
    l.color = color
    o = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(o)
    d = Vector(direction).normalized()
    o.location = d * dist
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    if kind == "SUN":
        l.angle = math.radians(size)
    else:
        l.shape = "DISK"
        l.size = size
    return o


def setup_scene(res, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.012
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 6
    sc.cycles.seed = 7
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.86, 0.9, 0.87, 1.0)
    bg.inputs["Strength"].default_value = 0.56
    # soft warm key, cool fill, rim
    add_light("key", "SUN", (-0.42, -0.62, 0.66), 2.35, (1.0, 0.92, 0.81), size=22)
    add_light("fill", "AREA", (0.85, -0.3, 0.35), 2600.0, (0.86, 0.93, 1.0), size=16, dist=32)
    add_light("rim", "AREA", (0.15, 0.8, 0.55), 3200.0, (1.0, 0.96, 0.9), size=10, dist=30)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, BASE_Z - 0.002))
    catcher = bpy.context.active_object
    catcher.name = "catcher"
    catcher.is_shadow_catcher = True
    return catcher


def world_points(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type != "MESH" or o.name == "catcher":
            continue
        ev = o.evaluated_get(dg)
        mw = ev.matrix_world
        pts.extend(mw @ v.co for v in ev.data.vertices)  # true silhouette, not bounding boxes
    return pts


def add_camera(az, el, res, margins):
    """Orthographic three-quarter camera framed on the whole scene.
    margins = (left, right, top, bottom) as fractions of the frame."""
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    rot = Matrix.Rotation(math.radians(az), 4, "Z") @ Matrix.Rotation(math.radians(90 - el), 4, "X")
    inv = rot.inverted()
    pts = [inv @ p for p in world_points(sc.objects)]
    xs, ys = [p.x for p in pts], [p.y for p in pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    l, r, t, b = margins
    aspect = res[0] / res[1]
    width = max(w / (1 - l - r), h / (1 - t - b) * aspect)
    height = width / aspect
    # spare room is split in proportion to the requested margins
    spare_x, spare_y = width - w, height - h
    left = spare_x * (l / (l + r))
    bottom = spare_y * (b / (t + b))
    cx = min(xs) - left + width / 2
    cy = min(ys) - bottom + height / 2
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.sensor_fit = "HORIZONTAL"
    cam.ortho_scale = width
    cam.clip_end = 500
    o = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(rot @ Vector((cx, cy, max(p.z for p in pts) + 60))) @ rot
    sc.camera = o
    bpy.context.view_layer.update()
    return o


def descendants(name):
    root = bpy.context.scene.objects[name]
    return list(root.children_recursive)


def outline_top(points, x):
    """Highest point of the convex outline of 2D `points` (y up) at horizontal position x."""
    hull = []
    for p in sorted(set(points)):  # monotone chain, upper hull
        while len(hull) >= 2 and ((hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1])
                                  - (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0])) >= 0:
            hull.pop()
        hull.append(p)
    for (x0, y0), (x1, y1) in zip(hull, hull[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return max(p[1] for p in points)


def anchors(cam):
    """A point just above each roof, as fractions of the frame, y from the top."""
    sc = bpy.context.scene
    out = {}
    for label, grp, center in (("distributor", "warehouse", POS["warehouse"]), ("A", "shop_A", POS["A"]),
                               ("B", "shop_B", POS["B"]), ("C", "shop_C", POS["C"])):
        projected = [world_to_camera_view(sc, cam, p) for p in world_points(descendants(grp))]
        x = world_to_camera_view(sc, cam, Vector((center[0], center[1], 3.8))).x
        top = outline_top([(p.x, p.y) for p in projected], x)
        out[label] = {"x": round(x, 4), "y": round(1 - top - 0.015, 4)}
    return out


SHOTS = {
    "hero-desktop": dict(kind="hero", res=(1600, 1000), az=43, el=31, margins=(0.025, 0.025, 0.095, 0.03)),
    "hero-mobile": dict(kind="hero", res=(900, 1125), az=45, el=43, margins=(0.02, 0.02, 0.08, 0.06),
                        clip=(-15.3, 16.0)),
    "store-a-low": dict(kind="A", res=(1200, 900), az=29, el=16, margins=(0.05, 0.05, 0.06, 0.06)),
    "store-b-stocked": dict(kind="B", res=(1200, 900), az=29, el=16, margins=(0.05, 0.05, 0.06, 0.06)),
}


def render(name):
    cfg = SHOTS[name]
    reset()
    res = tuple(int(round(v * ARGS.scale)) for v in cfg["res"])
    catcher = setup_scene(res, ARGS.samples)
    CLIP[0] = cfg.get("clip")
    if cfg["kind"] == "hero":
        build_hero()
    else:
        build_store(cfg["kind"])
    cam = add_camera(cfg["az"], cfg["el"], res, cfg["margins"])
    sc = bpy.context.scene
    if cfg["kind"] == "hero":
        with open(os.path.join(ARGS.out, name + ".anchors.json"), "w") as fh:
            json.dump(anchors(cam), fh, indent=2)
    if ARGS.anchors_only:
        return
    sc.render.filepath = os.path.join(ARGS.out, name + "_beauty.png")
    bpy.ops.render.render(write_still=True)
    # second pass: object coverage only, so post.py can tell shadow from geometry
    catcher.hide_render = True
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 1
    sc.render.filepath = os.path.join(ARGS.out, name + "_mask.png")
    bpy.ops.render.render(write_still=True)
    print("DONE", name)


if __name__ == "__main__":  # hero.py memakai ulang fungsi di file ini
    os.makedirs(ARGS.out, exist_ok=True)
    for shot in (SHOTS if ARGS.shot == "all" else ARGS.shot.split(",")):
        render(shot)
