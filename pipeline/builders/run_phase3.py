"""Run every Phase 3 builder in order (no network).

    normalize_boundaries -> hexgrid -> grants -> stage_inputs -> fsa_weights -> patents -> regpat -> federal_funding
    -> metrics -> score_pipeline -> findings -> emit (+ validator) -> preservation -> chat_corpus

fsa_weights needs dissemination-block populations and points: the Geographic Attribute File and the block
boundary file registered by pipeline.sources.census_files, or else pipeline.sources.population_points
(ArcGIS, network). Without either, fsa_weights, patents and federal_funding are skipped and their metrics
stay "blocked". regpat also needs the OECD REGPAT archives (pipeline.sources.oecd_files) and a 7z
reader; its first run streams about 4 GB of text, later runs read a cache.

Usage:  .venv\\Scripts\\python -m pipeline.builders.run_phase3
The OpenAlex CMA/ER distinct-works source (pipeline.sources.openalex_cma) needs
the network and an API key; run it separately when its inputs change.
"""
import os
import sys

from pipeline.builders import (chat_corpus, emit, federal_funding, findings, fsa_fallback, fsa_weights, grants, hexgrid, metrics, patents,
                               preservation, regpat, score_pipeline, stage_inputs)
from pipeline.sources import normalize_boundaries


def block_points_present() -> bool:
    return fsa_weights.gaf_present() or fsa_weights.arcgis_present()


# (name, function, runs only when) - None means always.
STEPS = [("normalize_boundaries", normalize_boundaries.main, None), ("hexgrid", hexgrid.main, None),
         ("grants", grants.main, None), ("stage_inputs", stage_inputs.main, None),
         ("fsa_weights", fsa_weights.main, block_points_present),
         ("fsa_fallback", fsa_fallback.main, block_points_present),
         ("patents", patents.main, block_points_present),
         ("regpat", regpat.main, block_points_present),
         ("federal_funding", federal_funding.main, block_points_present),
         ("metrics", metrics.main, None), ("score_pipeline", score_pipeline.main, None),
         ("findings", findings.main, None), ("emit", emit.main, None), ("preservation", preservation.main, None),
         ("chat_corpus", chat_corpus.main, None)]


def main() -> int:
    for name, fn, when in STEPS:
        if when is not None and not when():
            print(f"== {name}: skipped (dissemination-block points not downloaded; metrics stay blocked)")
            continue
        print(f"== {name}")
        code = fn()
        if code:
            print(f"!! {name} failed with exit code {code}")
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
