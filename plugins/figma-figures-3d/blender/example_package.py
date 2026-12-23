"""Example figure: a 2.5D package cut open along a row of TSVs. Generic, not to scale (say so in
the Figma frame). A real figure takes its sizes and counts from the PDK, the package drawing or
the cited paper."""
import figstyle as fs

fs.start()
SECTION = -1.0  # the plane the package is cut at: everything nearer the viewer is cut away

substrate = fs.box("substrate", "substrate", (12, 7, 0.8), (0, 0, 0.4))
for i in range(-5, 6):
    for j in range(-2, 3):
        fs.sphere(f"c4 {i} {j}", "solder", 0.32, (i * 0.95, j * 1.2, 1.05))
interposer = fs.box("interposer", "silicon", (10.5, 5.6, 0.6), (0, 0, 1.6))
tsvs = [fs.cylinder(f"tsv {i}", "copper", 0.12, 0.6, (i * 1.1, SECTION + 0.03, 1.6)) for i in range(-4, 5)]
fs.drill(interposer, tsvs)
for x0 in (-2.6, 2.6):
    for i in range(7):
        for j in range(4):
            fs.cylinder(f"ubump {x0} {i} {j}", "copper", 0.12, 0.25, (x0 - 1.6 + i * 0.53, -1.3 + j * 0.87, 2.03))
    fs.box(f"die {x0}", "die", (4.2, 3.8, 0.7), (x0, 0, 2.5))

# Cut everything at the TSV row, so the TSVs show inside the interposer.
for obj in list(fs.bpy.context.scene.objects):
    if obj.type == "MESH":
        fs.cut(obj, SECTION)

fs.finish(elevation=24, azimuth=-30)
