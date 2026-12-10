"""Corpus-wide leakage audit between FACTurk-500 claims and an evidence corpus.

``audit_leakage_v9.py`` only checked the 29 fact-check records injected in
September. This audit checks every corpus record, grouped by provenance:

* Lexical near-duplicates: character 3-5-gram TF-IDF cosine between each claim
  and every corpus record (no model, deterministic).
* Semantic nearest neighbour (optional): an existing ``nearest_neighbors.json``
  produced by the evaluation run (e5-large cosine argmax over the same corpus).
  For each provenance group it reports how often the nearest record's label
  equals the gold label. Label agreement far above 50 % inside a group means
  that group carries the answer.

It reads gold labels only to measure leakage, never to choose a filter.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from evaluation_common import finish_manifest, fresh_dir, manifest, read_csv, sha256, write_csv, write_json  # noqa: E402

THRESHOLDS = (0.5, 0.6, 0.7)


def group_of(row: dict) -> str:
    provenance = (row.get("label_provenance") or "unknown").strip() or "unknown"
    publisher = (row.get("publisher") or "").strip().lower()
    if publisher in {"teyit.org", "malumatfurus.org"}:
        return "fact_check_rss"
    return provenance


def lexical_neighbours(claims: list[str], texts: list[str], batch: int = 64):
    vectoriser = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True,
                                 lowercase=True, dtype=np.float32)
    docs = vectoriser.fit_transform(texts)
    queries = vectoriser.transform(claims)
    best_idx, best_sim = [], []
    for start in range(0, queries.shape[0], batch):
        sims = (queries[start:start + batch] @ docs.T).toarray()
        best_idx.extend(sims.argmax(axis=1).tolist())
        best_sim.extend(sims.max(axis=1).tolist())
    return best_idx, best_sim


def audit_corpus(name: str, corpus: list[dict], claims: list[dict]) -> tuple[dict, list[dict]]:
    groups = [group_of(r) for r in corpus]
    idx, sim = lexical_neighbours([c["claim"] for c in claims], [r["text"] for r in corpus])
    rows = []
    for claim, i, s in zip(claims, idx, sim):
        rec = corpus[i]
        rows.append({"corpus": name, "claim_id": claim["benchmark_id"], "gold_label": claim["gold_label"],
                     "lexical_sim": round(float(s), 4), "record_id": rec["id"], "record_group": groups[i],
                     "record_publisher": rec.get("publisher", ""), "record_label": rec.get("label", ""),
                     "claim": claim["claim"][:200], "record_text": rec["text"][:200]})
    summary = {"records": len(corpus), "records_by_group": dict(Counter(groups)), "lexical": {}}
    for t in THRESHOLDS:
        hits = [r for r in rows if r["lexical_sim"] >= t]
        by_group = Counter(r["record_group"] for r in hits)
        agree = defaultdict(lambda: [0, 0])
        for r in hits:
            agree[r["record_group"]][0] += r["record_label"] == r["gold_label"]
            agree[r["record_group"]][1] += 1
        summary["lexical"][f">={t}"] = {
            "claims": len(hits), "by_group": dict(by_group),
            "label_agreement_by_group": {g: {"agree": a, "n": n, "rate": round(a / n, 4)} for g, (a, n) in agree.items()},
        }
    return summary, rows


def semantic_summary(nn_path: Path, corpus: list[dict], claims: list[dict]) -> dict:
    by_id = {r["id"]: r for r in corpus}
    gold = {c["benchmark_id"]: c["gold_label"] for c in claims}
    neighbours = json.loads(nn_path.read_text(encoding="utf-8"))["neighbors"]
    groups = defaultdict(list)
    for n in neighbours:
        rec = by_id.get(str(n["record_id"]))
        if rec is None or n["claim_id"] not in gold:
            continue
        groups[group_of(rec)].append((float(n["cosine_similarity"]), rec.get("label") == gold[n["claim_id"]]))
    out = {}
    for g, items in sorted(groups.items()):
        sims = np.array([s for s, _ in items])
        hits = np.array([h for _, h in items])
        out[g] = {"claims": len(items), "label_agreement": round(float(hits.mean()), 4),
                  "median_cosine": round(float(np.median(sims)), 4),
                  "claims_cosine_ge_0.90": int((sims >= 0.90).sum()),
                  "label_agreement_cosine_ge_0.90": (round(float(hits[sims >= 0.90].mean()), 4)
                                                     if (sims >= 0.90).any() else None)}
    return {"source": nn_path.as_posix(), "by_nearest_record_group": out}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--claims", type=Path, default=Path("data/external_benchmark/facturk_binary_500.csv"))
    parser.add_argument("--corpus-dir", type=Path, action="append", required=True,
                        help="Snapshot directory; repeat to audit several corpora.")
    parser.add_argument("--nearest-neighbors", type=Path, action="append", default=[],
                        help="Optional nearest_neighbors.json for the corpus at the same position.")
    parser.add_argument("--output-dir", type=Path, default=Path("results/leakage_audit_v2"))
    args = parser.parse_args()

    claims = read_csv(args.claims)
    out = fresh_dir(args.output_dir)
    report, all_rows = {"claims": len(claims), "thresholds": list(THRESHOLDS), "corpora": {}}, []
    for pos, corpus_dir in enumerate(args.corpus_dir):
        corpus_path = corpus_dir / "corpus.csv"
        snapshot = json.loads((corpus_dir / "snapshot_report.json").read_text(encoding="utf-8"))
        if sha256(corpus_path) != snapshot["corpus_sha256"]:
            raise ValueError(f"Checksum mismatch: {corpus_path}")
        corpus = read_csv(corpus_path)
        summary, rows = audit_corpus(corpus_dir.name, corpus, claims)
        if pos < len(args.nearest_neighbors):
            summary["semantic"] = semantic_summary(args.nearest_neighbors[pos], corpus, claims)
        report["corpora"][corpus_dir.name] = summary
        all_rows.extend(rows)
        print(corpus_dir.name, json.dumps(summary["lexical"], ensure_ascii=False))

    write_json(out / "leakage_summary.json", report)
    write_csv(out / "claim_nearest_records.csv", all_rows, list(all_rows[0]))
    record = manifest(__file__, [args.claims, *[d / "corpus.csv" for d in args.corpus_dir], *args.nearest_neighbors],
                      {"method": "char_wb 3-5 gram TF-IDF cosine argmax; optional e5 nearest neighbour",
                       "thresholds": list(THRESHOLDS)})
    finish_manifest(out, record)


if __name__ == "__main__":
    main()
