#!/usr/bin/env python3
"""PreToolUse guard: a figure added to an .html or .tex file names its source.

Off unless the nearest .figma file above the edited file holds "guard": true, or the user's own
~/.config/figma-figures/config.json does. The user's covers every .tex file, and .html files under
a folder with a .figma file or a file named in its "html_projects"; "guard": false in a project's
.figma turns it off there. A figure names its source when it carries a link:
  html  <svg data-figma="<frame link>">, or data-source="<what made it>" on a plot another tool
        drew; formulas (data-math) and icons (aria-hidden="true") are not figures
  tex   the graphic's path under "figures" in that .figma file, with a frame link or the file that
        makes it (read from the .tex's folder or the .figma's, './' and the extension ignored), or
        '% figma: <link>' or '% source: <what made it>' on the \\includegraphics or
        \\begin{tikzpicture} line
The user's "sources" name what counts beside Figma, ["source"] when absent. With "mytool" there,
data-mytool, '% mytool: <link>' and "figures" in the nearest .mytool file count; without "source",
data-source, '% source:' and a "figures" entry that is no Figma link do not.
Settings that do not read, or hold a wrong key or value, do not turn the check off: it stays on,
for every .html file too, and what it refuses names the setting to repair.
An edit that leaves more figures without a source than the file had is denied, so figures already
there block nothing. When this script itself fails, the edit goes through, the user is told, and
the reason is written to ~/.cache/figma-figures/guard.log.
"""
import json
import os
import re
import sys
import traceback
from pathlib import Path

SVG = re.compile(r"<svg\b[^>]*>", re.I)
NOT_A_FIGURE = re.compile(r"""\bdata-math\b|\baria-hidden=["']true["']""")
TEX_FIGURE = re.compile(r"\\includegraphics\b|\\begin\{tikzpicture\}")
GRAPHIC = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
REASON = (
    "Every figure here keeps its source. Draw or "
    "change the figure as a frame in the project's Figma file and export it with figma_svg.py, as "
    "the figma-figures skill says; its link goes in data-figma on the <svg>, or for LaTeX under "
    "\"figures\" in the .figma file.")
PLOT = (" A plot another tool made names its script or data instead: "
        "data-source on the <svg>, or the same \"figures\" entry.")
KINDS = {"guard": bool, "html_projects": list, "sources": list, "guard_note": str,
         "plan": str, "fonts": dict, "colors": dict}


def unlinked_html(text, sources):
    linked = re.compile(rf"""\bdata-(?:{sources})=["'][^"']""")
    return sum(1 for tag in SVG.findall(text) if not NOT_A_FIGURE.search(tag) and not linked.search(tag))


def without_extension(graphic):
    return re.sub(r"\.(pdf|png|jpe?g|eps|svg)$", "", graphic.strip(), flags=re.I)


def nearest(path, name):
    return next((f for f in path.parents if (f / name).is_file()), None)


def settings(file, kinds=None):
    """What a settings file holds, and what is wrong with it."""
    try:
        held = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {}, f"{file} does not read ({error})"
    if not isinstance(held, dict):
        return {}, f"{file} is not an object of keys and values"
    for key, value in held.items():
        kind = (kinds or {"guard": bool}).get(key)
        if kind is None and kinds:
            return held, f"{file} has an unknown key \"{key}\""
        if kind and (not isinstance(value, kind) or kind is list and not all(isinstance(v, str) and v for v in value)):
            return held, f"{file}: \"{key}\" has the wrong kind of value"
    return held, None


def linked_graphics(path, name, any_source):
    """The folder of the nearest file of that name and the graphics it links, without extension.
    A tool's file that does not read, or an entry outside its folder, links nothing."""
    folder = nearest(path, name)
    if folder is None:
        return None, set()
    try:
        figures = json.loads((folder / name).read_text(encoding="utf-8")).get("figures") or {}
        linked = {os.path.normpath(os.path.join(folder, without_extension(k))) for k, v in figures.items()
                  if v and (any_source or name != ".figma" or "figma.com/" in str(v))}
    except (OSError, ValueError, AttributeError):
        return folder, set()
    return folder, linked if name == ".figma" else {g for g in linked if g.startswith(str(folder) + os.sep)}


def unlinked_tex(text, bases, linked, sources):
    count = 0
    for line in text.splitlines():
        code = re.split(r"(?<!\\)%", line, maxsplit=1)[0]
        if not TEX_FIGURE.search(code) or re.search(rf"%\s*(?:{sources}):\s*\S", line):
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
    own = Path.home() / ".config/figma-figures/config.json"
    user, problem = settings(own, KINDS) if own.exists() else ({}, None)
    folder = nearest(path, ".figma")
    project, wrong = settings(folder / ".figma") if folder else ({}, None)
    problem = problem or wrong
    if problem:
        user = {}
    elif project.get("guard", user.get("guard")) is not True:
        return
    elif suffix != ".tex" and folder is None and not any(nearest(path, name) for name in user.get("html_projects") or []):
        return
    tools = user.get("sources", ["source"])
    sources = "|".join(["figma", *map(re.escape, tools)])
    if suffix == ".tex":
        bases, linked = [path.parent], set()
        for name in [".figma", *(f".{t}" for t in tools if t != "source")]:
            base, graphics = linked_graphics(path, name, "source" in tools)
            bases += [base] if base else []
            linked |= graphics
        count = lambda text: unlinked_tex(text, bases, linked, sources)
    else:
        count = lambda text: unlinked_html(text, sources)
    if tool == "Write":
        before = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        added = count(args.get("content") or "") - count(before)
    elif tool in ("Edit", "MultiEdit"):
        added = sum(count(e.get("new_string") or "") - count(e.get("old_string") or "")
                    for e in (args.get("edits") or [args]))
    else:
        return
    if added > 0:
        said = f"{path.name}: {added} figure(s) without a source. "
        if problem:
            said += f"First repair the settings, or have the user do it: {problem}. The check stays on until then. "
        said += REASON + (PLOT if "source" in tools else "") + " Load the skill now and follow it. " + user.get("guard_note", "")
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": said.strip()}}))


try:
    main()
except Exception:
    log = Path.home() / ".cache/figma-figures/guard.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(traceback.format_exc() + "\n")
    print(json.dumps({"systemMessage": f"figma-figures: the figure check failed and let this edit through. See {log}"}))
