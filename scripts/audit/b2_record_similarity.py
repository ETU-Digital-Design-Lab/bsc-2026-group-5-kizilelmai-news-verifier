#!/usr/bin/env python3
"""
D1 yardimcisi: B2'nin etiketini kopyaladigi kayit ile iddia arasindaki kosinus benzerligi.

Neden: results/facturk_full_v17/nearest_neighbors.json, iddianin gomme uzayindaki en
yakin korpus kaydini verir. B2 ise rerank puani en yuksek kaydin etiketini kopyalar
(scripts/evaluation/baselines.py). Iki kayit 500 iddianin yalnizca bir kisminda aynidir.
"B2 hazir kopyayi buldugu icin iyi" hipotezini test etmek icin benzerlik, B2'nin
GERCEKTEN kopyaladigi kayit uzerinden olculmelidir.

Yontem v17 kosumuyla birebir aynidir (evaluate_facturk_pipeline.py / engine.py):
  - model: intfloat/multilingual-e5-large, manifestteki revizyon, FP16
  - iddia: "query: " + claim ; kayit: "passage: " + text ; L2 normalize, ic carpim

Dogrulama: ayni kod NN kaydinin benzerligini de yeniden hesaplar ve
nearest_neighbors.json ile karsilastirir. En buyuk mutlak fark raporlanir; --tol
asilirsa betik durur (yeniden uretim basarisiz demektir).

Cikti JSON bicimi d1_strata.py --nn ile uyumludur:
  {"neighbors": [{"claim_id", "record_id", "cosine_similarity"}, ...], "verification": {...}}

Kullanim:
  python scripts/audit/b2_record_similarity.py \
      --benchmark data/external_benchmark/facturk_binary_500.csv \
      --corpus    data/corpus_snapshots/local_csv_20260913_v2/corpus.csv \
      --b2        results/baselines_v1/b2_predictions.csv \
      --nn        results/facturk_full_v17/nearest_neighbors.json \
      --manifest  results/facturk_full_v17/run_manifest.json \
      --out       results/strata_v1/b2_record_similarity.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def encode(model, texts, batch_size=16):
    vec = model.encode(texts, convert_to_numpy=True, batch_size=batch_size,
                       show_progress_bar=False).astype(np.float32)
    norms = np.linalg.norm(vec, axis=1, keepdims=True)
    if not np.isfinite(vec).all() or np.any(norms == 0):
        raise SystemExit("Gecersiz gomme vektoru.")
    return vec / norms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmark", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--b2", type=Path, required=True)
    ap.add_argument("--nn", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tol", type=float, default=0.01,
                    help="NN yeniden uretiminde izin verilen en buyuk mutlak fark (FP16 gurultusu)")
    a = ap.parse_args()

    import torch
    from sentence_transformers import SentenceTransformer

    manifest = json.loads(a.manifest.read_text(encoding="utf-8"))
    emb = manifest["models"]["embedding"]
    model_id, revision = emb["model_id"], emb["revision"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(model_id, revision=revision, device=device)
    model.half()

    bench = pd.read_csv(a.benchmark)
    claim_text = dict(zip(bench["benchmark_id"].astype(str), bench["claim"].astype(str)))
    corpus = pd.read_csv(a.corpus, keep_default_na=False)
    rec_text = dict(zip(corpus["id"].astype(str), corpus["text"].astype(str)))
    b2 = pd.read_csv(a.b2)
    b2_rec = dict(zip(b2["claim_id"].astype(str), b2["b2_record_id"].astype("Int64").astype(str)))
    nn = json.loads(a.nn.read_text(encoding="utf-8"))["neighbors"]
    nn_rec = {str(e["claim_id"]): str(e["record_id"]) for e in nn}
    nn_sim = {str(e["claim_id"]): float(e["cosine_similarity"]) for e in nn}

    ids = [str(e["claim_id"]) for e in nn]
    missing = [c for c in ids if c not in claim_text or c not in b2_rec
               or b2_rec[c] not in rec_text or nn_rec[c] not in rec_text]
    if missing:
        raise SystemExit("Eksik iddia/kayit: %s" % missing[:10])

    q = encode(model, ["query: " + claim_text[c] for c in ids])
    p_b2 = encode(model, ["passage: " + rec_text[b2_rec[c]] for c in ids])
    p_nn = encode(model, ["passage: " + rec_text[nn_rec[c]] for c in ids])
    sim_b2 = (q * p_b2).sum(axis=1)
    sim_nn = (q * p_nn).sum(axis=1)

    diffs = np.abs(sim_nn - np.array([nn_sim[c] for c in ids]))
    verification = {
        "method": "NN kaydi benzerligi yeniden hesaplandi ve nearest_neighbors.json ile karsilastirildi",
        "n": len(ids),
        "max_abs_diff": round(float(diffs.max()), 6),
        "mean_abs_diff": round(float(diffs.mean()), 6),
        "tolerance": a.tol,
        "passed": bool(diffs.max() <= a.tol),
        "b2_record_equals_nn_record": int(sum(b2_rec[c] == nn_rec[c] for c in ids)),
        "b2_sim_greater_than_nn_sim": int(sum(sb > sn + a.tol for sb, sn in zip(sim_b2, sim_nn))),
    }
    print(json.dumps(verification, ensure_ascii=False, indent=2))
    if not verification["passed"]:
        raise SystemExit("Yeniden uretim basarisiz: NN benzerlikleri tutmuyor.")

    out = {
        "description": "Iddia ile B2'nin etiketini kopyaladigi kayit arasindaki kosinus benzerligi",
        "embedding_model": {"model_id": model_id, "revision": revision, "dtype": "fp16", "device": device},
        "verification": verification,
        "neighbors": [
            {"claim_id": c, "record_id": b2_rec[c], "cosine_similarity": float(s),
             "nn_record_id": nn_rec[c], "nn_cosine_similarity": nn_sim[c]}
            for c, s in zip(ids, sim_b2)
        ],
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
