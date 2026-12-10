#!/usr/bin/env python3
"""
D2 — Etiket kapisi ablasyonu karsilastirmasi.

On kayit: docs/preregistration/2026-12-10_D2_etiket_kapisi_ablasyonu_on_kayit.md
(dal ablation/no-label-gate, commit d1e24af).

Kosular: C (kontrol, etiket kapisi acik, web tekrar oynatma), A1 (ablasyon),
A2 (ablasyon + NLI atlama kapali), v17 (orijinal). Hicbir sayi elle girilmez.

Kullanim:
  python scripts/d2_compare.py \
      --run v17=results/facturk_full_v17 \
      --run C=results/ablation_nolabel_v1/run_C_control \
      --run A1=results/ablation_nolabel_v1/run_A1_no_label_gate \
      --run A2=results/ablation_nolabel_v1/run_A2_no_label_gate_no_bypass \
      --b2 results/baselines_v1/b2_predictions.csv \
      --nn results/facturk_full_v17/nearest_neighbors.json \
      --out results/ablation_nolabel_v1/d2_comparison.json
"""
import argparse
import csv
import importlib.util
import json
import os
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("d1_strata", ROOT / "scripts" / "d1_strata.py")
d1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d1)

SEED = 20260908
N_BOOT = 2000
CUTS = (0.8385393619537354, 0.8553047180175781)   # Kosu B, on kayitta sabit
MARGIN = 0.05                                       # on kayitli yorum siniri


def load_run(d):
    rows = list(csv.DictReader(open(Path(d) / "predictions.csv", encoding="utf-8")))
    out = {}
    for r in rows:
        ab = d1.is_abstain(r["abstained"])
        out[r["claim_id"].strip()] = {"gold": d1.norm(r["gold_verdict"]),
                                      "pred": None if ab else d1.norm(r["final_verdict"]),
                                      "raw": r["raw_status"]}
    return out


def summary(run, ids):
    ans = [i for i in ids if run[i]["pred"] is not None]
    ok = sum(run[i]["pred"] == run[i]["gold"] for i in ans)
    return {"n": len(ids), "n_answered": len(ans),
            "coverage": round(len(ans) / len(ids), 4) if ids else None,
            "accuracy_answered": round(ok / len(ans), 4) if ans else None,
            "macro_f1_answered": round(d1.macro_f1([run[i]["gold"] for i in ans],
                                                    [run[i]["pred"] for i in ans]), 4) if ans else None}


def acc_on(run, ids):
    ans = [i for i in ids if run[i]["pred"] is not None]
    return sum(run[i]["pred"] == run[i]["gold"] for i in ans) / len(ans) if ans else float("nan")


def boot_delta(ra, rb, ids):
    """acc(ra) - acc(rb), her biri kendi cevapladigi iddialarda; iddialar uzerinde bootstrap."""
    rng = random.Random(SEED)
    base = acc_on(ra, ids) - acc_on(rb, ids)
    ds = []
    for _ in range(N_BOOT):
        s = [ids[rng.randrange(len(ids))] for _ in ids]
        ds.append(acc_on(ra, s) - acc_on(rb, s))
    ds.sort()
    return round(base, 4), round(ds[int(0.025 * N_BOOT)], 4), round(ds[int(0.975 * N_BOOT) - 1], 4)


def paired(ra, rb, ids):
    both = [i for i in ids if ra[i]["pred"] is not None and rb[i]["pred"] is not None]
    pairs = [(ra[i]["pred"] == ra[i]["gold"], rb[i]["pred"] == rb[i]["gold"]) for i in both]
    b, c, chi2, p = d1.mcnemar(pairs)
    return {"n_both_answered": len(both), "a_only_correct": b, "b_only_correct": c,
            "mcnemar_chi2": round(chi2, 4), "p": round(p, 5)}


def transitions(ra, rb, ids):
    lab = lambda x: "ÇEKİMSER" if x["pred"] is None else x["pred"]
    t = {}
    for i in ids:
        k = "%s -> %s" % (lab(rb[i]), lab(ra[i]))
        t[k] = t.get(k, 0) + 1
    return dict(sorted(t.items(), key=lambda kv: -kv[1]))


def strata_table(run, b2, sim, ids):
    bounds = [(-1.0, CUTS[0]), (CUTS[0], CUTS[1]), (CUTS[1], 2.0)]
    labels = ["sim <= %.4f" % CUTS[0], "%.4f < sim <= %.4f" % CUTS, "sim > %.4f" % CUTS[1]]
    rows = []
    for (lo, hi), lab in zip(bounds, labels):
        sub = [i for i in ids if lo < sim[i] <= hi]
        ans = [i for i in sub if run[i]["pred"] is not None]
        trip = [(run[i]["gold"], run[i]["pred"], b2[i]) for i in ans]
        pairs = [(g == s, g == t) for g, s, t in trip]
        _, _, _, p = d1.mcnemar(pairs)
        dd, lo_ci, hi_ci = d1.boot_diff_ci(trip)
        s = summary(run, sub)
        s.update({"label": lab, "b2_macro_f1_answered":
                  round(d1.macro_f1([x[0] for x in trip], [x[2] for x in trip]), 4) if trip else None,
                  "delta_f1_vs_b2": dd, "ci95": [lo_ci, hi_ci], "mcnemar_p": round(p, 5)})
        rows.append(s)
    return rows


