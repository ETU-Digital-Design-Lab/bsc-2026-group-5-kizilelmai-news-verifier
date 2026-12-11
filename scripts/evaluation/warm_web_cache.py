#!/usr/bin/env python3
"""Fill a web-evidence cache for a claim file before an engine run.

Web search is network-bound (about 5 s per claim) while the engine is GPU-bound
(about 1 s per claim). Recording the cache with a few threads first, then
running the engine in ``--web-cache-mode replay``, keeps both busy and makes
the engine run exactly reproducible from the committed cache.

The cache keys are those the engine uses: the claim text after the engine's
``split_numbers_letters`` normalisation (the engine searches with that text)
and the claim's ``date_published``, with the same retriever settings.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import os  # noqa: E402

# Record under the same conditions as the D3 caches: headlines only (see k2_web_retrieval.title_only).
os.environ.setdefault("KIZILELMAI_WEB_TITLE_ONLY", "1")

from src.ai_core.engine.text_heuristics import split_numbers_letters  # noqa: E402
from src.ai_core.layers.k2_web_retrieval import TemporalWebRetriever  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--max-days-after", type=int, default=0)
    parser.add_argument("--multi-query", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["claim"] = split_numbers_letters(row["claim"])  # what the engine passes to K2
    retriever = TemporalWebRetriever(max_days_after_claim=args.max_days_after, allow_undated=False,
                                     cache_path=str(args.cache), cache_mode="record",
                                     multi_query=args.multi_query)
    todo = [r for r in rows if retriever.cache_key(r["claim"], r.get("date_published") or None)
            not in retriever._cache]
    print(f"{len(rows) - len(todo)} cached, {len(todo)} to fetch", flush=True)
    start, done, with_evidence = time.time(), 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(retriever.search_evidence, r["claim"], r.get("date_published") or None): r
                   for r in todo}
        for future in as_completed(futures):
            evidence = future.result()
            done += 1
            with_evidence += bool(evidence)
            if done % 25 == 0 or done == len(todo):
                rate = done / max(time.time() - start, 1e-9)
                print(f"{done}/{len(todo)} fetched, {with_evidence} with evidence, "
                      f"{rate:.2f} claims/s", flush=True)
    print(json.dumps({"claims": len(rows), "fetched": done, "with_evidence": with_evidence,
                      "cache_stats": retriever.cache_stats}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
