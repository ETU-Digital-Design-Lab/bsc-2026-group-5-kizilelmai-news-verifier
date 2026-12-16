"""Per-claim-type analysis of the frozen 500 (team note 5, E5 claim-type labelling).

Written and committed before any claim-type label exists, so that the
analysis cannot be fitted to the labels. Pre-registration:
``docs/preregistration/2026-12-16_iddia_turu_on_kayit.md``.

Inputs
------
* Two blind annotation sheets ``id;iddia metni;tür`` (one per annotator).
* An optional adjudication sheet ``id;tür`` for the claims the two
  annotators disagree on (third person). Without it the analysis stops
  after the agreement step unless the annotators agree on every claim.
* ``categories.json``: the frozen category list (after the pilot).

Outputs (``--out``)
-------------------
* ``agreement.json``: raw agreement, Cohen's kappa, confusion counts.
* ``claim_types.csv``: final type per claim.
* ``per_type.json`` and ``per_type.md``: the tables below.

Measures per type (from existing result files; nothing is re-run)
------------------------------------------------------------------
* Primary: share of claims with at least one accepted evidence passage
  (non-empty ``decision.evidence_signals``) in the corrected run K
  (``results/e34_test/run_K``), with a Wilson 95 % interval. One omnibus
  chi-square test of independence (type x has-evidence).
* Secondary: share of answered claims (coverage) in run K and in the E5
  policy run (``results/e5_test/frozen_E5``).
* Descriptive only: accuracy on answered claims in K and E5. Marked
  "güç yetersiz" when a type has fewer than 10 answers. No accuracy claim is
  drawn from these numbers.
* Baseline: B2-dense (copy the label of the nearest v2 corpus record) accuracy
  per type, the share of claims whose nearest v2 record sits in the
  fact-check archive, and the share with a lexical near copy (>= 0.6) in v2.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN_K = ROOT / "results/e34_test/run_K"
RUN_E5 = ROOT / "results/e5_test/frozen_E5"
B2 = ROOT / "results/d1b_v1/b2_dense_predictions.csv"
V2_CORPUS = ROOT / "data/corpus_snapshots/local_csv_20260913_v2/corpus.csv"
LEXICAL = ROOT / "results/leakage_audit_v2/claim_nearest_records.csv"
V2_NAME = "local_csv_20260913_v2"
MIN_ANSWERS_FOR_ACCURACY = 10
FACT_CHECK_GROUPS = {"fact_check_archive", "fact_check_rss"}


# ---------------------------------------------------------------- reading

def read_sheet(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    header, body = rows[0], rows[1:]
    i_id, i_type = header.index("id"), header.index("tür")
    return {r[i_id].strip(): r[i_type].strip() for r in body if r and r[i_id].strip()}


def turkish_fold(text: str) -> str:
    """Case- and i-insensitive key: 'DİĞER', 'DIĞER' and 'diğer' all match.

    str.casefold maps 'İ' to 'i' plus a combining dot, and a non-Turkish
    keyboard turns 'ı' into 'I'; all i variants are folded to plain 'i'.
    """
    lowered = text.lower().replace("̇", "").replace("ı", "i")
    return " ".join(lowered.split())


def normalise(label: str, categories: list[str]) -> str:
    folded = {turkish_fold(c): c for c in categories}
    key = turkish_fold(label)
    if key not in folded:
        raise ValueError(f"unknown category {label!r}; allowed: {categories}")
    return folded[key]


def evidence_and_answers(run_dir: Path) -> tuple[dict[str, bool], dict[str, tuple[bool, bool]]]:
    """has_evidence per claim; (answered, correct) per claim."""
    has_ev = {}
    with (run_dir / "responses.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            entry = json.loads(line)
            signals = (entry["response"].get("decision") or {}).get("evidence_signals") or []
            has_ev[entry["claim_id"]] = bool(signals)
    answers = {}
    with (run_dir / "predictions.csv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            answered = r["abstained"].strip().lower() in {"false", "0"}
            answers[r["claim_id"]] = (answered, answered and r["final_verdict"] == r["gold_verdict"])
    return has_ev, answers


def v2_groups() -> dict[str, str]:
    groups = {}
    with V2_CORPUS.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            provenance = (r.get("label_provenance") or "unknown").strip() or "unknown"
            publisher = (r.get("publisher") or "").strip().lower()
            groups[r["id"]] = "fact_check_rss" if publisher in {"teyit.org", "malumatfurus.org"} else provenance
    return groups


def baseline_rows() -> dict[str, dict]:
    groups = v2_groups()
    out = {}
    with B2.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            out[r["claim_id"]] = {"b2_correct": r["b2_verdict"] == r["gold_verdict"],
                                  "b2_fact_check": groups.get(str(r["b2_record_id"])) in FACT_CHECK_GROUPS}
    with LEXICAL.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["corpus"] == V2_NAME and r["claim_id"] in out:
                out[r["claim_id"]]["near_copy"] = float(r["lexical_sim"]) >= 0.6
    return out


# ---------------------------------------------------------------- statistics

def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def wilson(k: int, n: int, z: float = 1.959964) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [round(centre - half, 4), round(centre + half, 4)]


def chi_square(table: list[list[int]], resamples: int = 100_000, seed: int = 20261216) -> dict:
    """Chi-square of independence; Monte Carlo exact p when > 20 % of cells expect < 5.

    The Monte Carlo test keeps both margins fixed (permuting the has-evidence
    flags across claims), which is the Fisher-Freeman-Halton reference set.
    """
    import numpy as np
    from scipy.stats import chi2_contingency
    kept = [row for row in table if sum(row) > 0]
    chi2, p, dof, expected = chi2_contingency(kept, correction=False)
    small = int((expected < 5).sum())
    out = {"chi2": round(float(chi2), 4), "dof": int(dof), "p": float(p),
           "cells_expected_below_5": small, "cells": int(expected.size), "p_monte_carlo": None}
    if small / expected.size > 0.20:
        groups = np.repeat(np.arange(len(kept)), [sum(r) for r in kept])
        flags = np.concatenate([np.r_[np.ones(r[0], bool), np.zeros(r[1], bool)] for r in kept])
        n_groups = len(kept)

        def stat(f):
            hits = np.bincount(groups, weights=f, minlength=n_groups)
            obs = np.stack([hits, np.bincount(groups, minlength=n_groups) - hits], axis=1)
            return float(((obs - expected) ** 2 / expected).sum())

        rng = np.random.default_rng(seed)
        observed = stat(flags)
        exceed = sum(stat(rng.permutation(flags)) >= observed - 1e-9 for _ in range(resamples))
        out["p_monte_carlo"] = (exceed + 1) / (resamples + 1)
        out["monte_carlo"] = {"resamples": resamples, "seed": seed}
    return out


# ---------------------------------------------------------------- analysis

def agreement(first: dict[str, str], second: dict[str, str], categories: list[str]) -> dict:
    if set(first) != set(second):
        raise ValueError("the two sheets do not cover the same claims")
    if any(not v for v in list(first.values()) + list(second.values())):
        raise ValueError("a sheet has empty 'tür' cells")
    ids = sorted(first)
    a = [normalise(first[i], categories) for i in ids]
    b = [normalise(second[i], categories) for i in ids]
    confusion = Counter(f"{x} | {y}" for x, y in zip(a, b) if x != y)
    return {"n": len(ids), "agreement": round(sum(x == y for x, y in zip(a, b)) / len(ids), 4),
            "cohen_kappa": round(cohen_kappa(a, b), 4),
            "counts_first": dict(Counter(a)), "counts_second": dict(Counter(b)),
            "disagreements": [i for i, x, y in zip(ids, a, b) if x != y],
            "disagreement_pairs": dict(confusion.most_common())}


def final_types(first, second, adjudicated, categories) -> dict[str, str]:
    final = {}
    for cid in first:
        x, y = normalise(first[cid], categories), normalise(second[cid], categories)
        if x == y:
            final[cid] = x
        elif cid in adjudicated and adjudicated[cid]:
            final[cid] = normalise(adjudicated[cid], categories)
        else:
            raise ValueError(f"{cid}: annotators disagree and there is no adjudication")
    return final


def per_type(types: dict[str, str], categories: list[str]) -> dict:
    ev_k, ans_k = evidence_and_answers(RUN_K)
    _, ans_e5 = evidence_and_answers(RUN_E5)
    base = baseline_rows()
    missing = set(types) - set(ev_k)
    if missing:
        raise ValueError(f"claims missing from run K: {sorted(missing)[:5]}")
    buckets = defaultdict(list)
    for cid, t in types.items():
        buckets[t].append(cid)

    rows, table = {}, []
    for t in categories + ["TOPLAM"]:
        ids = list(types) if t == "TOPLAM" else buckets.get(t, [])
        n = len(ids)
        ev = sum(ev_k[i] for i in ids)
        k_ans = [i for i in ids if ans_k[i][0]]
        e5_ans = [i for i in ids if ans_e5[i][0]]
        k_cor = sum(ans_k[i][1] for i in k_ans)
        e5_cor = sum(ans_e5[i][1] for i in e5_ans)
        b2 = [base[i] for i in ids if i in base]
        rows[t] = {
            "n": n,
            "primary_has_evidence": {"k": ev, "rate": round(ev / n, 4) if n else None, "wilson95": wilson(ev, n)},
            "secondary_coverage_K": {"k": len(k_ans), "rate": round(len(k_ans) / n, 4) if n else None},
            "secondary_coverage_E5": {"k": len(e5_ans), "rate": round(len(e5_ans) / n, 4) if n else None},
            "descriptive_accuracy_K": {"correct": k_cor, "answered": len(k_ans),
                                       "underpowered": len(k_ans) < MIN_ANSWERS_FOR_ACCURACY},
            "descriptive_accuracy_E5": {"correct": e5_cor, "answered": len(e5_ans),
                                        "underpowered": len(e5_ans) < MIN_ANSWERS_FOR_ACCURACY},
            "b2_dense_v2_accuracy": round(sum(r["b2_correct"] for r in b2) / len(b2), 4) if b2 else None,
            "b2_nearest_in_fact_check": sum(r["b2_fact_check"] for r in b2),
            "lexical_near_copy_v2": sum(r.get("near_copy", False) for r in b2),
        }
        if t != "TOPLAM":
            table.append([ev, n - ev])
    return {"run_K": RUN_K.relative_to(ROOT).as_posix(), "run_E5": RUN_E5.relative_to(ROOT).as_posix(),
            "per_type": rows, "omnibus_has_evidence": chi_square(table)}


def to_markdown(result: dict) -> str:
    def pct(x):
        return "–" if x is None else f"%{100 * x:.1f}".replace(".", ",")

    lines = ["| Tür | n | Kanıtlı (birincil) [%95 GA] | Kapsama K | Kapsama E5 | Doğruluk K (betimleyici) "
             "| B2-dense v2 doğruluk | B2 komşusu teyit | Yakın kopya v2 |",
             "|---|---:|---|---:|---:|---|---:|---:|---:|"]
    for t, r in result["per_type"].items():
        p = r["primary_has_evidence"]
        ci = p["wilson95"]
        ci_text = "–" if ci is None else f"[{pct(ci[0])}; {pct(ci[1])}]"
        acc = r["descriptive_accuracy_K"]
        acc_text = f"{acc['correct']}/{acc['answered']}" + (" (güç yetersiz)" if acc["underpowered"] else "")
        lines.append(f"| {t} | {r['n']} | {p['k']} ({pct(p['rate'])}) {ci_text} | {r['secondary_coverage_K']['k']} "
                     f"| {r['secondary_coverage_E5']['k']} | {acc_text} | {pct(r['b2_dense_v2_accuracy'])} "
                     f"| {r['b2_nearest_in_fact_check']} | {r['lexical_near_copy_v2']} |")
    o = result["omnibus_has_evidence"]
    lines.append("")
    lines.append(f"Ki-kare (tür × kanıt): χ² = {o['chi2']}, sd = {o['dof']}, p = {o['p']:.4g}; "
                 f"beklenen değeri 5'in altında olan hücre {o['cells_expected_below_5']}/{o['cells']}.")
    if o["p_monte_carlo"] is not None:
        lines.append(f"Hücrelerin %20'sinden fazlasında beklenen değer 5'in altında; geçerli p, Monte Carlo kesin "
                     f"testinden: p = {o['p_monte_carlo']:.4g} ({o['monte_carlo']['resamples']} örnek).")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--second", type=Path, required=True)
    parser.add_argument("--adjudicated", type=Path)
    parser.add_argument("--categories", type=Path, default=ROOT / "docs/annotation/iddia_turu/categories.json")
    parser.add_argument("--out", type=Path, default=ROOT / "results/iddia_turu")
    args = parser.parse_args()

    spec = json.loads(args.categories.read_text(encoding="utf-8"))
    if spec.get("status") != "donmuş":
        raise SystemExit("categories.json is not frozen yet (status must be 'donmuş'): run the pilot first")
    categories = spec["categories"]
    first, second = read_sheet(args.first), read_sheet(args.second)
    args.out.mkdir(parents=True, exist_ok=True)

    agree = agreement(first, second, categories)
    (args.out / "agreement.json").write_text(json.dumps(agree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"agreement {agree['agreement']}, kappa {agree['cohen_kappa']}, disagreements {len(agree['disagreements'])}")

    adjudicated = read_sheet(args.adjudicated) if args.adjudicated else {}
    types = final_types(first, second, adjudicated, categories)
    with (args.out / "claim_types.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["claim_id", "type"])
        w.writerows(sorted(types.items()))

    result = per_type(types, categories)
    (args.out / "per_type.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.out / "per_type.md").write_text(to_markdown(result), encoding="utf-8")
    print(to_markdown(result))


if __name__ == "__main__":
    main()
