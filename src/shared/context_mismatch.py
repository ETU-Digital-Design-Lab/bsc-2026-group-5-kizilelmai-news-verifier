"""E4 (team note 4 section 7): context-mismatch check before NLI.

A false Turkish claim is often a real event moved to the wrong context: an old
video, another country, a distorted number. A passage about the same event
then looks like support to an NLI model. This module extracts four fields from
the claim and from a passage and reports the fields that conflict:

* ``ZAMAN``: both mention years and share none;
* ``YER``: both mention countries and share none, or both mention Turkish
  provinces and share none (a Turkish province also counts as Türkiye);
* ``SAYI``: both mention numbers of the same kind (percent or count >= 10,
  years excluded) and no pair is within 10 %;
* ``KISI``: both mention multi-word proper names and share no surname
  (skipped for title-case text, where every word is capitalised).

Rules only, no model. The decision layer decides what a conflict does
(``k5_decision.PolicyConfig.context_mismatch_*``).
"""

from __future__ import annotations

import re
from typing import Dict, FrozenSet, List, Set, Tuple

FIELDS = ("ZAMAN", "YER", "SAYI", "KISI")

_COUNTRIES = {
    "türkiye": "türkiye", "almanya": "almanya", "fransa": "fransa", "italya": "italya",
    "ispanya": "ispanya", "portekiz": "portekiz", "ingiltere": "ingiltere",
    "birleşik krallık": "ingiltere", "abd": "abd", "amerika": "abd", "amerika birleşik devletleri": "abd",
    "rusya": "rusya", "ukrayna": "ukrayna", "çin": "çin", "japonya": "japonya", "hindistan": "hindistan",
    "pakistan": "pakistan", "afganistan": "afganistan", "iran": "iran", "irak": "irak", "suriye": "suriye",
    "israil": "israil", "filistin": "filistin", "gazze": "filistin", "lübnan": "lübnan", "ürdün": "ürdün",
    "mısır": "mısır", "libya": "libya", "tunus": "tunus", "cezayir": "cezayir", "fas": "fas",
    "suudi arabistan": "suudi arabistan", "katar": "katar", "birleşik arap emirlikleri": "bae", "bae": "bae",
    "yemen": "yemen", "umman": "umman", "kuveyt": "kuveyt", "bahreyn": "bahreyn",
    "azerbaycan": "azerbaycan", "ermenistan": "ermenistan", "gürcistan": "gürcistan",
    "kazakistan": "kazakistan", "özbekistan": "özbekistan", "türkmenistan": "türkmenistan",
    "kırgızistan": "kırgızistan", "yunanistan": "yunanistan", "bulgaristan": "bulgaristan",
    "romanya": "romanya", "sırbistan": "sırbistan", "bosna": "bosna", "arnavutluk": "arnavutluk",
    "kosova": "kosova", "makedonya": "makedonya", "macaristan": "macaristan", "polonya": "polonya",
    "çekya": "çekya", "avusturya": "avusturya", "isviçre": "isviçre", "belçika": "belçika",
    "hollanda": "hollanda", "isveç": "isveç", "norveç": "norveç", "finlandiya": "finlandiya",
    "danimarka": "danimarka", "irlanda": "irlanda", "kanada": "kanada", "meksika": "meksika",
    "brezilya": "brezilya", "arjantin": "arjantin", "şili": "şili", "kolombiya": "kolombiya",
    "venezuela": "venezuela", "küba": "küba", "avustralya": "avustralya", "endonezya": "endonezya",
    "malezya": "malezya", "filipinler": "filipinler", "tayland": "tayland", "vietnam": "vietnam",
    "güney kore": "güney kore", "kuzey kore": "kuzey kore", "bangladeş": "bangladeş", "nepal": "nepal",
    "somali": "somali", "sudan": "sudan", "etiyopya": "etiyopya", "kenya": "kenya", "nijerya": "nijerya",
    "güney afrika": "güney afrika", "kıbrıs": "kıbrıs", "kktc": "kıbrıs", "belarus": "belarus",
    "moldova": "moldova", "hırvatistan": "hırvatistan", "slovakya": "slovakya", "slovenya": "slovenya",
    "letonya": "letonya", "litvanya": "litvanya", "estonya": "estonya", "izlanda": "izlanda",
    "yeni zelanda": "yeni zelanda", "myanmar": "myanmar", "ekvador": "ekvador", "peru": "peru",
}
_PROVINCES = (
    "adana adıyaman afyonkarahisar ağrı amasya ankara antalya artvin aydın balıkesir bilecik bingöl "
    "bitlis bolu burdur bursa çanakkale çankırı çorum denizli diyarbakır edirne elazığ erzincan erzurum "
    "eskişehir gaziantep giresun gümüşhane hakkari hatay ısparta mersin istanbul izmir kars kastamonu "
    "kayseri kırklareli kırşehir kocaeli konya kütahya malatya manisa kahramanmaraş mardin muğla muş "
    "nevşehir niğde rize sakarya samsun siirt sinop sivas tekirdağ tokat trabzon tunceli şanlıurfa "
    "uşak van yozgat zonguldak aksaray bayburt karaman kırıkkale batman şırnak bartın ardahan ığdır "
    "yalova karabük kilis osmaniye düzce"
).split()
_YEAR = re.compile(r"(?<!\d)(19[5-9]\d|20[0-4]\d)(?!\d)")
_NUMBER = re.compile(r"(?<![\w.,])(%\s*)?(\d{1,3}(?:[.]\d{3})+|\d+(?:,\d+)?)(\s*(?:bin|milyon|milyar)\b)?",
                     re.IGNORECASE)
