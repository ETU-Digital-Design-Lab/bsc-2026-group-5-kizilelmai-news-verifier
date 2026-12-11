#!/usr/bin/env python3
"""E3: measure each additional evidence source alone on the development set.

Implements docs/preregistration/2026-12-11_E3_E4_on_kayit.md, section 3.
Each source run is the corrected dev base run plus one source. Decisions are
recomputed offline from the logged signals with the control policy K (fixed
threshold), exactly as for the base run, so every difference comes from the
source. Descriptive only: no source is selected, no test claim is used.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))

from d3_select_policy import metrics, rel  # noqa: E402
from src.ai_core.engine.text_heuristics import split_numbers_letters  # noqa: E402
from src.ai_core.layers.k2_extra_sources import ExtraSourceRetriever  # noqa: E402
from src.ai_core.layers.k5_decision import make_evidence_decision  # noqa: E402


def decisions(run_dir: Path, policy: dict, gold: dict, source: str | None) -> dict:
    out = {}
    with (run_dir / "responses.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            entry = json.loads(line)
            signals = (entry["response"].get("decision") or {}).get("evidence_signals") or []
            status, first_from_source = "RET", False
            if signals:
                rows = [dict(s, nli_probs=s["nli_probs_raw"]) for s in signals]
                status = make_evidence_decision(rows, policy=policy)["status"]
                first_from_source = bool(source) and str(signals[0]["source_id"]).startswith(f"{source}_")
            out[entry["claim_id"]] = {
                "status": status, "gold": gold[entry["claim_id"]],
                "source_in_top3": bool(source) and any(str(s["source_id"]).startswith(f"{source}_") for s in signals),
                "source_first": first_from_source}
    return out


def summarise(result: dict, n_claims: int) -> dict:
    answered = [(r["gold"], 1 if r["status"] == "ONAY" else 0) for r in result.values() if r["status"] in {"ONAY", "RED"}]
    m = metrics(answered)
    return {"answered": m["n_answered"], "coverage": round(m["n_answered"] / n_claims, 4),
            "accuracy": round(m["accuracy"], 4), "balanced_accuracy": round(m["balanced_accuracy"], 4),
            "recall_false": round(m["recall_false"], 4), "answered_false": m["answered_false"],
            "answered_true": m["answered_true"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True, help="policy_K.json from e4_select_policy.py")
    parser.add_argument("--source-run", action="append", default=[], metavar="SOURCE=RUN_DIR=CACHE")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        claims = list(csv.DictReader(handle))
    gold = {c["benchmark_id"]: int(c["gold_label"]) for c in claims}
    policy = json.loads(args.policy.read_text(encoding="utf-8"))["policy"]
    base = decisions(args.base, policy, gold, None)
    report = {"protocol": "docs/preregistration/2026-12-11_E3_E4_on_kayit.md", "policy": rel(args.policy),
              "base_run": rel(args.base), "base": summarise(base, len(claims)), "sources": {}}
    for spec in args.source_run:
        source, run_dir, cache = spec.split("=", 2)
        retriever = ExtraSourceRetriever(source, cache_path=cache, cache_mode="replay")
        returned = 0
        for claim in claims:
            hit = retriever._cache.get(retriever.cache_key(split_numbers_letters(claim["claim"]),
                                                           claim["date_published"] or None))
            returned += bool(hit)
        result = decisions(Path(run_dir), policy, gold, source)
        summary = summarise(result, len(claims))
        answered = {k for k, r in result.items() if r["status"] in {"ONAY", "RED"}}
        base_answered = {k for k, r in base.items() if r["status"] in {"ONAY", "RED"}}
        new = answered - base_answered
        new_correct = sum((result[k]["status"] == "ONAY") == (result[k]["gold"] == 1) for k in new)
        report["sources"][source] = {
            "run": rel(Path(run_dir)), "cache": cache,
            "claims_source_returned_evidence": returned,
            "claims_source_in_decision_top3": sum(r["source_in_top3"] for r in result.values()),
            **summary,
            "coverage_change_vs_base": round(summary["coverage"] - report["base"]["coverage"], 4),
            "answered_with_source_passage_first": sum(result[k]["source_first"] for k in answered),
            "newly_answered": len(new), "newly_answered_correct": new_correct,
            "no_longer_answered": len(base_answered - answered),
            "verdict_changed": sum(base[k]["status"] != result[k]["status"] for k in answered & base_answered),
        }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "e3_sources.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
