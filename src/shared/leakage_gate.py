"""Leakage gate: checks every passage that reached a run's decision.

The E2 audit (``scripts/audit/leakage_audit.py``) describes a corpus. This gate
answers a narrower, pass/fail question for one finished run: did any passage
the decision layer saw come through a known leakage channel?

Hard violations (the gate fails):

* ``after_claim_day``: a web or extra-source passage published on or after the
  start of the day after the claim day.
* ``undated``: a web or extra-source passage without a publication date.
* ``fact_check_publisher``: a passage published by a fact-checking organisation
  (publisher field or " - Publisher" title suffix).
* ``not_evidence_record``: a corpus record that ``evidence_filter`` rejects
  (fact-check verdicts, annotated claims, clickbait headlines, unknown provenance).
* ``unknown_source``: a passage id found in neither the corpus nor any cache.

Warnings (reported, the gate still passes): ``cites_fact_checker``, a passage
that quotes a fact-checker. The text heuristic has false positives, so it is
kept for manual review.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional

from src.shared.evidence_filter import removal_reason

HARD = ("after_claim_day", "undated", "fact_check_publisher", "not_evidence_record", "unknown_source")
WARN = ("cites_fact_checker",)


def parse_date(value) -> Optional[datetime]:
    if not value:
        return None
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            from dateutil import parser as date_parser
            dt = date_parser.parse(text)
        except Exception:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def claim_day_cutoff(claim_date) -> Optional[datetime]:
    """First instant that is too late: the start of the day after the claim day."""
    dt = parse_date(claim_date)
    if dt is None:
        return None
    return dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)


def load_cache_records(paths: Iterable[Path]) -> dict:
    records = {}
    for path in paths:
        path = Path(path)
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                for item in json.loads(line).get("evidence") or []:
                    records[str(item.get("id"))] = item
    return records


def load_corpus(path: Path) -> dict:
    csv.field_size_limit(10 ** 9)
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return {str(row["id"]): row for row in csv.DictReader(handle)}


def check_passage(source_id: str, text: str, cutoff: Optional[datetime], corpus: dict, cache: dict) -> tuple:
    """Return (hard violations, warnings) for one decision passage."""
    from src.ai_core.layers.k2_web_retrieval import cites_fact_checker, is_fact_check_publisher

    hard, warn = [], []
    record = corpus.get(source_id)
    if record is not None:
        if removal_reason(record) is not None:
            hard.append("not_evidence_record")
        if is_fact_check_publisher(record.get("publisher", ""), ""):
            hard.append("fact_check_publisher")
    else:
        record = cache.get(source_id)
        if record is None:
            hard.append("unknown_source")
        else:
            published = parse_date(record.get("published_at"))
            if published is None:
                hard.append("undated")
            elif cutoff is not None and published >= cutoff:
                hard.append("after_claim_day")
            # Full-text paragraphs: the copy of the page (live page date or Wayback
            # capture time) must also predate the cutoff.
            raw_content = str(record.get("content_date") or "")
            content = parse_date(raw_content)
            if content is not None and cutoff is not None and "after_claim_day" not in hard:
                day_only = len(raw_content) == 10  # live page date from htmldate, YYYY-MM-DD
                late = content.date() >= cutoff.date() if day_only else content >= cutoff
                if late:
                    hard.append("after_claim_day")
            if is_fact_check_publisher(record.get("publisher", ""), record.get("text", "")):
                hard.append("fact_check_publisher")
    if cites_fact_checker(text or (record or {}).get("text", "")):
        warn.append("cites_fact_checker")
    return sorted(set(hard)), warn


def run_gate(responses: Path, claims: Path, corpus: Path, caches: Iterable[Path],
             claim_id_col: str = "benchmark_id", claim_date_col: str = "date_published",
             max_examples: int = 20) -> dict:
    with Path(claims).open(encoding="utf-8-sig", newline="") as handle:
        claim_dates = {row[claim_id_col]: row.get(claim_date_col) for row in csv.DictReader(handle)}
    corpus_records = load_corpus(corpus)
    cache_records = load_cache_records(caches)
    counts = {"all": {k: 0 for k in HARD + WARN}, "answered": {k: 0 for k in HARD + WARN}}
    passages = {"all": 0, "answered": 0}
    examples = []
    with Path(responses).open(encoding="utf-8") as handle:
        for line in handle:
            entry = json.loads(line)
            response = entry.get("response") or {}
            answered = response.get("status") not in {"RET", "KISMI", None}
            signals = (response.get("decision") or {}).get("evidence_signals") or []
            cutoff = claim_day_cutoff(claim_dates.get(entry.get("claim_id")))
            for signal in signals:
                hard, warn = check_passage(str(signal.get("source_id")), signal.get("text", ""),
                                           cutoff, corpus_records, cache_records)
                scopes = ("all", "answered") if answered else ("all",)
                for scope in scopes:
                    passages[scope] += 1
                    for key in hard + warn:
                        counts[scope][key] += 1
                if hard and len(examples) < max_examples:
                    examples.append({"claim_id": entry.get("claim_id"), "source_id": signal.get("source_id"),
                                     "violations": hard, "answered": answered,
                                     "text": str(signal.get("text", ""))[:200]})
    hard_total = sum(counts["all"][k] for k in HARD)
    return {"passed": hard_total == 0, "hard_violations": hard_total, "decision_passages": passages,
            "counts": counts, "examples": examples, "caches": [str(c) for c in caches],
            "rules": {"hard": list(HARD), "warn": list(WARN)}}
