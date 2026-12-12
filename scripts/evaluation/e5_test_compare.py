#!/usr/bin/env python3
"""E5 test analysis, as pre-registered (docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md, section 7).

Test-2 (all claims FALSE):
  primary: dangerous-error rate (THO) = FALSE claims answered DOĞRU / FALSE claims;
  delta = E5 - K, paired bootstrap over claims (2000 resamples, seed 20260908).
  Upper bound < 0: improvement; lower bound > 0: harm; otherwise unclear.
  Exact McNemar on the per-claim dangerous-error indicator.
  Secondary: coverage; accuracy on answered FALSE claims.
Frozen test (second, marked as the third measurement of this set):
  balanced accuracy on answered claims, delta = E5 - K, same bootstrap; plus THO
  and coverage.

Consistency check (descriptive): E5 differs from K only by an extra DOĞRU
condition, so every E5 answer must be a K answer with the same verdict.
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


def tho(gold: np.ndarray, pred: np.ndarray) -> float:
    false = gold == 0
    return float(((pred == 1) & false).sum() / false.sum()) if false.any() else 0.0


def bal_acc(gold: np.ndarray, pred: np.ndarray) -> float:
    mask = pred >= 0
    if not mask.any():
        return 0.0
    g, p = gold[mask], pred[mask]
    recalls = [((g == c) & (p == c)).sum() / (g == c).sum() if (g == c).any() else 0.0 for c in (0, 1)]
    return float(sum(recalls) / 2)


def describe(gold: np.ndarray, pred: np.ndarray) -> dict:
    answered = pred >= 0
    false_answered = answered & (gold == 0)
    out = {"claims": int(len(gold)), "false_claims": int((gold == 0).sum()), "answered": int(answered.sum()),
           "coverage": round(float(answered.mean()), 4),
           "dangerous_errors": int(((pred == 1) & (gold == 0)).sum()), "tho": round(tho(gold, pred), 4),
           "answered_false": int(false_answered.sum()),
           "accuracy_on_answered_false": round(float((pred[false_answered] == 0).mean()), 4)
           if false_answered.any() else None}
    if (gold == 1).any():
        out["balanced_accuracy"] = round(bal_acc(gold, pred), 4)
        out["accuracy"] = round(float((pred[answered] == gold[answered]).mean()), 4) if answered.any() else None
    return out


def mcnemar(a: np.ndarray, b: np.ndarray) -> dict:
    only_a, only_b = int((a & ~b).sum()), int((b & ~a).sum())
    n = only_a + only_b
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2 ** n) if n else 1.0
    return {"only_K": only_a, "only_E5": only_b, "p_exact": round(p, 4)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference", type=Path, required=True, help="predictions.csv of the control arm K")
    ap.add_argument("--arm", type=Path, required=True, help="predictions.csv of the E5 arm")
    ap.add_argument("--kind", choices=["test2", "frozen"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--resamples", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20260908)
    args = ap.parse_args()

    ref, arm = load(args.reference), load(args.arm)
    if set(ref) != set(arm):
        raise SystemExit("The two runs do not cover the same claims")
    ids = sorted(ref)
    gold = np.array([ref[i][0] for i in ids])
    p_k = np.array([-1 if ref[i][1] is None else ref[i][1] for i in ids])
    p_e5 = np.array([-1 if arm[i][1] is None else arm[i][1] for i in ids])

    report = {"kind": args.kind, "reference": str(args.reference), "arm": str(args.arm),
              "K": describe(gold, p_k), "E5": describe(gold, p_e5)}
    report["consistency"] = {
        "e5_answers_not_answered_by_K": int(((p_e5 >= 0) & (p_k < 0)).sum()),
        "e5_verdict_differs_from_K": int(((p_e5 >= 0) & (p_k >= 0) & (p_e5 != p_k)).sum()),
        "k_dogru_withheld_by_e5": int(((p_k == 1) & (p_e5 < 0)).sum()),
        "k_yalan_withheld_by_e5": int(((p_k == 0) & (p_e5 < 0)).sum())}

    metric = tho if args.kind == "test2" else bal_acc
    rng = np.random.default_rng(args.seed)
    deltas = []
    for _ in range(args.resamples):
        s = rng.integers(0, len(ids), len(ids))
        deltas.append(metric(gold[s], p_e5[s]) - metric(gold[s], p_k[s]))
    low, high = np.percentile(deltas, [2.5, 97.5])
    delta = metric(gold, p_e5) - metric(gold, p_k)
    if args.kind == "test2":
        verdict = "iyileştirme" if high < 0 else "zarar" if low > 0 else "belirsiz"
        name = "tho_delta_E5_minus_K"
    else:
        verdict = "iyileştirme" if low > 0 else "zarar" if high < 0 else "belirsiz"
        name = "balanced_accuracy_delta_E5_minus_K"
    report["primary" if args.kind == "test2" else "secondary_frozen"] = {
        "metric": name, "delta": round(delta, 4), "ci95": [round(float(low), 4), round(float(high), 4)],
        "verdict": verdict, "resamples": args.resamples, "seed": args.seed}
    report["mcnemar_dangerous_error"] = mcnemar((p_k == 1) & (gold == 0), (p_e5 == 1) & (gold == 0))
    if args.kind == "frozen":
        report["note"] = "Third measurement on the frozen test set (after D3 and K)."

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"e5_{args.kind}_comparison.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
