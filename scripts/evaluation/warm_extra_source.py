#!/usr/bin/env python3
"""E3: fill the cache of one additional evidence source before an engine run.

Same keys as the engine uses (claim after ``split_numbers_letters``, the
claim's ``date_published``), so the engine run can replay the cache.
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

from src.ai_core.engine.text_heuristics import split_numbers_letters  # noqa: E402
from src.ai_core.layers.k2_extra_sources import SOURCES, ExtraSourceRetriever  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--source", choices=SOURCES, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    retriever = ExtraSourceRetriever(args.source, cache_path=str(args.cache), cache_mode="record")
    todo = []
    for row in rows:
        claim, date = split_numbers_letters(row["claim"]), row.get("date_published") or None
        if retriever.cache_key(claim, date) not in retriever._cache:
            todo.append((claim, date))
    print(f"{len(rows) - len(todo)} cached, {len(todo)} to fetch", flush=True)
    start, done, with_evidence = time.time(), 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(retriever.search, claim, date) for claim, date in todo]
        for future in as_completed(futures):
            with_evidence += bool(future.result())
            done += 1
            if done % 25 == 0 or done == len(todo):
                print(f"{done}/{len(todo)} fetched, {with_evidence} with evidence, "
                      f"{retriever.stats['failed']} failed, "
                      f"{done / max(time.time() - start, 1e-9):.2f} claims/s", flush=True)
    print(json.dumps({"source": args.source, "claims": len(rows), "fetched": done,
                      "with_evidence": with_evidence, "stats": retriever.stats}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
