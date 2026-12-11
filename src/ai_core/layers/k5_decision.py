"""Evidence-only selective decision policy.

This module deliberately does *not* accept a retrieved record's verdict label.
A corpus label can be useful for training or for a retrieval baseline, but using
it at inference turns an evidence verifier into nearest-record label propagation.
The only inputs here are claim--evidence inference scores and evidence quality
metadata. Thresholds are selected on a held-out development set, never on the
reported test set (see ``scripts/evaluation/fit_selective_policy.py``).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from src.ai_core.layers.constants import STATUS_APPROVE, STATUS_REJECT, STATUS_RETURN
from src.ai_core.layers.k4_nli import IDX_CONTRADICTION, IDX_ENTAILMENT, IDX_NEUTRAL


@dataclass(frozen=True)
class PolicyConfig:
    """Operating point exported by the held-out-development fitting script."""

    min_evidence_strength: float = 0.55
    min_nli_probability: float = 0.50
    min_nli_margin: float = 0.12
    max_risk: float = 0.55
    top_k: int = 3
    # D3 (team notes 2-3): abstention by ranking on the top evidence's reranker
    # probability. 0.0 disables the gate.
    min_top_rerank: float = 0.0
    # Parameter-free direction gate: the aggregated NLI argmax must be
    # entailment or contradiction, not neutral.
    require_non_neutral_argmax: bool = False
    # A passage that only reports the claim as an allegation is not support.
    attribution_guard: bool = False
    # NLI hypothesis is the claim without social-media / allegation framing
    # (applied by the engine, recorded here so the policy file is complete).
    strip_claim_framing: bool = False
    # E4 (team note 4 section 7): a passage whose context (year, place, number,
    # person) conflicts with the claim is not support. "neutral" moves its
    # entailment mass to neutral, "contradiction" to contradiction (the
    # passage becomes a contradiction candidate). Fields: ZAMAN, YER, SAYI, KISI.
    context_mismatch_fields: Tuple[str, ...] = ()
    context_mismatch_mode: str = "off"
    # The same treatment for the engine's existing "critical mismatch" signal
    # (TextAnalysisMixin.akilli_fark_analizi: number/date/place/person
    # difference), computed per passage. "off" keeps the old claim-level
    # tie-breaker.
    critical_mismatch_mode: str = "off"
    # E5 step 2 (docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md §3):
    # extra conditions for a DOĞRU verdict only; a DOĞRU that fails them abstains.
    # A1: aggregated entailment at least this value (0 disables).
    approve_min_entailment: float = 0.0
    # A2: at least this many distinct publishers among entailment-argmax passages (0 disables).
    approve_min_publishers: int = 0
    # A3: no question-form headline among the decision passages.
    approve_block_question_headline: bool = False
    # E5 step 4 (§4): logistic model of P(verdict correct) over CALIBRATION_FEATURES;
    # {"coef": [...], "intercept": b, "threshold": t}. A verdict below t abstains.
    calibration: Optional[Mapping[str, Any]] = None

    @classmethod
    def from_mapping(cls, value: Optional[Mapping[str, Any]]) -> "PolicyConfig":
        if not value:
            return cls()
        names = {field: value[field] for field in cls.__dataclass_fields__ if field in value}
        if "context_mismatch_fields" in names:
            names["context_mismatch_fields"] = tuple(names["context_mismatch_fields"] or ())
        return cls(**names)


CALIBRATION_FEATURES = ("entailment", "contradiction", "neutral", "top_sig_rerank", "n_sources",
                        "any_attribution_only", "web_share", "question_share")

_QUESTION = re.compile(r"\?|\s(?:m[ıiuü])(?:d[ıi]r)?(?=\s|$)", re.IGNORECASE)


def is_question_headline(text: str) -> bool:
    """A headline asking the claim ("... mı?", "... gerçek mi"); short passages only."""
    from src.shared.context_mismatch import strip_publisher_suffix
    text = str(text or "")
    return len(text) <= 200 and bool(_QUESTION.search(strip_publisher_suffix(text)))


def passage_publisher(row: Mapping[str, Any]) -> str:
    """Publisher field, else the " - Publisher" title suffix, else the source document id."""
    if row.get("publisher"):
        return str(row["publisher"]).strip().lower()
    text = str(row.get("text") or "")
    if " - " in text:
        return text.rsplit(" - ", 1)[1].strip().lower()
    source = str(row.get("source_id", ""))
    return source.rsplit("_", 1)[0] if source.startswith("web_") else source


def calibration_features(rows: List[Mapping[str, Any]], scores: Mapping[str, float]) -> List[float]:
    n = max(1, len(rows))
    return [scores["entailment"], scores["contradiction"], scores["neutral"], scores["top_sig_rerank"],
            scores["n_sources"], float(scores["n_attribution_only"] > 0),
            sum(str(r.get("source_id", "")).startswith(("web_", "kurum_", "tuik_", "resmigazete_"))
                for r in rows) / n,
            sum(is_question_headline(r.get("text", "")) for r in rows) / n]


def _clip(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _normalised_weights(evidence: Iterable[Mapping[str, Any]]) -> List[float]:
    """Weight relevance and authority without allowing either to decide a label."""
    raw = []
    for item in evidence:
        relevance = 0.65 * _clip(item.get("sig_rerank")) + 0.35 * _clip(item.get("sim"))
        raw.append(max(0.01, relevance * (0.75 + 0.25 * _clip(item.get("authority", 0.60)))))
    total = sum(raw)
    return [weight / total for weight in raw] if total else []


def _move_entailment(entail: float, neutral: float, contra: float, mode: str) -> tuple:
    if mode == "neutral":
        return 0.0, min(1.0, neutral + entail), contra
    if mode == "contradiction":
        return 0.0, neutral, min(1.0, contra + entail)
    return entail, neutral, contra


def aggregate_evidence(
    evidence: Iterable[Mapping[str, Any]], *, critical_mismatch: bool = False,
    attribution_guard: bool = False, context_mismatch_fields: Iterable[str] = (),
    context_mismatch_mode: str = "off", critical_mismatch_mode: str = "off",
) -> Dict[str, float]:
    """Aggregate NLI from several independently retrieved evidence passages.

    ``critical_mismatch`` is only a tie-breaker for a detected number/date/entity
    discrepancy in an otherwise relevant passage. It cannot create a verdict
    without an NLI-supported, sufficiently strong evidence set.
    """
    rows = list(evidence)
    weights = _normalised_weights(rows)
    if not rows or not weights:
        return {"entailment": 0.0, "contradiction": 0.0, "neutral": 1.0,
                "strength": 0.0, "n_sources": 0.0, "top_sig_rerank": 0.0, "n_attribution_only": 0.0,
                "n_context_mismatch": 0.0}

    entailment = contradiction = neutral = strength = 0.0
    n_attribution = n_mismatch = 0
    fields = set(context_mismatch_fields or ())
    for row, weight in zip(rows, weights):
        probs = row.get("nli_probs")
        probs = [] if probs is None else [float(v) for v in probs]  # numpy arrays have no truth value
        row_entail = _clip(probs[IDX_ENTAILMENT] if len(probs) > IDX_ENTAILMENT else 0.0)
        row_neutral = _clip(probs[IDX_NEUTRAL] if len(probs) > IDX_NEUTRAL else 1.0)
        if row.get("attribution_only"):
            n_attribution += 1
            if attribution_guard:
                row_neutral, row_entail = min(1.0, row_neutral + row_entail), 0.0
        row_contra = _clip(probs[IDX_CONTRADICTION] if len(probs) > IDX_CONTRADICTION else 0.0)
        mismatch = (context_mismatch_mode != "off" and bool(fields & set(row.get("context_conflicts") or ()))) \
            or (critical_mismatch_mode != "off" and bool(row.get("critical_mismatch")))
        if mismatch:
            n_mismatch += 1
            mode = context_mismatch_mode if context_mismatch_mode != "off" and \
                fields & set(row.get("context_conflicts") or ()) else critical_mismatch_mode
            row_entail, row_neutral, row_contra = _move_entailment(row_entail, row_neutral, row_contra, mode)
        entailment += weight * row_entail
        neutral += weight * row_neutral
        contradiction += weight * row_contra
        strength += weight * (0.65 * _clip(row.get("sig_rerank")) +
                              0.20 * _clip(row.get("sim")) +
                              0.15 * _clip(row.get("authority", 0.60)))

    if critical_mismatch and critical_mismatch_mode == "off" and strength >= 0.55:
        contradiction = min(1.0, contradiction + 0.08 * (1.0 - contradiction))

    return {"entailment": entailment, "contradiction": contradiction,
            "neutral": neutral, "strength": strength, "n_sources": float(len(rows)),
            "top_sig_rerank": max(_clip(row.get("sig_rerank")) for row in rows),
            "n_attribution_only": float(n_attribution), "n_context_mismatch": float(n_mismatch)}


def make_evidence_decision(
    evidence: Iterable[Mapping[str, Any]], *, critical_mismatch: bool = False,
    policy: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Return a selective verdict from evidence, without consulting corpus labels."""
    config = PolicyConfig.from_mapping(policy)
    rows = list(evidence)[:config.top_k]
    if config.attribution_guard:
        from src.shared.attribution import is_attribution_only
        rows = [dict(row, attribution_only=row.get("attribution_only",
                     is_attribution_only(str(row.get("text", "")), str(row.get("claim", "")))))
                if row.get("text") else dict(row) for row in rows]
    scores = aggregate_evidence(rows, critical_mismatch=critical_mismatch,
                                attribution_guard=config.attribution_guard,
                                context_mismatch_fields=config.context_mismatch_fields,
                                context_mismatch_mode=config.context_mismatch_mode,
                                critical_mismatch_mode=config.critical_mismatch_mode)
    support, refute = scores["entailment"], scores["contradiction"]
    strongest = max(support, refute)
    margin = abs(support - refute)
    confidence = scores["strength"] * strongest * (1.0 - 0.35 * scores["neutral"])
    risk = 1.0 - confidence

    insufficient = (
        scores["n_sources"] == 0 or scores["strength"] < config.min_evidence_strength
        or strongest < config.min_nli_probability or margin < config.min_nli_margin
        or risk > config.max_risk
        or scores["top_sig_rerank"] < config.min_top_rerank
        or (config.require_non_neutral_argmax and scores["neutral"] >= strongest)
    )
    if insufficient:
        return {"status": STATUS_RETURN, "confidence": round(confidence * 100),
                "risk": round(risk * 100), "reason": "insufficient_evidence_or_policy_risk",
                "evidence": scores, "nli_margin": margin}

    status = STATUS_APPROVE if support > refute else STATUS_REJECT
    reason = "aggregated_nli_evidence"
    if status == STATUS_APPROVE and _blocks_approval(rows, scores, config):
        status, reason = STATUS_RETURN, "asymmetric_abstention"
    p_correct = None
    if config.calibration and status != STATUS_RETURN:
        cal = config.calibration
        z = float(cal["intercept"]) + sum(float(w) * x for w, x in zip(cal["coef"], calibration_features(rows, scores)))
        p_correct = 1.0 / (1.0 + math.exp(-z))
        if p_correct < float(cal["threshold"]):
            status, reason = STATUS_RETURN, "calibrated_confidence"
    return {"status": status, "confidence": round(confidence * 100),
            "risk": round(risk * 100), "reason": reason,
            "evidence": scores, "nli_margin": margin, "p_correct": p_correct}


