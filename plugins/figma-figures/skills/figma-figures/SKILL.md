---
name: figma-figures
description: Draw or change the figures of a document (HTML report, slides, LaTeX paper, or a PowerPoint, Word or Hangul file edited in html-mcp) as Figma frames, and export them with live text as inline SVG or vector PDF. Use when the user asks for a figure, diagram, flowchart or illustration in a document, says a figure was changed in Figma and should be brought in, or when a section being written needs a figure. Not for plots of data, which keep the script or tool that made them as their source.
---

# Figures drawn in Figma

The user's own rules, `~/.config/figma-figures/RULES.md`, are shown when this skill is loaded. Where they differ from this skill, they apply. If that file exists and its rules are not in the conversation, read it before anything else.

The Figma frame is the original of a figure. The `<svg>` in an HTML file and the PDF in a paper are exports of it, so change the frame and export again; a change made by hand in an export is lost at the next one. The user can edit the frame in Figma at any time, so read it before changing it.

Scripts are in `${CLAUDE_SKILL_DIR}/scripts`. Run them with `uv run --quiet --script <script> ...`. `figma_svg.py --html` needs nothing else, `--pdf` needs Chrome, Chromium or Edge, and formulas need `latex` and `dvisvgm`.

A plot of measured or computed data is not redrawn in Figma: it comes from the plotting tool, and names its script or data as its source. A screenshot or photo goes into a frame with `upload_assets`, and its arrows and labels are added in Figma.

## The project's .figma file

A `.figma` JSON file in the project folder says where its figures are. Only `file` is needed; add the rest as they come up.

```json
{
  "file": "https://www.figma.com/design/<fileKey>/...",
  "page": "<page name>",
  "figures": {"fig/2_flow.pdf": "https://www.figma.com/design/<fileKey>?node-id=<frame id>",
              "fig/3_power.pdf": "plots/power.py"},
  "math": {"<node id>": "<node name when it was rendered>"},
  "fonts": {"Libertinus Sans": "fonts/LibertinusSans-{style}.woff2"},
  "guard": true
}
```

- `figures`: each graphic of a LaTeX document and its source, a frame link or, for a plot, what made it. Paths start at the `.figma` file's folder. HTML keeps the link on the figure itself: `<svg data-figma="<frame link>">`, or `data-source="<what made it>"` for a plot. A PowerPoint, Word or Hangul file that html-mcp made from such a page keeps it too.
- `fonts`: font files for the PDF that are not installed on this machine.
- `guard`: with `true`, a hook refuses an Edit or Write that adds a figure without a source to an `.html` or `.tex` file under this folder. It is off without this key; set it only when the user wants it. Do not get around a refusal with a shell command.

`~/.config/figma-figures/config.json` holds what the user wants in every project: `fonts` as above, `plan` (the Figma plan key new files go to), `colors` (materials of 3D pictures), `guard` with `html_projects`, `sources` and `guard_note` (the README tells what each does). A project's `.figma` goes before it.

