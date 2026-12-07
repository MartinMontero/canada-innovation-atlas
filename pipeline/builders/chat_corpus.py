"""Phase 3 step: policy passages, then the Ask corpus (web/worker/corpus/build.ts). No network.

Usage:  .venv/Scripts/python -m pipeline.builders.chat_corpus
"""
import os
import shutil
import subprocess
import sys

from pipeline.builders import policy_passages

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def main() -> int:
    code = policy_passages.main()
    if code:
        return code
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        print("!! npm not found: the Ask corpus needs Node (web/worker/corpus/build.ts)")
        return 1
    return subprocess.call([npm, "run", "chat:corpus"], cwd=os.path.join(ROOT, "web"))


if __name__ == "__main__":
    sys.exit(main())
