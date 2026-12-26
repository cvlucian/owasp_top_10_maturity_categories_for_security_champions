# SPDX-License-Identifier: GPL-3.0-or-later
"""The workshop behind the pictures of Securi Fu: materials, light, camera and a few simple shapes.

These scripts run inside Blender (python3 -m pip install bpy) and are not part of the academy.
They stand under the GPL because they use Blender's Python interface. The pictures are ours.
"""

import math
import random

import bpy  # It has to come first, because it brings the other two.
import bmesh
from mathutils import Vector


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(7)


def rgb(text):
    """A web colour in the linear form that the renderer needs."""
    parts = [int(text.lstrip("#")[n:n + 2], 16) / 255 for n in (0, 2, 4)]
    return tuple(p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts) + (1.0,)


# ---- materials

_known = {}


def paint(color, rough=0.45, metal=0.0, coat=0.0, sheen=0.0, tint="#ffffff", bump=0.0, scale=60, glow=0.0, nap=0.0, key=""):
    """One material. `sheen` makes cloth, `bump` gives it a grain and `nap` the soft marks of brushed velvet."""
    name = f"{color}-{rough}-{metal}-{coat}-{sheen}-{bump}-{scale}-{glow}-{nap}-{key}"
    if name in _known and name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = rgb(color)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = 0.12
    shader.inputs["Sheen Weight"].default_value = sheen
    shader.inputs["Sheen Roughness"].default_value = 0.32
    shader.inputs["Sheen Tint"].default_value = rgb(tint)
    if glow:
        shader.inputs["Emission Color"].default_value = rgb(color)
        shader.inputs["Emission Strength"].default_value = glow
    where = nodes.new("ShaderNodeTexCoord")
    if nap:
        cloud, ramp, mix = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeMixRGB")
        cloud.inputs["Scale"].default_value, cloud.inputs["Detail"].default_value = 5.5, 3.0
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.68
        mix.blend_type = "MIX"
        mix.inputs["Color1"].default_value = rgb(color)
        mix.inputs["Color2"].default_value = tuple(min(1, c * (1 + nap) + 0.01 * nap) for c in rgb(color)[:3]) + (1.0,)
        links.new(where.outputs["Object"], cloud.inputs["Vector"])
        links.new(cloud.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], mix.inputs["Fac"])
        links.new(mix.outputs["Color"], shader.inputs["Base Color"])
    if bump:
        grain, lift = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = scale, 2.0
        lift.inputs["Strength"].default_value, lift.inputs["Distance"].default_value = bump, 0.002
        links.new(where.outputs["Object"], grain.inputs["Vector"])
        links.new(grain.outputs["Fac"], lift.inputs["Height"])
        links.new(lift.outputs["Normal"], shader.inputs["Normal"])
    _known[name] = mat
    return mat


def velvet(color="#04603a", tint="#8dffc4"):
    return paint(color, rough=0.7, sheen=0.9, tint=tint, bump=0.45, scale=380, nap=1.1, key="velvet")


def brass():
    return paint("#c9a35a", rough=0.3, metal=1.0, key="brass")


def lacquer(color="#063d29"):
    return paint(color, rough=0.3, coat=0.6, key="lacquer")


# ---- shapes

def _keep(obj, mat, parent=None, smooth=True, soft=0):
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    if smooth and obj.type == "MESH":
        for face in obj.data.polygons:
            face.use_smooth = True
    if soft:
        step = obj.modifiers.new("soft", "SUBSURF")
        step.levels = step.render_levels = soft
    if parent:
        obj.parent = parent
    return obj


def mesh(name, build, mat, parent=None, smooth=True, soft=0):
    data = bpy.data.meshes.new(name)
    shape = bmesh.new()
    build(shape)
    shape.to_mesh(data)
    shape.free()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return _keep(obj, mat, parent, smooth, soft)


def empty(parent=None, at=(0, 0, 0), turn=(0, 0, 0), size=1.0):
    obj = bpy.data.objects.new("group", None)
    bpy.context.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.scale = at, [math.radians(a) for a in turn], (size,) * 3 if isinstance(size, (int, float)) else size
    obj.parent = parent
    return obj


