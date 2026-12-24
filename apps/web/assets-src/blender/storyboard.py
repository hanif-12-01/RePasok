"""Frame diam untuk storyboard: dunia yang sama dengan hero, kamera berbeda. Bukan animasi.

  blender --background --factory-startup --python apps/web/assets-src/blender/storyboard.py -- \
      --out <dir> [--shot p1,p2,...] [--samples 32]
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import hero  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

ARGS = hero.ARGS
RES = (1280, 800)
WORLD = {k: hero.SHOTS["desktop"][k] for k in ("pos", "warehouse", "fade", "road", "vans")}
OTHER_VAN = WORLD["vans"][1]
# sebelum persetujuan mobil hijau menunggu di dok gudang; di frame hasil ia tiba di depan Toko A
WORLD["vans"] = (("forest", "ivory", (8.4, 8.4), -90), OTHER_VAN)
ARRIVED = (("forest", "ivory", (-0.9, -3.95), 0), OTHER_VAN)

# kamera: lensa, azimut, elevasi, titik bidik, lebar bingkai (meter), geser lensa
FRAMES = {
    "p1": dict(az=14, el=17, target=(0.1, -0.6, 1.7), width=9.6, shift=(-0.17, 0.0)),
    "p2": dict(az=14, el=17, target=(5.6, -0.6, 1.7), width=9.6, shift=(0.17, 0.0)),
    "s1": dict(az=9, el=34, target=(2.8, 5.0, 1.0), width=19.0, shift=(0.0, 0.0)),
    "s2": dict(az=8, el=18, target=(2.8, -0.4, 1.7), width=13.6, shift=(0.0, -0.09)),
    "hitl": dict(az=14, el=27, target=(2.9, 3.6, 1.4), width=17.5, shift=(0.0, 0.0)),
    "result": dict(az=19, el=19, target=(1.6, -1.2, 1.7), width=13.2, shift=(0.0, -0.05),
                   vans=ARRIVED, stock={"A": "mid", "B": "mid"}),
}


def points(cfg, cam):
    """Titik bidik label: atap toko, depan toko, dan gudang (pecahan bingkai)."""
    sc = bpy.context.scene

    def at(x, y, z):
        p = world_to_camera_view(sc, cam, Vector((x, y, z)))
        return {"x": round(p.x, 4), "y": round(1 - p.y, 4)}

    out = {}
    for k in "ABC":
        x, y = cfg["pos"][k]
        out["roof" + k] = at(x, y - hero.SD / 2, hero.SH + 0.55)
        out["front" + k] = at(x, y - hero.SD / 2 - 0.3, 0.6)
    wx, wy = cfg["warehouse"]
    out["warehouse"] = at(wx, wy - 2.4, 4.7)
    out["dock"] = at(wx, wy - 3.2, 1.2)
    return out


def frame(name):
    cfg = {**WORLD, "lens": 85, "res": RES, **FRAMES[name]}
    hero.r.reset()
    hero.setup(RES, ARGS.samples)
    hero.build(cfg)
    cam = hero.camera(cfg, RES)
    with open(os.path.join(ARGS.out, name + ".points.json"), "w") as fh:
        json.dump(points(cfg, cam), fh, indent=2)
    bpy.context.scene.render.filepath = os.path.join(ARGS.out, name + "_beauty.png")
    bpy.ops.render.render(write_still=True)
    print("DONE", name)


os.makedirs(ARGS.out, exist_ok=True)
for n in (FRAMES if ARGS.shot in ("all", "desktop,mobile") else ARGS.shot.split(",")):
    frame(n)
