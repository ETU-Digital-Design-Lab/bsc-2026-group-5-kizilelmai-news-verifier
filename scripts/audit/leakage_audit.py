#!/usr/bin/env python3
"""Three-channel leakage audit for claim-verification benchmarks (E2).

Given a claim set and an evidence corpus, it tests three ways the gold label
can reach a verifier without any reasoning about the evidence:

(a) Verdict records. Corpus records written by fact-checkers, or quoting a
    verdict, and claims whose nearest corpus record is a near-copy of the
    claim (lexical and, optionally, semantic nearest neighbour).
(b) Label-publisher coupling. Corpus labels that follow the publisher
    (Cramér's V), and, per publisher group, how often the nearest record's
    label equals the claim's gold label. A group far above 50 % carries the
    answer.
(c) Post-claim evidence. Evidence published after the claim date, or undated,
    in a run's evidence log (or a corpus with a date column).

Input columns are configurable, so the script does not depend on this
repository's layout. It reads gold labels only to measure leakage.

Example (the table of the D3 report, v2 corpus):

    python scripts/audit/leakage_audit.py \\
        --claims data/external_benchmark/facturk_binary_500.csv \\
        --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv --group-col label_provenance \\
        --nearest-neighbors results/facturk_full_v17/nearest_neighbors.json \\
        --evidence results/facturk_full_v17/responses.jsonl --out results/leakage_audit_e2
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

csv.field_size_limit(10**9)

FACT_CHECKERS = re.compile(
    r"teyit|malumatfuru[sş]|do[gğ]ruluk\s*pay[iı]|do[gğ]rula\b|evrim\s*a[gğ]ac[iı]|yalansavar|"
    r"g[uü]n[uü]n\s*yalanlar[iı]|dezenformasyonla\s*m[uü]cadele|\bdmm\b|afp\s*fakt|snopes|politifact|"
    r"factcheck|full\s*fact|mide22", re.IGNORECASE)
VERDICT_PHRASES = re.compile(
    r"iddias[iı]\s+(?:yalan|as[iı]ls[iı]z|do[gğ]ru\s+de[gğ]il|ger[cç]e[gğ]i\s+yans[iı]tm)|"
    r"yalanland[iı]|\bas[iı]ls[iı]z\b|ger[cç]e[gğ]i\s+yans[iı]tm[iı]yor|do[gğ]ru\s+de[gğ]ildir|"
    r"\bmontaj\b|\bsahte\s+oldu[gğ]u\b|\bfalse\b|\bmisleading\b", re.IGNORECASE)
LEXICAL_THRESHOLD = 0.6
SEMANTIC_THRESHOLD = 0.90


def pct(value: float, digits: int) -> str:
    """Percent, rounded half up (as in the reports), not to even."""
    from decimal import ROUND_HALF_UP, Decimal
    return f"{Decimal(str(value * 100)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)}%"


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_date(value) -> datetime | None:
    if not value:
        return None
    try:
        from dateutil import parser as date_parser
        parsed = date_parser.parse(str(value))
    except (ValueError, OverflowError, ImportError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def cramers_v(pairs: list[tuple]) -> float | None:
    from scipy.stats import chi2_contingency

    rows = sorted({a for a, _ in pairs})
    cols = sorted({b for _, b in pairs})
    if len(rows) < 2 or len(cols) < 2:
        return None
    counts = Counter(pairs)
    table = np.array([[counts[(r, c)] for c in cols] for r in rows])
    chi2 = chi2_contingency(table, correction=False)[0]
    return round(float(np.sqrt(chi2 / (table.sum() * (min(table.shape) - 1)))), 4)


def lexical_nearest(claims: list[str], texts: list[str], batch: int = 64) -> tuple[list[int], list[float]]:
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectoriser = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True,
                                 dtype=np.float32)
    docs = vectoriser.fit_transform(texts)
    queries = vectoriser.transform(claims)
    best_idx, best_sim = [], []
    for start in range(0, queries.shape[0], batch):
        sims = (queries[start:start + batch] @ docs.T).toarray()
        best_idx.extend(sims.argmax(axis=1).tolist())
        best_sim.extend(sims.max(axis=1).tolist())
    return best_idx, best_sim


def semantic_nearest(claims: list[str], texts: list[str], model_path: str) -> tuple[list[int], list[float]]:
    """e5-style embedding nearest neighbour ("query: " / "passage: " prefixes)."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(model_path)
    docs = model.encode([f"passage: {t}" for t in texts], batch_size=64, normalize_embeddings=True,
                        convert_to_numpy=True, show_progress_bar=True)
    queries = model.encode([f"query: {c}" for c in claims], normalize_embeddings=True, convert_to_numpy=True)
    sims = queries @ docs.T
    return sims.argmax(axis=1).tolist(), sims.max(axis=1).tolist()