def place(obj, at=(0, 0, 0), turn=(0, 0, 0), size=None):
    obj.location, obj.rotation_euler = at, [math.radians(a) for a in turn]
    if size is not None:
        obj.scale = (size,) * 3 if isinstance(size, (int, float)) else size
    return obj


def ball(at, size, mat, parent=None, turn=(0, 0, 0)):
    obj = mesh("ball", lambda b: bmesh.ops.create_uvsphere(b, u_segments=48, v_segments=32, radius=1), mat, parent)
    return place(obj, at, turn, size)


def cushion(at, size, mat, parent=None, turn=(0, 0, 0), round_=0.35, soft=2, puff=0.0):
    """A box with soft edges. `size` is its width, depth and height, `puff` lifts the middle of its sides."""
    w, d, h = size

    def build(b):
        bmesh.ops.create_cube(b, size=1)
        for vert in b.verts:
            vert.co = Vector((vert.co.x * w, vert.co.y * d, vert.co.z * h))
        edge = min(w, d, h) * round_
        bmesh.ops.bevel(b, geom=b.edges[:] + b.verts[:], offset=edge, segments=4, profile=0.5, affect="EDGES")
        if puff:
            bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=2, use_grid_fill=True)
            for vert in b.verts:
                x, y, z = vert.co.x / w * 2, vert.co.y / d * 2, vert.co.z / h * 2
                vert.co += Vector((x, y, z)) * puff * min(w, d, h) * max(0, 1 - max(abs(x * y), abs(y * z), abs(x * z)))
    obj = mesh("cushion", build, mat, parent, soft=soft)
    return place(obj, at, turn)


def rod(a, b, thick, mat, parent=None, thin=None):
    """A stick with round ends from one point to another."""
    a, b = Vector(a), Vector(b)
    way, thin = b - a, thick if thin is None else thin

    def build(s):
        bmesh.ops.create_cone(s, cap_ends=False, segments=32, radius1=thick, radius2=thin, depth=way.length)
    obj = mesh("rod", build, mat, parent)
    obj.location, obj.rotation_mode = (a + b) / 2, "QUATERNION"
    obj.rotation_quaternion = way.to_track_quat("Z", "Y")
    ball(a, thick, mat, parent), ball(b, thin, mat, parent)
    return obj


def ring(at, wide, thick, mat, parent=None, turn=(0, 0, 0), size=None):
    def build(b):
        n, m = 64, 20
        rows = []
        for i in range(n):
            u = 2 * math.pi * i / n
            rows.append([b.verts.new(((wide + thick * math.cos(v)) * math.cos(u), (wide + thick * math.cos(v)) * math.sin(u), thick * math.sin(v))) for v in (2 * math.pi * j / m for j in range(m))])
        for i in range(n):
            for j in range(m):
                b.faces.new((rows[i][j], rows[(i + 1) % n][j], rows[(i + 1) % n][(j + 1) % m], rows[i][(j + 1) % m]))
        bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
    return place(mesh("ring", build, mat, parent), at, turn, size)


def lathe(profile, mat, parent=None, at=(0, 0, 0), turn=(0, 0, 0), size=None, soft=1, wave=None, steps=64):
    """Turn a line of (radius, height) points around the upright axis: hats, bells, crowns. `wave` = (count, amount) ruffles it."""
    def build(b):
        rows = []
        for k in range(steps):
            a = 2 * math.pi * k / steps
            row = []
            for r, z in profile:
                swing = 1 + (wave[1] * math.cos(wave[0] * a) if wave else 0)
                row.append(b.verts.new((r * swing * math.cos(a), r * swing * math.sin(a), z)))
            rows.append(row)
        for k in range(steps):
            for j in range(len(profile) - 1):
                quad = (rows[k][j], rows[(k + 1) % steps][j], rows[(k + 1) % steps][j + 1], rows[k][j + 1])
                b.faces.new(quad)
        bmesh.ops.remove_doubles(b, verts=b.verts[:], dist=1e-5)
        bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
    return place(mesh("lathe", build, mat, parent, soft=soft), at, turn, size)


