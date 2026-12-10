#!/usr/bin/env python3
"""Build the D3 development set: 1,000 FACTurk claims disjoint from the frozen 500.

The frozen benchmark ``data/external_benchmark/facturk_binary_500.csv`` is the
test set.  Everything that is tuned (abstention rule, attribution detector,
query expansion) is tuned on the development set written by this script, so
the test set is measured exactly once.

Disjointness is enforced at claim-cluster level and is deliberately stricter
than the benchmark builder:

* a FACTurk row is excluded if its high-confidence OR low-confidence cluster
  id is shared with any test claim (test rows are matched back to FACTurk by
  ``report_id``);
* a row is also excluded if its normalised claim text equals a test claim;
* a row is also excluded if its character 3-5-gram TF-IDF cosine similarity to
  any test claim is at least ``--max-lexical-sim`` (default 0.45).  FACTurk
  clusters miss some same-event claims written by different organisations;
  this catches them.

The remaining rows are deduplicated to one row per high-confidence cluster.
FACTurk has fewer than 500 eligible TRUE clusters after the exclusions, so the
sample takes every eligible TRUE row and fills the remainder of ``--total``
with FALSE rows (seeded).  The class counts are recorded in the manifest and
the operating point must be chosen with class-balanced metrics.  A manifest records the source hash,
the exclusion counts and an overlap check that must be zero.

Usage::

    python scripts/data/build_facturk_dev_split.py --input FACTurk.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "data"))

from build_facturk_benchmark import canonical_label  # noqa: E402

EXPECTED_SOURCE_SHA256 = "9e48862525e7d7d4d25a9498c35da3ed54057051a46b209fe59a1d03819e957b"
DEFAULT_TEST = ROOT / "data" / "external_benchmark" / "facturk_binary_500.csv"
DEFAULT_OUTPUT = ROOT / "data" / "external_benchmark" / "facturk_dev_1000.csv"
FIELDS = [
    "benchmark_id", "claim", "gold_label", "label_text", "source_dataset",
    "source_report_id", "source_claim_cluster", "organisation", "date_published",
    "verdict_raw", "verdict_normalized", "source_url",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def norm_text(text: str) -> str:
    return re.sub(r"\W+", " ", (text or "").casefold()).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, required=True, help="Downloaded FACTurk.csv")
    parser.add_argument("--test", type=Path, default=DEFAULT_TEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--total", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--max-lexical-sim", type=float, default=0.45)
    parser.add_argument("--allow-hash-mismatch", action="store_true")
    args = parser.parse_args()

    source_hash = sha256(args.input)
    if source_hash != EXPECTED_SOURCE_SHA256 and not args.allow_hash_mismatch:
        raise SystemExit(f"FACTurk.csv hash mismatch: {source_hash}")

    with args.input.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    with args.test.open("r", encoding="utf-8-sig", newline="") as handle:
        test_rows = list(csv.DictReader(handle))

    by_report = {row.get("report_id", ""): row for row in rows}
    test_reports = {row["source_report_id"] for row in test_rows}
    test_clusters: set[str] = set()
    for report_id in test_reports:
        src = by_report.get(report_id)
        if src is None:
            raise SystemExit(f"Test report {report_id} not found in FACTurk.csv")
        for key in ("claim_id_highconf", "claim_id_lowconf"):
            if src.get(key):
                test_clusters.add(src[key].strip())
    test_texts = {norm_text(row["claim"]) for row in test_rows}

    from sklearn.feature_extraction.text import TfidfVectorizer

    test_claims = [row["claim"] for row in test_rows]
    all_claims = [(row.get("claim") or "").strip() for row in rows]
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(test_claims + all_claims)
    test_matrix = vectorizer.transform(test_claims)

    def max_test_sim(texts: list[str]) -> list[float]:
        sims = vectorizer.transform(texts) @ test_matrix.T
        return [float(v) for v in sims.max(axis=1).toarray().ravel()]

    counts = {
        "source_rows": len(rows), "non_binary_or_empty": 0, "test_report": 0,
        "shares_test_cluster": 0, "same_text_as_test": 0, "lexically_near_test": 0, "duplicate_cluster": 0,
    }
    row_sims = max_test_sim(all_claims)
    eligible: dict[int, list[dict[str, str]]] = {0: [], 1: []}
    seen_clusters: set[str] = set()
    for row, sim in zip(rows, row_sims):
        label = canonical_label(row.get("normalised_rating", ""))
        claim = (row.get("claim") or "").strip()
        high = (row.get("claim_id_highconf") or row.get("report_id") or claim).strip()
        low = (row.get("claim_id_lowconf") or "").strip()
        if label is None or not claim:
            counts["non_binary_or_empty"] += 1
            continue
        if row.get("report_id", "") in test_reports:
            counts["test_report"] += 1
            continue
        if high in test_clusters or (low and low in test_clusters):
            counts["shares_test_cluster"] += 1
            continue
        if norm_text(claim) in test_texts:
            counts["same_text_as_test"] += 1
            continue
        if sim >= args.max_lexical_sim:
            counts["lexically_near_test"] += 1
            continue
        if high in seen_clusters:
            counts["duplicate_cluster"] += 1
            continue
        seen_clusters.add(high)
        eligible[label].append(row)

    randomizer = random.Random(args.seed)
    n_true = min(len(eligible[1]), args.total // 2)
    n_false = args.total - n_true
    if len(eligible[0]) < n_false:
        raise SystemExit(f"Not enough eligible FALSE rows: {len(eligible[0])} < {n_false}")
    selected = randomizer.sample(eligible[0], n_false) + randomizer.sample(eligible[1], n_true)
    randomizer.shuffle(selected)

    out_rows = []
    for index, row in enumerate(selected, start=1):
        label = canonical_label(row.get("normalised_rating", ""))
        out_rows.append({
            "benchmark_id": f"FACTURK-DEV-{index:04d}",
            "claim": (row.get("claim") or "").strip(),
            "gold_label": label,
            "label_text": "true" if label == 1 else "false",
            "source_dataset": "ealtuncu/FACTurk",
            "source_report_id": row.get("report_id", ""),
            "source_claim_cluster": row.get("claim_id_highconf", ""),
            "organisation": row.get("organisation", ""),
            "date_published": row.get("date_published", ""),
            "verdict_raw": row.get("original_verdict", ""),
            "verdict_normalized": row.get("normalised_rating", ""),
            "source_url": row.get("url", ""),
        })

    # Post-hoc overlap check against the written rows (must be zero).
    overlap_clusters = 0
    for row in out_rows:
        src = by_report[row["source_report_id"]]
        ids = {src.get("claim_id_highconf", "").strip(), src.get("claim_id_lowconf", "").strip()} - {""}
        overlap_clusters += bool(ids & test_clusters)
    overlap = {
        "report_ids": len({r["source_report_id"] for r in out_rows} & test_reports),
        "clusters": overlap_clusters,
        "normalised_texts": len({norm_text(r["claim"]) for r in out_rows} & test_texts),
        "lexical_sim_at_or_above_threshold": sum(
            v >= args.max_lexical_sim for v in max_test_sim([r["claim"] for r in out_rows])),
    }
    if any(overlap.values()):
        raise SystemExit(f"Overlap with test set: {overlap}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)

    orgs: dict[str, int] = {}
    for row in out_rows:
        orgs[row["organisation"]] = orgs.get(row["organisation"], 0) + 1
    manifest = {
        "purpose": "D3 development set; frozen 500 remains the test set",
        "source": "ealtuncu/FACTurk FACTurk.csv",
        "source_sha256": source_hash,
        "test_file": str(args.test.relative_to(ROOT)).replace("\\", "/"),
        "test_sha256": sha256(args.test),
        "output_file": str(args.output.relative_to(ROOT)).replace("\\", "/"),
        "output_sha256": sha256(args.output),
        "seed": args.seed,
        "max_lexical_sim": args.max_lexical_sim,
        "total": args.total,
        "class_counts": {"false_0": n_false, "true_1": n_true},
        "deviation_note": "Team note asked for 1000 claims; only "
                          f"{len(eligible[1])} TRUE clusters are eligible, so the set is not balanced.",
        "exclusions": counts,
        "eligible_per_class": {str(k): len(v) for k, v in eligible.items()},
        "test_clusters_blocked": len(test_clusters),
        "overlap_with_test": overlap,
        "organisations": dict(sorted(orgs.items())),
    }
    manifest_path = args.output.with_name(args.output.stem + "_manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
