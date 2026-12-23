#!/usr/bin/env python3
"""Render a LaTeX formula to an SVG of outlined paths, sized for a Figma label.

The SVG is uploaded to Figma with upload_assets, where it becomes a vector node. size is the
label's font size in px: LaTeX sets the formula at 10pt, and the SVG is scaled so that 10pt
becomes size px. Needs latex and dvisvgm (TeX Live, MacTeX).

Usage: tex2svg.py '<formula without $>' <size px> <out.svg>
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 4:
    sys.exit(__doc__)
formula, scale, out = sys.argv[1], float(sys.argv[2]) / 10, Path(sys.argv[3])
# A formula comes from a Figma file others may edit, and LaTeX can read any file on this machine
# (TeX Live 2026 dropped the setting against it), so commands that reach files are refused.
FILES = re.compile(r"\\[a-z@]*(?:input|include|open|read|write|file|package|special|csname|catcode|makeat|scantokens)|\^\^", re.I)
if FILES.search(formula):
    sys.exit(f"not a formula: {FILES.search(formula)[0]} is not allowed")
with tempfile.TemporaryDirectory(prefix="tex2svg_") as work:
    (Path(work) / "m.tex").write_text(
        "\\documentclass[preview,border=0pt]{standalone}\n\\usepackage{amsmath,amssymb}\n"
        f"\\begin{{document}}${formula}$\\end{{document}}\n", encoding="utf-8")
    run = subprocess.run(["latex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "m.tex"],
                         cwd=work, capture_output=True, text=True, errors="replace")
    if run.returncode != 0:
        sys.exit("latex failed:\n" + "\n".join(line for line in run.stdout.splitlines() if line.startswith("!")))
    subprocess.run(["dvisvgm", "--no-fonts", "--exact-bbox", "m.dvi", "-o", "m.svg"], cwd=work,
                   check=True, capture_output=True)
    svg = (Path(work) / "m.svg").read_text(encoding="utf-8")
svg = re.sub(r"(width|height)='([\d.]+)pt'", lambda m: f"{m[1]}='{float(m[2]) * scale:.3f}'", svg, count=2)
out.write_text(svg, encoding="utf-8")
print(out)
