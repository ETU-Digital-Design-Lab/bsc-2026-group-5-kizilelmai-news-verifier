#!/usr/bin/env python3
"""
D1b-5 — Secim kontrolu (permutasyon testi).

Soru: Sistemin cevapladigi iddialar, B2'nin dogrulugu bakimindan tabakanin
rastgele bir alt kumesinden farkli mi? Ön kayit:
docs/preregistration/2026-12-10_D1b5_secim_kontrolu_on_kayit.md

Her dilim ve her taban icin: sistemin cevapladigi k iddia yerine, ayni dilimden
yerine koymadan rastgele k iddia secilir (2000 tekrar, tohum 20260908) ve
tabanin bu alt kumedeki dogrulugu hesaplanir. Gozlenen dogrulugun bu dagilimdaki
yeri iki yonlu p-degeri ile verilir. Hicbir sayi elle girilmez.

Kullanim:
  python scripts/d1b5_selection.py \
      --system results/facturk_full_v17/predictions.csv \
      --nn     results/facturk_full_v17/nearest_neighbors.json \
      --b2     results/baselines_v1/b2_predictions.csv \
      --b2dense results/d1b_v1/b2_dense_predictions.csv \
      --expect-cuts 0.8385393619537354,0.8553047180175781 \
      --out    results/d1b_v1/d1b5_selection.json
"""
import argparse
import csv
import json
import math
import os
import random
from fractions import Fraction

SEED = 20260908
N_PERM = 2000
TOL = 1e-12


def norm(v):
    v = (v or "").strip().strip('"').upper()
    if v in ("TRUE", "T", "1", "DOGRU", "DOĞRU"):
        return "TRUE"
    if v in ("FALSE", "F", "0", "YANLIS", "YANLIŞ", "YALAN"):
        return "FALSE"
    return v


def is_abstain(v):
    return str(v).strip().lower() in ("true", "1", "yes", "evet")


def nearest_rank_cuts(sims, quantiles):
    s = sorted(sims)
    n = len(s)
    return [s[min(n - 1, max(0, math.ceil(q * n) - 1))] for q in quantiles]


def permutation_test(correct, answered_mask, n_perm=N_PERM, seed=SEED):
    """correct: [bool] tabanin dilimdeki her iddiada dogru olup olmadigi.
    answered_mask: [bool] sistemin cevaplayip cevaplamadigi.
    Donus: gozlenen, beklenen, iki yonlu p, null dagilim ozetleri."""
    n = len(correct)
    k = sum(answered_mask)
    if n == 0 or k == 0 or k == n:
        return None
    obs = sum(c for c, a in zip(correct, answered_mask) if a) / k
    exp = sum(correct) / n
    rng = random.Random(seed)
    idx = list(range(n))
    null = []
    for _ in range(n_perm):
        pick = rng.sample(idx, k)
        null.append(sum(correct[i] for i in pick) / k)
    dev = abs(obs - exp)
    extreme = sum(1 for d in null if abs(d - exp) >= dev - TOL)
    p = (1 + extreme) / (n_perm + 1)
    srt = sorted(null)
    abst = [c for c, a in zip(correct, answered_mask) if not a]
    return {
        "n_stratum": n,
        "n_answered": k,
        "n_abstained": n - k,
        "acc_answered_observed": round(obs, 4),
        "acc_abstained": round(sum(abst) / len(abst), 4) if abst else None,
        "acc_stratum_expected": round(exp, 4),
        "diff_observed_minus_expected": round(obs - exp, 4),
        "null_q025": round(srt[int(0.025 * n_perm)], 4),
        "null_q975": round(srt[int(0.975 * n_perm) - 1], 4),
        "null_mean": round(sum(null) / n_perm, 4),
        "n_null_as_or_more_extreme": extreme,
        "p_two_sided": round(p, 5),
    }


def holm(pvals):
    """Holm-Bonferroni duzeltmesi; giris sirasini korur."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return [round(a, 5) for a in adj]


def load_baseline(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    return {r["claim_id"].strip(): norm(r["b2_verdict"]) for r in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--nn", required=True)
    ap.add_argument("--b2", required=True)
    ap.add_argument("--b2dense", required=True)
    ap.add_argument("--quantiles", default="1/3,2/3")
    ap.add_argument("--expect-cuts", default=None,
                    help="On kayittaki sinirlar; yeniden hesaplananla ayni degilse durur.")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    nn = json.load(open(a.nn, encoding="utf-8"))
    entries = nn["neighbors"] if isinstance(nn, dict) else nn
    sim = {str(e["claim_id"]).strip(): float(e["cosine_similarity"]) for e in entries}
    srows = list(csv.DictReader(open(a.system, encoding="utf-8")))
    bases = {"B2": load_baseline(a.b2), "B2-dense": load_baseline(a.b2dense)}

    claims = []
    for r in srows:
        cid = r["claim_id"].strip()
        claims.append({"id": cid, "sim": sim[cid], "gold": norm(r["gold_verdict"]),
                       "abst": is_abstain(r["abstained"]),
                       **{name: b[cid] for name, b in bases.items()}})

    qs = [Fraction(x.strip()) for x in a.quantiles.split(",")]
    cuts = nearest_rank_cuts([c["sim"] for c in claims], qs)
    if a.expect_cuts:
        exp_cuts = [float(x) for x in a.expect_cuts.split(",")]
        if any(abs(x - y) > 1e-9 for x, y in zip(cuts, exp_cuts)):
            raise SystemExit("Sinirlar on kayitla uyusmuyor: %s != %s" % (cuts, exp_cuts))
    bounds = [(-1.0, cuts[0]), (cuts[0], cuts[1]), (cuts[1], 2.0)]
    labels = ["sim <= %.4f" % cuts[0], "%.4f < sim <= %.4f" % (cuts[0], cuts[1]),
              "sim > %.4f" % cuts[1]]

    res = {"prereg": "docs/preregistration/2026-12-10_D1b5_secim_kontrolu_on_kayit.md",
           "seed": SEED, "n_perm": N_PERM, "cuts": cuts, "n_claims": len(claims),
           "p_definition": "(1 + #{|null-E| >= |obs-E|}) / (n_perm + 1), E = stratum accuracy",
           "baselines": {}}
    for name in bases:
        strata = []
        for (lo, hi), lab in zip(bounds, labels):
            sub = [c for c in claims if lo < c["sim"] <= hi]
            r = permutation_test([c[name] == c["gold"] for c in sub],
                                 [not c["abst"] for c in sub])
            r["label"] = lab
            strata.append(r)
        adj = holm([s["p_two_sided"] for s in strata])
        for s, h in zip(strata, adj):
            s["p_holm"] = h
        res["baselines"][name] = strata
    res["primary"] = "B2"

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("sinirlar:", ["%.4f" % c for c in cuts])
    hdr = "%-9s %-26s %4s %4s %8s %8s %8s %17s %8s %8s" % (
        "taban", "dilim", "n", "k", "gozlenen", "beklenen", "cekimser", "null %95", "p", "p_holm")
    print(hdr); print("-" * len(hdr))
    for name, strata in res["baselines"].items():
        for s in strata:
            print("%-9s %-26s %4d %4d %8.4f %8.4f %8.4f   [%.4f; %.4f] %8.4f %8.4f" % (
                name, s["label"], s["n_stratum"], s["n_answered"], s["acc_answered_observed"],
                s["acc_stratum_expected"], s["acc_abstained"], s["null_q025"], s["null_q975"],
                s["p_two_sided"], s["p_holm"]))
    print("\n->", a.out)


if __name__ == "__main__":
    main()
