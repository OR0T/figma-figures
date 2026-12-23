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
]
failed = 0
for name, files, tool, path, given, allowed in CASES:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for file, text in files.items():
            (root / file).write_text(text)
        event = {"tool_name": tool, "tool_input": {"file_path": str(root / path), **given}}
        run = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(event), env={"HOME": folder},
                             capture_output=True, text=True)
        ok = run.returncode == 0 and ("deny" not in run.stdout) == allowed and not (root / ".cache").exists()
        failed += not ok
        print("ok  " if ok else "FAIL", name, "" if ok else run.stdout + run.stderr)
print(f"{len(CASES) - failed} passed, {failed} failed")
sys.exit(bool(failed))
