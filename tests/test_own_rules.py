#!/usr/bin/env python3
"""The user's rules reach the conversation. Run: python3 tests/test_own_rules.py"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HOOK = Path(__file__).parents[1] / "plugins/figma-figures/hooks/own_rules.py"
SKILL = {"hook_event_name": "PostToolUse", "tool_name": "Skill"}
CASES = [  # name, RULES.md, event, what the text holds (None: nothing is said)
    ("the skill", b"9 px", {**SKILL, "tool_input": {"skill": "figma-figures:figma-figures"}}, "9 px"),
    ("the 3D skill", b"9 px", {**SKILL, "tool_input": {"skill": "figma-figures-3d:figma-figures-3d"}}, "9 px"),
    ("typed", b"9 px", {"hook_event_name": "UserPromptExpansion", "command_name": "figma-figures:figma-figures"}, "9 px"),
    ("after a compaction", b"9 px", {"hook_event_name": "SessionStart", "source": "compact"}, "load the figma-figures skill again"),
    ("another skill", b"9 px", {**SKILL, "tool_input": {"skill": "figma:figma-use"}}, None),
    ("no rules", None, {**SKILL, "tool_input": {"skill": "figma-figures:figma-figures"}}, None),
    ("no rules, after a compaction", None, {"hook_event_name": "SessionStart", "source": "compact"}, None),
    ("rules longer than a hook may say", b"x" * 12000, {**SKILL, "tool_input": {"skill": "figma-figures"}}, "Read all of"),
    ("rules that do not read", b"\xff\xfe\xff", {**SKILL, "tool_input": {"skill": "figma-figures"}}, "Tell the user"),
]
failed = 0
for name, rules, event, want in CASES:
    with tempfile.TemporaryDirectory() as home:
        file = Path(home) / ".config/figma-figures/RULES.md"
        file.parent.mkdir(parents=True)
        if rules is not None:
            file.write_bytes(rules)
        run = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), env={"HOME": home}, capture_output=True, text=True)
    out = json.loads(run.stdout)["hookSpecificOutput"] if run.stdout else None
    ok = run.returncode == 0 and (out is None if want is None else
                                  out is not None and want in out["additionalContext"] and len(out["additionalContext"]) < 10000
                                  and out["hookEventName"] == event["hook_event_name"])
    failed += not ok
    print("ok  " if ok else "FAIL", name, "" if ok else run.stdout + run.stderr)
print(f"{len(CASES) - failed} passed, {failed} failed")
sys.exit(bool(failed))