def group_table(items: list[dict], sim_key: str, threshold: float) -> dict:
    """Per group: claims whose nearest record is there, label agreement, near-copies."""
    groups = defaultdict(list)
    for item in items:
        groups[item["group"]].append(item)
    out = {}
    for group, rows in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        close = [r for r in rows if r[sim_key] >= threshold]
        out[group] = {"claims": len(rows),
                      "label_agreement": round(sum(r["agree"] for r in rows) / len(rows), 6),
                      f"claims_sim_ge_{threshold}": len(close),
                      f"label_agreement_sim_ge_{threshold}": (round(sum(r["agree"] for r in close) / len(close), 6)
                                                             if close else None)}
    return out


def evidence_dates(path: Path, claim_col: str) -> list[dict]:
    """Rows of (claim_id, evidence_date, answered, evidence_id, publisher).

    JSONL: an evaluation log with ``claim_id`` and ``response.evidence_metadata.published_at``
    (this repository's format). CSV: columns claim_id, evidence_date and optionally answered,
    evidence_id, publisher.
    """
    rows = []
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                entry = json.loads(line)
                response = entry.get("response", entry)
                meta = response.get("evidence_metadata") or {}
                if not meta or "published_at" not in meta:
                    continue
                rows.append({"claim_id": entry.get("claim_id"), "evidence_date": meta.get("published_at"),
                             "answered": response.get("status") in {"ONAY", "RED", "UYARI"},
                             "evidence_id": response.get("source_id"), "publisher": meta.get("publisher", "")})
    else:
        for row in read_rows(path):
            rows.append({"claim_id": row["claim_id"], "evidence_date": row.get("evidence_date"),
                         "answered": str(row.get("answered", "1")).lower() in {"1", "true", "yes"},
                         "evidence_id": row.get("evidence_id", ""), "publisher": row.get("publisher", "")})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--claim-id-col", default="benchmark_id")
    parser.add_argument("--claim-col", default="claim")
    parser.add_argument("--claim-label-col", default="gold_label")
    parser.add_argument("--claim-date-col", default="date_published")
    parser.add_argument("--record-id-col", default="id")
    parser.add_argument("--text-col", default="text")
    parser.add_argument("--label-col", default="label")
    parser.add_argument("--publisher-col", default="publisher")
    parser.add_argument("--group-col", default=None,
                        help="Column that groups records by provenance (default: the publisher column)")
    parser.add_argument("--record-date-col", default=None, help="Corpus date column, if any (channel c)")
    parser.add_argument("--nearest-neighbors", type=Path,
                        help="JSON {'neighbors': [{claim_id, record_id, cosine_similarity}]} from a run")
    parser.add_argument("--embedding-model", help="Compute the semantic nearest neighbour with this model")
    parser.add_argument("--evidence", type=Path, help="Evidence log for channel (c): .jsonl run log or .csv")
    parser.add_argument("--examples", type=int, default=10)
    args = parser.parse_args()

    claims = read_rows(args.claims)
    corpus = read_rows(args.corpus)
    group_col = args.group_col or args.publisher_col
    gold = {c[args.claim_id_col]: str(c[args.claim_label_col]) for c in claims}

    def group(record: dict) -> str:
        value = (record.get(group_col) or "").strip() or "unknown"
        publisher = (record.get(args.publisher_col) or "").strip()
        # A record published by a fact-checker is its own group, whatever its provenance tag.
        if group_col != args.publisher_col and re.fullmatch(r"(?:teyit|malumatfurus)\.org", publisher.lower()):
            return "fact_check_rss"
        return value

    summary: dict = {"claims": len(claims), "corpus_records": len(corpus), "group_column": group_col}
    examples: dict = {}

    # (a) verdict records -----------------------------------------------------
    flagged = []
    for record in corpus:
        text = record.get(args.text_col, "")
        reasons = []
        if FACT_CHECKERS.search(record.get(args.publisher_col, "") or ""):
            reasons.append("fact_checker_publisher")
        if FACT_CHECKERS.search(text):
            reasons.append("cites_fact_checker")
        if VERDICT_PHRASES.search(text):
            reasons.append("verdict_phrase")
        if reasons:
            flagged.append({"record_id": record.get(args.record_id_col), "group": group(record),
                            "reasons": "+".join(reasons), "text": text[:300]})
    lex_idx, lex_sim = lexical_nearest([c[args.claim_col] for c in claims],
                                       [r.get(args.text_col, "") for r in corpus])
    lexical = []
    for claim, i, sim in zip(claims, lex_idx, lex_sim):
        record = corpus[i]
        lexical.append({"claim_id": claim[args.claim_id_col], "group": group(record), "sim": round(float(sim), 4),
                        "agree": str(record.get(args.label_col)) == gold[claim[args.claim_id_col]],
                        "record_id": record.get(args.record_id_col), "claim": claim[args.claim_col][:200],
                        "record_text": record.get(args.text_col, "")[:200]})
    copies = [r for r in lexical if r["sim"] >= LEXICAL_THRESHOLD]
    summary["a_verdict_records"] = {
        "flagged_records": len(flagged),
        "flagged_by_group": dict(Counter(f["group"] for f in flagged).most_common()),
        "flagged_by_reason": dict(Counter(f["reasons"] for f in flagged).most_common()),
        f"claims_with_lexical_copy_ge_{LEXICAL_THRESHOLD}": len(copies),
        "lexical_copies_by_group": dict(Counter(r["group"] for r in copies).most_common()),
        "lexical_copy_label_agreement": round(sum(r["agree"] for r in copies) / len(copies), 4) if copies else None,
    }
    examples["a_flagged_records"] = flagged[:args.examples]
    examples["a_lexical_copies"] = sorted(copies, key=lambda r: -r["sim"])[:args.examples]

    # (b) label-publisher coupling -------------------------------------------
    pairs = [(group(r), str(r.get(args.label_col))) for r in corpus]
    by_group = defaultdict(Counter)
    for g, label in pairs:
        by_group[g][label] += 1
    summary["b_label_publisher"] = {
        "cramers_v_group_label": cramers_v(pairs),
        "cramers_v_publisher_label": cramers_v([((r.get(args.publisher_col) or "").strip() or "unknown",
                                                 str(r.get(args.label_col))) for r in corpus]),
        "labels_by_group": {g: dict(c) for g, c in sorted(by_group.items(), key=lambda kv: -sum(kv[1].values()))},
        "nearest_record_lexical": group_table(lexical, "sim", LEXICAL_THRESHOLD),
    }
    semantic = None
    if args.nearest_neighbors:
        by_id = {str(r.get(args.record_id_col)): r for r in corpus}
        neighbours = json.loads(args.nearest_neighbors.read_text(encoding="utf-8"))["neighbors"]
        semantic = []
        for n in neighbours:
            record = by_id.get(str(n["record_id"]))
            if record is None or n["claim_id"] not in gold:
                continue
            semantic.append({"claim_id": n["claim_id"], "group": group(record),
                             "sim": float(n["cosine_similarity"]),
                             "agree": str(record.get(args.label_col)) == gold[n["claim_id"]]})
    elif args.embedding_model:
        idx, sims = semantic_nearest([c[args.claim_col] for c in claims],
                                     [r.get(args.text_col, "") for r in corpus], args.embedding_model)
        semantic = [{"claim_id": c[args.claim_id_col], "group": group(corpus[i]), "sim": float(s),
                     "agree": str(corpus[i].get(args.label_col)) == gold[c[args.claim_id_col]]}
                    for c, i, s in zip(claims, idx, sims)]
    if semantic is not None:
        summary["b_label_publisher"]["nearest_record_semantic"] = group_table(semantic, "sim", SEMANTIC_THRESHOLD)
        summary["b_label_publisher"]["semantic_source"] = str(args.nearest_neighbors or args.embedding_model)

    # (c) post-claim evidence -------------------------------------------------
    claim_dates = {c[args.claim_id_col]: parse_date(c.get(args.claim_date_col)) for c in claims}
    channel_c: dict = {}
    if args.evidence:
        rows = evidence_dates(args.evidence, args.claim_id_col)
        for scope, subset in (("all", rows), ("answered", [r for r in rows if r["answered"]])):
            dated = [r for r in subset if parse_date(r["evidence_date"]) and claim_dates.get(r["claim_id"])]
            after = [r for r in dated
                     if parse_date(r["evidence_date"]) > claim_dates[r["claim_id"]]]
            channel_c[scope] = {"evidence": len(subset), "dated": len(dated), "undated": len(subset) - len(dated),
                                "published_after_claim_date": len(after),
                                "share_after": round(len(after) / len(dated), 4) if dated else None}
        examples["c_post_claim_evidence"] = [r for r in rows if parse_date(r["evidence_date"])
                                             and claim_dates.get(r["claim_id"])
                                             and parse_date(r["evidence_date"]) > claim_dates[r["claim_id"]]
                                             ][:args.examples]
    if args.record_date_col:
        after = 0
        for item in lexical:
            record_date = parse_date(next(r for r in corpus if r.get(args.record_id_col) == item["record_id"])
                                     .get(args.record_date_col))
            claim_date = claim_dates.get(item["claim_id"])
            after += bool(record_date and claim_date and record_date > claim_date)
        channel_c["corpus_nearest_record_after_claim_date"] = after
    summary["c_post_claim_evidence"] = channel_c or "no evidence log or record dates given"

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "leakage_audit.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    (args.out / "examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2, default=str) + "\n",
                                            encoding="utf-8")

    print(f"(a) verdict records: {len(flagged)} flagged; {len(copies)} claims with a lexical copy "
          f">= {LEXICAL_THRESHOLD}")
    print(f"(b) Cramér's V group x label: {summary['b_label_publisher']['cramers_v_group_label']}")
    table = summary["b_label_publisher"].get("nearest_record_semantic") or summary["b_label_publisher"][
        "nearest_record_lexical"]
    print("| group | nearest record of claims | label agreement | near-copies | agreement (near-copies) |")
    print("|---|---|---|---|---|")
    for g, row in table.items():
        values = list(row.values())
        print(f"| {g} | {values[0]} | {pct(values[1], 1)} | {values[2]} | "
              f"{'-' if values[3] is None else pct(values[3], 0)} |")
    if channel_c:
        print(f"(c) post-claim evidence: {json.dumps(channel_c)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
