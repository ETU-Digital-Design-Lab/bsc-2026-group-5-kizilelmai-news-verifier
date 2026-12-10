"""Pre-registered comparison for the clean-corpus test run.

See docs/preregistration/2026-12-10_temiz_korpus_on_kayit.md. Reports, on the
same test claims:

* the system: coverage, answered-only accuracy and macro-F1, per-class recall
  and per-class abstention;
* B0 (majority), B1 (claim-only K-6) at full and at the system's coverage
  (its own most confident claims), B2-dense on the given corpus (label of the
  e5 nearest record);
* paired McNemar and paired bootstrap ΔF1 (system − baseline) on the claims the
  system answered;
* optional reference runs (e.g. v17) restricted to the same claims.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.metrics import f1_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluation_common import read_csv, write_json  # noqa: E402

T, F, A = "DOĞRU", "YALAN", "YETERSİZ VERİ"
SEED, RESAMPLES = 20260908, 2000


def macro_f1(truth, pred):
    return float(f1_score(truth, pred, labels=[T, F], average="macro", zero_division=0))


def summary(truth, pred):
    n = len(truth)
    answered = [(t, p) for t, p in zip(truth, pred) if p != A]
    out = {"n": n, "answered": len(answered), "coverage": round(len(answered) / n, 4) if n else 0.0}
    if answered:
        at, ap = zip(*answered)
        out["accuracy_answered"] = round(float(np.mean([a == b for a, b in answered])), 4)
        out["macro_f1_answered"] = round(macro_f1(at, ap), 4)
        out["confusion_answered"] = {g: {p: sum(1 for a, b in answered if a == g and b == p) for p in (T, F)}
                                     for g in (T, F)}
    for label in (T, F):
        idx = [i for i, t in enumerate(truth) if t == label]
        if idx:
            out[f"recall_{label}_answered"] = (round(sum(pred[i] == label for i in idx if pred[i] != A)
                                                     / max(1, sum(pred[i] != A for i in idx)), 4))
            out[f"abstention_{label}"] = round(sum(pred[i] == A for i in idx) / len(idx), 4)
    return out


def mcnemar(truth, a, b):
    only_a = sum(x == t and y != t for t, x, y in zip(truth, a, b))
    only_b = sum(y == t and x != t for t, x, y in zip(truth, a, b))
    n = only_a + only_b
    if n == 0:
        return {"only_system": 0, "only_baseline": 0, "p_exact": 1.0}
    p = float(stats.binomtest(only_a, n, 0.5).pvalue)
    return {"only_system": only_a, "only_baseline": only_b, "p_exact": round(p, 6)}


def paired_delta(truth, a, b):
    rng = np.random.RandomState(SEED)
    truth, a, b = map(np.asarray, (truth, a, b))
    observed = macro_f1(truth, a) - macro_f1(truth, b)
    deltas = []
    for _ in range(RESAMPLES):
        i = rng.randint(0, len(truth), len(truth))
        deltas.append(macro_f1(truth[i], a[i]) - macro_f1(truth[i], b[i]))
    lo, hi = np.percentile(deltas, [2.5, 97.5])
    return {"delta_macro_f1": round(observed, 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", type=Path, required=True, help="predictions.csv of the run")
    ap.add_argument("--nn", type=Path, required=True, help="nearest_neighbors.json of the same run")
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--k6", type=Path, default=Path("results/facturk_baseline_k6/k6_predictions.csv"))
    ap.add_argument("--reference", action="append", default=[], metavar="NAME=PATH",
                    help="Older predictions.csv to restrict to the same claims")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    system = read_csv(args.system)
    ids = [r["claim_id"] for r in system]
    truth = [r["gold_verdict"] for r in system]
    pred = [r["final_verdict"] for r in system]
    answered = [i for i, p in enumerate(pred) if p != A]

    k6 = {r["benchmark_id"]: r for r in read_csv(args.k6)}
    b1 = [T if k6[c]["predicted_label"] == "1" else F for c in ids]
    b1_conf = [max(float(k6[c]["p_label_0"]), float(k6[c]["p_label_1"])) for c in ids]
    order = np.argsort(-np.asarray(b1_conf), kind="stable")[:len(answered)]
    b1_cov = [A] * len(ids)
    for i in order:
        b1_cov[i] = b1[i]

    corpus = {r["id"]: r for r in read_csv(args.corpus)}
    nn = {n["claim_id"]: n for n in json.loads(args.nn.read_text(encoding="utf-8"))["neighbors"]}
    b2 = [T if corpus[str(nn[c]["record_id"])]["label"] == "1" else F for c in ids]
    majority = max((T, F), key=truth.count)
    b0 = [majority] * len(ids)

    report = {"claims": len(ids), "system": summary(truth, pred),
              "baselines": {"B0_majority": summary(truth, b0), "B1_claim_only_full": summary(truth, b1),
                            "B1_claim_only_matched_coverage": summary(truth, b1_cov),
                            "B2_dense_full": summary(truth, b2),
                            "B2_dense_label_distribution": {T: b2.count(T), F: b2.count(F)}},
              "paired_on_system_answered": {}}
    if answered:
        st = [truth[i] for i in answered]
        sp = [pred[i] for i in answered]
        for name, base in (("B1", b1), ("B2_dense", b2), ("B0", b0)):
            bp = [base[i] for i in answered]
            report["paired_on_system_answered"][name] = {
                "baseline_accuracy": round(float(np.mean([a == b for a, b in zip(st, bp)])), 4),
                "baseline_macro_f1": round(macro_f1(st, bp), 4),
                "mcnemar": mcnemar(st, sp, bp), **paired_delta(st, sp, bp)}
    report["references"] = {}
    for item in args.reference:
        name, path = item.split("=", 1)
        ref = {r["claim_id"]: r["final_verdict"] for r in read_csv(path)}
        common = [i for i, c in enumerate(ids) if c in ref]
        report["references"][name] = {"path": path, "claims_in_common": len(common),
                                      **summary([truth[i] for i in common], [ref[ids[i]] for i in common])}
    write_json(args.out, report)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
