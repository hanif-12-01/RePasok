"""Panggung realistis: gudang distributor, tiga toko kelontong, jalan, dan truk boks.

Aset pihak ketiga dan lisensinya: docs/landing-aset.md. Siapkan dulu teksturnya dengan textures.py, lalu:

  blender --background --factory-startup --python apps/web/assets-src/blender/realistic.py -- \
      --assets <folder-aset> --glb <berkas.glb> --ao <berkas.png> [--preview <berkas.png>] [--closing <berkas.png>]

Kontrak node GLB sama dengan panggung sebelumnya (network.py): WAREHOUSE, SHOP_A/B/C, ROAD, STATIC, VAN dengan anak
WHEEL_F dan WHEEL_R, CARTON (1x1x1), STOCK_A/B/C (`slots`, `base`, `shelf`), dan ANCHOR_*. Mesh diam punya UV kedua
untuk peta bayangan sudut (--ao).
"""
import argparse
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
ap = argparse.ArgumentParser()
ap.add_argument("--assets", required=True)
ap.add_argument("--glb")
ap.add_argument("--ao")
ap.add_argument("--preview")
ap.add_argument("--closing")
ARGS = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
sys.argv = ["blender"]  # network.py membaca argumennya sendiri

import bmesh  # noqa: E402
import bpy  # noqa: E402
import network  # noqa: E402  (dipakai untuk daftar posisi kardus)
from mathutils import Matrix, Vector  # noqa: E402

ASSETS = os.path.abspath(ARGS.assets)
SW, SD, SH, FLOOR = 4.6, 2.9, 3.35, 0.12
POS = {"A": (-5.2, 0.0), "B": (0.0, -0.3), "C": (5.3, 0.0)}
WX, WY, WW, WD, WH = 0.6, 9.8, 9.0, 4.9, 4.0
SCALE = 0.0205                       # satuan model truk ke meter
VAN = (-8.95, 3.9, 0.0)              # menunggu di samping gudang
VAN_AT_A = (-4.6, -3.95, 0.0)
ANCHORS = {
    "ANCHOR_WAREHOUSE": (WX, WY - 2.4, 5.3),
    **{f"ANCHOR_SHOP_{k}": (x, y - SD / 2, SH + 0.95) for k, (x, y) in POS.items()},
}
rnd = random.Random(11)
MATS = {}
GROUP = ["STATIC"]
AT = [Matrix.Identity(4)]


# ---------------------------------------------------------------- bahan
# nama: (meter per ubin, kasar, logam, kuat normal)
SURFACE = {
    "aspal": (3.2, 0.92, 0, 0.8), "paving": (1.7, 0.88, 0, 1.0), "beton": (3.0, 0.85, 0, 0.8),
    "lantai": (1.5, 0.42, 0, 0.5), "tanah": (2.2, 1.0, 0, 1.0), "rumput": (2.4, 1.0, 0, 1.0),
    "dinding_a": (2.6, 0.85, 0, 0.8), "dinding_b": (2.6, 0.85, 0, 0.8), "dinding_c": (2.6, 0.85, 0, 0.8),
    "seng_a": (1.9, 0.5, 0.35, 1.0), "seng_b": (1.5, 0.62, 0.25, 1.0), "atap_gudang": (1.9, 0.5, 0.35, 1.0),
    "panel_gudang": (2.4, 0.5, 0.1, 1.0), "rolling": (1.9, 0.45, 0.4, 1.0), "kayu": (1.2, 0.65, 0, 0.6),
}
DRAWN = {"terpal_a": 0.9, "terpal_b": 0.9, "terpal_c": 0.9, "papan_a": 0.5, "papan_b": 0.5, "papan_c": 0.5,
         "papan_gudang": 0.5}
# nama: (warna sRGB, kasar, logam, pancar)
PLAIN = {
    "baja": ((0.42, 0.44, 0.45), 0.42, 0.75, 0), "besi": ((0.10, 0.11, 0.11), 0.55, 0.5, 0),
    "kusen": ((0.80, 0.79, 0.75), 0.5, 0.1, 0), "marka": ((0.80, 0.79, 0.74), 0.8, 0, 0),
    "kerb_putih": ((0.74, 0.73, 0.69), 0.85, 0, 0), "kerb_hitam": ((0.09, 0.09, 0.09), 0.85, 0, 0),
    "gelap": ((0.03, 0.035, 0.035), 0.95, 0, 0), "toren": ((0.70, 0.34, 0.14), 0.45, 0, 0),
    "lampu": ((1.0, 0.95, 0.85), 0.4, 0, 3.0), "galon": ((0.35, 0.62, 0.78), 0.15, 0, 0),
    "karet": ((0.05, 0.05, 0.05), 0.9, 0, 0),
}


def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def image_node(m, path, color):
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if not color:
        n.image.colorspace_settings.name = "Non-Color"
    return n


def mat(name):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    b, link = bsdf_of(m), m.node_tree.links.new
    if name in PLAIN:
        color, rough, metal, glow = PLAIN[name]
        lin = tuple(c ** 2.2 for c in color)
        b.inputs["Base Color"].default_value = (*lin, 1)
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
        if glow:
            b.inputs["Emission Color"].default_value = (*lin, 1)
            b.inputs["Emission Strength"].default_value = glow
    else:
        base = os.path.join(ASSETS, "siap", name)
        link(image_node(m, base + ".png", True).outputs["Color"], b.inputs["Base Color"])
        if name in SURFACE:
            _, rough, metal, strength = SURFACE[name]
            nm = m.node_tree.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = strength
            link(image_node(m, base + "_n.png", False).outputs["Color"], nm.inputs["Color"])
            link(nm.outputs["Normal"], b.inputs["Normal"])
        else:
            rough, metal = DRAWN[name], 0
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    MATS[name] = m
    return m


