#!/usr/bin/env python3
"""Stop hook: block ending the turn until the QA gate passes.

Gate = `python -m pytest pipeline/verify -q` (always) AND `npm run build`
in web/ (only when docs/PHASE.txt is 4 or higher).
A missing pipeline/verify counts as a FAILURE. A missing web/package.json
counts as a FAILURE only from Phase 4 onward.

Loop protection:
  * Claude Code sets stop_hook_active=true in the payload when this hook has
    already forced a continuation. We count consecutive failed attempts in
    .claude/state/stop_gate.json.
  * After MAX_ATTEMPTS consecutive blocks the hook stops blocking (exit 0),
    appends an entry to qa/STOP_GATE_LOG.md stating the gate is still failing,
    and resets the counter. So the session can always end, but never silently.
  * A passing gate resets the counter.
"""
import json
import os
import subprocess
import sys
import time

MAX_ATTEMPTS = 5          # consecutive blocked stops before the escape path
CHECK_TIMEOUT = 600       # seconds per check; hook timeout in settings must exceed the total
# Resolve the project from this file's location (.claude/hooks/ -> project root), not
# from CLAUDE_PROJECT_DIR, which can be stale when a session changes directory.
PROJECT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STATE = os.path.join(PROJECT, ".claude", "state", "stop_gate.json")
LOG = os.path.join(PROJECT, "qa", "STOP_GATE_LOG.md")


def load_state() -> dict:
    try:
        with open(STATE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"consecutive_blocks": 0}


def save_state(state: dict) -> None:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(state, fh)


def run(cmd, cwd):
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=CHECK_TIMEOUT, shell=False)
        out = (proc.stdout + proc.stderr).strip()
        return proc.returncode == 0, out
    except FileNotFoundError as exc:
        return False, f"command not found: {exc}"
    except subprocess.TimeoutExpired:
        return False, f"timed out after {CHECK_TIMEOUT}s"


def project_python() -> str:
    """Prefer the project venv so the gate never depends on global packages."""
    for rel in ((".venv", "Scripts", "python.exe"), (".venv", "bin", "python")):
        candidate = os.path.join(PROJECT, *rel)
        if os.path.isfile(candidate):
            return candidate
    return sys.executable


def current_phase() -> int:
    """Read docs/PHASE.txt (tracked in git). Missing or unreadable means phase 0."""
    try:
        with open(os.path.join(PROJECT, "docs", "PHASE.txt"), "r", encoding="utf-8") as fh:
            return int(fh.read().strip())
    except Exception:
        return 0


def run_gate():
    problems = []

    verify_dir = os.path.join(PROJECT, "pipeline", "verify")
    if not os.path.isdir(verify_dir):
        problems.append("pipeline/verify/ does not exist yet (Phase 0 not complete)")
    else:
        ok, out = run([project_python(), "-m", "pytest", "pipeline/verify", "-q"], PROJECT)
        if not ok:
            problems.append("pytest pipeline/verify failed:\n" + out[-2000:])

    web_pkg = os.path.join(PROJECT, "web", "package.json")
    if current_phase() < 4:
        pass  # the web build is only a gate from Phase 4 onward
    elif not os.path.isfile(web_pkg):
        problems.append("web/package.json does not exist yet (docs/PHASE.txt >= 4)")
    else:
        npm = "npm.cmd" if os.name == "nt" else "npm"
        ok, out = run([npm, "run", "build"], os.path.join(PROJECT, "web"))
        if not ok:
            problems.append("npm run build failed:\n" + out[-2000:])

    return problems


def append_log(problems) -> None:
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"\n## {stamp}: stop allowed with QA gate still failing\n")
        for p in problems:
            fh.write(f"- {p.splitlines()[0]}\n")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    state = load_state()
    problems = run_gate()

    if not problems:
        save_state({"consecutive_blocks": 0})
        sys.exit(0)

    state["consecutive_blocks"] = state.get("consecutive_blocks", 0) + 1

    if state["consecutive_blocks"] > MAX_ATTEMPTS:
        append_log(problems)
        save_state({"consecutive_blocks": 0})
        sys.stderr.write(
            "QA gate still failing after the retry cap; allowing stop and logging to qa/STOP_GATE_LOG.md.\n"
        )
        sys.exit(0)

    save_state(state)
    sys.stderr.write(
        f"QA gate not passing (attempt {state['consecutive_blocks']} of {MAX_ATTEMPTS}). "
        "Fix these before stopping:\n\n" + "\n\n".join(problems) + "\n"
    )
    sys.exit(2)


if __name__ == "__main__":
    main()
