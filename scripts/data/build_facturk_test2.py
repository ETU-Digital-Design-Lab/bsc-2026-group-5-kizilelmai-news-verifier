#!/usr/bin/env python3
"""Build test-2: FACTurk FALSE claims disjoint from both the frozen test and the dev set.

The frozen 500 (``facturk_binary_500.csv``) has been measured twice (D3 and the
corrected K arm). The improvement plan (report 2026-12-11) measures new methods
on a set that no earlier run has touched.

FACTurk has only 416 eligible TRUE clusters once the frozen 500 is blocked, and
the dev set already holds all of them. A balanced test-2 is therefore not
possible: test-2 holds FALSE claims only. It measures the dangerous error (a
FALSE claim answered DOĞRU) and coverage; balanced accuracy is measured on the
frozen 500 only.

Disjointness, against the frozen 500 AND the dev set:

* report id, high- and low-confidence FACTurk cluster ids;
* normalised claim text;
* character 3-5-gram TF-IDF cosine similarity at or above ``--max-lexical-sim``.

One row per high-confidence cluster, then a seeded sample.

Usage::

    python scripts/data/build_facturk_test2.py --input FACTurk.csv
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
BLOCKED = [ROOT / "data/external_benchmark/facturk_binary_500.csv",
           ROOT / "data/external_benchmark/facturk_dev_1000.csv"]
DEFAULT_OUTPUT = ROOT / "data/external_benchmark/facturk_test2_false_1000.csv"
FIELDS = ["benchmark_id", "claim", "gold_label", "label_text", "source_dataset", "source_report_id",
          "source_claim_cluster", "organisation", "date_published", "verdict_raw", "verdict_normalized",
          "source_url"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def norm_text(text: str) -> str:
    return re.sub(r"\W+", " ", (text or "").casefold()).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--total", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--max-lexical-sim", type=float, default=0.45)
    args = parser.parse_args()

    source_hash = sha256(args.input)
    if source_hash != EXPECTED_SOURCE_SHA256:
        raise SystemExit(f"FACTurk.csv hash mismatch: {source_hash}")
    with args.input.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    blocked_rows = []
    for path in BLOCKED:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            blocked_rows += list(csv.DictReader(handle))

    by_report = {row.get("report_id", ""): row for row in rows}
    blocked_reports = {row["source_report_id"] for row in blocked_rows}
    blocked_clusters: set[str] = set()
    for report_id in blocked_reports:
        src = by_report[report_id]
        for key in ("claim_id_highconf", "claim_id_lowconf"):
            if src.get(key):
                blocked_clusters.add(src[key].strip())
    blocked_texts = {norm_text(row["claim"]) for row in blocked_rows}

    from sklearn.feature_extraction.text import TfidfVectorizer

    blocked_claims = [row["claim"] for row in blocked_rows]
    all_claims = [(row.get("claim") or "").strip() for row in rows]
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(blocked_claims + all_claims)
    blocked_matrix = vectorizer.transform(blocked_claims)

    def max_sim(texts: list[str]) -> list[float]:
        out = []
        for start in range(0, len(texts), 2000):
            sims = vectorizer.transform(texts[start:start + 2000]) @ blocked_matrix.T
            out += [float(v) for v in sims.max(axis=1).toarray().ravel()]
        return out

    counts = {"source_rows": len(rows), "not_false_or_empty": 0, "blocked_report": 0, "blocked_cluster": 0,
              "same_text": 0, "lexically_near": 0, "no_date": 0, "duplicate_cluster": 0}
    eligible, seen = [], set()
    for row, sim in zip(rows, max_sim(all_claims)):
        claim = (row.get("claim") or "").strip()
        high = (row.get("claim_id_highconf") or row.get("report_id") or claim).strip()
        low = (row.get("claim_id_lowconf") or "").strip()
        if canonical_label(row.get("normalised_rating", "")) != 0 or not claim:
            counts["not_false_or_empty"] += 1
        elif row.get("report_id", "") in blocked_reports:
            counts["blocked_report"] += 1
        elif high in blocked_clusters or (low and low in blocked_clusters):
            counts["blocked_cluster"] += 1
        elif norm_text(claim) in blocked_texts:
            counts["same_text"] += 1
        elif sim >= args.max_lexical_sim:
            counts["lexically_near"] += 1
        elif not (row.get("date_published") or "").strip():
            counts["no_date"] += 1
        elif high in seen:
            counts["duplicate_cluster"] += 1
        else:
            seen.add(high)
            eligible.append(row)

    selected = random.Random(args.seed).sample(eligible, args.total)
    out_rows = [{
        "benchmark_id": f"FACTURK-T2-{i:04d}", "claim": (row.get("claim") or "").strip(), "gold_label": 0,
        "label_text": "false", "source_dataset": "ealtuncu/FACTurk", "source_report_id": row.get("report_id", ""),
        "source_claim_cluster": row.get("claim_id_highconf", ""), "organisation": row.get("organisation", ""),
        "date_published": row.get("date_published", ""), "verdict_raw": row.get("original_verdict", ""),
        "verdict_normalized": row.get("normalised_rating", ""), "source_url": row.get("url", ""),
    } for i, row in enumerate(selected, start=1)]

    overlap = {
        "report_ids": len({r["source_report_id"] for r in out_rows} & blocked_reports),
        "clusters": sum(bool({by_report[r["source_report_id"]].get(k, "").strip()
                              for k in ("claim_id_highconf", "claim_id_lowconf")} - {""} & blocked_clusters)
                        for r in out_rows),
        "normalised_texts": len({norm_text(r["claim"]) for r in out_rows} & blocked_texts),
        "lexical_sim_at_or_above_threshold": sum(v >= args.max_lexical_sim
                                                 for v in max_sim([r["claim"] for r in out_rows])),
    }
    if any(overlap.values()):
        raise SystemExit(f"Overlap with test or dev: {overlap}")

    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(out_rows)
    orgs: dict[str, int] = {}
    for row in out_rows:
        orgs[row["organisation"]] = orgs.get(row["organisation"], 0) + 1
    manifest = {
        "purpose": "test-2 for the improvement plan: FALSE-only, untouched by any earlier run",
        "source": "ealtuncu/FACTurk FACTurk.csv", "source_sha256": source_hash,
        "blocked_files": {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in BLOCKED},
        "output_file": str(args.output.relative_to(ROOT)).replace("\\", "/"),
        "output_sha256": sha256(args.output), "seed": args.seed, "max_lexical_sim": args.max_lexical_sim,
        "total": args.total, "class_counts": {"false_0": args.total, "true_1": 0},
        "why_false_only": "All 416 eligible FACTurk TRUE clusters are in the dev set.",
        "exclusions": counts, "eligible_false": len(eligible), "overlap_with_test_or_dev": overlap,
        "organisations": dict(sorted(orgs.items())),
    }
    args.output.with_name(args.output.stem + "_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
