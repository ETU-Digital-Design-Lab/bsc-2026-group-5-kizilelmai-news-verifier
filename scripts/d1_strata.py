#!/usr/bin/env python3
"""
D1 — Yakin-kopya tabakalarina ayirma.

Soru: Sistemin B2'ye (en yakin korpus kaydinin etiketini kopyalama) karsi
gorunen zayifligi, kiyaslama kumesi ile korpusun ortusmesinden mi kaynaklaniyor?

Yontem: 500 iddiayi, korpustaki en yakin komsusuna kosinus benzerligine gore
tabakalara ayirir ve HER TABAKADA sistem ile B2'yi ESLESTIRILMIS olarak
karsilastirir. Esleştirme, sistemin o tabakada cevapladigi iddialar uzerinden
yapilir; B2 ayni iddialarda zorla tahmin ettirilir.

Hicbir sayi elle girilmez; hepsi asagidaki artefaktlardan okunur.

Kullanim:
  python3 scripts/d1_strata.py \
      --system results/facturk_full_v17/predictions.csv \
      --b2     results/baselines_v1/b2_predictions.csv \
      --nn     results/facturk_full_v17/nearest_neighbors.json \
      --out    results/strata_v1/d1_strata.json

Beklenen sutunlar:
  system csv : claim_id, final_verdict, gold_verdict, abstained
  b2 csv     : claim_id, b2_verdict            (gold_verdict varsa da okunur)
  nn json    : {"neighbors": [{"claim_id": ..., "cosine_similarity": ...}, ...]}
"""
import argparse, csv, json, math, os, random
from fractions import Fraction


# ───────────────────────── yardimcilar ─────────────────────────
def norm(v):
    """Hukum etiketini normalize et: TRUE / FALSE."""
    v = (v or "").strip().strip('"').upper()
    # Depo etiketleri: DOĞRU / YALAN (predictions.csv, b2_predictions.csv).
    # Bunlar eslenmezse macro_f1() TRUE/FALSE siniflarini hic gormez ve 0 doner.
    if v in ("TRUE", "T", "1", "DOGRU", "DOĞRU", "GERCEK", "GERÇEK"):
        return "TRUE"
    if v in ("FALSE", "F", "0", "YANLIS", "YANLIŞ", "YALAN"):
        return "FALSE"
    return v


def is_abstain(v):
    return str(v).strip().lower() in ("true", "1", "yes", "evet")


def chi2_sf_1df(x):
    """P(chi2_1 > x) = erfc(sqrt(x/2)).  scipy gerektirmez."""
    if x <= 0:
        return 1.0
    return math.erfc(math.sqrt(x / 2.0))


def mcnemar(pairs):
    """pairs: [(sistem_dogru_mu, b2_dogru_mu), ...] -> (b, c, chi2, p)
    b = sistem dogru & B2 yanlis, c = sistem yanlis & B2 dogru."""
    b = sum(1 for s, t in pairs if s and not t)
    c = sum(1 for s, t in pairs if t and not s)
    if b + c == 0:
        return b, c, 0.0, 1.0
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)      # süreklilik düzeltmeli
    return b, c, chi2, chi2_sf_1df(chi2)


def macro_f1(gold, pred):
    """Iki sinifli makro-F1 (TRUE ve FALSE siniflarinin F1 ortalamasi)."""
    f1s = []
    for cls in ("TRUE", "FALSE"):
        tp = sum(1 for g, p in zip(gold, pred) if p == cls and g == cls)
        fp = sum(1 for g, p in zip(gold, pred) if p == cls and g != cls)
        fn = sum(1 for g, p in zip(gold, pred) if p != cls and g == cls)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(f1s) / len(f1s)


def boot_diff_ci(rows, n=2000, seed=20260908):
    """rows: [(gold, sistem_pred, b2_pred)] -> makro-F1 farkinin %95 GA'si."""
    if not rows:
        return None, None, None
    rng = random.Random(seed)
    base = macro_f1([r[0] for r in rows], [r[1] for r in rows]) - \
           macro_f1([r[0] for r in rows], [r[2] for r in rows])
    diffs = []
    k = len(rows)
    for _ in range(n):
        s = [rows[rng.randrange(k)] for _ in range(k)]
        diffs.append(macro_f1([r[0] for r in s], [r[1] for r in s]) -
                     macro_f1([r[0] for r in s], [r[2] for r in s]))
    diffs.sort()
    lo = diffs[int(0.025 * n)]
    hi = diffs[int(0.975 * n) - 1]
    return round(base, 4), round(lo, 4), round(hi, 4)


