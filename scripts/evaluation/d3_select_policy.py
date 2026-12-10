#!/usr/bin/env python3
"""D3: choose the abstention rule on the development set, offline.

Implements docs/preregistration/2026-12-10_D3_gelistirme_protokolu.md, sections 3-4.
Input: one or more development runs made with the permissive policy (all K5
thresholds off), whose responses.jsonl carry per-passage evidence signals.
For each run and each of four variants (hypothesis raw/core x attribution
guard off/on) the decisions are recomputed with the real K5 code, the claims
are ranked by the top reranker probability, and the operating point is chosen
by the pre-registered rule. The chosen policy is written in the format that
evaluate_facturk_pipeline.py --decision-policy accepts.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.ai_core.layers.k5_decision import make_evidence_decision  # noqa: E402

OPEN = {"min_evidence_strength": 0.0, "min_nli_probability": 0.0, "min_nli_margin": 0.0,
        "max_risk": 1.0, "top_k": 3, "min_top_rerank": 0.0, "require_non_neutral_argmax": True}
VARIANTS = [  # order = fewest components first (tie-break, protocol section 4.2)
    {"strip_claim_framing": False, "attribution_guard": False},
    {"strip_claim_framing": True, "attribution_guard": False},
    {"strip_claim_framing": False, "attribution_guard": True},
    {"strip_claim_framing": True, "attribution_guard": True},
]
MIN_ANSWERED = 50
TARGET_BALANCED_ACCURACY = 0.70


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_run(run_dir: Path, claims: dict) -> list:
    """Per claim: gold label and the logged evidence signals (empty if none)."""
    rows = []
    with (run_dir / "responses.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            entry = json.loads(line)
            signals = ((entry["response"].get("decision") or {}).get("evidence_signals")) or []
            rows.append({"claim_id": entry["claim_id"], "gold": claims[entry["claim_id"]], "signals": signals})
    return rows


def decide(signals: list, variant: dict) -> tuple:
    """(status, top_sig_rerank) with the open policy plus the variant flags."""
    if not signals:
        return "RET", 0.0
    key = "nli_probs_core" if variant["strip_claim_framing"] else "nli_probs_raw"
    rows = [dict(s, nli_probs=s[key]) for s in signals]
    decision = make_evidence_decision(rows, policy={**OPEN, **variant})
    return decision["status"], float(decision["evidence"]["top_sig_rerank"])


def metrics(points: list) -> dict:
    """points: (gold 0/1, predicted 0/1). Missing class recall counts as 0 (conservative)."""
    n = len(points)
    recalls, f1s = [], []
    for label in (0, 1):
        gold_l = [p for p in points if p[0] == label]
        pred_l = [p for p in points if p[1] == label]
        tp = sum(1 for g, p in points if g == label and p == label)
        recall = tp / len(gold_l) if gold_l else 0.0
        precision = tp / len(pred_l) if pred_l else 0.0
        recalls.append(recall)
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return {"n_answered": n, "accuracy": sum(g == p for g, p in points) / n if n else 0.0,
            "balanced_accuracy": sum(recalls) / 2, "macro_f1": sum(f1s) / 2,
            "recall_false": recalls[0], "recall_true": recalls[1],
            "answered_true": sum(1 for g, _ in points if g == 1),
            "answered_false": sum(1 for g, _ in points if g == 0)}


def curve(rows: list, variant: dict) -> list:
    decided = []
    for row in rows:
        status, score = decide(row["signals"], variant)
        if status in {"ONAY", "RED"}:
            decided.append((score, row["gold"], 1 if status == "ONAY" else 0))
    decided.sort(key=lambda x: -x[0])
    points, out = [], []
    for i, (score, gold, pred) in enumerate(decided):
        points.append((gold, pred))
        # A threshold is only valid at the last claim with this score.
        if i + 1 < len(decided) and decided[i + 1][0] == score:
            continue
        out.append({"tau": score, "coverage": len(points) / len(rows), **metrics(points)})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    parser.add_argument("--run", action="append", required=True, metavar="NAME=DIR",
                        help="Development run, e.g. single=results/d3_dev/run_single")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        claims = {r["benchmark_id"]: int(r["gold_label"]) for r in csv.DictReader(handle)}
    args.out.mkdir(parents=True, exist_ok=True)

    candidates = []
    with (args.out / "risk_coverage_curves.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = None
        for spec in args.run:
            name, directory = spec.split("=", 1)
            rows = load_run(Path(directory), claims)
            if len(rows) != len(claims):
                raise SystemExit(f"{name}: {len(rows)} responses for {len(claims)} claims")
            for order, variant in enumerate(VARIANTS):
                points = curve(rows, variant)
                label = f"{name}|core={int(variant['strip_claim_framing'])}|guard={int(variant['attribution_guard'])}"
                for point in points:
                    record = {"candidate": label, **{k: round(v, 6) if isinstance(v, float) else v
                                                     for k, v in point.items()}}
                    if writer is None:
                        writer = csv.DictWriter(handle, fieldnames=list(record))
                        writer.writeheader()
                    writer.writerow(record)
                eligible = [p for p in points if p["n_answered"] >= MIN_ANSWERED]
                meeting = [p for p in eligible if p["balanced_accuracy"] >= TARGET_BALANCED_ACCURACY]
                candidates.append({
                    "candidate": label, "run": name, "run_dir": directory, "variant": variant,
                    "component_order": (args.run.index(spec), order),
                    "n_with_direction": points[-1]["n_answered"] if points else 0,
                    "best_meeting_target": max(meeting, key=lambda p: p["n_answered"]) if meeting else None,
                    "best_balanced_eligible": max(eligible, key=lambda p: (p["balanced_accuracy"], p["n_answered"]))
                    if eligible else None,
                })

    meeting = [c for c in candidates if c["best_meeting_target"]]
    if meeting:
        chosen = max(meeting, key=lambda c: (c["best_meeting_target"]["n_answered"],
                                             [-v for v in c["component_order"]]))
        point, outcome = chosen["best_meeting_target"], "target_met"
    else:
        eligible = [c for c in candidates if c["best_balanced_eligible"]]
        if not eligible:
            outcome, chosen, point = "no_candidate_with_50_answered", None, None
        else:
            chosen = max(eligible, key=lambda c: (c["best_balanced_eligible"]["balanced_accuracy"],
                                                  c["best_balanced_eligible"]["n_answered"],
                                                  [-v for v in c["component_order"]]))
            point, outcome = chosen["best_balanced_eligible"], "target_not_met"

    summary = {
        "protocol": "docs/preregistration/2026-12-10_D3_gelistirme_protokolu.md",
        "claims_file": rel(args.claims),
        "claims_sha256": sha256(args.claims),
        "min_answered": MIN_ANSWERED, "target_balanced_accuracy": TARGET_BALANCED_ACCURACY,
        "outcome": outcome, "candidates": candidates,
        "chosen": None if chosen is None else {"candidate": chosen["candidate"], "point": point},
    }
    (args.out / "d3_selection.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    if chosen is not None:
        policy = {**OPEN, **chosen["variant"], "min_top_rerank": point["tau"]}
        document = {"selection_split": "held_out_development",
                    "selection_file": rel(args.out / "d3_selection.json"),
                    "web_multi_query": chosen["run"] == "multi",
                    "development_point": point, "policy": policy}
        (args.out / "policy.json").write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    for c in candidates:
        best = c["best_meeting_target"] or c["best_balanced_eligible"] or {}
        print(f"{c['candidate']:<28} directed={c['n_with_direction']:>4} "
              f"n={best.get('n_answered', 0):>4} bal_acc={best.get('balanced_accuracy', 0):.3f} "
              f"tau={best.get('tau', 0):.4f} target={'yes' if c['best_meeting_target'] else 'no'}")
    print("OUTCOME:", outcome, "CHOSEN:", summary["chosen"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
