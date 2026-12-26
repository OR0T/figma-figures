#!/usr/bin/env python3
"""The figure guard, fed PreToolUse events as Claude Code sends them, each in a folder of its own.
HOME is that folder, so a crash, which lets the edit through and writes a log, fails the case."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = Path(__file__).resolve().parents[1] / "plugins/figma-figures/hooks/figure_guard.py"
LINK = "https://www.figma.com/design/KEY?node-id=1-2"


def config(**keys):
    return {".figma": json.dumps({"file": LINK, **keys})}


ON = config(guard=True, figures={"fig/flow.pdf": LINK, "fig/iv.pdf": "plots/iv.py", "fig/empty.pdf": ""})
SVG = '<svg viewBox="0 0 1 1"></svg>'
CASES = [  # name, files, tool, path, input, allowed
    ("no .figma", {}, "Write", "a.html", {"content": SVG}, True),
    ("guard not set", config(), "Write", "a.html", {"content": SVG}, True),
    ("guard false", config(guard=False), "Write", "a.tex", {"content": "\\includegraphics{x}"}, True),
    ("bare svg", ON, "Write", "a.html", {"content": SVG}, False),
    ("bare svg in a subfolder", ON, "Write", "b/a.html", {"content": SVG}, False),
    ("frame link", ON, "Write", "a.html", {"content": f'<svg data-figma="{LINK}"></svg>'}, True),
    ("empty frame link", ON, "Write", "a.html", {"content": '<svg data-figma=""></svg>'}, False),
    ("plot with a source", ON, "Write", "a.html", {"content": '<svg data-source="plots/iv.py"></svg>'}, True),
    ("icon and formula", ON, "Write", "a.html", {"content": '<svg aria-hidden="true"></svg><svg data-math="x"></svg>'}, True),
    ("edit keeps an old svg", ON, "Edit", "a.html", {"old_string": SVG, "new_string": SVG + "<p>"}, True),
    ("edit adds an svg", ON, "Edit", "a.html", {"old_string": "<p>", "new_string": SVG}, False),
    ("rewrite keeps an old svg", {**ON, "a.html": SVG}, "Write", "a.html", {"content": SVG + "<p>"}, True),
    ("multiedit adds an svg", ON, "MultiEdit", "a.html", {"edits": [{"old_string": "a", "new_string": SVG}]}, False),
    ("listed frame", ON, "Write", "main.tex", {"content": "\\includegraphics[width=3in]{./fig/flow}"}, True),
    ("listed plot", ON, "Write", "main.tex", {"content": "\\includegraphics{fig/iv.pdf}"}, True),
    ("listed without a value", ON, "Write", "main.tex", {"content": "\\includegraphics{fig/empty.pdf}"}, False),
    ("listed, from a section's folder", ON, "Write", "sec/a.tex", {"content": "\\includegraphics{../fig/flow.pdf}"}, True),
    ("listed, path from the main file", ON, "Write", "sec/a.tex", {"content": "\\includegraphics{fig/flow.pdf}"}, True),
    ("unlisted", ON, "Write", "main.tex", {"content": "\\includegraphics{fig/other.pdf}"}, False),
    ("listed and unlisted on one line", ON, "Write", "main.tex", {"content": "\\includegraphics{fig/flow}\\includegraphics{fig/x}"}, False),
    ("tikz", ON, "Write", "main.tex", {"content": "\\begin{tikzpicture}"}, False),
    ("tikz with a source", ON, "Write", "main.tex", {"content": "\\begin{tikzpicture} % source: gen.py"}, True),
    ("figma comment", ON, "Write", "main.tex", {"content": f"\\includegraphics{{x}} % figma: {LINK}"}, True),
    ("commented out", ON, "Write", "main.tex", {"content": "% \\includegraphics{x}"}, True),
    ("another file type", ON, "Write", "a.md", {"content": SVG}, True),
    ("a page html-mcp draws of a file", {**ON, "f/received.json": '{"mode": "native"}'}, "Write", "f/content.html", {"content": SVG}, True),
    ("a page beside it", {**ON, "f/received.json": '{"mode": "native"}'}, "Write", "f/other.html", {"content": SVG}, False),
    ("a page written from a received file", {**ON, "f/received.json": "{}"}, "Write", "f/content.html", {"content": SVG}, False),
]
DOCUMENT = "mcp__plugin_html-mcp_html-mcp__edit_document"
LINKED = f'<svg data-figma="{LINK}"></svg>'
CASES += [
    ("slide with a bare svg", ON, DOCUMENT, "", {"ops": [{"op": "insert_slides", "html": SVG}]}, False),
    ("slide with a linked svg", ON, DOCUMENT, "", {"ops": [{"op": "replace_slide", "html": LINKED}]}, True),
    ("bare svg file in a deck", {**ON, "a.svg": SVG}, DOCUMENT, "", {"ops": [{"op": "insert_picture", "path": "a.svg"}]}, False),
    ("bare svg file with a source", {**ON, "a.svg": SVG}, DOCUMENT, "", {"ops": [{"op": "insert_picture", "path": "a.svg", "source": LINK}]}, True),
    ("linked svg file in a deck", {**ON, "a.svg": LINKED}, DOCUMENT, "", {"ops": [{"op": "insert_picture", "path": "a.svg"}]}, True),
    ("photo and words in a deck", ON, DOCUMENT, "", {"ops": [{"op": "insert_picture", "path": "a.png"}, {"op": "set_text", "text": SVG}]}, True),
    ("deck in a project without the check", {"a.svg": SVG}, DOCUMENT, "", {"ops": [{"op": "insert_picture", "path": "a.svg"}]}, True),
]
OWN = ".config/figma-figures/config.json"
MINE = {OWN: json.dumps({"guard": True, "html_projects": [".html-mcp-web.yaml"], "sources": ["mytool"], "guard_note": "Use mytool."})}
HTML = {".html-mcp-web.yaml": ""}
CASES += [
    ("user's guard: any tex", MINE, "Write", "a.tex", {"content": "\\includegraphics{x}"}, False),
    ("user's guard: html elsewhere", MINE, "Write", "a.html", {"content": SVG}, True),
    ("user's guard: html in a named project", {**MINE, **HTML}, "Write", "s/a.html", {"content": SVG}, False),
    ("user's guard: html beside .figma", {**MINE, **config()}, "Write", "a.html", {"content": SVG}, False),
    ("user's guard, off in the project", {**MINE, **config(guard=False)}, "Write", "a.tex", {"content": "\\includegraphics{x}"}, True),
    ("another tool's svg", {**MINE, **HTML}, "Write", "a.html", {"content": '<svg data-mytool="p#g"></svg>'}, True),
    ("another tool's svg, empty link", {**MINE, **HTML}, "Write", "a.html", {"content": '<svg data-mytool=""></svg>'}, False),
    ("another tool's comment", MINE, "Write", "a.tex", {"content": "\\includegraphics{x} % mytool: p#g"}, True),
    ("another tool's file", {**MINE, ".mytool": '{"figures": {"fig/iv.pdf": "p#g"}}'}, "Write", "s/a.tex", {"content": "\\includegraphics{fig/iv}"}, True),
    ("another tool's broken file", {**MINE, ".mytool": "{"}, "Write", "a.tex", {"content": "\\includegraphics{fig/iv}"}, False),
    ("another tool's entry outside its folder", {**MINE, "s/.mytool": '{"figures": {"../fig/iv": "p#g"}}'}, "Write", "s/a.tex", {"content": "\\includegraphics{../fig/iv}"}, False),
    ("a tool not named", {**ON, ".mytool": '{"figures": {"fig/iv2.pdf": "p#g"}}'}, "Write", "a.tex", {"content": "\\includegraphics{fig/iv2}"}, False),
]
GUARD_ON = json.loads(MINE[OWN])
TEX = {"content": "\\includegraphics{x}"}
def own(**keys):
    return {OWN: json.dumps({**GUARD_ON, **keys})}
CASES += [
    ("settings that do not read keep the guard on", {OWN: '{"guard": true "plan": ""}'}, "Write", "a.tex", TEX, False),
    ("settings that do not read, html anywhere", {OWN: "{"}, "Write", "a.html", {"content": SVG}, False),
    ("settings that do not read, no figure", {OWN: "{"}, "Write", "a.tex", {"content": "words"}, True),
    ("settings that do not read, a linked figure", {OWN: "{"}, "Write", "a.tex", {"content": "\\includegraphics{x} % figma: https://www.figma.com/design/k?node-id=1-2"}, True),
    ("settings that are a list", {OWN: "[]"}, "Write", "a.tex", TEX, False),
    ("a misspelled key", {OWN: '{"gaurd": true}'}, "Write", "a.tex", TEX, False),
    ("guard as text", own(guard="true"), "Write", "a.tex", TEX, False),
    ("html_projects as text", {**own(html_projects=".html-mcp-web.yaml"), **HTML}, "Write", "a.html", {"content": SVG}, False),
    ("user's guard, a .figma that does not read", {**MINE, ".figma": "{"}, "Write", "a.tex", TEX, False),
    ("a .figma that is a list", {".figma": "[]"}, "Write", "a.tex", TEX, False),
    ("sources without source: comment", MINE, "Write", "a.tex", {"content": "\\includegraphics{x} % source: plot.py"}, False),
    ("sources without source: svg", {**MINE, **HTML}, "Write", "a.html", {"content": '<svg data-source="plot.py"></svg>'}, False),
    ("sources without source: entry", {**MINE, ".figma": '{"figures": {"x.pdf": "plot.py"}}'}, "Write", "a.tex", TEX, False),
    ("sources without source: Figma entry", {**MINE, ".figma": '{"figures": {"x.pdf": "https://www.figma.com/design/k?node-id=1-2"}}'}, "Write", "a.tex", TEX, True),
    ("sources with source", own(sources=["source", "mytool"]), "Write", "a.tex", {"content": "\\includegraphics{x} % source: plot.py"}, True),
]
failed = 0
for name, files, tool, path, given, allowed in CASES:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for file, text in files.items():
            (root / file).parent.mkdir(parents=True, exist_ok=True)
            (root / file).write_text(text)
        event = {"tool_name": tool, "cwd": folder, "tool_input": {"file_path": str(root / path), **given}}
        run = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(event), env={"HOME": folder},
                             capture_output=True, text=True)
        ok = run.returncode == 0 and ("deny" not in run.stdout) == allowed and not (root / ".cache").exists()
        failed += not ok
        print("ok  " if ok else "FAIL", name, "" if ok else run.stdout + run.stderr)
print(f"{len(CASES) - failed} passed, {failed} failed")
sys.exit(bool(failed))
