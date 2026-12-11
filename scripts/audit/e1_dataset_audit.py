#!/usr/bin/env python3
"""E1 (team note 4 section 4): audit the public source datasets themselves.

Question: is the label/publisher coupling and the fact-check content we found
in our corpus a property of our derived copy, or of the public datasets?

The script downloads each source at a pinned revision (not our copy),
records the file hashes, and reports for each source:

* label x source cross-table and Cramer's V;
* share of records that come from fact-checking organisations;
* a text-only baseline (TF-IDF + logistic regression, 5-fold CV) predicting
  the label, and predicting the source, so the reader can see how much of the
  label is recoverable from source style alone;
* how many records of our v2 corpus trace back to each source.

This is descriptive; no hypothesis test is pre-registered (note 4 section 4.5).
Output: results/e1_dataset_audit/e1_summary.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "audit"))
csv.field_size_limit(10**9)

SOURCES = {
    "isakulaksiz": {
        "dataset": "isakulaksiz/turkish-fake-news-detection",
        "revision": "65d927e7a8d3b9caae3ebcb9b913542cc7b42649",
        "url": "https://huggingface.co/datasets/isakulaksiz/turkish-fake-news-detection/resolve/{rev}/dataset.csv",
    },
    "mide22": {
        "dataset": "ogozcelik/turkish-fake-news-detection",
        "revision": "6b6bb45712d746e28906913e953d5525f5c8c633",
        "url": "https://huggingface.co/datasets/ogozcelik/turkish-fake-news-detection/resolve/{rev}/mide22_all_tr.tsv",
    },
    "clickbaittr_limon": {
        "dataset": "clickbaittr/turkish-clickbait-dataset",
        "revision": "1ad823f16a103e73f7d2b4ec8a18236090114a98",
        "url": "https://raw.githubusercontent.com/clickbaittr/turkish-clickbait-dataset/{rev}/dataset/limon_clickbait.csv",
    },
    "clickbaittr_diken": {
        "dataset": "clickbaittr/turkish-clickbait-dataset",
        "revision": "1ad823f16a103e73f7d2b4ec8a18236090114a98",
        "url": "https://raw.githubusercontent.com/clickbaittr/turkish-clickbait-dataset/{rev}/dataset/diken_non-clickbait.csv",
    },
    "clickbaittr_evrensel": {
        "dataset": "clickbaittr/turkish-clickbait-dataset",
        "revision": "1ad823f16a103e73f7d2b4ec8a18236090114a98",
        "url": "https://raw.githubusercontent.com/clickbaittr/turkish-clickbait-dataset/{rev}/dataset/evrensel_non-clickbait.csv",
    },
}
FACT_CHECK_ORGS = {
    "Teyit": r"\bteyit(?:\.org|org)?\b(?! et)",
    "Doğruluk Payı": r"do[ğg]ruluk\s*pay[ıi]",
    "Malumatfuruş": r"malumatfuru[şs]",
    "Evrim Ağacı": r"evrim\s*a[ğg]ac[ıi]",
}
V2_CORPUS = ROOT / "data/corpus_snapshots/local_csv_20260913_v2/corpus.csv"


def fetch(name: str, cache: Path) -> tuple[bytes, str]:
    spec = SOURCES[name]
    path = cache / f"{name}.bin"
    if not path.exists():
        url = spec["url"].format(rev=spec["revision"])
        with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 (fixed, pinned URLs)
            path.write_bytes(response.read())
    data = path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def cramers_v(table: pd.DataFrame) -> float:
    from scipy.stats import chi2_contingency

    if min(table.shape) < 2:
        return float("nan")
    chi2 = chi2_contingency(table.values, correction=False)[0]
    n = table.values.sum()
    return float(np.sqrt(chi2 / (n * (min(table.shape) - 1))))


def text_cv(texts: list[str], target: list, seed: int = 20260908) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import accuracy_score, f1_score

    model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True),
                          LogisticRegression(max_iter=2000))
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    predicted = cross_val_predict(model, texts, target, cv=folds)
    return {"accuracy": round(float(accuracy_score(target, predicted)), 4),
            "macro_f1": round(float(f1_score(target, predicted, average="macro")), 4), "n": len(texts)}


def norm(text: str) -> str:
    text = re.sub(r"https?://\S+|www\.\S+|\S+@\S+|@\S+", "", str(text or ""))
    return re.sub(r"\s+", " ", text).strip().casefold()


def org_mentions(texts: list[str]) -> dict:
    return {org: int(sum(bool(re.search(p, t, re.IGNORECASE)) for t in texts)) for org, p in FACT_CHECK_ORGS.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, required=True, help="Directory for downloaded source files")
    parser.add_argument("--out", type=Path, default=ROOT / "results/e1_dataset_audit")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)

    raw, hashes = {}, {}
    for name in SOURCES:
        raw[name], hashes[name] = fetch(name, args.cache)
    summary: dict = {"sources": {n: {**SOURCES[n], "url": SOURCES[n]["url"].format(rev=SOURCES[n]["revision"]),
                                     "sha256": hashes[n]} for n in SOURCES}}

    # --- isakulaksiz ---------------------------------------------------------
    isa = pd.read_csv(io.BytesIO(raw["isakulaksiz"]))
    isa_text = (isa["description"].fillna(isa["title"])).astype(str).tolist()
    table = pd.crosstab(isa["Resource"], isa["status"])
    fact_check = isa["Resource"].str.startswith("TeyitOrg")
    summary["isakulaksiz"] = {
        "rows": int(len(isa)), "columns": list(isa.columns),
        "label_counts": {str(k): int(v) for k, v in isa["status"].value_counts().items()},
        "resource_x_status": {r: {str(c): int(table.loc[r, c]) for c in table.columns} for r in table.index},
        "cramers_v_resource_status": round(cramers_v(table), 4),
        "cramers_v_publisher_status": round(cramers_v(pd.crosstab(np.where(fact_check, "Teyit", "TRT"), isa["status"])), 4),
        "fact_check_records": int(fact_check.sum()), "fact_check_share": round(float(fact_check.mean()), 4),
        "fake_class_from_fact_checker_share": round(float(fact_check[isa["status"] == 0].mean()), 4),
        "fact_check_org_mentions_in_text": org_mentions(isa_text),
        "text_only_cv_predict_status": text_cv(isa_text, isa["status"].tolist()),
        "text_only_cv_predict_publisher": text_cv(isa_text, np.where(fact_check, "Teyit", "TRT").tolist()),
        "note": "The dataset card says 5325 rows; the file at this revision has 5326.",
    }

    # --- MiDe22 --------------------------------------------------------------
    mide = pd.read_csv(io.BytesIO(raw["mide22"]), sep="\t")
    summary["mide22"] = {"rows": int(len(mide)), "columns": list(mide.columns),
                         "label_counts": {str(k): int(v) for k, v in mide["label"].value_counts().items()},
                         "fact_check_org_mentions_in_text": org_mentions(mide["tweet"].astype(str).tolist()),
                         "note": "Tweets labelled from fact-check verdicts by the dataset authors; the corpus kept True/False only."}

    # --- ClickbaitTR ---------------------------------------------------------
    cb_frames = []
    for name, publisher, label in (("clickbaittr_limon", "Limon Haber", "clickbait"),
                                   ("clickbaittr_diken", "Diken", "non-clickbait"),
                                   ("clickbaittr_evrensel", "Evrensel", "non-clickbait")):
        frame = pd.read_csv(io.BytesIO(raw[name]))
        cb_frames.append(pd.DataFrame({"text": frame["full_text"].astype(str), "publisher": publisher, "label": label}))
    cb = pd.concat(cb_frames, ignore_index=True)
    cb_table = pd.crosstab(cb["publisher"], cb["label"])
    sample = cb.sample(n=min(len(cb), 20000), random_state=20260908)
    summary["clickbaittr"] = {
        "rows_used_by_our_pipeline": int(len(cb)),
        "publisher_x_label": {p: {c: int(cb_table.loc[p, c]) for c in cb_table.columns} for p in cb_table.index},
        "cramers_v_publisher_label": round(cramers_v(cb_table), 4),
        "label_semantics": "clickbait vs non-clickbait headline; the label is assigned per Twitter account by design (dataset README)",
        "our_pipeline_mapping": "src/ai_core/ingest/prep_30k_data.py maps clickbait -> 0 (fake) and non-clickbait -> 1 (real)",
        "text_only_cv_predict_label_20k_sample": text_cv(sample["text"].tolist(), sample["label"].tolist()),
    }

    # --- trace our v2 corpus back to the sources ---------------------------
    index: dict[str, str] = {}
    for text, resource in zip(isa_text, isa["Resource"].astype(str)):
        index.setdefault(norm(text), f"isakulaksiz:{resource}")
    for text in mide["tweet"].astype(str):
        index.setdefault(norm(text), "mide22")
    for row in cb.itertuples():
        index.setdefault(norm(row.text), f"clickbaittr_{row.publisher}")
    trace, by_group = Counter(), Counter()
    group_label = Counter()
    from full_leakage_audit import group_of
    with V2_CORPUS.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            source = index.get(norm(row.get("text", "")), "not_matched")
            group = group_of(row)
            trace[(group, source)] += 1
            by_group[group] += 1
            group_label[(row.get("publisher", ""), str(row.get("label", "")))] += 1
    summary["our_v2_corpus"] = {
        "records": int(sum(by_group.values())),
        "group_x_traced_source": {f"{g} <- {s}": n for (g, s), n in sorted(trace.items())},
        "publisher_x_label_top": {f"{p} | label={lab}": n for (p, lab), n in group_label.most_common(15)},
    }
    pub = pd.DataFrame([(p, lab, n) for (p, lab), n in group_label.items()], columns=["publisher", "label", "n"])
    pub_table = pub.pivot_table(index="publisher", columns="label", values="n", aggfunc="sum", fill_value=0)
    summary["our_v2_corpus"]["cramers_v_publisher_label"] = round(cramers_v(pub_table), 4)

    # v17 answers whose evidence came from the isakulaksiz block, by original Resource.
    v2_ids = {}
    with V2_CORPUS.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            v2_ids[row["id"]] = index.get(norm(row.get("text", "")), "not_matched")
    v17_trace, v17_correct = Counter(), Counter()
    with (ROOT / "results/facturk_full_v17/predictions.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["final_verdict"] not in {"DOĞRU", "YALAN"}:
                continue
            source = row.get("selected_source_id", "")
            traced = "web" if source.startswith("web") else v2_ids.get(source, "not_matched")
            v17_trace[traced] += 1
            v17_correct[traced] += row["final_verdict"] == row["gold_verdict"]
    summary["v17_answers_by_traced_source"] = {k: {"answered": n, "correct": v17_correct[k]}
                                               for k, n in v17_trace.most_common()}

    out = args.out / "e1_summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "sources"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
