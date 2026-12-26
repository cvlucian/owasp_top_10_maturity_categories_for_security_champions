# SPDX-License-Identifier: GPL-3.0-or-later
"""Make the pictures of the website.

python3 studio/render.py chair FOLDER [FROM TO]     the empty chair: it turns, folds its seat down and follows a visitor
python3 studio/render.py seats FOLDER [NAME ...]    everybody in the chair, from head to foot
python3 studio/render.py faces FOLDER [NAME ...]    everybody from close by
python3 studio/render.py pack FOLDER WEB            cut, soften and compress all of it for the web folder (needs Pillow and numpy)
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))

TURN = [("spin", 198 - 7.5 * n, 1.0) for n in range(24)] + [("fold", 18, 1 - (n + 1) / 8) for n in range(8)] + [("look", -14 + 4 * n, 0.0) for n in range(16)]
STAGE = ("nobody", "confidant", "host", "judge", "inventor", "captain")  # They sit on the dark stage of the page about people and AI.
VIEWS = {"seats": ((0, -4.6, 1.40), (0, 0, 0.640), 100, 720, 960), "faces": ((-0.42, -2.75, 1.16), (0, -0.03, 0.965), 112, 720, 720)}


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
    for name in names or (*cast.ORDER, *cast.LEARNERS, *cast.PARTS):
        kit.clean()
        kit._known.clear()
        cast.faces.clear()
        kit.studio(wide, high, samples=32, fill=0.62)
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
    from PIL import Image, ImageFilter
    a = np.asarray(image.convert("RGBA")).astype(np.float32)
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    ramp = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
    edge = ramp(np.minimum(x, w - 1 - x) / (w * 0.16)) * ramp(np.minimum(y, h - 1 - y) / (h * 0.07))
    shade = (a[..., :3].max(axis=2) < 14) & (a[..., 3] < 235)
    calm = np.asarray(Image.fromarray(a[..., 3].astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
    near = np.asarray(Image.fromarray((~shade * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(25))) > 0  # Next to the figure the shadow stays as it is.
    a[..., 3] = np.where(shade, np.where(near, a[..., 3], calm) * edge * 0.75, a[..., 3])
    a[..., 3] = np.where(shade & ~near, (a[..., 3] / 2).round() * 2, a[..., 3])
    a[..., :3][shade] = 0
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def dim(image):
    """Take the light of the studio from the polished inner sides of the chair. On a dark stage it would look like two holes."""
    import numpy as np
    from PIL import Image
    a = np.asarray(image).astype(np.float32)
    h, w = a.shape[:2]
    for left in (0.243, 0.713):
        part = a[round(h * 0.618):round(h * 0.748), round(w * left):round(w * (left + 0.045))]
        pale = part[..., :3].min(axis=2) > 90
        part[pale, :3] *= (0.10, 0.24, 0.18)
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def drawn(image, faces):
    """The same picture with pupils and a mouth painted in, for places where nothing moves."""
    from PIL import Image, ImageDraw
    w, h = image.size
    big = image.resize((w * 3, h * 3), Image.LANCZOS)
    pen, unit = ImageDraw.Draw(big), w * 3
    for face in faces:
        for x, y, rx, ry in ([value * unit for value in eye] for eye in face["eyes"]):
            r = 0.56 * min(rx, ry)
            pen.ellipse((x - r, y - r, x + r, y + r), fill="#14201b")
            pen.ellipse((x - r * 0.6, y - r * 0.68, x, y - r * 0.08), fill="#ffffff")
        x, y, half = (value * unit for value in face["mouth"])
        pen.arc((x - half, y - half * 0.95, x + half, y + half * 0.48), 22, 158, fill="#9fe3c0" if face["skin"] == "#10241c" else "#4a1c17", width=round(unit * 0.0095))
    return big.resize((w, h), Image.LANCZOS)


def pack(folder, web):
    """Every picture in the sizes that the pages need, and one file that says where the eyes and mouths are."""
    from PIL import Image
    out, spots = web / "art", {}
    for kind in ("chair", "cast", "face", "seat", "small"):
        (out / kind).mkdir(parents=True, exist_ok=True)

    def save(image, kind, name, size=None, quality=82):
        (image.resize((size, size), Image.LANCZOS) if size else image).save(out / kind / f"{name}.webp", quality=quality, method=4)
    for path in sorted(folder.glob("chair-*.png")):  # On white, because the page multiplies these pictures into its background. That is four times smaller than transparency.
        image = soften(Image.open(path))
        white = Image.new("RGB", image.size, "white")
        white.paste(image, mask=image.getchannel("A"))
        save(white, "chair", path.stem[6:], quality=84 if int(path.stem[6:]) > 31 else 70)
    for path in sorted(folder.glob("seats-*.png")):
        name = path.stem[6:]
        spots.setdefault(name, {})["cast"] = json.loads(path.with_suffix(".json").read_text())
        image = soften(Image.open(path))
        save(dim(image) if name in STAGE else image, "cast", name)
    for path in sorted(folder.glob("faces-*.png")):
        name, image = path.stem[6:], soften(Image.open(path))
        spots.setdefault(name, {})["face"] = json.loads(path.with_suffix(".json").read_text())
        save(image, "face", name, 640)
        save(image, "seat", name, 288, 84)
        save(drawn(image, spots[name]["face"]), "small", name, 160, 86)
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
