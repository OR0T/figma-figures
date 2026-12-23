# figma-figures

A Claude Code plugin for drawing the figures of a report, a slide deck or a LaTeX paper in Figma. Claude draws each figure as a Figma frame, you change it in Figma as you like, and Claude brings it back into the document.

- Text stays text: labels can be selected and searched in the HTML and the PDF, in the document's font.
- LaTeX formulas: type `$\alpha_i$` in Figma and Claude replaces it with the rendered formula.
- Each figure keeps the link of its frame, so it can be found and exported again.
- An optional check, set per project, refuses a figure that names no source.
- An optional second plugin renders flat 3D pictures in Blender for those figures.

## Install

In Claude Code:

```
/plugin marketplace add OR0T/figma-figures
/plugin install figma-figures@figma-figures
```

It works with the [Figma MCP server](https://developers.figma.com/docs/figma-mcp-server/), connected to an account that can edit the file.

| For | Needs |
|---|---|
| HTML | [uv](https://docs.astral.sh/uv/) |
| PDF for LaTeX | uv, and Chrome, Chromium or Edge |
| Formulas | `latex` and `dvisvgm` (TeX Live or MacTeX) |
| 3D pictures | uv, [Blender](https://www.blender.org/) 5, and `/plugin install figma-figures-3d@figma-figures` |

The scripts run on Linux and macOS.

## Use

Ask for a figure: "Draw the data flow of section 2 as a figure in this Figma file: `<link>`". After you change it in Figma: "I changed the figure in Figma, bring it in."

A `.figma` file in the project folder keeps the Figma file, the figures' links and the project's fonts. Claude writes it; the [skill](plugins/figma-figures/skills/figma-figures/SKILL.md) lists its keys.

### Refuse figures without a source

Add `"guard": true` to the project's `.figma` file. Claude can then add an `<svg>`, `\includegraphics` or `tikzpicture` to the project's `.html` and `.tex` files only with a link to its Figma frame, or for a plot, to the script or data that made it. Figures already in the files are left alone. Without the key, the check does nothing.

### With html-mcp

[html-mcp-web](https://github.com/MiiKiyoshi/html-mcp-web) reviews HTML documents and slides in the browser. [`guidelines/figure-led-slides`](guidelines/figure-led-slides/GUIDELINE.md) is an optional writing guideline for its decks: one figure a page, with one sentence that says what it shows. Copy the folder to `~/.config/html-mcp-web/guidelines/` and set `guideline: figure-led-slides` in the project.

## Tests

```
python3 tests/test_guard.py
uv run --script tests/test_convert.py
```

## License

MIT
