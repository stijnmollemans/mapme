#!/usr/bin/env python3
"""PreToolUse hook: deterministic guards for Claude Code edits.

- Blocks reading or writing .env files.
- Blocks modifying test files that are already committed (failing-first rule:
  a committed test must pass without being changed). New test files are allowed.
  Override for a deliberate test change: set MAPME_ALLOW_TEST_EDITS=1.
Exit code 2 blocks the tool call and shows stderr to Claude.
"""

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("path") or ""
    if not raw:
        return 0
    path = Path(raw)
    if path.name == ".env" or path.name.startswith(".env."):
        print("Blocked: .env files may not be read or edited (see CLAUDE.md).", file=sys.stderr)
        return 2

    tool = event.get("tool_name", "")
    if tool not in {"Edit", "Write", "MultiEdit", "NotebookEdit"}:
        return 0
    root = Path(event.get("cwd") or os.getcwd())
    try:
        rel = path.resolve().relative_to(root.resolve())
    except ValueError:
        return 0
    if rel.parts[:1] != ("tests",) or os.environ.get("MAPME_ALLOW_TEST_EDITS") == "1":
        return 0
    tracked = (
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", str(rel)],
            cwd=root,
            capture_output=True,
        ).returncode
        == 0
    )
    if tracked:
        print(
            f"Blocked: {rel.as_posix()} is a committed test. Fix the code, not the test. "
            "If the test itself is wrong, ask the human to approve "
            "and set MAPME_ALLOW_TEST_EDITS=1.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
