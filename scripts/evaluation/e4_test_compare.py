#!/usr/bin/env python3
"""E4 test analysis, as pre-registered (docs/preregistration/2026-12-11_E3_E4_on_kayit.md, section 5).

Primary: balanced accuracy on answered claims, delta = arm - reference, paired
bootstrap over the claims (2000 resamples, seed 20260908); in every resample
the answered set of each arm is recomputed. Secondary: FALSE recall, coverage,
accuracy, macro-F1, exact McNemar on claims both arms answered.
"""

from __future__ import annotations

import argparse
import csv
import json
from math import comb
from pathlib import Path

import numpy as np

VERDICTS = {"DOĞRU": 1, "YALAN": 0}


def load(path: Path) -> dict:
    with path.open(encoding="utf-8", newline="") as handle:
        return {r["claim_id"]: (VERDICTS[r["gold_verdict"]], VERDICTS.get(r["final_verdict"]))
                for r in csv.DictReader(handle)}


def scores(pairs: list) -> dict:
    answered = [(g, p) for g, p in pairs if p is not None]
    out = {"answered": len(answered), "coverage": len(answered) / len(pairs) if pairs else 0.0}
    recalls, f1s = [], []
    for label in (0, 1):
        tp = sum(1 for g, p in answered if g == label and p == label)
        n_gold = sum(1 for g, _ in answered if g == label)
        n_pred = sum(1 for _, p in answered if p == label)
        recall = tp / n_gold if n_gold else 0.0
        precision = tp / n_pred if n_pred else 0.0
        recalls.append(recall)
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
        out[f"{'false' if label == 0 else 'true'}_caught"] = f"{tp}/{n_gold}"
    out.update(accuracy=sum(g == p for g, p in answered) / len(answered) if answered else 0.0,
               balanced_accuracy=sum(recalls) / 2, macro_f1=sum(f1s) / 2, recall_false=recalls[0])
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in out.items()}


def bal_acc(gold: np.ndarray, pred: np.ndarray) -> float:
    mask = pred >= 0
    if not mask.any():
        return 0.0
    g, p = gold[mask], pred[mask]
    recalls = [((g == c) & (p == c)).sum() / (g == c).sum() if (g == c).any() else 0.0 for c in (0, 1)]
    return float(sum(recalls) / 2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", type=Path, required=True, help="predictions.csv of the control arm K")
    parser.add_argument("--arm", type=Path, help="predictions.csv of the E4 arm (if run)")
    parser.add_argument("--d3", type=Path, help="predictions.csv of the recorded D3 test run (descriptive)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resamples", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20260908)
    args = parser.parse_args()

    ref = load(args.reference)
    ids = sorted(ref)
    report = {"K": scores([ref[i] for i in ids])}
    if args.d3:
        d3 = load(args.d3)
        report["D3_recorded"] = scores([d3[i] for i in ids])
        report["D3_vs_K"] = {"both_answered": sum(d3[i][1] is not None and ref[i][1] is not None for i in ids),
                             "only_D3": sum(d3[i][1] is not None and ref[i][1] is None for i in ids),
                             "only_K": sum(d3[i][1] is None and ref[i][1] is not None for i in ids)}
    if args.arm:
        arm = load(args.arm)
        report["E4"] = scores([arm[i] for i in ids])
        gold = np.array([ref[i][0] for i in ids])
        p_ref = np.array([-1 if ref[i][1] is None else ref[i][1] for i in ids])
        p_arm = np.array([-1 if arm[i][1] is None else arm[i][1] for i in ids])
        rng = np.random.default_rng(args.seed)
        deltas = []
        for _ in range(args.resamples):
            sample = rng.integers(0, len(ids), len(ids))
            deltas.append(bal_acc(gold[sample], p_arm[sample]) - bal_acc(gold[sample], p_ref[sample]))
        low, high = np.percentile(deltas, [2.5, 97.5])
        delta = bal_acc(gold, p_arm) - bal_acc(gold, p_ref)
        verdict = "iyileştirme" if low > 0 else "zarar" if high < 0 else "belirsiz"
        both = [i for i in ids if ref[i][1] is not None and arm[i][1] is not None]
        only_arm = sum(arm[i][1] == arm[i][0] and ref[i][1] != ref[i][0] for i in both)
        only_ref = sum(ref[i][1] == ref[i][0] and arm[i][1] != arm[i][0] for i in both)
        n = only_arm + only_ref
        p_value = min(1.0, 2 * sum(comb(n, k) for k in range(min(only_arm, only_ref) + 1)) / 2 ** n) if n else 1.0
        report["primary"] = {"metric": "balanced_accuracy_on_answered", "delta_E4_minus_K": round(delta, 4),
                             "ci95": [round(float(low), 4), round(float(high), 4)], "verdict": verdict,
                             "resamples": args.resamples, "seed": args.seed}
        report["mcnemar"] = {"both_answered": len(both), "only_E4_correct": only_arm, "only_K_correct": only_ref,
                             "p_exact": round(p_value, 4)}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "e4_test_comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
