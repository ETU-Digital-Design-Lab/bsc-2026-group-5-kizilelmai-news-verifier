"""E3 (team note 4 section 6): additional primary evidence sources.

Each source is measured on its own, added to the news search of K-2:

* ``resmigazete``: the Official Gazette's daily table of contents for the
  ``RG_WINDOW_DAYS`` days up to the claim date. The pages are immutable and
  dated by the issue, so no publication-date guess is involved.
* ``tuik``: Google News restricted to TÜİK domains, published before the
  claim date. The bulletin pages are a JavaScript application, so only the
  indexed titles are available.
* ``kurum``: Google News restricted to ``gov.tr`` (ministries and agencies),
  published before the claim date. The Official Gazette, TÜİK and the state
  disinformation units (DMM, İletişim Başkanlığı) are excluded: the latter
  publish verdicts, not evidence.
* ``vikipedi``: Turkish Wikipedia, the revision of each article that was live
  at the claim date. The article choice uses today's search index; the text is
  the old revision.

A candidate has the same fields as a K-2 news candidate; the engine reranks
them together. Results are cached per source (record / replay) like K-2.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import threading
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

SOURCES = ("resmigazete", "tuik", "kurum", "vikipedi")
RG_WINDOW_DAYS = 30
MAX_PER_SOURCE = 5
USER_AGENT = "fact-check-evaluation-research/0.1 (python-requests; serial, throttled)"
WIKI_MIN_INTERVAL_S = 2.0
GOOGLE_MIN_INTERVAL_S = 3.0
BROWSER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                 "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
GOOGLE_SITE_QUERY = {
    "tuik": "(site:tuik.gov.tr OR site:data.tuik.gov.tr OR site:veriportali.tuik.gov.tr)",
    "kurum": "site:gov.tr -site:resmigazete.gov.tr -site:tuik.gov.tr -site:dmm.gov.tr -site:iletisim.gov.tr",
}
_VERDICT_PUBLISHER = re.compile(r"dezenformasyon|ileti[sş]im ba[sş]kanl|\bdmm\b", re.IGNORECASE)
_WORD = re.compile(r"\w+", re.UNICODE)
# Notice sections and exchange-rate tables appear in every issue.
_RG_BOILERPLATE = re.compile(r"İlânlar|İlanlar|Merkez Bankasınca|Resmî Gazete'de bugün|Tarihli ve \d+ Sayılı", re.I)


class SourceUnavailable(Exception):
    """The source could not be reached; the result must not be cached as 'no evidence'."""


def _stems(text: str) -> set:
    """Five-letter prefixes of content words: a crude Turkish stemmer for overlap."""
    return {w[:5] for w in (m.lower() for m in _WORD.findall(text or "")) if len(w) >= 4 and not w.isdigit()}


def _top_by_overlap(claim: str, passages: List[str], limit: int, min_overlap: int = 2) -> List[str]:
    claim_stems = _stems(claim)
    scored = [(len(claim_stems & _stems(p)), i, p) for i, p in enumerate(passages)]
    scored = [s for s in scored if s[0] >= min_overlap]
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [p for _, _, p in scored[:limit]]


def _parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        from dateutil import parser as date_parser
        parsed = date_parser.parse(str(value))
    except Exception:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class ExtraSourceRetriever:
    def __init__(self, source: str, cache_path: Optional[str] = None, cache_mode: str = "off",
                 timeout: int = 10):
        if source not in SOURCES:
            raise ValueError(f"Unknown extra source: {source}")
        if cache_mode not in {"off", "record", "replay"}:
            raise ValueError(f"Unknown cache mode: {cache_mode}")
        self.source, self.cache_path, self.cache_mode, self.timeout = source, cache_path, cache_mode, timeout
        self.session = requests.Session()
        self._lock = threading.Lock()
        self._cache: Dict[str, List[Dict[str, Any]]] = {}
        self._rg_pages: Dict[str, List[str]] = {}
        self.stats = {"hits": 0, "misses": 0, "recorded": 0, "failed": 0}
        if cache_path and os.path.exists(cache_path):
            with open(cache_path, encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        entry = json.loads(line)
                        self._cache[entry["key"]] = entry["evidence"]

    @classmethod
    def from_env(cls) -> Optional["ExtraSourceRetriever"]:
        source = os.environ.get("KIZILELMAI_EXTRA_SOURCE", "").strip()
        if not source:
            return None
        return cls(source, cache_path=os.environ.get("KIZILELMAI_EXTRA_CACHE") or None,
                   cache_mode=os.environ.get("KIZILELMAI_EXTRA_CACHE_MODE", "off"))

    def cache_key(self, claim: str, claim_date: Optional[str]) -> str:
        config = {"source": self.source, "claim": claim, "date": claim_date or "",
                  "rg_window": RG_WINDOW_DAYS, "max": MAX_PER_SOURCE}
        return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def search(self, claim: str, claim_date: Optional[str]) -> List[Dict[str, Any]]:
        # Without a claim date nothing can be shown to precede the verdict.
        if _parse_date(claim_date) is None:
            return []
        key = self.cache_key(claim, claim_date)
        if self.cache_mode != "off":
            with self._lock:
                cached = self._cache.get(key)
            if cached is not None:
                self.stats["hits"] += 1
                return [dict(c) for c in cached]
            self.stats["misses"] += 1
            if self.cache_mode == "replay":
                return []
        try:
            evidence = getattr(self, f"_search_{self.source}")(claim, _parse_date(claim_date))
        except SourceUnavailable:
            self.stats["failed"] += 1
            return []
        if self.cache_mode == "record":
            with self._lock:
                self._cache[key] = evidence
                with open(self.cache_path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"key": key, "source": self.source, "claim": claim,
                                             "claim_date": claim_date, "evidence": evidence},
                                            ensure_ascii=False) + "\n")
                self.stats["recorded"] += 1
        return evidence

    @staticmethod
    def _candidate(source: str, text: str, url: str, publisher: str, published_at: str,
                   index: int) -> Dict[str, Any]:
        doc = hashlib.sha1(f"{url}|{text}".encode("utf-8")).hexdigest()[:10]
        return {"id": f"{source}_{doc}_{index}", "text": text, "sim": 0.85, "rerank_score": 1.5,
                "sig_rerank": 0.82, "authority": 0.98, "source_url": url, "publisher": publisher,
                "published_at": published_at, "evidence_id": f"{source}_{doc}",
                "label_provenance": f"e3_{source}"}

    # --- Resmî Gazete ---------------------------------------------------------
    def _rg_items(self, day: datetime) -> List[str]:
        stamp = day.strftime("%Y%m%d")
        with self._lock:
            if stamp in self._rg_pages:
                return self._rg_pages[stamp]
        url = f"https://www.resmigazete.gov.tr/eskiler/{day:%Y}/{day:%m}/{stamp}.htm"
        items: List[str] = []
        try:
            response = self.session.get(url, timeout=self.timeout, headers={"User-Agent": BROWSER_AGENT})
            if response.status_code not in (200, 404):
                raise SourceUnavailable(f"{url}: HTTP {response.status_code}")
            if response.status_code == 200:
                page = response.content.decode("windows-1254", errors="ignore")
                page = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S | re.I)
                text = html.unescape(re.sub(r"<[^>]+>", " ", page))
                text = re.sub(r"\s+", " ", text)
                # Entries are separated by dashes ("––") or follow section headings.
                for part in re.split(r"[–—-]{2,}|\b(?:YÖNETMELİKLER|TEBLİĞLER|KURUL KARARLARI|"
                                     r"CUMHURBAŞKANI KARARLARI|GENELGELER|İLÂN BÖLÜMÜ)\b", text):
                    part = part.strip(" .")
                    if 25 <= len(part) <= 600 and not _RG_BOILERPLATE.search(part):
                        items.append(part)
        except requests.RequestException as error:
            raise SourceUnavailable(str(error)) from error
        with self._lock:
            self._rg_pages[stamp] = items
        return items

    def _search_resmigazete(self, claim: str, claim_date: datetime) -> List[Dict[str, Any]]:
        passages, dated = [], {}
        for offset in range(RG_WINDOW_DAYS + 1):
            day = claim_date - timedelta(days=offset)
            for item in self._rg_items(day):
                passages.append(item)
                dated.setdefault(item, day)
        chosen = _top_by_overlap(claim, passages, MAX_PER_SOURCE)
        return [self._candidate("resmigazete", f"Resmî Gazete ({dated[p]:%d.%m.%Y}): {p}",
                                f"https://www.resmigazete.gov.tr/eskiler/{dated[p]:%Y/%m/%Y%m%d}.htm",
                                "Resmî Gazete", dated[p].isoformat(), i) for i, p in enumerate(chosen)]

    # --- Google News, site-restricted (TÜİK, kurumlar) ------------------------
    def _google_site(self, claim: str, claim_date: datetime) -> List[Dict[str, Any]]:
        from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever, is_fact_check_publisher
        query = TemporalWebRetriever.extract_clean_query(TemporalWebRetriever.__new__(TemporalWebRetriever), claim)
        if not query:
            return []
        before = (claim_date + timedelta(days=1)).strftime("%Y-%m-%d")
        search = f"{query} {GOOGLE_SITE_QUERY[self.source]} before:{before}"
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(search)
               + "&hl=tr&gl=TR&ceid=TR:tr")
        import time
        for attempt in range(4):
            with self._google_lock:
                wait = self._google_last[0] + GOOGLE_MIN_INTERVAL_S - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                try:
                    response = self.session.get(url, timeout=self.timeout, headers={"User-Agent": BROWSER_AGENT})
                except requests.RequestException as error:
                    raise SourceUnavailable(str(error)) from error
                finally:
                    self._google_last[0] = time.monotonic()
            if response.status_code == 429:
                time.sleep(60 * (attempt + 1))
                continue
            break
        if response.status_code != 200:
            raise SourceUnavailable(f"Google News: HTTP {response.status_code}")
        try:
            items = ET.fromstring(response.content).findall(".//item")
        except ET.ParseError as error:
            raise SourceUnavailable(str(error)) from error
        out: List[Dict[str, Any]] = []
        for item in items:
            title = (item.findtext("title") or "").strip()
            source = item.find("source")
            publisher = (source.text or "") if source is not None else ""
            site = (source.get("url", "") if source is not None else "").lower()
            published = _parse_date(item.findtext("pubDate"))
            if published is None or published >= claim_date + timedelta(days=1):
                continue
            if any(bad in site for bad in ("dmm.gov.tr", "iletisim.gov.tr", "resmigazete.gov.tr")) \
                    or (self.source == "kurum" and "tuik.gov.tr" in site):
                continue
            if _VERDICT_PUBLISHER.search(publisher) or _VERDICT_PUBLISHER.search(title) \
                    or is_fact_check_publisher(publisher, title):
                continue
            if len(title) < 25:
                continue
            out.append(self._candidate(self.source, title, site or item.findtext("link") or "",
                                       publisher, published.isoformat(), len(out)))
            if len(out) >= MAX_PER_SOURCE:
                break
        return out

    _google_lock = threading.Lock()
    _google_last = [0.0]
    _search_tuik = _google_site
    _search_kurum = _google_site

    # --- Vikipedi -------------------------------------------------------------
    _wiki_lock = threading.Lock()
    _wiki_last = [0.0]

    def _wiki(self, **params: Any) -> Dict[str, Any]:
        """Serial, throttled API call (Wikimedia etiquette); backs off on 429."""
        import time
        params = {"format": "json", "formatversion": 2, "maxlag": 5, **params}
        for attempt in range(6):
            # Request starts are spaced by WIKI_MIN_INTERVAL_S; up to a few requests
            # may be in flight (one per worker thread).
            with self._wiki_lock:
                start = max(time.monotonic(), self._wiki_last[0] + WIKI_MIN_INTERVAL_S)
                self._wiki_last[0] = start
            if start > time.monotonic():
                time.sleep(start - time.monotonic())
            response = requests.get("https://tr.wikipedia.org/w/api.php", params=params,
                                    timeout=self.timeout, headers={"User-Agent": USER_AGENT})
            if response.status_code == 429 or "maxlag" in response.text[:200]:
                time.sleep(float(response.headers.get("Retry-After", 5 * (attempt + 1))))
                continue
            response.raise_for_status()
            return response.json()
        raise SourceUnavailable("Wikipedia API kept rate-limiting")

    @staticmethod
    def _wikitext_paragraphs(wikitext: str) -> List[str]:
        text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", " ", wikitext, flags=re.S | re.I)
        for _ in range(4):  # nested templates and tables
            text = re.sub(r"\{\{[^{}]*\}\}|\{\|[^{}]*?\|\}", " ", text, flags=re.S)
        text = re.sub(r"\[\[(?:Dosya|File|Kategori|Category|Resim|Image):[^\]]*\]\]", " ", text, flags=re.I)
        text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
        text = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", text)
        text = re.sub(r"'{2,}|<[^>]+>", "", text)
        paragraphs = []
        for block in re.split(r"\n\s*\n", text):
            block = re.sub(r"\s+", " ", html.unescape(block)).strip()
            if len(block) >= 60 and not block.startswith(("=", "*", "|", "!", "#")):
                paragraphs.append(block)
        return paragraphs

    def _search_vikipedi(self, claim: str, claim_date: datetime) -> List[Dict[str, Any]]:
        from src.ai_core.layers.k2_web_retrieval import TURKISH_STOPWORDS
        from src.shared.attribution import claim_core
        # Full-text search ANDs every word and finds nothing for most claims;
        # OR over the content words lets the search engine rank by overlap.
        words = [re.split(r"['’]", w)[0] for w in re.findall(r"[\w'’]+", claim_core(claim))]
        words = [w for w in words if w.lower() not in TURKISH_STOPWORDS and len(w) > 2][:10]
        if not words:
            return []
        try:
            titles = [hit["title"] for hit in self._wiki(action="query", list="search",
                                                         srsearch=" OR ".join(words), srlimit=2)["query"]["search"]]
            paragraphs: List[tuple] = []
            for title in titles:
                pages = self._wiki(action="query", prop="revisions", titles=title, rvlimit=1, rvdir="older",
                                   rvstart=claim_date.strftime("%Y-%m-%dT%H:%M:%SZ"), rvslots="main",
                                   rvprop="ids|timestamp|content")["query"]["pages"]
                revisions = pages[0].get("revisions") if pages else None
                if not revisions:
                    continue  # the article did not exist at the claim date
                revision = revisions[0]
                wikitext = revision.get("slots", {}).get("main", {}).get("content", "")
                for para in self._wikitext_paragraphs(wikitext):
                    paragraphs.append((para[:600], title, {"revid": revision["revid"],
                                                           "timestamp": revision["timestamp"]}))
        except (requests.RequestException, KeyError, ValueError) as error:
            raise SourceUnavailable(str(error)) from error
        chosen = _top_by_overlap(claim, [p for p, _, _ in paragraphs], MAX_PER_SOURCE)
        meta = {p: (t, r) for p, t, r in paragraphs}
        return [self._candidate("vikipedi", f"{meta[p][0]} (Vikipedi): {p}",
                                f"https://tr.wikipedia.org/w/index.php?oldid={meta[p][1]['revid']}",
                                "Vikipedi", meta[p][1]["timestamp"], i) for i, p in enumerate(chosen)]
