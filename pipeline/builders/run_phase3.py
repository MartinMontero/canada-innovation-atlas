"""Run every Phase 3 builder in order (no network).

    normalize_boundaries -> hexgrid -> metrics -> grants (crosswalk, not displayed) -> score_pipeline -> emit (+ validator) -> preservation

Usage:  .venv\\Scripts\\python -m pipeline.builders.run_phase3
The OpenAlex CMA/ER distinct-works source (pipeline.sources.openalex_cma) needs
the network and an API key; run it separately when its inputs change.
"""
import sys

from pipeline.builders import emit, findings, grants, hexgrid, metrics, preservation, score_pipeline
from pipeline.sources import normalize_boundaries

STEPS = [("normalize_boundaries", normalize_boundaries.main), ("hexgrid", hexgrid.main),
         ("metrics", metrics.main), ("grants", grants.main), ("score_pipeline", score_pipeline.main),
         ("findings", findings.main), ("emit", emit.main),
         ("preservation", preservation.main)]


def main() -> int:
    for name, fn in STEPS:
        print(f"== {name}")
        code = fn()
        if code:
            print(f"!! {name} failed with exit code {code}")
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
