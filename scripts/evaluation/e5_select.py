#!/usr/bin/env python3
"""E5 selection on dev, offline, as pre-registered (docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md).

Input: one dev run (``--development-feature-export``), whose responses hold every
passage's NLI and reranker scores. Policies are re-applied offline.

1. Base policy: K (``--policy``). With ``--reselect-tau`` (step 1, full-text run)
   the K rule is kept and tau is re-chosen: answered >= 50, highest balanced accuracy.
   Step 1 is adopted only if, against K on the headline-only base run
   (``--k-reference``, that run's e5_selection.json): answered rises by >= 20%,
   balanced accuracy is at most 0.02 lower, and this run passed the leakage gate.
2. Step 2 (asymmetric abstention): candidates A1(t), A2, A3. Selection: lowest
   dangerous-error count (FALSE claims answered DOĞRU) with balanced accuracy
   >= base - 0.02 and answered >= 40; ties: more answered. Adopted if the
   dangerous-error count drops by >= 3.
3. Step 4 (calibration): logistic regression (L2, C=1) on CALIBRATION_FEATURES
   over the answered decisions of the policy so far; leave-one-out AUROC with a
   bootstrap CI (2000, seed 20260908). Adopted if AUROC >= 0.60 and the lower
   bound > 0.50; then the threshold is chosen on dev (answered >= 40, highest
   balanced accuracy).

Writes ``e5_selection.json`` and ``policy_E5.json``.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1].parent
sys.path.insert(0, str(ROOT))

from src.ai_core.layers.k5_decision import (  # noqa: E402
    CALIBRATION_FEATURES, aggregate_evidence, calibration_features, make_evidence_decision, PolicyConfig)

SEED = 20260908
A1_GRID = (0.7, 0.8, 0.9, 0.95)


def load_rows(run: Path, claims: Path, caches: list, corpus: Path) -> list:
    csv.field_size_limit(10 ** 9)
    gold = {r["benchmark_id"]: int(r["gold_label"]) for r in csv.DictReader(open(claims, encoding="utf-8-sig"))}
    # Run logs keep no passage text; it comes from the caches and the corpus.
    publisher, text = {}, {}
    for path in caches:
        for line in open(path, encoding="utf-8"):
            if line.strip():
                for e in json.loads(line).get("evidence") or []:
                    publisher[str(e["id"])] = e.get("publisher") or ""
                    text[str(e["id"])] = e.get("text") or ""
    for r in csv.DictReader(open(corpus, encoding="utf-8-sig")):
        publisher[str(r["id"])] = r.get("publisher") or ""
        text[str(r["id"])] = r.get("text") or ""
    rows = []
    for line in open(run / "responses.jsonl", encoding="utf-8"):
        entry = json.loads(line)
        signals = (entry["response"].get("decision") or {}).get("evidence_signals") or []
        passages = [dict(s, nli_probs=s["nli_probs_raw"],
                         publisher=s.get("publisher") or publisher.get(str(s["source_id"]), ""),
                         text=s.get("text") or text.get(str(s["source_id"]), "")) for s in signals]
        missing = [s["source_id"] for s in passages if not s["text"]]
        if missing:
            raise SystemExit(f"No text for passages {missing[:5]}: pass every cache with --cache")
        rows.append({"claim_id": entry["claim_id"], "gold": gold[entry["claim_id"]], "passages": passages})
    return rows


def decide(rows: list, policy: dict) -> list:
    out = []
    for row in rows:
        d = make_evidence_decision(row["passages"], policy=policy) if row["passages"] else {"status": "RET"}
        out.append(None if d["status"] == "RET" else int(d["status"] == "ONAY"))
    return out


def metrics(rows: list, preds: list) -> dict:
    answered = [(r["gold"], p) for r, p in zip(rows, preds) if p is not None]
    rec = []
    for c in (0, 1):
        n = sum(1 for g, _ in answered if g == c)
        rec.append(sum(1 for g, p in answered if g == c and p == c) / n if n else 0.0)
    return {"answered": len(answered), "accuracy": round(sum(g == p for g, p in answered) / max(1, len(answered)), 4),
            "balanced_accuracy": round(sum(rec) / 2, 4), "recall_false": round(rec[0], 4),
            "dangerous_errors": sum(1 for g, p in answered if g == 0 and p == 1),
            "false_claims_total": sum(1 for r in rows if r["gold"] == 0)}


def reselect_tau(rows: list, policy: dict) -> tuple:
    taus = sorted({max(float(p.get("sig_rerank", 0)) for p in r["passages"][:policy.get("top_k", 3)])
                   for r in rows if r["passages"]})
    best = None
    for tau in taus:
        m = metrics(rows, decide(rows, dict(policy, min_top_rerank=tau)))
        if m["answered"] >= 50 and (best is None or m["balanced_accuracy"] > best[1]["balanced_accuracy"]):
            best = (tau, m)
    return best


def auroc(y: np.ndarray, s: np.ndarray) -> float:
    pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum())
                 / (len(pos) * len(neg)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--policy", type=Path, required=True, help="policy_K.json")
    ap.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    ap.add_argument("--cache", type=Path, action="append", default=[])
    ap.add_argument("--corpus", type=Path, default=ROOT / "data/corpus_snapshots/news_only_20261210_v3/corpus.csv")
    ap.add_argument("--reselect-tau", action="store_true")
    ap.add_argument("--k-reference", type=Path,
                    help="e5_selection.json of the headline-only base run; required with --reselect-tau")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.reselect_tau and not args.k_reference:
        ap.error("--reselect-tau needs --k-reference")

    rows = load_rows(args.run, args.claims, args.cache, args.corpus)
    base = dict(json.loads(args.policy.read_text(encoding="utf-8"))["policy"])
    report = {"run": str(args.run), "base_policy_file": str(args.policy)}
    report["K_on_this_run"] = metrics(rows, decide(rows, base))
    if args.reselect_tau:
        tau, m = reselect_tau(rows, base)
        base["min_top_rerank"] = tau
        report["step1_tau"] = {"tau": tau, **m}
        k_ref = json.loads(args.k_reference.read_text(encoding="utf-8"))["K_on_this_run"]
        gate_file = args.run / "leakage_gate.json"
        gate_passed = bool(gate_file.exists() and json.loads(gate_file.read_text(encoding="utf-8"))["passed"])
        checks = {"answered_up_20pct": m["answered"] >= 1.2 * k_ref["answered"],
                  "balanced_accuracy_within_0.02": m["balanced_accuracy"] >= k_ref["balanced_accuracy"] - 0.02,
                  "leakage_gate_passed": gate_passed}
        report["step1"] = {"k_reference_file": str(args.k_reference), "K_reference": k_ref,
                           "answered_change_pct": round(100 * (m["answered"] / k_ref["answered"] - 1), 1),
                           "checks": checks, "adopted": all(checks.values())}
    base_m = metrics(rows, decide(rows, base))
    report["base"] = base_m

    # Step 2
    candidates = [(f"A1({t})", {"approve_min_entailment": t}) for t in A1_GRID]
    candidates += [("A2", {"approve_min_publishers": 2}), ("A3", {"approve_block_question_headline": True})]
    step2 = []
    for name, extra in candidates:
        m = metrics(rows, decide(rows, dict(base, **extra)))
        eligible = m["answered"] >= 40 and m["balanced_accuracy"] >= base_m["balanced_accuracy"] - 0.02
        step2.append({"candidate": name, "params": extra, "eligible": eligible, **m})
    eligible = [c for c in step2 if c["eligible"]]
    chosen = min(eligible, key=lambda c: (c["dangerous_errors"], -c["answered"])) if eligible else None
    adopted2 = bool(chosen) and base_m["dangerous_errors"] - chosen["dangerous_errors"] >= 3
    report["step2"] = {"candidates": step2, "chosen": chosen and chosen["candidate"], "adopted": adopted2}
    policy = dict(base, **(chosen["params"] if adopted2 else {}))

    # Step 4
    from sklearn.linear_model import LogisticRegression

    feats, correct = [], []
    for row, pred in zip(rows, decide(rows, policy)):
        if pred is None:
            continue
        cfg = PolicyConfig.from_mapping(policy)
        top = row["passages"][:cfg.top_k]
        scores = aggregate_evidence(top, attribution_guard=cfg.attribution_guard)
        feats.append(calibration_features(top, scores))
        correct.append(int(pred == row["gold"]))
    X, y = np.array(feats, dtype=float), np.array(correct)
    loo = np.zeros(len(y))
    for i in range(len(y)):
        mask = np.arange(len(y)) != i
        if len(set(y[mask])) < 2:
            loo[i] = y[mask].mean()
            continue
        model = LogisticRegression(C=1.0, max_iter=2000).fit(X[mask], y[mask])
        loo[i] = model.predict_proba(X[i:i + 1])[0, 1]
    point = auroc(y, loo)
    rng = np.random.default_rng(SEED)
    boots = [auroc(y[idx], loo[idx]) for idx in (rng.integers(0, len(y), len(y)) for _ in range(2000))]
    low, high = np.nanpercentile(boots, [2.5, 97.5])
    adopted4 = point >= 0.60 and low > 0.50
    bins = np.linspace(0, 1, 6)
    diagram = [{"bin": f"{bins[b]:.1f}-{bins[b + 1]:.1f}", "n": int(((loo >= bins[b]) & (loo < bins[b + 1] + (b == 4))).sum()),
                "mean_predicted": float(loo[(loo >= bins[b]) & (loo < bins[b + 1] + (b == 4))].mean())
                if ((loo >= bins[b]) & (loo < bins[b + 1] + (b == 4))).any() else None,
                "observed_correct": float(y[(loo >= bins[b]) & (loo < bins[b + 1] + (b == 4))].mean())
                if ((loo >= bins[b]) & (loo < bins[b + 1] + (b == 4))).any() else None} for b in range(5)]
    step4 = {"n_decisions": int(len(y)), "n_correct": int(y.sum()), "features": list(CALIBRATION_FEATURES),
             "loo_auroc": round(point, 4), "ci95": [round(float(low), 4), round(float(high), 4)],
             "reliability_loo": diagram, "adopted": bool(adopted4)}
    rerank_auroc = auroc(y, X[:, 3])
    step4["top_rerank_auroc_same_decisions"] = round(rerank_auroc, 4)
    if adopted4:
        model = LogisticRegression(C=1.0, max_iter=2000).fit(X, y)
        cal = {"coef": [float(c) for c in model.coef_[0]], "intercept": float(model.intercept_[0])}
        best = None
        for t in sorted(set(np.round(model.predict_proba(X)[:, 1], 6))):
            m = metrics(rows, decide(rows, dict(policy, calibration=dict(cal, threshold=float(t)))))
            if m["answered"] >= 40 and (best is None or m["balanced_accuracy"] > best[1]["balanced_accuracy"]):
                best = (float(t), m)
        if best:
            policy["calibration"] = dict(cal, threshold=best[0])
            step4["threshold"] = best[0]
            step4["with_threshold"] = best[1]
    report["step4"] = step4
    report["E5"] = metrics(rows, decide(rows, policy))
    adopted1 = bool(report.get("step1", {}).get("adopted"))
    report["any_step_adopted"] = bool(adopted1 or adopted2 or step4["adopted"])
    if args.reselect_tau and not adopted1:
        report["note"] = ("Step 1 not adopted: policy_E5.json here is for reference only; "
                          "the final policy comes from the headline-only base run.")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "e5_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "policy_E5.json").write_text(json.dumps({
        "selection_split": "held_out_development", "selection_file": str(args.out / "e5_selection.json"),
        "development_point": report["E5"], "policy": policy}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in report if k not in ("step2",)}, ensure_ascii=False, indent=1)[:3000])
    for c in step2:
        print(c["candidate"], c["answered"], c["balanced_accuracy"], c["dangerous_errors"], c["eligible"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
