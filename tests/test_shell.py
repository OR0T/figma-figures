#!/usr/bin/env python3
"""Shell commands that leave figures without a source are told of. Run: python3 tests/test_shell.py"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = Path(__file__).parents[1] / "plugins/figma-figures/hooks/figure_guard.py"
OLD = "\\includegraphics{fig/old}\n"
LINK = "https://www.figma.com/design/k?node-id=1-2"
ON = '{"guard": true, "html_projects": [".html-mcp-web.yaml"]}'
CASES = [  # name, user's settings, files, command, whether Claude is told
    ("sed adds a figure", ON, {"a.tex": "x\n"}, r"sed -i.bak 's/x/\\includegraphics{y}/' a.tex", True),
    ("a new document", ON, {}, r"printf '\\includegraphics{y}' > new.tex", True),
    ("a document in a folder", ON, {"p/q/a.tex": "x\n"}, r"for f in p/*/a.*; do printf '\\includegraphics{y}' >> $f; done", True),
    ("a document outside, named", ON, {"../out/a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> ../out/a.tex", True),
    ("html of a project", ON, {".html-mcp-web.yaml": "", "a.html": "<p>"}, "echo '<svg></svg>' >> a.html", True),
    ("html elsewhere", ON, {"a.html": "<p>"}, "echo '<svg></svg>' >> a.html", False),
    ("a linked figure", ON, {"a.tex": "x\n"}, rf"printf '\\includegraphics{{y}} %% figma: {LINK}' >> a.tex", False),
    ("a figure that was there", ON, {"a.tex": OLD}, "echo words >> a.tex", False),
    ("a copy", ON, {"a.tex": OLD}, "cp a.tex b.tex", False),
    ("a move", ON, {"a.tex": OLD}, "mkdir d && mv a.tex d/", False),
    ("a command that fails after writing", ON, {"a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> a.tex; false", True),
    ("nothing written", ON, {"a.tex": OLD}, "ls", False),
    ("guard off", "{}", {"a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> a.tex", False),
    ("no settings", None, {"a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> a.tex", False),
    ("a project's own guard", None, {".figma": '{"guard": true}', "a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> a.tex", True),
    ("settings that do not read", "{", {"a.tex": "x\n"}, r"printf '\\includegraphics{y}' >> a.tex", True),
]
failed = 0
for name, settings, files, command, told in CASES:
    with tempfile.TemporaryDirectory() as folder:
        home, work = Path(folder) / "home", Path(folder) / "work"
        work.mkdir()
        (home / ".config/figma-figures").mkdir(parents=True)
        if settings is not None:
            (home / ".config/figma-figures/config.json").write_text(settings)
        for file, text in files.items():
            (work / file).parent.mkdir(parents=True, exist_ok=True)
            (work / file).write_text(text)

        def hook(when):
            event = {"hook_event_name": when, "tool_name": "Bash", "tool_use_id": "toolu_1", "cwd": str(work),
                     "tool_input": {"command": command}}
            return subprocess.run([sys.executable, str(GUARD), "--strict"], input=json.dumps(event), env={"HOME": str(home)},
                                  capture_output=True, text=True)
        before = hook("PreToolUse")
        status = subprocess.run(["bash", "-c", command], cwd=work).returncode
        after = hook("PostToolUseFailure" if status else "PostToolUse")
        ok = (before.returncode, before.stdout, after.returncode) == (0, "", 0) and ("without a source" in after.stdout) == told \
            and not list(home.glob(".cache/figma-figures/before-*"))
    failed += not ok
    print("ok  " if ok else "FAIL", name, "" if ok else before.stdout + before.stderr + after.stdout + after.stderr)

with tempfile.TemporaryDirectory() as home:
    for arguments, want in ((["--strict"], 1), ([], 0)):
        run = subprocess.run([sys.executable, str(GUARD), *arguments], input="not json", env={"HOME": home}, capture_output=True, text=True)
        ok = run.returncode == want and ("systemMessage" in run.stdout) == (not arguments)
        failed += not ok
        print("ok  " if ok else "FAIL", "the check itself fails", *arguments)
print(f"{len(CASES) + 2 - failed} passed, {failed} failed")
sys.exit(bool(failed))
