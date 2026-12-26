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
The pages html-mcp draws of a PowerPoint, Word or Hangul file are its own and not checked; what its
edit_document tool adds to such a file, an <svg> in html or an .svg file, is.
An edit that leaves more figures without a source than the file had is denied, so figures already
there block nothing. A shell command is looked at before and after it runs: Claude is told of the
figures without a source it left in the documents it names and in those near the working folder.
When this script itself fails, the edit goes through, the user is told, and the reason is written
to ~/.cache/figma-figures/guard.log. With --strict it exits with an error instead, for a hook of
the user's own with "onFailure": "block".
"""
import hashlib
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

CACHE = Path.home() / ".cache/figma-figures"
DOCUMENTS = (".tex", ".html", ".htm")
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
    """The <svg> without a source, each with what follows it, to tell one from another."""
    linked = re.compile(rf"""\bdata-(?:{sources})=["'][^"']""")
    return [text[m.start():m.start() + 400] for m in SVG.finditer(text)
            if not NOT_A_FIGURE.search(m[0]) and not linked.search(m[0])]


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
    """The lines with a graphic without a source, once for each graphic."""
    found = []
    for line in text.splitlines():
        code = re.split(r"(?<!\\)%", line, maxsplit=1)[0]
        if not TEX_FIGURE.search(code) or re.search(rf"%\s*(?:{sources}):\s*\S", line):
            continue
        graphics = GRAPHIC.findall(code)
        count = sum(not any(os.path.normpath(os.path.join(base, without_extension(g))) in linked for base in bases)
                    for g in graphics) + len(re.findall(r"\\begin\{tikzpicture\}", code))
        found += [line.strip()] * (count + (not graphics and "\\includegraphics" in code))
    return found


def user_settings():
    own = Path.home() / ".config/figma-figures/config.json"
    return settings(own, KINDS) if own.exists() else ({}, None)


def drawn_of_a_file(path):
    """Whether html-mcp writes this page, drawing the slides or pages of a file edited in place."""
    record = path.parent / "received.json"
    return path.name in ("content.html", "document.html") and record.is_file() and settings(record)[0].get("mode") == "native"


def check(path):
    """What finds the figures without a source in this document, and what to say of them; None when
    the document is not checked."""
    suffix = path.suffix.lower()
    if suffix not in DOCUMENTS or drawn_of_a_file(path):
        return None
    user, problem = user_settings()
    folder = nearest(path, ".figma")
    project, wrong = settings(folder / ".figma") if folder else ({}, None)
    problem = problem or wrong
    if problem:
        user = {}
    elif project.get("guard", user.get("guard")) is not True:
        return None
    elif suffix != ".tex" and folder is None and not any(nearest(path, name) for name in user.get("html_projects") or []):
        return None
    tools = user.get("sources", ["source"])
    sources = "|".join(["figma", *map(re.escape, tools)])
    said = "First repair the settings, or have the user do it: " + problem + ". The check stays on until then. " if problem else ""
    said += REASON + (PLOT if "source" in tools else "") + " Load the skill now and follow it. " + user.get("guard_note", "")
    if suffix != ".tex":
        return lambda text: unlinked_html(text, sources), said.strip()
    bases, linked = [path.parent], set()
    for name in [".figma", *(f".{t}" for t in tools if t != "source")]:
        base, graphics = linked_graphics(path, name, "source" in tools)
        bases += [base] if base else []
        linked |= graphics
    return lambda text: unlinked_tex(text, bases, linked, sources), said.strip()


def read(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def edit(event):
    tool, args = event.get("tool_name"), event.get("tool_input") or {}
    path = Path(args.get("file_path") or "").expanduser().resolve()
    checked = check(path)
    if checked is None:
        return
    find, said = checked
    if tool == "Write":
        added = len(find(args.get("content") or "")) - len(find(read(path)))
    else:
        added = sum(len(find(e.get("new_string") or "")) - len(find(e.get("old_string") or ""))
                    for e in (args.get("edits") or [args]))
    if added > 0:
        deny(path.name, added, said)


def deny(name, added, said):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": f"{name}: {added} figure(s) without a source. {said}"}}))


def file_edit(event):
    """What html-mcp's edit_document adds to a PowerPoint, Word or Hangul file, as if added to a page of the project."""
    args, project = event.get("tool_input") or {}, Path(event.get("cwd") or ".").resolve()
    checked, ops = check(project / "page.html"), args.get("ops")
    if checked is None or not isinstance(ops, list):
        return
    find, said = checked
    added = 0
    for op in ops:
        if not isinstance(op, dict):
            continue
        added += len(find(str(op.get("html") or "")))
        path = str(op.get("path") or "")
        if op.get("op") == "insert_picture" and path.lower().endswith(".svg") and not op.get("source"):
            added += len(find(read(project / path))[:1])
    if added:
        deny(str(args.get("artifact") or "the file"), added, said)


def documents(command, cwd):
    """The documents a shell command names; and those near the working folder and the folders it
    names, three levels down, for a third of a second at most."""
    words = [cwd / Path(w).expanduser() for w in re.findall(r"[^\s'\"=<>|;&()`]+", command) if "/" in w or "." in w]
    named, found = {w.resolve() for w in words if w.suffix.lower() in DOCUMENTS}, set()
    folders, until = [(cwd, 0)], time.monotonic() + 0.3
    folders += [(w, 0) for w in words if len(str(w)) < 1000 and w.is_dir()]
    for folder, depth in folders:
        if time.monotonic() > until:
            break
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        found |= {Path(e.path).resolve() for e in entries if Path(e.name).suffix.lower() in DOCUMENTS}
        if depth < 3:
            folders += [(e.path, depth + 1) for e in entries
                        if not e.name.startswith(".") and e.name != "node_modules" and e.is_dir(follow_symlinks=False)]
    return named, found - named


def state(path):
    try:
        held = path.stat()
        return [held.st_mtime_ns, held.st_size, held.st_ino]
    except OSError:
        return None


def shell(event):
    """Before a command, keep what the documents hold; after it, look at the ones that changed."""
    args, cwd = event.get("tool_input") or {}, Path(event.get("cwd") or ".")
    user, problem = user_settings()
    folder = nearest(cwd / "x", ".figma")
    if not (user.get("guard") or problem or folder):
        return
    before_event = event["hook_event_name"] == "PreToolUse"
    CACHE.mkdir(parents=True, exist_ok=True)
    kept = CACHE / f"before-{re.sub(r'[^A-Za-z0-9_-]', '', str(event.get('tool_use_id')))}.json"
    if before_event:
        for old in CACHE.glob("before-*.json"):
            if time.time() - old.stat().st_mtime > 86400:
                old.unlink(missing_ok=True)
    elif not kept.is_file():
        return
    before = {} if before_event else json.loads(kept.read_text(encoding="utf-8"))
    known, now, told = {f for held in before.values() for f in held["figures"] or []}, {}, []
    seen = CACHE / "documents.json"
    try:
        cached = json.loads(seen.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cached = {}
    fresh, until = False, time.monotonic() + 1
    named, near = documents(args.get("command") or "", cwd)
    for path in [*named, *(near | {Path(p) for p in before} - named)]:
        key, is_now = str(path), state(path)
        if is_now is None or before.get(key, {}).get("state") == is_now:
            continue
        checked = check(path)
        if checked is None:
            continue
        find, said = checked
        if before_event and cached.get(key, {}).get("state") == is_now:
            now[key] = cached[key]
            continue
        if before_event and path not in named and time.monotonic() > until:
            now[key] = {"state": is_now, "figures": None}  # not read yet: a later command's turn
            continue
        figures = find(read(path))
        now[key] = cached[key] = {"state": is_now, "figures": [hashlib.sha1(f.encode()).hexdigest() for f in figures]}
        fresh = True
        added = [f for f, h in zip(figures, now[key]["figures"]) if h not in known]
        if added and not before_event and before.get(key, {}).get("figures", []) is not None:
            told.append((f"{path}: {len(added)} figure(s) without a source, such as {added[0][:100]!r}.", said))
    if fresh:
        write(seen, dict(list(cached.items())[-5000:]))
    if before_event:
        write(kept, now)
        return
    kept.unlink(missing_ok=True)
    if told:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event["hook_event_name"], "additionalContext": (
            "This command left figures without a source in documents that are checked for it. "
            + " ".join(t for t, _ in told[:5])
            + " If you put them there, take them out now and add them the right way; a shell command is no way around the "
              "check. If they came with files made by others, leave them and tell the user. " + told[0][1])[:9500]}}))


def write(path, held):
    """Whole or not at all: another session may read it meanwhile."""
    part = path.with_name(f"{path.name}.{os.getpid()}")
    part.write_text(json.dumps(held), encoding="utf-8")
    part.replace(path)


def main():
    event = json.load(sys.stdin)
    if event.get("tool_name") == "Bash":
        shell(event)
    elif event.get("tool_name") in ("Edit", "Write", "MultiEdit"):
        edit(event)
    elif str(event.get("tool_name")).endswith("__edit_document"):
        file_edit(event)


try:
    main()
except Exception:
    if "--strict" in sys.argv:
        raise
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "guard.log").open("a", encoding="utf-8") as f:
        f.write(traceback.format_exc() + "\n")
    print(json.dumps({"systemMessage": f"figma-figures: the figure check failed and let this through. See {CACHE / 'guard.log'}"}))
