from src.ai_core.layers.k5_decision import make_decision, make_evidence_decision


def evidence(nli_probs):
    return {"nli_probs": nli_probs, "sim": .95, "sig_rerank": .95, "authority": .95}


def test_support_requires_nli_evidence_not_a_record_label():
    supported = make_evidence_decision([evidence([.95, .02, .03])])
    assert supported["status"] == "ONAY"

    # The deprecated label argument cannot change the compatibility wrapper's
    # result. This protects against re-introducing nearest-record propagation.
    with_true_label = make_decision([.95, .02, .03], .95, db_label=1, sig_rerank=.95)
    with_false_label = make_decision([.95, .02, .03], .95, db_label=0, sig_rerank=.95)
    assert with_true_label == with_false_label


def test_contradiction_is_a_first_class_outcome():
    result = make_evidence_decision([evidence([.03, .02, .95])])
    assert result["status"] == "RED"


def test_retrieval_strength_cannot_override_neutral_nli():
    result = make_evidence_decision([evidence([.05, .90, .05])])
    assert result["status"] == "RET"


def test_conflicting_evidence_abstains():
    result = make_evidence_decision([
        evidence([.88, .04, .08]), evidence([.08, .04, .88]),
    ])
    assert result["status"] == "RET"


def test_e5_asymmetric_abstention_only_blocks_dogru():
    from src.ai_core.layers.k5_decision import make_evidence_decision
    support = [{"nli_probs": [0.90, 0.08, 0.02], "sim": 0.9, "sig_rerank": 0.9, "authority": 0.8,
                "text": "Bakan okul takvimini açıkladı - AA", "source_id": "web_a_0"}]
    refute = [{"nli_probs": [0.02, 0.08, 0.90], "sim": 0.9, "sig_rerank": 0.9, "authority": 0.8,
               "text": "Bakan böyle bir açıklama yapmadı - AA", "source_id": "web_b_0"}]
    base = {"min_evidence_strength": 0, "min_nli_probability": 0, "min_nli_margin": 0, "max_risk": 1}
    assert make_evidence_decision(support, policy=base)["status"] == "ONAY"
    blocked = make_evidence_decision(support, policy=dict(base, approve_min_entailment=0.95))
    assert blocked["status"] == "RET" and blocked["reason"] == "asymmetric_abstention"
    assert make_evidence_decision(refute, policy=dict(base, approve_min_entailment=0.95))["status"] == "RED"
    question = [dict(support[0], text="Bakan okul takvimini mi açıkladı? - AA")]
    assert make_evidence_decision(question, policy=dict(base, approve_block_question_headline=True))["status"] == "RET"
    assert make_evidence_decision(support, policy=dict(base, approve_min_publishers=2))["status"] == "RET"


def test_e5_calibration_threshold():
    from src.ai_core.layers.k5_decision import CALIBRATION_FEATURES, make_evidence_decision
    support = [{"nli_probs": [0.90, 0.08, 0.02], "sim": 0.9, "sig_rerank": 0.9, "authority": 0.8,
                "text": "Bakan okul takvimini açıkladı - AA", "source_id": "web_a_0"}]
    base = {"min_evidence_strength": 0, "min_nli_probability": 0, "min_nli_margin": 0, "max_risk": 1}
    cal = {"coef": [0.0] * len(CALIBRATION_FEATURES), "intercept": 0.0}
    assert make_evidence_decision(support, policy=dict(base, calibration=dict(cal, threshold=0.4)))["p_correct"] == 0.5
    low = make_evidence_decision(support, policy=dict(base, calibration=dict(cal, threshold=0.6)))
    assert low["status"] == "RET" and low["reason"] == "calibrated_confidence"
