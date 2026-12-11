"""E4: context-mismatch extraction and its use in the K5 decision."""

import pytest

from src.ai_core.layers.k5_decision import PolicyConfig, aggregate_evidence, make_evidence_decision
from src.shared.context_mismatch import conflicts, extract, strip_publisher_suffix


@pytest.mark.parametrize("claim,passage,expected", [
    ("İtalya’daki bir dağda dev tavşan figürünün bulunduğu",
     "Kel Dağı, Türkiye'nin Hatay iline bağlı Yayladağı ilçesinde", {"YER"}),
    ("TOGG’un üretiminin 2027 yılına ertelendiği", "TOGG seri üretimine 2022 sonunda başlayacak - Hürriyet", {"ZAMAN"}),
    ("Hidayet Türkoğlu 60 Bin TL Maaş Alacak", "Hidayet Türkoğlu'nun maaşı 15 bin lira - Memurlar.Net", {"SAYI"}),
    ("Enflasyon yüzde 85 oldu", "TÜİK: enflasyon yüzde 84,4 oldu", set()),
    ("Japonya’da Kürtlerin protestosu", "Japonya’da Kürtlere karşı saldırılar ne düzeyde? - Serbestiyet", set()),
    ("Video İstanbul'daki selden", "Ankara'da sel felaketi", {"YER"}),
    ("Video İstanbul'daki selden", "Türkiye'de sel felaketi", set()),
    ("Kemal Kılıçdaroğlu bunu söyledi", "Konuşmayı yapan Ali Babacan oldu", {"KISI"}),
])
def test_conflicts(claim, passage, expected):
    assert set(conflicts(claim, passage)) == expected


def test_publisher_suffix_is_ignored():
    assert strip_publisher_suffix("Sel felaketi - Kıbrıs Postası") == "Sel felaketi"
    assert extract("Sel felaketi - Kıbrıs Postası")["countries"] == frozenset()


def test_title_case_text_has_no_person_field():
    assert extract("Türkiye Hiçbir IŞİD'liyi Tutuklamadı Diyen Haber")["surnames"] == frozenset()


ROW = {"nli_probs": [0.9, 0.05, 0.05], "sim": 0.9, "sig_rerank": 0.9, "authority": 0.9,
       "context_conflicts": ["ZAMAN"]}


def test_mismatch_off_keeps_support():
    scores = aggregate_evidence([ROW])
    assert scores["entailment"] == pytest.approx(0.9) and scores["n_context_mismatch"] == 0


@pytest.mark.parametrize("mode,entail,neutral,contra", [
    ("neutral", 0.0, 0.95, 0.05), ("contradiction", 0.0, 0.05, 0.95)])
def test_mismatch_modes(mode, entail, neutral, contra):
    scores = aggregate_evidence([ROW], context_mismatch_fields=("ZAMAN",), context_mismatch_mode=mode)
    assert (scores["entailment"], scores["neutral"], scores["contradiction"]) == pytest.approx((entail, neutral, contra))


def test_mismatch_only_on_selected_fields():
    scores = aggregate_evidence([ROW], context_mismatch_fields=("YER",), context_mismatch_mode="contradiction")
    assert scores["entailment"] == pytest.approx(0.9)


def test_critical_mismatch_mode_is_per_passage():
    rows = [ROW | {"context_conflicts": [], "critical_mismatch": True},
            ROW | {"context_conflicts": [], "critical_mismatch": False}]
    scores = aggregate_evidence(rows, critical_mismatch_mode="contradiction")
    assert scores["n_context_mismatch"] == 1
    assert scores["contradiction"] > 0.4 and scores["entailment"] < 0.5
    assert aggregate_evidence(rows)["n_context_mismatch"] == 0


def test_policy_from_json_list():
    config = PolicyConfig.from_mapping({"context_mismatch_fields": ["ZAMAN", "YER"],
                                        "context_mismatch_mode": "neutral"})
    assert config.context_mismatch_fields == ("ZAMAN", "YER")


def test_decision_turns_into_refutation():
    policy = {"min_evidence_strength": 0.0, "min_nli_probability": 0.0, "min_nli_margin": 0.0, "max_risk": 1.0,
              "context_mismatch_fields": ["ZAMAN"], "context_mismatch_mode": "contradiction"}
    assert make_evidence_decision([ROW], policy=policy)["status"] == "RED"
    assert make_evidence_decision([ROW], policy={**policy, "context_mismatch_mode": "off"})["status"] == "ONAY"
