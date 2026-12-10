"""Attribution (reported-speech) handling for Turkish claims and evidence.

A news passage that *reports* a claim ("... olduğu iddia edildi", "sosyal
medyada paylaşılan ...") is not evidence that the claim is true.  The NLI
model, however, scores such a passage as entailing the claim, because the
reported proposition is literally present.  On the clean-corpus development
run most wrong DOĞRU verdicts came from exactly this pattern.

Two helpers address it:

* :func:`claim_core` removes the social-media framing that FACTurk claims are
  often written in, so the NLI hypothesis is the proposition itself and not
  "someone shared X".
* :func:`is_attribution_only` flags a passage whose sentence closest to the
  claim reports it as an allegation.  The decision layer must not count such
  a passage as support; it may still count as contradiction (a passage that
  reports a claim and refutes it is a refutation).

The rules are lexical and fixed; they are not fitted to any label.
"""

from __future__ import annotations

import re
from typing import Iterable, List

# Allegation / reporting markers.  ``iddia`` excludes ``iddianame`` (indictment),
# which is ordinary court reporting, not an allegation frame.
_ATTRIBUTION = re.compile(
    r"iddia(?!name)\w*"
    r"|[öo]ne\s+s[üu]r\w*|ileri\s+s[üu]r\w*"
    r"|payla[şs][ıi]l\w*|payla[şs][ıi]m\w*"
    r"|sosyal\s+medya\w*|viral\w*"
    r"|yay[ıi]lan|dola[şs]ıma\s+giren|dola[şs][ıi]ma\s+sokul\w*"
    r"|g[üu]ndem\s+ol\w*|g[üu]ndeme\s+gel\w*"
    r"|s[öo]ylenti\w*|rivayet\w*"
    r"|ger[çc]e[ğg]i\s+yans[ıi]tm\w*",
    re.IGNORECASE,
)

# Leading social-media framing: "Bir X hesabı tarafından 2 Temmuz 2023 tarihinde paylaşılan videonun ..."
_LEADING_FRAME = re.compile(
    r"^\s*(?:bir|baz[ıi])\s+(?:x|twitter|instagram|facebook|tiktok|youtube|telegram|whatsapp|sosyal\s+medya)?\s*"
    r"(?:hesab[ıi]|hesaplar[ıi]|kullan[ıi]c[ıi]s[ıi]|kullan[ıi]c[ıi]lar[ıi]|sayfas[ıi]|grubu)\s+"
    r"taraf[ıi]ndan\s+(?:.{0,40}?\s)?(?:payla[şs][ıi]lan|yay[ıi]nlanan|yap[ıi]lan\s+bir\s+payla[şs][ıi]mda)\s+",
    re.IGNORECASE,
)
_TRAILING_FRAME = re.compile(
    r"\s*(?:oldu[ğg]u\s+)?(?:iddia\s+edildi|iddia\s+ediliyor|[öo]ne\s+s[üu]r[üu]ld[üu]|ileri\s+s[üu]r[üu]ld[üu])\s*[.!]?\s*$",
    re.IGNORECASE,
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+|\n+")
_WORD = re.compile(r"\w+", re.UNICODE)


def claim_core(claim: str) -> str:
    """Return the claim without leading social-media and trailing allegation framing."""
    text = (claim or "").strip()
    core = _TRAILING_FRAME.sub("", _LEADING_FRAME.sub("", text)).strip()
    # Never return an empty or trivially short hypothesis.
    return core if len(_WORD.findall(core)) >= 3 else text


def _stems(text: str) -> set:
    # 5-character prefixes approximate Turkish stems without a morphological analyser.
    return {w[:5] for w in (m.group(0).casefold() for m in _WORD.finditer(text or "")) if len(w) > 3}


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENTENCE_SPLIT.split(text or "") if s and s.strip()]


def closest_sentence(passage: str, claim: str) -> str:
    """The passage sentence sharing the most stems with the claim core."""
    claim_stems = _stems(claim_core(claim))
    best, best_overlap = "", -1
    for sentence in _sentences(passage):
        overlap = len(_stems(sentence) & claim_stems)
        if overlap > best_overlap:
            best, best_overlap = sentence, overlap
    return best


def is_attribution_only(passage: str, claim: str) -> bool:
    """True if the passage's sentence closest to the claim reports it as an allegation."""
    sentence = closest_sentence(passage, claim)
    return bool(sentence and _ATTRIBUTION.search(sentence))


def attribution_flags(passages: Iterable[str], claim: str) -> List[bool]:
    return [is_attribution_only(p, claim) for p in passages]
