"""Leakage gate: each hard channel is caught, a clean run passes."""

import csv
import json

from src.shared.leakage_gate import claim_day_cutoff, run_gate


def _setup(tmp_path, signals_by_claim, statuses=None):
    claims = tmp_path / "claims.csv"
    with claims.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["benchmark_id", "claim", "date_published"])
        writer.writeheader()
        for cid in signals_by_claim:
            writer.writerow({"benchmark_id": cid, "claim": "x", "date_published": "2024-03-10T14:57:00+03:00"})
    corpus = tmp_path / "corpus.csv"
    with corpus.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "text", "label", "authority", "publisher",
                                                    "source_url", "label_provenance"])
        writer.writeheader()
        writer.writerow({"id": "1", "text": "Haber", "label": "1", "authority": "0.8", "publisher": "AA",
                         "source_url": "https://aa.com.tr/x", "label_provenance": "verified_news_archive"})
        writer.writerow({"id": "2", "text": "İddia yanlış", "label": "0", "authority": "0.8",
                         "publisher": "teyit.org", "source_url": "https://teyit.org/x",
                         "label_provenance": "fact_check_archive"})
    cache = tmp_path / "cache.jsonl"
    evidence = [
        {"id": "web_ok", "text": "Bakan açıkladı - BBC Türkçe", "publisher": "BBC Türkçe",
         "published_at": "2024-03-10T20:30:00+00:00"},
        {"id": "web_late", "text": "Bakan açıkladı - Hürriyet", "publisher": "Hürriyet",
         "published_at": "2024-03-11T09:00:00+03:00"},
        {"id": "web_nodate", "text": "Bakan açıkladı - Sözcü", "publisher": "Sözcü"},
        {"id": "web_fc", "text": "Bakan bunu mu açıkladı? - Doğrula", "publisher": "Doğrula",
         "published_at": "2024-03-09T09:00:00+00:00"},
    ]
    cache.write_text(json.dumps({"key": "k", "evidence": evidence}) + "\n", encoding="utf-8")
    responses = tmp_path / "responses.jsonl"
    with responses.open("w", encoding="utf-8") as handle:
        for cid, ids in signals_by_claim.items():
            status = (statuses or {}).get(cid, "ONAY")
            signals = [{"source_id": sid, "text": ""} for sid in ids]
            handle.write(json.dumps({"claim_id": cid, "response": {"status": status,
                                     "decision": {"evidence_signals": signals}}}) + "\n")
    return responses, claims, corpus, [cache]


def test_cutoff_is_end_of_claim_day():
    assert claim_day_cutoff("2024-03-10T14:57:00+03:00").isoformat() == "2024-03-11T00:00:00+03:00"


def test_clean_run_passes(tmp_path):
    result = run_gate(*_setup(tmp_path, {"C1": ["1", "web_ok"]}))
    assert result["passed"] and result["hard_violations"] == 0
    assert result["decision_passages"] == {"all": 2, "answered": 2}


def test_each_channel_is_caught(tmp_path):
    result = run_gate(*_setup(tmp_path, {"C1": ["web_late"], "C2": ["web_nodate"], "C3": ["web_fc"],
                                         "C4": ["2"], "C5": ["missing"]}, statuses={"C5": "RET"}))
    counts = result["counts"]["all"]
    assert not result["passed"]
    assert counts["after_claim_day"] == 1
    assert counts["undated"] == 1
    assert counts["fact_check_publisher"] == 2  # Doğrula web hit and teyit.org corpus record
    assert counts["not_evidence_record"] == 1
    assert counts["unknown_source"] == 1
    assert result["counts"]["answered"]["unknown_source"] == 0