def tube(points, thick, mat, parent=None, closed=False, thin=None):
    """A soft line through some points: hair, piping, ribbons. `thin` gives each point its own thickness."""
    data = bpy.data.curves.new("tube", "CURVE")
    data.dimensions, data.bevel_depth, data.bevel_resolution, data.resolution_u, data.use_fill_caps = "3D", thick, 6, 16, True
    line = data.splines.new("NURBS")
    line.points.add(len(points) - 1)
    for n, point in enumerate(points):
        line.points[n].co = (*point, 1)
        line.points[n].radius = thin[n] if thin else 1
    line.use_cyclic_u, line.use_endpoint_u, line.order_u = closed, not closed, 4 if len(points) > 3 else len(points)
    obj = bpy.data.objects.new("tube", data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(mat)
    obj.parent = parent
    return obj


def plate(outline, thick, mat, parent=None, at=(0, 0, 0), turn=(0, 0, 0), size=None, edge=0.01, bend=0.0):
    """A flat shape with soft edges, cut from a list of (x, z) points: leaves, feathers, crown points. It looks towards the audience."""
    data = bpy.data.curves.new("plate", "CURVE")
    data.dimensions, data.fill_mode, data.extrude, data.bevel_depth, data.bevel_resolution, data.resolution_u = "2D", "BOTH", thick / 2, edge, 3, 12
    line = data.splines.new("BEZIER")
    line.bezier_points.add(len(outline) - 1)
    for n, point in enumerate(outline):
        knot = line.bezier_points[n]
        knot.co = (point[0], point[1], 0)
        knot.handle_left_type = knot.handle_right_type = "AUTO" if len(point) < 3 else "VECTOR"
    line.use_cyclic_u = True
    obj = bpy.data.objects.new("plate", data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(mat)
    holder = empty(parent, at, turn, size or 1)
    obj.parent, obj.rotation_euler = holder, (math.radians(90), 0, 0)
    return holder


def blob(balls, mat, parent=None, detail=0.05, join=0.6):
    """Balls that melt into each other: beards, curls, clouds of hair. Each is (x, y, z, radius)."""
    data = bpy.data.metaballs.new("blob")
    data.resolution = data.render_resolution = detail
    data.threshold = join
    for x, y, z, r in balls:
        part = data.elements.new()
        part.co, part.radius = (x, y, z), r * 1.55
    obj = bpy.data.objects.new("blob", data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    shape = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    out = bpy.data.objects.new("hair", shape)
    bpy.context.collection.objects.link(out)
    return _keep(out, mat, parent, soft=1)


def word(text, size, mat, parent=None, at=(0, 0, 0), turn=(90, 0, 0), thick=0.004):
    data = bpy.data.curves.new("word", "FONT")
    data.body, data.size, data.extrude, data.bevel_depth, data.align_x, data.align_y = text, size, thick, thick / 4, "CENTER", "CENTER"
    obj = bpy.data.objects.new("word", data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(mat)
    obj.parent = parent
    return place(obj, at, turn)


# ---- light, camera, action

def lamp(at, aim, size, power, color="#ffffff"):
    data = bpy.data.lights.new("lamp", "AREA")
    data.shape, data.size, data.energy, data.color = "DISK", size, power, rgb(color)[:3]
    obj = bpy.data.objects.new("lamp", data)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y")
    return obj


def studio(width, height, samples=64, fill=0.75, floor=True):
    """A white room. The floor only catches the shadow, so the picture stands on any page."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = "CPU", samples, True, 0.02
    scene.cycles.use_denoising, scene.cycles.denoiser = True, "OPENIMAGEDENOISE"
    scene.cycles.max_bounces, scene.cycles.caustics_reflective, scene.cycles.caustics_refractive = 6, False, False
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
    scene.view_settings.view_transform, scene.view_settings.look = "Khronos PBR Neutral", "None"
    scene.render.use_persistent_data = True
    world = bpy.data.worlds.new("room")
    scene.world = world
    world.use_nodes = True
    back = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    back.inputs["Color"].default_value, back.inputs["Strength"].default_value = (0.94, 1.0, 0.97, 1), fill
    if floor:
        ground = mesh("floor", lambda b: bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=30), paint("#ffffff", rough=0.9))
        ground.is_shadow_catcher = True
    return scene


def camera(at, aim, lens=70):
    data = bpy.data.cameras.new("camera")
    data.lens = lens
    obj = bpy.data.objects.new("camera", data)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y")
    bpy.context.scene.camera = obj
    return obj


def shoot(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