def _blocks_approval(rows: List[Mapping[str, Any]], scores: Mapping[str, float], config: PolicyConfig) -> bool:
    """E5 step 2: True if a DOĞRU verdict fails one of the asymmetric conditions."""
    if config.approve_min_entailment and scores["entailment"] < config.approve_min_entailment:
        return True
    if config.approve_min_publishers:
        supporting = set()
        for row in rows:
            probs = [float(v) for v in (row.get("nli_probs") if row.get("nli_probs") is not None else [])]
            if len(probs) == 3 and probs[IDX_ENTAILMENT] == max(probs) and not (
                    config.attribution_guard and row.get("attribution_only")):
                supporting.add(passage_publisher(row))
        if len(supporting) < config.approve_min_publishers:
            return True
    if config.approve_block_question_headline and any(is_question_headline(r.get("text", "")) for r in rows):
        return True
    return False


# Compatibility wrapper. ``db_label`` is intentionally ignored; it remains only
# to avoid silently breaking external callers that used the old function.
def make_decision(nli_probs: List[float], sim_score: float, db_label: Optional[int] = None,
                  sig_rerank: float = 0.0, **_: Any) -> Dict[str, Any]:
    return make_evidence_decision([{"nli_probs": nli_probs, "sim": sim_score,
                                    "sig_rerank": sig_rerank, "authority": 0.60}])
