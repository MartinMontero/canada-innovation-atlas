"""Run all four Phase 1 workers in parallel (separate processes) and report.

Usage:  .venv\\Scripts\\python -m pipeline.sources.run_phase1 [--skip-openalex]

Workers write to data/raw/ and share data/manifest.json through a lock file.
Failures are logged to data/ISSUES.md by each worker; nothing is substituted.
"""
import subprocess
import sys

from pipeline.sources.fetch import ROOT, prune_missing

WORKERS = {
    "A geo": ["-m", "pipeline.sources.geo_boundaries"],
    "B statcan": ["-m", "pipeline.sources.statcan_wds"],
    "C science": ["-m", "pipeline.sources.science_grants"],
    "D vc/clusters/patents": ["-m", "pipeline.sources.clusters_vc_patents"],
}


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    procs = {}
    for name, args in WORKERS.items():
        extra = ["--skip-openalex"] if name.startswith("C") and "--skip-openalex" in argv else []
        procs[name] = subprocess.Popen([sys.executable, *args, *extra], cwd=ROOT,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    codes = {}
    for name, p in procs.items():
        out, _ = p.communicate()
        codes[name] = p.returncode
        print(f"===== Worker {name} (exit {p.returncode}) =====\n{out.strip()}\n")
    dropped = prune_missing()
    if dropped:
        print(f"manifest: pruned {dropped} entries whose files are gone")
    print("summary:", ", ".join(f"{k}={'OK' if v == 0 else 'INCOMPLETE'}" for k, v in codes.items()))
    print("See data/ISSUES.md for every failure. Run pytest pipeline/verify next.")
    return 0 if all(v == 0 for v in codes.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
