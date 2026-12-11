"""Tests for the 2026-12-10 leakage remediation: evidence filter, web temporal window and cache."""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.shared.evidence_filter import is_evidence_record, removal_reason
from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever, cites_fact_checker

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "data" / "corpus_snapshots" / "news_only_20261210_v3"


# --- evidence filter -------------------------------------------------------

@pytest.mark.parametrize("record, reason", [
    ({"publisher": "Teyit / Dogruluk Payi Arşivi", "label_provenance": "fact_check_archive"}, "fact_check_verdict"),
    ({"publisher": "teyit.org", "label_provenance": "rss_factcheck_publisher_attributed"}, "fact_check_verdict"),
    ({"publisher": "x", "source_url": "https://www.malumatfurus.org/a", "label_provenance": "verified_news_archive"},
     "fact_check_verdict"),
    ({"publisher": "MIDE22 Research Dataset", "label_provenance": "research_annotated_corpus"},
     "annotated_claim_not_evidence"),
    ({"publisher": "Limon Haber (Clickbait)", "label_provenance": "clickbait_archive"},
     "clickbait_headline_not_evidence"),
    ({"publisher": "", "label_provenance": "unknown"}, "untrusted_provenance:unknown"),
    ({"publisher": "", "label_provenance": float("nan")}, "untrusted_provenance:unknown"),
])
def test_non_evidence_is_removed(record, reason):
    assert removal_reason(record) == reason
    assert not is_evidence_record(record)


@pytest.mark.parametrize("record", [
    {"publisher": "Evrensel", "label_provenance": "verified_news_archive"},
    {"publisher": "aa.com.tr", "source_url": "https://www.aa.com.tr/tr/x", "label_provenance": "rss_factcheck_publisher_attributed"},
    {"publisher": "TRT Haber", "label_provenance": "publisher_assumed_true_not_fact_checked"},
])
def test_news_is_kept(record):
    assert is_evidence_record(record)


def test_v3_snapshot_holds_only_evidence():
    report = json.loads((V3 / "snapshot_report.json").read_text(encoding="utf-8"))
    with (V3 / "corpus.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == report["record_count"]
    assert all(is_evidence_record(r) for r in rows)


def test_authority_table_has_no_fact_checkers():
    from src.ai_core.engine.engine import SOURCE_AUTHORITY_TABLE
    from src.ai_core.layers.constants import SOURCE_AUTHORITY_TABLE as LAYER_TABLE
    for table in (SOURCE_AUTHORITY_TABLE, LAYER_TABLE):
        assert not any(k in key for key in table for k in ("teyit", "malumat", "dogruluk"))


def test_engine_has_no_label_decision_path():
    from src.ai_core.engine.engine import KizilelmaEngine
    assert not hasattr(KizilelmaEngine, "_raw_karar_motoru")
    assert not hasattr(KizilelmaEngine, "_calibrate_decision")


# --- web retrieval ---------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("teyit.org incelemesine göre iddia yanlış", True),
    ("Teyit'in analizine göre görüntü eski", True),
    ("Doğruluk Payı'nın incelemesi", True),
    ("Dezenformasyonla Mücadele Merkezi açıklama yaptı", True),
    ("Bakan haberi teyit etti", False),
    ("Bakanlık açıklama yaptı", False),
])
def test_fact_checker_citation(text, expected):
    assert cites_fact_checker(text) is expected


class _Offline(TemporalWebRetriever):
    """Retriever whose search returns fixed hits; no network."""

    def __init__(self, hits, **kw):
        super().__init__(**kw)
        self._hits = hits
        self.calls = 0

    def search_google_news_rss(self, query, claim_date=None):
        self.calls += 1
        return [dict(h) for h in self._hits] if claim_date else []

    def search_duckduckgo(self, query):
        return []

    def fetch_and_extract_content(self, url):
        return None


