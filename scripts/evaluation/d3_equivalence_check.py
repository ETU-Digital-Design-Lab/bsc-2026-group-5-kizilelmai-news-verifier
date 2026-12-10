#!/usr/bin/env python3
"""D3 protocol section 5: the engine must reproduce the offline policy decisions.

Compares, claim by claim, the verdicts of an engine run made with the chosen
policy against the decisions recomputed offline (d3_select_policy.decide plus
the tau gate) from the open-policy development run that the policy was
selected on.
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

from d3_select_policy import decide, load_run  # noqa: E402

VERDICT = {"ONAY": "DOĞRU", "RED": "YALAN"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--open-run", type=Path, required=True)
    parser.add_argument("--engine-run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        claims = {r["benchmark_id"]: int(r["gold_label"]) for r in csv.DictReader(handle)}
    policy = json.loads(args.policy.read_text(encoding="utf-8"))["policy"]
    variant = {k: policy[k] for k in ("strip_claim_framing", "attribution_guard")}
    tau = policy["min_top_rerank"]

    offline = {}
    for row in load_run(args.open_run, claims):
        status, score = decide(row["signals"], variant)
        offline[row["claim_id"]] = VERDICT.get(status, "YETERSİZ VERİ") if score >= tau or status == "RET" else "YETERSİZ VERİ"
    with (args.engine_run / "predictions.csv").open(encoding="utf-8", newline="") as handle:
        engine = {r["claim_id"]: r["final_verdict"] for r in csv.DictReader(handle)}

    differences = [{"claim_id": cid, "offline": offline.get(cid), "engine": verdict}
                   for cid, verdict in engine.items() if offline.get(cid) != verdict]
    summary = {"policy": str(args.policy), "open_run": str(args.open_run), "engine_run": str(args.engine_run),
               "claims_compared": len(engine), "differences": len(differences),
               "engine_answered": sum(v != "YETERSİZ VERİ" for v in engine.values()),
               "offline_answered": sum(v != "YETERSİZ VERİ" for v in offline.values()),
               "difference_rows": differences}
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print({k: v for k, v in summary.items() if k != "difference_rows"})
    return 0 if not differences and len(engine) == len(claims) else 1


if __name__ == "__main__":
    raise SystemExit(main())
