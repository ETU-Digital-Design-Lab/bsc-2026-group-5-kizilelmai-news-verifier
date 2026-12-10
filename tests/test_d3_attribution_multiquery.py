"""D3: attribution guard, claim-core hypothesis, rerank gate and multi-query search."""

from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever
from src.ai_core.layers.k5_decision import aggregate_evidence, make_evidence_decision
from src.shared.attribution import claim_core, is_attribution_only

SUPPORT = [0.9, 0.08, 0.02]  # entailment, neutral, contradiction
REFUTE = [0.02, 0.08, 0.9]
NEUTRAL = [0.1, 0.8, 0.1]
OPEN = {"min_evidence_strength": 0.0, "min_nli_probability": 0.0, "min_nli_margin": 0.0, "max_risk": 1.0}


def _row(probs, sig=0.8, **extra):
    return {"nli_probs": probs, "sim": 0.8, "sig_rerank": sig, "authority": 0.9, **extra}


def test_claim_core_strips_social_media_and_allegation_framing():
    claim = ("Bir X hesabı tarafından 2 Temmuz 2023 tarihinde paylaşılan videonun "
             "Fransa'da kundaklanan otomobilleri gösterdiği iddia edildi")
    assert claim_core(claim) == "videonun Fransa'da kundaklanan otomobilleri gösterdiği"


def test_claim_core_keeps_short_or_unframed_claims():
    assert claim_core("Pentagon'un UFO görüntüleri yayınladığı") == "Pentagon'un UFO görüntüleri yayınladığı"
    assert claim_core("iddia edildi") == "iddia edildi"


def test_attribution_detected_in_closest_sentence_only():
    claim = "ABB'nin Kavaklı otobüs hattını iptal ettiği"
    reported = "Hava güzeldi. Sosyal medyada paylaşılan iddiaya göre ABB Kavaklı otobüs hattını iptal etti."
    stated = "ABB, Kavaklı otobüs hattını 3 Eylül itibarıyla iptal ettiğini açıkladı. İddialar gündemde."
    assert is_attribution_only(reported, claim)
    assert not is_attribution_only(stated, claim)


def test_indictment_is_not_an_allegation_frame():
    claim = "Savcılığın eski belediye başkanı hakkında iddianame hazırladığı"
    assert not is_attribution_only("Savcılık eski belediye başkanı hakkında iddianame hazırladı.", claim)


def test_attribution_guard_turns_support_into_neutral_but_keeps_refutation():
    rows = [_row(SUPPORT, attribution_only=True)]
    assert aggregate_evidence(rows)["entailment"] > 0.8
    guarded = aggregate_evidence(rows, attribution_guard=True)
    assert guarded["entailment"] == 0.0 and guarded["neutral"] > 0.9
    refuting = aggregate_evidence([_row(REFUTE, attribution_only=True)], attribution_guard=True)
    assert refuting["contradiction"] > 0.8


def test_guard_flags_passages_from_text_when_not_precomputed():
    row = _row(SUPPORT, text="İddiaya göre ABB Kavaklı otobüs hattını iptal etti.",
               claim="ABB'nin Kavaklı otobüs hattını iptal ettiği")
    assert make_evidence_decision([row], policy=OPEN)["status"] == "ONAY"
    assert make_evidence_decision([row], policy={**OPEN, "attribution_guard": True,
                                                 "require_non_neutral_argmax": True})["status"] == "RET"


def test_rerank_gate_and_neutral_gate():
    assert make_evidence_decision([_row(SUPPORT, sig=0.4)], policy={**OPEN, "min_top_rerank": 0.5})["status"] == "RET"
    assert make_evidence_decision([_row(SUPPORT, sig=0.6)], policy={**OPEN, "min_top_rerank": 0.5})["status"] == "ONAY"
    assert make_evidence_decision([_row(NEUTRAL)], policy=OPEN)["status"] != "RET"
    assert make_evidence_decision([_row(NEUTRAL)], policy={**OPEN, "require_non_neutral_argmax": True})["status"] == "RET"


def test_top_sig_rerank_is_max_over_rows():
    scores = aggregate_evidence([_row(SUPPORT, sig=0.3), _row(SUPPORT, sig=0.7)])
    assert abs(scores["top_sig_rerank"] - 0.7) < 1e-9


def test_build_queries_adds_entity_query():
    queries = TemporalWebRetriever(multi_query=True).build_queries(
        "İngiltere'de COVID-19 aşısı olduktan sonra düşük yapan kadın sayısı %366 arttı")
    assert len(queries) == 3 and len(set(queries)) == 3
    assert queries[1].startswith("İngiltere") and "366" in queries[1]


def test_multi_query_cache_key_differs_and_single_key_unchanged():
    single = TemporalWebRetriever(multi_query=False)
    multi = TemporalWebRetriever(multi_query=True)
    key_args = ("Bir iddia metni burada", "2024-01-01")
    assert single.cache_key(*key_args) != multi.cache_key(*key_args)
    # Single-query keys must match those recorded before multi-query existed.
    import hashlib, json
    config = {"claim": key_args[0], "date": key_args[1], "max_days_after": 0, "allow_undated": False,
              "max_results": 5, "max_chunks": 3}
    legacy = hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    assert single.cache_key(*key_args) == legacy


def test_multi_query_merges_round_robin_without_duplicates(monkeypatch):
    retriever = TemporalWebRetriever(multi_query=True)
    hits = {q: [{"url": f"{q}-{i}"} for i in range(2)] for q in ("a", "b")}
    hits["b"].insert(0, {"url": "a-0"})
    monkeypatch.setattr(retriever, "build_queries", lambda claim: ["a", "b"])
    monkeypatch.setattr(retriever, "search_news", lambda q, claim_date=None: hits[q])
    merged = [h["url"] for h in retriever._multi_query_hits("x", None)]
    assert merged == ["a-0", "a-1", "b-0", "b-1"]
