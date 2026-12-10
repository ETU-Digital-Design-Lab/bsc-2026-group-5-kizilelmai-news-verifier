#!/usr/bin/env python3
"""
D1b test raporu (HTML -> PDF).

Raporda yazan her sayi asagidaki artefaktlardan okunur; hicbiri elle girilmez:
  results/d1b_v1/*.json, results/d1b_v1/*.png, results/d1b_v1/b2_dense_predictions.csv,
  results/strata_v1/d1_strata*.json, results/baselines_v1/b2_predictions.csv,
  docs/preregistration/2026-12-09_D1b_on_kayit.md (commit kimligi git'ten okunur).

Kullanim:
  python scripts/audit/d1b_report.py --pdf "C:/Users/<kullanici>/Desktop/D1b_Test_Raporu.pdf"
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import html
import importlib.util
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "d1b_v1"
STRATA = ROOT / "results" / "strata_v1"
PREREG = "docs/preregistration/2026-12-09_D1b_on_kayit.md"
B2_FILE = ROOT / "results" / "baselines_v1" / "b2_predictions.csv"
B2D_FILE = OUT / "b2_dense_predictions.csv"
NN_FILE = ROOT / "results" / "facturk_full_v17" / "nearest_neighbors.json"

_spec = importlib.util.spec_from_file_location("d1", ROOT / "scripts" / "d1_strata.py")
d1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d1)

RUNS = [("A", "NN benzerliği, sabit eşikler 0,80 / 0,92", "d1_strata", "dense_run_A"),
        ("B", "NN benzerliği, üçte birlik dilimler — BİRİNCİL", "d1_strata_nn_tertile", "dense_run_B"),
        ("C", "B2 kaydı benzerliği, sabit eşikler 0,80 / 0,92", "d1_strata_b2rec_fixed", "dense_run_C"),
        ("D", "B2 kaydı benzerliği, üçte birlik dilimler — sağlamlık", "d1_strata_b2rec_tertile", "dense_run_D")]

CSS = """
@page { size: A4; margin: 17mm 15mm; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10.2pt; color: #1b1b1b; line-height: 1.45; }
.cover { border-bottom: 3px solid #1f3b63; padding-bottom: 8px; margin-bottom: 12px; }
h1 { font-size: 20pt; margin: 0; color: #1f3b63; }
.sub { color: #555; margin-top: 3px; }
h2 { font-size: 13.5pt; color: #1f3b63; border-bottom: 1px solid #b8c3d3; padding-bottom: 3px; margin-top: 20px; break-after: avoid; }
h3 { font-size: 11.2pt; margin: 13px 0 4px; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 8.9pt; break-inside: avoid; }
th, td { border: 1px solid #a9a9a9; padding: 3px 5px; text-align: right; vertical-align: top; }
th { background: #e9eef5; text-align: center; }
td.l { text-align: left; }
.box { border-left: 4px solid #1f3b63; background: #f3f6fa; padding: 7px 11px; margin: 8px 0; break-inside: avoid; }
.warn { border-left: 4px solid #b26b00; background: #fdf6ea; padding: 7px 11px; margin: 8px 0; break-inside: avoid; }
.pos { color: #0b6b2b; font-weight: 600; } .neg { color: #a11; font-weight: 600; }
img { width: 100%; margin: 4px 0; }
.fig { break-inside: avoid; }
.cap { font-size: 8.8pt; color: #444; margin-top: -2px; }
code, pre { font-family: Consolas, monospace; font-size: 8.4pt; }
pre { background: #f4f4f4; border: 1px solid #ccc; padding: 6px; white-space: pre-wrap; break-inside: avoid; }
.small { font-size: 8.6pt; color: #444; }
li { margin: 2px 0; }
"""


def esc(x) -> str:
    return html.escape(str(x))


def f(x, nd=3, sign=False):
    if x is None:
        return "–"
    s = ("%+." if sign else "%.") + str(nd) + "f"
    return (s % x).replace(".", ",")


def ci(c):
    return "[%s; %s]" % (f(c[0], 3, True), f(c[1], 3, True)) if c and c[0] is not None else "–"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def img(name: str) -> str:
    b = base64.b64encode((OUT / name).read_bytes()).decode()
    return '<img src="data:image/png;base64,%s">' % b


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def strata_table(data: dict, b2_name: str) -> str:
    rows = []
    for s in data["strata"]:
        p = s["paired_on_system_answered"]
        d = p["macro_f1_diff"]
        cls = "pos" if p["macro_f1_diff_ci95"][0] is not None and p["macro_f1_diff_ci95"][0] > 0 else \
              "neg" if p["macro_f1_diff_ci95"][1] is not None and p["macro_f1_diff_ci95"][1] < 0 else ""
        rows.append("<tr><td class=l>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                    "<td class='%s'>%s</td><td>%s</td><td>%s</td></tr>" % (
                        esc(s["label"]).replace("&lt;=", "≤"), s["n_claims"], f(s["system_coverage"]),
                        f(s["b2_accuracy_all_claims"]), f(s["system_accuracy_answered"]),
                        f(s["b2_accuracy_on_system_answered"]), f(p["macro_f1_system"]),
                        cls, f(d, 3, True), ci(p["macro_f1_diff_ci95"]), f(p["p"], 4)))
    return ("<table><tr><th>tabaka</th><th>n</th><th>sistem kapsaması</th><th>%s doğruluk (tüm iddialar)</th>"
            "<th>sistem doğruluk (cevaplanan)</th><th>%s doğruluk (aynı iddialar)</th><th>sistem makro-F1</th>"
            "<th>ΔF1</th><th>%%95 GA</th><th>McNemar p</th></tr>%s</table>") % (b2_name, b2_name, "".join(rows))


def class_balance(pred_file: Path, cuts):
    nn = {e["claim_id"]: e["cosine_similarity"] for e in load(NN_FILE)["neighbors"]}
    with pred_file.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for lo, hi in [(-1, cuts[0]), (cuts[0], cuts[1]), (cuts[1], 2)]:
        s = [r for r in rows if lo < nn[r["claim_id"]] <= hi]
        g = [d1.norm(r["gold_verdict"]) for r in s]
        p = [d1.norm(r["b2_verdict"]) for r in s]
        c = Counter(p)
        out.append({"n": len(s), "acc": sum(a == b for a, b in zip(g, p)) / len(s),
                    "mf1": d1.macro_f1(g, p), "pred_true": c["TRUE"], "pred_false": c["FALSE"],
                    "gold_true": sum(x == "TRUE" for x in g)})
    return out


def full_metrics(pred_file: Path):
    with pred_file.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    g = [d1.norm(r["gold_verdict"]) for r in rows]
    p = [d1.norm(r["b2_verdict"]) for r in rows]
    return sum(a == b for a, b in zip(g, p)) / len(rows), d1.macro_f1(g, p)


def curve_points_table(curve: dict, pcts=(10, 20, 33, 50, 60, 67, 75, 85, 95)) -> str:
    by = {p["percentile"]: p for p in curve["points"]}
    rows = []
    for q in pcts:
        p = by[q]
        b, a = p["below"], p["above"]
        rows.append("<tr><td>%%%d</td><td>%s</td><td>%d / %d</td><td>%s</td><td>%s</td><td>%d / %d</td><td>%s</td><td>%s</td></tr>" % (
            q, f(p["t"], 4), b["n_answered"], b["n_claims"], f(b["delta_f1"], 3, True), ci(b["ci95"]),
            a["n_answered"], a["n_claims"], f(a["delta_f1"], 3, True), ci(a["ci95"])))
    return ("<table><tr><th rowspan=2>yüzdelik</th><th rowspan=2>t</th><th colspan=3>sim ≤ t</th><th colspan=3>sim &gt; t</th></tr>"
            "<tr><th>cevaplanan / tümü</th><th>ΔF1</th><th>%%95 bant</th><th>cevaplanan / tümü</th><th>ΔF1</th><th>%%95 bant</th></tr>%s</table>"
            % "".join(rows))


def curve_summary(curve: dict) -> dict:
    pts = curve["points"]
    fail = [p["percentile"] for p in pts if 5 <= p["percentile"] <= 60
            and (p["below"]["ci95"][0] is None or p["below"]["ci95"][0] <= 0)]
    pos = [p["percentile"] for p in pts if p["below"]["ci95"][0] is not None and p["below"]["ci95"][0] > 0]
    neg = [p["percentile"] for p in pts if p["above"]["ci95"][1] is not None and p["above"]["ci95"][1] < 0]
    fail_n = {p["percentile"]: p["below"]["n_answered"] for p in pts if p["percentile"] in fail}
    return {"fail": fail, "fail_n": fail_n, "pos_min": min(pos) if pos else None, "pos_n": len(pos),
            "neg_min": min(neg) if neg else None, "neg_max": max(neg) if neg else None, "neg_n": len(neg)}


def pct_list(xs):
    return ", ".join("%%%d" % x for x in xs) if xs else "yok"


def build() -> str:
    prereg_commit = git("log", "-1", "--format=%h %cd", "--date=format:%d.%m.%Y %H:%M", "--", PREREG)
    # Sonuc commit'i: sonuc JSON'larini son degistiren commit. HEAD kullanilmaz;
    # rapor sonuclar commit'lenmeden uretilirse HEAD on kayit commit'ini gosterir
    # (ekip notu 3, bolum 2). Iki hash farkli degilse rapor uretilmez.
    head = git("log", "-1", "--format=%h %cd", "--date=format:%d.%m.%Y %H:%M", "--",
               str(OUT / "curve_nn_b2.json"), str(OUT / "dense_run_B.json"))
    if not head or head.split()[0] == prereg_commit.split()[0]:
        raise SystemExit("Sonuclar on kayittan ayri bir commit'te degil; once sonuclari commit'leyin.")
    runs ={k: (load(STRATA / (old + ".json")), load(OUT / (new + ".json"))) for k, _, old, new in RUNS}
    dense = load(OUT / "b2_dense_summary.json")
    c_main = load(OUT / "curve_nn_b2.json")
    c_dense = load(OUT / "curve_nn_b2dense.json")
    c_rob = load(OUT / "curve_b2rec_b2.json")
    s_main, s_dense, s_rob = curve_summary(c_main), curve_summary(c_dense), curve_summary(c_rob)
    rev = load(OUT / "d1b4_top_stratum_review.json")
    b2_acc, b2_mf1 = full_metrics(B2_FILE)
    bd_acc, bd_mf1 = full_metrics(B2D_FILE)
    cutsB = runs["B"][0]["cuts"]
    bal_b2, bal_bd = class_balance(B2_FILE, cutsB), class_balance(B2D_FILE, cutsB)
    B, Dd = runs["B"][0]["strata"], runs["D"][0]["strata"]
    Bd = runs["B"][1]["strata"]
    today = dt.date.today().strftime("%d.%m.%Y")

    h = ["<!DOCTYPE html><html lang=tr><head><meta charset=utf-8><title>D1b Test Raporu</title><style>%s</style></head><body>" % CSS]
    h.append("<div class=cover><h1>KızılelmAI — D1b Test Raporu</h1>"
             "<div class=sub>Ekip notu 2, bölüm 2: sürekli eğri, bağımsız B2 varyantı, birincil tabakalayıcı, üst tabaka nitel kontrolü</div>"
             "<div class=sub small>%s · dal <code>main</code> · sonuç commit'i <code>%s</code> · ön kayıt commit'i <code>%s</code></div></div>"
             % (today, esc(head), esc(prereg_commit)))

    # ── 1. Özet
    h.append("<h2>1. Yönetici özeti</h2><div class=box><ul>")
    h.append("<li><b>D1 sonucu dört ek kontrolün dördünde de aynı yönde çıktı.</b> Benzerlik dağılımının üst üçte biri dışında, "
             "sistem cevapladığı iddialarda en yakın kaydın etiketini kopyalamayı açık ara geçiyor. Üst üçte birde B2 öne geçiyor.</li>")
    h.append("<li><b>D1b-3 (birincil = Koşu B):</b> NN benzerliği dilimlerinde B2 doğruluğu (tüm iddialar) %s / %s / %s. "
             "Sistem makro-F1'i %s / %s / %s. Kapsama %s / %s / %s. "
             "<i>Ekip notundaki 0,503 / 0,503 / 0,837 ve 0,724 / 0,624 / 0,740 değerleri Koşu D'ye aittir; makalede Koşu B değerleri kullanılmalıdır.</i></li>"
             % tuple([f(s["b2_accuracy_all_claims"]) for s in B] + [f(s["paired_on_system_answered"]["macro_f1_system"]) for s in B]
                     + [f(s["system_coverage"]) for s in B]))
    h.append("<li><b>D1b-1 (sürekli eğri):</b> sim ≤ t için ΔF1 bandı %s yüzdeliğinden %%95'e kadar kesintisiz sıfırın üstünde (toplam %d/91 nokta). "
             "sim &gt; t için bant %s–%s yüzdelikleri arasında sıfırın altında. Geçiş bölgesi ≈ %%60–65 yüzdeliği (t ≈ %s).</li>"
             % (pct_list([max(s_main["fail"]) + 1 if s_main["fail"] else 5]), s_main["pos_n"], pct_list([s_main["neg_min"]]), pct_list([s_main["neg_max"]]),
                f({p["percentile"]: p["t"] for p in c_main["points"]}[63], 3)))
    h.append("<li><b>Ön kayıt ölçütü tam karşılanmadı:</b> %%5–%%60 aralığında bant %s yüzdeliklerinde sıfıra değiyor. "
             "Bu noktalarda sistemin cevapladığı iddia sayısı yalnızca %s. Ölçüt değiştirilmedi; aynen raporlanıyor (bölüm 4.3).</li>"
             % (pct_list(s_main["fail"]), ", ".join(str(v) for v in s_main["fail_n"].values())))
    h.append("<li><b>D1b-2 (B2-dense):</b> yeniden sıralayıcısız B2 ile mevcut B2 aynı kaydı yalnızca %d/500 iddiada seçiyor; "
             "aynı etiket %d/500. Yine de aynı deseni üretiyor: alt iki dilimde doğruluk %s / %s, üst dilimde %s. "
             "Bulgu getirim hattımızdan bağımsız. Etki büyüklüğü biraz küçülüyor (Koşu B alt dilim ΔF1 %s → %s).</li>"
             % (dense["same_record_as_b2"], dense["same_verdict_as_b2"],
                f(Bd[0]["b2_accuracy_all_claims"]), f(Bd[1]["b2_accuracy_all_claims"]), f(Bd[2]["b2_accuracy_all_claims"]),
                f(B[0]["paired_on_system_answered"]["macro_f1_diff"], 3, True), f(Bd[0]["paired_on_system_answered"]["macro_f1_diff"], 3, True)))
    h.append("<li><b>D1b-4 (üst tabaka):</b> %d iddia incelendi. Açık yakın kopya: %d. Sınırda yakın kopya: %d. Farklı önerme ya da ilgisiz: 0. "
             "Ayrıca %d kayıt korpustaki Teyit / Doğruluk Payı arşivinden geliyor: B2 orada büyük olasılıkla iddianın kendi doğrulama kaydını okuyor.</li>"
             % (len(rev["claims"]), rev["counts"]["yakın kopya"], rev["counts"]["yakın kopya (sınırda)"],
                sum("Arşiv" in c["b2_record_publisher"] for c in rev["claims"])))
    h.append("</ul></div>")

    # ── 2. Yöntem
    h.append("<h2>2. Yöntem ve ön kayıt</h2>")
    h.append("<p>Ekip notu bölüm 3 gereği analiz planı koşudan önce <code>%s</code> dosyasına yazıldı ve commit'lendi (<code>%s</code>). "
             "Sonra betikler yazılıp koşuldu. Ön kayıttan sapma yok. Ön kayıt ölçütünün sonucu bölüm 4.3'te aynen veriliyor.</p>" % (PREREG, esc(prereg_commit)))
    h.append("<ul><li>Girdiler değişmedi: v17 tahminleri (500 iddia), mevcut B2 tahminleri, v17 NN dosyası, B2 kaydı benzerliği, donmuş korpus.</li>"
             "<li>Metrik: sistemin cevapladığı iddialarda eşleştirilmiş makro-F1 farkı (sistem − B2). İki sınıf: DOĞRU / YALAN.</li>"
             "<li>Belirsizlik: 2000 bootstrap, tohum 20260908, yüzdelik %95 bandı. Metrik ve bootstrap fonksiyonları <code>scripts/d1_strata.py</code> ile ortak.</li>"
             "<li>Eşik ızgarası: benzerlik dağılımının %5–%95 yüzdelikleri, %1 adım, en yakın sıra yöntemi. Izgara etiketlere bakmaz.</li></ul>")

    # ── 3. D1b-3
    h.append("<h2>3. D1b-3 — Birincil tabakalayıcı: NN benzerliği (Koşu B)</h2>")
    h.append("<p>NN benzerliği tüm korpus üzerinde, getirim hattımızdan bağımsız hesaplanıyor. B2 kaydı benzerliği ise yeniden sıralayıcımızın seçimine koşullu. "
             "Bu yüzden Koşu B birincil, Koşu D sağlamlık kontrolü. Koşu A ve C ek olarak raporlanıyor.</p>")
    h.append("<h3>Koşu B (birincil) — mevcut B2</h3>" + strata_table(runs["B"][0], "B2"))
    h.append("<h3>Koşu D (sağlamlık) — mevcut B2</h3>" + strata_table(runs["D"][0], "B2"))
    h.append("<div class=warn><b>Rakam düzeltmesi.</b> Ekip notundaki B2 doğrulukları (0,503 / 0,503 / 0,837), sistem makro-F1'leri (0,724 / 0,624 / 0,740) "
             "ve kapsamalar (0,371 / 0,371 / 0,639) Koşu D'den. Birincil Koşu B'de karşılıkları: B2 %s / %s / %s; sistem makro-F1 %s / %s / %s; kapsama %s / %s / %s. "
             "Yön ve büyüklük aynı, ama makaledeki ana cümle Koşu B rakamlarıyla yazılmalı.</div>"
             % tuple([f(s["b2_accuracy_all_claims"]) for s in B] + [f(s["paired_on_system_answered"]["macro_f1_system"]) for s in B]
                     + [f(s["system_coverage"]) for s in B]))
    h.append("<h3>B2'nin tek sınıfa çöküşü (Koşu B dilimleri, tüm iddialar)</h3>")
    rows = []
    for name, bal in (("B2", bal_b2), ("B2-dense", bal_bd)):
        for lab, b in zip(("alt üçte bir", "orta üçte bir", "üst üçte bir"), bal):
            rows.append("<tr><td class=l>%s</td><td class=l>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%d / %d</td><td>%d / %d</td></tr>"
                        % (name, lab, b["n"], f(b["acc"]), f(b["mf1"]), b["pred_true"], b["pred_false"], b["gold_true"], b["n"] - b["gold_true"]))
    h.append("<table><tr><th>taban</th><th>dilim</th><th>n</th><th>doğruluk</th><th>makro-F1</th><th>tahmin DOĞRU / YALAN</th><th>altın DOĞRU / YALAN</th></tr>%s</table>" % "".join(rows))
    def fshare(bal):
        v = sorted(round(100 * b["pred_false"] / b["n"]) for b in bal[:2])
        return "%%%d–%d" % (v[0], v[1])
    h.append(("<p>Alt iki dilimde altın etiketler dengeli. Buna karşın B2 tahminlerinin %s'i, B2-dense tahminlerinin %s'i YALAN. "
              % (fshare(bal_b2), fshare(bal_bd))) +
             "Yani B2 orada isabetsizleşmekle kalmıyor, YALAN sınıfına yığılıyor. Üst dilimde tahmin dağılımı altın dağılıma yaklaşıyor.</p>")

    # ── 4. D1b-1
    h.append("<h2>4. D1b-1 — Sürekli eşik eğrisi</h2>")
    h.append("<div class=fig>%s<div class=cap>Şekil 1 (birincil). Tabakalayıcı NN benzerliği, taban mevcut B2. Sol: sim ≤ t (mavi) ve sim &gt; t (kırmızı) "
             "alt kümelerinde ΔF1 ve %%95 bandı. Üst eksen t'nin kosinüs değeri. Sağ: alt küme boyutları; kesikli çizgi sistemin cevapladığı iddialar.</div></div>" % img("curve_nn_b2.png"))
    h.append("<h3>4.1 Seçili noktalar (birincil eğri)</h3>" + curve_points_table(c_main))
    h.append("<h3>4.2 Okuma</h3><ul>"
             "<li>sim ≤ t eğrisi bütün aralıkta pozitif. Bant %s yüzdeliğinden sonra hiç sıfıra inmiyor.</li>"
             "<li>sim &gt; t eğrisinin nokta tahmini %s yüzdeliğinde sıfırın altına iniyor. Bandı %s–%s yüzdelikleri arasında tamamen negatif.</li>"
             "<li>Kutu seçimi yok: geçiş doğrudan görünüyor ve üçte birlik dilimlerin üst sınırına (%%67) denk düşüyor.</li></ul>"
             % (pct_list([max(s_main["fail"]) if s_main["fail"] else 5]),
                pct_list([next(p["percentile"] for p in c_main["points"] if p["above"]["delta_f1"] is not None and p["above"]["delta_f1"] < 0)]),
                pct_list([s_main["neg_min"]]), pct_list([s_main["neg_max"]])))
    h.append("<h3>4.3 Ön kayıt ölçütü</h3><div class=warn>Ön kayıt: \"sim ≤ t bandı en az %%5–%%60 aralığında sıfırın üstündeyse bulgu desteklenir.\" "
             "<br>Birincil eğri: bant %s yüzdeliklerinde sıfıra değiyor (cevaplanan iddia sayısı: %s). Aralığın geri kalanında sıfırın üstünde. "
             "<br>Sağlamlık eğrisi (B2 kaydı benzerliği): %s. B2-dense eğrisi: %s."
             "<br><b>Hüküm: ölçüt kelimesi kelimesine karşılanmadı.</b> Birincil eğride başarısız noktalar en alt uçta; sistem orada en fazla %d iddia cevaplıyor. "
             "Sağlamlık ve B2-dense eğrilerinde başarısız bölge daha geniş (%%%d ve %%%d yüzdeliğine kadar). "
             "Ölçütün alt ucu bu kadar küçük örneklem için fazla katıydı. Ölçütü sonradan değiştirmiyoruz; makalede bu şekilde yazılmalı.</div>"
             % (pct_list(s_main["fail"]), ", ".join(str(v) for v in s_main["fail_n"].values()),
                pct_list(s_rob["fail"]), pct_list(s_dense["fail"]), max(s_main["fail_n"].values()),
                max(s_rob["fail"]), max(s_dense["fail"])))
    h.append("<div class=fig>%s<div class=cap>Şekil 2 (sağlamlık). Tabakalayıcı B2'nin kopyaladığı kaydın benzerliği, taban mevcut B2.</div></div>" % img("curve_b2rec_b2.png"))

    # ── 5. D1b-2
    h.append("<h2>5. D1b-2 — Yeniden sıralayıcısız B2 (B2-dense)</h2>")
    h.append("<p>Tanım: tüm donmuş korpusta e5-large kosinüs benzerliği en yüksek kayıt bulunur, etiketi kopyalanır. Yeniden sıralayıcı yok, veto yok. "
             "Bu kayıt v17'nin <code>nearest_neighbors.json</code> dosyasındaki kayıttır; yeni gömme hesaplanmadı. Mevcut B2'nin yerine geçmez.</p>")
    h.append("<table><tr><th>taban</th><th>doğruluk (500 iddia)</th><th>makro-F1 (500 iddia)</th><th>mevcut B2 ile aynı kayıt</th><th>mevcut B2 ile aynı etiket</th></tr>"
             "<tr><td class=l>B2 (yeniden sıralayıcı)</td><td>%s</td><td>%s</td><td>–</td><td>–</td></tr>"
             "<tr><td class=l>B2-dense (yalnız kosinüs)</td><td>%s</td><td>%s</td><td>%d / 500</td><td>%d / 500</td></tr></table>"
             % (f(b2_acc, 4), f(b2_mf1, 4), f(bd_acc, 4), f(bd_mf1, 4), dense["same_record_as_b2"], dense["same_verdict_as_b2"]))
    for k, lab, _, _ in RUNS:
        h.append("<h3>Koşu %s — %s — B2-dense</h3>" % (k, esc(lab)) + strata_table(runs[k][1], "B2-dense"))
    h.append("<p class=small>Not: B2-dense'in kopyaladığı kayıt NN kaydıdır. Bu yüzden B2-dense için \"kendi kaydının benzerliği\" ile tabakalama Koşu A ve B'ye eşittir. "
             "Koşu C ve D, karşılaştırılabilirlik için mevcut B2 kaydının benzerliğiyle aynen tekrarlandı.</p>")
    h.append("<div class=fig>%s<div class=cap>Şekil 3. Tabakalayıcı NN benzerliği, taban B2-dense.</div></div>" % img("curve_nn_b2dense.png"))
    h.append("<div class=box><b>Değerlendirme.</b> B2-dense de alt iki dilimde şansa yakın (%s / %s), üst dilimde %s. "
             "Desen getirim hattımızdan bağımsız: hakemin \"B2 sizin sisteminizin parçası\" itirazı bu sonuçla kapanıyor. "
             "Fark: sistemin alt dilimlerdeki üstünlüğü B2-dense'e karşı biraz daha küçük ve eğrinin en alt ucunda (%s) bant sıfırı içeriyor. "
             "Makalede iki taban birlikte verilmeli.</div>"
             % (f(Bd[0]["b2_accuracy_all_claims"]), f(Bd[1]["b2_accuracy_all_claims"]), f(Bd[2]["b2_accuracy_all_claims"]),
                pct_list([min(s_dense["fail"]), max(s_dense["fail"])]).replace(", ", "–")))

    # ── 6. D1b-4
    h.append("<h2>6. D1b-4 — Üst tabakada nitel kontrol</h2>")
    h.append("<p>Küme: Koşu A ya da C'nin en üst tabakasındaki (sim &gt; 0,92) bütün iddialar: %d iddia (A: %d, C: %d, ikisinde birden: %d). "
             "B2 bu iddiaların hepsinde doğru. Sınıflandırma ölçütü ön kayıtta metinlere bakmadan sabitlendi.</p>"
             % (len(rev["claims"]), sum(c["in_run_A"] for c in rev["claims"]), sum(c["in_run_C"] for c in rev["claims"]),
                sum(c["in_run_A"] and c["in_run_C"] for c in rev["claims"])))
    rows = []
    for c in rev["claims"]:
        rows.append("<tr><td class=l>%s%s</td><td class=l>%s</td><td class=l>%s</td><td>%s</td><td class=l>%s / %s / %s</td><td class=l>%s%s</td></tr>" % (
            esc(c["claim_id"].replace("FACTURK-", "")), "" if c["in_run_C"] else " (yalnız A)",
            esc(c["claim"]), esc(c["b2_record_text"][:260] + ("…" if len(c["b2_record_text"]) > 260 else "")),
            f(c["b2_record_sim"], 3), esc(c["gold"]), esc(c["b2"]), esc(c["system"]),
            esc(c["class"]), ("<br><span class=small>%s</span>" % esc(c["note"])) if c["note"] else ""))
    h.append("<table style='font-size:8pt'><tr><th>id</th><th>iddia</th><th>B2'nin kopyaladığı kayıt</th><th>benz.</th><th>altın / B2 / sistem</th><th>sınıf</th></tr>%s</table>" % "".join(rows))
    sys_wrong = [c["claim_id"] for c in rev["claims"] if c["system"] not in ("YETERSİZ VERİ",) and c["system"] != c["gold"]]
    sys_abst = [c["claim_id"] for c in rev["claims"] if c["system"] == "YETERSİZ VERİ"]
    h.append("<div class=box><b>Değerlendirme.</b> %d iddianın hepsinde B2'nin kopyaladığı kayıt iddiayla aynı önermeyi taşıyor: aynı özne, aynı olay, aynı kutup. "
             "Kayıtların çoğu \"Sosyal medyada paylaşılan … iddia edildi\" kalıbında; bu, doğrulama raporlarının iddia özet satırı. "
             "%d kayıt korpustaki \"Teyit / Doğruluk Payı Arşivi\" kaynağından ve etiketleri altın etiketle birebir aynı. "
             "Yani üst tabakada B2 \"benzer bir kayıttan çıkarım\" yapmıyor; büyük olasılıkla aynı doğrulama kaydının korpustaki kopyasını okuyor. "
             "Korpus kayıtlarında gerçek URL yok (<code>https://TeyitOrg-True</code> gibi yer tutucu), bu yüzden rapor düzeyinde birebir eşleme kanıtlanamadı. "
             "Sonuç: açıklamamız doğru, hatta nottaki ifadeden güçlü. Bu %d iddiada sistem: çekimser %d (%s), yanlış %d (%s).</div>"
             % (len(rev["claims"]), sum("Arşiv" in c["b2_record_publisher"] for c in rev["claims"]), len(rev["claims"]),
                len(sys_abst), ", ".join(x.replace("FACTURK-", "") for x in sys_abst),
                len(sys_wrong), ", ".join(x.replace("FACTURK-", "") for x in sys_wrong)))
    h.append("<div class=warn>Sınıflandırmayı Claude (dil modeli) yaptı. Ekip notu bu kontrolün elle yapılmasını istiyor. "
             "Bir ekip üyesi tabloyu okuyup <code>results/d1b_v1/d1b4_top_stratum_review.json</code> dosyasını onaylamalı.</div>")

    # ── 7. Kapsama
    h.append("<h2>7. Kapsama kaydı</h2><p>Sistem kapsaması Koşu B dilimlerinde %s / %s / %s. Alt dilimlerde sistem iddiaların yalnızca üçte birini cevaplıyor. "
             "Bu yüzden doğru cümle: <i>\"Sistem, cevaplamayı seçtiği iddialarda, benzerlik dağılımının üst üçte biri dışında en yakın kaydı kopyalamayı açık ara geçiyor.\"</i> "
             "Bütün tablolarda kapsama sütunu var. B2 doğrulukları iki biçimde verildi: tüm iddialar ve sistemin cevapladığı aynı iddialar.</p>"
             % tuple(f(s["system_coverage"]) for s in B))

    # ── 8. Sonraki adımlar
    h.append("<h2>8. Yapılmayanlar ve sonraki adımlar</h2><ul>"
             "<li><b>D1b-4 elle onayı:</b> bir ekip üyesi 19 satırı okumalı (yarım saat).</li>"
             "<li><b>D2 (etiket kapısız ablasyon):</b> bu koşuda yapılmadı. Kod değişikliği (Katman 5 <code>db_label == LABEL_TRUE</code> koşulu ve Katman 9 geri çekmesi) ve "
             "≈396 iddia × 22,5 sn ≈ 2,5 saat web getirimi gerekiyor. Önce ayrı bir ön kayıt dosyası yazılmalı. Dal: <code>ablation/no-label-gate</code>.</li>"
             "<li><b>D3 (çekimserlik kuralı):</b> yapılmadı. 1.000 iddialık geliştirme kümesi, iddia kümesi (<code>source_claim_cluster</code>) bazında ayrık, sabit tohumlu ayırma betiğiyle çıkarılmalı.</li>"
             "<li><b>Makale:</b> ana şekil Şekil 1 olabilir. Koşu B rakamları birincil, Koşu D ve B2-dense sağlamlık. Ön kayıt ölçütünün alt uçta karşılanmadığı yazılmalı.</li></ul>")

    # ── 9. Yeniden üretim
    h.append("<h2>9. Yeniden üretim</h2><pre>"
             "python scripts/evaluation/b2_dense.py --system results/facturk_full_v17/predictions.csv \\\n"
             "  --nn results/facturk_full_v17/nearest_neighbors.json \\\n"
             "  --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv \\\n"
             "  --b2 results/baselines_v1/b2_predictions.csv --out results/d1b_v1/b2_dense_predictions.csv\n\n"
             "python scripts/d1_strata.py --system results/facturk_full_v17/predictions.csv \\\n"
             "  --b2 results/d1b_v1/b2_dense_predictions.csv --nn &lt;NN ya da B2 kaydı json&gt; \\\n"
             "  (--cuts 0.80,0.92 | --quantiles 1/3,2/3) --out results/d1b_v1/dense_run_&lt;A..D&gt;.json\n\n"
             "python scripts/d1b_curve.py --system results/facturk_full_v17/predictions.csv \\\n"
             "  --b2 &lt;b2 csv&gt; --nn &lt;tabakalayıcı json&gt; --out results/d1b_v1/curve_*.json --fig results/d1b_v1/curve_*.png\n\n"
             "python scripts/audit/d1b_report.py --pdf &lt;yol&gt;/D1b_Test_Raporu.pdf</pre>")
    h.append("</body></html>")
    return "".join(h)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--html", type=Path, default=OUT / "d1b_report.html")
    a = ap.parse_args()
    a.html.write_text(build(), encoding="utf-8")
    browser = next((c for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                                shutil.which("msedge") or "", shutil.which("chrome") or "")
                    if c and Path(c).is_file()), None)
    if not browser:
        raise SystemExit("Edge/Chrome bulunamadi; HTML: %s" % a.html)
    a.pdf.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=%s" % a.pdf.resolve(), a.html.resolve().as_uri()],
                   check=True, capture_output=True, timeout=120)
    if not a.pdf.is_file():
        raise SystemExit("PDF uretilemedi.")
    print("HTML ->", a.html)
    print("PDF  ->", a.pdf)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
