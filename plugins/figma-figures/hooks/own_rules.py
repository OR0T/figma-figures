#!/usr/bin/env python3
"""Puts the user's own ~/.config/figma-figures/RULES.md in the conversation whenever a skill of
these plugins is loaded, by Claude (PostToolUse) or typed by the user (UserPromptExpansion), so
that it does not hang on Claude reading the file. After a compaction, which drops them
(SessionStart), Claude is told to load the skill again before the next figure.
"""
import json
import sys
from pathlib import Path

RULES = Path.home() / ".config/figma-figures/RULES.md"
LIMIT = 9500  # Claude Code shows only the start of a longer text (10,000 characters)


def said(event):
    if not RULES.exists():
        return None
    if event.get("hook_event_name") == "SessionStart":
        return ("The conversation was compacted. Before drawing, changing or exporting a figure, load the "
                f"figma-figures skill again: it brings back the user's own rules from {RULES}.")
    skill = str((event.get("tool_input") or {}).get("skill") or event.get("command_name") or "")
    if skill.lstrip("/").split(":")[-1] not in ("figma-figures", "figma-figures-3d"):
        return None
    try:
        rules = RULES.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        return f"The user's own figure rules in {RULES} do not read ({error}). Tell the user before drawing anything."
    if len(rules) > LIMIT:
        return f"The user's own figure rules are too long to show here. Read all of {RULES} now, before anything else. They go before the skill."
    return f"The user's own figure rules, from {RULES}. Where they differ from the skill, they apply.\n\n{rules}"


event = json.load(sys.stdin)
text = said(event)
if text:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event["hook_event_name"], "additionalContext": text}}))
