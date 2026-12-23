"""Run inside Blender by server.py's inspect: writes the scene's objects as JSON."""
import json
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1]
objects = []
for obj in bpy.context.scene.objects:
    objects.append({
        "name": obj.name,
        "type": obj.type,
        "material": obj.active_material.name if getattr(obj, "active_material", None) else None,
        "location": [round(v, 4) for v in obj.location],
        "dimensions": [round(v, 4) for v in obj.dimensions],
    })
camera = bpy.context.scene.camera
json.dump({
    "objects": objects,
    "camera": camera and {"type": camera.data.type, "rotation_deg": [round(v * 57.29578, 2) for v in camera.rotation_euler]},
    "render": [bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y],
}, open(out, "w"))
