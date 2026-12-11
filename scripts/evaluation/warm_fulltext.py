#!/usr/bin/env python3
"""Record the leak-safe full-text cache (src/ai_core/layers/k2_fulltext.py) for a claim file.

Walks the same web hits the engine sees: the replayed web cache, after the
fact-checker publisher filter and the claim-day cutoff. Records already in
the output cache are skipped; records with a network error are retried on
the next run (they are not written).

Usage:
    python scripts/evaluation/warm_fulltext.py --claims data/external_benchmark/facturk_dev_1000.csv \
        --web-cache results/d3_dev/web_cache_single.jsonl --out results/e5_dev/fulltext_cache.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.ai_core.engine.text_heuristics import split_numbers_letters  # noqa: E402
from src.ai_core.layers.k2_fulltext import FullTextFetcher, cache_line  # noqa: E402
from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--web-cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()

    retriever = TemporalWebRetriever(cache_path=str(args.web_cache), cache_mode="replay")
    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        claims = list(csv.DictReader(handle))
    hits = {}
    for row in claims:
        claim, date = split_numbers_letters(row["claim"]), row.get("date_published") or None
        found = retriever._news_evidence(claim, date)
        if date:
            found = retriever._drop_after_cutoff(found, date)
        for hit in found:
            hits[str(hit["id"])] = (hit, date)
    done = set()
    if args.out.exists():
        with args.out.open(encoding="utf-8") as handle:
            done = {json.loads(line)["id"] for line in handle if line.strip()}
    todo = [(h, d) for k, (h, d) in hits.items() if k not in done]
    print(f"{len(hits)} web hits, {len(done)} cached, {len(todo)} to fetch", flush=True)

    fetcher = FullTextFetcher()
    lock = threading.Lock()
    counts = {"fetched": 0, "live": 0, "wayback": 0, "none": 0, "fact_check_domain": 0, "errors": 0}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with args.out.open("a", encoding="utf-8") as out, ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(fetcher.fetch, hit, date): hit for hit, date in todo}
        for future in as_completed(futures):
            record, hit = future.result(), futures[future]
            with lock:
                counts["fetched"] += 1
                # A live-page error still went on to Wayback, so the record is final.
                # Any other error (decode, Wayback) is retried on the next run.
                if (record.get("error") and record["text_source"] == "none" and not record["fact_check_domain"]
                        and not record["error"].startswith("live:")):
                    counts["errors"] += 1
                    continue
                counts["fact_check_domain" if record["fact_check_domain"] else record["text_source"]] += 1
                out.write(cache_line(record, hit) + "\n")
                out.flush()
                if counts["fetched"] % 25 == 0:
                    rate = counts["fetched"] / (time.monotonic() - start)
                    print(f"{counts['fetched']}/{len(todo)} {counts} {rate:.2f} hits/s", flush=True)
    print(json.dumps(counts), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