def web_replay_stats(run_dir, v17_dir):
    def traces(d):
        out = {}
        p = Path(d) / "responses.jsonl"
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            out[r["claim_id"]] = r["response"].get("trace", {})
        return out
    t, t17 = traces(run_dir), traces(v17_dir)
    req = [c for c, x in t.items() if x.get("web_replay_requests")]
    v17_web = {c for c, x in t17.items() if x.get("web_retrieval_used")}
    used = {c for c, x in t.items() if x.get("web_retrieval_used")}
    return {"claims_requesting_web": len(req),
            "claims_using_web_evidence": len(used),
            "v17_claims_using_web_evidence": len(v17_web),
            "requested_but_no_archive": sum(1 for c in req if not t[c].get("web_replay_hit")),
            "used_web_here_not_in_v17": len(used - v17_web),
            "used_web_in_v17_not_here": len(v17_web - used)}


def verdict_agreement(ra, rb, ids):
    same = sum(1 for i in ids if ra[i]["pred"] == rb[i]["pred"])
    return {"n": len(ids), "identical": same, "rate": round(same / len(ids), 4)}


def interpret(lo, hi):
    if hi < -MARGIN:
        return "etiket: doğruluğun önemli bir kısmı korpus etiketinden geliyor"
    if lo >= -MARGIN and hi <= MARGIN:
        return "çıkarım: çıkarım zinciri doğruluğu tek başına taşıyor"
    return "belirsiz"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help="AD=dizin")
    ap.add_argument("--b2", required=True)
    ap.add_argument("--nn", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    dirs = dict(x.split("=", 1) for x in a.run)
    runs = {k: load_run(v) for k, v in dirs.items()}
    ids = sorted(runs["v17"])
    for k, r in runs.items():
        if sorted(r) != ids:
            raise SystemExit("Kosu %s farkli iddia kumesi iceriyor." % k)
    b2 = {r["claim_id"].strip(): d1.norm(r["b2_verdict"])
          for r in csv.DictReader(open(a.b2, encoding="utf-8"))}
    nn = json.load(open(a.nn, encoding="utf-8"))
    sim = {e["claim_id"]: float(e["cosine_similarity"]) for e in nn["neighbors"]}

    res = {"prereg": "docs/preregistration/2026-12-10_D2_etiket_kapisi_ablasyonu_on_kayit.md",
           "seed": SEED, "n_boot": N_BOOT, "cuts_run_B": list(CUTS), "runs": dirs,
           "summary": {k: summary(r, ids) for k, r in runs.items()}}
    res["validity_C_vs_v17"] = verdict_agreement(runs["C"], runs["v17"], ids)
    res["validity_C_vs_v17"]["passes_95pct"] = res["validity_C_vs_v17"]["rate"] >= 0.95
    comps = {}
    for x, y in (("A1", "C"), ("A2", "C"), ("A1", "v17"), ("A2", "A1")):
        if x in runs and y in runs:
            d, lo, hi = boot_delta(runs[x], runs[y], ids)
            comps["%s-%s" % (x, y)] = {
                "delta_accuracy_answered": d, "ci95": [lo, hi],
                "delta_coverage": round(res["summary"][x]["coverage"] - res["summary"][y]["coverage"], 4),
                "delta_macro_f1_answered": round(res["summary"][x]["macro_f1_answered"]
                                                 - res["summary"][y]["macro_f1_answered"], 4),
                "paired": paired(runs[x], runs[y], ids),
                "transitions_%s_to_%s" % (y, x): transitions(runs[x], runs[y], ids),
            }
    res["comparisons"] = comps
    prim = comps["A1-C"]
    res["primary"] = {"comparison": "A1-C", "delta_accuracy_answered": prim["delta_accuracy_answered"],
                      "ci95": prim["ci95"], "interpretation": interpret(*prim["ci95"])}
    res["strata_run_B"] = {k: strata_table(r, b2, sim, ids) for k, r in runs.items()}
    res["web_replay"] = {k: web_replay_stats(v, dirs["v17"]) for k, v in dirs.items() if k != "v17"}

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("%-5s %5s %8s %8s %8s" % ("kosu", "cev.", "kapsama", "dogruluk", "makroF1"))
    for k, s in res["summary"].items():
        print("%-5s %5d %8.4f %8.4f %8.4f" % (k, s["n_answered"], s["coverage"],
                                             s["accuracy_answered"], s["macro_f1_answered"]))
    v = res["validity_C_vs_v17"]
    print("\nGecerlilik C~v17: %d/%d ayni (%.4f) -> %s" % (v["identical"], v["n"], v["rate"],
                                                          "GECTI" if v["passes_95pct"] else "GECMEDI"))
    for k, c in comps.items():
        print("%-7s dAcc %+.4f [%+.4f; %+.4f]  dKapsama %+.4f  McNemar p=%.4f (n=%d)" % (
            k, c["delta_accuracy_answered"], c["ci95"][0], c["ci95"][1], c["delta_coverage"],
            c["paired"]["p"], c["paired"]["n_both_answered"]))
    print("\nBirincil yorum:", res["primary"]["interpretation"])
    print("\nKosu B dilimleri (dilim, n, kapsama, dogruluk, makroF1, dF1 vs B2, GA, p):")
    for k, rows in res["strata_run_B"].items():
        for r in rows:
            print("  %-4s %-26s %4d %6.3f %6s %6s %7s [%s; %s] %s" % (
                k, r["label"], r["n"], r["coverage"],
                "-" if r["accuracy_answered"] is None else "%.3f" % r["accuracy_answered"],
                "-" if r["macro_f1_answered"] is None else "%.3f" % r["macro_f1_answered"],
                "-" if r["delta_f1_vs_b2"] is None else "%+.3f" % r["delta_f1_vs_b2"],
                r["ci95"][0], r["ci95"][1], r["mcnemar_p"]))
    print("\nWeb tekrar oynatma:", json.dumps(res["web_replay"], ensure_ascii=False))
    print("\n->", a.out)


if __name__ == "__main__":
    main()
