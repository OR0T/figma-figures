---
name: figma-figures-3d
description: Render a flat 3D picture in Blender for a figure drawn in Figma, from a script kept in the project. Use when a figure must show depth or the order of stacked layers, such as a chip package, a device or a mechanical assembly, and a flat drawing or section does not.
---

# 3D pictures for a Figma figure

If `~/.config/figma-figures/RULES.md` exists, read it first; the user's own rules there go before this skill.

Blender renders the shapes; labels, arrows and formulas are added in the Figma frame the picture is placed in, as the `figma-figures` skill says. Use it when the claim needs depth. Otherwise draw flat in Figma.

## The script is the original

- Each picture is one script in the project, `fig3d/<frame name>.py`. Its `.png` and `.blend` are made from it. Change the script and render again; a scene edited by hand cannot be made again.
- Take sizes, counts and layer order from a source and name it in the script's docstring. When they are not to scale, write so in the Figma frame.
- Build with `figstyle` only: `import figstyle as fs`, `fs.start()`, then `box`, `cylinder`, `sphere`, `prism` (an outline raised to a height), `drill` (holes for what passes through) and `cut` (a section), and last `fs.finish(elevation, azimuth)`. `${CLAUDE_PLUGIN_ROOT}/blender/example_package.py` is an example.
- `drill` what passes through a body before you `cut`, so the section does not show two faces in one plane.
- `finish` sets the look: orthographic camera, one color a material with a fixed tone for each face direction, thin outlines, transparent background, no lights, shadows or text.
- Materials have the same color in every picture. Add or change one in `fig3d/palette.json` (`{"glass": "#CFE3EE"}`), not in a script. `emphasis` marks the one thing that matters, `muted` what does not.
- Use one elevation and azimuth through a document.

## Render and place

1. Call the `blender` MCP's `render(script, width_px)` and look at the preview beside the source. Width: 600 dpi of the printed width for a paper (2100 for a 252 pt column), three times the width in the frame for HTML, where a larger picture makes the page heavy.
2. In the frame, make a rectangle of the picture's proportions named `render: fig3d/<name>`, `fills = []`.
3. `upload_assets(count=1, nodeIds=[<rectangle id>], scaleMode="FILL")`, then `curl -sf -X POST -F "file=@<png>;type=image/png" "<submitUrl>"`.
4. Record it in the project's `.figma`: `"renders": {"<rectangle id>": "fig3d/<name>.py"}`.
5. Add the labels in Figma and export as usual.

To change it, render again and upload to the same rectangle, so the labels stay. If the proportions changed, resize the rectangle and check that the arrows still point at the right places. `inspect(blend)` lists a saved scene's objects, materials and sizes.
