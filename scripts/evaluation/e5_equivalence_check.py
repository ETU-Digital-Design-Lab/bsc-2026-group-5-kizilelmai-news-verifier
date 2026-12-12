#!/usr/bin/env python3
"""E5 pre-registration section 7: the engine must reproduce the offline E5 decisions on dev.

Compares, claim by claim, the verdicts of an engine run made with policy_E5.json
(``--decision-policy``) against the decisions recomputed offline by
e5_select.decide from the open-policy development run the policy was selected
on. The pre-registered bar is agreement >= 99%.

Usage:
    python scripts/evaluation/e5_equivalence_check.py \
        --policy results/e5_dev/selection_base/policy_E5.json \
        --open-run results/e34_dev/run_base --engine-run results/e5_dev/run_E5_engine \
        --cache results/d3_dev/web_cache_single.jsonl --out results/e5_dev/e5_equivalence.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))

from e5_select import decide, load_rows, metrics  # noqa: E402

VERDICT = {None: "YETERSİZ VERİ", 1: "DOĞRU", 0: "YALAN"}
LABEL = {"DOĞRU": 1, "YALAN": 0}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--policy", type=Path, required=True)
    ap.add_argument("--open-run", type=Path, required=True)
    ap.add_argument("--engine-run", type=Path, required=True)
    ap.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    ap.add_argument("--cache", type=Path, action="append", default=[])
    ap.add_argument("--corpus", type=Path, default=ROOT / "data/corpus_snapshots/news_only_20261210_v3/corpus.csv")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    policy = json.loads(args.policy.read_text(encoding="utf-8"))["policy"]
    rows = load_rows(args.open_run, args.claims, args.cache, args.corpus)
    offline = {r["claim_id"]: VERDICT[p] for r, p in zip(rows, decide(rows, policy))}
    with (args.engine_run / "predictions.csv").open(encoding="utf-8", newline="") as handle:
        engine = {r["claim_id"]: r["final_verdict"] for r in csv.DictReader(handle)}

    differences = [{"claim_id": cid, "offline": offline.get(cid), "engine": verdict}
                   for cid, verdict in engine.items() if offline.get(cid) != verdict]
    agreement = 1 - len(differences) / max(1, len(engine))
    by_id = {r["claim_id"]: r for r in rows}
    engine_rows = [by_id[cid] for cid in engine if cid in by_id]
    summary = {"policy": str(args.policy), "open_run": str(args.open_run), "engine_run": str(args.engine_run),
               "claims_compared": len(engine), "differences": len(differences),
               "agreement": round(agreement, 4), "passes_99pct": agreement >= 0.99 and len(engine) == len(rows),
               "offline_metrics": metrics(rows, decide(rows, policy)),
               "engine_metrics": metrics(engine_rows, [LABEL.get(engine[r["claim_id"]]) for r in engine_rows]),
               "difference_rows": differences}
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "difference_rows"}, ensure_ascii=False, indent=1))
    return 0 if summary["passes_99pct"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
