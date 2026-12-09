#!/usr/bin/env python3
"""
D1b-2 — B2-dense: yeniden siralayici kullanmayan B2 varyanti.

Tanim: her iddia icin tum donmus korpusta e5-large kosinus benzerligi en yuksek
kayit bulunur ve etiketi kopyalanir. Yeniden siralayici yok, veto yok.

Bu kayit, v17 kosusunun nearest_neighbors.json dosyasindaki record_id alanidir
(evaluate_facturk_pipeline.py: tum korpus gommeleri uzerinde argmax). Bu betik
yeni gomme hesaplamaz; yalnizca o kaydin etiketini corpus.csv'den okur.

Cikti bicimi results/baselines_v1/b2_predictions.csv ile aynidir, boylece
scripts/d1_strata.py --b2 ile dogrudan kullanilir.

Kullanim:
  python scripts/evaluation/b2_dense.py \
      --system results/facturk_full_v17/predictions.csv \
      --nn     results/facturk_full_v17/nearest_neighbors.json \
      --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv \
      --b2     results/baselines_v1/b2_predictions.csv \
      --out    results/b2_dense_v1/b2_dense_predictions.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

LABEL_TO_VERDICT = {"1": "DOĞRU", "0": "YALAN"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", type=Path, required=True)
    ap.add_argument("--nn", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--b2", type=Path, default=None,
                    help="Mevcut B2 tahminleri; verilirse ozet karsilastirma yazilir.")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    with a.corpus.open(encoding="utf-8", newline="") as f:
        label = {str(r["id"]).strip(): str(r["label"]).strip() for r in csv.DictReader(f)}
    nn = json.loads(a.nn.read_text(encoding="utf-8"))["neighbors"]
    nn_map = {str(e["claim_id"]).strip(): (str(e["record_id"]).strip(), float(e["cosine_similarity"]))
              for e in nn}
    with a.system.open(encoding="utf-8", newline="") as f:
        sys_rows = list(csv.DictReader(f))

    rows, unresolved = [], []
    for r in sys_rows:
        cid = r["claim_id"].strip()
        rec, sim = nn_map.get(cid, (None, None))
        lbl = label.get(rec) if rec is not None else None
        verdict = LABEL_TO_VERDICT.get(lbl or "")
        if verdict is None:
            unresolved.append(cid)
            raise SystemExit("Cozulemeyen iddia: %s (kayit %s, etiket %r)" % (cid, rec, lbl))
        rows.append({"claim_id": cid, "gold_verdict": r["gold_verdict"].strip(),
                     "b2_verdict": verdict, "b2_record_id": rec,
                     "b2_cosine_similarity": sim, "b2_resolved": True})

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    n = len(rows)
    acc = sum(r["b2_verdict"] == r["gold_verdict"] for r in rows) / n
    summary = {"n": n, "accuracy_full": round(acc, 4), "unresolved": len(unresolved),
               "predictions_file": str(a.out)}
    if a.b2:
        with a.b2.open(encoding="utf-8", newline="") as f:
            old = {r["claim_id"].strip(): r for r in csv.DictReader(f)}
        summary["same_record_as_b2"] = sum(old[r["claim_id"]]["b2_record_id"].strip() == r["b2_record_id"]
                                           for r in rows)
        summary["same_verdict_as_b2"] = sum(old[r["claim_id"]]["b2_verdict"].strip() == r["b2_verdict"]
                                            for r in rows)
    (a.out.parent / "b2_dense_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