# ---------------------------------------------------------------- bentuk dasar
class within:
    """Grup keluaran dan posisi lokal untuk benda di dalam blok `with`."""

    def __init__(self, group=None, at=(0, 0, 0), turn=0):
        self.group = group
        self.m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z")

    def __enter__(self):
        self.old = GROUP[0], AT[0]
        GROUP[0], AT[0] = self.group or GROUP[0], AT[0] @ self.m

    def __exit__(self, *_):
        GROUP[0], AT[0] = self.old


def add(bm, m, uv="box", smooth=False, local=None):
    """Simpan bmesh sebagai objek; UV kotak memakai ukuran sebenarnya supaya skala teksturnya sama di mana-mana."""
    if local:
        bm.transform(local)
    bm.transform(AT[0])
    bm.normal_update()
    layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    if uv == "box":
        tile = SURFACE.get(m, (1,))[0]
        for f in bm.faces:
            n = f.normal
            axis = max(range(3), key=lambda i: abs(n[i]))
            for loop in f.loops:
                x, y, z = loop.vert.co
                u, v = ((y, z), (x, z), (x, y))[axis]
                loop[layer].uv = (u / tile, v / tile)
    me = bpy.data.meshes.new(m)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat(m))
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(m, me)
    ob["group"] = GROUP[0]
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(x0, x1, y0, y1, z0, z1, m, bevel=0.0, local=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
                          @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES")
    return add(bm, m, local=local)


def tube(a, b, radius, m, n=10, r2=None):
    a, b = Vector(a), Vector(b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=radius, radius2=radius if r2 is None else r2,
                          depth=(b - a).length)
    turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    ob = add(bm, m, local=Matrix.Translation((a + b) / 2) @ turn)
    for p in ob.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return ob


def prism(profile, x0, x1, m):
    """Profil (y, z) ditarik sepanjang X."""
    bm = bmesh.new()
    left = [bm.verts.new((x0, y, z)) for y, z in profile]
    right = [bm.verts.new((x1, y, z)) for y, z in profile]
    bm.faces.new(left)
    bm.faces.new(right[::-1])
    for i in range(len(profile)):
        j = (i + 1) % len(profile)
        bm.faces.new((left[j], left[i], right[i], right[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return add(bm, m)


def plate(x0, x1, y, z0, z1, m):
    """Bidang bergambar menghadap -Y; gambarnya mengisi penuh."""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new(p) for p in ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))])
    for loop, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[layer].uv = uv
    return add(bm, m, uv=None)


# ---------------------------------------------------------------- model pihak ketiga
LIBRARY = {}


