"""Decide whether a corpus record may be shown to the verifier as evidence.

Evidence is reporting about events. A record is *not* evidence when it already
carries a verdict on a claim (fact-check archives and fact-checker feeds), when
it is a claim annotated by researchers (MiDe22 tweets), or when it is a
clickbait headline whose label comes from the publisher. FACTurk is built from
the same fact-checkers' reports, so serving such records turns retrieval into
answer lookup. The rules use provenance metadata only.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

EVIDENCE_PROVENANCE = frozenset({
    "verified_news_archive",
    "rss_factcheck_publisher_attributed",  # AA / TRT items; fact-checker items are caught by publisher
    "publisher_assumed_true_not_fact_checked",  # src/ai_core/ingest/auto_scraper.py news pages
})
FACT_CHECK_PUBLISHERS = frozenset({
    "teyit.org", "teyit", "malumatfurus.org", "malumatfuruş", "teyit / dogruluk payi arşivi",
    "dogrulukpayi.com", "dogruluk payi", "doğruluk payı", "dogrula.org", "doğrula", "yalansavar",
    "günün yalanları",
})
FACT_CHECK_URL_MARKERS = ("teyit", "malumatfurus", "dogrulukpayi", "dogrula.org", "yalansavar")


def _field(record: Mapping[str, Any], key: str) -> str:
    value = record.get(key) if hasattr(record, "get") else None
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def removal_reason(record: Mapping[str, Any]) -> Optional[str]:
    """Return why ``record`` is not evidence, or ``None`` if it is."""
    publisher = _field(record, "publisher").lower()
    url = _field(record, "source_url").lower()
    provenance = _field(record, "label_provenance") or "unknown"
    if publisher in FACT_CHECK_PUBLISHERS or any(marker in url for marker in FACT_CHECK_URL_MARKERS):
        return "fact_check_verdict"
    if provenance == "research_annotated_corpus":
        return "annotated_claim_not_evidence"
    if provenance == "clickbait_archive":
        return "clickbait_headline_not_evidence"
    if provenance not in EVIDENCE_PROVENANCE:
        return f"untrusted_provenance:{provenance}"
    return None


def is_evidence_record(record: Mapping[str, Any]) -> bool:
    return removal_reason(record) is None
