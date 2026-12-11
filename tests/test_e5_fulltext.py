"""E5 step 1: full-text store, leak checks and failed searches."""

import json

from src.ai_core.layers.k2_fulltext import FullTextStore, best_paragraphs, cache_line, split_paragraphs
from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever
from src.shared.leakage_gate import check_passage, claim_day_cutoff, load_cache_records

HIT = {"id": "web_abc_0", "text": "Bakan yeni okul takvimini açıkladı - Hürriyet", "publisher": "Hürriyet",
       "published_at": "2024-03-09T08:00:00+00:00", "source_url": "https://news.google.com/rss/articles/x"}
PARAS = ["Milli Eğitim Bakanı yeni okul takvimini bugün açıkladı ve okullar eylülde açılacak.",
         "Hava durumu raporuna göre hafta sonu yağmur bekleniyor ve sıcaklık düşecek.",
         "Takvime göre yarıyıl tatili iki hafta sürecek, bakan okul takvimini ayrıntılı anlattı."]


def _write(tmp_path, record):
    path = tmp_path / "ft.jsonl"
    path.write_text(cache_line(record, HIT) + "\n", encoding="utf-8")
    return path


def _record(**over):
    record = {"id": "web_abc_0", "google_url": HIT["source_url"], "decoded_url": "https://hurriyet.com.tr/a",
              "text_source": "live", "page_date": "2024-03-09", "wayback_timestamp": None,
              "paragraphs": PARAS, "fact_check_domain": False, "error": None}
    record.update(over)
    return record


def test_split_and_rank():
    assert split_paragraphs("kısa\n" + PARAS[0]) == [PARAS[0]]
    assert best_paragraphs("Bakan okul takvimini açıkladı", PARAS) == [0, 2]


def test_expand_adds_paragraphs_and_drops_fact_check_domain(tmp_path):
    store = FullTextStore(_write(tmp_path, _record()))
    out = store.expand("Bakan okul takvimini açıkladı", [dict(HIT)])
    assert [c["id"] for c in out] == ["web_abc_0", "web_abc_0_p0", "web_abc_0_p2"]
    assert out[1]["published_at"] == HIT["published_at"]
    store = FullTextStore(_write(tmp_path, _record(fact_check_domain=True, paragraphs=[])))
    assert store.expand("Bakan okul takvimini açıkladı", [dict(HIT)]) == []


def test_gate_checks_content_date(tmp_path):
    cutoff = claim_day_cutoff("2024-03-09T10:00:00+03:00")
    ok = load_cache_records([_write(tmp_path, _record())])
    assert check_passage("web_abc_0_p0", "", cutoff, {}, ok)[0] == []
    late_live = load_cache_records([_write(tmp_path, _record(page_date="2024-03-12"))])
    assert check_passage("web_abc_0_p0", "", cutoff, {}, late_live)[0] == ["after_claim_day"]
    late_wb = load_cache_records([_write(tmp_path, _record(text_source="wayback", page_date=None,
                                                          wayback_timestamp="20240309220000"))])
    assert check_passage("web_abc_0_p0", "", cutoff, {}, late_wb)[0] == ["after_claim_day"]


def test_failed_search_is_not_cached(tmp_path, monkeypatch):
    cache = tmp_path / "web.jsonl"
    retriever = TemporalWebRetriever(cache_path=str(cache), cache_mode="record")

    class Down:
        status_code = 503
        content = b""

    monkeypatch.setattr(retriever.session, "get", lambda *a, **k: Down())
    monkeypatch.setattr(retriever, "search_duckduckgo", lambda q: [])
    assert retriever.search_evidence("Bakan okul takvimini açıkladı", "2024-03-09") == []
    assert not cache.exists() or cache.read_text(encoding="utf-8").strip() == ""
    assert retriever.cache_stats["unavailable"] == 1