Where to draw, in order: the link of the figure being changed; `file` and `page` in `.figma`; a `data-figma` or `% figma:` link already in the document. With none of these, ask the user for a Figma file or offer to make one with `create_new_file` (on `plan` from the user's settings; without it, when `whoami` lists several plans, ask which), and write it to `.figma`.

- One figure is one top-level frame, named `fig-<number>-<short name>`. In LaTeX, each panel (a), (b) is a frame and a PDF of its own (`fig-2-flow-a`), and `subcaption` sets the panel letters and titles, so they match the paper's captions.
- Leave the frame's fill empty (`frame.fills = []`) and give it the size it is printed at: the column's width for a paper (252 pt for an IEEE two-column paper), the text width for a report.
- With `page` set, start every `use_figma` script with `await figma.setCurrentPageAsync(<that page>)`; each call starts on the first page again.
- Link form: `https://www.figma.com/design/<fileKey>?node-id=<frame id with : as ->`.

## Fonts and text sizes

Figma fixes each label's place from the font's widths. Draw with the font the document uses, or one of the same widths, so the labels stay in place. Check what `listAvailableFontsAsync()` has.

- Times or Arial documents: Tinos or Arimo, which have the same widths. When TeX Gyre is installed, the PDF prints them as TeX Gyre Termes and Heros, as many papers' own text.
- Other documents: the family in the page's CSS or the document's preamble.

In a two-column paper, figure text is printed at 7 to 9 pt: 8 pt for labels and legends, 7 pt for ticks and subscripts, 9 pt for the one number that matters. For a frame drawn W wide for a column of C pt, multiply by W / C. Use at most three sizes in a figure, and the same size for the same role across figures. When text does not fit, widen the figure or move things; do not go below the smallest size. Projects with sizes of their own keep them.

## What a figure shows

- Draw a thing that has a shape as that shape, in its real order and proportions. Boxes with names and arrows are for things without one, such as software or the steps of an algorithm.
- Take sizes, counts and order from the source: a layout file, a drawing, data, a cited paper. When coordinates exist, read them with a script and draw from them. Write "not to scale" when the proportions are not real, and do not invent structure; ask, or say it is a generic example.
- Keep what identifies the thing and what the claim needs. Mute or drop the rest.
- One color for one thing, through all the figures of a document. Two or three line widths in a figure, no decorative gradients or shadows.
- Labels are words or short phrases, beside what they name. Sentences go in the caption or the text. Write them in the document's language unless the project says otherwise.
- Draw one period of a repeating structure, and let the figure's proportions follow the thing drawn.
- In a flow, show at each step a real example of what passes through it.

## Formulas

Figma does not render LaTeX. A formula is a vector node made by LaTeX, and its name `math[<px>]: <formula>` is its source. In Figma, the user types `$\alpha_i + \beta$` as text for a new formula, or edits the formula in the node's layer name to change one.

Before every export:
1. With `use_figma`, find in the frame each TEXT node matching `^\s*\$[^$]+\$\s*$` (a typed formula: take its `fontSize` and place) and each `math[` node whose name differs from its entry in `.figma`'s `math`.
2. Render each: `scripts/tex2svg.py '<formula without $>' <px> <out.svg>`. Quote the formula for the shell, a `'` in it included. On a LaTeX error, leave that formula and tell the user the error.
3. `upload_assets(count=<n>)`, then for each `curl -sf -X POST -F "file=@<out.svg>;type=image/svg+xml" "<submitUrl>"`. The answer's `placedOnNodeId` is the new node.
4. With `use_figma`, move each new node into the frame with `fills = []` and its `math[<px>]: <formula>` name, its left edge and vertical center where the old node's were, and remove the old node.
5. Update `math` in `.figma`.

## Steps

1. Load Figma's `figma-use` skill, or read `skill://figma/figma-use/SKILL.md` from the Figma MCP server. Call `create_session` and pass its id to every Figma call.
2. If the frame exists, read it and start from what is there.
3. Draw with `use_figma`. Use `for` loops for `await`, not `forEach`.
4. Look at it once with `node.screenshot()`, beside its source when it has one, and fix what is wrong.
5. Do the formula pass above, then the export below.
6. Convert and place it:
   - HTML: `figma_svg.py <json> --html` prints the `<svg>`, which replaces the one in the document's `<figure>`. Add `--inherit-font` when the page sets the font of its figures, as html-mcp does.
   - LaTeX: `figma_svg.py <json> --pdf <figure folder>/<name>.pdf`, run from the project folder. Write the path and frame link under `figures` in `.figma`, then `\includegraphics` it and compile.
   - A PowerPoint, Word or Hangul file edited in html-mcp (`guide()` names `read_document` and `edit_document`): `read_document` shows each figure as `{picture source: <frame link>}`. Write the output of `--html --inherit-font` to a new `.svg` file in the project and give its path to `replace_picture` for the figure with the same link, or to `insert_picture` for a new one. The figure keeps its place and width, and the link on the `<svg>` stays with it. Then remove the `.svg` file. The page the file was made from is no longer shown, so do not change the figure there.
   - When the converter refuses, fix what it names and run it again.
7. Give the user the frame's link. When they say they changed it in Figma, repeat steps 5 and 6 for that figure; if they do not say which, compare the frames the document links with what it shows.

## Export

Figma's own SVG file gives the shapes, and only the short labels are copied by hand. Run these three calls one after another, each after the answer of the one before.

1. With `use_figma`, read the labels and formulas and hide them:

```js
const frame = await figma.getNodeByIdAsync("FRAME_ID");
const R = frame.absoluteRenderBounds;
const place = (b, svg) => { const w = +svg.match(/width="([\d.]+)"/)[1], h = +svg.match(/height="([\d.]+)"/)[1];
  return { x: b.x - (w - b.width) / 2, y: b.y - (h - b.height) / 2 }; };
const math = frame.findAll(n => n.visible && n.name.startsWith("math["));
const texts = frame.findAllWithCriteria({ types: ["TEXT"] }).filter(t => t.visible);
const labels = [];
for (const t of texts) {
  const svg = await t.exportAsync({ format: "SVG_STRING", svgOutlineText: false });
  const l = { ...place(t.absoluteRenderBounds, svg), svg };
  if (t.strokes.length) l.stroke = { w: t.strokeWeight, align: t.strokeAlign };
  labels.push(l);
}
const mathOut = math.map(n => { const b = n.absoluteBoundingBox; return { x: b.x, y: b.y, w: b.width, h: b.height, name: n.name }; });
const hidden = [...texts, ...math].map(n => n.id);
[...texts, ...math].forEach(n => n.visible = false);
const all = labels.map(l => l.svg).join("");
let hash = 5381; for (let i = 0; i < all.length; i++) hash = (hash * 33 + all.charCodeAt(i)) >>> 0;
return { frame: { x: R.x, y: R.y, width: R.width, height: R.height }, labels, math: mathOut, len: all.length, hash, hidden };
```

2. `download_assets(nodeId=FRAME_ID, defaultFormat="svg")`, then `curl -sf -L -o <temporary folder>/shapes.svg "<export url>"`.
3. With `use_figma`, make every node in `hidden` visible again, even when the second call failed. Otherwise the text stays gone from the user's file.

Add `"shapes": "<path of shapes.svg>"` and `"url": "<frame link>"` to what the first call returned and write it as a JSON file. Copy the labels exactly; the converter compares them with `len` and `hash`.
