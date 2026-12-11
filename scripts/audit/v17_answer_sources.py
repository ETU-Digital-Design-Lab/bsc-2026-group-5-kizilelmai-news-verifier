#!/usr/bin/env python3
"""Where did each v17 answer's evidence come from? (team note 4, section 3.1)

Maps the selected evidence record of every answered v17 claim to the corpus
provenance group used in the leakage audit (web evidence has a ``web_`` id).
Output: results/leakage_audit_v2/v17_answer_sources.json, which must sum to
the number of answered claims.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "audit"))
csv.field_size_limit(10**9)

from full_leakage_audit import group_of  # noqa: E402

V17 = ROOT / "results/facturk_full_v17/predictions.csv"
CORPUS = ROOT / "data/corpus_snapshots/local_csv_20260913_v2/corpus.csv"
OUT = ROOT / "results/leakage_audit_v2/v17_answer_sources.json"


def main() -> int:
    with CORPUS.open(encoding="utf-8-sig", newline="") as handle:
        groups = {row["id"]: group_of(row) for row in csv.DictReader(handle)}
    counts, correct = Counter(), Counter()
    examples = defaultdict(list)
    with V17.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    answered = [r for r in rows if r["final_verdict"] in {"DOĞRU", "YALAN"}]
    for row in answered:
        source = (row.get("selected_source_id") or "").strip()
        group = "web" if source.startswith("web") else groups.get(source, f"missing_record:{source or 'none'}")
        counts[group] += 1
        correct[group] += row["final_verdict"] == row["gold_verdict"]
        if len(examples[group]) < 3:
            examples[group].append(row["claim_id"])
    summary = {
        "v17_answered": len(answered),
        "sum_of_groups": sum(counts.values()),
        "by_group": {g: {"answered": n, "correct": correct[g], "accuracy": round(correct[g] / n, 4),
                         "example_claim_ids": examples[g]} for g, n in counts.most_common()},
    }
    if summary["sum_of_groups"] != summary["v17_answered"]:
        raise SystemExit("group counts do not sum to the answered total")
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
