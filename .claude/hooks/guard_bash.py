#!/usr/bin/env python3
"""PreToolUse guard for shell tool calls.

Exit 2 blocks the tool call and feeds stderr back to Claude.
Exit 0 allows it. Exit 1 is never used to block (it only logs).

Blocks:
  * recursive/forced deletes (rm -rf, Remove-Item -Recurse, rd /s, del /s, git clean -f, git reset --hard)
  * writes of mock / placeholder / fabricated data into data/ or web/public/data/
"""
import json
import re
import sys

DESTRUCTIVE = [
    (r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r|-rf|-fr|--recursive)\b", "recursive forced rm"),
    (r"\bRemove-Item\b.*-Recurse", "PowerShell Remove-Item -Recurse"),
    (r"\b(rd|rmdir)\s+/s\b", "Windows rd/rmdir /s"),
    (r"\bdel\s+/[sfq]\b", "Windows del /s /f /q"),
    (r"\bgit\s+clean\b.*-[a-zA-Z]*f", "git clean -f"),
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard"),
    (r"\bformat\s+[a-zA-Z]:", "disk format"),
]

MOCK_WORDS = re.compile(r"\b(mock|placeholder|fake|dummy|lorem|fabricated)\b", re.IGNORECASE)
DATA_TARGET = re.compile(r"(data/raw|data/processed|data/manifest\.json|web/public/data)", re.IGNORECASE)
WRITE_HINT = re.compile(r"(>>?|Set-Content|Out-File|Add-Content|tee\s|json\.dump|open\(.*['\"]w)", re.IGNORECASE)


def block(reason: str) -> None:
    sys.stderr.write(
        f"BLOCKED by guard_bash.py: {reason}. "
        "Use a non-destructive command, or ask the user to run it themselves.\n"
    )
    sys.exit(2)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception as exc:  # malformed hook input: log and allow, never brick the session
        sys.stderr.write(f"guard_bash.py: could not parse hook input ({exc}); allowing.\n")
        sys.exit(0)

    command = (payload.get("tool_input") or {}).get("command") or ""
    if not command.strip():
        sys.exit(0)

    for pattern, label in DESTRUCTIVE:
        if re.search(pattern, command, re.IGNORECASE):
            block(f"destructive command ({label})")

    if DATA_TARGET.search(command) and WRITE_HINT.search(command) and MOCK_WORDS.search(command):
        block("writing mock/placeholder/fabricated data into a data path")

    sys.exit(0)


if __name__ == "__main__":
    main()
