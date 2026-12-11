"""Pass/fail leakage gate for one finished evaluation run.

Checks every passage that reached the decision layer (``evidence_signals`` in
``responses.jsonl``) against the hard leakage channels in
``src/shared/leakage_gate.py``. Exits 1 if any hard violation is found.

Usage:
    python scripts/audit/leakage_gate.py --run results/e34_test/run_K \
        --claims data/external_benchmark/facturk_binary_500.csv \
        --corpus data/corpus_snapshots/news_only_20261210_v3/corpus.csv

Cache files default to the ``web.cache`` and ``web.extra_cache`` entries of the
run manifest; pass ``--cache`` (repeatable) to override.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.shared.leakage_gate import run_gate  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--cache", type=Path, action="append")
    parser.add_argument("--out", type=Path, help="Default: <run>/leakage_gate.json")
    args = parser.parse_args()
    caches = args.cache
    if caches is None:
        web = json.loads((args.run / "run_manifest.json").read_text(encoding="utf-8"))["config"].get("web") or {}
        caches = [Path(p) for p in (web.get("cache"), web.get("extra_cache"), web.get("fulltext_cache")) if p]
    result = run_gate(args.run / "responses.jsonl", args.claims, args.corpus, caches)
    out = args.out or args.run / "leakage_gate.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("passed", "hard_violations", "decision_passages")}))
    print(json.dumps(result["counts"]))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
