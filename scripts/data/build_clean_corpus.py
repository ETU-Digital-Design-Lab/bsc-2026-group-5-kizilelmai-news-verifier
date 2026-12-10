"""Build a news-only evidence corpus from a frozen snapshot.

Why this exists
---------------
The ``local_csv_20260913_v2`` snapshot mixes three kinds of rows:

1. News reporting (Diken, Evrensel, AA, TRT Haber). This is evidence.
2. Claims with a verdict attached: the Teyit / Doğruluk Payı archive
   (``fact_check_archive``), teyit.org and malumatfurus.org RSS items, and the
   MiDe22 tweets (``research_annotated_corpus``). FACTurk-500 is built from the
   reports of the same fact-checking organisations, so these rows are
   near-copies of benchmark claims with the answer attached. They are answer
   leakage, not evidence.
3. Clickbait headlines (Limon Haber, ``clickbait_archive``). Their ``label`` is 0
   because of the publisher, not because of any claim. A headline that repeats
   a false claim reads as NLI "entailment" and pushes the verifier towards
   DOĞRU.

Only group 1 is kept. Rules are fixed here, applied to provenance metadata only
(never to benchmark claims or gold labels), and every removed row is listed in
``removed_records.csv`` so the filter can be audited.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluation_common import finish_manifest, fresh_dir, manifest, read_csv, sha256, write_json  # noqa: E402

from src.shared.evidence_filter import EVIDENCE_PROVENANCE, FACT_CHECK_PUBLISHERS, removal_reason  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input-dir", type=Path, default=Path("data/corpus_snapshots/local_csv_20260913_v2"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/corpus_snapshots/news_only_20261210_v3"))
    args = parser.parse_args()

    source = args.input_dir / "corpus.csv"
    source_report = json.loads((args.input_dir / "snapshot_report.json").read_text(encoding="utf-8"))
    if sha256(source) != source_report["corpus_sha256"]:
        raise ValueError("Source snapshot checksum mismatch.")
    rows = read_csv(source)
    fields = list(rows[0])

    kept, removed = [], []
    for row in rows:
        reason = removal_reason(row)
        if reason is None:
            kept.append(row)
        else:
            removed.append({"id": row["id"], "publisher": row.get("publisher", ""),
                            "label_provenance": row.get("label_provenance", ""), "reason": reason})
    if not kept:
        raise ValueError("Filter removed every record.")

    out = fresh_dir(args.output_dir)
    with (out / "corpus.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(kept)
    with (out / "removed_records.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "publisher", "label_provenance", "reason"])
        writer.writeheader()
        writer.writerows(removed)

    report = {
        "snapshot_id": out.name,
        "derived_from": {"snapshot_id": source_report.get("snapshot_id"), "corpus_sha256": source_report["corpus_sha256"]},
        "corpus_path": (out / "corpus.csv").as_posix(),
        "corpus_sha256": sha256(out / "corpus.csv"),
        "record_count": len(kept),
        "removed_count": len(removed),
        "removed_by_reason": dict(Counter(r["reason"] for r in removed)),
        "kept_by_publisher": dict(Counter(r.get("publisher", "") for r in kept)),
        "kept_label_distribution": dict(Counter(r["label"] for r in kept)),
        "embedding_model": source_report.get("embedding_model"),
        "embedding_dim": source_report.get("embedding_dim"),
        "notes": [
            "News-only evidence corpus. Fact-check verdicts, annotated claims and clickbait headlines removed.",
            "The 'label' column is kept only for backward compatibility and for retrieval baselines (B2).",
            "In this corpus 'label' encodes the publisher, not the truth of any claim; it is not evidence.",
            "Filter uses provenance metadata only; benchmark claims and gold labels were not read.",
        ],
    }
    write_json(out / "snapshot_report.json", report)
    record = manifest(__file__, [source, args.input_dir / "snapshot_report.json"],
                      {"keep_provenance": sorted(EVIDENCE_PROVENANCE),
                       "fact_check_publishers": sorted(FACT_CHECK_PUBLISHERS)})
    finish_manifest(out, record)
    print(f"kept={len(kept)} removed={len(removed)} -> {out}")
    print(report["removed_by_reason"])


if __name__ == "__main__":
    main()
