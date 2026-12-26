# SPDX-License-Identifier: GPL-3.0-or-later
"""Make the pictures of the website.

python3 studio/render.py chair FOLDER [FROM TO]     the empty chair: it turns, folds its seat down and follows a visitor
python3 studio/render.py seats FOLDER [NAME ...]    every teacher in the chair, from head to foot
python3 studio/render.py faces FOLDER [NAME ...]    every teacher from close by
python3 studio/render.py pack FOLDER WEB            cut, soften and compress all of it for the web folder (needs Pillow and numpy)
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))

TURN = [("spin", 198 - 7.5 * n, 1.0) for n in range(24)] + [("fold", 18, 1 - (n + 1) / 8) for n in range(8)] + [("look", -14 + 4 * n, 0.0) for n in range(16)]
VIEWS = {"seats": ((0, -4.6, 1.40), (0, 0, 0.648), 133, 600, 960), "faces": ((-0.42, -2.75, 1.16), (0, -0.03, 0.965), 112, 720, 720)}


def light(kit):
    kit.lamp((-2.2, -2.9, 3.0), (0, 0, 0.8), 1.8, 118)
    kit.lamp((2.8, -1.8, 1.8), (0, 0, 0.8), 1.6, 42)
    kit.lamp((0.6, 2.8, 2.6), (0, 0, 0.9), 1.4, 95)


def chairs(folder, first=0, last=len(TURN)):
    import chair
    import kit
    kit.clean()
    kit.studio(760, 800, samples=40, fill=0.62)
    light(kit)
    kit.camera((0, -4.3, 1.22), (0, 0, 0.548), lens=104)
    root, before = None, None
    for n in range(first, last):
        _, angle, fold = TURN[n]
        if fold != before:
            import bpy
            for obj in [o for o in bpy.data.objects if o.name.startswith("part")]:
                bpy.data.objects.remove(obj, do_unlink=True)
            here = set(bpy.data.objects)
            root = chair.chair(fold=fold)
            for obj in set(bpy.data.objects) - here:
                obj.name = "part"
            before = fold
        chair.spin(root, angle)
        kit.shoot(folder / f"chair-{n:02d}.png")
        print("chair", n, flush=True)


def people(folder, view, names):
    import cast
    import chair
    import kit
    at, aim, lens, wide, high = VIEWS[view]
    for name in names or cast.ORDER:
        kit.clean()
        kit._known.clear()
        cast.faces.clear()
        kit.studio(wide, high, samples=40, fill=0.62)
        chair.chair()
        cast.seat(name)
        light(kit)
        cam = kit.camera(at, aim, lens=lens)
        kit.shoot(folder / f"{view}-{name}.png")
        (folder / f"{view}-{name}.json").write_text(json.dumps(cast.seen(cam)))
        print(view, name, flush=True)


def soften(image):
    """Let the shadow end before the edge of the picture."""
    import numpy as np
    from PIL import Image
    a = np.asarray(image.convert("RGBA")).astype(np.float32)
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    ramp = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
    edge = ramp(np.minimum(x, w - 1 - x) / (w * 0.16)) * ramp(np.minimum(y, h - 1 - y) / (h * 0.07))
    shade = (a[..., :3].max(axis=2) < 14) & (a[..., 3] < 235)
    a[..., 3] = np.where(shade, a[..., 3] * edge * 0.75, a[..., 3])
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def pack(folder, web):
    from PIL import Image
    out, spots = web / "art", {}
    for kind in ("chair", "cast", "face"):
        (out / kind).mkdir(parents=True, exist_ok=True)
    for path in sorted(folder.glob("chair-*.png")):
        soften(Image.open(path)).save(out / "chair" / f"{path.stem[6:]}.webp", quality=80, method=6)
    for view, place in (("seats", "cast"), ("faces", "face")):
        for path in sorted(folder.glob(f"{view}-*.png")):
            name = path.stem[len(view) + 1:]
            soften(Image.open(path)).save(out / place / f"{name}.webp", quality=82, method=6)
            spots.setdefault(name, {})[place] = json.loads(path.with_suffix(".json").read_text())
    (out / "cast.json").write_text(json.dumps(dict(sorted(spots.items())), separators=(",", ":")) + "\n")


if __name__ == "__main__":
    job, where = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
    where.mkdir(parents=True, exist_ok=True)
    if job == "chair":
        chairs(where, *map(int, sys.argv[3:5]))
    elif job == "pack":
        pack(where, pathlib.Path(sys.argv[3]).resolve())
    else:
        people(where, job, sys.argv[3:])
