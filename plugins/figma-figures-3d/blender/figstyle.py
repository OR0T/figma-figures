"""The look of every figure drawn in Blender (figma-figures-3d skill).

A figure script builds its objects with the helpers here and ends with finish(). The render is
flat and textless: an orthographic camera, one flat colour per material, no shadows, reflections
or gradients, a thin outline, a transparent background. Labels, arrows and math are added in the
Figma frame the render is placed in.

    import figstyle as fs
    fs.start()
    fs.box("substrate", "substrate", size=(12, 7, 0.8), at=(0, 0, 0.4))
    ...
    fs.finish(elevation=28, azimuth=-35)

Run it through the blender MCP's render tool, or by hand:
    blender -b --factory-startup --python fig3d/name.py -- fig3d/name.png 2100
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

# One colour per material, the same in every figure and deck (field conventions: silicon grey,
# copper orange, dielectric pale). A project adds or changes materials in palette.json beside its
# figure scripts ({"glass": "#CFE3EE"}), not in a script, so each stays the same in all of them.
# "colors" in ~/.config/figma-figures/config.json does the same for all of the user's projects.
PALETTE = {
    "silicon": "#A3A7AD",
    "die": "#7B828C",
    "copper": "#D9782F",
    "solder": "#CFCFC9",
    "dielectric": "#E9EDE0",
    "substrate": "#8DB386",
    "oxide": "#F2E6C9",
    "metal": "#9AB6D6",
    "poly": "#D45F5F",
    "diffusion": "#7FBF7F",
    "muted": "#D8D8D8",
    "emphasis": "#D7352F",
}
OUTLINE = "#262626"


def _rgb(hex_colour):
    hex_colour = hex_colour.lstrip("#")
    srgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    # Blender's colours are linear; the render's Standard view gives the sRGB value back.
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _script():
    return Path(sys.argv[sys.argv.index("--python") + 1]) if "--python" in sys.argv else Path("figure.py")


def _own_colours():
    """The user's colours, then the project's. Read on import, so a script can still set its own."""
    user, project = Path.home() / ".config/figma-figures/config.json", _script().parent / "palette.json"
    if user.is_file():
        PALETTE.update(json.loads(user.read_text(encoding="utf-8")).get("colors") or {})
    if project.is_file():
        PALETTE.update(json.loads(project.read_text(encoding="utf-8")))


_own_colours()


def _args():
    rest = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    png = Path(rest[0]) if rest else _script().with_suffix(".png")
    width = int(rest[1]) if len(rest) > 1 else 2100
    return png, width


def start():
    """An empty scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name):
    if name not in PALETTE:
        raise KeyError(f"material {name!r} has no colour: add it to palette.json beside the figure script")
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*_rgb(PALETTE[name]), 1.0)
    return mat


def _finish_object(obj, name, mat):
    obj.name = name
    obj.data.materials.clear()
    obj.data.materials.append(material(mat))
    return obj


def box(name, mat, size, at):
    """A box of `size` (x, y, z) centred at `at`."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return _finish_object(obj, name, mat)


def cylinder(name, mat, radius, depth, at, vertices=32, axis="Z"):
    rotation = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=at, rotation=rotation, vertices=vertices)
    return _finish_object(bpy.context.object, name, mat)


def sphere(name, mat, radius, at):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=at, segments=32, ring_count=16)
    bpy.ops.object.shade_smooth()
    return _finish_object(bpy.context.object, name, mat)


def prism(name, mat, outline, height, z=0.0):
    """A shape drawn as a polygon (x, y points, e.g. from LEF/DEF/GDS) raised to `height`."""
    mesh = bpy.data.meshes.new(name)
    n = len(outline)
    verts = [(x, y, z) for x, y in outline] + [(x, y, z + height) for x, y in outline]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return _finish_object(obj, name, mat)


def drill(obj, through):
    """Make room in `obj` for the objects `through` it (TSVs in an interposer, vias in a
    dielectric), so a section shows each one in its hole instead of two faces in one plane."""
    for other in through:
        mod = obj.modifiers.new("drill", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = other
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier="drill")
    return obj


def cut(obj, y):
    """Cut away the part of an object in front of the plane at `y` (y < `y`), for a section
    seen from the front (azimuth between -90 and 90). Returns None when nothing is left."""
    cutter = box(f"{obj.name}-cutter", "muted", (1e3, 1e3, 1e3), (0, y - 500, 0))
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(cutter)
    if len(obj.data.vertices) == 0:
        bpy.data.objects.remove(obj)
        return None
    return obj


def _camera(elevation, azimuth, margin):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    points = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    centre = sum(points, Vector()) / len(points)
    data = bpy.data.cameras.new("camera")
    data.type = "ORTHO"
    cam = bpy.data.objects.new("camera", data)
    bpy.context.scene.collection.objects.link(cam)
    el, az = math.radians(elevation), math.radians(azimuth)
    direction = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    cam.location = centre + direction * 1000
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    inverse = cam.matrix_world.inverted()
    local = [inverse @ p for p in points]
    xs, ys = [p.x for p in local], [p.y for p in local]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    cam.location = cam.matrix_world @ Vector(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 0))
    data.ortho_scale = max(w, h) * margin
    data.clip_end = 1e5
    bpy.context.scene.camera = cam
    return w / h


# Fixed tones instead of lighting: a face is its material's colour times a tone from its
# direction alone (top 1.0, sides lighter or darker by a fixed step), so the same material reads
# the same in every figure and nothing casts a shadow. Half-Lambert against LIGHT.
LIGHT = Vector((-0.35, -0.55, 1.0)).normalized()
TONE_MIN = 0.62


def _tone(normal):
    return TONE_MIN + (1 - TONE_MIN) * (0.5 + 0.5 * normal.dot(LIGHT)) / (0.5 + 0.5 * Vector((0, 0, 1)).dot(LIGHT))


def _paint():
    """Write each face's colour, palette times tone, into a colour attribute the render shows."""
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or not obj.data.materials:
            continue
        mesh = obj.data
        name = obj.data.materials[0].name
        base = [int(PALETTE[name].lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        rotation = obj.matrix_world.to_3x3().normalized()
        colours = mesh.color_attributes.get("tone") or mesh.color_attributes.new("tone", "BYTE_COLOR", "CORNER")
        mesh.color_attributes.active_color = colours
        smooth = any(poly.use_smooth for poly in mesh.polygons)
        normals = mesh.corner_normals if smooth else None
        for poly in mesh.polygons:
            for corner in poly.loop_indices:
                normal = (rotation @ (normals[corner].vector if smooth else poly.normal)).normalized()
                tone = min(1.0, _tone(normal))
                colours.data[corner].color_srgb = (*(c * tone for c in base), 1.0)


def finish(elevation=30.0, azimuth=-35.0, margin=1.04):
    """Frame everything with an orthographic camera, render the flat figure and save the scene.

    elevation: degrees above the horizon (90 looks straight down, 0 straight from the side).
    azimuth: degrees around the vertical, 0 looking along +y.
    """
    png, width = _args()
    aspect = _camera(elevation, azimuth, margin)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    _paint()
    shading.light = "FLAT"
    shading.color_type = "VERTEX"
    shading.show_shadows = False
    shading.show_cavity = False
    shading.show_specular_highlight = False
    shading.show_xray = False
    shading.show_object_outline = True
    shading.object_outline_color = _rgb(OUTLINE)
    scene.display.render_aa = "32"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width / aspect)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.compression = 100
    scene.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(png.with_suffix(".blend")))