def pick(fieldnames, *cands):
    for c in cands:
        if c in fieldnames:
            return c
    raise SystemExit("Sutun bulunamadi, aranan: %s | mevcut: %s"
                     % (", ".join(cands), ", ".join(fieldnames)))


# ───────────────────────── ana akis ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--b2", required=True)
    ap.add_argument("--nn", required=True)
    ap.add_argument("--cuts", default="0.80,0.92",
                    help="tabaka sinirlari, virgulle (varsayilan 0.80,0.92)")
    ap.add_argument("--quantiles", default=None,
                    help="--cuts yerine: sinirlari benzerlik dagiliminin yuzdeliklerinden al, "
                         "orn. 1/3,2/3. Yalnizca benzerlik degerlerine bakar; "
                         "etiketlere ve sistem/B2 sonuclarina bakmaz.")
    ap.add_argument("--out", default="d1_strata.json")
    a = ap.parse_args()

    # en yakin komsu benzerlikleri
    nn = json.load(open(a.nn, encoding="utf-8"))
    entries = nn["neighbors"] if isinstance(nn, dict) else nn
    sim = {str(e["claim_id"]).strip(): float(e["cosine_similarity"]) for e in entries}

    # sistem ciktilari
    srows = list(csv.DictReader(open(a.system, encoding="utf-8")))
    fn = srows[0].keys()
    c_id = pick(fn, "claim_id", "id")
    c_pred = pick(fn, "final_verdict", "predicted_verdict", "prediction")
    c_gold = pick(fn, "gold_verdict", "gold", "label")
    c_abst = pick(fn, "abstained", "is_abstain", "abstain")

    # B2 ciktilari
    brows = list(csv.DictReader(open(a.b2, encoding="utf-8")))
    bfn = brows[0].keys()
    b_id = pick(bfn, "claim_id", "id")
    b_pred = pick(bfn, "b2_verdict", "prediction", "predicted_verdict", "final_verdict")
    b2 = {str(r[b_id]).strip(): norm(r[b_pred]) for r in brows}

    claims = []
    missing_nn = missing_b2 = 0
    for r in srows:
        cid = str(r[c_id]).strip()
        if cid not in sim:
            missing_nn += 1
            continue
        if cid not in b2:
            missing_b2 += 1
            continue
        claims.append({
            "id": cid,
            "sim": sim[cid],
            "gold": norm(r[c_gold]),
            "sys": norm(r[c_pred]),
            "abst": is_abstain(r[c_abst]),
            "b2": b2[cid],
        })
    if missing_nn or missing_b2:
        print("UYARI: %d iddia nn'de, %d iddia B2'de bulunamadi ve atlandi."
              % (missing_nn, missing_b2))

    sims_sorted = sorted(c["sim"] for c in claims)
    if a.quantiles:
        # Kesir kabul eder ("1/3,2/3"): 0.6667 gibi ondalik yazim sirayi kaydirabilir.
        qs = [Fraction(x.strip()) for x in a.quantiles.split(",")]
        # en yakin sira (nearest-rank) yuzdeligi; yalnizca benzerlik degerlerinden.
        # Esik yuvarlanmaz: yuvarlanirsa esige esit iddia tabakasindan duser.
        n_s = len(sims_sorted)
        cuts = [sims_sorted[min(n_s - 1, max(0, math.ceil(q * n_s) - 1))] for q in qs]
        cut_method = "quantiles %s of similarity distribution (label-free)" % a.quantiles
    else:
        cuts = [float(x) for x in a.cuts.split(",")]
        cut_method = "fixed cuts %s" % a.cuts
    bounds = [(-1.0, cuts[0])] + \
             [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)] + \
             [(cuts[-1], 2.0)]

    res = {
        "n_claims": len(claims),
        "nn_file": a.nn,
        "cut_method": cut_method,
        "cuts": cuts,
        "sim_min": round(sims_sorted[0], 4),
        "sim_max": round(sims_sorted[-1], 4),
        "empty_strata": [],
        "sim_median_all": round(sorted(c["sim"] for c in claims)[len(claims) // 2], 4),
        "strata": [],
        "cumulative_below": [],
    }

    def block(sub, label):
        ans = [c for c in sub if not c["abst"]]
        sys_ok = sum(1 for c in ans if c["sys"] == c["gold"])
        b2_all_ok = sum(1 for c in sub if c["b2"] == c["gold"])
        pairs = [(c["sys"] == c["gold"], c["b2"] == c["gold"]) for c in ans]
        b, cdisc, chi2, p = mcnemar(pairs)
        rows = [(c["gold"], c["sys"], c["b2"]) for c in ans]
        d, lo, hi = boot_diff_ci(rows)
        return {
            "label": label,
            "n_claims": len(sub),
            "system_coverage": round(len(ans) / len(sub), 4) if sub else None,
            "n_answered": len(ans),
            "system_accuracy_answered": round(sys_ok / len(ans), 4) if ans else None,
            "b2_accuracy_all_claims": round(b2_all_ok / len(sub), 4) if sub else None,
            "b2_accuracy_on_system_answered":
                round(sum(1 for c in ans if c["b2"] == c["gold"]) / len(ans), 4) if ans else None,
            "paired_on_system_answered": {
                "n": len(ans),
                "system_only_correct": b,
                "b2_only_correct": cdisc,
                "mcnemar_chi2": round(chi2, 4),
                "p": round(p, 5),
                "macro_f1_system": round(macro_f1([r[0] for r in rows], [r[1] for r in rows]), 4) if rows else None,
                "macro_f1_b2": round(macro_f1([r[0] for r in rows], [r[2] for r in rows]), 4) if rows else None,
                "macro_f1_diff": d,
                "macro_f1_diff_ci95": [lo, hi],
            },
        }

    for lo_b, hi_b in bounds:
        sub = [c for c in claims if lo_b < c["sim"] <= hi_b]
        lab = ("sim <= %.4f" % hi_b) if lo_b < 0 else \
              ("sim > %.4f" % lo_b if hi_b > 1 else "%.4f < sim <= %.4f" % (lo_b, hi_b))
        if sub:
            res["strata"].append(block(sub, lab))
        else:
            res["empty_strata"].append(lab)
            print("UYARI: '%s' tabakasi bos (min benzerlik %.4f)." % (lab, sims_sorted[0]))

    # kumulatif: "yakin kopyasi olmayan" iddialar
    for cut in cuts:
        sub = [c for c in claims if c["sim"] <= cut]
        if sub:
            res["cumulative_below"].append(block(sub, "TUM sim <= %.4f" % cut))

    res["overall"] = block(claims, "TUM iddialar")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # ── ekrana ozet ──
    print("\nn = %d iddia, medyan en-yakin-komsu benzerligi = %.4f"
          % (res["n_claims"], res["sim_median_all"]))
    hdr = ("%-28s %5s %8s %10s %10s %10s %9s" %
           ("tabaka", "n", "kapsama", "sistem(c)", "B2(ayni)", "dF1", "p"))
    print("\n" + hdr); print("-" * len(hdr))
    for s in res["strata"] + res["cumulative_below"] + [res["overall"]]:
        pr = s["paired_on_system_answered"]
        print("%-28s %5d %8s %10s %10s %10s %9s" % (
            s["label"], s["n_claims"],
            "-" if s["system_coverage"] is None else "%.3f" % s["system_coverage"],
            "-" if s["system_accuracy_answered"] is None else "%.4f" % s["system_accuracy_answered"],
            "-" if s["b2_accuracy_on_system_answered"] is None else "%.4f" % s["b2_accuracy_on_system_answered"],
            "-" if pr["macro_f1_diff"] is None else "%+.4f" % pr["macro_f1_diff"],
            "%.4f" % pr["p"]))
    print("\n-> %s" % a.out)
    print("\nNOT: Tabakalar kucuk oldugu icin p degerine tek basina bakmayin;")
    print("     dF1 ve %95 guven araligini birlikte raporlayin.")


if __name__ == "__main__":
    main()
