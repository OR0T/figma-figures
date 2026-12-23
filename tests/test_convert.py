#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf==1.26.5"]
# ///
"""The converters, run on a real Figma export (tests/sample). Needs uv, LaTeX, dvisvgm, Chrome, and
the fonts Arimo and Tinos or TeX Gyre."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/figma-figures/skills/figma-figures/scripts"
SAMPLE = json.loads((ROOT / "tests/sample/export.json").read_text())
SAMPLE["shapes"] = str(ROOT / "tests/sample/shapes.svg")
failed = 0


def check(name, ok, detail=""):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", name, "" if ok else detail)


with tempfile.TemporaryDirectory() as folder:
    work = Path(folder)

    def convert(data, *args):
        (work / "export.json").write_text(json.dumps(data))
        return subprocess.run(["uv", "run", "--quiet", "--script", str(SCRIPTS / "figma_svg.py"), "export.json", *args],
                              cwd=work, capture_output=True, text=True)

    run = convert(SAMPLE, "--html")
    check("html keeps the frame link", 'data-figma="https://www.figma.com/design/EXAMPLE?node-id=7-2"' in run.stdout, run.stderr)
    check("html keeps labels as text", run.stdout.count("<text") == 4 and ">Encoder<" in run.stdout)
    check("html draws the formula", "data-math=" in run.stdout)
    check("html keeps the font", 'font-family="Arimo"' in run.stdout)
    ids = re.findall(r"\bid=[\"']([^\"']+)", run.stdout)
    check("ids are the frame's own", ids and all(i.startswith("f7-2-") for i in ids), ids)
    check("html can take the page's font", "font-family" not in convert(SAMPLE, "--html", "--inherit-font").stdout)
    check("a changed label is refused", convert({**SAMPLE, "hash": 1}, "--html").returncode != 0)

    run = convert(SAMPLE, "--pdf", "out.pdf")
    check("pdf is made", run.returncode == 0, run.stderr)
    if run.returncode == 0:
        with pymupdf.open(work / "out.pdf") as pdf:
            page = pdf[0]
            check("pdf is one page of the frame's size", len(pdf) == 1 and abs(page.rect.width - 189) < 0.01 and abs(page.rect.height - 90) < 0.01, page.rect)
            check("pdf text can be selected", all(t in page.get_text() for t in ("Encoder", "8 lanes", "not to scale")), page.get_text())
            check("pdf holds each label once", page.get_text().count("8 lanes") == 1, page.get_text())
            check("pdf has no Type 3 font", "Type3" not in {f[2] for f in page.get_fonts()}, page.get_fonts())
            check("pdf holds no picture", not page.get_images())
            print("     size", page.rect, "fonts", [f[3] for f in page.get_fonts()])
    odd = json.loads(json.dumps(SAMPLE).replace("Arimo", "Nonex"))
    odd["hash"] = 5381
    for char in "".join(label["svg"] for label in odd["labels"]):
        odd["hash"] = (odd["hash"] * 33 + ord(char)) & 0xFFFFFFFF
    run = convert(odd, "--pdf", "odd.pdf")
    check("a missing font is refused", "Nonex" in run.stderr and not (work / "odd.pdf").exists(), run.stderr)

    def formula(text):
        return subprocess.run([sys.executable, str(SCRIPTS / "tex2svg.py"), text, "9", str(work / "m.svg")],
                              capture_output=True, text=True).returncode
    check("an ordinary formula renders", formula(r"I_{DS}=\frac{W}{L}\left(V_{GS}-V_{TH}\right)^2") == 0)
    check("a wrong formula is refused", formula(r"\badcmd") != 0)
    for text in (r"\input{/etc/hostname}", r"\csname input\endcsname{/etc/hostname}", r"\^^69nput{/etc/hostname}"):
        check(f"a formula that reads files is refused: {text}", formula(text) != 0)
print(f"{failed} failed")
sys.exit(bool(failed))
