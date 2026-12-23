#!/usr/bin/env python3
"""PreToolUse guard: a figure added to an .html or .tex file names its source.

Off unless the nearest .figma file above the edited file holds "guard": true. A figure names its
source when it carries a link:
  html  <svg data-figma="<frame link>">, or data-source="<what made it>" on a plot another tool
        drew; formulas (data-math) and icons (aria-hidden="true") are not figures
  tex   the graphic's path under "figures" in that .figma file, with a frame link or the file that
        makes it (read from the .tex's folder or the .figma's, './' and the extension ignored), or
        '% figma: <link>' or '% source: <what made it>' on the \\includegraphics or
        \\begin{tikzpicture} line
An edit that leaves more figures without a source than the file had is denied, so figures already
there block nothing. When this script fails, the edit goes through and the reason is written to
~/.cache/figma-figures/guard.log.
"""
import json
import os
import re
import sys
import traceback
from pathlib import Path

SVG = re.compile(r"<svg\b[^>]*>", re.I)
NOT_A_BARE_FIGURE = re.compile(r"""\bdata-(?:figma|source)=["'][^"']|\bdata-math\b|\baria-hidden=["']true["']""")
TEX_FIGURE = re.compile(r"\\includegraphics\b|\\begin\{tikzpicture\}")
GRAPHIC = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
REASON = (
    "This project keeps the source of every figure (\"guard\": true in its .figma file). Draw or "
    "change the figure as a frame in the project's Figma file and export it with figma_svg.py, as "
    "the figma-figures skill says; its link goes in data-figma on the <svg>, or for LaTeX under "
    "\"figures\" in the .figma file. A plot another tool made names its script or data instead: "
    "data-source on the <svg>, or the same \"figures\" entry. Load the skill now and follow it.")


def unlinked_html(text):
    return sum(1 for tag in SVG.findall(text) if not NOT_A_BARE_FIGURE.search(tag))


def without_extension(graphic):
    return re.sub(r"\.(pdf|png|jpe?g|eps|svg)$", "", graphic.strip(), flags=re.I)


def unlinked_tex(text, bases, linked):
    count = 0
    for line in text.splitlines():
        code = re.split(r"(?<!\\)%", line, maxsplit=1)[0]
        if not TEX_FIGURE.search(code) or re.search(r"%\s*(?:figma|source):\s*\S", line):
            continue
        graphics = GRAPHIC.findall(code)
        found = [any(os.path.normpath(os.path.join(base, without_extension(g))) in linked for base in bases)
                 for g in graphics]
        count += found.count(False) + len(re.findall(r"\\begin\{tikzpicture\}", code))
        if not graphics and "\\includegraphics" in code:
            count += 1
    return count


def main():
    event = json.load(sys.stdin)
    tool, args = event.get("tool_name"), event.get("tool_input") or {}
    path = Path(args.get("file_path") or "").expanduser().resolve()
    suffix = path.suffix.lower()
    if suffix not in (".tex", ".html", ".htm"):
        return
    folder = next((f for f in path.parents if (f / ".figma").is_file()), None)
    if folder is None:
        return
    config = json.loads((folder / ".figma").read_text(encoding="utf-8"))
    if config.get("guard") is not True:
        return
    if suffix == ".tex":
        linked = {os.path.normpath(os.path.join(folder, without_extension(k)))
                  for k, v in (config.get("figures") or {}).items() if v}
        count = lambda text: unlinked_tex(text, (path.parent, folder), linked)
    else:
        count = unlinked_html
    if tool == "Write":
        before = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        added = count(args.get("content") or "") - count(before)
    elif tool in ("Edit", "MultiEdit"):
        added = sum(count(e.get("new_string") or "") - count(e.get("old_string") or "")
                    for e in (args.get("edits") or [args]))
    else:
        return
    if added > 0:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": f"{path.name}: {added} figure(s) without a source. {REASON}"}}))


try:
    main()
except Exception:
    log = Path.home() / ".cache/figma-figures/guard.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(traceback.format_exc() + "\n")
