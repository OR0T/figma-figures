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
| Formulas | `latex` and `dvisvgm`, with the `standalone` package (TeX Live or MacTeX) |
| 3D pictures | uv, [Blender](https://www.blender.org/) 5, and `/plugin install figma-figures-3d@figma-figures` |

The scripts run on Linux and macOS.

## Use

Ask for a figure: "Draw the data flow of section 2 as a figure in this Figma file: `<link>`". After you change it in Figma: "I changed the figure in Figma, bring it in."

A `.figma` file in the project folder keeps the Figma file, the figures' links and the project's fonts. Claude writes it; the [skill](plugins/figma-figures/skills/figma-figures/SKILL.md) lists its keys.

### Refuse figures without a source

Add `"guard": true` to the project's `.figma` file. Claude can then add an `<svg>`, `\includegraphics` or `tikzpicture` to the project's `.html` and `.tex` files only with a link to its Figma frame, or for a plot, to the script or data that made it. Figures already in the files are left alone. Without the key, the check does nothing.

### Your own rules

Two optional files in `~/.config/figma-figures/` add your settings to every project, and a plugin update leaves them alone.

`RULES.md` holds rules in your own words, in any language: text sizes, naming, how a figure in your field should look. It is put in the conversation each time the skill is loaded, and goes before the plugin's own rules. Up to about 9,500 characters are shown whole; Claude is told to read a longer file itself.

`config.json` holds settings for the scripts. All keys are optional:

```json
{
  "fonts": {"Libertinus Sans": "~/fonts/LibertinusSans-{style}.woff2"},
  "plan": "team::1234567890",
  "colors": {"glass": "#CFE3EE"},
  "guard": true,
  "html_projects": [".html-mcp-web.yaml"],
  "sources": ["source", "mytool"],
  "guard_note": "Plots come from mytool."
}
```

- `fonts`: font files for the PDF that are not installed on this machine.
- `plan`: the Figma plan new files are made in.
- `colors`: materials for 3D pictures, added to the built-in ones.
- `guard`: turns the check on for every `.tex` file, and for `.html` files in folders with a `.figma` file or a file named in `html_projects`. A project turns it off with `"guard": false` in its `.figma`.
- `sources`: what counts as a source beside Figma, `["source"]` when left out. Without `source` in the list, the check no longer accepts `data-source` and `% source:`. A tool that keeps links of its own can stand here too. For `mytool`, the check accepts `data-mytool` on an `<svg>`, `% mytool: <link>` in LaTeX, and `figures` in a `.mytool` file.
- `guard_note`: a sentence added to what Claude is told when the check refuses a figure.

A mistake in `config.json` or `.figma` does not turn the check off. It stays on, and what it refuses names the setting to repair.

In a PowerPoint, Word or Hangul file edited in html-mcp, the check looks at the slides, blocks and `.svg` files Claude adds. The pages html-mcp draws of such a file are not checked.

The check also looks at shell commands. After one that leaves figures without a source in a document, Claude is told to take them out. It covers the documents the command names and those near the working folder, not what a command in the background writes later.

A hook that cannot start, for example without `python3`, lets edits through. To have it stop them instead, add a hook of your own to `~/.claude/settings.json`. While it cannot run, Claude's edit tools refuse every file:

```json
{"hooks": {"PreToolUse": [{"matcher": "Edit|Write|MultiEdit", "hooks": [{
  "type": "command", "onFailure": "block",
  "command": "python3 ~/.claude/plugins/marketplaces/figma-figures/plugins/figma-figures/hooks/figure_guard.py --strict"
}]}]}}
```

### With html-mcp

[html-mcp-web](https://github.com/MiiKiyoshi/html-mcp-web) reviews HTML documents and slides in the browser. [`guidelines/figure-led-slides`](guidelines/figure-led-slides/GUIDELINE.md) is an optional writing guideline for its decks: one figure a page, with one sentence that says what it shows. Copy the folder to `~/.config/html-mcp-web/guidelines/` and set `guideline: figure-led-slides` in the project.

## Tests

```
python3 tests/test_guard.py
python3 tests/test_shell.py
python3 tests/test_own_rules.py
uv run --script tests/test_convert.py
```

## License

MIT
