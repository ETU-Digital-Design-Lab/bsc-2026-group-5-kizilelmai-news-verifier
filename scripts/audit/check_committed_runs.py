"""Run the leakage gate on every committed run listed in CLEAN_RUNS.

A run belongs here once it is reported as a clean result. CI fails if any of
them has a hard leakage violation, so a later change to the filters or the
caches cannot silently reintroduce leakage into a reported number.
Runs whose responses or caches are not committed are skipped with a note.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.shared.leakage_gate import run_gate  # noqa: E402

CORPUS = "data/corpus_snapshots/news_only_20261210_v3/corpus.csv"
TEST = "data/external_benchmark/facturk_binary_500.csv"
DEV = "data/external_benchmark/facturk_dev_1000.csv"

# (run directory, claims file, caches)
CLEAN_RUNS = [
    ("results/e34_test/run_K", TEST, ["results/d3_test/web_cache_single.jsonl"]),
    ("results/e34_dev/run_base", DEV, ["results/d3_dev/web_cache_single.jsonl"]),
]


def main() -> int:
    failed = 0
    for run, claims, caches in CLEAN_RUNS:
        needed = [ROOT / run / "responses.jsonl", ROOT / claims, ROOT / CORPUS] + [ROOT / c for c in caches]
        missing = [str(p.relative_to(ROOT)) for p in needed if not p.exists()]
        if missing:
            print(f"SKIP {run}: not committed: {missing}")
            continue
        result = run_gate(ROOT / run / "responses.jsonl", ROOT / claims, ROOT / CORPUS, [ROOT / c for c in caches])
        print(f"{'PASS' if result['passed'] else 'FAIL'} {run}: {result['hard_violations']} hard violations, "
              f"{result['decision_passages']['all']} decision passages")
        failed += not result["passed"]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
