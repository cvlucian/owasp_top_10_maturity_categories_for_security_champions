# SPDX-License-Identifier: GPL-3.0-or-later
"""The teachers, built from simple shapes like vinyl figures. Their eyes have no pupils and their faces no mouth:
the website draws both on top, so that they can look at a visitor and talk. `faces` says where."""

import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

import kit
from kit import ball, blob, cushion, empty, lathe, mesh, paint, place, plate, ring, rod, tube

CREAM, INK, MINT, BRASS, TERRA, CORAL, PLUM, SKY, NAVY, MUSTARD, ROSE, WHITE, LILAC, GREY, BROWN, SAND = \
    "#f3e9d6", "#1c2926", "#9fe3c0", "#d8ae57", "#c4613a", "#e97f66", "#6b3760", "#8cc4de", "#1f3f6b", "#e5ae2b", "#eba6b0", "#f8f7f2", "#b5a4dc", "#8f9a96", "#6e4a33", "#d8b98c"
SKINS = {"fair": "#f3cbb0", "light": "#eab995", "tan": "#cf9468", "brown": "#96603d", "dark": "#6a4029", "pale": "#f7ddd0"}

faces, gold = [], None


def skin(name):
    return paint(SKINS.get(name, name), rough=0.5, coat=0.12, key="skin")


def cloth(color, tint="#ffffff"):
    return paint(color, rough=0.85, sheen=0.35, tint=tint, bump=0.3, scale=300, key="cloth")


def felt(color):
    return paint(color, rough=0.9, sheen=0.25, bump=0.5, scale=160, key="felt")


def lock(color):
    return paint(color, rough=0.55, coat=0.1, bump=0.35, scale=45, key="hair")


