"""
K-2 Web Retrieval: Zamana Duyarlı Birincil Kanıt Getirim Modülü.

Statik korpusun yetersiz kaldığı veya güncel iddialarda,
iddia tarihine uygun birincil haber ve resmi kaynaklardan kanıt toplar.
Google News RSS ve DuckDuckGo motorlarını hibrit kullanır.
Teyit siteleri (teyit.org, malumatfurus.org vb.) filtrelenir;
yalnızca ham haber metinleri ve resmi bildiriler NLI katmanına sunulur.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import logging
import threading
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional

import requests
import trafilatura

try:
    from googlenewsdecoder import gnewsdecoder
except ImportError:
    gnewsdecoder = None

try:
    from duckduckgo_search import DDGS
except ImportError:
    DDGS = None

try:
    from dateutil import parser as date_parser
except ImportError:
    date_parser = None

logger = logging.getLogger("kizilelma.k2_web")

# Öncelikli ve güvenilir birincil kaynaklar (Beyaz Liste)
WHITELIST_DOMAINS = [
    "aa.com.tr",
    "dha.com.tr",
    "iha.com.tr",
    "anka.com.tr",
    "trthaber.com",
    "bbc.com/turkce",
    "bbc.co.uk/turkce",
    "dw.com/tr",
    "hurriyet.com.tr",
    "milliyet.com.tr",
    "haberturk.com",
    "cumhuriyet.com.tr",
    "ntv.com.tr",
    "sozcu.com.tr",
    "sabah.com.tr",
    "resmigazete.gov.tr",
    "tbmm.gov.tr",
    "tccb.gov.tr",
    "tuik.gov.tr",
    "saglik.gov.tr",
    "icisleri.gov.tr",
    "adalet.gov.tr",
    "meb.gov.tr",
]

# Doğrudan etiket sızıntısını önlemek için engellenen teyit siteleri (Kara Liste)
BLACKLIST_DOMAINS = [
    "teyit.org",
    "malumatfurus.org",
    "dogrulukpayi.com",
    "dogrula.org",
    "evrimagaci.org",
    "factcheck.org",
    "politifact.com",
    "snopes.com",
    "dmm.gov.tr",                          # İletişim Başkanlığı Dezenformasyonla Mücadele Merkezi
    "iletisim.gov.tr/turkce/dezenformasyon",
    "gununyalanlari.com",
    "yalansavar.org",
]

# A news article that quotes a fact-checker's verdict is the verdict, not evidence.
_FACT_CHECK_CITATION_CI = re.compile(
    r"teyit\.org|malumatfuru[sş]|do[gğ]ruluk pay[iı]|do[gğ]rula\.org|"
    r"dezenformasyonla m[uü]cadele merkezi|yalansavar|g[uü]n[uü]n yalanlar[iı]",
    re.IGNORECASE,
)
# Case-sensitive: the organisation "Teyit" / "DMM", not the verb "teyit etmek".
_FACT_CHECK_CITATION_CS = re.compile(r"\bTeyit(?:'(?:in|e|ten|ın|a))?\b(?! et)|\bDMM\b")


# Fact-checking organisations by publisher name, as Google News reports it in
# <source> and in the " - Publisher" suffix of the title. Needed because the
# result URL is often an undecoded news.google.com redirect, so the URL
# blacklist above never sees the real domain (team note 4 work, 2026-12-11:
# every web hit in the D3 caches had an undecoded URL; 57 were "Doğrula").
_FACT_CHECK_PUBLISHER = re.compile(
    r"^(?:do[gğ]rula(?:\.org)?|teyit(?:\.org)?|malumatfuru[sş](?:\.org)?|do[gğ]ruluk\s*pay[iı](?:\.com)?|"
    r"yalansavar|evrim\s*a[gğ]ac[iı]|g[uü]n[uü]n\s*yalanlar[iı]|dezenformasyonla\s*m[uü]cadele\s*merkezi|dmm|"
    r"afp\s*(?:fakt|do[gğ]rulama|factcheck)|factcheck\.org|politifact|snopes)$",
    re.IGNORECASE,
)


def is_fact_check_publisher(publisher: str, title: str = "") -> bool:
    """True if the hit was published by a fact-checking organisation."""
    names = [str(publisher or "").strip()]
    if " - " in str(title or ""):
        names.append(str(title).rsplit(" - ", 1)[1].strip())
    return any(name and _FACT_CHECK_PUBLISHER.match(name) for name in names)


def cites_fact_checker(text: str) -> bool:
    """True if a passage quotes a fact-checker; such a passage carries the verdict."""
    return bool(_FACT_CHECK_CITATION_CI.search(text) or _FACT_CHECK_CITATION_CS.search(text))

# Türkçe arama için gürültülü bağlaçlar ve sosyal medya / teyit framing kelimeleri
TURKISH_STOPWORDS = {
    "acaba", "ama", "ancak", "artik", "aslinda", "bana", "belki", "ben", "benden", 
    "beni", "benim", "beri", "biri", "birkac", "biz", "bizden", "bize", "bizi", 
    "bizim", "bu", "buna", "bunda", "bundan", "bunu", "bunun", "burada", "cok", 
    "cunku", "da", "daha", "dahi", "de", "defa", "diye", "eger", "en", "gibi", 
    "hem", "hep", "hepsi", "her", "hic", "icin", "ile", "ise", "kadar", "kez", 
    "ki", "kim", "mu", "mi", "mu", "mü", "nasil", "ne", "neden", "nerde", 
    "nerede", "nereye", "nicin", "o", "ona", "ondan", "onlar", "onlardan", 
    "onlari", "onlarin", "onu", "onun", "oysa", "oysaki", "pek", "sey", "siz", 
    "sizden", "size", "sizi", "sizin", "su", "suna", "sunda", "sundan", "sunu", 
    "tumu", "ve", "veya", "ya", "yani", "yoksa", "bir",
    "tarafından", "tarafindan", "tarihinde", "videonun", "videodaki", "görüntülerin",
    "goruntulerin", "fotoğrafın", "fotografin", "fotoğraftaki", "fotograftaki", "iddiası",
    "iddiasi", "iddia", "edildi", "edildiği", "edildigi", "edilen", "paylaşılan", "paylasilan",
    "hesabı", "hesabi", "hesabından", "hesabindan", "başlıklı", "baslikli", "ait", "olduğu",
    "oldugu", "ilişkin", "iliskin", "ilişkili", "iliskili", "yönünde", "yonunde", "şeklinde",
    "seklinde", "hakkında", "hakkinda", "birlikte", "göre", "gore", "üzerine", "uzerine"
}

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class TemporalWebRetriever:
    """Zamana duyarlı birincil haber ve resmi kaynak arama modülü."""

    def __init__(
        self,
        request_timeout: int = 5,
        max_search_results: int = 5,
        max_chunks_per_doc: int = 3,
        min_chunk_length: int = 60,
        max_chunk_length: int = 600,
        max_days_after_claim: Optional[int] = None,
        allow_undated: Optional[bool] = None,
        cache_path: Optional[str] = None,
        cache_mode: Optional[str] = None,
        multi_query: Optional[bool] = None,
    ):
        """
        max_days_after_claim: newest evidence date allowed, relative to the claim
            date. FACTurk's date is the fact-check's publication date, so any
            positive value admits coverage of the debunk itself. Default 0
            (env KIZILELMAI_WEB_MAX_DAYS_AFTER).
        allow_undated: keep hits with no parseable date when a claim date is
            given. Default False: an undated hit cannot be shown to precede the
            verdict (env KIZILELMAI_WEB_ALLOW_UNDATED=1 to allow).
        cache_path / cache_mode: JSONL cache of finished evidence lists so an
            evaluation can be replayed byte-for-byte. Modes: "off", "record"
            (read hits, fetch and append misses), "replay" (never touch the
            network; a miss returns no evidence). Env KIZILELMAI_WEB_CACHE and
            KIZILELMAI_WEB_CACHE_MODE.
        multi_query: search several queries per claim (claim core, named
            entities and numbers, short head) and merge the hits. Default off
            (env KIZILELMAI_WEB_MULTI_QUERY=1).
        """
        self.multi_query = (os.environ.get("KIZILELMAI_WEB_MULTI_QUERY", "0") == "1"
                            if multi_query is None else multi_query)
        # On by default. Set KIZILELMAI_WEB_KEEP_FACT_CHECK_PUBLISHERS=1 only to
        # reproduce runs made before 2026-12-11 (D3 and earlier).
        self.drop_fact_check_publishers = os.environ.get("KIZILELMAI_WEB_KEEP_FACT_CHECK_PUBLISHERS", "0") != "1"
        # Evidence must be dated no later than the claim's calendar day (+ max_days_after).
        # Before 2026-12-11 the cutoff was claim timestamp + 1 day, which admitted
        # next-day articles when the claim date carried a time, and it was not
        # applied to cached evidence. KIZILELMAI_WEB_LEGACY_DATE_CUTOFF=1 restores that.
        self.legacy_date_cutoff = os.environ.get("KIZILELMAI_WEB_LEGACY_DATE_CUTOFF", "0") == "1"
        self.max_days_after_claim = int(os.environ.get("KIZILELMAI_WEB_MAX_DAYS_AFTER", "0")
                                        if max_days_after_claim is None else max_days_after_claim)
        self.allow_undated = (os.environ.get("KIZILELMAI_WEB_ALLOW_UNDATED", "0") == "1"
                              if allow_undated is None else allow_undated)
        # Title-only recording (evaluation caches): no URL decoding and no page fetch.
        # A live page fetched today may have been edited after the claim date; full
        # text comes only through the leak-safe path in k2_fulltext.py.
        self.title_only = os.environ.get("KIZILELMAI_WEB_TITLE_ONLY", "0") == "1"
        self._unavailable = threading.local()
        self.cache_path = cache_path or os.environ.get("KIZILELMAI_WEB_CACHE") or None
        self.cache_mode = (cache_mode or os.environ.get("KIZILELMAI_WEB_CACHE_MODE")
                           or ("record" if self.cache_path else "off"))
        if self.cache_mode not in {"off", "record", "replay"}:
            raise ValueError(f"Unknown web cache mode: {self.cache_mode}")
        if self.cache_mode != "off" and not self.cache_path:
            raise ValueError("A web cache mode needs a cache path.")
        self.cache_stats = {"hits": 0, "misses": 0, "recorded": 0}
        self._cache: Dict[str, List[Dict[str, Any]]] = {}
        self._cache_lock = threading.Lock()
        if self.cache_path and os.path.exists(self.cache_path):
            with open(self.cache_path, encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        entry = json.loads(line)
                        self._cache[entry["key"]] = entry["evidence"]
        self.timeout = request_timeout
        self.max_search_results = max_search_results
        self.max_chunks_per_doc = max_chunks_per_doc
        self.min_chunk_length = min_chunk_length
        self.max_chunk_length = max_chunk_length
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": DEFAULT_USER_AGENT})

    def extract_clean_query(self, claim_text: str) -> str:
        """Arama sorgusunu hazırlar: dolgu kalıplarını, noktalama ve gereksiz bağlaçları temizler."""
        if not claim_text:
            return ""

        text = claim_text
        meta_patterns = [
            r'(?:sosyal medyada|bir x hesab[ıi]|bir instagram hesab[ıi]|bir twitter hesab[ıi]|payla[şs][ıi]lan|videonun|foto[ğg]raf[ıi]n|iddian[ıi]n|iddias[ıi]|g[öo]r[üu]nt[üu]lerin|haberlerde yer alan)',
            r'(?:bir x kullan[ıi]c[ıi]s[ıi]|kullan[ıi]c[ıi]lar[ıi]n|baz[ıi] hesaplar[ıi]n|taraf[ıi]ndan payla[şs][ıi]lan|taraf[ıi]ndan yay[ıi]nlanan)',
            r'(?:iddias[ıi]|iddia edildi|oldu[ğg]u iddia edildi|g[öo]sterdi[ğg]i|[öo]ne s[üu]r[üu]ld[üu]|belirtildi|a[çc][ıi]kland[ıi]|payla[şs][ıi]ld[ıi]|yans[ıi]tt[ıi][ğg][ıi]|anla[şs][ıi]ld[ıi][ğg][ıi])'
        ]
        for p in meta_patterns:
            text = re.sub(p, ' ', text, flags=re.IGNORECASE)

        clean = re.sub(r'[^\w\s\d]', ' ', text, flags=re.UNICODE)
        words = clean.strip().split()
        filtered = [w for w in words if w.lower() not in TURKISH_STOPWORDS and len(w) > 1]

        if not filtered:
            return " ".join(words[:5])

        # Google News RSS için ideal uzunluk 4 ila 6 kelimedir.
        return " ".join(filtered[:6])

    def extract_fallback_query(self, claim_text: str) -> str:
        """Genişletilmiş yedek arama sorgusu: En karakteristik 3-4 terimi seçer."""
        clean_q = self.extract_clean_query(claim_text)
        words = clean_q.split()
        if len(words) <= 4:
            return clean_q
        return " ".join(words[:4])

    def build_queries(self, claim_text: str) -> List[str]:
        """Queries for multi-query search, most specific first, duplicates removed.

        1. the cleaned claim core (allegation framing removed);
        2. named entities and numbers of the core (capitalised words after the
           first, tokens with digits), which finds coverage worded differently;
        3. the short head of query 1.
        """
        from src.shared.attribution import claim_core

        core = claim_core(claim_text)
        first = self.extract_clean_query(core) or self.extract_clean_query(claim_text)
        entities: List[str] = []
        for position, token in enumerate(core.split()):
            # Turkish marks proper-noun suffixes with an apostrophe ("İngiltere'de").
            has_apostrophe = bool(re.search(r"\w['’]\w", token))
            word = re.sub(r"[^\w]", "", re.split(r"['’]", token)[0], flags=re.UNICODE)
            if not word:
                continue
            is_entity = (has_apostrophe or (word.isupper() and len(word) >= 2)
                         or (position > 0 and word[:1].isupper()) or any(ch.isdigit() for ch in word))
            if is_entity and word.lower() not in TURKISH_STOPWORDS and word not in entities:
                entities.append(word)
        second = " ".join(entities[:5]) if len(entities) >= 2 else ""
        third = " ".join(first.split()[:4])
        queries: List[str] = []
        for query in (first, second, third):
            if query and query not in queries:
                queries.append(query)
        return queries

    def is_blacklisted(self, url: str) -> bool:
        """URL teyit sitesi veya yasaklı domain içeriyor mu?"""
        lowered = url.lower()
        for b_dom in BLACKLIST_DOMAINS:
            if b_dom in lowered:
                return True
        return False

    def get_domain_authority(self, url: str) -> float:
        """Kaynak alan adına göre temel güvenilirlik puanı belirler."""
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower().replace("www.", "")
        
        if any(netloc.endswith(gov) for gov in [".gov.tr", ".edu.tr"]):
            return 0.98
            
        for w_dom in WHITELIST_DOMAINS:
            if w_dom in netloc or netloc in w_dom:
                return 0.92
                
        return 0.80

    def parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Tarih dizgisini UTC datetime nesnesine dönüştürür."""
        if not date_str or not date_parser:
            return None
        try:
            dt = date_parser.parse(str(date_str))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            return None

    def search_google_news_rss(self, query: str, claim_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Google News RSS akışından haberleri çeker ve decode eder."""
        results = []
        try:
            # Tarih kısıtı varsa query'e ekle (t+7 gün kuralı)
            search_query = query
            if claim_date:
                c_dt = self.parse_date(claim_date)
                if c_dt:
                    start_date = c_dt - timedelta(days=2) # 2 gün öncesinden
                    # Google's "before:" is exclusive: the day after the last allowed day.
                    end_date = self.date_cutoff(claim_date)
                    search_query += f" after:{start_date.strftime('%Y-%m-%d')} before:{end_date.strftime('%Y-%m-%d')}"
                    
            encoded_q = urllib.parse.quote(search_query)
            rss_url = f"https://news.google.com/rss/search?q={encoded_q}&hl=tr&gl=TR&ceid=TR:tr"
            resp = self.session.get(rss_url, timeout=self.timeout)
            if resp.status_code != 200:
                # Rate limit or outage: not "no results". Recorded so the caller does not cache it.
                self._unavailable.flag = True
                return []

            root = ET.fromstring(resp.content)
            items = root.findall(".//item")

            for item in items[:self.max_search_results * 2]:
                title = item.find("title").text if item.find("title") is not None else ""
                pub_date = item.find("pubDate").text if item.find("pubDate") is not None else ""
                raw_link = item.find("link").text if item.find("link") is not None else ""
                source = item.find("source").text if item.find("source") is not None else ""

                if not raw_link:
                    continue

                # URL decode et
                final_url = raw_link
                if gnewsdecoder and not self.title_only:
                    try:
                        decoded = gnewsdecoder(raw_link)
                        if decoded.get("status") and decoded.get("decoded_url"):
                            final_url = decoded["decoded_url"]
                    except Exception:
                        pass

                if self.is_blacklisted(final_url):
                    continue

                results.append({
                    "url": final_url,
                    "title": title,
                    "snippet": title,
                    "date": pub_date,
                    "source": source or urllib.parse.urlparse(final_url).netloc
                })

                if len(results) >= self.max_search_results:
                    break

        except Exception as e:
            self._unavailable.flag = True
            logger.debug(f"Google News RSS search failed: {e}")

        return results

    def search_duckduckgo(self, query: str) -> List[Dict[str, Any]]:
        """DuckDuckGo üzerinden haber/web araması yapar (yedek)."""
        if DDGS is None:
            return []
        results = []
        try:
            with DDGS() as ddgs:
                try:
                    news_res = list(ddgs.news(query, max_results=self.max_search_results))
                    for r in news_res:
                        url = r.get("url", "")
                        if not url or self.is_blacklisted(url):
                            continue
                        results.append({
                            "url": url,
                            "title": r.get("title", ""),
                            "snippet": r.get("body", ""),
                            "date": r.get("date"),
                            "source": r.get("source", "")
                        })
                except Exception:
                    pass
        except Exception:
            pass
        return results

    def search_news(
        self, query: str, claim_date: Optional[str] = None, fallback_query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Hibrit haber araması: Önce Google News RSS (tarihli), yetersizse tarihsiz Google News RSS ve DuckDuckGo."""
        if not query:
            return []

        search_results = []
        # 1. Tarih kısıtlı arama dene (varsa)
        if claim_date:
            search_results = self.search_google_news_rss(query, claim_date)
            if len(search_results) < 2 and fallback_query and fallback_query != query:
                fb_hits = self.search_google_news_rss(fallback_query, claim_date)
                for hit in fb_hits:
                    if not any(x["url"] == hit["url"] for x in search_results):
                        search_results.append(hit)

        # 2. Tarihsiz doğrudan arama. Bir iddia tarihi varsa yapılmaz: tarihsiz arama
        #    teyit kararından sonra yazılmış haberleri de getirir (zamansal sızıntı).
        if not claim_date and len(search_results) < 2:
            no_date_hits = self.search_google_news_rss(query, claim_date=None)
            for hit in no_date_hits:
                if not any(x["url"] == hit["url"] for x in search_results):
                    search_results.append(hit)

        if not claim_date and len(search_results) < 2 and fallback_query and fallback_query != query:
            fb_hits = self.search_google_news_rss(fallback_query, claim_date=None)
            for hit in fb_hits:
                if not any(x["url"] == hit["url"] for x in search_results):
                    search_results.append(hit)

        # 3. DuckDuckGo araması (hala yetersizse; tarih filtresi aşağıda uygulanır)
        if len(search_results) < 2:
            ddg_hits = self.search_duckduckgo(query)
            for hit in ddg_hits:
                if not any(x["url"] == hit["url"] for x in search_results):
                    search_results.append(hit)

        if claim_date:
            c_dt = self.parse_date(claim_date)
            if c_dt:
                cutoff_future = self.date_cutoff(claim_date)
                filtered = []
                for r in search_results:
                    art_dt = self.parse_date(r.get("date"))
                    if art_dt is None and not self.allow_undated:
                        continue
                    if art_dt and art_dt >= cutoff_future:
                        continue
                    filtered.append(r)
                # Never fall back to the unfiltered list: that re-admits post-verdict articles.
                search_results = filtered

        return search_results[:self.max_search_results]

    def fetch_and_extract_content(self, url: str) -> Optional[str]:
        """Verilen URL'den temiz metin çıkarır (trafilatura ile)."""
        try:
            resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 200 and resp.text:
                extracted = trafilatura.extract(
                    resp.text,
                    include_links=False,
                    include_comments=False,
                    no_fallback=False
                )
                if extracted and len(extracted.strip()) > self.min_chunk_length:
                    return extracted.strip()
        except Exception as e:
            logger.debug(f"Content extraction failed for {url}: {e}")
        return None

    def chunk_text(self, text: str) -> List[str]:
        """Metni mantıklı paragraflara / kanıt parçalarına böler."""
        if not text:
            return []
            
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
        chunks: List[str] = []
        
        current_chunk = []
        current_len = 0
        
        for p in paragraphs:
            if len(p) < 30:
                continue
            p_len = len(p)
            if current_len + p_len < self.max_chunk_length:
                current_chunk.append(p)
                current_len += p_len + 1
            else:
                if current_chunk:
                    chunks.append(" ".join(current_chunk))
                current_chunk = [p]
                current_len = p_len
                
        if current_chunk:
            chunks.append(" ".join(current_chunk))
            
        return [c for c in chunks if len(c) >= self.min_chunk_length][:self.max_chunks_per_doc]

    def search_evidence(
        self, claim_text: str, claim_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """News evidence plus, when KIZILELMAI_EXTRA_SOURCE is set, one E3 source."""
        evidence = self._news_evidence(claim_text, claim_date)
        if not hasattr(self, "_fulltext"):
            from src.ai_core.layers.k2_fulltext import FullTextStore
            self._fulltext = FullTextStore.from_env()
        if self._fulltext is not None:
            if claim_date:
                evidence = self._drop_after_cutoff(evidence, claim_date)
            evidence = self._fulltext.expand(claim_text, evidence)
        if not hasattr(self, "_extra"):
            from src.ai_core.layers.k2_extra_sources import ExtraSourceRetriever
            self._extra = ExtraSourceRetriever.from_env()
        if self._extra is not None:
            evidence = evidence + self._drop_fact_check_hits(self._extra.search(claim_text, claim_date))
        return self._drop_after_cutoff(evidence, claim_date) if claim_date else evidence

    def _news_evidence(
        self, claim_text: str, claim_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        İddia için web üzerinden birincil kanıt parçaları toplar.
        
        Returns:
            engine.py'deki 'candidates' sözlük yapısıyla %100 uyumlu liste.
        """
        key = self.cache_key(claim_text, claim_date)
        if self.cache_mode != "off":
            with self._cache_lock:
                cached = self._cache.get(key)
            if cached is not None:
                self.cache_stats["hits"] += 1
                return self._drop_fact_check_hits([dict(c) for c in cached])
            self.cache_stats["misses"] += 1
            if self.cache_mode == "replay":
                return []
        self._unavailable.flag = False
        candidates = self._search_evidence_live(claim_text, claim_date)
        if self._unavailable.flag:
            # A failed search is not cached as "no evidence"; the next run retries it.
            self.cache_stats["unavailable"] = self.cache_stats.get("unavailable", 0) + 1
            return self._drop_fact_check_hits(candidates)
        if self.cache_mode == "record":
            self._record(key, claim_text, claim_date, candidates)
        # Filtered after recording, so a cache stays a faithful record of what the search returned.
        return self._drop_fact_check_hits(candidates)

    def date_cutoff(self, claim_date: Optional[str]) -> Optional[datetime]:
        """First instant that is too late: the start of the day after the claim day."""
        c_dt = self.parse_date(claim_date)
        if c_dt is None:
            return None
        if self.legacy_date_cutoff:
            return c_dt + timedelta(days=self.max_days_after_claim + 1)
        day = c_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        return day + timedelta(days=self.max_days_after_claim + 1)

    def _drop_after_cutoff(self, candidates: List[Dict[str, Any]], claim_date: Optional[str]) -> List[Dict[str, Any]]:
        cutoff = self.date_cutoff(claim_date)
        if cutoff is None or self.legacy_date_cutoff:
            return candidates
        kept = []
        for candidate in candidates:
            published = self.parse_date(candidate.get("published_at"))
            if published is None and not self.allow_undated:
                continue
            if published is not None and published >= cutoff:
                continue
            kept.append(candidate)
        self.cache_stats["dropped_after_cutoff"] = (self.cache_stats.get("dropped_after_cutoff", 0)
                                                     + len(candidates) - len(kept))
        return kept

    def _drop_fact_check_hits(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not self.drop_fact_check_publishers:
            return candidates
        kept = [c for c in candidates
                if not is_fact_check_publisher(c.get("publisher", ""), c.get("text", ""))]
        self.cache_stats["dropped_fact_check"] = self.cache_stats.get("dropped_fact_check", 0) + len(candidates) - len(kept)
        return kept

    def cache_key(self, claim_text: str, claim_date: Optional[str]) -> str:
        config = {"claim": claim_text, "date": claim_date or "", "max_days_after": self.max_days_after_claim,
                  "allow_undated": self.allow_undated, "max_results": self.max_search_results,
                  "max_chunks": self.max_chunks_per_doc}
        if self.multi_query:  # only added when on, so single-query cache keys stay valid
            config["multi_query"] = True
        return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def _record(self, key: str, claim_text: str, claim_date: Optional[str], evidence: List[Dict[str, Any]]) -> None:
        with self._cache_lock:
            self._cache[key] = evidence
            directory = os.path.dirname(os.path.abspath(self.cache_path))
            os.makedirs(directory, exist_ok=True)
            with open(self.cache_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps({"key": key, "claim": claim_text, "claim_date": claim_date,
                                         "recorded_at": datetime.now(timezone.utc).isoformat(),
                                         "evidence": evidence}, ensure_ascii=False) + "\n")
            self.cache_stats["recorded"] += 1

    def _multi_query_hits(self, claim_text: str, claim_date: Optional[str]) -> List[Dict[str, Any]]:
        """Round-robin merge of the hits of every query; the date filter applies per query."""
        per_query = [self.search_news(q, claim_date=claim_date) for q in self.build_queries(claim_text)]
        merged: List[Dict[str, Any]] = []
        seen = set()
        limit = self.max_search_results + 3
        for rank in range(max((len(h) for h in per_query), default=0)):
            for hits in per_query:
                if rank < len(hits) and hits[rank]["url"] not in seen:
                    seen.add(hits[rank]["url"])
                    merged.append(hits[rank])
        return merged[:limit]

    def _search_evidence_live(self, claim_text: str, claim_date: Optional[str]) -> List[Dict[str, Any]]:
        query = self.extract_clean_query(claim_text)
        fallback_query = self.extract_fallback_query(claim_text)
        if not query:
            return []

        if self.multi_query:
            search_hits = self._multi_query_hits(claim_text, claim_date)
        else:
            search_hits = self.search_news(query, claim_date=claim_date, fallback_query=fallback_query)
        if not search_hits:
            return []

        candidates: List[Dict[str, Any]] = []

        for hit in search_hits:
            url = hit["url"]
            publisher = hit.get("source") or urllib.parse.urlparse(url).netloc
            published_at = hit.get("date") or ""
            authority = self.get_domain_authority(url)

            content = None if self.title_only else self.fetch_and_extract_content(url)
            
            chunks = []
            if content:
                chunks = self.chunk_text(content)
            
            if not chunks and hit.get("snippet") and len(hit["snippet"]) >= self.min_chunk_length:
                chunks = [hit["snippet"]]

            chunks = [c for c in chunks if not cites_fact_checker(c)]
            doc_id = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
            for i, chunk in enumerate(chunks):
                candidates.append({
                    "id": f"web_{doc_id}_{i}",
                    "text": chunk,
                    "sim": 0.85,
                    "rerank_score": 1.5,
                    "sig_rerank": 0.82,
                    "authority": authority,
                    "source_url": url,
                    "publisher": publisher,
                    "published_at": published_at,
                    "evidence_id": f"web_{doc_id}",
                    "label_provenance": "temporal_web_retrieval",
                    "ingested_at": datetime.now(timezone.utc).isoformat()
                })

        return candidates
