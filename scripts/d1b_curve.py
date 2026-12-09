#!/usr/bin/env python3
"""
D1b-1 — Surekli esik egrisi.

Tabakalara bolmek yerine benzerlik esigi t surekli kaydirilir. Her t icin
sim <= t ve sim > t alt kumelerinde, sistemin cevapladigi iddialar uzerinde
eslestirilmis makro-F1 farki (sistem - B2) ve bootstrap %95 bandi hesaplanir.

t izgarasi benzerlik dagiliminin yuzdelikleridir (varsayilan %5..%95, %1 adim),
en yakin sira yontemiyle. Izgara yalnizca benzerlik degerlerine bakar.

Metrik ve bootstrap, scripts/d1_strata.py ile birebir aynidir (ayni fonksiyonlar
oradan yuklenir), boylece egri ile tabaka tablolari karsilastirilabilir.

Kullanim:
  python scripts/d1b_curve.py \
      --system results/facturk_full_v17/predictions.csv \
      --b2     results/baselines_v1/b2_predictions.csv \
      --nn     results/facturk_full_v17/nearest_neighbors.json \
      --out    results/d1b_v1/curve_nn_b2.json \
      --fig    results/d1b_v1/curve_nn_b2.png
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("d1_strata", ROOT / "scripts" / "d1_strata.py")
d1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d1)


def load_claims(system, b2, nn):
    sim = {str(e["claim_id"]).strip(): float(e["cosine_similarity"])
           for e in json.loads(Path(nn).read_text(encoding="utf-8"))["neighbors"]}
    with open(b2, encoding="utf-8", newline="") as f:
        b2map = {r["claim_id"].strip(): d1.norm(r["b2_verdict"]) for r in csv.DictReader(f)}
    claims = []
    with open(system, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            cid = r["claim_id"].strip()
            claims.append({"id": cid, "sim": sim[cid], "gold": d1.norm(r["gold_verdict"]),
                           "sys": d1.norm(r["final_verdict"]), "abst": d1.is_abstain(r["abstained"]),
                           "b2": b2map[cid]})
    return claims


def nearest_rank(sorted_vals, q):
    n = len(sorted_vals)
    return sorted_vals[min(n - 1, max(0, math.ceil(q * n) - 1))]


def side(sub, n_boot, seed):
    ans = [c for c in sub if not c["abst"]]
    rows = [(c["gold"], c["sys"], c["b2"]) for c in ans]
    if len(rows) < 2:
        d = lo = hi = None
    else:
        d, lo, hi = d1.boot_diff_ci(rows, n=n_boot, seed=seed)
    return {
        "n_claims": len(sub),
        "n_answered": len(ans),
        "coverage": round(len(ans) / len(sub), 4) if sub else None,
        "b2_accuracy_all": round(sum(c["b2"] == c["gold"] for c in sub) / len(sub), 4) if sub else None,
        "macro_f1_system": round(d1.macro_f1([r[0] for r in rows], [r[1] for r in rows]), 4) if rows else None,
        "macro_f1_b2": round(d1.macro_f1([r[0] for r in rows], [r[2] for r in rows]), 4) if rows else None,
        "delta_f1": d, "ci95": [lo, hi],
    }


def curve(claims, p_lo, p_hi, n_boot, seed):
    sims = sorted(c["sim"] for c in claims)
    pts = []
    for p in range(p_lo, p_hi + 1):
        t = nearest_rank(sims, p / 100)
        below = [c for c in claims if c["sim"] <= t]
        above = [c for c in claims if c["sim"] > t]
        pts.append({"percentile": p, "t": round(t, 6),
                    "below": side(below, n_boot, seed), "above": side(above, n_boot, seed)})
    return pts


def plot(pts, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    for key, color, lab in (("below", "#1f5fa8", "sim ≤ t"), ("above", "#c0392b", "sim > t")):
        xs = [p["percentile"] for p in pts if p[key]["delta_f1"] is not None]
        ys = [p[key]["delta_f1"] for p in pts if p[key]["delta_f1"] is not None]
        lo = [p[key]["ci95"][0] for p in pts if p[key]["delta_f1"] is not None]
        hi = [p[key]["ci95"][1] for p in pts if p[key]["delta_f1"] is not None]
        ax1.plot(xs, ys, color=color, lw=1.8, label=lab)
        ax1.fill_between(xs, lo, hi, color=color, alpha=0.15, lw=0)
    ax1.axhline(0, color="#333", lw=0.8)
    ax1.set_xlabel("eşik t (benzerlik yüzdeliği, %)")
    ax1.set_ylabel("ΔF1 (sistem − B2), cevaplanan iddialar")
    ax1.set_title("ΔF1 ve %95 bootstrap bandı")
    ax1.legend(frameon=False)
    ax1.grid(alpha=0.25)
    sec = ax1.secondary_xaxis("top", functions=(lambda x: x, lambda x: x))
    ticks = [p for p in pts if p["percentile"] % 15 == 5]
    sec.set_xticks([p["percentile"] for p in ticks])
    sec.set_xticklabels(["%.3f" % p["t"] for p in ticks], fontsize=7)
    sec.set_xlabel("t (kosinüs)", fontsize=8)

    xs = [p["percentile"] for p in pts]
    ax2.plot(xs, [p["below"]["n_claims"] for p in pts], color="#1f5fa8", lw=1.8, label="sim ≤ t: tüm iddialar")
    ax2.plot(xs, [p["below"]["n_answered"] for p in pts], color="#1f5fa8", lw=1.2, ls="--", label="sim ≤ t: cevaplanan")
    ax2.plot(xs, [p["above"]["n_claims"] for p in pts], color="#c0392b", lw=1.8, label="sim > t: tüm iddialar")
    ax2.plot(xs, [p["above"]["n_answered"] for p in pts], color="#c0392b", lw=1.2, ls="--", label="sim > t: cevaplanan")
    ax2.set_xlabel("eşik t (benzerlik yüzdeliği, %)")
    ax2.set_ylabel("iddia sayısı")
    ax2.set_title("Alt küme boyutu")
    ax2.legend(frameon=False, fontsize=8)
    ax2.grid(alpha=0.25)
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--b2", required=True)
    ap.add_argument("--nn", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fig", default=None)
    ap.add_argument("--title", default="")
    ap.add_argument("--p-lo", type=int, default=5)
    ap.add_argument("--p-hi", type=int, default=95)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20260908)
    a = ap.parse_args()

    claims = load_claims(a.system, a.b2, a.nn)
    pts = curve(claims, a.p_lo, a.p_hi, a.n_boot, a.seed)
    res = {"system": a.system, "b2": a.b2, "stratifier": a.nn, "n_claims": len(claims),
           "grid": "nearest-rank percentiles %d..%d step 1 (label-free)" % (a.p_lo, a.p_hi),
           "bootstrap": {"n": a.n_boot, "seed": a.seed, "interval": "percentile 95%"},
           "points": pts}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.fig:
        plot(pts, a.fig, a.title)
    for p in pts[::10]:
        b, u = p["below"], p["above"]
        print("p%02d t=%.4f | <=t n=%3d ans=%3d dF1=%+.3f [%+.3f,%+.3f] | >t n=%3d ans=%3d dF1=%s" % (
            p["percentile"], p["t"], b["n_claims"], b["n_answered"], b["delta_f1"], b["ci95"][0], b["ci95"][1],
            u["n_claims"], u["n_answered"],
            "-" if u["delta_f1"] is None else "%+.3f [%+.3f,%+.3f]" % (u["delta_f1"], *u["ci95"])))
    print("->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