def pattern(one, two, scale, turn=(0, 45, 0), kind="checker"):
    """Diamonds and stripes."""
    name = f"pattern-{one}-{two}-{scale}-{kind}-{turn}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = cloth(one).copy()
    mat.name = name
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    where, way = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    way.inputs["Rotation"].default_value = [math.radians(a) for a in turn]
    links.new(where.outputs["Object"], way.inputs["Vector"])
    if kind == "checker":
        tex = nodes.new("ShaderNodeTexChecker")
        tex.inputs["Color1"].default_value, tex.inputs["Color2"].default_value, tex.inputs["Scale"].default_value = kit.rgb(one), kit.rgb(two), scale
        links.new(way.outputs["Vector"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    else:
        tex, ramp = nodes.new("ShaderNodeTexWave"), nodes.new("ShaderNodeValToRGB")
        tex.inputs["Scale"].default_value = scale
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color, ramp.color_ramp.elements[1].position = kit.rgb(one), kit.rgb(two), 0.5
        links.new(way.outputs["Vector"], tex.inputs["Vector"])
        links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    return mat


def veil(color, alpha):
    mat = paint(color, rough=0.6, sheen=0.4, key=f"veil{alpha}")
    next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = alpha
    return mat


# ---- parts of a head. A head is one unit wide in each direction, and its face looks along minus y.

def head(body, at=(0, -0.055, 1.03), size=0.168, tone="light", shape=(0.97, 0.94, 1.03), nose=0.13, long=0.0, brow=INK, mood=0, lift=0.0, ears=True, cheeks=None, eye=1.0, wide=0.37, mouth=(-0.44, 0.30), skull=True, tilt=0, hat=False):
    """`mood` turns the eyebrows: below zero is stern, above zero is worried. `long` pulls the nose forward."""
    group = empty(body, at, (tilt, 0, 0), size)
    mat = skin(tone)
    if skull:
        top = ball((0, 0, 0), shape, mat, group)
        for vert in top.data.vertices if hat else ():
            vert.co.z = min(vert.co.z, 0.60)
    if ears:
        for side in (-1, 1):
            ball((0.95 * side, 0.03, -0.06), (0.13, 0.11, 0.19), mat, group)
    if nose:
        if long:
            rod((0, -0.9, -0.06), (0, -0.98 - long, -0.16), nose, mat, group, thin=nose * 0.72)
        else:
            ball((0, -0.97, -0.10), (nose, nose, nose * 1.05), mat, group)
    if cheeks:
        for side in (-1, 1):
            ball((0.56 * side, -0.735, -0.26), (0.17, 0.09, 0.13), paint(cheeks, rough=0.6, key="cheek"), group)
    white = paint("#ffffff", rough=0.16, coat=0.5, key="eye")
    spots = []
    for side in (-1, 1):
        spot = Vector((wide * side, -0.845, 0.12))
        ball(spot, (0.205 * eye, 0.13, 0.245 * eye), white, group, turn=(0, 0, 21 * side))
        spots.append(spot + Vector((0.02 * side, -0.115, 0)))
        if brow:
            y, z, d = -0.945, 0.475 + lift, 0.17
            rod((side * (wide - d), y - 0.01, z + 0.10 * mood), (side * (wide + d), y + 0.10, z - 0.10 * mood), 0.042, lock(brow), group, thin=0.034)
    faces.append({"group": group, "eyes": spots, "size": (0.205 * eye, 0.245 * eye), "mouth": Vector((0, -0.93, mouth[0])), "wide": mouth[1], "skin": SKINS.get(tone, tone)})
    return group


def hood(group, mat, front=0.5, back=-0.75, size=(1.05, 1.03, 1.10), thick=0.06, at=(0, 0.02, 0.01), hat=False):
    """A shell over the head: hair, caps and hoods. `front` and `back` say how far down it reaches. Under a hat it stays flat."""
    a, b = (front + back) / 2, (back - front) / 2

    def build(s):
        import bmesh
        bmesh.ops.create_uvsphere(s, u_segments=56, v_segments=40, radius=1)
        bmesh.ops.delete(s, geom=[v for v in s.verts if v.co.z < a + b * v.co.y], context="VERTS")
        for v in s.verts if hat else ():
            v.co.z = min(v.co.z, 0.57)
    obj = mesh("hood", build, mat, group)
    shell = obj.modifiers.new("thick", "SOLIDIFY")
    shell.thickness, shell.offset = thick, 1
    soft = obj.modifiers.new("soft", "SUBSURF")
    soft.levels = soft.render_levels = 1
    return place(obj, at, size=size)


def moustache(group, color, wide=0.40, curl=0.10, thick=0.085, z=-0.27):
    for side in (-1, 1):
        tube([(0.02 * side, -1.00, z), (0.17 * side, -1.02, z - 0.05), (wide * 0.8 * side, -0.95, z - 0.04), (wide * side, -0.88, z + curl)], thick, lock(color), group, thin=[0.8, 1.1, 0.75, 0.18])


def beard(group, color, kind="full", long=0.0):
    mat = lock(color)
    if kind == "full":
        around = [(math.sin(a) * 0.80, -math.cos(a) * 0.66, -0.66 - 0.20 * math.cos(a), 0.27) for a in (math.radians(d) for d in range(-84, 85, 14))]
        blob(around + [(x * 0.62, y * 0.96 - 0.02, z - 0.16 - long * 0.5, 0.25) for x, y, z, _ in around[2:-2]] + [(0, -0.72, -0.98 - long * n / 3, 0.24 - 0.03 * n) for n in range(int(long * 5) + 1)], mat, group, detail=0.07)
    elif kind == "long":
        around = [(math.sin(a) * 0.80, -math.cos(a) * 0.68, -0.60 - 0.22 * math.cos(a), 0.25) for a in (math.radians(d) for d in range(-84, 85, 14))]
        blob(around + [(math.sin(n * 2.1) * 0.10, -0.80 - 0.05 * n, -0.95 - 0.21 * n, 0.33 - 0.028 * n) for n in range(int(3 + long * 5))], mat, group, detail=0.07)
    elif kind == "point":
        lathe([(0.001, -0.62 - long), (0.09, -0.40 - long * 0.6), (0.17, -0.12), (0.12, 0.05), (0.001, 0.09)], mat, group, at=(0, -0.80, -0.76), turn=(-14, 0, 0))
    elif kind == "sides":
        for side in (-1, 1):
            blob([(0.86 * side, -0.38, -0.10 - 0.17 * n, 0.19 + 0.045 * n) for n in range(4)] + [(0.96 * side, -0.42, -0.62, 0.20)], mat, group, detail=0.07)


def brim(group, mat, wide=1.75, z=0.55, turn=(8, 0, 0), wave=None, high=0.72, top=0.80, band=None, at=(0, 0.02, 0)):
    """A hat with a brim. `high` is its height and `top` its width at the top."""
    hat = empty(group, (at[0], at[1], z + at[2]), turn)
    lathe([(0.98, 0.0), (wide * 0.92, 0.02), (wide, 0.06), (wide * 0.97, 0.10), (1.0, 0.09)], mat, hat, wave=wave)
    lathe([(1.03, 0.03), (1.0, 0.18), (top + 0.05, high * 0.8), (top, high * 0.95), (top * 0.8, high), (0.001, high)], mat, hat)
    if band:
        lathe([(1.045, 0.10), (1.05, 0.12), (1.035, 0.30), (1.02, 0.31)], cloth(band), hat)
    return hat


def crown(group, mat, points=5, wide=0.80, high=0.42, z=0.66, turn=(6, 0, 0), balls=True, at=(0, 0.03)):
    ringed = empty(group, (at[0], at[1], z), turn)
    lathe([(wide, 0), (wide * 1.05, 0.02), (wide * 1.09, 0.22), (wide * 1.03, 0.23), (wide * 0.98, 0.02)], mat, ringed)
    for n in range(points):
        a = 2 * math.pi * (n + 0.5) / points
        x, y = math.sin(a) * wide * 1.06, -math.cos(a) * wide * 1.06
        w = math.pi * wide / points * 0.86
        plate([(-w, 0.12, 0), (0, 0.12 + high, 0), (w, 0.12, 0)], 0.05, mat, ringed, at=(x, y, 0), turn=(0, 0, math.degrees(a)), edge=0.02)
        if balls:
            ball((x * 1.02, y * 1.02, 0.18 + high), 0.075, mat, ringed)
    return ringed


def feather(parent, color, at, turn, long=1.0, wide=0.26):
    shape = [(0, 0), (wide * 0.7, 0.22 * long), (wide, 0.52 * long), (wide * 0.72, 0.84 * long), (0.10, 1.03 * long), (-0.10, 0.92 * long), (-wide * 0.52, 0.62 * long), (-wide * 0.42, 0.25 * long)]
    holder = plate(shape, 0.03, leafy(color), parent, at=at, turn=turn, edge=0.03)
    tube([(0, -0.04, -0.12), (0.03, -0.05, 0.4 * long), (0.02, -0.04, 0.9 * long)], 0.022, paint(CREAM), holder)
    return holder


def flower(parent, at, color, size=0.13, heart=MUSTARD, turn=(0, 0, 0)):
    bloom = empty(parent, at, turn, size)
    for n in range(6):
        a = 2 * math.pi * n / 6
        ball((math.sin(a) * 0.72, 0, math.cos(a) * 0.72), (0.52, 0.26, 0.52), felt(color), bloom)
    ball((0, -0.18, 0), (0.42, 0.28, 0.42), felt(heart), bloom)


def ruff(body, z=0.865, wide=0.150, color=WHITE, waves=16, amount=0.07, y=-0.02):
    lathe([(0.062, 0.002), (wide * 0.9, 0.018), (wide, 0.030), (wide * 0.9, 0.043), (0.062, 0.05)], cloth(color), body, at=(0, y, z), wave=(waves, amount), steps=128)


# ---- a body that sits in the chair

def figure(coat, shirt=None, trousers=None, shoes=INK, belly=1.0, tone="light", gloves=None, sleeves=None, legs=True, left=None, right=None, skirt=None):
    """`left` and `right` move a hand from the armrest to another point."""
    body = empty()
    main = coat if not isinstance(coat, str) else cloth(coat)
    arm = main if sleeves is None else (cloth(sleeves) if isinstance(sleeves, str) else sleeves)
    b = belly
    lathe([(0.001, 0.0), (0.17 * b, 0.0), (0.195 * b, 0.05), (0.190 * b, 0.14), (0.168 * (1 + (b - 1) * 0.6), 0.24), (0.150, 0.32), (0.115, 0.385), (0.066, 0.41), (0.060, 0.44)], main, body, at=(0, -0.015 - 0.05 * (b - 1), 0.475), turn=(-5, 0, 0))
    rod((0, -0.03, 0.88), (0, -0.045, 0.95), 0.052, skin(tone), body)
    if shirt:
        lathe([(0.001, 0), (0.07, 0.0), (0.085, 0.10), (0.075, 0.22), (0.045, 0.31), (0.001, 0.32)], cloth(shirt), body, at=(0, -0.112 - 0.06 * (b - 1), 0.585), turn=(4, 0, 0), size=(1, 0.55, 1))
    for side, aim in ((-1, right), (1, left)):
        hand = Vector(aim or (0.322 * side, -0.215, 0.715))
        shoulder = Vector((0.150 * side, -0.03, 0.80))
        elbow = (shoulder + hand) / 2 + Vector((0.055 * side, 0.03, -0.055))
        tube([shoulder, shoulder + (elbow - shoulder) * 0.6 + Vector((0.02 * side, 0, 0)), elbow, elbow + (hand - elbow) * 0.5, hand], 0.047, arm, body, thin=[1.05, 1.1, 1.0, 0.95, 0.95])
        ball(hand, (0.043, 0.052, 0.040), skin(tone) if not gloves else cloth(gloves), body)
    if legs:
        low = main if trousers is None else (cloth(trousers) if isinstance(trousers, str) else trousers)
        for side in (-1, 1):
            tube([(0.085 * side, -0.05, 0.545), (0.092 * side, -0.25, 0.56), (0.098 * side, -0.44, 0.555), (0.100 * side, -0.475, 0.42), (0.102 * side, -0.465, 0.20), (0.102 * side, -0.462, 0.09)], 0.062, low, body, thin=[1.1, 1.05, 1.0, 0.95, 0.85, 0.8])
            ball((0.106 * side, -0.505, 0.058), (0.052, 0.092, 0.048), paint(shoes, rough=0.35, coat=0.4, key="shoe"), body)
    if skirt:
        lathe([(0.15, 0.20), (0.19, 0.12), (0.235, 0.02), (0.25, -0.16), (0.262, -0.36), (0.25, -0.37)], cloth(skirt) if isinstance(skirt, str) else skirt, body, at=(0, -0.24, 0.50), wave=(9, 0.030), size=(0.96, 1.42, 1), turn=(-4, 0, 0))
    return body


def leafy(color):
    return paint(color, rough=0.75, sheen=0.2, key="leaf")


LEAF = [(0, 0), (0.30, 0.30), (0.26, 0.68), (0, 1.0), (-0.26, 0.68), (-0.30, 0.30)]


# ---- the cast

def cyrano():
    b = figure(NAVY, trousers="#33527c", tone="light", gloves=SAND)
    h = head(b, hat=True, tone="light", nose=0.17, long=0.72, brow="#4a2c1b", mood=-0.35)
    hood(h, lock("#4a2c1b"), front=0.55, back=-0.95, hat=True)
    moustache(h, "#4a2c1b", wide=0.52, curl=0.20)
    beard(h, "#4a2c1b", "point")
    hat = brim(h, felt("#24344d"), wide=1.95, z=0.50, turn=(10, -9, 0), wave=(2, 0.07), high=0.62, top=0.86, band=BRASS)
    feather(hat, WHITE, (0.75, 0.10, 0.18), (-24, 52, 12), 1.75, 0.42)
    lathe([(0.055, 0.05), (0.13, 0.03), (0.185, -0.02), (0.18, -0.03), (0.055, 0.03)], cloth(WHITE), b, at=(0, -0.025, 0.865))


def malvolio():
    yellow, black = MUSTARD, INK
    b = figure(yellow, trousers=yellow, tone="fair", shoes=black)
    h = head(b, hat=True, tone="fair", nose=0.12, long=0.22, brow=black, mood=-0.5, lift=0.06, shape=(0.90, 0.92, 1.12), mouth=(-0.50, 0.32))
    hood(h, lock("#2a211d"), front=0.55, back=-0.7, size=(0.98, 1.0, 1.16), hat=True)
    beard(h, "#2a211d", "point", 0.10)
    moustache(h, "#2a211d", wide=0.30, curl=0.10, thick=0.055)
    hat = brim(h, felt(black), wide=1.45, z=0.66, turn=(4, 5, 0), high=1.15, top=0.62, band=BRASS)
    plate([(-0.14, 0.06, 0), (-0.14, 0.34, 0), (0.14, 0.34, 0), (0.14, 0.06, 0)], 0.05, kit.brass(), hat, at=(0, -1.05, 0.02), edge=0.02)
    ruff(b, wide=0.165)
    for side in (-1, 1):
        for z in (0.24, 0.34, 0.44):
            tube([(0.045 * side + 0.0, -0.535, z), (0.10 * side, -0.545, z + 0.035), (0.155 * side, -0.525, z + 0.07)], 0.009, cloth(black), b)
            tube([(0.045 * side + 0.0, -0.525, z + 0.07), (0.10 * side, -0.545, z + 0.035), (0.155 * side, -0.525, z)], 0.009, cloth(black), b)


def eliza():
    b = figure(CREAM, sleeves=CREAM, tone="fair", skirt=PLUM, legs=True, trousers=PLUM, shoes=BROWN)
    h = head(b, hat=True, tone="fair", nose=0.10, brow="#7a4526", mood=0.25, cheeks="#ef9d8e")
    hood(h, lock("#7a4526"), front=0.50, back=-0.9, hat=True)
    blob([(0.78 * s, -0.42, -0.10 - 0.12 * n, 0.17) for s in (-1, 1) for n in range(4)], lock("#7a4526"), h)
    hat = brim(h, felt("#e9cf96"), wide=1.70, z=0.52, turn=(12, 6, 0), wave=(5, 0.03), high=0.46, top=0.82, band=PLUM)
    for n, color in enumerate((CORAL, WHITE, ROSE, CORAL)):
        a = math.radians(-52 + n * 32)
        flower(hat, (math.sin(a) * 1.10, -math.cos(a) * 1.10, 0.20), color, 0.24, turn=(0, 0, math.degrees(a)))
    lathe([(0.06, 0.045), (0.13, 0.02), (0.19, -0.06), (0.20, -0.14), (0.19, -0.145), (0.06, 0.02)], cloth(TERRA), b, at=(0, -0.02, 0.86), wave=(7, 0.03))


def bottom():
    grey = "#a39a92"
    b = figure("#4d7f9e", shirt=CREAM, trousers=BROWN, tone=grey)
    h = head(b, tone=grey, shape=(0.86, 0.92, 1.0), nose=0, brow="#4b433e", mood=0.55, lift=0.10, ears=False, eye=1.12, wide=0.40, mouth=(-0.62, 0.34))
    mat, dark = skin(grey), skin("#ded6cc")
    ball((0, -0.80, -0.48), (0.56, 0.58, 0.46), dark, h)
    faces[-1]["mouth"] = Vector((0, -1.36, -0.56))
    for side in (-1, 1):
        ball((0.20 * side, -1.33, -0.30), (0.075, 0.05, 0.10), paint("#4b433e", key="nostril"), h)
        ear = empty(h, (0.52 * side, 0.02, 0.78), (6, 20 * side, 0))
        ball((0, 0, 0.55), (0.21, 0.13, 0.74), mat, ear)
        ball((0, -0.085, 0.55), (0.13, 0.08, 0.58), skin("#e8b7a8"), ear)
    blob([(0.0, -0.62 + 0.18 * n, 0.92 + 0.10 * math.sin(n * 0.9), 0.20) for n in range(6)] + [(0.06, -0.78, 0.72, 0.17), (-0.07, -0.84, 0.58, 0.13)], lock("#4b433e"), h)


def lear():
    b = figure("#7d2b3c", trousers="#5d2230", tone="fair")
    h = head(b, tone="fair", nose=0.16, brow="#e8e6e0", mood=0.55, lift=0.05)
    white = lock("#eceae4")
    blob([(math.sin(a) * 1.02, 0.18 + abs(math.cos(a)) * 0.30, 0.52 * math.cos(a) + 0.10, 0.30 + 0.05 * math.sin(a * 7)) for a in (math.radians(d) for d in range(-130, 131, 17))] + [(1.20 * s, 0.12, -0.30 - 0.20 * n, 0.27 - 0.03 * n) for s in (-1, 1) for n in range(4)], white, h, detail=0.08)
    beard(h, "#eceae4", "long", 0.35)
    moustache(h, "#eceae4", wide=0.48, curl=-0.10, thick=0.11)
    crown(h, kit.brass(), points=6, wide=0.74, high=0.40, z=0.74, turn=(8, 13, 0))
    lathe([(0.06, 0.05), (0.12, 0.045), (0.19, 0.0), (0.205, -0.05), (0.18, -0.07), (0.06, 0.0)], cloth(WHITE), b, at=(0, -0.02, 0.86), wave=(11, 0.04))


def hamlet():
    b = figure(INK, trousers=INK, tone="pale", left=(0.20, -0.30, 0.80))
    h = head(b, tone="pale", nose=0.105, long=0.10, brow="#b98a45", mood=0.45)
    hood(h, lock("#d7a95c"), front=0.56, back=-1.0, size=(1.08, 1.06, 1.12))
    blob([(0.93 * s, -0.16 + 0.12 * n, -0.10 - 0.19 * m, 0.20) for s in (-1, 1) for n in range(3) for m in range(3)], lock("#d7a95c"), h)
    ruff(b, wide=0.14, waves=14)
    bone = paint("#f4eedf", rough=0.6, key="bone")
    s = empty(b, (0.20, -0.335, 0.895), (0, 0, 12), 0.062)
    ball((0, 0, 0.12), (1.0, 1.08, 1.0), bone, s), cushion((0, -0.42, -0.72), (0.95, 0.9, 0.62), bone, s)
    for side in (-1, 1):
        ball((0.40 * side, -0.88, 0.02), (0.27, 0.22, 0.30), paint(INK, key="hole"), s)
    ball((0, -1.02, -0.36), (0.11, 0.10, 0.16), paint(INK, key="hole"), s)


def curls(group, color, around=(-130, 131, 18), size=0.24, y=0.0, rise=0.62, drop=0.10):
    """Curly hair around the face and over the head."""
    blob([(math.sin(a) * 1.0, y + 0.12 + 0.25 * abs(math.cos(a)), rise * math.cos(a) + drop, size + 0.05 * math.sin(a * 9)) for a in (math.radians(d) for d in range(*around))]
         + [(math.sin(a) * 0.72, -0.42 + 0.12 * abs(math.sin(a)), 0.80 * math.cos(a) + 0.12, size * 0.9) for a in (math.radians(d) for d in range(-62, 63, 18))]
         + [(math.sin(a) * 0.55, 0.30, 0.95 * math.cos(a) * 0.9 + 0.1, size * 1.4) for a in (math.radians(d) for d in range(-60, 61, 30))], lock(color), group, detail=0.08)


def scroll(parent, at, turn, size=0.05, seal=CORAL):
    """A letter with a seal."""
    page = empty(parent, at, turn, size)
    cushion((0, 0, 0), (2.5, 0.10, 1.75), paint(CREAM, rough=0.8, key="paper"), page, round_=0.4, soft=1)
    tube([(-1.2, -0.07, 0.8), (0, -0.09, -0.12), (1.2, -0.07, 0.8)], 0.035, paint("#cbb994", key="fold"), page)
    ball((0, -0.12, -0.10), (0.36, 0.12, 0.36), paint(seal, rough=0.35, coat=0.4, key="seal"), page)


def polonius():
    b = figure(PLUM, trousers="#4d2745", tone="fair")
    h = head(b, tone="fair", nose=0.15, brow="#e4e1da", mood=0.25)
    hood(h, felt("#3a2233"), front=0.78, back=-0.15, size=(1.03, 1.02, 1.08))
    beard(h, "#e4e1da", "long", 0.55)
    moustache(h, "#e4e1da", wide=0.42, curl=-0.10, thick=0.10)
    lathe([(0.06, 0.05), (0.13, 0.045), (0.185, 0.0), (0.20, -0.06), (0.175, -0.075), (0.06, 0.0)], paint("#efe6d3", rough=0.95, bump=0.9, scale=90, key="fur"), b, at=(0, -0.02, 0.86))
    for n in range(15):
        a = math.radians(-70 + n * 10)
        ball((math.sin(a) * 0.135, -0.155 - 0.02 * math.cos(a), 0.745 - 0.095 * math.cos(a)), 0.0125, kit.brass(), b)
    lathe([(0.001, -0.008), (0.032, -0.006), (0.032, 0.006), (0.001, 0.008)], kit.brass(), b, at=(0, -0.188, 0.628), turn=(84, 0, 0))


def stockmann():
    b = figure("#5b6b73", shirt=WHITE, trousers="#3b474d", tone="light")
    h = head(b, hat=True, tone="light", nose=0.17, brow="#a4562b", mood=0.3, cheeks="#e59a80")
    hood(h, lock("#a4562b"), front=0.55, back=-0.85, hat=True)
    beard(h, "#a4562b", "full", 0.12)
    moustache(h, "#a4562b", wide=0.40, curl=-0.04, thick=0.10)
    brim(h, felt("#33302e"), wide=1.38, z=0.58, turn=(8, -5, 0), high=0.66, top=0.92, band="#6b655f")
    for side in (-1, 1):
        ring((0.37 * side, -1.06, 0.11), 0.285, 0.032, kit.brass(), h, turn=(90, 0, 12 * side))
    rod((-0.10, -1.11, 0.13), (0.10, -1.11, 0.13), 0.028, kit.brass(), h)
    tie = empty(b, (0, -0.155, 0.845), size=0.03)
    for side in (-1, 1):
        ball((0.75 * side, 0, 0), (0.8, 0.35, 0.55), cloth(TERRA), tie)


def tartuffe():
    b = figure("#23272b", trousers="#23272b", tone="pale", left=(0.045, -0.30, 0.745), right=(-0.045, -0.30, 0.745))
    h = head(b, hat=True, tone="pale", nose=0.13, long=0.12, brow="#38302c", mood=0.85, lift=0.08, cheeks="#e8a596", shape=(1.02, 0.95, 0.98))
    hood(h, lock("#38302c"), front=0.55, back=-0.8, hat=True)
    brim(h, felt("#1d2124"), wide=1.85, z=0.60, turn=(4, 0, 0), high=0.36, top=0.86, band="#3d4449")
    ring((0, 0.05, 1.62), 0.78, 0.055, paint("#e9bf5c", rough=0.25, metal=1.0, glow=0.25, key="halo"), h, turn=(14, 16, 0))
    for side in (-1, 1):
        cushion((0.030 * side, -0.128, 0.80), (0.052, 0.02, 0.115), cloth(WHITE), b, turn=(8, -5 * side, 0), round_=0.3, soft=1)


def dromio():
    b = figure(pattern(TERRA, SKY, 1.0, (0, 0, 0)), sleeves=CREAM, trousers=BROWN, tone="tan", belly=1.12)
    split = empty(b)
    for side, color in ((-1, TERRA), (1, SKY)):
        h = head(b, at=(0.135 * side, -0.055, 1.005), size=0.126, tone="tan", nose=0.15, brow="#3d2618", mood=0.2, cheeks="#dd8a68")
        hood(h, lock("#3d2618"), front=0.52, back=-0.7)
        hood(h, felt(color), front=0.72, back=0.05, size=(1.09, 1.08, 1.17))
        ball((0, 0, 1.22), 0.13, felt(CREAM), h)
        lathe([(0.03, 0.03), (0.07, 0.025), (0.095, 0.0), (0.03, 0.0)], cloth(color), split, at=(0.125 * side, -0.025, 0.862))


def falstaff():
    b = figure("#8a3a2c", shirt=CREAM, trousers="#5c3a28", tone="fair", belly=1.38, left=(0.27, -0.30, 0.76))
    h = head(b, hat=True, tone="fair", nose=0.21, brow="#b9b1a5", mood=0.35, cheeks="#e2705c", shape=(1.10, 0.98, 1.0))
    faces[-1]["wide"] = 0.36
    beard(h, "#c9c2b6", "full", 0.20)
    moustache(h, "#c9c2b6", wide=0.52, curl=0.06, thick=0.12)
    hood(h, lock("#c9c2b6"), front=0.56, back=-0.75, hat=True)
    hat = empty(h, (0, 0.05, 0.62), (4, -10, 0))
    lathe([(0.98, 0), (1.12, 0.06), (1.22, 0.20), (1.15, 0.36), (0.8, 0.46), (0.001, 0.50)], felt("#39533f"), hat, wave=(9, 0.03))
    feather(hat, MUSTARD, (0.85, 0.0, 0.2), (-20, 48, 10), 1.15, 0.26)
    belt = lathe([(0.262, -0.02), (0.270, 0.0), (0.262, 0.022)], paint("#3c2a1e", rough=0.5, key="belt"), b, at=(0, -0.035, 0.60), turn=(-5, 0, 0))
    mug = empty(b, (0.27, -0.33, 0.80), (0, 0, 0), 0.055)
    lathe([(0.001, -0.9), (0.85, -0.9), (0.82, 0.0), (0.86, 0.95), (0.74, 0.95), (0.72, 0.5), (0.001, 0.5)], paint("#b9c0c2", rough=0.25, metal=1.0, key="tin"), mug)
    ring((0.95, 0, 0), 0.5, 0.11, paint("#b9c0c2", rough=0.25, metal=1.0, key="tin"), mug, turn=(90, 0, 0))
    blob([(0.4 * math.cos(n), 0.4 * math.sin(n), 1.0, 0.42) for n in range(6)] + [(0, 0, 1.15, 0.45)], paint(WHITE, rough=0.9, key="foam"), mug, detail=0.12)


def quince():
    b = figure(CREAM, trousers="#47627a", tone="tan", sleeves=CREAM)
    h = head(b, hat=True, tone="tan", nose=0.14, brow="#5a3a22", mood=0.1)
    hood(h, lock("#5a3a22"), front=0.55, back=-0.75, hat=True)
    beard(h, "#5a3a22", "full")
    cap = empty(h, (0, 0.05, 0.60), (6, 0, 0))
    lathe([(0.97, 0.0), (1.08, 0.10), (1.10, 0.28), (0.9, 0.42), (0.001, 0.46)], felt("#7c8b63"), cap)
    cushion((0, -0.98, 0.03), (1.1, 0.62, 0.10), felt("#66744f"), cap, turn=(-8, 0, 0), round_=0.48)
    pencil = rod((0.98, -0.55, 0.40), (1.02, 0.55, 0.62), 0.055, paint(MUSTARD, key="pencil"), h)
    ball((0.98, -0.62, 0.386), (0.04, 0.08, 0.04), paint(INK, key="lead"), h)
    lathe([(0.001, 0), (0.115, 0.0), (0.125, 0.08), (0.115, 0.20), (0.09, 0.27), (0.001, 0.275)], cloth("#9a6b43"), b, at=(0, -0.105, 0.545), size=(1.1, 0.62, 1), turn=(4, 0, 0))
    for side in (-1, 1):
        tube([(0.085 * side, -0.15, 0.79), (0.095 * side, -0.10, 0.85), (0.09 * side, 0.0, 0.88)], 0.011, cloth("#7b5232"), b)


def harpagon():
    b = figure("#3f4447", trousers="#2c3033", tone="pale", left=(0.075, -0.33, 0.70), right=(-0.075, -0.33, 0.70))
    h = head(b, tone="pale", nose=0.13, long=0.30, brow="#8d877e", mood=-0.55, shape=(0.86, 0.90, 1.12), mouth=(-0.52, 0.24), eye=0.92)
    hood(h, felt("#23272a"), front=0.70, back=-0.05, size=(0.93, 0.98, 1.17))
    beard(h, "#a9a298", "point")
    moustache(h, "#a9a298", wide=0.34, curl=-0.16, thick=0.045)
    ruff(b, wide=0.185, waves=20)
    box = empty(b, (0, -0.385, 0.70), (0, 0, 0), 1)
    cushion((0, 0, -0.03), (0.19, 0.12, 0.085), paint("#6d4a31", rough=0.5, bump=0.3, scale=40, key="wood"), box, round_=0.12, soft=1)
    cushion((0, 0, 0.028), (0.196, 0.126, 0.045), paint("#5b3c27", rough=0.5, bump=0.3, scale=40, key="wood2"), box, round_=0.35, soft=1)
    for x in (-0.066, 0.066):
        cushion((x, 0, -0.008), (0.016, 0.132, 0.125), kit.brass(), box, round_=0.4, soft=1)
    cushion((0, -0.064, 0.0), (0.036, 0.012, 0.044), kit.brass(), box, round_=0.4, soft=1)


def portia():
    b = figure("#8d2f3d", sleeves="#8d2f3d", trousers="#5b1f2a", tone="fair", skirt="#8d2f3d")
    h = head(b, hat=True, tone="fair", nose=0.10, brow="#8a4524", mood=-0.1)
    hood(h, lock("#8a4524"), front=0.52, back=-1.0, hat=True)
    blob([(0.94 * s, -0.10 + 0.10 * m, 0.10 - 0.20 * n, 0.21) for s in (-1, 1) for n in range(7) for m in range(2)], lock("#8a4524"), h)
    cap = empty(h, (0, 0.04, 0.66), (7, 0, 0))
    lathe([(0.95, -0.06), (0.98, 0.18), (0.001, 0.22)], felt(INK), cap)
    cushion((0, 0, 0.27), (2.05, 2.05, 0.10), felt(INK), cap, turn=(0, 0, 45), round_=0.3, soft=1)
    ball((0, 0, 0.36), 0.08, kit.brass(), cap)
    tube([(0, 0, 0.36), (0.55, -0.60, 0.36), (0.80, -0.86, 0.26), (0.80, -0.90, -0.12)], 0.028, kit.brass(), cap)
    ball((0.80, -0.90, -0.22), (0.075, 0.075, 0.16), kit.brass(), cap)
    for side in (-1, 1):
        cushion((0.030 * side, -0.128, 0.795), (0.048, 0.02, 0.13), cloth(WHITE), b, turn=(8, -7 * side, 0), round_=0.3, soft=1)


def sganarelle():
    b = figure(MUSTARD, trousers="#5f7f4c", sleeves="#5f7f4c", tone="tan")
    h = head(b, hat=True, tone="tan", nose=0.16, long=0.10, brow=INK, mood=0.35, lift=0.05, cheeks="#dd8a68")
    hood(h, lock("#2b221d"), front=0.55, back=-0.7, hat=True)
    hat = empty(h, (0, 0.05, 0.58), (6, -4, 0))
    lathe([(1.02, 0.0), (1.10, 0.05), (1.02, 0.14), (0.82, 0.48), (0.55, 0.97), (0.24, 1.44), (0.001, 1.58)], felt(INK), hat)
    for z, r in ((0.40, 0.90), (0.81, 0.66)):
        ring((0, 0, z), r, 0.035, kit.brass(), hat)
    moustache(h, "#2b221d", wide=0.58, curl=0.30, thick=0.07)
    beard(h, "#2b221d", "point", -0.12)
    lathe([(0.055, 0.05), (0.15, 0.03), (0.225, -0.03), (0.22, -0.045), (0.055, 0.03)], cloth(WHITE), b, at=(0, -0.025, 0.862))


def firs():
    b = figure("#262c30", shirt=WHITE, trousers="#262c30", tone="pale", gloves=WHITE, left=(0.215, -0.33, 0.775))
    h = head(b, tone="pale", nose=0.17, brow="#efece4", mood=0.6, lift=0.02, eye=0.95)
    beard(h, "#efece4", "sides")
    blob([(1.0 * s, 0.10, 0.12 + 0.13 * n, 0.17) for s in (-1, 1) for n in range(3)], lock("#efece4"), h)
    tie = empty(b, (0, -0.152, 0.845), size=0.03)
    for side in (-1, 1):
        ball((0.85 * side, 0, 0), (0.9, 0.35, 0.62), cloth(WHITE), tie)
    tray = empty(b, (0.235, -0.35, 0.825))
    lathe([(0.001, 0), (0.115, 0.0), (0.128, 0.012), (0.12, 0.014), (0.001, 0.006)], paint("#c9d1d3", rough=0.18, metal=1.0, key="silver"), tray)
    lathe([(0.001, 0.07), (0.028, 0.066), (0.034, 0.03), (0.022, 0.008), (0.001, 0.008)], paint(WHITE, rough=0.3, coat=0.5, key="cup"), tray)


def sly():
    b = figure(pattern("#7a5fa5", "#e9dcc0", 5.5, (0, 90, 0), "stripes"), trousers="#6f4a36", tone="tan")
    h = head(b, tone="tan", nose=0.20, brow="#5b4636", mood=0.4, cheeks="#df7f63", eye=0.95)
    hood(h, lock("#5b4636"), front=0.60, back=-0.75)
    around = [(math.sin(a) * 0.84, -math.cos(a) * 0.76, -0.52 - 0.17 * math.cos(a), 0.21) for a in (math.radians(d) for d in range(-80, 81, 16))]
    blob(around, paint("#8d705a", rough=0.9, bump=0.8, scale=70, key="stubble"), h, detail=0.08)
    crown(h, kit.brass(), points=5, wide=0.62, high=0.36, z=0.86, turn=(2, -20, 0), at=(0.22, 0.05))
    lathe([(0.06, 0.05), (0.13, 0.045), (0.19, 0.0), (0.205, -0.06), (0.18, -0.075), (0.06, 0.0)], paint("#efe6d3", rough=0.95, bump=0.9, scale=90, key="fur"), b, at=(0, -0.02, 0.86))


def birnam():
    bark = paint("#7a5638", rough=0.9, bump=1.0, scale=28, key="bark")
    b = figure(bark, trousers=bark, tone="#8a6443", shoes="#4d3524")
    h = head(b, tone="#a5794f", nose=0.13, long=0.22, brow="#4d3524", mood=-0.1, ears=False)
    greens = ("#2f8f4e", "#57b368", "#1f7340", "#8ccf6c")
    blob([(math.sin(a) * 1.0, 0.18, 0.66 * math.cos(a) + 0.18, 0.40 + 0.06 * math.sin(a * 6)) for a in (math.radians(d) for d in range(-118, 119, 18))]
         + [(0.62 * math.sin(n * 1.3), 0.1, 1.12 + 0.22 * math.cos(n * 1.9), 0.46) for n in range(6)] + [(0, 0.05, 1.62, 0.36)], felt(greens[2]), h, detail=0.10)
    for n in range(30):
        a = math.radians(-125 + n * 8.6)
        r = 1.22 + 0.28 * math.sin(n * 2.4)
        plate(LEAF, 0.03, leafy(greens[n % 4]), h, at=(math.sin(a) * r, -0.32 - 0.22 * math.cos(n * 1.7), 0.20 + math.cos(a) * r * 0.92), turn=(-18 + 9 * math.sin(n), math.degrees(a) * 0.9 + 30 * math.sin(n * 1.1), 20 * math.sin(n * 2)), size=0.40, edge=0.02)
    for side in (-1, 1):
        tube([(0.15 * side, -0.02, 0.80), (0.24 * side, -0.02, 0.90), (0.29 * side, -0.03, 0.99)], 0.017, bark, b, thin=[1.2, 1.0, 0.5])
        for n in range(3):
            plate(LEAF, 0.004, leafy(greens[n]), b, at=((0.27 + 0.02 * n) * side, -0.05, 0.96 + 0.02 * n), turn=(0, (20 + 45 * n) * side, 0), size=0.065, edge=0.002)


def peer():
    b = figure("#38618a", shirt=WHITE, trousers="#8a5a3b", tone="light", left=None)
    skin_ = "#e8b57c"
    h = head(b, tone=skin_, skull=False, ears=False, nose=0.12, brow="#8a5a2c", mood=0.3, cheeks="#e08e5b")
    lathe([(0.001, -1.02), (0.34, -1.0), (0.80, -0.74), (1.02, -0.24), (0.98, 0.22), (0.68, 0.66), (0.30, 0.98), (0.14, 1.28), (0.09, 1.50), (0.001, 1.52)], paint(skin_, rough=0.32, coat=0.45, key="onion"), h, size=(1.0, 0.95, 1.0))
    for n in range(9):
        a = math.radians(-80 + n * 20)
        tube([(math.sin(a) * 0.10, -0.12 - 0.02, 1.26), (math.sin(a) * 0.66, -math.cos(a) * 0.60, 0.70), (math.sin(a) * 1.025, -math.cos(a) * 0.965, 0.05), (math.sin(a) * 0.80, -math.cos(a) * 0.74, -0.74)], 0.012, paint("#c98f4f", rough=0.5, key="vein"), h) if abs(-80 + n * 20) > 45 else None
    for n, (x, lean) in enumerate(((-0.06, -24), (0.02, 4), (0.08, 28))):
        plate([(-0.07, 0), (-0.09, 0.34), (0, 0.72), (0.09, 0.34), (0.07, 0)], 0.03, leafy("#4fae63"), h, at=(x, -0.02, 1.42), turn=(0, lean, 0), edge=0.02)
    tube([(-0.12, -0.13, 0.85), (0, -0.158, 0.83), (0.12, -0.13, 0.85)], 0.020, cloth(CORAL), b)
    for side in (-1, 1):
        tube([(0.075 * side, -0.165, 0.80), (0.080 * side, -0.195, 0.68), (0.085 * side, -0.200, 0.56)], 0.013, cloth(CORAL), b)


def rosencrantz():
    b = figure(pattern("#2e6f86", CREAM, 5.0, (0, 90, 0), "stripes"), trousers="#244e60", tone="fair", left=(0.13, -0.33, 0.76))
    h = head(b, hat=True, tone="fair", nose=0.115, brow="#b07a35", mood=0.45, lift=0.06)
    hood(h, lock("#c78f42"), front=0.55, back=-0.95, hat=True)
    blob([(0.96 * s, -0.12 + 0.13 * m, -0.05 - 0.18 * n, 0.19) for s in (-1, 1) for n in range(3) for m in range(2)], lock("#c78f42"), h)
    hat = empty(h, (0, 0.05, 0.64), (4, 12, 0))
    lathe([(0.98, 0), (1.18, 0.05), (1.30, 0.16), (1.10, 0.30), (0.001, 0.34)], felt("#2e6f86"), hat)
    feather(hat, CORAL, (-0.95, -0.15, 0.22), (-14, -46, 0), 1.0, 0.22)
    ruff(b, wide=0.15)
    scroll(b, (0.135, -0.385, 0.795), (12, 0, 8), 0.052)


def prospero():
    night = "#2a3f7a"
    b = figure(night, trousers="#22325f", tone="tan", sleeves=night, left=(0.33, -0.27, 0.76))
    h = head(b, hat=True, tone="tan", nose=0.16, brow="#d9d6cf", mood=-0.25)
    hood(h, lock("#d9d6cf"), front=0.5, back=-1.0, hat=True)
    beard(h, "#d9d6cf", "long", 0.75)
    moustache(h, "#d9d6cf", wide=0.46, curl=-0.10, thick=0.10)
    hat = brim(h, felt(night), wide=1.62, z=0.56, turn=(6, 0, 0), high=0.30, top=0.80, band=BRASS)
    lathe([(0.95, 0.12), (0.78, 0.46), (0.54, 0.86), (0.30, 1.24), (0.10, 1.56), (0.001, 1.64)], felt(night), hat)
    star = [(math.sin(math.radians(36 * n)) * (1 if n % 2 == 0 else 0.45), math.cos(math.radians(36 * n)) * (1 if n % 2 == 0 else 0.45), 0) for n in range(10)]
    for x, y, z, s in ((-0.25, -0.86, 0.50, 0.16), (0.30, -0.74, 0.68, 0.12), (-0.02, -0.55, 0.99, 0.11)):
        plate(star, 0.05, paint("#f0c75e", rough=0.3, metal=1.0, key="star"), hat, at=(x, y, z), turn=(-22, 0, 0), size=s, edge=0.02)
    rod((0.36, -0.30, 0.10), (0.35, -0.29, 1.18), 0.014, paint("#7b5838", rough=0.6, bump=0.4, scale=30, key="staff"), b)
    ball((0.35, -0.29, 1.215), 0.042, paint("#7fe3b4", rough=0.1, coat=1.0, glow=0.6, key="orb"), b)


def juliet():
    b = figure("#c85d73", sleeves="#e9a9b0", trousers="#c85d73", tone="light", skirt="#c85d73")
    h = head(b, tone="light", nose=0.095, brow="#3b241c", mood=0.3, cheeks="#e88f86")
    hood(h, lock("#3b241c"), front=0.48, back=-1.0)
    blob([(0.96 * s, -0.06 + 0.12 * m, 0.18 - 0.20 * n, 0.21) for s in (-1, 1) for n in range(10) for m in range(2)], lock("#3b241c"), h)
    for n in range(9):
        a = math.radians(-84 + n * 21)
        flower(h, (math.sin(a) * 1.10, -math.cos(a) * 0.62 - 0.12, 0.62 + 0.30 * math.cos(a)), (WHITE, ROSE, CORAL)[n % 3], 0.17, turn=(-24, 0, math.degrees(a)))
    lathe([(0.075, 0.02), (0.125, 0.0), (0.15, -0.03), (0.075, -0.01)], cloth(CREAM), b, at=(0, -0.022, 0.862), wave=(12, 0.05))


def truffaldino():
    b = figure(pattern("#d9483b", "#f0c23f", 9.5), sleeves=pattern("#3f8fc0", "#f8f7f2", 11.5), trousers=pattern("#2f8f5e", "#f0c23f", 10.5), tone="tan")
    h = head(b, hat=True, tone="tan", nose=0.15, long=0.10, brow=None, mouth=(-0.46, 0.36))
    band = paint("#1b1d20", rough=0.45, coat=0.2, key="mask")
    hood(h, band, front=0.52, back=0.1, size=(1.0, 0.985, 1.06), thick=0.03, at=(0, -0.012, 0))
    for side in (-1, 1):
        ring((0.37 * side, -0.875, 0.12), 0.275, 0.095, band, h, turn=(90, 0, 21 * side), size=(1, 1.12, 0.9))
        rod((0.18 * side, -0.97, 0.52), (0.58 * side, -0.84, 0.62), 0.06, band, h, thin=0.03)
    cushion((0, -0.93, 0.13), (0.34, 0.18, 0.26), band, h, round_=0.45)
    hat = empty(h, (0, 0.05, 0.60), (4, 8, 0))
    lathe([(1.0, 0), (1.10, 0.05), (1.04, 0.22), (0.90, 0.40), (0.55, 0.50), (0.001, 0.52)], felt(CREAM), hat, wave=(3, 0.06))
    ball((0.95, 0.05, 0.42), (0.22, 0.17, 0.30), paint("#e9e2d2", rough=0.95, bump=0.9, scale=90, key="tail"), hat, turn=(0, 40, 0))
    ruff(b, wide=0.16, waves=12, amount=0.10)


def segismundo():
    b = figure("#8a6a4d", trousers="#5e4836", tone="tan", sleeves="#cbb79a")
    h = head(b, tone="tan", nose=0.15, brow="#3a2419", mood=-0.3)
    curls(h, "#3a2419", size=0.25)
    beard(h, "#3a2419", "full")
    crown(h, kit.brass(), points=5, wide=0.72, high=0.34, z=0.86, turn=(6, -4, 0), balls=False)
    lathe([(0.06, 0.05), (0.14, 0.05), (0.205, 0.0), (0.225, -0.07), (0.19, -0.09), (0.06, 0.0)], paint("#b99a74", rough=0.98, bump=1.0, scale=60, key="pelt"), b, at=(0, -0.02, 0.86), wave=(13, 0.05))
    iron = paint("#7d868a", rough=0.35, metal=1.0, key="iron")
    for side in (-1, 1):
        ring((0.300 * side, -0.175, 0.725), 0.052, 0.013, iron, b, turn=(62, 0, 20 * side))
    for n in range(9):
        t = n / 8
        ring((-0.27 + 0.54 * t, -0.235 - 0.05 * math.sin(math.pi * t), 0.70 - 0.115 * math.sin(math.pi * t)), 0.026, 0.0075, iron, b, turn=(90 if n % 2 else 25, 20, 0), size=(1.35, 1, 1))


def miranda():
    b = figure("#7fc7c9", sleeves="#d5efec", trousers="#7fc7c9", tone="light", skirt="#7fc7c9")
    h = head(b, tone="light", nose=0.095, brow="#b98a4d", mood=0.55, lift=0.06, cheeks="#ee9f8f")
    hood(h, lock("#e2bd76"), front=0.50, back=-1.0)
    blob([((0.98 + 0.10 * math.sin(n * 1.5)) * s, -0.10 + 0.10 * m, 0.20 - 0.18 * n, 0.21) for s in (-1, 1) for n in range(11) for m in range(2)], lock("#e2bd76"), h)
    star = [(math.sin(math.radians(36 * n)) * (1 if n % 2 == 0 else 0.42), math.cos(math.radians(36 * n)) * (1 if n % 2 == 0 else 0.42)) for n in range(10)]
    plate(star, 0.16, paint(CORAL, rough=0.8, bump=0.7, scale=60, key="starfish"), h, at=(0.60, -0.74, 0.72), turn=(-34, 14, 24), size=0.27, edge=0.06)
    for n in range(13):
        a = math.radians(-66 + n * 11)
        ball((math.sin(a) * 0.098, -0.095 - 0.052 * math.cos(a), 0.852 - 0.030 * math.cos(a)), 0.0125, paint("#fbf6ec", rough=0.15, coat=0.8, key="pearl"), b)


def lady_macbeth():
    b = figure("#4a1f33", trousers="#4a1f33", tone="pale", skirt="#4a1f33", left=(0.225, -0.32, 0.765))
    h = head(b, tone="pale", nose=0.105, long=0.06, brow="#1d1716", mood=-0.75, lift=0.02)
    hood(h, lock("#1d1716"), front=0.42, back=-1.0)
    ball((0, -0.70, 0.72), (0.20, 0.20, 0.30), lock("#1d1716"), h, turn=(-30, 0, 0))
    blob([(0.96 * s, 0.0 + 0.12 * m, 0.12 - 0.20 * n, 0.21) for s in (-1, 1) for n in range(9) for m in range(2)], lock("#1d1716"), h)
    crown(h, kit.brass(), points=7, wide=0.74, high=0.30, z=0.74, turn=(6, 0, 0))
    candle = empty(b, (0.232, -0.345, 0.80))
    lathe([(0.001, -0.02), (0.055, -0.016), (0.060, 0.0), (0.030, 0.004), (0.022, 0.02), (0.001, 0.02)], kit.brass(), candle)
    rod((0, 0, 0.02), (0, 0, 0.125), 0.017, paint("#fbf3df", rough=0.5, key="wax"), candle)
    lathe([(0.001, 0), (0.012, 0.010), (0.014, 0.024), (0.006, 0.048), (0.001, 0.058)], paint("#ffb547", glow=6.0, key="flame"), candle, at=(0, 0, 0.140))
    lathe([(0.07, 0.02), (0.125, 0.075), (0.150, 0.15), (0.146, 0.15), (0.115, 0.075), (0.06, 0.01)], cloth("#6b2b45"), b, at=(0, 0.015, 0.855), steps=64)


def puck():
    b = figure("#4f8a3f", trousers="#6e4a33", tone="tan", shoes="#4d3524")
    h = head(b, tone="tan", nose=0.12, brow="#a3431f", mood=-0.45, lift=0.05, ears=False, mouth=(-0.42, 0.42), cheeks="#dd8a68")
    curls(h, "#b9501f", size=0.23, rise=0.70)
    for side in (-1, 1):
        plate([(0, -0.18), (0.42, 0.02), (0.98, 0.42, 0), (0.30, 0.30), (0, 0.20)], 0.10, skin("tan"), empty(h, (0.90 * side, -0.02, 0.0), (0, 0, 0), (side, 1, 1)), edge=0.05)
        horn = empty(h, (0.44 * side, -0.36, 0.98), (-6, 20 * side, 0))
        lathe([(0.15, 0), (0.13, 0.12), (0.10, 0.28), (0.055, 0.42), (0.001, 0.50)], paint("#e9dcc0", rough=0.5, bump=0.4, scale=30, key="horn"), horn)
    for n in range(9):
        a = math.radians(-80 + n * 20)
        plate(LEAF, 0.02, leafy(("#3f9a4d", "#79c25a")[n % 2]), h, at=(math.sin(a) * 1.02, -math.cos(a) * 0.86, 0.60 + 0.10 * math.cos(a)), turn=(-20, math.degrees(a) * 0.6 + (18 if n % 2 else -18), math.degrees(a) * 0.5), size=0.42, edge=0.02)
        plate(LEAF, 0.004, leafy(("#3f9a4d", "#79c25a")[n % 2]), b, at=(math.sin(a) * 0.115, -0.02 - math.cos(a) * 0.10, 0.875), turn=(24, 180 + math.degrees(a) * 0.4, math.degrees(a) * 0.8), size=0.10, edge=0.002)


def laertes():
    b = figure("#f4f4ef", trousers="#e6e7e1", tone="light", gloves="#f4f4ef", left=(0.335, -0.235, 0.735))
    h = head(b, tone="light", nose=0.125, brow="#5b3a20", mood=-0.15)
    hood(h, lock("#5b3a20"), front=0.52, back=-0.75, hat=True)
    mask = hood(h, paint("#3b4347", rough=0.4, metal=0.6, bump=1.0, scale=26, key="mesh"), front=0.70, back=0.15, size=(1.10, 1.12, 1.24), at=(0, -0.02, 0.06))
    ring((0, -0.10, 0.60), 1.09, 0.075, paint("#f4f4ef", rough=0.8, key="rim"), h, turn=(-20, 0, 0))
    lathe([(0.058, 0.0), (0.080, 0.002), (0.083, 0.045), (0.060, 0.05)], cloth("#f4f4ef"), b, at=(0, -0.03, 0.865))
    for z in (0.79, 0.72, 0.65, 0.58):
        ball((0.055, -0.185 + (z - 0.6) * 0.16, z), 0.0095, kit.brass(), b)
    steel = paint("#c9d1d3", rough=0.16, metal=1.0, key="blade")
    rod((0.345, -0.265, 0.70), (0.330, -0.33, 1.28), 0.0065, steel, b, thin=0.004)
    lathe([(0.001, 0.0), (0.045, 0.006), (0.056, 0.022), (0.048, 0.022), (0.001, 0.012)], kit.brass(), b, at=(0.348, -0.268, 0.757), turn=(-6, 5, 0))
    ball((0.330, -0.332, 1.29), 0.011, paint(CORAL, key="tip"), b)


def titania():
    b = figure("#b9d9c4", sleeves="#e7f4ea", trousers="#b9d9c4", tone="pale", skirt=pattern("#b9d9c4", "#d9c6ec", 3.0))
    h = head(b, tone="pale", nose=0.09, brow="#9d8ac0", mood=0.1, lift=0.05, cheeks="#e9a9c0")
    hood(h, lock("#cfc0ea"), front=0.50, back=-1.0)
    blob([((0.98 + 0.08 * math.sin(n * 1.6)) * s, -0.06 + 0.12 * m, 0.16 - 0.19 * n, 0.21) for s in (-1, 1) for n in range(11) for m in range(2)], lock("#cfc0ea"), h)
    ringed = empty(h, (0, 0.0, 0.76), (4, 0, 0))
    ring((0, 0, 0.02), 0.80, 0.05, kit.brass(), ringed)
    for n in range(9):
        a = math.radians(-80 + n * 20)
        plate(LEAF, 0.02, paint(("#f2b8cf", "#bfe6d0", "#d9c6ec")[n % 3], rough=0.4, coat=0.4, key="petal"), ringed, at=(math.sin(a) * 0.82, -math.cos(a) * 0.80, 0.02), turn=(-8, math.degrees(a) * 0.45, math.degrees(a) * 0.5), size=0.52 + 0.24 * math.cos(a), edge=0.02)
    wing = veil("#c9f5e3", 0.78)
    for side in (-1, 1):
        group = empty(b, (0.05 * side, 0.115, 0.80), (0, 0, 0), (0.70 * side, 1, 0.95))
        plate([(0, 0), (0.13, 0.30), (0.36, 0.52), (0.52, 0.44), (0.47, 0.20), (0.26, 0.02)], 0.004, wing, group, edge=0.004)
        plate([(0, 0), (0.24, -0.02), (0.41, -0.16), (0.36, -0.30), (0.18, -0.26)], 0.004, wing, group, edge=0.004)


def vasantasena():
    b = figure("#d97a2b", sleeves="#c2456b", trousers="#d97a2b", tone="brown", skirt="#d97a2b", left=(0.10, -0.34, 0.66), right=(-0.10, -0.34, 0.66))
    h = head(b, tone="brown", nose=0.11, brow="#1b1413", mood=0.15, lift=0.03, cheeks="#a9573e")
    hood(h, lock("#1b1413"), front=0.50, back=-0.95)
    ball((0, 0.35, 0.92), (0.50, 0.46, 0.44), lock("#1b1413"), h)
    for n in range(11):
        a = math.radians(-100 + n * 20)
        flower(h, (math.sin(a) * 0.64, 0.10 - math.cos(a) * 0.30, 1.00 + 0.08 * math.cos(a)), WHITE, 0.13, turn=(-30, 0, math.degrees(a) * 0.6))
    tube([(0, -0.62, 0.92), (0, -0.88, 0.74), (0, -0.965, 0.60)], 0.026, kit.brass(), h)
    ball((0, -0.985, 0.52), (0.075, 0.05, 0.095), paint("#c9304a", rough=0.15, coat=0.8, key="ruby"), h)
    ball((0, -0.985, 0.30), 0.045, paint("#c9304a", rough=0.4, key="bindi"), h)
    for side in (-1, 1):
        ring((1.0 * side, -0.05, -0.34), 0.135, 0.040, kit.brass(), h, turn=(90, 0, 90))
        ball((1.0 * side, -0.05, -0.54), 0.075, paint("#2b9f8c", rough=0.2, coat=0.6, key="stone"), h)
    ring((-0.12, -1.045, -0.16), 0.055, 0.014, kit.brass(), h, turn=(90, 0, 0))
    lathe([(0.065, 0.035), (0.105, 0.028), (0.138, -0.012), (0.146, -0.045), (0.120, -0.03), (0.065, 0.01)], kit.brass(), b, at=(0, -0.025, 0.86), wave=(18, 0.04))
    tube([(0.155, -0.01, 0.835), (0.06, -0.165, 0.76), (-0.10, -0.205, 0.64), (-0.185, -0.12, 0.54)], 0.040, cloth("#f0b83f"), b, thin=[0.9, 1.1, 1.1, 0.9])
    clay = paint("#b5633d", rough=0.85, bump=0.4, scale=50, key="clay")
    cart = empty(b, (0, -0.385, 0.685))
    cushion((0, 0, 0), (0.155, 0.095, 0.045), clay, cart, round_=0.3, soft=1)
    for x in (-0.055, 0.055):
        for y in (-0.055, 0.055):
            lathe([(0.001, -0.009), (0.032, -0.008), (0.032, 0.008), (0.001, 0.009)], paint("#8f4a2c", rough=0.85, key="wheel"), cart, at=(x, y, -0.026), turn=(90, 0, 0))
    ball((0.0, 0, 0.040), (0.030, 0.026, 0.026), clay, cart)


def cordelia():
    b = figure("#e9ecf2", sleeves="#c9d6e8", trousers="#c9d6e8", tone="fair", skirt="#c9d6e8")
    h = head(b, tone="fair", nose=0.10, brow="#a8743a", mood=0.12)
    hood(h, lock("#d29a50"), front=0.50, back=-0.95)
    for n in range(9):
        side = 1 if n % 2 else -1
        ball((0.80 - 0.035 * n + 0.085 * side, -0.55 - 0.045 * n, -0.16 - 0.150 * n), (0.185 - 0.007 * n, 0.165, 0.135), lock("#d29a50"), h, turn=(0, 38 * side, 0))
    ball((0.49, -0.95, -1.52), (0.115, 0.115, 0.07), cloth("#6d8fb8"), h)
    blob([(0.48, -0.96, -1.62 - 0.09 * n, 0.12 - 0.025 * n) for n in range(3)], lock("#d29a50"), h)
    ring((0, 0.0, 0.60), 0.99, 0.036, paint("#dfe6e8", rough=0.18, metal=1.0, key="silver"), h, turn=(-10, 0, 0))
    ball((0, -1.0, 0.77), (0.065, 0.05, 0.085), paint("#6fb7e0", rough=0.12, coat=0.8, key="gem"), h)
    lathe([(0.062, 0.03), (0.10, 0.02), (0.13, -0.005), (0.062, 0.0)], cloth(WHITE), b, at=(0, -0.022, 0.862))


def cassandra():
    b = figure("#f1ece0", trousers="#f1ece0", tone="tan", skirt="#f1ece0")
    h = head(b, tone="tan", nose=0.115, long=0.08, brow="#2b1b14", mood=0.75, lift=0.10, eye=1.16)
    curls(h, "#2b1b14", size=0.24, rise=0.74, around=(-150, 151, 17))
    blob([(1.02 * s, 0.05, -0.35 - 0.20 * n, 0.24) for s in (-1, 1) for n in range(6)], lock("#2b1b14"), h)
    for n in range(12):
        a = math.radians(-88 + n * 16)
        plate(LEAF, 0.02, paint("#d8b04e", rough=0.3, metal=1.0, key="laurel"), h, at=(math.sin(a) * 1.10, -math.cos(a) * 0.98, 0.58 + 0.04 * math.cos(a)), turn=(-12, 62 if a > 0 else -62, math.degrees(a) * 0.9), size=0.36, edge=0.02)
    for side in (-1, 1):
        ball((0.132 * side, -0.075, 0.845), 0.019, kit.brass(), b)
    tube([(0.135, -0.09, 0.84), (0.02, -0.185, 0.72), (-0.09, -0.21, 0.60), (-0.17, -0.15, 0.52)], 0.030, cloth("#4e8f7a"), b, thin=[0.7, 1.1, 1.2, 0.9])


def bassanio():
    b = figure("#b23a3a", trousers="#7a2830", tone="light", sleeves=CREAM, left=(0.075, -0.335, 0.705), right=(-0.075, -0.335, 0.705))
    h = head(b, hat=True, tone="light", nose=0.13, brow="#33211a", mood=0.1)
    hood(h, lock("#33211a"), front=0.54, back=-0.9, hat=True)
    beard(h, "#33211a", "point", -0.05)
    moustache(h, "#33211a", wide=0.36, curl=0.10, thick=0.06)
    hat = empty(h, (0, 0.05, 0.62), (4, -12, 0))
    lathe([(0.99, 0), (1.08, 0.04), (1.42, 0.16), (1.36, 0.34), (0.95, 0.44), (0.001, 0.47)], felt("#2f5d8c"), hat, wave=(7, 0.02))
    ball((0.66, -0.80, 0.22), 0.10, kit.brass(), hat)
    ruff(b, wide=0.14)
    lead = paint("#8c979d", rough=0.42, metal=0.85, key="leaden")
    box = empty(b, (0, -0.385, 0.70))
    cushion((0, 0, -0.028), (0.165, 0.11, 0.075), lead, box, round_=0.15, soft=1)
    lathe([(0.001, 0.055), (0.04, 0.045), (0.078, 0.012), (0.085, 0.0), (0.001, 0.0)], lead, box, at=(0, 0, 0.012), size=(1.02, 0.70, 1))
    cushion((0, -0.058, 0.0), (0.030, 0.012, 0.036), kit.brass(), box, round_=0.4, soft=1)


def touchstone():
    b = figure(pattern("#2f8f5e", "#f0c23f", 1.0, (0, 0, 0)), sleeves=pattern("#f0c23f", "#d9483b", 9), trousers="#d9483b", tone="fair")
    h = head(b, tone="fair", nose=0.15, brow="#7c4a25", mood=0.5, lift=0.06, cheeks="#e7796a", mouth=(-0.42, 0.40))
    hood(h, felt("#2f8f5e"), front=0.62, back=-0.75, size=(1.06, 1.05, 1.12))
    for color, bend, side in (("#d9483b", 1.0, -1), ("#f0c23f", 1.0, 1), ("#2f8f5e", 0.0, 0)):
        if side:
            points = [(0.42 * side, 0.0, 0.88), (0.95 * side, -0.05, 1.42), (1.50 * side, -0.12, 1.28), (1.72 * side, -0.18, 0.72)]
        else:
            points = [(0, 0.0, 1.0), (0, 0.02, 1.50), (0.12, -0.10, 1.86), (0.30, -0.42, 1.80)]
        tube(points, 0.30, felt(color), h, thin=[1.25, 1.0, 0.62, 0.22])
        end = points[-1]
        ball((end[0], end[1], end[2] - 0.10), 0.135, kit.brass(), h)
    for n in range(8):
        a = math.radians(-105 + n * 30)
        plate([(-0.055, 0), (0, -0.115, 0), (0.055, 0)], 0.006, cloth(("#d9483b", "#f0c23f")[n % 2]), b, at=(math.sin(a) * 0.125, -0.02 - math.cos(a) * 0.110, 0.865), turn=(22, 0, math.degrees(a)), size=1.15, edge=0.003)
        ball((math.sin(a) * 0.150, -0.02 - math.cos(a) * 0.172, 0.738), 0.0125, kit.brass(), b)


def alcestis():
    b = figure("#dfe6e2", sleeves="#dfe6e2", trousers="#dfe6e2", tone="light", skirt="#dfe6e2")
    h = head(b, tone="light", nose=0.105, brow="#6b4632", mood=0.35, lift=0.02)
    hood(h, lock("#6b4632"), front=0.50, back=-0.9)
    sheer = veil("#f4fbf7", 0.62)
    hood(h, sheer, front=0.66, back=-1.0, size=(1.20, 1.18, 1.22), thick=0.03)
    lathe([(0.205, 0.30), (0.215, 0.16), (0.245, 0.0), (0.275, -0.16), (0.29, -0.28)], sheer, b, at=(0, 0.02, 0.78), wave=(10, 0.05), size=(1.0, 0.55, 1.0))
    for n in range(9):
        a = math.radians(-72 + n * 18)
        flower(h, (math.sin(a) * 1.08, -math.cos(a) * 0.86, 0.74 + 0.16 * math.cos(a)), WHITE if n % 2 else "#cfe9d8", 0.12, turn=(-22, 0, math.degrees(a) * 0.8))
        plate(LEAF, 0.02, leafy("#4f9a63"), h, at=(math.sin(a + 0.15) * 1.10, -math.cos(a + 0.15) * 0.86, 0.72 + 0.16 * math.cos(a)), turn=(-20, 70 if n % 2 else -70, math.degrees(a) * 0.8), size=0.24, edge=0.02)


# ---- rows G, H and J: languages, machines and the workshop

def steel(rough=0.26):
    return paint("#b4bfc3", rough=rough, metal=1.0, key="steel")


def key(parent, at, turn=(0, 0, 0), size=0.1, mat=None):
    """An old key. Its ring is at the top."""
    mat = mat or kit.brass()
    k = empty(parent, at, turn, size)
    ring((0, 0, 0.62), 0.27, 0.085, mat, k, turn=(90, 0, 0))
    rod((0, 0, 0.32), (0, 0, -0.80), 0.075, mat, k)
    for z, long in ((-0.52, 0.30), (-0.76, 0.40)):
        cushion((long / 2, 0, z), (long, 0.12, 0.15), mat, k, round_=0.2, soft=1)
    return k


def lantern(parent, at, size=0.1, light="#ffc766"):
    """A lantern with a light. Its handle is at the top."""
    iron = paint("#3a3f42", rough=0.45, metal=0.7, key="iron")
    lamp = empty(parent, at, (0, 0, 20), size)
    lathe([(0.001, -0.95), (0.62, -0.95), (0.64, -0.86), (0.56, -0.80), (0.001, -0.80)], iron, lamp)
    lathe([(0.001, -0.80), (0.42, -0.78), (0.44, 0.0), (0.42, 0.42), (0.001, 0.44)], paint(light, rough=0.3, glow=2.2, key="light"), lamp)
    for n in range(4):
        a = math.radians(45 + 90 * n)
        rod((math.sin(a) * 0.52, math.cos(a) * 0.52, -0.82), (math.sin(a) * 0.52, math.cos(a) * 0.52, 0.45), 0.05, iron, lamp)
    lathe([(0.62, 0.42), (0.66, 0.50), (0.30, 0.86), (0.12, 0.98), (0.001, 1.0)], iron, lamp)
    ring((0, 0, 1.16), 0.20, 0.045, iron, lamp, turn=(90, 0, 0))
    return lamp


def book(parent, at, turn, size=1.0, cover="#7a3b2b", text=None):
    page = empty(parent, at, turn, size)
    cushion((0, 0, 0), (0.200, 0.052, 0.250), paint(CREAM, rough=0.85, key="paper"), page, round_=0.06, soft=1)
    for y in (-0.030, 0.030):
        cushion((0, y, 0), (0.216, 0.012, 0.268), paint(cover, rough=0.55, coat=0.2, bump=0.4, scale=120, key="cover"), page, round_=0.3, soft=1)
    cushion((-0.106, 0, 0), (0.014, 0.070, 0.268), paint(cover, rough=0.55, coat=0.2, bump=0.4, scale=120, key="cover"), page, round_=0.4, soft=1)
    if text:
        kit.word(text, 0.092, kit.brass(), page, at=(0.004, -0.037, 0))
    return page


def lap(body, color):
    """Close the skirt at the top."""
    ball((0, -0.232, 0.668), (0.146, 0.212, 0.050), cloth(color), body, turn=(-4, 0, 0))


def short(group, color):
    """A short beard along the jaw."""
    around = [(math.sin(a) * 0.80, -math.cos(a) * 0.74, -0.40 - 0.36 * math.cos(a), 0.185) for a in (math.radians(d) for d in range(-90, 91, 12))]
    blob(around + [(x * 0.70, y * 0.93, z - 0.13, 0.17) for x, y, z, _ in around[3:-3]], lock(color), group, detail=0.06)


def cleopatra():
    black, linen = "#17110f", "#f4efe2"
    b = figure(linen, sleeves=skin("tan"), trousers=linen, tone="tan", shoes="#c9a35a", skirt=linen, left=(0.115, -0.355, 0.705), right=(-0.115, -0.355, 0.705))
    lap(b, linen)
    h = head(b, tone="tan", nose=0.11, long=0.05, brow=black, mood=-0.25, lift=0.02)
    hood(h, lock(black), front=0.46, back=-1.0)
    for side in (-1, 1):
        cushion((0.985 * side, 0.02, -0.40), (0.36, 1.20, 1.74), lock(black), h, round_=0.40)
        rod((0.54 * side, -0.885, 0.12), (0.80 * side, -0.68, 0.17), 0.030, paint(black, key="line"), h, thin=0.012)
        ball((0.99 * side, -0.62, -0.92), (0.10, 0.07, 0.10), kit.brass(), h)
    cushion((0, -0.70, 0.66), (1.34, 0.42, 0.30), lock(black), h, turn=(-28, 0, 0), round_=0.45)
    ring((0, -0.03, 0.60), 1.02, 0.060, kit.brass(), h, turn=(-14, 0, 0), size=(1.0, 0.98, 1.0))
    tube([(0, -0.98, 0.84), (0, -1.12, 0.92), (0, -1.00, 1.08), (0, -1.10, 1.24)], 0.060, kit.brass(), h, thin=[0.9, 1.0, 1.1, 0.9])
    ball((0, -1.06, 1.10), (0.13, 0.05, 0.17), kit.brass(), h)
    ball((0, -1.16, 1.27), (0.065, 0.09, 0.055), kit.brass(), h)
    for n, color in enumerate(("#2b8f86", BRASS, "#c4502f", BRASS, "#2b5f9a")):
        r = 0.066 + 0.025 * n
        lathe([(r, 0.030 - 0.0135 * n), (r + 0.026, 0.030 - 0.0135 * (n + 1)), (r + 0.026, 0.022 - 0.0135 * (n + 1)), (r, 0.022 - 0.0135 * n)], kit.brass() if color == BRASS else paint(color, rough=0.25, coat=0.6, key="enamel"), b, at=(0, -0.028, 0.862), turn=(6, 0, 0))
    straw = paint("#b98a4e", rough=0.85, bump=1.0, scale=70, key="straw")
    bowl = empty(b, (0, -0.400, 0.700), (0, 0, 0), 0.1)
    lathe([(0.001, -0.62), (0.80, -0.62), (1.12, 0.0), (1.18, 0.10), (1.08, 0.12), (0.98, 0.02), (0.001, 0.0)], straw, bowl)
    ring((0, 0, 0.09), 1.13, 0.075, straw, bowl)
    for n, (x, y, z) in enumerate(((-0.55, -0.45, 0.20), (0.05, -0.62, 0.22), (0.60, -0.40, 0.20), (-0.30, 0.15, 0.30), (0.40, 0.25, 0.30), (0.02, -0.12, 0.44))):
        ball((x, y, z), (0.32, 0.32, 0.34), paint(("#5b3560", "#6f8a3a")[n % 3 == 1], rough=0.45, coat=0.3, key="fig"), bowl)
        rod((x, y, z + 0.30), (x + 0.03, y, z + 0.44), 0.045, paint("#6b7a3c", key="stalk"), bowl)
    scale = paint("#3f8f4c", rough=0.3, coat=0.5, bump=0.7, scale=90, key="scale")
    tube([(0.50, 0.10, 0.25), (0.98, -0.35, 0.42), (0.92, -0.62, 0.95), (0.62, -0.62, 1.12), (0.70, -0.92, 1.42)], 0.105, scale, bowl, thin=[0.9, 1.1, 1.0, 0.95, 0.9])
    ball((0.70, -1.00, 1.45), (0.17, 0.22, 0.13), scale, bowl)
    for side in (-1, 1):
        ball((0.70 + 0.09 * side, -1.15, 1.51), 0.038, paint(INK, rough=0.1, coat=1.0, key="bead"), bowl)
    rod((0.70, -1.20, 1.42), (0.70, -1.40, 1.36), 0.016, paint("#d3394a", key="tongue"), bowl)


def viola():
    teal, deep = "#2f8089", "#1f4f57"
    b = figure(teal, trousers=deep, tone="fair", sleeves=teal, right=(-0.242, -0.340, 0.800))
    h = head(b, hat=True, tone="fair", nose=0.10, brow="#8a4a24", mood=0.25, lift=0.04, cheeks="#ef9d8e")
    hood(h, lock("#a85a2c"), front=0.52, back=-0.95, hat=True)
    blob([(0.90 * s, -0.22 + 0.12 * m, 0.10 - 0.15 * n, 0.17) for s in (-1, 1) for n in range(3) for m in range(2)], lock("#a85a2c"), h)
    tube([(0.88, -0.36, -0.10), (1.06, -0.46, -0.48), (0.90, -0.60, -0.92), (1.08, -0.62, -1.34)], 0.150, lock("#a85a2c"), h, thin=[1.0, 1.15, 0.95, 0.25])
    hat = empty(h, (0, 0.05, 0.62), (5, -14, 0))
    lathe([(0.99, 0), (1.10, 0.04), (1.40, 0.18), (1.32, 0.36), (0.90, 0.46), (0.001, 0.48)], felt(deep), hat, wave=(6, 0.03))
    feather(hat, MUSTARD, (0.88, -0.15, 0.20), (-18, 44, 0), 1.30, 0.26)
    ball((0.76, -0.80, 0.20), 0.10, kit.brass(), hat)
    ruff(b, wide=0.142, waves=14)
    for z in (0.79, 0.73, 0.67, 0.61):
        ball((0, -0.168 - (0.79 - z) * 0.16, z), 0.0105, kit.brass(), b)
    rod((-0.242, -0.370, 0.755), (-0.246, -0.390, 0.945), 0.0062, kit.brass(), b)
    false = empty(b, (-0.246, -0.397, 0.957), (0, -6, 0), 0.088)
    for side in (-1, 1):
        tube([(0.02 * side, 0, 0), (0.36 * side, -0.03, -0.12), (0.74 * side, 0, -0.03), (1.0 * side, 0.03, 0.26)], 0.185, lock("#2a1b15"), false, thin=[0.9, 1.1, 0.72, 0.15])


def figaro():
    b = figure(pattern("#c23b3b", CREAM, 5.5, (0, 90, 0), "stripes"), sleeves=WHITE, trousers="#23484f", tone="tan", left=(0.205, -0.340, 0.800))
    dark = "#1f1512"
    h = head(b, tone="tan", nose=0.15, long=0.08, brow=dark, mood=0.15, lift=0.08, cheeks="#dd8a68", mouth=(-0.45, 0.38))
    hood(h, lock(dark), front=0.50, back=-0.85)
    blob([(-0.55 + 0.20 * n, -0.62 - 0.10 * math.sin(n * 0.7), 0.84 + 0.18 * math.sin(n * 0.6), 0.26) for n in range(6)] + [(0.30, -0.70, 1.12, 0.22), (0.05, -0.62, 1.18, 0.22)], lock(dark), h, detail=0.07)
    for side in (-1, 1):
        blob([(0.93 * side, -0.32, 0.10 - 0.14 * n, 0.16) for n in range(4)], lock(dark), h, detail=0.07)
    moustache(h, dark, wide=0.44, curl=0.20, thick=0.055)
    ring((0, 0.05, 0.62), 0.99, 0.085, cloth("#d9483b"), h, turn=(-16, 0, 0))
    knot = empty(h, (0.98, -0.02, 0.42), (0, 0, 0))
    ball((0.05, 0, 0), 0.15, cloth("#d9483b"), knot)
    for n, (x, z) in enumerate(((0.42, -0.52), (0.18, -0.68))):
        tube([(0.05, 0, 0), (x * 0.6, -0.04, z * 0.5), (x, 0.0, z)], 0.105, cloth("#d9483b"), knot, thin=[0.6, 1.1, 0.7])
    comb = empty(b, (-0.318, -0.285, 0.800), (-8, -76, 0), 0.066)
    ivory = paint("#2f8f86", rough=0.3, coat=0.5, key="comb")
    cushion((0, 0, 0.24), (2.1, 0.20, 0.40), ivory, comb, round_=0.4, soft=1)
    for n in range(11):
        rod((-0.90 + 0.18 * n, 0, 0.12), (-0.90 + 0.18 * n, 0, -0.62), 0.055, ivory, comb, thin=0.035)
    for side in (-1, 1):
        ball((0.042 * side, -0.150, 0.845), (0.042, 0.016, 0.027), cloth("#23484f"), b, turn=(0, -16 * side, 0))
    ball((0, -0.160, 0.845), 0.015, cloth("#23484f"), b)
    cut = empty(b, (0.208, -0.392, 0.880), (0, 14, 0), 0.1)
    for side in (-1, 1):
        half = empty(cut, (0, 0.03 * side, 0), (0, 15 * side, 0))
        plate([(-0.10, 0.0, 0), (0.10, 0.0, 0), (0.05, 0.85, 0), (0.0, 1.22, 0)], 0.03, steel(0.16), half, edge=0.02)
        rod((0, 0, 0.02), (0.0, 0, -0.42), 0.055, steel(0.16), half)
        ring((0.02 * side, 0, -0.66), 0.20, 0.060, paint("#d9483b", rough=0.3, coat=0.5, key="grip"), half, turn=(90, 0, 0))
    ball((0, -0.06, 0), 0.075, kit.brass(), cut)


def bracknell():
    dress, deep, pale = "#6d4b87", "#3e2a52", "#cdb2df"
    b = figure(dress, sleeves=dress, trousers=dress, tone="pale", skirt=dress, gloves="#efe7da", left=(0.074, -0.395, 0.826), right=(-0.074, -0.395, 0.826))
    h = head(b, hat=True, tone="pale", nose=0.135, brow="#8a847c", mood=-0.45, lift=0.12, cheeks="#e5a090", mouth=(-0.47, 0.24))
    lap(b, dress)
    hood(h, lock("#b9b3aa"), front=0.50, back=-0.95, hat=True)
    blob([(0.93 * s, -0.24 + 0.14 * m, 0.16 - 0.15 * n, 0.19) for s in (-1, 1) for n in range(3) for m in range(2)], lock("#b9b3aa"), h)
    hat = brim(h, felt(deep), wide=2.05, z=0.55, turn=(3, -8, 0), wave=(3, 0.05), high=0.50, top=0.88, band=pale)
    feather(hat, WHITE, (0.55, 0.05, 0.30), (-22, 66, 10), 1.40, 0.42)
    feather(hat, pale, (0.35, 0.00, 0.36), (-18, 40, 0), 1.22, 0.40)
    feather(hat, WHITE, (0.10, 0.05, 0.36), (-14, 12, 0), 1.02, 0.36)
    for n, color in enumerate((ROSE, WHITE, PLUM, ROSE)):
        a = math.radians(-64 + n * 26)
        flower(hat, (math.sin(a) * 1.10, -math.cos(a) * 1.10, 0.24), color, 0.23, turn=(0, 0, math.degrees(a)))
    lathe([(0.062, 0.0), (0.071, 0.01), (0.069, 0.070), (0.078, 0.082), (0.070, 0.086)], cloth(WHITE), b, at=(0, -0.034, 0.856), wave=(20, 0.02))
    ball((0, -0.128, 0.856), (0.021, 0.010, 0.026), kit.brass(), b)
    ball((0, -0.137, 0.856), (0.014, 0.006, 0.019), paint("#e9b7a6", rough=0.3, coat=0.4, key="cameo"), b)
    hide = paint("#4a2c20", rough=0.38, coat=0.35, bump=0.5, scale=70, key="hide")
    bag = empty(b, (0, -0.448, 0.744))
    cushion((0, 0, -0.006), (0.235, 0.100, 0.118), hide, bag, round_=0.40, soft=1, puff=0.08)
    cushion((0, 0, 0.056), (0.190, 0.044, 0.020), kit.brass(), bag, round_=0.4, soft=1)
    for side in (-1, 1):
        ball((0.012 * side, -0.004, 0.074), 0.0125, kit.brass(), bag)
    tube([(-0.070, 0.004, 0.056), (-0.074, 0.012, 0.100), (-0.040, 0.016, 0.122), (0.040, 0.016, 0.122), (0.074, 0.012, 0.100), (0.070, 0.004, 0.056)], 0.0105, hide, bag)


def hotspur():
    iron, fire = steel(0.30), "#c8501d"
    b = figure(iron, sleeves=paint("#6f7a80", rough=0.45, metal=0.8, bump=1.0, scale=200, key="mail"), trousers="#6b2a22", tone="fair", shoes="#4a4f52", left=(0.200, -0.345, 0.800))
    lathe([(0.066, 0.055), (0.092, 0.040), (0.140, 0.0), (0.150, -0.020), (0.062, 0.010)], iron, b, at=(0, -0.026, 0.862), turn=(4, 0, 0))
    for side in (-1, 1):
        for n in range(3):
            ball(((0.162 + 0.018 * n) * side, -0.035, 0.822 - 0.030 * n), (0.070 - 0.006 * n, 0.080 - 0.006 * n, 0.038), iron, b, turn=(0, 32 * side, 0))
        ball((0.166 * side, -0.112, 0.828), 0.010, kit.brass(), b)
    rod((0, -0.186, 0.800), (0, -0.222, 0.560), 0.0065, iron, b)
    h = head(b, tone="fair", nose=0.13, brow="#a23f16", mood=-0.60, lift=0.02, cheeks="#ea8f72")
    hood(h, lock(fire), front=0.52, back=-0.70)
    for n in range(13):
        a = math.radians(-96 + 16 * n)
        lathe([(0.001, 0.0), (0.24, 0.02), (0.18, 0.24), (0.075, 0.46), (0.001, 0.56)], lock(fire), h, at=(math.sin(a) * 0.80, -0.20 + 0.22 * (n % 2), 0.26 + 0.66 * math.cos(a)), turn=(14, math.degrees(a) * 0.86 + 16, 0))
    short(h, fire)
    moustache(h, fire, wide=0.36, curl=0.06, thick=0.075)
    tube([(0.150, -0.075, 0.830), (0.070, -0.185, 0.760), (-0.060, -0.222, 0.650), (-0.165, -0.150, 0.540)], 0.032, cloth("#2c5fa8"), b, thin=[0.9, 1.1, 1.1, 0.9])
    page = empty(b, (0.202, -0.405, 0.865), (12, 10, -8), 0.056)
    cushion((0, 0, 0), (2.5, 0.10, 2.9), paint(CREAM, rough=0.8, key="paper"), page, round_=0.4, soft=1)
    for n in range(6):
        rod((-0.90, -0.07, 1.05 - 0.36 * n), (0.90 - 0.30 * (n % 3), -0.07, 1.05 - 0.36 * n), 0.030, paint("#6f655a", key="ink"), page)
    ball((0.75, -0.10, -1.12), (0.26, 0.10, 0.26), paint("#c9304a", rough=0.35, coat=0.4, key="seal"), page)


def malaprop():
    rose, wig = "#d8738c", lock("#f4efe8")
    b = figure(rose, sleeves=rose, trousers=rose, tone="pale", skirt=pattern(rose, "#f3d3da", 7.0, (0, 90, 0), "stripes"), belly=1.10, left=(0.098, -0.400, 0.765), right=(-0.098, -0.400, 0.765))
    lap(b, rose)
    h = head(b, tone="pale", nose=0.14, brow="#9a9189", mood=0.40, lift=0.12, cheeks="#ec6d80", mouth=(-0.46, 0.24))
    hood(h, wig, front=0.52, back=-0.90)
    blob([(math.sin(n * 2.4) * (0.52 - 0.05 * lift), 0.05 + math.cos(n * 2.4) * 0.34, 0.90 + 0.22 * lift, 0.45 - 0.030 * lift) for lift in range(4) for n in range(5)], wig, h, detail=0.08)
    for side in (-1, 1):
        for n in range(3):
            rod(((0.98 + 0.05 * n) * side, -0.52, 0.16 - 0.32 * n), ((0.98 + 0.05 * n) * side, 0.36, 0.16 - 0.32 * n), 0.17, wig, h)
        ball((1.0 * side, -0.30, -0.86), (0.07, 0.07, 0.11), paint("#8fd0c6", rough=0.12, coat=0.8, key="gem"), h)
    for n in range(5):
        a = math.radians(-60 + 30 * n)
        flower(h, (math.sin(a) * 0.86, -0.12 - 0.72 * math.cos(a), 0.98 + 0.06 * math.cos(a)), ("#e9657a", CORAL, "#f0b83f")[n % 3], 0.19, turn=(-14, 0, math.degrees(a) * 0.7))
    tube([(-0.80, -0.20, 1.24), (-0.42, -0.74, 1.32), (0.10, -0.86, 1.42), (0.58, -0.56, 1.54), (0.72, -0.20, 1.60)], 0.080, cloth("#4fa3a0"), h)
    for side in (-1, 1):
        ball((0.58 + 0.19 * side, -0.62, 1.60), (0.20, 0.09, 0.15), cloth("#4fa3a0"), h, turn=(0, -24 * side, 0))
    ball((0.50, -0.86, -0.36), 0.034, paint(INK, key="spot"), h)
    lathe([(0.062, 0.035), (0.12, 0.015), (0.165, -0.035), (0.175, -0.060), (0.062, 0.01)], cloth(WHITE), b, at=(0, -0.024, 0.862), wave=(15, 0.05))
    thing = book(b, (0, -0.462, 0.800), (-8, 180, 0), 0.86, cover="#2f5d8c", text="A–Z")
    return thing


def faustus():
    robe, red = "#33283f", "#9a2f2c"
    b = figure(robe, sleeves=robe, trousers=robe, tone="light", left=(0.165, -0.370, 0.845), right=(-0.180, -0.355, 0.760))
    h = head(b, hat=True, tone="light", nose=0.13, long=0.12, brow="#4a3a30", mood=-0.35, cheeks=None)
    hood(h, lock("#4a3a30"), front=0.55, back=-0.90, hat=True)
    beard(h, "#4a3a30", "point", 0.30)
    moustache(h, "#4a3a30", wide=0.40, curl=-0.06, thick=0.080)
    cap = empty(h, (0, 0.05, 0.60), (4, 12, 0))
    lathe([(0.99, -0.04), (1.06, 0.03), (1.36, 0.10), (1.48, 0.24), (1.30, 0.40), (0.80, 0.52), (0.001, 0.55)], felt("#5b2438"), cap, wave=(5, 0.045))
    for side in (-1, 1):
        tube([(0.052 * side, -0.115, 0.862), (0.074 * side, -0.170, 0.780), (0.066 * side, -0.212, 0.650), (0.072 * side, -0.232, 0.540)], 0.029, cloth(red), b, thin=[0.8, 1.05, 1.1, 1.0])
    paper = paint("#efdfb8", rough=0.85, bump=0.4, scale=40, key="parchment")
    deed = empty(b, (0.112, -0.432, 0.758), (-6, 0, 3))
    cushion((0, 0, 0), (0.190, 0.007, 0.280), paper, deed, round_=0.3, soft=1)
    for z in (-0.142, 0.142):
        rod((-0.096, -0.004, z), (0.096, -0.004, z), 0.0125, paper, deed)
    for n in range(8):
        rod((-0.072, -0.006, 0.102 - 0.021 * n), (0.072 - 0.022 * (n % 3), -0.006, 0.102 - 0.021 * n), 0.0024, paint("#5a4633", key="ink"), deed)
    lathe([(0.001, 0), (0.026, 0.0), (0.028, 0.006), (0.020, 0.011), (0.001, 0.010)], paint("#d3252f", rough=0.28, coat=0.6, glow=0.35, key="wax"), deed, at=(0.052, -0.006, -0.096), turn=(90, 0, 0))
    tube([(-0.070, -0.007, -0.092), (-0.045, -0.007, -0.080), (-0.030, -0.007, -0.104), (0.0, -0.007, -0.088)], 0.0030, paint("#c22a30", key="signed"), deed)
    quill = empty(b, (-0.186, -0.402, 0.775), (0, 0, 0), 0.115)
    rod((0.10, -0.02, -0.55), (0, 0, 0.30), 0.030, paint(CREAM, key="shaft"), quill, thin=0.026)
    feather(quill, "#d3403a", (0, 0, 0.10), (-6, -18, 0), 1.45, 0.34)


def nora():
    blue, hair = "#3f6ea3", "#c08a48"
    b = figure(blue, sleeves=blue, trousers=blue, tone="fair", skirt=blue, left=(0.205, -0.345, 0.815))
    lap(b, blue)
    h = head(b, tone="fair", nose=0.095, brow="#8a5f33", mood=0.02, lift=0.05, cheeks="#ef9d8e")
    hood(h, lock(hair), front=0.48, back=-0.92)
    ball((0, 0.16, 1.10), (0.50, 0.48, 0.40), lock(hair), h)
    ring((0, 0.14, 0.92), 0.40, 0.080, lock(hair), h)
    blob([(0.92 * s, -0.36, 0.14 - 0.15 * n, 0.12) for s in (-1, 1) for n in range(4)], lock(hair), h)
    red = "#b9384a"
    lathe([(0.066, 0.040), (0.120, 0.022), (0.188, -0.030), (0.222, -0.120), (0.228, -0.170), (0.216, -0.172), (0.176, -0.040), (0.066, 0.012)], cloth(red), b, at=(0, -0.016, 0.858), wave=(9, 0.025), size=(1.0, 0.92, 1.0))
    for n in range(17):
        a = math.radians(-128 + 16 * n)
        rod((math.sin(a) * 0.222, -0.016 - math.cos(a) * 0.204, 0.690), (math.sin(a) * 0.226, -0.018 - math.cos(a) * 0.208, 0.655), 0.0052, cloth(CREAM), b, thin=0.0036)
    for n in range(9):
        a = math.radians(-72 + 18 * n)
        flower(b, (math.sin(a) * 0.192, -0.022 - math.cos(a) * 0.186, 0.800 - 0.012 * (n % 2)), CREAM, 0.0165, turn=(22, 0, math.degrees(a)))
    lathe([(0.060, 0.030), (0.090, 0.020), (0.108, -0.004), (0.060, 0.004)], cloth(WHITE), b, at=(0, -0.026, 0.866), wave=(12, 0.05))
    key(b, (0.205, -0.398, 0.905), (0, 10, 0), 0.098)
    bag = empty(b, (0.330, -0.430, 0.090), (0, 0, -16))
    cushion((0, 0, 0), (0.200, 0.095, 0.135), pattern("#7a4a35", "#b98a5a", 16.0), bag, round_=0.35, soft=1, puff=0.08)
    cushion((0, 0, 0.066), (0.150, 0.030, 0.016), kit.brass(), bag, round_=0.4, soft=1)
    tube([(-0.050, 0, 0.070), (-0.045, 0, 0.115), (0.045, 0, 0.115), (0.050, 0, 0.070)], 0.0085, paint("#4a2c20", rough=0.4, key="hide"), bag)


def autolycus():
    b = figure(pattern("#8c5a2b", "#c98b3c", 7.0), sleeves="#6f8a3a", trousers="#5a4a7a", tone="tan", left=(0.185, -0.360, 0.705), right=(-0.185, -0.360, 0.705))
    dark = "#2b1d15"
    h = head(b, hat=True, tone="tan", nose=0.14, long=0.16, brow=dark, mood=-0.40, lift=0.08, cheeks="#dd8a68", mouth=(-0.45, 0.42))
    hood(h, lock(dark), front=0.55, back=-0.95, hat=True)
    moustache(h, dark, wide=0.46, curl=0.22, thick=0.060)
    beard(h, dark, "point", -0.10)
    hat = brim(h, felt("#3f6a3f"), wide=1.72, z=0.52, turn=(7, -12, 0), wave=(2, 0.05), high=0.56, top=0.80, band=CORAL)
    feather(hat, "#e5ae2b", (-0.80, -0.05, 0.20), (-16, -48, 0), 1.25, 0.24)
    for n, (color, x) in enumerate((("#d9483b", 1.14), ("#f0c23f", 1.26), ("#3f8fc0", 1.36))):
        tube([(x, -0.30 + 0.10 * n, 0.06), (x + 0.12, -0.36, -0.50), (x - 0.04, -0.40, -1.00), (x + 0.12, -0.44, -1.52 + 0.16 * n)], 0.066, cloth(color), hat, thin=[0.9, 1.0, 1.0, 0.7])
    wood = paint("#8a5a35", rough=0.6, bump=0.4, scale=30, key="wood")
    tray = empty(b, (0, -0.420, 0.690), (8, 0, 0))
    cushion((0, 0, 0), (0.370, 0.190, 0.020), wood, tray, round_=0.2, soft=1)
    for y in (-0.095, 0.095):
        cushion((0, y, 0.018), (0.380, 0.012, 0.046), wood, tray, round_=0.3, soft=1)
    for x in (-0.187, 0.187):
        cushion((x, 0, 0.018), (0.012, 0.190, 0.046), wood, tray, round_=0.3, soft=1)
    for side in (-1, 1):
        tube([(0.070 * side, -0.020, 0.882), (0.130 * side, -0.150, 0.830), (0.165 * side, -0.250, 0.760), (0.180 * side, -0.330, 0.716)], 0.0105, paint("#5b3a26", rough=0.6, key="strap"), b)
    phone = empty(tray, (0.020, 0.000, 0.080), (-16, 0, 8))
    cushion((0, 0, 0), (0.078, 0.013, 0.150), paint("#15211c", rough=0.2, coat=0.6, key="phone"), phone, round_=0.42, soft=1)
    cushion((0, -0.0066, 0), (0.066, 0.003, 0.134), paint("#19c37d", rough=0.25, coat=0.5, glow=0.55, key="glass"), phone, round_=0.2, soft=1)
    for n in range(4):
        cushion((-0.016 + 0.032 * (n % 2), -0.0090, 0.028 - 0.034 * (n // 2)), (0.020, 0.003, 0.020), paint((WHITE, "#f0c23f", CORAL, SKY)[n], rough=0.4, key="tile"), phone, round_=0.4, soft=1)
    for x, color in ((-0.140, "#d9483b"), (-0.092, "#f0c23f"), (0.108, "#3f8fc0")):
        spool = empty(tray, (x, -0.030, 0.034))
        lathe([(0.001, -0.024), (0.022, -0.024), (0.022, -0.018), (0.001, -0.018)], paint(CREAM, key="reel"), spool)
        lathe([(0.001, -0.018), (0.0185, -0.018), (0.0195, 0.0), (0.0185, 0.018), (0.001, 0.018)], cloth(color), spool)
        lathe([(0.001, 0.018), (0.022, 0.018), (0.022, 0.024), (0.001, 0.024)], paint(CREAM, key="reel"), spool)
    ring((0.148, -0.040, 0.026), 0.015, 0.0042, kit.brass(), tray, turn=(62, 0, 24))
    ball((0.150, 0.030, 0.034), 0.019, kit.brass(), tray)


def nathan():
    blue, wool = "#2d5b78", "#cfc8bb"
    b = figure(blue, shirt=CREAM, sleeves=blue, trousers="#24485c", tone="tan", left=(0.125, -0.370, 0.710), right=(-0.125, -0.370, 0.710))
    h = head(b, hat=True, tone="tan", nose=0.125, brow=wool, mood=0.30, lift=0.03, cheeks="#dd8a68")
    hood(h, lock(wool), front=0.55, back=-0.75, hat=True)
    beard(h, wool, "full", 0.30)
    moustache(h, wool, wide=0.42, curl=-0.06, thick=0.095)
    cap = empty(h, (0, 0.05, 0.60), (6, 0, 0))
    lathe([(0.98, -0.03), (1.05, 0.05), (1.04, 0.24), (0.90, 0.46), (0.55, 0.60), (0.001, 0.64)], felt("#8a3b34"), cap)
    lathe([(1.055, 0.02), (1.075, 0.05), (1.070, 0.15), (1.045, 0.17)], cloth("#e0b04e"), cap)
    for side in (-1, 1):
        tube([(0.050 * side, -0.080, 0.868), (0.092 * side, -0.165, 0.780), (0.094 * side, -0.212, 0.650), (0.100 * side, -0.232, 0.530)], 0.027, cloth("#e0b04e"), b, thin=[0.8, 1.05, 1.1, 1.0])
    pad = empty(b, (0, -0.425, 0.700))
    cushion((0, 0, -0.010), (0.265, 0.155, 0.046), kit.velvet("#7a2436", "#ffb3c0"), pad, round_=0.42, soft=1, puff=0.12)
    for side in (-1, 1):
        for y in (-0.070, 0.070):
            ball((0.132 * side, y, -0.012), 0.014, kit.brass(), pad)
    for n, stone in enumerate(("#d9483b", "#8ff0d2", "#5aa0e6")):
        x = -0.080 + 0.080 * n
        ring((x, -0.010, 0.046), 0.0275, 0.0078, kit.brass(), pad, turn=(82, 0, 0))
        ball((x, -0.012, 0.084), (0.0150, 0.0130, 0.0140), paint(stone, rough=0.08, coat=1.0, glow=0.25, key="opal"), pad)


def turandot():
    jade, ice, black = "#1f8a74", "#e9f3ef", "#1b1413"
    b = figure(ice, sleeves=ice, trousers=jade, tone="light", skirt=jade, left=(0.110, -0.360, 0.745), right=(-0.110, -0.360, 0.745))
    lap(b, jade)
    h = head(b, tone="light", nose=0.09, brow=black, mood=-0.30, lift=0.05, cheeks="#ec9aa4", mouth=(-0.44, 0.24))
    hood(h, lock(black), front=0.46, back=-1.0)
    blob([(0.96 * s, 0.02 + 0.12 * m, 0.16 - 0.19 * n, 0.20) for s in (-1, 1) for n in range(7) for m in range(2)], lock(black), h)
    ball((0, 0.10, 0.98), (0.62, 0.50, 0.36), lock(black), h)
    top = empty(h, (0, -0.18, 0.72), (-4, 0, 0))
    lathe([(0.80, 0.0), (0.84, 0.02), (0.84, 0.13), (0.80, 0.15)], kit.brass(), top, size=(1.02, 0.92, 1))
    for n in range(9):
        a = math.radians(-76 + 19 * n)
        long = 0.62 + 0.36 * math.cos(a)
        plate(LEAF, 0.035, kit.brass() if n % 2 == 0 else paint(jade, rough=0.2, coat=0.7, key="jade"), top, at=(math.sin(a) * 0.74, -0.42 * math.cos(a), 0.10), turn=(-6, math.degrees(a) * 0.80, 0), size=long, edge=0.025)
        x, z = math.sin(math.radians(math.degrees(a) * 0.80)) * long * 1.04, math.cos(math.radians(math.degrees(a) * 0.80)) * long * 1.04
        ball((math.sin(a) * 0.74 + x, -0.42 * math.cos(a) - 0.02, 0.10 + z), 0.062, paint("#fbf6ec", rough=0.12, coat=0.9, key="pearl"), top)
    ball((0, -0.80, 0.08), (0.13, 0.07, 0.13), paint("#e0473f", rough=0.12, coat=0.9, key="ruby"), top)
    for side in (-1, 1):
        for n in range(6):
            ball((1.10 * side, -0.42, 0.24 - 0.16 * n), 0.058, paint("#fbf6ec", rough=0.12, coat=0.9, key="pearl"), h)
        ball((1.10 * side, -0.42, -0.76), (0.075, 0.075, 0.13), paint(jade, rough=0.2, coat=0.7, key="jade"), h)
    lathe([(0.062, 0.050), (0.078, 0.046), (0.120, 0.010), (0.170, -0.030), (0.176, -0.044), (0.062, 0.010)], kit.brass(), b, at=(0, -0.024, 0.858), wave=(8, 0.045))
    for side in (-1, 1):
        tube([(0.040 * side, -0.130, 0.830), (0.020 * side, -0.188, 0.740), (0.022 * side, -0.215, 0.620)], 0.0150, cloth(jade), b)
    for n, (x, lean, seal) in enumerate(((-0.092, -20, "#e0473f"), (0.092, 20, "#3f7fd0"), (0.0, 0, "#e5ae2b"))):
        scroll(b, (x, -0.410 - 0.012 * (n == 2), 0.800 - 0.012 * (n != 2)), (6, lean, 0), 0.048, seal=seal)


def prometheus():
    wool, dark = "#efe5cf", "#4a2a1a"
    b = figure(wool, sleeves=skin("tan"), trousers=skin("tan"), tone="tan", shoes="#8a5a35", skirt=wool, left=(0.245, -0.325, 0.840))
    lap(b, wool)
    lathe([(0.075, 0.030), (0.130, 0.018), (0.172, -0.026), (0.182, -0.060), (0.075, 0.0)], cloth(wool), b, at=(0, -0.020, 0.850), wave=(11, 0.03))
    tube([(-0.150, -0.020, 0.840), (-0.070, -0.170, 0.780), (0.050, -0.215, 0.670), (0.165, -0.160, 0.550)], 0.044, cloth(TERRA), b, thin=[1.0, 1.1, 1.15, 1.0])
    ball((-0.128, -0.098, 0.836), 0.021, kit.brass(), b)
    h = head(b, tone="tan", nose=0.145, brow=dark, mood=-0.12, lift=0.03, cheeks="#dd8a68")
    curls(h, dark, size=0.25)
    short(h, dark)
    moustache(h, dark, wide=0.38, curl=0.0, thick=0.080)
    band = ring((0, 0.0, 0.60), 0.98, 0.050, kit.brass(), h, turn=(-14, 0, 0))
    torch = empty(b, (0.252, -0.375, 0.840), (4, 6, 0))
    rod((0, 0, -0.185), (0, 0, 0.115), 0.0145, paint("#7b5838", rough=0.6, bump=0.4, scale=30, key="staff"), torch, thin=0.021)
    lathe([(0.018, 0.100), (0.044, 0.118), (0.056, 0.150), (0.050, 0.152), (0.036, 0.126), (0.001, 0.122)], kit.brass(), torch)
    for x, y, size, lean, color, power in ((0, 0.010, 1.0, 0, "#f2541b", 0.75), (-0.017, -0.008, 0.70, -13, "#f57f1d", 0.85), (0.018, -0.010, 0.76, 14, "#f0681a", 0.80), (0, -0.030, 0.52, 2, "#ffc53d", 1.10)):
        lathe([(0.001, 0.0), (0.030, 0.016), (0.041, 0.046), (0.030, 0.092), (0.012, 0.132), (0.001, 0.162)], paint(color, rough=0.5, glow=power, key="flame"), torch, at=(x, y, 0.136), turn=(0, lean, 0), size=size)
    iron = paint("#7d868a", rough=0.35, metal=1.0, key="iron")
    ring((-0.308, -0.190, 0.738), 0.050, 0.014, iron, b, turn=(58, 0, -20))
    for n in range(5):
        ring((-0.335 - 0.010 * n, -0.250 - 0.006 * n, 0.700 - 0.040 * n), 0.0245, 0.0070, iron, b, turn=(90 if n % 2 else 12, 0, 74 if n % 2 else 0), size=(1.0, 1.0, 1.0))


def hecuba():
    night, wool = "#3b3d72", "#dcd7cd"
    b = figure(night, sleeves=night, trousers=night, tone="tan", skirt=night, left=(0.128, -0.385, 0.712), right=(-0.128, -0.385, 0.712))
    lap(b, night)
    h = head(b, tone="tan", nose=0.125, long=0.06, brow=wool, mood=0.42, lift=0.05, cheeks="#d58f74")
    hood(h, lock(wool), front=0.50, back=-0.95)
    blob([(0.93 * s, -0.24 + 0.12 * m, 0.10 - 0.19 * n, 0.18) for s in (-1, 1) for n in range(6) for m in range(2)], lock(wool), h)
    red = cloth("#8c2f45")
    hood(h, red, front=0.72, back=-1.0, size=(1.17, 1.14, 1.18), thick=0.05)
    lathe([(0.150, 0.215), (0.190, 0.130), (0.232, 0.0), (0.262, -0.150), (0.272, -0.260), (0.258, -0.262), (0.140, 0.180)], red, b, at=(0, 0.060, 0.780), wave=(9, 0.045), size=(1.0, 0.48, 1.0))
    crown(h, kit.brass(), points=7, wide=0.78, high=0.26, z=0.86, turn=(4, 0, 0))
    lathe([(0.062, 0.030), (0.105, 0.020), (0.140, -0.010), (0.062, 0.002)], kit.brass(), b, at=(0, -0.024, 0.858), wave=(14, 0.03))
    wood, dark = paint("#b07c46", rough=0.6, bump=0.6, scale=26, key="plank"), paint("#7a5030", rough=0.65, bump=0.5, scale=26, key="beam")
    horse = empty(b, (0.016, -0.456, 0.796), (0, 0, 14), 0.117)
    cushion((0, 0, 0), (1.55, 0.72, 0.78), wood, horse, round_=0.28, soft=1)
    for x in (-0.38, 0.02, 0.42):
        cushion((x, 0, 0), (0.07, 0.75, 0.81), dark, horse, round_=0.3, soft=1)
    rod((-0.62, 0, 0.22), (-0.98, 0, 0.98), 0.27, wood, horse, thin=0.21)
    cushion((-1.18, 0, 1.06), (0.70, 0.36, 0.36), wood, horse, turn=(0, -16, 0), round_=0.38, soft=1)
    for side in (-1, 1):
        lathe([(0.001, 0.22), (0.07, 0.0), (0.001, 0.0)], wood, horse, at=(-0.94, 0.11 * side, 1.22))
        ball((-1.24, -0.185 * -side, 1.13), 0.045, paint(INK, rough=0.1, coat=1.0, key="bead"), horse)
        for x in (-0.55, 0.55):
            rod((x, 0.24 * side, -0.34), (x, 0.24 * side, -0.86), 0.095, wood, horse, thin=0.08)
    blob([(-0.60 - 0.075 * n, 0, 0.44 + 0.155 * n, 0.13) for n in range(6)], dark, horse, detail=0.05)
    tube([(0.76, 0, 0.22), (1.00, 0, 0.12), (1.04, 0, -0.30), (0.96, 0, -0.55)], 0.085, dark, horse, thin=[0.8, 1.1, 1.0, 0.4])
    cushion((0, 0, -0.95), (1.62, 0.78, 0.10), dark, horse, round_=0.3, soft=1)
    for x in (-0.60, 0.60):
        for side in (-1, 1):
            lathe([(0.001, -0.06), (0.19, -0.05), (0.19, 0.05), (0.001, 0.06)], dark, horse, at=(x, 0.44 * side, -1.05), turn=(90, 0, 0))
    hatch = empty(horse, (0.22, -0.385, 0.02), (0, 0, 0))
    cushion((0, 0, 0), (0.30, 0.03, 0.36), paint("#241a14", rough=0.9, key="dark"), hatch, round_=0.1, soft=1)
    cushion((0.20, -0.10, 0), (0.30, 0.035, 0.36), wood, hatch, turn=(0, 0, -62), round_=0.2, soft=1)
    for x in (-0.06, 0.05):
        ball((x, -0.030, 0.03), (0.026, 0.012, 0.032), paint("#fff3c4", glow=2.0, key="peek"), hatch)


def porter():
    shirt, coat = "#efe9d8", "#7b5a3c"
    b = figure(shirt, sleeves=coat, trousers=shirt, tone="fair", shoes="#a3503c", belly=1.18, left=(0.240, -0.325, 0.830), right=(-0.190, -0.350, 0.745))
    for side in (-1, 1):
        tube([(0.066 * side, -0.070, 0.860), (0.122 * side, -0.170, 0.770), (0.142 * side, -0.232, 0.640), (0.140 * side, -0.250, 0.520)], 0.043, cloth(coat), b, thin=[0.8, 1.1, 1.15, 1.0])
    for z in (0.780, 0.710, 0.640):
        ball((0, -0.186 - (0.780 - z) * 0.40, z), 0.0110, paint("#b9a98a", rough=0.4, key="button"), b)
    h = head(b, hat=True, tone="fair", nose=0.19, brow="#8a6a4a", mood=0.62, lift=-0.01, cheeks="#e5795f", eye=0.90)
    hood(h, lock("#8a6a4a"), front=0.56, back=-0.75, hat=True)
    moustache(h, "#8a6a4a", wide=0.42, curl=-0.16, thick=0.100)
    night = "#4a7fb0"
    cap = empty(h, (0, 0.05, 0.58), (5, 0, 0))
    lathe([(0.97, -0.02), (1.08, 0.02), (1.10, 0.16), (1.02, 0.22), (0.98, 0.16)], felt(CREAM), cap)
    lathe([(1.0, 0.12), (0.98, 0.36), (0.82, 0.66), (0.62, 0.88), (0.001, 0.96)], cloth(night), cap)
    tube([(0.05, 0.0, 0.66), (0.50, -0.02, 1.06), (1.05, -0.08, 0.96), (1.36, -0.14, 0.40), (1.40, -0.18, -0.10)], 0.46, cloth(night), cap, thin=[1.15, 1.05, 0.78, 0.50, 0.24])
    ball((1.41, -0.20, -0.30), 0.21, felt(CREAM), cap)
    lantern(b, (0.246, -0.375, 0.735), 0.082)
    iron = kit.brass()
    ring((-0.196, -0.395, 0.715), 0.050, 0.0065, iron, b, turn=(78, 0, 0))
    for n, lean in enumerate((-34, -10, 14, 38)):
        a = math.radians(lean)
        key(b, (-0.196 + math.sin(a) * 0.118, -0.408 - 0.006 * (n % 2), 0.715 - math.cos(a) * 0.118), (0, -lean, 0), 0.062, (iron, steel(0.32))[n % 2])


def domin():
    b = figure("#3b4250", shirt=WHITE, trousers="#2c323d", tone="light", left=(0.205, -0.345, 0.755))
    dark = "#9a6132"
    h = head(b, tone="light", nose=0.12, brow=dark, mood=0.05, lift=0.08, cheeks="#e59a80")
    hood(h, paint(dark, rough=0.22, coat=0.7, bump=0.2, scale=45, key="sleek"), front=0.55, back=-0.72, size=(1.03, 1.02, 1.07))
    tube([(-0.36, -0.86, 0.46), (-0.34, -0.60, 0.80), (-0.30, -0.10, 1.05), (-0.28, 0.35, 1.0)], 0.022, skin("light"), h)
    ring((0.37, -1.05, 0.11), 0.285, 0.036, kit.brass(), h, turn=(90, 0, 12))
    tube([(0.64, -0.98, 0.06), (0.86, -0.92, -0.42), (0.62, -0.95, -0.95), (0.30, -1.02, -1.30)], 0.016, kit.brass(), h)
    for side in (-1, 1):
        cushion((0.036 * side, -0.132, 0.848), (0.052, 0.018, 0.040), cloth(WHITE), b, turn=(10, 22 * side, 0), round_=0.35, soft=1)
        tube([(0.052 * side, -0.115, 0.850), (0.082 * side, -0.170, 0.760), (0.036 * side, -0.212, 0.640)], 0.0185, cloth("#2f3541"), b, thin=[0.8, 1.3, 0.7])
    tube([(0, -0.150, 0.836), (0, -0.178, 0.770), (0, -0.198, 0.690)], 0.018, cloth("#b9384a"), b, thin=[0.8, 1.0, 1.35])
    gear = empty(b, (-0.102, -0.184, 0.762), (-10, 0, -10), 0.021)
    lathe([(0.40, -0.18), (1.0, -0.18), (1.0, 0.18), (0.40, 0.18)], kit.brass(), gear, turn=(90, 0, 0))
    for n in range(8):
        a = math.radians(45 * n)
        cushion((math.sin(a) * 1.10, 0, math.cos(a) * 1.10), (0.34, 0.36, 0.42), kit.brass(), gear, turn=(0, 45 * n, 0), round_=0.2, soft=1)
    shell, black, green = paint("#eef4f0", rough=0.28, coat=0.6, key="shell"), paint("#10241c", rough=0.15, coat=0.8, key="screen"), paint("#19c37d", rough=0.35, coat=0.4, glow=0.9, key="green")
    limb = paint("#aebfb6", rough=0.35, coat=0.4, key="limb")
    toy = empty(b, (0.208, -0.375, 0.900), (0, 0, -10), 0.1)
    cushion((0, 0, 0), (0.68, 0.46, 0.64), shell, toy, round_=0.38, soft=1)
    cushion((0, 0, 0.70), (0.86, 0.60, 0.62), shell, toy, round_=0.42, soft=1)
    cushion((0, -0.285, 0.70), (0.66, 0.08, 0.40), black, toy, round_=0.36, soft=1)
    for side in (-1, 1):
        ball((0.155 * side, -0.335, 0.72), (0.072, 0.03, 0.092), green, toy)
        rod((0.42 * side, 0, 0.16), (0.56 * side, -0.10, -0.24), 0.085, limb, toy)
        rod((0.18 * side, 0, -0.34), (0.18 * side, -0.02, -0.74), 0.105, limb, toy)
        ball((0.18 * side, -0.08, -0.82), (0.15, 0.21, 0.10), paint("#0b7a4b", rough=0.35, coat=0.4, key="shoe"), toy)
    rod((0, 0, 1.0), (0, 0, 1.20), 0.035, limb, toy)
    ball((0, 0, 1.26), 0.085, green, toy)
    ball((0, -0.245, 0.02), (0.09, 0.03, 0.09), green, toy)


def socrates():
    wool, white = "#ebe4d4", "#e9e6de"
    b = figure(wool, sleeves=skin("light"), trousers=wool, tone="light", shoes=SKINS["light"], skirt=wool, belly=1.10, right=(-0.225, -0.325, 0.870))
    lap(b, wool)
    rod((-0.225, -0.332, 0.895), (-0.232, -0.342, 0.952), 0.0155, skin("light"), b, thin=0.0135)
    tube([(0.150, -0.010, 0.846), (0.080, -0.165, 0.775), (-0.050, -0.225, 0.660), (-0.170, -0.165, 0.545)], 0.052, cloth("#7fa7a0"), b, thin=[1.0, 1.1, 1.15, 0.95])
    lathe([(0.070, 0.028), (0.125, 0.014), (0.168, -0.030), (0.070, -0.004)], cloth(wool), b, at=(0, -0.020, 0.850), wave=(9, 0.03))
    h = head(b, tone="light", nose=0.195, brow=white, mood=0.30, lift=0.12, cheeks="#e59a80", mouth=(-0.45, 0.32))
    blob([(math.sin(a) * 1.0, 0.12 + 0.55 * max(0, -math.cos(a)), 0.02 + 0.10 * math.sin(n * 1.9), 0.25) for n, a in enumerate(math.radians(d) for d in list(range(66, 116, 12)) + list(range(-114, -65, 12)))]
         + [(0.98 * s, -0.05, -0.18 - 0.14 * n, 0.22) for s in (-1, 1) for n in range(3)], lock(white), h, detail=0.08)
    beard(h, white, "full", 0.28)
    moustache(h, white, wide=0.44, curl=-0.06, thick=0.105)
    puff = paint("#d5e8f6", rough=1.0, sheen=0.5, key="puff")
    for x, y, z, size in ((-0.300, -0.560, 0.062, 1.0), (0.300, -0.560, 0.060, 1.05), (0.0, -0.640, 0.045, 0.86), (0.318, -0.080, 1.215, 0.62), (-0.335, -0.020, 1.100, 0.50)):
        blob([(0, 0, 0.02, 0.085), (0.075, 0.01, 0.0, 0.066), (-0.078, 0.0, -0.004, 0.068), (0.036, -0.02, 0.050, 0.058), (-0.036, -0.01, 0.046, 0.060), (0.128, 0.0, -0.020, 0.044), (-0.130, 0.0, -0.022, 0.044)], puff, empty(b, (x, y, z), (0, 0, 0), size), detail=0.012)


def snout():
    """The wall of the play within the play: bricks before the chest and on the head, plaster on the sleeves, and two fingers for the hole."""
    clay, lime, dust = ("#b4583b", "#c16a48", "#a34c33"), "#e8e0cf", "#8f8678"
    brick = lambda n: paint(clay[n % 3], rough=0.85, bump=0.9, scale=60, key=f"brick{n % 3}")
    plaster = paint(lime, rough=0.95, bump=0.8, scale=45, key="plaster")
    b = figure("#7f7a6c", sleeves="#8d8776", trousers="#43525b", tone="light", shoes="#4a3a2c", right=(-0.236, -0.335, 0.880), left=(0.236, -0.345, 0.790))
    for side in (-1, 1):  # Two fingers, so that the lovers can whisper through.
        rod((-0.236 + 0.012 * side, -0.350, 0.905), (-0.236 + 0.036 * side, -0.362, 0.975), 0.0150, skin("light"), b, thin=0.0130)
    board = empty(b, (0, -0.222, 0.748), (-6, 0, 0))
    cushion((0, 0.012, 0), (0.352, 0.034, 0.246), plaster, board, round_=0.12, soft=1)
    for row in range(4):
        z, shift = -0.090 + 0.060 * row, 0.058 * (row % 2)
        for n in range(-1, 3):
            left, right = max(-0.170, -0.174 + 0.116 * n + shift + 0.003), min(0.170, -0.174 + 0.116 * (n + 1) + shift - 0.003)
            if right - left < 0.02 or row in (1, 2) and left < 0.02 and right > -0.02:
                continue
            cushion(((left + right) / 2, -0.008, z), (right - left, 0.030, 0.053), brick(row * 5 + n), board, round_=0.16, soft=1)
    for x, z, wide, high in ((-0.012, 0.004, 0.044, 0.046), (0.020, -0.006, 0.040, 0.038), (0.012, 0.022, 0.032, 0.030)):
        ball((x, -0.004, z), (wide, 0.012, high), paint("#17110d", rough=1.0, key="hole"), board)
    for side in (-1, 1):
        tube([(0.120 * side, -0.198, 0.862), (0.128 * side, -0.120, 0.888), (0.110 * side, 0.0, 0.880)], 0.013, cloth("#5f4a33"), b)
    for x, y, z, r in ((-0.255, -0.180, 0.775, 0.022), (-0.262, -0.245, 0.800, 0.015), (0.262, -0.170, 0.765, 0.020), (0.245, -0.255, 0.768, 0.014)):
        ball((x, y - 0.022, z + 0.018), (r, r * 0.6, r * 0.8), plaster, b)
    copper = paint("#c77a43", rough=0.22, metal=1.0, key="copper")
    pot = empty(b, (0.240, -0.372, 0.672), (0, 0, -14), 0.074)
    lathe([(0.001, -0.62), (0.70, -0.62), (0.86, -0.30), (0.80, 0.18), (0.46, 0.44), (0.001, 0.46)], copper, pot)
    lathe([(0.44, 0.44), (0.40, 0.54), (0.10, 0.62), (0.001, 0.62)], copper, pot)
    ball((0, 0, 0.70), 0.10, paint(INK, rough=0.3, key="knob"), pot)
    tube([(-0.72, -0.10, -0.12), (-1.12, -0.16, 0.10), (-1.30, -0.18, 0.46)], 0.15, copper, pot, thin=[1.2, 0.9, 0.62])
    ring((0, 0, 0.62), 0.74, 0.065, copper, pot, turn=(90, 0, 0), size=(1.0, 1.0, 1.0))
    h = head(b, hat=True, tone="light", nose=0.17, brow="#6f675b", mood=0.10, lift=0.06, cheeks="#e59a80", mouth=(-0.45, 0.32))
    hood(h, lock(dust), front=0.52, back=-0.72, hat=True)
    short(h, dust)
    moustache(h, dust, wide=0.46, curl=-0.02, thick=0.100)
    ball((-0.04, -1.13, 0.05), (0.055, 0.03, 0.045), plaster, h)
    wall = empty(h, (0, 0.05, 0.60), (4, -7, 0))
    lathe([(0.001, 0.0), (0.98, 0.0), (0.98, 0.62), (0.001, 0.62)], plaster, wall)
    for row in range(3):
        for n in range(10):
            if row == 2 and n % 2:
                continue
            a = math.radians(36 * n + 18 * (row % 2))
            cushion((math.sin(a) * 1.0, -math.cos(a) * 1.0, 0.16 + 0.30 * row), (0.585, 0.20, 0.265), brick(row + n), wall, turn=(0, 0, math.degrees(a)), round_=0.16, soft=1)


def dogberry():
    b = figure("#8a5a2e", trousers="#4c3a2c", tone="fair", belly=1.26, left=(0.265, -0.330, 0.820), right=(-0.318, -0.290, 0.770))
    hair = "#6b4a30"
    h = head(b, hat=True, tone="fair", nose=0.18, brow=hair, mood=0.12, lift=0.14, cheeks="#e5795f", shape=(1.06, 0.97, 1.0))
    hood(h, lock(hair), front=0.55, back=-0.75, hat=True)
    moustache(h, hair, wide=0.60, curl=0.02, thick=0.140)
    beard(h, hair, "sides")
    iron = steel(0.30)
    hat = empty(h, (0, 0.02, 0.53), (6, 0, 0))
    lathe([(1.0, 0.0), (1.36, -0.05), (1.56, 0.02), (1.52, 0.08), (1.04, 0.12)], iron, hat, size=(1.0, 1.12, 1.0))
    lathe([(1.06, 0.06), (1.04, 0.28), (0.90, 0.58), (0.60, 0.82), (0.001, 0.92)], iron, hat)
    ring((0, 0.02, 0.10), 0.86, 0.085, iron, hat, turn=(0, 90, 0), size=(1.0, 1.02, 1.0))
    ring((0, 0, 0.11), 1.07, 0.045, kit.brass(), hat)
    ruff(b, wide=0.175, waves=18)
    for n in range(17):
        a = math.radians(-76 + n * 9.5)
        ball((math.sin(a) * 0.150, -0.176 - 0.052 * math.cos(a), 0.775 - 0.120 * math.cos(a)), 0.0135, kit.brass(), b)
    lathe([(0.001, -0.009), (0.036, -0.007), (0.036, 0.007), (0.001, 0.009)], kit.brass(), b, at=(0, -0.246, 0.618), turn=(80, 0, 0))
    lathe([(0.256, -0.022), (0.264, 0.0), (0.256, 0.024)], paint("#3c2a1e", rough=0.5, key="belt"), b, at=(0, -0.030, 0.585), turn=(-5, 0, 0))
    lantern(b, (0.272, -0.385, 0.725), 0.082)
    rod((-0.330, -0.325, 0.120), (-0.322, -0.322, 1.215), 0.0125, paint("#7b5838", rough=0.6, bump=0.4, scale=30, key="staff"), b)
    blade = empty(b, (-0.322, -0.322, 1.215), (0, 0, 0), 0.1)
    lathe([(0.001, 0.95), (0.05, 0.30), (0.10, 0.02), (0.001, -0.02)], iron, blade)
    plate([(0.02, -0.10, 0), (0.62, 0.22, 0), (0.62, -0.62, 0), (0.02, -0.38, 0)], 0.05, iron, blade, edge=0.03)
    plate([(-0.02, -0.12, 0), (-0.40, -0.22, 0), (-0.02, -0.34, 0)], 0.05, iron, blade, edge=0.03)


def desdemona():
    gown, green, hair = "#f0e2c2", "#3f8f6e", "#c98f3f"
    b = figure(gown, sleeves=green, trousers=gown, tone="fair", skirt=gown, left=(0.195, -0.350, 0.860))
    lap(b, gown)
    h = head(b, tone="fair", nose=0.095, brow="#a8743a", mood=0.40, lift=0.04, cheeks="#ef9d8e")
    hood(h, lock(hair), front=0.48, back=-1.0)
    blob([((0.95 + 0.05 * math.sin(n * 1.4)) * s, -0.10 + 0.12 * m, 0.16 - 0.19 * n, 0.20) for s in (-1, 1) for n in range(8) for m in range(2)], lock(hair), h)
    pearl = paint("#fbf6ec", rough=0.12, coat=0.9, key="pearl")
    for row, (z, count) in enumerate(((0.74, 11), (0.93, 8), (1.07, 5))):
        wide = math.sqrt(max(0.02, 1.22 - z * z)) if z < 1.1 else 0.2
        for n in range(count):
            a = math.radians(-84 + 168 * (n + 0.5 * (row % 2)) / (count - 1 + 0.999 * (row % 2)))
            ball((math.sin(a) * wide * 1.02, 0.02 - math.cos(a) * wide, z), 0.052, pearl, h)
    ball((0, -0.99, 0.62), (0.065, 0.05, 0.085), paint("#c9304a", rough=0.12, coat=0.8, key="ruby"), h)
    for side in (-1, 1):
        ball((1.02 * side, -0.32, -0.40), 0.070, pearl, h)
    lathe([(0.066, 0.034), (0.108, 0.026), (0.150, -0.012), (0.160, -0.030), (0.066, 0.004)], cloth(WHITE), b, at=(0, -0.022, 0.856), wave=(16, 0.04))
    for n in range(11):
        a = math.radians(-60 + n * 12)
        ball((math.sin(a) * 0.092, -0.092 - 0.050 * math.cos(a), 0.860 - 0.022 * math.cos(a)), 0.0115, pearl, b)
    linen = paint("#ffffff", rough=0.9, sheen=0.3, bump=0.3, scale=220, key="linen")
    square = empty(b, (0.200, -0.402, 0.862), (4, 0, -6))
    plate([(0.0, 0.028), (0.050, -0.010), (0.098, -0.110), (0.062, -0.205), (0.012, -0.262), (-0.040, -0.200), (-0.088, -0.118), (-0.044, -0.008)], 0.004, linen, square, edge=0.004)
    tube([(0.004, -0.007, 0.010), (0.010, -0.010, -0.080), (-0.002, -0.008, -0.170), (0.010, -0.007, -0.240)], 0.0062, linen, square, thin=[1.0, 1.2, 1.0, 0.5])
    for x, z, lean in ((-0.034, -0.092, 12), (0.050, -0.090, -14), (0.004, -0.150, 0), (0.044, -0.176, 10), (-0.036, -0.172, -8), (0.012, -0.222, 4)):
        berry = empty(square, (x, -0.009, z), (0, lean, 0), 0.0125)
        lathe([(0.001, -1.25), (0.42, -0.80), (0.86, -0.05), (0.72, 0.42), (0.001, 0.55)], paint("#d3252f", rough=0.35, coat=0.4, key="berry"), berry, size=(1, 0.6, 1))
        for side in (-1, 0, 1):
            plate(LEAF, 0.10, leafy("#3f9a4d"), berry, at=(0, -0.25, 0.42), turn=(0, 62 * side, 0), size=0.72, edge=0.05)


# ---- three who learn: a developer, a colleague from any other room, and an AI agent

def developer():
    b = figure("#3f6f8a", trousers="#2c3b4a", tone="brown", shoes="#e8ebe6", left=(0.155, -0.40, 0.690), right=(-0.155, -0.40, 0.690))
    h = head(b, tone="brown", brow="#1f1512", mood=0.1)
    hood(h, lock("#1f1512"), front=0.52, back=-0.62)
    around = [(0.10 + math.sin(a) * 0.62, 0.05 - math.cos(a) * 0.45, 0.86, 0.34) for a in (math.radians(d) for d in range(0, 360, 60))]
    blob(around + [(0.02, 0.02, 1.0, 0.42)], lock("#1f1512"), h, detail=0.07)
    ring((0, 0.04, 0.05), 1.10, 0.075, cloth("#e97f66"), h, turn=(90, 0, 0))
    for side in (-1, 1):
        cushion((1.06 * side, 0.0, -0.05), (0.20, 0.42, 0.50), cloth("#e97f66"), h, round_=0.5)
    lathe([(0.075, 0.075), (0.125, 0.05), (0.15, 0.0), (0.13, -0.03), (0.07, 0.0)], cloth("#35607a"), b, at=(0, 0.0, 0.86), turn=(-6, 0, 0))
    cushion((0, -0.375, 0.650), (0.300, 0.215, 0.014), paint("#c9d4cf", rough=0.3, metal=0.5, key="metal"), b, turn=(4, 0, 0), round_=0.02, soft=1)
    cushion((0, -0.492, 0.745), (0.300, 0.012, 0.190), paint("#c9d4cf", rough=0.3, metal=0.5, key="metal"), b, turn=(-14, 0, 0), round_=0.02, soft=1)
    ball((0, -0.507, 0.745), (0.020, 0.006, 0.020), paint("#19c37d", rough=0.3, glow=0.6, key="lamp"), b)


def colleague():
    b = figure("#e5ae2b", shirt=WHITE, trousers="#5b4a78", tone="fair", shoes="#5b4a78", left=(0.200, -0.335, 0.800))
    h = head(b, tone="fair", brow="#7a3f22", mood=0.25, cheeks="#efa28e")
    hood(h, lock("#8c4a28"), front=0.50, back=-0.90)
    ball((0, 0.22, 1.12), (0.46, 0.44, 0.40), lock("#8c4a28"), h)
    for side in (-1, 1):
        ring((0.37 * side, -1.06, 0.11), 0.30, 0.040, paint("#0b7a4b", rough=0.3, coat=0.5, key="frame"), h, turn=(90, 0, 12 * side))
    rod((-0.09, -1.11, 0.13), (0.09, -1.11, 0.13), 0.034, paint("#0b7a4b", rough=0.3, coat=0.5, key="frame"), h)
    mug = empty(b, (0.200, -0.395, 0.835), size=0.055)
    lathe([(0.001, -0.8), (0.72, -0.8), (0.78, -0.7), (0.80, 0.8), (0.70, 0.8), (0.68, -0.6), (0.001, -0.6)], paint(WHITE, rough=0.2, coat=0.6, key="china"), mug)
    ring((0.86, 0, 0.0), 0.44, 0.13, paint(WHITE, rough=0.2, coat=0.6, key="china"), mug, turn=(90, 0, 0))
    ball((0, 0, 0.55), (0.66, 0.66, 0.05), paint("#4a2c1b", rough=0.2, key="coffee"), mug)


def agent():
    shell, dark, green = paint("#f4f8f5", rough=0.28, coat=0.6, key="shell"), paint("#10241c", rough=0.15, coat=0.8, key="screen"), paint("#19c37d", rough=0.35, coat=0.4, glow=0.25, key="green")
    b = figure(shell, trousers=paint("#c4d3ca", rough=0.35, coat=0.4, key="limb"), sleeves=paint("#c4d3ca", rough=0.35, coat=0.4, key="limb"), shoes="#0b7a4b", tone="#f4f8f5", gloves="#0b7a4b", belly=0.96)
    h = head(b, tone="#10241c", nose=0, brow=None, ears=False, skull=False, eye=1.12, wide=0.40, mouth=(-0.38, 0.24))
    cushion((0, 0.06, 0.02), (2.20, 1.72, 1.86), shell, h, round_=0.52)
    cushion((0, -0.74, 0.0), (1.74, 0.24, 1.28), dark, h, round_=0.36)
    for side in (-1, 1):
        cushion((1.16 * side, 0.04, 0.0), (0.20, 0.52, 0.62), green, h, round_=0.4)
    rod((0, 0.05, 0.92), (0, 0.05, 1.34), 0.055, paint("#c4d3ca", rough=0.35, coat=0.4, key="limb"), h)
    ball((0, 0.05, 1.45), (0.17, 0.17, 0.17), green, h)
    cushion((0, -0.172, 0.665), (0.150, 0.030, 0.110), dark, b, turn=(-8, 0, 0), round_=0.3)
    for n in range(3):
        ball((-0.040 + 0.040 * n, -0.190, 0.668), (0.011, 0.008, 0.011), green, b)


# ---- five parts for the visitor, from the page about people and AI

def mug(parent, at, color, drink="#4a2c1b", turn=0):
    cup = empty(parent, at, (0, 0, turn), 0.055)
    lathe([(0.001, -0.8), (0.72, -0.8), (0.78, -0.7), (0.80, 0.8), (0.70, 0.8), (0.68, -0.6), (0.001, -0.6)], paint(color, rough=0.2, coat=0.6, key="china"), cup)
    ring((0.86, 0, 0.0), 0.44, 0.13, paint(color, rough=0.2, coat=0.6, key="china"), cup, turn=(90, 0, 0))
    ball((0, 0, 0.55), (0.66, 0.66, 0.05), paint(drink, rough=0.2, key="coffee"), cup)


def confidant():
    b = figure("#c96f4a", shirt=CREAM, trousers="#5d6f86", tone="brown", shoes="#e8ebe6", left=(0.190, -0.345, 0.775), right=(-0.190, -0.345, 0.775))
    h = head(b, tone="brown", nose=0.125, brow="#2a1b15", mood=0.35, cheeks="#a9674a")
    curls(h, "#2a1b15", size=0.27, rise=0.70, drop=0.16)
    for n, (z, wide) in enumerate(((0.845, 0.118), (0.876, 0.108))):
        ring((0, -0.022, z), wide, 0.030, felt("#2f8f5e"), b, turn=(-8 + 5 * n, 0, 0))
    tube([(0.045, -0.125, 0.85), (0.060, -0.180, 0.77), (0.055, -0.205, 0.67), (0.060, -0.205, 0.60)], 0.034, felt("#2f8f5e"), b, thin=[0.9, 1.0, 1.1, 1.0])
    mug(b, (0.190, -0.405, 0.810), WHITE, turn=20)
    mug(b, (-0.190, -0.405, 0.810), "#19a56b", turn=160)


def host():
    red = "#8f2d3f"
    b = figure(red, shirt=WHITE, trousers=INK, tone="light", gloves=WHITE, left=(0.130, -0.350, 0.770))
    h = head(b, hat=True, tone="light", nose=0.13, brow="#4a2c1b", mood=0.3)
    hood(h, lock("#4a2c1b"), front=0.52, back=-0.45, hat=True)
    cap = empty(h, (0, 0.02, 0.60), (6, -10, 0))
    lathe([(0.001, 0.0), (0.80, 0.0), (0.84, 0.05), (0.80, 0.50), (0.74, 0.56), (0.001, 0.57)], felt(red), cap)
    lathe([(0.845, 0.04), (0.875, 0.06), (0.865, 0.15), (0.835, 0.16)], kit.brass(), cap)
    ball((0, 0, 0.60), 0.085, kit.brass(), cap)
    for side in (-1, 1):
        ball((0.036 * side, -0.150, 0.842), (0.036, 0.016, 0.024), paint("#19a56b", rough=0.5, sheen=0.3, key="bow"), b, turn=(0, -14 * side, 0))
        for n in range(3):
            ball((0.075 * side, -0.170 - 0.012 * n, 0.765 - 0.062 * n), 0.012, kit.brass(), b)
    ball((0, -0.158, 0.842), 0.015, paint("#19a56b", rough=0.5, sheen=0.3, key="bow"), b)
    page = empty(b, (0.110, -0.420, 0.800), (-22, 0, 10))
    cushion((0, 0, 0), (0.185, 0.012, 0.250), paint("#8a5a35", rough=0.6, key="board"), page, round_=0.08, soft=1)
    cushion((0, -0.010, -0.006), (0.160, 0.006, 0.215), paint(CREAM, rough=0.8, key="paper"), page, round_=0.03, soft=1)
    cushion((0, -0.014, 0.116), (0.070, 0.016, 0.028), kit.brass(), page, round_=0.4, soft=1)
    for n in range(5):
        rod((-0.045, -0.016, 0.070 - 0.036 * n), (0.060 - 0.012 * (n % 3), -0.016, 0.070 - 0.036 * n), 0.0035, paint("#7d8d86", key="ink"), page)
        ball((-0.062, -0.016, 0.070 - 0.036 * n), 0.0062, paint("#19a56b" if n != 3 else CORAL, rough=0.4, key="tick"), page)


def judge():
    black = "#262b33"
    b = figure(black, trousers=black, tone="dark", skirt=black, right=(-0.240, -0.330, 0.830))
    h = head(b, tone="dark", nose=0.135, brow="#e9e6de", mood=-0.25)
    hood(h, lock("#f1eee6"), front=0.52, back=-0.50, size=(1.06, 1.05, 1.12))
    for side in (-1, 1):
        for n in range(4):
            rod(((0.98 + 0.05 * n) * side, -0.62 + 0.03 * n, 0.12 - 0.31 * n), ((0.98 + 0.05 * n) * side, 0.42, 0.12 - 0.31 * n), 0.175, lock("#f1eee6"), h)
    for n in range(5):
        a = math.radians(-60 + 30 * n)
        rod((math.sin(a) * 0.62, -0.60 + 0.10 * abs(math.sin(a)), 0.86 + 0.16 * math.cos(a)), (math.sin(a) * 0.62, 0.50, 0.86 + 0.16 * math.cos(a)), 0.150, lock("#f1eee6"), h)
    for n, wide in enumerate((0.030, 0.040, 0.050)):
        cushion((0, -0.158 - 0.010 * n, 0.820 - 0.045 * n), (wide * 2.1, 0.022, 0.056), cloth(WHITE), b, turn=(-8, 0, 0), round_=0.35)
    gavel = empty(b, (-0.240, -0.385, 0.870), (0, 28, 12))
    wood = paint("#8a4f2b", rough=0.35, coat=0.5, key="wood")
    rod((0, 0, -0.130), (0, 0, 0.120), 0.013, wood, gavel)
    rod((-0.070, 0, 0.145), (0.070, 0, 0.145), 0.042, wood, gavel)
    for side in (-1, 1):
        rod((0.048 * side, 0, 0.145), (0.058 * side, 0, 0.145), 0.045, kit.brass(), gavel)


def inventor():
    b = figure("#f0f3ee", shirt="#2f8f5e", trousers="#5b4a78", tone="tan", shoes="#e5ae2b", left=(0.215, -0.330, 0.850))
    h = head(b, tone="tan", nose=0.13, brow="#3a2a22", mood=0.45, lift=0.10, eye=1.08)
    blob([(math.sin(a) * 1.02, 0.18, 0.62 * math.cos(a) + 0.24, 0.30) for a in (math.radians(d) for d in range(-110, 111, 20))], lock("#3a2a22"), h, detail=0.08)
    for n in range(9):
        a = math.radians(-72 + 18 * n)
        lathe([(0.001, 0.0), (0.20, 0.02), (0.15, 0.24), (0.06, 0.44), (0.001, 0.50)], lock("#3a2a22"), h, at=(math.sin(a) * 0.80, 0.10, 0.42 + 0.50 * math.cos(a)), turn=(8, math.degrees(a) * 0.9, 0))
    band = paint("#6e4a33", rough=0.7, key="strap")
    ring((0, 0.02, 0.60), 0.98, 0.060, band, h, turn=(-14, 0, 0))
    for side in (-1, 1):
        cup = empty(h, (0.34 * side, -0.88, 0.76), (72, 0, 14 * side))
        lathe([(0.30, -0.10), (0.33, -0.08), (0.33, 0.10), (0.27, 0.13), (0.27, 0.05)], kit.brass(), cup)
        ball((0, 0, 0.05), (0.27, 0.27, 0.07), paint("#7fd0e8", rough=0.08, coat=1.0, key="glass"), cup)
    bulb = empty(b, (0.215, -0.375, 0.945))
    ball((0, 0, 0.030), (0.056, 0.056, 0.060), paint("#ffe48a", rough=0.15, coat=0.8, glow=1.1, key="bulb"), bulb)
    lathe([(0.030, -0.028), (0.026, -0.040), (0.028, -0.052), (0.024, -0.064), (0.010, -0.074), (0.001, -0.075)], paint("#b9c4c0", rough=0.3, metal=1.0, key="silver"), bulb)
    cushion((-0.085, -0.150, 0.700), (0.052, 0.018, 0.055), cloth("#dfe5dc"), b, turn=(-6, 0, 0), round_=0.2)
    for n, color in enumerate(("#d9483b", "#1f3f6b", "#19a56b")):
        rod((-0.101 + 0.016 * n, -0.158, 0.690), (-0.101 + 0.016 * n, -0.150, 0.755), 0.0055, paint(color, rough=0.4, key="pen"), b)


def captain():
    b = figure(NAVY, shirt=WHITE, trousers="#eef1ee", tone="fair", shoes=INK, right=(-0.180, -0.340, 0.850), left=(0.045, -0.350, 0.800))
    h = head(b, hat=True, tone="fair", nose=0.13, brow="#b0602f", mood=0.15, lift=0.05)
    hood(h, lock("#b0602f"), front=0.52, back=-0.55, hat=True)
    cap = empty(h, (0, 0.03, 0.56), (7, 0, 0))
    lathe([(0.98, 0.0), (1.02, 0.03), (1.02, 0.24), (0.98, 0.26)], cloth("#16294a"), cap)
    lathe([(0.98, 0.22), (1.20, 0.38), (1.24, 0.46), (1.14, 0.56), (0.70, 0.62), (0.001, 0.63)], cloth(WHITE), cap)
    lathe([(1.025, 0.02), (1.045, 0.05), (1.035, 0.09), (1.02, 0.10)], kit.brass(), cap)
    plate([(-0.74, 0.0), (0.74, 0.0), (0.66, -0.26), (0.34, -0.44), (0, -0.50), (-0.34, -0.44), (-0.66, -0.26)], 0.05, paint("#16294a", rough=0.25, coat=0.6, key="peak"), cap, at=(0, -0.72, 0.02), turn=(70, 0, 0), edge=0.02)
    ball((0, -1.04, 0.24), (0.15, 0.06, 0.15), kit.brass(), cap)
    for side in (-1, 1):
        for n in range(3):
            ball((0.062 * side, -0.168 - 0.013 * n, 0.755 - 0.065 * n), 0.0125, kit.brass(), b)
        cushion((0.152 * side, -0.030, 0.842), (0.085, 0.095, 0.022), kit.brass(), b, turn=(0, 18 * side, 0), round_=0.5)
    glass = empty(b, (-0.075, -0.395, 0.850), (0, 74, 10))
    for low, high, wide, mat in ((-0.150, -0.030, 0.026, kit.brass()), (-0.035, 0.075, 0.032, paint("#8a4f2b", rough=0.35, coat=0.5, key="wood")), (0.070, 0.160, 0.039, kit.brass())):
        rod((0, 0, -high), (0, 0, -low), wide, mat, glass)


def nobody():
    """The last seat stays empty."""


ORDER = ("cyrano polonius malvolio stockmann eliza tartuffe dromio falstaff quince harpagon portia sganarelle firs sly birnam peer rosencrantz prospero "
         "juliet bottom truffaldino segismundo miranda lear lady-macbeth puck hamlet laertes titania vasantasena cordelia cassandra bassanio touchstone alcestis "
         "cleopatra viola figaro bracknell hotspur malaprop faustus nora autolycus nathan turandot prometheus hecuba porter domin socrates dogberry desdemona snout").split()
LEARNERS = ("developer", "colleague", "agent", "nobody")
PARTS = ("confidant", "host", "judge", "inventor", "captain")


def seat(name):
    return globals()[name.replace("-", "_")]()


def seen(cam):
    """Where the eyes and the mouth stand in the picture, as shares of its width and height."""
    scene, out = bpy.context.scene, []
    bpy.context.view_layer.update()
    ratio = scene.render.resolution_y / scene.render.resolution_x

    def spot(point):
        p = world_to_camera_view(scene, cam, point)
        return [round(p.x, 4), round((1 - p.y) * ratio, 4)]
    for face in faces:
        world = face["group"].matrix_world
        eyes = []
        for eye in face["eyes"]:
            mid, side, top = spot(world @ eye), spot(world @ (eye + Vector((face["size"][0], 0, 0)))), spot(world @ (eye + Vector((0, 0, face["size"][1]))))
            eyes.append([*mid, round(abs(side[0] - mid[0]), 4), round(abs(top[1] - mid[1]), 4)])
        mouth, edge = spot(world @ face["mouth"]), spot(world @ (face["mouth"] + Vector((face["wide"], 0, 0))))
        out.append({"eyes": eyes, "mouth": [*mouth, round(abs(edge[0] - mouth[0]), 4)], "skin": face["skin"]})
    return out