def _hit(url, days):
    date = (datetime(2024, 5, 10, tzinfo=timezone.utc) + timedelta(days=days)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    return {"url": url, "title": "x" * 80, "snippet": "Bakanlık konuyla ilgili açıklama yaptı " + "y" * 60,
            "date": date, "source": "aa.com.tr"}


def test_temporal_window_drops_post_verdict_and_undated(tmp_path):
    hits = [_hit("https://aa.com.tr/before", -3), _hit("https://aa.com.tr/same", 0),
            _hit("https://aa.com.tr/after", 2), {**_hit("https://aa.com.tr/nodate", 0), "date": ""}]
    r = _Offline(hits, max_days_after_claim=0, allow_undated=False)
    urls = [h["url"] for h in r.search_news("q", claim_date="2024-05-10")]
    assert urls == ["https://aa.com.tr/before", "https://aa.com.tr/same"]


def test_temporal_window_never_falls_back_to_unfiltered():
    r = _Offline([_hit("https://aa.com.tr/after", 5)], max_days_after_claim=0, allow_undated=False)
    assert r.search_news("q", claim_date="2024-05-10") == []


def test_cache_record_then_replay(tmp_path):
    cache = tmp_path / "web.jsonl"
    rec = _Offline([_hit("https://aa.com.tr/a", 0)], cache_path=str(cache), cache_mode="record")
    first = rec.search_evidence("Bakanlık açıklama yaptı mı", claim_date="2024-05-10")
    assert first and all("label" not in c for c in first)
    assert rec.cache_stats["recorded"] == 1

    replay = _Offline([], cache_path=str(cache), cache_mode="replay")
    again = replay.search_evidence("Bakanlık açıklama yaptı mı", claim_date="2024-05-10")
    assert again == first
    assert replay.calls == 0
    assert replay.search_evidence("başka iddia", claim_date="2024-05-10") == []
    assert replay.calls == 0 and replay.cache_stats["misses"] == 1


def test_cache_mode_requires_path():
    with pytest.raises(ValueError):
        TemporalWebRetriever(cache_mode="replay")


def test_k5_accepts_numpy_nli_probs():
    import numpy as np
    from src.ai_core.layers.k5_decision import make_evidence_decision
    probs = np.array([0.9, 0.05, 0.05], dtype=np.float32)
    decision = make_evidence_decision([{"nli_probs": probs, "sim": 0.9, "sig_rerank": 0.9, "authority": 0.9}])
    assert decision["status"] in {"ONAY", "RED", "RET"}


@pytest.mark.parametrize("publisher,title,expected", [
    ("Doğrula", "Video, X'i mi gösteriyor? - Doğrula", True),
    ("", "Obama ailesinin fotoğrafı Epstein adasında mı çekildi? - Doğrula", True),
    ("teyit.org", "Başlık", True),
    ("Malumatfuruş", "Başlık", True),
    ("Evrim Ağacı", "Başlık", True),
    ("BirGün Gazetesi", "Yeni kimlik kartlarına yıllık ücret getirildi - BirGün Gazetesi", False),
    ("Yeni Şafak", "İletişim Başkanlığı iddiayı yalanladı - Yeni Şafak", False),
    ("Doğruluk Haber", "Doğruluk Haber", False),
])
def test_fact_check_publisher(publisher, title, expected):
    from src.ai_core.layers.k2_web_retrieval import is_fact_check_publisher
    assert is_fact_check_publisher(publisher, title) is expected


def test_replayed_cache_drops_fact_check_publishers(tmp_path, monkeypatch):
    import json
    monkeypatch.delenv("KIZILELMAI_WEB_KEEP_FACT_CHECK_PUBLISHERS", raising=False)
    cache = tmp_path / "cache.jsonl"
    retriever = TemporalWebRetriever(cache_path=str(cache), cache_mode="replay")
    key = retriever.cache_key("iddia", "2023-01-01")
    evidence = [{"id": "a", "text": "Soru mu? - Doğrula", "publisher": "Doğrula", "published_at": "2022-12-30"},
                {"id": "b", "text": "Haber - AA", "publisher": "AA", "published_at": "2022-12-30"}]
    cache.write_text(json.dumps({"key": key, "evidence": evidence}) + "\n", encoding="utf-8")
    retriever = TemporalWebRetriever(cache_path=str(cache), cache_mode="replay")
    assert [c["id"] for c in retriever.search_evidence("iddia", "2023-01-01")] == ["b"]
    monkeypatch.setenv("KIZILELMAI_WEB_KEEP_FACT_CHECK_PUBLISHERS", "1")
    retriever = TemporalWebRetriever(cache_path=str(cache), cache_mode="replay")
    assert [c["id"] for c in retriever.search_evidence("iddia", "2023-01-01")] == ["a", "b"]


def test_date_cutoff_is_the_end_of_the_claim_day(monkeypatch):
    monkeypatch.delenv("KIZILELMAI_WEB_LEGACY_DATE_CUTOFF", raising=False)
    retriever = TemporalWebRetriever(max_days_after_claim=0, allow_undated=False)
    evidence = [{"id": "same_day_later", "published_at": "Tue, 08 Apr 2025 20:00:00 GMT"},
                {"id": "next_day", "published_at": "Wed, 09 Apr 2025 07:00:00 GMT"},
                {"id": "before", "published_at": "Mon, 07 Apr 2025 07:00:00 GMT"},
                {"id": "undated", "published_at": ""}]
    kept = retriever._drop_after_cutoff(evidence, "2025-04-08T14:57:29+00:00")
    assert [c["id"] for c in kept] == ["same_day_later", "before"]
    monkeypatch.setenv("KIZILELMAI_WEB_LEGACY_DATE_CUTOFF", "1")
    legacy = TemporalWebRetriever(max_days_after_claim=0, allow_undated=False)
    assert len(legacy._drop_after_cutoff(evidence, "2025-04-08T14:57:29+00:00")) == 4
