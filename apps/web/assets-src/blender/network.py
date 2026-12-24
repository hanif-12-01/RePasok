"""Panggung hero V3: gudang di belakang, Toko A/B/C di depan, satu alas.

Ekspor GLB untuk three.js (dari akar repo):
  blender --background --factory-startup --python apps/web/assets-src/blender/network.py -- \
      --glb apps/web/public/landing/v3/network.glb
Gambar diam (poster dan wireframe):
  blender ... --python apps/web/assets-src/blender/network.py -- --still <dir>

Kontrak node GLB: WAREHOUSE, SHOP_A, SHOP_B, SHOP_C, VAN, ROAD, STATIC, dan titik
ANCHOR_WAREHOUSE / ANCHOR_SHOP_A / ANCHOR_SHOP_B / ANCHOR_SHOP_C untuk label HTML.
"""
import argparse
import json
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
from mathutils import Vector  # noqa: E402

r = hero.r
slab = hero.slab
r.PALETTE.update({"base": "#C9D2C4", "base_side": "#2E5042", "lane": "#728079", "stripe": "#EEF1E8"})

POS = {"A": (-5.8, 0.0), "B": (0.0, -0.3), "C": (5.8, 0.0)}
WAREHOUSE = (0.6, 9.8)
ANCHORS = {
    "ANCHOR_WAREHOUSE": (WAREHOUSE[0], WAREHOUSE[1] - 2.4, 5.0),
    **{f"ANCHOR_SHOP_{k}": (x, y - hero.SD / 2, hero.SH + 0.7) for k, (x, y) in POS.items()},
}


def build():
    with r.group("STATIC"):
        slab(-10.0, 10.0, -6.4, 13.4, -0.75, -0.18, "base_side", 0.22)
        slab(-9.8, 9.8, -6.2, 13.2, -0.2, -0.02, "base", 0.08)
        with r.group("forklift", (4.6, 5.0, 0.0), 200):
            r.forklift()
        r.pallet_stack(-5.4, 5.3, 0.0, 2, 3)
        r.tree(-8.3, 7.6, 0.0, 1.05)
        r.tree(8.3, 7.0, 0.0, 0.95)
        r.tree(8.6, 1.6, 0.0, 0.75)
        r.tree(-8.8, 1.8, 0.0, 0.7)
    with r.group("ROAD"):
        slab(-9.8, 9.8, -5.3, -2.9, -0.03, -0.008, "lane", 0.0)          # jalan depan
        slab(-7.0, 7.0, 3.1, 7.1, -0.03, -0.006, "lane", 0.0)            # pelataran gudang
        for x, _ in POS.values():
            slab(x - 0.8, x + 0.8, 1.4, 3.2, -0.03, -0.007, "lane", 0.0)  # jalur ke tiap toko
        x = -9.4
        while x < 9.0:
            slab(x, x + 0.8, -4.15, -4.05, -0.01, 0.0, "stripe", 0.0)
            x += 1.7
    with r.group("WAREHOUSE", (*WAREHOUSE, 0.0), scale=1.05):
        r.warehouse()
    for key, stock in (("A", None), ("B", None), ("C", "mid")):
        with r.group("SHOP_" + key, (*POS[key], 0.0)):
            hero.shop(key, stock)
    with r.group("VAN", (-2.9, 6.3, -0.02), 0):
        r.van("forest", "ivory")
    bpy.context.view_layer.update()


def root(o):
    while o.parent:
        o = o.parent
    return o.name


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
        b["v"].extend(tuple(mw @ v.co) for v in me.vertices)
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
            groups[group] = empty(group)
        me = bpy.data.meshes.new(f"{group}__{material}")
        me.from_pydata(b["v"], [], b["f"])
        me.materials.append(bpy.data.materials[material])
        me.normals_split_custom_set(b["n"])
        ob = bpy.data.objects.new(me.name, me)
        scene.collection.objects.link(ob)
        ob.parent = groups[group]
        triangles += len(b["f"])
    for name, loc in ANCHORS.items():
        empty(name, loc)
    print("MERGED", len(meshes), "objects ->", len(buckets), "meshes,", triangles, "triangles")


def export_glb(path):
    r.reset()
    build()
    merge()
    for m in bpy.data.materials:  # specular bawaan: three.js cukup memakai material standar
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_cameras=False, export_lights=False,
        export_texcoords=False, export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=7)
    print("GLB", path, os.path.getsize(path), "bytes")


def still(name, out, res, az, el, width, target):
    r.reset()
    hero.setup(res, 64)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 64
    bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Strength"].default_value = 0.75
    sc.view_settings.exposure = -0.22
    build()
    cam = hero.camera(dict(lens=135, shift=(0.0, 0.0), az=az, el=el, target=target, width=width), res)

    def at(point):
        p = world_to_camera_view(sc, cam, Vector(point))
        return {"x": round(p.x, 4), "y": round(1 - p.y, 4)}

    points = {("warehouse" if k == "ANCHOR_WAREHOUSE" else k[-1]): at(v) for k, v in ANCHORS.items()}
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
