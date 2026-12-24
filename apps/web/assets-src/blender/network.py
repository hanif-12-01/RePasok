"""Panggung hero V3: gudang di belakang, Toko A/B/C di depan, satu alas.

Ekspor GLB untuk three.js (dari akar repo):
  blender --background --factory-startup --python apps/web/assets-src/blender/network.py -- \
      --glb apps/web/public/landing/v3/network.glb
Gambar diam (poster dan wireframe):
  blender ... --python apps/web/assets-src/blender/network.py -- --still <dir>

Kontrak node GLB: WAREHOUSE, SHOP_A, SHOP_B, SHOP_C, VAN (poros di tengah badan, anak WHEEL_F dan
WHEEL_R berporos di as), ROAD, STATIC, CARTON (satu kardus 1x1x1 untuk instancing), dan titik
ANCHOR_WAREHOUSE / ANCHOR_SHOP_A / ANCHOR_SHOP_B / ANCHOR_SHOP_C untuk label HTML.
STOCK_A / STOCK_B / STOCK_C menyimpan daftar kardus di extras `slots` (JSON, sumbu Blender):
[x, y, z, lebar, dalam, tinggi, putar, corak], berurutan dari yang pertama terisi. `shelf` = kardus
sampai kapasitas penuh, `base` = yang tampil di hero; sisanya kelebihan di area penerimaan.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)

ap = argparse.ArgumentParser()
ap.add_argument("--glb")
ap.add_argument("--still")
ARGS = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

# hero.py dan render.py membaca sys.argv saat diimpor
sys.argv = ["blender", "--", "--out", ARGS.still or HERE]

import bpy  # noqa: E402
import hero  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

r = hero.r
slab = hero.slab
r.PALETTE.update({"base": "#C9D2C4", "base_side": "#2E5042", "lane": "#728079", "stripe": "#EEF1E8"})

POS = {"A": (-5.2, 0.0), "B": (0.0, -0.3), "C": (5.3, 0.0)}
WAREHOUSE = (0.6, 9.8)
ANCHORS = {
    "ANCHOR_WAREHOUSE": (WAREHOUSE[0], WAREHOUSE[1] - 2.4, 5.0),
    **{f"ANCHOR_SHOP_{k}": (x, y - hero.SD / 2, hero.SH + 0.7) for k, (x, y) in POS.items()},
}
CENTRES = {"warehouse": (*WAREHOUSE, 2.4), **{k: (x, y, hero.SH / 2) for k, (x, y) in POS.items()}}


VAN = (-2.9, 6.3, -0.02)           # di dok, menghadap jalan samping
VAN_AT_A = (-4.9, -3.55, -0.02)    # berhenti di depan Toko A (hanya sesudah disahkan)
AXLES = {"WHEEL_R": -0.98, "WHEEL_F": 1.05}
BUCKET = [None]          # nama grup khusus untuk objek yang sedang dibuat
STOCK = {}               # toko -> daftar kardus
real_link, real_carton, real_cyl = r.link, r.carton, r.cyl


def link(obj):
    out = real_link(obj)
    if BUCKET[0]:
        obj["bucket"] = BUCKET[0]
    return out


r.link = link


def stocked_shop(key):
    """Toko dengan rak penuh; kardusnya dicatat, bukan dibuat, supaya jumlahnya bisa diatur."""
    cartons = []

    def record(x, y, z, w, d, h, rz=0.0, shade=0):
        bpy.context.view_layer.update()
        parent = r.PARENT[0].matrix_world if r.PARENT[0] else Matrix.Identity(4)
        at = parent @ Vector((x, y, z))
        turn = parent.to_euler().z + rz
        cartons.append([round(v, 3) for v in (*at, w, d, h, turn)] + [shade])

    r.carton = record
    try:
        with r.group("SHOP_" + key, (*POS[key], 0.0)):
            hero.shop(key, "full" if key != "B" else None)
    finally:
        r.carton = real_carton
    x0, y0 = POS[key]
    front = [c for c in cartons if c[1] < y0 - hero.SD / 2]       # palet di trotoar
    floor = [c for c in cartons if c not in front and c[1] < y0 - 0.4 and c[0] > x0 + 0.2]
    rack = [c for c in cartons if c not in front and c not in floor]
    small = [c for c in rack if c[5] == 0.32]                      # kardus kecil di atas kardus lain
    main = [c for c in rack if c[5] != 0.32]
    level = lambda c: round(c[2] - 0.3)  # noqa: E731
    main.sort(key=lambda c: (level(c), -c[1], c[0]))
    if key == "A":    # hero: rak hampir kosong, tersebar
        base = [main[i] for i in (0, 4, 9, 12, 17)]
    elif key == "C":  # hero: terisi sedang
        base = [c for c in main if level(c) == 0] + [c for c in main if level(c) == 1][:5]
    else:
        base = main + small + floor + front
    first = [c for c in base if c in main]
    rest = [c for c in main if c not in first]
    slots = first + rest + small + floor + front
    STOCK[key] = {"slots": slots, "base": len(base), "shelf": len(slots) - len(front)}


def build(van=VAN, heading=0):
    STOCK.clear()
    with r.group("STATIC"):
        slab(-10.0, 10.0, -6.4, 13.4, -0.75, -0.18, "base_side", 0.22)
        slab(-9.8, 9.8, -6.2, 13.2, -0.2, -0.02, "base", 0.08)
        with r.group("forklift", (4.6, 5.0, 0.0), 200):
            r.forklift()
        r.pallet_stack(-5.6, 4.3, 0.0, 2, 3)
        r.tree(-7.4, 9.4, 0.0, 1.05)
        r.tree(8.3, 7.0, 0.0, 0.95)
        r.tree(8.6, 1.6, 0.0, 0.75)
    with r.group("ROAD"):
        slab(-9.8, 9.8, -5.3, -2.9, -0.03, -0.008, "lane", 0.0)          # jalan depan
        slab(-9.7, 7.0, 3.1, 7.1, -0.03, -0.006, "lane", 0.0)            # pelataran gudang
        slab(-9.7, -7.9, -3.0, 3.2, -0.03, -0.009, "lane", 0.0)          # jalan samping menuju depan toko
        for x, _ in POS.values():
            slab(x - 0.8, x + 0.8, 1.4, 3.2, -0.03, -0.007, "lane", 0.0)  # jalur ke tiap toko
        x = -9.4
        while x < 9.0:
            slab(x, x + 0.8, -4.15, -4.05, -0.01, 0.0, "stripe", 0.0)
            x += 1.7
    with r.group("WAREHOUSE", (*WAREHOUSE, 0.0), scale=1.05):
        r.warehouse()
    for key in POS:
        stocked_shop(key)

    def wheel(c, radius, h, m, axis="z", **kw):
        if axis == "y" and radius < 0.38:
            BUCKET[0] = "WHEEL_F" if c[0] > 0 else "WHEEL_R"
        real_cyl(c, radius, h, m, axis=axis, **kw)
        BUCKET[0] = None

    r.cyl = wheel
    try:
        with r.group("VAN", van, heading):
            r.van("forest", "ivory")
            for name, x in AXLES.items():       # jari-jari supaya putaran roda terlihat
                BUCKET[0] = name
                for side in (-1, 1):
                    for turn in (0, 90):
                        r.box(x, side * 0.852, 0.34 - 0.02, 0.27, 0.02, 0.04, "steel", bevel=0.004,
                              rot=(0, math.radians(turn), 0))
                BUCKET[0] = None
    finally:
        r.cyl = real_cyl
        BUCKET[0] = None
    bpy.context.view_layer.update()


def place_cartons(counts):
    """Kardus sungguhan untuk gambar diam: bawaan memakai jumlah yang tampil di hero."""
    for key, data in STOCK.items():
        for x, y, z, w, d, h, turn, shade in data["slots"][:counts.get(key, data["base"])]:
            real_carton(x, y, z, w, d, h, turn, shade)


def root(o):
    if "bucket" in o:
        return o["bucket"]
    while o.parent:
        o = o.parent
    return o.name


def pivot(name):
    x, y, z = VAN
    if name == "VAN":
        return Vector(VAN)
    if name in AXLES:
        return Vector((x + AXLES[name], y, z + 0.34))
    return Vector((0, 0, 0))


def merge():
    """Gabungkan mesh per (grup, material) supaya draw call sedikit; normal asli dipertahankan."""
    scene = bpy.context.scene
    meshes = [o for o in scene.objects if o.type == "MESH"]
    for o in meshes:  # satu segmen bevel cukup untuk layar
        for m in o.modifiers:
            if m.type == "BEVEL":
                m.segments = 1
    dg = bpy.context.evaluated_depsgraph_get()
    buckets = {}
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = o.matrix_world
        nm = mw.to_3x3().inverted_safe().transposed()
        flip = mw.determinant() < 0
        b = buckets.setdefault((root(o), me.materials[0].name), {"v": [], "f": [], "n": []})
        base = len(b["v"])
        shift = pivot(root(o))
        b["v"].extend(tuple(mw @ v.co - shift) for v in me.vertices)
        for t in me.loop_triangles:
            face = [base + i for i in t.vertices]
            normals = [tuple((nm @ Vector(n)).normalized()) for n in t.split_normals]
            if flip:
                face.reverse()
                normals.reverse()
            b["f"].append(face)
            b["n"].extend(normals)
        ev.to_mesh_clear()

    for o in list(scene.objects):
        bpy.data.objects.remove(o)

    def empty(name, loc=(0, 0, 0)):
        e = bpy.data.objects.new(name, None)
        scene.collection.objects.link(e)
        e.location = loc
        return e

    groups, triangles = {}, 0
    for (group, material), b in sorted(buckets.items()):
        if group not in groups:
            groups[group] = empty(group, pivot(group))
        me = bpy.data.meshes.new(f"{group}__{material}")
        me.from_pydata(b["v"], [], b["f"])
        me.materials.append(bpy.data.materials[material])
        me.normals_split_custom_set(b["n"])
        ob = bpy.data.objects.new(me.name, me)
        scene.collection.objects.link(ob)
        ob.parent = groups[group]
        triangles += len(b["f"])
    for name in AXLES:
        groups[name].parent = groups["VAN"]
        groups[name].location = pivot(name) - pivot("VAN")
    groups["VAN"].rotation_euler = (0, 0, math.pi)  # di dok kendaraan menghadap ke kiri
    for name, loc in ANCHORS.items():
        empty(name, loc)
    for key, data in STOCK.items():
        e = empty("STOCK_" + key)
        e["slots"] = json.dumps(data["slots"], separators=(",", ":"))
        e["base"], e["shelf"] = data["base"], data["shelf"]
        print("STOCK", key, len(data["slots"]), "kardus, hero", data["base"], ", rak penuh", data["shelf"])
    print("MERGED", len(meshes), "objects ->", len(buckets), "meshes,", triangles, "triangles")


def export_glb(path):
    r.reset()
    build()
    with r.group("CARTON"):
        real_carton(0, 0, 0, 1, 1, 1)
    bpy.context.view_layer.update()
    merge()
    for m in bpy.data.materials:  # specular bawaan: three.js cukup memakai material standar
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_cameras=False, export_lights=False,
        export_texcoords=False, export_extras=True, export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=7)
    print("GLB", path, os.path.getsize(path), "bytes")


def still(name, out, res, az, el, width, target, van=VAN, heading=180, counts={}):
    r.reset()
    hero.setup(res, 64)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 64
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Strength"].default_value = 0.75
    sc.view_settings.exposure = -0.22
    build(van, heading)
    place_cartons(counts)
    cam = hero.camera(dict(lens=135, shift=(0.0, 0.0), az=az, el=el, target=target, width=width), res)

    def at(point):
        p = world_to_camera_view(sc, cam, Vector(point))
        return {"x": round(p.x, 4), "y": round(1 - p.y, 4)}

    points = {}
    for k, v in ANCHORS.items():
        node = "warehouse" if k == "ANCHOR_WAREHOUSE" else k[-1]
        middle = at(CENTRES[node])
        points[node] = {**at(v), "cx": middle["x"], "cy": middle["y"]}
    with open(os.path.join(out, name + ".json"), "w") as fh:
        json.dump(points, fh)
    sc.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("STILL", name)


if __name__ == "__main__":
    if ARGS.glb:
        export_glb(ARGS.glb)
    if ARGS.still:
        out_dir = os.path.abspath(ARGS.still)
        os.makedirs(out_dir, exist_ok=True)
        still("stage-desktop", out_dir, (1600, 1200), 20, 28, 25.6, (-0.55, 3.2, 1.2))
        still("stage-mobile", out_dir, (1170, 960), 15, 31, 24.64, (-0.73, 3.2, 1.1))
        still("closing", out_dir, (2000, 1080), 16, 25, 28.0, (-0.3, 3.0, 1.2),
              van=VAN_AT_A, heading=0, counts={"A": 24, "B": 26, "C": 22})