_PERCENT_WORD = re.compile(r"yüzde\s*$", re.IGNORECASE)
_MULTIPLIER = {"bin": 1e3, "milyon": 1e6, "milyar": 1e9}
_TOKEN = re.compile(r"[\wÇĞİÖŞÜçğıöşü]+(?:['’][\wçğıöşü]+)?", re.UNICODE)


def tr_lower(text: str) -> str:
    return str(text or "").replace("I", "ı").replace("İ", "i").lower()


def strip_publisher_suffix(text: str) -> str:
    """Drop the " - Publisher" suffix of a news headline (publisher names hold place names)."""
    if " - " in text:
        head, tail = text.rsplit(" - ", 1)
        if len(tail) <= 40:
            return head
    return text


def _tokens(text: str) -> List[Tuple[str, str]]:
    """(original token without suffix after apostrophe, lowercase) pairs."""
    out = []
    for match in _TOKEN.finditer(text):
        word = re.split(r"['’]", match.group(0))[0]
        out.append((word, tr_lower(word)))
    return out


def _is_title_case(tokens: List[Tuple[str, str]]) -> bool:
    words = [w for w, _ in tokens if w[:1].isalpha()]
    return bool(words) and sum(w[:1].isupper() for w in words) >= 0.9 * len(words)


def _match(lower: str, original: str, name: str) -> bool:
    if lower == name:
        return True
    # Unseparated suffix ("Ankarada"): only for capitalised tokens and longer names.
    return (len(name) >= 4 and original[:1].isupper() and lower.startswith(name)
            and len(lower) - len(name) <= 4)


def extract(text: str) -> Dict[str, object]:
    text = strip_publisher_suffix(str(text or ""))
    tokens = _tokens(text)
    lowers = [lower for _, lower in tokens]
    countries: Set[str] = set()
    provinces: Set[str] = set()
    for i, (original, lower) in enumerate(tokens):
        for n in (3, 2, 1):  # longest multi-word name first
            phrase = " ".join(lowers[i:i + n])
            if n > 1 and phrase in _COUNTRIES:
                countries.add(_COUNTRIES[phrase])
                break
            if n == 1:
                for name, canonical in _COUNTRIES.items():
                    if " " not in name and _match(lower, original, name):
                        countries.add(canonical)
                for name in _PROVINCES:
                    if _match(lower, original, name):
                        provinces.add(name)
    if provinces:
        countries.add("türkiye")

    years = set(_YEAR.findall(text))
    numbers: List[Tuple[str, float]] = []
    for match in _NUMBER.finditer(text):
        raw = match.group(2)
        if _YEAR.fullmatch(raw):
            continue
        value = float(raw.replace(".", "").replace(",", "."))
        multiplier = (match.group(3) or "").strip().lower()
        value *= _MULTIPLIER.get(multiplier, 1.0)
        percent = bool(match.group(1)) or bool(_PERCENT_WORD.search(text[:match.start()]))
        if percent:
            numbers.append(("percent", value))
        elif value >= 10:
            numbers.append(("count", value))

    surnames: Set[str] = set()
    if not _is_title_case(tokens):
        run: List[str] = []
        place_names = set(_COUNTRIES) | set(_PROVINCES)
        for i, (original, lower) in enumerate(tokens + [("", "")]):
            capital = original[:1].isupper() and lower not in place_names and len(original) > 1
            if capital:
                run.append(lower)
                continue
            if len(run) >= 2:
                surnames.add(run[-1])
            run = []
    return {"years": frozenset(years), "countries": frozenset(countries), "provinces": frozenset(provinces),
            "numbers": tuple(numbers), "surnames": frozenset(surnames)}


def _numbers_conflict(claim: tuple, passage: tuple) -> bool:
    for kind in ("percent", "count"):
        a = [v for k, v in claim if k == kind]
        b = [v for k, v in passage if k == kind]
        if a and b and not any(abs(x - y) <= 0.10 * max(abs(x), abs(y)) for x in a for y in b):
            return True
    return False


def conflicts(claim: str, passage: str) -> FrozenSet[str]:
    """Fields on which the passage contradicts the claim's context."""
    c, p = extract(claim), extract(passage)
    found = set()
    if c["years"] and p["years"] and not c["years"] & p["years"]:
        found.add("ZAMAN")
    if (c["countries"] and p["countries"] and not c["countries"] & p["countries"]) or \
            (c["provinces"] and p["provinces"] and not c["provinces"] & p["provinces"]):
        found.add("YER")
    if _numbers_conflict(c["numbers"], p["numbers"]):
        found.add("SAYI")
    if c["surnames"] and p["surnames"] and not c["surnames"] & p["surnames"]:
        found.add("KISI")
    return frozenset(found)
