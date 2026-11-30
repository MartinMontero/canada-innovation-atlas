#!/usr/bin/env python3
"""PostToolUse check after Edit/Write.

Exit 2 feeds the error back to Claude so it must fix the file.
Checks:
  * .py  -> must compile (py_compile)
  * .json -> must parse, and must not contain NaN / Infinity / -Infinity
  * files under data/ or web/public/data/ that are JSON must not contain
    mock/placeholder markers in string values
"""
import json
import os
import py_compile
import re
import sys

MOCK_VALUE = re.compile(r"^\s*(mock|placeholder|fake|dummy|lorem ipsum)\b", re.IGNORECASE)


def fail(msg: str) -> None:
    sys.stderr.write(f"lint_and_schema_check.py: {msg}\n")
    sys.exit(2)


def reject_constant(name: str):
    raise ValueError(f"non-finite JSON constant {name} is not allowed")


def walk_strings(node):
    if isinstance(node, dict):
        for v in node.values():
            yield from walk_strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk_strings(v)
    elif isinstance(node, str):
        yield node


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception as exc:
        sys.stderr.write(f"lint_and_schema_check.py: could not parse hook input ({exc}); skipping.\n")
        sys.exit(0)

    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") or ""
    if not path or not os.path.isfile(path):
        sys.exit(0)

    project = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    norm = os.path.normpath(path).replace("\\", "/").lower()
    in_data = "/data/" in norm or norm.endswith("/data") or "/web/public/data/" in norm

    if path.endswith(".py"):
        try:
            py_compile.compile(path, doraise=True)
        except py_compile.PyCompileError as exc:
            fail(f"syntax error in {path}: {exc.msg}")

    elif path.endswith(".json"):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh, parse_constant=reject_constant)
        except Exception as exc:
            fail(f"invalid JSON in {path}: {exc}")

        if in_data:
            for s in walk_strings(data):
                if MOCK_VALUE.search(s):
                    fail(f"mock/placeholder value found in {path}: {s[:80]!r}")

    sys.exit(0)


if __name__ == "__main__":
    main()