def library(name, path, pick=None, size=None, axis=2, ratio=1.0, ground=True):
    """Impor sekali; hasilnya daftar (mesh, material) yang berdiri di titik nol, `size` meter pada `axis`."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, path))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    parts = []
    for o in new:
        if o.type != "MESH" or (pick and not pick(o)):
            continue
        me = o.data.copy()
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        if ratio < 1:
            t = bpy.data.objects.new("t", me)
            bpy.context.scene.collection.objects.link(t)
            t.modifiers.new("d", "DECIMATE").ratio = ratio
            me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(t)
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        parts.append((o.name, me))
    for o in new:
        bpy.data.objects.remove(o)
    pts = [v.co for _, me in parts for v in me.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    k = size / (hi[axis] - lo[axis]) if size else 1
    shift = Matrix.Scale(k, 4) @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z if ground else 0))
    for _, me in parts:
        me.transform(shift)
    LIBRARY[name] = parts
    return parts


def place(name, x, y, z=0.0, turn=0, scale=1.0, group=None):
    for part, me in LIBRARY[name]:
        copy = me.copy()
        copy.transform(AT[0] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
                       @ Matrix.Scale(scale, 4))
        ob = bpy.data.objects.new(part, copy)
        ob["group"] = group(part) if group else GROUP[0]
        bpy.context.scene.collection.objects.link(ob)


def thin_leaves(me, keep, grow):
    """Kurangi helai daun secara acak dan besarkan sisanya: tajuk tetap rimbun, segitiganya jauh berkurang."""
    bm = bmesh.new()
    bm.from_mesh(me)
    seen, drop = set(), []
    for start in bm.faces:
        if start in seen:
            continue
        island, stack = [], [start]
        seen.add(start)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        if rnd.random() > keep:
            drop += island
        else:
            verts = {v for f in island for v in f.verts}
            mid = sum((v.co for v in verts), Vector()) / len(verts)
            for v in verts:
                v.co = mid + (v.co - mid) * grow
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.to_mesh(me)
    bm.free()


def import_all():
    library("truk", "model/truck.glb", size=SCALE * 237.39, axis=0,
            pick=lambda o: not any(s in o.name for s in ("Badge", "Suspension", "Gearknob", "Doorcard", "Cargobox_inner",
                                                         "_inner_UCB", "Numberplate")) or "Cargodoor" in o.name)
    library("kardus", "model/box.glb", pick=lambda o: o.name.startswith("290x290x400_1"))
    library("gas_merah", "model/gas.glb", pick=lambda o: "fire" in o.name, size=0.62, ratio=0.5)
    library("gas_biru", "model/gas.glb", pick=lambda o: "clean" in o.name, size=0.62, ratio=0.5)
    library("palet", "model/pallet.glb", pick=lambda o: "Pallet_1" in o.name, size=1.15, axis=0)
    library("troli", "model/trolley.glb", size=0.98, ratio=0.6)
    for key, word in (("buah1", "AppleCrate"), ("buah2", "LemonCrate"), ("buah3", "RambutanCrate"), ("buah4", "WatermelonCrate")):
        library(key, "model/fruit.glb", pick=lambda o, w=word: o.name.startswith(w), size=0.52, axis=0)
    for key, word in (("krat_biru", "PlasticCrateBlue_"), ("krat_merah", "PlasticCrateRed")):
        library(key, "model/fruit.glb", pick=lambda o, w=word: o.name.startswith(w), size=0.52, axis=0)
    library("kursi", "ph/plastic_monobloc_chair_01/plastic_monobloc_chair_01.gltf", ratio=0.5)
    library("tanaman", "ph/potted_plant_04/potted_plant_04.gltf", ratio=0.6, size=0.75)
    library("ac", "ph/exterior_aircon_unit/exterior_aircon_unit.gltf", ratio=0.12, ground=False,
            pick=lambda o: o.name == "exterior_aircon_unit")
    library("ban", "ph/old_tyre/old_tyre.gltf", ratio=0.5)
    library("sampah", "ph/metal_trash_can/metal_trash_can.gltf", ratio=0.25,
            pick=lambda o: "rust" not in o.name)
    library("semen", "ph/cement_bag/cement_bag.gltf")
    tree = library("mangga", "model/mango.glb", size=5.2, pick=lambda o: "Material.004" not in o.name)  # tanpa buah
    for i, (name, me) in enumerate(tree):
        if name.startswith("leaves"):
            thin_leaves(me, 0.4, 1.45)
        else:
            t = bpy.data.objects.new("t", me)
            bpy.context.scene.collection.objects.link(t)
            t.modifiers.new("d", "DECIMATE").ratio = 0.07
            tree[i] = (name, bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())))
            bpy.data.objects.remove(t)
    # kardus satuan: 1 x 1 x 1, berdiri di nol, tegak lurus sumbu
    name, me = LIBRARY["kardus"][0]
    flat = [(v.co.x, v.co.y) for v in me.vertices]

    def spread(angle):
        c, q = math.cos(angle), math.sin(angle)
        xs, ys = [x * c - y * q for x, y in flat], [x * q + y * c for x, y in flat]
        return (max(xs) - min(xs)) * (max(ys) - min(ys))

    me.transform(Matrix.Rotation(min((math.radians(a / 4) for a in range(360)), key=spread), 4, "Z"))
    pts = [v.co for v in me.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    me.transform(Matrix.Diagonal((*(0.965 / (hi[i] - lo[i]) for i in range(3)), 1))
                 @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))


def carton(x, y, z, w, d, h, turn=0.0):
    _, me = LIBRARY["kardus"][0]
    copy = me.copy()
    copy.transform(AT[0] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((w, d, h, 1)))
    ob = bpy.data.objects.new("kardus", copy)
    ob["group"] = GROUP[0]
    bpy.context.scene.collection.objects.link(ob)


# ---------------------------------------------------------------- tanah dan jalan
X0, X1, Y0, Y1 = -10.5, 10.2, -6.5, 13.3


def ground():
    with within("ROAD"):
        box(X0, X1, Y0, Y1, -0.6, -0.12, "tanah")
        box(X0, X1, -5.95, -2.95, -0.13, -0.05, "aspal")                       # jalan depan
        box(X0 + 0.25, -7.75, -2.96, 7.9, -0.13, -0.045, "aspal")               # jalan samping
        box(-7.75, X1, 1.75, WY - WD / 2 + 0.1, -0.13, -0.02, "beton")         # halaman gudang
        box(-7.75, X1, -2.8, 1.75, -0.13, 0.0, "paving")                       # trotoar dan sela toko
        box(X0, X1, Y0, -6.05, -0.13, -0.03, "rumput")
        box(X0, X1, -6.07, -5.93, -0.13, 0.0, "beton", 0.015)
        box(-7.75, X1, WY - WD / 2 + 0.1, Y1, -0.13, -0.03, "rumput")
        box(X0, -7.75, 7.9, Y1, -0.13, -0.03, "rumput")
        box(X0, X0 + 0.25, -2.95, 7.9, -0.13, -0.03, "rumput")
        x = X0 + 0.5
        while x < X1 - 1.0:                                                    # marka putus-putus
            box(x, x + 1.0, -4.5, -4.4, -0.05, -0.046, "marka")
            x += 2.0
        x, dark = -7.75, False                                                 # kerb hitam putih
        while x < X1 - 0.05:
            box(x, min(x + 0.48, X1), -2.95, -2.8, -0.13, 0.03, "kerb_hitam" if dark else "kerb_putih", 0.02)
            x, dark = x + 0.5, not dark
        y = -2.8
        while y < 1.7:
            box(-7.86, -7.72, y, y + 0.48, -0.13, 0.03, "kerb_hitam" if dark else "kerb_putih", 0.02)
            y, dark = y + 0.5, not dark


# ---------------------------------------------------------------- toko
def rack(length, depth):
    """Rak siku besi; tinggi papannya mengikuti daftar kardus di hero.py."""
    height = 2.62
    for x in (-length / 2, 0, length / 2):
        for y in (-depth / 2 + 0.03, depth / 2 - 0.03):
            box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0, height, "besi")
    for z in (0.16, 1.02, 1.88):
        box(-length / 2 - 0.02, length / 2 + 0.02, -depth / 2, depth / 2, z + 0.02, z + 0.058, "kayu")
        box(-length / 2 - 0.025, length / 2 + 0.025, -depth / 2 - 0.012, -depth / 2 + 0.004, z - 0.01, z + 0.06, "baja")


def awning(kind):
    """Terpal miring yang sedikit melendut, dengan rumbai bergelombang dan rangka pipa."""
    w, y0, y1, z0, z1 = SW + 0.1, -SD / 2 - 0.03, -SD / 2 - 0.78, 3.04, 2.72
    nx, ny = 24, 5
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(ny + 2):
        t = min(j, ny) / ny
        row = []
        for i in range(nx + 1):
            u = i / nx
            sag = 0.05 * math.sin(math.pi * t) * (0.6 + 0.4 * math.sin(u * math.pi * 4) ** 2)
            x, y, z = -w / 2 + u * w, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t - sag
            if j > ny:
                y, z = y1 - 0.015 + 0.012 * math.sin(i * 1.7), z1 - 0.2 - 0.03 * abs(math.sin(u * math.pi * 12))
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny + 1):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]))
            for loop, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[layer].uv = (a / nx * 3.5, -b / ny * 0.9)
    ob = add(bm, "terpal_" + kind.lower(), uv=None, smooth=True)
    solid = ob.modifiers.new("tebal", "SOLIDIFY")
    solid.thickness = 0.012
    for x in (-w / 2 + 0.06, 0, w / 2 - 0.06):
        tube((x, y0, z0 - 0.06), (x, y1, z1 - 0.05), 0.016, "baja", 6)
        tube((x, y0, 2.45), (x, y1 + 0.1, z1 - 0.05), 0.013, "baja", 6)
    tube((-w / 2, y1, z1 - 0.04), (w / 2, y1, z1 - 0.04), 0.016, "baja", 6)


def shop(kind):
    wall, roof = "dinding_" + kind.lower(), {"A": "seng_a", "B": "seng_b", "C": "seng_a"}[kind]
    hw, hd, t = SW / 2, SD / 2, 0.16
    box(-hw - 0.05, hw + 0.05, -hd - 0.3, hd + 0.05, 0, FLOOR - 0.012, "beton", 0.012)
    box(-hw + 0.02, hw - 0.02, -hd - 0.02, hd - 0.02, 0.02, FLOOR, "lantai")
    box(-hw, hw, hd - t, hd, FLOOR, SH, wall)
    box(hw - t, hw, -hd, hd - t, FLOOR, SH, wall)
    box(-hw, -hw + t, -0.55, hd - t, FLOOR, 0.72, wall)                        # sisi kiri terbuka
    box(-hw - 0.05, -hw + t + 0.05, -0.58, hd - t, 0.72, 0.76, "kayu", 0.006)
    for x in (-hw + 0.1, hw - 0.1):
        box(x - 0.1, x + 0.1, -hd, -hd + 0.2, FLOOR, SH - 0.3, wall, 0.01)
    box(-hw, hw, -hd, -hd + 0.18, 2.78, SH, wall)
    box(-hw, -hw + t, -hd + 0.18, hd - t, 2.92, SH, wall)
    # pintu gulung yang sedang terbuka
    tube((-hw + 0.22, -hd + 0.34, 2.72), (hw - 0.22, -hd + 0.34, 2.72), 0.15, "rolling", 16)
    box(-hw + 0.2, hw - 0.2, -hd + 0.2, -hd + 0.23, 2.5, 2.8, "rolling")
    box(-hw + 0.2, hw - 0.2, -hd + 0.19, -hd + 0.24, 2.46, 2.51, "baja")
    for x in (-hw + 0.21, hw - 0.21):
        box(x - 0.02, x + 0.02, -hd + 0.18, -hd + 0.25, FLOOR, 2.7, "baja")
    # atap seng
    yf, yb, zf, zb = -hd - 0.3, hd + 0.28, SH + 0.02, SH + 0.62
    prism([(yf, zf), (yb, zb), (yb, zb + 0.03), (yf, zf + 0.03)], -hw - 0.2, hw + 0.2, roof)
    for x0, x1 in ((-hw, -hw + t), (hw - t, hw)):
        prism([(-hd, SH - 0.01), (hd, SH - 0.01), (hd, SH + 0.52)], x0, x1, wall)
    box(-hw, hw, hd - t, hd, SH - 0.01, SH + 0.54, wall)
    for x in (-hw - 0.2, hw + 0.2):
        prism([(yf, zf - 0.09), (yb, zb - 0.09), (yb, zb + 0.05), (yf, zf + 0.05)], x - 0.015, x + 0.015, "kayu")
    box(-hw - 0.2, hw + 0.2, yf - 0.02, yf, zf - 0.1, zf + 0.03, "kayu")
    for i in range(1, 4):
        y = yf + (yb - yf) * i / 4
        z = zf + (zb - zf) * i / 4
        box(-hw - 0.18, hw + 0.18, y - 0.03, y + 0.03, z - 0.07, z - 0.005, "kayu")
    # papan nama di depan atap
    box(-1.75, 1.75, yf - 0.08, yf - 0.03, zf + 0.05, zf + 0.65, "baja", 0.008)
    plate(-1.73, 1.73, yf - 0.083, zf + 0.07, zf + 0.63, "papan_" + kind.lower())
    for x in (-1.3, 1.3):
        tube((x, yf - 0.03, zf + 0.5), (x, yf + 0.55, zf + 0.17), 0.014, "besi", 6)
    awning(kind)
    for x in (-1.0, 1.0):                                                      # lampu TL
        box(x - 0.6, x + 0.6, -0.14, -0.06, SH - 0.16, SH - 0.12, "kusen")
        box(x - 0.56, x + 0.56, -0.12, -0.08, SH - 0.2, SH - 0.16, "lampu")
    with within(at=(-0.12, hd - 0.18 - 0.36, FLOOR)):
        rack(3.95, 0.66)
    with within(at=(hw - 0.18 - 0.33, -0.32, FLOOR), turn=-90):
        rack(1.45, 0.6)
    front = -hd - 0.62
    if kind == "A":
        place("krat_biru", -1.15, -0.5, FLOOR, 4)
        place("krat_merah", -1.16, -0.5, FLOOR + 0.24, -3)
        place("gas_merah", 1.55, front, 0, 20)
        place("gas_biru", 1.92, front + 0.04, 0, 80)
        place("kursi", -1.15, front - 0.05, 0, 14)
        place("tanaman", -hw - 0.02, front, 0, 30)
    elif kind == "B":
        place("palet", -2.35, -hd - 0.55, 0, 0, 1.0)
        gallon(hw - 0.1, front)
        gallon(hw - 0.48, front - 0.04)
        place("troli", 0.4, front - 0.12, 0, 90)
    else:
        for i, (key, x) in enumerate((("buah1", -1.45), ("buah2", -0.86), ("buah3", -0.27))):
            place(key, x, front + 0.12, 0.32, 0)
            box(x - 0.27, x + 0.27, front - 0.1, front + 0.34, 0, 0.32, "kayu")
        place("krat_merah", -0.95, -0.5, FLOOR, 0)
        place("kursi", 1.6, front, 0, -22)
        place("tanaman", hw + 0.12, front + 0.1, 0, 200, 1.1)


def gallon(x, y):
    tube((x, y, 0.0), (x, y, 0.36), 0.14, "galon", 18)
    tube((x, y, 0.36), (x, y, 0.42), 0.14, "galon", 18, 0.05)
    tube((x, y, 0.42), (x, y, 0.49), 0.035, "kusen", 10)


# ---------------------------------------------------------------- gudang
def warehouse():
    hw, hd, base = WW / 2, WD / 2, 0.95
    ridge = WH + 1.05
    box(-hw - 0.08, hw + 0.08, -hd - 0.08, hd + 0.08, -0.02, 0.5, "beton", 0.02)
    doors, dw, top = (-2.75, 0.0, 2.75), 2.05, 3.05
    edges = [-hw] + [e for d in doors for e in (d - dw / 2, d + dw / 2)] + [hw]
    for i in range(0, len(edges), 2):
        box(edges[i], edges[i + 1], -hd, -hd + 0.18, 0.5, base, "beton")
        box(edges[i], edges[i + 1], -hd + 0.03, -hd + 0.15, base, top, "panel_gudang")
    box(-hw, hw, -hd + 0.03, -hd + 0.15, top, WH, "panel_gudang")
    for x0, x1 in ((-hw, -hw + 0.12), (hw - 0.12, hw)):
        box(x0 - 0.02, x1 + 0.02, -hd + 0.18, hd, 0.5, base, "beton")
        prism([(-hd + 0.15, base), (hd - 0.12, base), (hd - 0.12, WH), (0, ridge - 0.05), (-hd + 0.15, WH)], x0, x1, "panel_gudang")
    box(-hw, hw, hd - 0.12, hd, 0.5, WH, "panel_gudang")
    for x in (-hw, hw):                                                        # sudut dan talang tegak
        box(x - 0.05, x + 0.05, -hd - 0.02, -hd + 0.1, 0.5, WH, "kusen")
        tube((x * 0.985, -hd - 0.08, 0.3), (x * 0.985, -hd - 0.08, WH - 0.05), 0.045, "kusen", 8)
    # atap pelana, bubungan, talang, ventilasi putar
    over = 0.35
    for s in (-1, 1):
        zo = WH - over * (ridge - WH) / hd
        prism([(s * (hd + over), zo), (0, ridge), (0, ridge + 0.05), (s * (hd + over), zo + 0.05)], -hw - 0.3, hw + 0.3, "atap_gudang")
        box(-hw - 0.3, hw + 0.3, *sorted((s * (hd + over), s * (hd + over + 0.13))), zo - 0.08, zo + 0.05, "kusen")
    box(-hw - 0.32, hw + 0.32, -0.16, 0.16, ridge + 0.02, ridge + 0.08, "baja", 0.02)
    for x in (-2.6, 0.2, 3.0):
        z = ridge - 0.9 * (ridge - WH) / hd
        tube((x, -0.9, z), (x, -0.9, z + 0.28), 0.17, "baja", 14)
        tube((x, -0.9, z + 0.26), (x, -0.9, z + 0.5), 0.26, "baja", 14, 0.12)
    # pintu gulung; yang tengah terbuka
    for i, d in enumerate(doors):
        low = 2.55 if i == 1 else 0.5
        box(d - dw / 2, d + dw / 2, -hd + 0.07, -hd + 0.1, low, top, "rolling")
        box(d - dw / 2, d + dw / 2, -hd + 0.05, -hd + 0.12, low - 0.02, low + 0.07, "baja")
        for x in (d - dw / 2, d + dw / 2):
            box(x - 0.06, x + 0.06, -hd - 0.03, -hd + 0.16, 0.5, top + 0.06, "kusen", 0.008)
        box(d - dw / 2 - 0.06, d + dw / 2 + 0.06, -hd - 0.03, -hd + 0.16, top, top + 0.12, "kusen", 0.008)
        for x in (d - 0.7, d + 0.7):
            box(x - 0.09, x + 0.09, -hd - 0.78, -hd - 0.68, 0.12, 0.42, "karet", 0.015)
    box(-hw + 0.1, hw - 0.1, -hd - 0.7, -hd, -0.02, 0.5, "beton", 0.02)          # lantai bongkar muat
    for i in range(3):
        box(hw - 0.9, hw - 0.12, -hd - 0.98 - 0.26 * i, -hd - 0.68 - 0.26 * i, -0.02, 0.36 - 0.13 * i, "beton", 0.01)
    # kanopi
    prism([(-hd + 0.05, 3.5), (-hd - 1.15, 3.24), (-hd - 1.15, 3.28), (-hd + 0.05, 3.54)], -hw + 0.1, hw - 0.1, "atap_gudang")
    box(-hw + 0.1, hw - 0.1, -hd - 1.17, -hd - 1.13, 3.18, 3.3, "baja")
    for x in (-hw + 0.25, -1.38, 1.38, hw - 0.25):
        tube((x, -hd, 3.95), (x, -hd - 1.1, 3.28), 0.02, "baja", 6)
    plate(-2.4, 2.4, -hd - 1.185, 3.34, 3.94, "papan_gudang")
    box(-2.43, 2.43, -hd - 1.182, -hd - 1.14, 3.31, 3.97, "baja")
    for x in (-2.0, 0, 2.0):
        tube((x, -hd - 1.14, 3.85), (x, -hd - 0.3, 3.42), 0.018, "besi", 6)
    # dalam pintu tengah
    box(-1.9, 1.9, -hd + 2.3, -hd + 2.36, 0.5, 3.4, "gelap")
    with within(at=(0, -hd + 1.55, 0.5)):
        rack(1.95, 0.7)
        for level, count in ((0.22, 3), (1.08, 3), (1.94, 2)):
            for i in range(count):
                carton(-0.64 + i * 0.64, 0, level, 0.56, 0.5, 0.52 if level < 1.9 else 0.4, rnd.uniform(-0.05, 0.05))
    pallet_load(0.42, -hd + 0.62, 0.5, 2, 1.0)
    # samping kanan: jendela dan AC
    for y in (-1.35, 0.15, 1.6):
        box(hw - 0.02, hw + 0.03, y - 0.5, y + 0.5, 2.5, 3.15, "kusen", 0.01)
        box(hw + 0.02, hw + 0.036, y - 0.44, y + 0.44, 2.56, 3.09, "gelap")
        box(hw + 0.03, hw + 0.045, y - 0.015, y + 0.015, 2.56, 3.09, "kusen")
    for y in (-0.7, 0.9):
        with within(at=(hw + 0.22, y, 1.75), turn=90):
            place("ac", 0, 0, 0)


def pallet_load(x, y, z, layers, scale=1.0):
    place("palet", x, y, z, 0, scale)
    for k in range(layers):
        for i, j in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            if k == layers - 1 and (i, j) == (1, -1):
                continue
            carton(x + i * 0.275, y + j * 0.21, z + 0.14 + k * 0.4, 0.53, 0.4, 0.4, rnd.uniform(-0.04, 0.04))


def static():
    with within("STATIC"):
        pallet_load(-5.9, 4.4, -0.02, 3)
        pallet_load(-4.3, 5.6, -0.02, 2)
        pallet_load(6.6, 4.9, -0.02, 2)
        place("troli", 4.9, 4.4, -0.02, 35)
        for i in range(3):
            place("semen", 7.9, 5.6, -0.02 + i * 0.17, 90 + i * 4)
        for i in range(3):
            tyre = Matrix.Rotation(math.pi / 2, 4, "X")
            for part, me in LIBRARY["ban"]:
                copy = me.copy()
                copy.transform(Matrix.Translation((6.3, 6.5, 0.06 + i * 0.165)) @ tyre @ Matrix.Translation((0, 0, -0.3)))
                ob = bpy.data.objects.new(part, copy)
                ob["group"] = "STATIC"
                bpy.context.scene.collection.objects.link(ob)
        place("sampah", 8.6, -2.25, 0, 25)
        # pohon di tanah berumput
        place("mangga", -6.1, 10.7, -0.05, 20, 1.0)
        place("mangga", 8.1, 9.3, -0.05, 140, 0.86)
        # menara air
        tx, ty = 8.9, 5.0
        for dx in (-0.55, 0.55):
            for dy in (-0.55, 0.55):
                box(tx + dx - 0.04, tx + dx + 0.04, ty + dy - 0.04, ty + dy + 0.04, -0.02, 2.3, "besi")
        for z in (0.9, 2.2):
            for s in (-0.55, 0.55):
                box(tx - 0.55, tx + 0.55, ty + s - 0.025, ty + s + 0.025, z, z + 0.06, "besi")
                box(tx + s - 0.025, tx + s + 0.025, ty - 0.55, ty + 0.55, z, z + 0.06, "besi")
        box(tx - 0.66, tx + 0.66, ty - 0.66, ty + 0.66, 2.28, 2.34, "kayu")
        for i in range(7):
            tube((tx, ty, 2.34 + i * 0.17), (tx, ty, 2.34 + i * 0.17 + 0.15), 0.56, "toren", 28)
            tube((tx, ty, 2.34 + i * 0.17 + 0.14), (tx, ty, 2.34 + i * 0.17 + 0.18), 0.535, "toren", 28)
        tube((tx, ty, 3.53), (tx, ty, 3.72), 0.56, "toren", 28, 0.24)
        tube((tx, ty, 3.72), (tx, ty, 3.78), 0.24, "besi", 20)
        # tiang listrik beton dengan lampu jalan
        px, py = 9.55, -2.35
        tube((px, py, 0), (px, py, 6.4), 0.12, "beton", 14, 0.075)
        box(px - 0.04, px + 0.04, py - 0.75, py + 0.75, 5.95, 6.05, "besi")
        for dy in (-0.65, -0.3, 0.3, 0.65):
            tube((px, py + dy, 6.05), (px, py + dy, 6.2), 0.04, "kusen", 8, 0.025)
        tube((px, py, 5.4), (px - 0.9, py - 0.75, 5.75), 0.025, "baja", 8)
        box(px - 1.25, px - 0.85, py - 0.95, py - 0.7, 5.7, 5.78, "baja", 0.02)


def truck(at, turn, group):
    x, y, z = at
    place("truk", x, y, -0.05 + z, turn, group=group)


# ---------------------------------------------------------------- gabung dan ekspor
def merge():
    """Satu mesh per (grup, bahan) supaya jumlah gambar per bingkai sedikit."""
    dg = bpy.context.evaluated_depsgraph_get()
    piles = {}
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        if o.modifiers:
            old = o.data
            o.data = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            o.modifiers.clear()
            bpy.data.meshes.remove(old)
        piles.setdefault((o["group"], o.data.materials[0].name), []).append(o)
    out = []
    for (group, name), objects in sorted(piles.items()):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objects:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        if len(objects) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = o.data.name = f"{group}__{name}"
        out.append(o)
    return out


def drop_hidden(objects):
    """Buang sisi bawah benda yang menempel di tanah; tidak pernah terlihat dan hanya memakan peta bayangan."""
    for o in objects:
        if o["group"] in ("VAN", "WHEEL_F", "WHEEL_R", "CARTON"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        gone = [f for f in bm.faces if f.normal.z < -0.98 and max(v.co.z for v in f.verts) < 0.06]
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        bm.to_mesh(o.data)
        bm.free()


def triangles(objects):
    total = 0
    for o in objects:
        o.data.calc_loop_triangles()
        total += len(o.data.loop_triangles)
    return total


NO_AO = ("VAN", "WHEEL_F", "WHEEL_R", "CARTON")


def wants_ao(o):
    return o["group"] not in NO_AO and not any(s in o.data.materials[0].name for s in ("daun", "Material.0", "plant", "gelap", "lampu"))


def bake_ao(objects, path, size=1536):
    chosen = [o for o in objects if wants_ao(o)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in chosen:
        o.data.uv_layers.new(name="AO")
        o.data.uv_layers.active = o.data.uv_layers["AO"]
        o.select_set(True)
    bpy.context.view_layer.objects.active = chosen[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0008, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("AO", size, size)
    for m in {o.data.materials[0] for o in chosen}:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.name, n.image = "AO_TARGET", img
        m.node_tree.nodes.active = n
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.world.light_settings.distance = 2.6
    sc.render.bake.margin = 6
    for o in objects:                                      # truk dan kardus contoh berdiri di titik nol: jangan ikut membayangi
        o.hide_render = o["group"] in NO_AO
    bpy.ops.object.bake(type="AO", uv_layer="AO")
    for o in objects:
        o.hide_render = False
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    for m in bpy.data.materials:
        n = m.node_tree and m.node_tree.nodes.get("AO_TARGET")
        if n:
            m.node_tree.nodes.remove(n)
    for o in chosen:
        o.data.uv_layers.active = o.data.uv_layers["UVMap"]
        o.data.uv_layers["UVMap"].active_render = True
    print("AO", path, len(chosen), "mesh")


def shrink_images(limit=512):
    """Tekstur model unduhan dikecilkan; yang disiapkan textures.py dibiarkan."""
    for img in bpy.data.images:
        if img.size[0] > limit and "siap" not in img.filepath.replace("\\", "/") and img.name not in ("AO",):
            k = limit / max(img.size)
            img.scale(max(1, int(img.size[0] * k)), max(1, int(img.size[1] * k)))
            img.pack()


def tidy_materials():
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not b:
            continue
        if m.name == "Material.001":                      # daun mangga: dua sisi, tepi dipotong alfa
            m.use_backface_culling = False
            m.name = "daun"
            tex = image_node(m, os.path.join(ASSETS, "siap", "daun.png"), True)
            m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
            m.node_tree.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
            b.inputs["Roughness"].default_value = 0.6
        elif m.name == "Cardboard_Box_Mat":
            tex = image_node(m, os.path.join(ASSETS, "siap", "kardus.png"), True)
            m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = 0.85
            for l in list(b.inputs["Metallic"].links) + list(b.inputs["Roughness"].links):
                m.node_tree.links.remove(l)
            b.inputs["Metallic"].default_value = 0
        elif m.name not in MATS:
            m.use_backface_culling = "GLASS" not in m.name.upper()
        if m.name != "daun" and "plant" not in m.name:    # selain daun semuanya buram
            for l in list(b.inputs["Alpha"].links):
                m.node_tree.links.remove(l)
        if "GLASS_CLEAN" in m.name:                       # kaca kabin gelap, tanpa urutan transparansi
            for socket in ("Base Color", "Alpha", "Metallic", "Roughness"):
                for l in list(b.inputs[socket].links):
                    m.node_tree.links.remove(l)
            b.inputs["Base Color"].default_value = (0.012, 0.016, 0.017, 1)
            b.inputs["Alpha"].default_value, b.inputs["Metallic"].default_value = 1, 0.0
            b.inputs["Roughness"].default_value = 0.06
            m.use_backface_culling = True


def empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    return e


def export(objects, slots, path):
    groups = {}
    axle = {}
    for name in ("WHEEL_F", "WHEEL_R"):
        pts = [v.co for o in objects if o["group"] == name for v in o.data.vertices]
        axle[name] = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])
    print("RODA", {k: tuple(round(c, 3) for c in v) for k, v in axle.items()})
    for o in objects:
        g = o["group"]
        if g not in groups:
            groups[g] = empty(g)
        if g in axle:
            o.data.transform(Matrix.Translation(-axle[g]))
        o.parent = groups[g]
    for name, at in axle.items():
        groups[name].parent = groups["VAN"]
        groups[name].location = at
    groups["VAN"].location = VAN
    for name, loc in ANCHORS.items():
        empty(name, loc)
    for key, data in slots.items():
        e = empty("STOCK_" + key)
        e["slots"] = json.dumps(data["slots"], separators=(",", ":"))
        e["base"], e["shelf"] = data["base"], data["shelf"]
    for o in bpy.context.scene.objects:
        if "group" in o:
            del o["group"]
    for e in [o for o in bpy.context.scene.objects if o.type in ("CAMERA", "LIGHT")]:
        bpy.data.objects.remove(e)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(path), export_format="GLB", export_yup=True, export_cameras=False, export_lights=False,
        export_texcoords=True, export_normals=True, export_extras=True, export_image_format="WEBP", export_image_quality=78,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14, export_draco_texcoord_quantization=14)
    print("GLB", os.path.getsize(path) // 1024, "KB")


# ---------------------------------------------------------------- gambar diam
def photograph(path, res, az, el, width, target, lens=70, transparent=True, samples=48):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = samples
    sc.eevee.use_raytracing = True
    sc.eevee.use_shadows = True
    sc.render.film_transparent = transparent
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    nt = sc.world.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(ASSETS, "langit.hdr"), check_existing=True)
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 3.6, 0.02, (1.0, 0.93, 0.82)
    sun.rotation_euler = Vector((24, 16, -22)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens, cam.data.clip_end = lens, 500
    a, e = math.radians(az), math.radians(el)
    way = Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))
    cam.location = Vector(target) + way * width / (2 * 18 / lens)
    cam.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(sun)
    print("GAMBAR", path)


def main():
    network.r.reset()
    network.STOCK.clear()
    network.build()                                       # hanya untuk daftar posisi kardus
    slots = {k: {**v, "slots": [list(s) for s in v["slots"]]} for k, v in network.STOCK.items()}
    for key, data in slots.items():
        for s in data["slots"]:
            s[0], s[6] = round(2 * POS[key][0] - s[0], 3), round(-s[6], 3)
            if s[7]:                                      # setengahnya diputar supaya tulisannya tidak seragam
                s[6] = round(s[6] + math.pi, 3)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.world = bpy.data.worlds.new("langit")
    if not bpy.context.scene.world.node_tree:
        bpy.context.scene.world.use_nodes = True
    import_all()
    ground()
    for key, (x, y) in POS.items():
        with within("SHOP_" + key, (x, y, 0)):
            shop(key)
    with within("WAREHOUSE", (WX, WY, 0)):
        warehouse()
    static()

    def van_part(name):
        if name.startswith("wheel_F"):
            return "WHEEL_F"
        return "WHEEL_R" if name.startswith("wheel_R") else "VAN"

    if ARGS.preview or ARGS.closing:
        done = bool(ARGS.closing)
        truck(VAN_AT_A if done else VAN, 0 if done else -90, lambda _: "VAN")
        for key, data in slots.items():
            count = {"A": 24, "B": 26, "C": 22}[key] if done else data["base"]
            with within("STOK"):
                for x, y, z, w, d, h, turn, _ in data["slots"][:count]:
                    carton(x, y, z, w, d, h, turn)
        tidy_materials()
        print("SEGITIGA", triangles(merge()))
        if done:
            photograph(ARGS.closing, (2000, 1080), -22, 20, 30.5, (0.5, 2.6, 1.5), 60)
        else:
            photograph(ARGS.preview, (1600, 1200), -22, 25, 27.0, (-0.1, 3.0, 1.0), samples=24)
        return
    truck((0, 0, 0), 0, van_part)
    with within("CARTON"):
        carton(0, 0, 0, 1, 1, 1)
    tidy_materials()
    objects = merge()
    drop_hidden(objects)
    print("SEGITIGA", triangles(objects), "mesh", len(objects))
    for o in sorted(objects, key=lambda o: -len(o.data.polygons))[:12]:
        print("   ", o.name, len(o.data.polygons))
    if ARGS.ao:
        bake_ao(objects, os.path.abspath(ARGS.ao))
    shrink_images()
    export(objects, slots, ARGS.glb)


main()
