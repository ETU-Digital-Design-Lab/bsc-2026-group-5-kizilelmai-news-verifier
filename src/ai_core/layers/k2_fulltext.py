"""Leak-safe full text for web hits (E5 step 1, docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md §5).

Google News hits carry only a headline. This module adds article paragraphs,
but only from a copy of the page that existed by the end of the claim day:

1. the news.google.com link is decoded to the publisher URL;
2. a decoded URL on a fact-checking domain marks the hit for removal;
3. the live page is used if its latest date (``htmldate``, ``original_date=False``,
   which prefers the modification date) is on or before the claim day;
4. otherwise the latest Wayback Machine capture before the end of the claim day;
5. otherwise no full text (the headline stays, as before).

Records are kept in a JSONL cache keyed by the web hit id (record/replay).
Each record also carries an ``evidence`` list of paragraph passages, so the
leakage gate can resolve their ids like any other cache.

Environment: ``KIZILELMAI_WEB_FULLTEXT_CACHE`` (path). The engine only reads
the cache; ``scripts/evaluation/warm_fulltext.py`` records it.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

import requests

USER_AGENT = "Mozilla/5.0 (compatible; fact-check-evaluation-research/0.1)"
MIN_PARAGRAPH = 40
MAX_PARAGRAPH = 600
MAX_PARAGRAPHS_STORED = 40
PARAGRAPHS_PER_HIT = 3
WAYBACK_MIN_INTERVAL_S = 1.0


def _stems(text: str) -> set:
    from src.ai_core.layers.k2_extra_sources import _stems as stems
    return stems(text)


def claim_day_end(claim_date: Optional[str]) -> Optional[datetime]:
    from src.shared.leakage_gate import claim_day_cutoff
    return claim_day_cutoff(claim_date)


def split_paragraphs(text: str) -> List[str]:
    out = []
    for raw in (text or "").split("\n"):
        para = " ".join(raw.split())
        if len(para) < MIN_PARAGRAPH:
            continue
        out.append(para[:MAX_PARAGRAPH])
        if len(out) >= MAX_PARAGRAPHS_STORED:
            break
    return out


def best_paragraphs(claim: str, paragraphs: List[str], k: int = PARAGRAPHS_PER_HIT) -> List[int]:
    """Indexes of the k paragraphs with the largest stem overlap with the claim (overlap >= 2)."""
    claim_stems = _stems(claim)
    scored = [(len(claim_stems & _stems(p)), -i, i) for i, p in enumerate(paragraphs)]
    scored = [s for s in scored if s[0] >= 2]
    return [i for _, _, i in sorted(scored, reverse=True)[:k]]


class FullTextFetcher:
    """Network side: decode, check the page date, fall back to Wayback."""

    def __init__(self, timeout: int = 20):
        self.timeout = timeout
        self._wb_lock = threading.Lock()
        self._wb_last = [0.0]

    def _wayback_get(self, url: str, **kwargs) -> requests.Response:
        for attempt in range(4):
            with self._wb_lock:
                start = max(time.monotonic(), self._wb_last[0] + WAYBACK_MIN_INTERVAL_S)
                self._wb_last[0] = start
            if start > time.monotonic():
                time.sleep(start - time.monotonic())
            response = requests.get(url, timeout=self.timeout, headers={"User-Agent": USER_AGENT}, **kwargs)
            if response.status_code not in (429, 503):
                return response
            time.sleep(10 * (attempt + 1))
        return response

    def decode(self, google_url: str) -> Optional[str]:
        if "news.google.com" not in google_url:
            return google_url
        from googlenewsdecoder import gnewsdecoder
        result = gnewsdecoder(google_url, interval=1)
        return result.get("decoded_url") if result.get("status") else None

    @staticmethod
    def extract(html: str) -> str:
        import trafilatura
        return trafilatura.extract(html, include_links=False, include_comments=False, no_fallback=False) or ""

    @staticmethod
    def page_date(html: str) -> Optional[str]:
        from htmldate import find_date
        try:
            return find_date(html, original_date=False, outputformat="%Y-%m-%d")
        except Exception:
            return None

    def fetch(self, hit: Dict, claim_date: Optional[str]) -> Dict:
        from src.ai_core.layers.k2_web_retrieval import BLACKLIST_DOMAINS

        record = {"id": str(hit["id"]), "google_url": hit.get("source_url"), "decoded_url": None,
                  "text_source": "none", "page_date": None, "wayback_timestamp": None, "paragraphs": [],
                  "fact_check_domain": False, "error": None}
        end = claim_day_end(claim_date)
        try:
            url = self.decode(hit.get("source_url") or "")
            record["decoded_url"] = url
            if not url:
                record["error"] = "decode_failed"
                return record
            if any(domain in url.lower() for domain in BLACKLIST_DOMAINS):
                record["fact_check_domain"] = True
                return record
            last_day = (end - timedelta(days=1)).strftime("%Y-%m-%d") if end else None
            try:
                live = requests.get(url, timeout=self.timeout, headers={"User-Agent": USER_AGENT})
                if live.status_code == 200 and live.text:
                    date = self.page_date(live.text)
                    record["page_date"] = date
                    if date and last_day and date <= last_day:
                        record["text_source"] = "live"
                        record["paragraphs"] = split_paragraphs(self.extract(live.text))
                        if record["paragraphs"]:
                            return record
            except requests.RequestException as exc:
                record["error"] = f"live:{type(exc).__name__}"
            if end is None:
                return record
            to = (end.astimezone(timezone.utc) - timedelta(seconds=1)).strftime("%Y%m%d%H%M%S")
            cdx = self._wayback_get("https://web.archive.org/cdx/search/cdx",
                                    params={"url": url, "to": to, "filter": "statuscode:200",
                                            "limit": "-1", "output": "json", "fl": "timestamp"})
            rows = cdx.json() if cdx.status_code == 200 and cdx.text.strip() else []
            if len(rows) > 1:
                stamp = rows[-1][0]
                snap = self._wayback_get(f"https://web.archive.org/web/{stamp}id_/{url}")
                if snap.status_code == 200 and snap.text:
                    record["text_source"] = "wayback"
                    record["wayback_timestamp"] = stamp
                    record["paragraphs"] = split_paragraphs(self.extract(snap.text))
                    if not record["paragraphs"]:
                        record["text_source"] = "none"
        except Exception as exc:  # network errors are recorded, not cached as success
            record["error"] = f"{type(exc).__name__}: {exc}"[:200]
        return record


class FullTextStore:
    """Read side, used by K2: paragraphs for a web hit, from the JSONL cache."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.records: Dict[str, Dict] = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        record = json.loads(line)
                        self.records[record["id"]] = record
        self.stats = {"hits_seen": 0, "with_fulltext": 0, "fact_check_domain": 0, "paragraphs_added": 0}

    @classmethod
    def from_env(cls) -> Optional["FullTextStore"]:
        path = os.environ.get("KIZILELMAI_WEB_FULLTEXT_CACHE")
        return cls(Path(path)) if path else None

    def expand(self, claim: str, candidates: List[Dict]) -> List[Dict]:
        """Drop hits on fact-checking domains; add the best paragraphs after each web hit."""
        out = []
        for candidate in candidates:
            record = self.records.get(str(candidate.get("id")))
            if record is None:
                out.append(candidate)
                continue
            self.stats["hits_seen"] += 1
            if record.get("fact_check_domain"):
                self.stats["fact_check_domain"] += 1
                continue
            out.append(candidate)
            paragraphs = record.get("paragraphs") or []
            if paragraphs:
                self.stats["with_fulltext"] += 1
            for i in best_paragraphs(claim, paragraphs):
                passage = dict(candidate)
                passage.update({"id": f"{candidate['id']}_p{i}", "text": paragraphs[i],
                                "label_provenance": f"web_fulltext_{record['text_source']}"})
                out.append(passage)
                self.stats["paragraphs_added"] += 1
        return out


def cache_line(record: Dict, hit: Dict) -> str:
    """A cache line; ``evidence`` lets the leakage gate resolve paragraph ids."""
    record = dict(record)
    stamp = record.get("wayback_timestamp")
    content_date = (f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[8:10]}:{stamp[10:12]}:{stamp[12:14]}+00:00"
                    if stamp else record.get("page_date"))
    record["evidence"] = [{"id": f"{record['id']}_p{i}", "text": p, "publisher": hit.get("publisher", ""),
                           "published_at": hit.get("published_at"), "content_date": content_date,
                           "source_url": record.get("decoded_url")}
                          for i, p in enumerate(record.get("paragraphs") or [])]
    return json.dumps(record, ensure_ascii=False)
