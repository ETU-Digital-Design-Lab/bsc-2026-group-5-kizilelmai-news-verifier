#!/usr/bin/env python3
"""
D1b-4 insan onayi (ekip notu 3, bolum 3).

Ust tabakadaki 19 iddianin siniflandirmasini bir dil modeli yapti. Bu betik
iki adimla insan onayini kayda gecirir:

1) form   : Kor okuma formu uretir. Formda dil modelinin sinifi YOKTUR; okuyucu
            once kendi kararini verir (capalanma olmasin).
              python scripts/audit/d1b4_human_review.py form
            -> results/d1b_v1/d1b4_human_review_form.csv

2) merge  : Doldurulmus formu JSON'a isler. Insan karari gecerlidir; dil
            modeliyle uyusmayan satirlar listelenir.
              python scripts/audit/d1b4_human_review.py merge \
                  --reviewer "Ad Soyad" --date 2026-12-11

Gecerli siniflar: acik yakin kopya / sinirda / farkli onerme
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JSON_PATH = ROOT / "results" / "d1b_v1" / "d1b4_top_stratum_review.json"
FORM_PATH = ROOT / "results" / "d1b_v1" / "d1b4_human_review_form.csv"

CLASSES = ("açık yakın kopya", "sınırda", "farklı önerme")
# Dil modelinin dort sinifli etiketi -> notun uc sinifi
LLM_TO_NOTE = {
    "yakın kopya": "açık yakın kopya",
    "yakın kopya (sınırda)": "sınırda",
    "aynı konu, farklı önerme": "farklı önerme",
    "ilgisiz": "farklı önerme",
}
ALIASES = {"acik yakin kopya": "açık yakın kopya", "sinirda": "sınırda",
           "farkli onerme": "farklı önerme"}


def load():
    return json.load(open(JSON_PATH, encoding="utf-8"))


def save(d):
    with open(JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")


def ensure_fields(d):
    """LLM sinifini ayri alana tasir, insan alanlarini bos olarak ekler."""
    for c in d["claims"]:
        c.setdefault("llm_class", c.get("class"))
        c.setdefault("llm_class_3way", LLM_TO_NOTE[c["llm_class"]])
        c.setdefault("human_class", None)
        c.setdefault("human_note", "")
    d.setdefault("human_review", {
        "status": "bekliyor",
        "reviewer": None,
        "date": None,
        "classes": list(CLASSES),
        "rule": "İnsan kararı geçerlidir. Dil modeliyle uyuşmayan satırlar raporda yazılır.",
        "disagreements": None,
    })
    return d


def cmd_form(_):
    d = ensure_fields(load())
    save(d)
    with open(FORM_PATH, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["claim_id", "nn_sim", "b2_record_sim", "iddia", "b2_kayit_metni",
                    "insan_sinifi (açık yakın kopya / sınırda / farklı önerme)", "insan_notu"])
        for c in d["claims"]:
            w.writerow([c["claim_id"], c["nn_sim"], c["b2_record_sim"], c["claim"],
                        c["b2_record_text"], "", ""])
    print("form ->", FORM_PATH, "(%d satir). Dil modeli sinifi formda yok." % len(d["claims"]))


def cmd_merge(a):
    d = ensure_fields(load())
    rows = list(csv.reader(open(FORM_PATH, encoding="utf-8-sig")))[1:]
    by_id = {}
    for r in rows:
        cls = (r[5] or "").strip().lower()
        cls = ALIASES.get(cls, cls)
        if cls not in CLASSES:
            sys.exit("Gecersiz ya da bos sinif: %s -> '%s'" % (r[0], r[5]))
        by_id[r[0].strip()] = (cls, r[6].strip())
    ids = [c["claim_id"] for c in d["claims"]]
    if sorted(by_id) != sorted(ids):
        sys.exit("Formdaki iddialar JSON ile ayni degil.")
    dis = []
    for c in d["claims"]:
        c["human_class"], c["human_note"] = by_id[c["claim_id"]]
        c["class"] = c["human_class"]          # gecerli sinif: insan karari
        if c["human_class"] != c["llm_class_3way"]:
            dis.append({"claim_id": c["claim_id"], "llm": c["llm_class_3way"],
                        "human": c["human_class"]})
    d["counts_llm_3way"] = {k: sum(1 for c in d["claims"] if c["llm_class_3way"] == k) for k in CLASSES}
    d["counts"] = {k: sum(1 for c in d["claims"] if c["human_class"] == k) for k in CLASSES}
    d["annotator"] = ("İnsan: %s (%s). Dil modeli sınıfları llm_class alanında korunur."
                      % (a.reviewer, a.date))
    d["human_review"].update({"status": "tamamlandı", "reviewer": a.reviewer,
                              "date": a.date, "disagreements": dis})
    save(d)
    print("insan sayimi:", d["counts"])
    print("uyusmayan satir: %d" % len(dis))
    for x in dis:
        print("  %s  dil modeli=%s  insan=%s" % (x["claim_id"], x["llm"], x["human"]))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("form")
    m = sub.add_parser("merge")
    m.add_argument("--reviewer", required=True)
    m.add_argument("--date", required=True, help="YYYY-AA-GG")
    a = ap.parse_args()
    {"form": cmd_form, "merge": cmd_merge}[a.cmd](a)


if __name__ == "__main__":
    main()
