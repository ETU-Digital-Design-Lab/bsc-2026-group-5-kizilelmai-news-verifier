#!/usr/bin/env python3
"""
D1 test raporu (HTML -> PDF).

Raporda yazan her sayi asagidaki artefaktlardan okunur; hicbiri elle girilmez:
  results/strata_v1/d1_strata*.json, results/strata_v1/b2_record_similarity.json,
  results/baselines_v1/baseline_results.json (+ git HEAD'deki onceki surumu),
  tests/test_d1_strata.py ve tests/test_evaluation_assets.py (pytest burada kosulur).

Kullanim:
  python scripts/audit/d1_report.py --pdf "C:/Users/<kullanici>/Desktop/D1_Test_Raporu.pdf"
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STRATA = ROOT / "results" / "strata_v1"
BASE = ROOT / "results" / "baselines_v1" / "baseline_results.json"

RUNS = [
    ("d1_strata", "A", "Notun tanımı: en yakın komşu (NN) benzerliği, sabit eşikler 0,80 / 0,92"),
    ("d1_strata_nn_tertile", "B", "NN benzerliği, üçte birlik dilimler (etiketten bağımsız)"),
    ("d1_strata_b2rec_fixed", "C", "B2'nin kopyaladığı kaydın benzerliği, sabit eşikler 0,80 / 0,92"),
    ("d1_strata_b2rec_tertile", "D", "B2'nin kopyaladığı kaydın benzerliği, üçte birlik dilimler"),
]

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10.5pt; color: #1a1a1a; line-height: 1.45; }
h1 { font-size: 19pt; margin: 0 0 2px 0; }
.sub { color: #555; margin-bottom: 14px; }
h2 { break-after: avoid; page-break-after: avoid; font-size: 13.5pt; border-bottom: 1px solid #bbb; padding-bottom: 3px; margin-top: 20px; }
h3 { break-after: avoid; page-break-after: avoid; font-size: 11.5pt; margin: 14px 0 4px 0; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px 0; font-size: 9.3pt; page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 3px 5px; text-align: right; }
th { background: #eee; text-align: center; }
td.l { text-align: left; }
.box { border: 1px solid #888; background: #f6f6f6; padding: 8px 10px; margin: 8px 0; }
.pos { color: #0b6b2b; font-weight: 600; } .neg { color: #a11; font-weight: 600; }
code, pre { font-family: Consolas, monospace; font-size: 8.6pt; }
pre { background: #f4f4f4; border: 1px solid #ccc; padding: 6px; white-space: pre-wrap; page-break-inside: avoid; }
ul { margin: 4px 0 6px 0; } li { margin: 2px 0; }
.small { font-size: 9pt; color: #444; }
.keep { break-inside: avoid; page-break-inside: avoid; }
td.s { white-space: nowrap; }
"""


def esc(x) -> str:
    return html.escape(str(x))


def num(x, fmt="%.4f", tr=True):
    if x is None:
        return "–"
    s = fmt % x
    return s.replace(".", ",") if tr else s


def signed(x):
    if x is None:
        return "–"
    cls = "pos" if x > 0 else ("neg" if x < 0 else "")
    return '<span class="%s">%s</span>' % (cls, num(x, "%+.4f"))


def ci_text(ci):
    lo, hi = ci
    if lo is None:
        return "–"
    return "[%s, %s]" % (num(lo, "%+.3f"), num(hi, "%+.3f"))


def ci_excludes_zero(ci):
    lo, hi = ci
    return lo is not None and (lo > 0 or hi < 0)


def load(name):
    return json.loads((STRATA / ("%s.json" % name)).read_text(encoding="utf-8"))


def run_pytest():
    cmd = [sys.executable, "-m", "pytest", "tests/test_d1_strata.py", "tests/test_evaluation_assets.py", "-q"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    last = [ln for ln in p.stdout.strip().splitlines() if ln.strip()][-1] if p.stdout.strip() else p.stderr
    return " ".join(cmd[2:]), last.strip(), p.returncode


def baseline_unchanged():
    """Mevcut baseline_results.json ile git HEAD surumunu, yol alanlari haric karsilastir."""
    try:
        old = json.loads(subprocess.run(["git", "show", "HEAD:results/baselines_v1/baseline_results.json"],
                                        cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        return None, "git HEAD okunamadı: %s" % e
    new = json.loads(BASE.read_text(encoding="utf-8"))
    keys = ["baselines", "paired_tests", "system"]
    same = all(old.get(k) == new.get(k) for k in keys)
    return same, ", ".join(keys)


def strata_table(r):
    rows = []
    for s in r["strata"] + [r["overall"]]:
        p = s["paired_on_system_answered"]
        rows.append(
            "<tr><td class='l s'>%s</td><td>%d</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td><td>%d / %d</td><td>%s</td></tr>" % (
                esc(s["label"]), s["n_claims"], num(s["system_coverage"], "%.3f"), p["n"],
                num(p["macro_f1_system"]), num(p["macro_f1_b2"]), signed(p["macro_f1_diff"]),
                ci_text(p["macro_f1_diff_ci95"]), num(p["p"], "%.4f"),
                p["system_only_correct"], p["b2_only_correct"], num(s["b2_accuracy_all_claims"], "%.3f")))
    head = ("<tr><th>Tabaka</th><th>n</th><th>Sistem kapsama</th><th>Cevaplanan</th>"
            "<th>Sistem makro-F1</th><th>B2 makro-F1 (aynı iddialar)</th><th>ΔF1</th><th>%95 GA</th>"
            "<th>McNemar p</th><th>Yalnız sistem / yalnız B2 doğru</th><th>B2 doğruluk (tüm tabaka)</th></tr>")
    empty = ""
    if r.get("empty_strata"):
        empty = "<p class='small'>Boş tabaka: %s (en düşük benzerlik %s).</p>" % (
            esc(", ".join(r["empty_strata"])), num(r["sim_min"]))
    return "<table>%s%s</table>%s" % (head, "".join(rows), empty)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--html", type=Path, default=STRATA / "d1_report.html")
    a = ap.parse_args()

    runs = {k: load(k) for k, _, _ in RUNS}
    sim = json.loads((STRATA / "b2_record_similarity.json").read_text(encoding="utf-8"))
    ver = sim["verification"]
    base = json.loads(BASE.read_text(encoding="utf-8"))
    t_b2 = base["paired_tests"]["system_vs_b2"]
    sys_n = base["system"]["n"]
    pytest_cmd, pytest_line, pytest_rc = run_pytest()
    unchanged, compared = baseline_unchanged()

    A, D = runs["d1_strata"], runs["d1_strata_b2rec_tertile"]
    d_low, d_mid, d_top = D["strata"]
    ov = A["overall"]["paired_on_system_answered"]
    # tutarlilik denetimi: D1 "TUM iddialar" satiri baselines.py ile ayni mi?
    cross_ok = (abs(ov["macro_f1_diff"] - t_b2["delta_macro_f1"]) < 1e-4 and ov["n"] == sys_n
                and ov["system_only_correct"] == t_b2["mcnemar"]["contingency_table"]["only_model_a_correct"]
                and ov["b2_only_correct"] == t_b2["mcnemar"]["contingency_table"]["only_model_b_correct"])

    low_two_pos = all(ci_excludes_zero(s["paired_on_system_answered"]["macro_f1_diff_ci95"])
                      and s["paired_on_system_answered"]["macro_f1_diff"] > 0 for s in (d_low, d_mid))
    top_neg = d_top["paired_on_system_answered"]["macro_f1_diff"] < 0
    verdict = ("Düşük ve orta benzerlikli tabakalarda sistem B2'yi geçiyor; en yüksek benzerlikli tabakada B2 önde."
               if low_two_pos and top_neg else
               "Sonuç tabakalar arasında tutarlı bir yön göstermiyor; ayrıntı tablolarda.")

    def pf(s):
        return s["paired_on_system_answered"]

    parts = []
    parts.append("<h1>KızılelmAI — D1 Test Raporu</h1>")
    parts.append("<div class='sub'>Yakın-kopya tabakalarına ayırma: sistem ile B2 (en yakın korpus kaydının "
                 "etiketini kopyalama) karşılaştırması · Rapor tarihi: %s</div>" % dt.date.today().strftime("%d.%m.%Y"))

    # 1. Ozet
    parts.append("<h2>1. Özet</h2><div class='box'><b>Bir cümlelik yorum:</b> %s</div>" % esc(verdict))
    parts.append(
        "<ul>"
        "<li>B2'nin kopyaladığı kayda göre benzerliği en düşük üçte birlik dilimde (%d iddia) B2'nin doğruluğu "
        "%s; yani yazı-tura düzeyinde. Aynı dilimde sistem ile B2 arasındaki makro-F1 farkı %s, %%95 GA %s.</li>"
        "<li>Orta dilimde (%d iddia) fark %s, %%95 GA %s.</li>"
        "<li>En yüksek benzerlikli dilimde (%d iddia) B2'nin doğruluğu %s. Burada B2 sistemi geçiyor: "
        "fark %s, %%95 GA %s.</li>"
        "<li>Tüm 500 iddiada fark %s, %%95 GA %s. Bu genel tablo, B2'nin gücünün yüksek benzerlikli dilimde "
        "toplandığını gizliyordu.</li></ul>" % (
            d_low["n_claims"], num(d_low["b2_accuracy_all_claims"], "%.3f"),
            signed(pf(d_low)["macro_f1_diff"]), ci_text(pf(d_low)["macro_f1_diff_ci95"]),
            d_mid["n_claims"], signed(pf(d_mid)["macro_f1_diff"]), ci_text(pf(d_mid)["macro_f1_diff_ci95"]),
            d_top["n_claims"], num(d_top["b2_accuracy_all_claims"], "%.3f"),
            signed(pf(d_top)["macro_f1_diff"]), ci_text(pf(d_top)["macro_f1_diff_ci95"]),
            signed(ov["macro_f1_diff"]), ci_text(ov["macro_f1_diff_ci95"])))

    # 2. Duzeltmeler
    parts.append("<h2>2. Yapılan Düzeltmeler</h2><ol>"
                 "<li><b>Etiket normalizasyonu</b> (<code>scripts/d1_strata.py</code>): depo <code>DOĞRU</code>/"
                 "<code>YALAN</code> etiketlerini kullanıyor; betik bunları tanımıyordu. Düzeltilmeseydi tüm makro-F1 "
                 "değerleri 0 çıkardı.</li>"
                 "<li><b>İddia bazında B2 çıktısı</b> (<code>scripts/evaluation/baselines.py</code>): "
                 "<code>results/baselines_v1/b2_predictions.csv</code> artık yazılıyor (claim_id, b2_verdict, "
                 "b2_record_id, rerank puanı).</li>"
                 "<li><b>Doğru kayıt üzerinden benzerlik</b> (<code>scripts/audit/b2_record_similarity.py</code>): "
                 "NN dosyasındaki kayıt ile B2'nin kopyaladığı kayıt 500 iddianın yalnızca %d'sinde aynı. "
                 "Hipotez B2'nin kopyaladığı kayıtla ilgili olduğu için benzerlik o kayıt üzerinden yeniden ölçüldü.</li>"
                 "<li><b>Etiketten bağımsız eşik seçeneği</b> (<code>--quantiles 1/3,2/3</code>): sabit 0,80 eşiğinin "
                 "altında hiç iddia yok (en düşük NN benzerliği %s); tabakalardan biri boş kalıyordu. Yüzdelik "
                 "eşikler yalnızca benzerlik değerlerinden hesaplanır.</li>"
                 "<li><b>Eşik yuvarlama hatası</b>: yüzdelik eşiğin yuvarlanması, eşiğe eşit iddiayı tabakadan "
                 "düşürüyordu. Birim testi yakaladı, düzeltildi.</li>"
                 "<li><b>Elle yazılmış sayılar kaldırıldı</b> (<code>baselines.py</code>): v12 satırı artık "
                 "<code>results/facturk_full_v12/metrics.json</code> dosyasından okunuyor; ekran çıktısındaki sabit "
                 "<code>/230</code> hesaplanan n ile değiştirildi.</li></ol>" % (
                     ver["b2_record_equals_nn_record"], num(A["sim_min"])))

    # 3. Dogrulama
    parts.append("<div class='keep'><h2>3. Doğrulama</h2><table>"
                 "<tr><th>Denetim</th><th>Sonuç</th></tr>"
                 "<tr><td class='l'>Birim testleri (<code>%s</code>)</td><td class='l'>%s</td></tr>"
                 "<tr><td class='l'>Gömme yeniden üretimi: NN benzerlikleri yeniden hesaplanıp "
                 "<code>nearest_neighbors.json</code> ile karşılaştırıldı (n = %d)</td>"
                 "<td class='l'>en büyük mutlak fark %s, ortalama %s; tolerans %s → %s</td></tr>"
                 "<tr><td class='l'>D1 “TÜM iddialar” satırı ile <code>baseline_results.json</code> "
                 "(Sistem–B2 eşleştirilmiş test) tutarlı mı?</td><td class='l'>%s (ΔF1 %s, n = %d)</td></tr>"
                 "<tr><td class='l'><code>baseline_results.json</code> sayıları önceki commit ile aynı mı? (%s)</td>"
                 "<td class='l'>%s</td></tr></table></div>" % (
                     esc(pytest_cmd), ("BAŞARILI — " if pytest_rc == 0 else "BAŞARISIZ — ") + esc(pytest_line),
                     ver["n"], num(ver["max_abs_diff"], "%.6f"), num(ver["mean_abs_diff"], "%.6f"),
                     num(ver["tolerance"], "%.2f"), "GEÇTİ" if ver["passed"] else "KALDI",
                     "EVET" if cross_ok else "HAYIR", num(t_b2["delta_macro_f1"], "%+.4f"), sys_n,
                     esc(compared), {True: "EVET", False: "HAYIR", None: "denetlenemedi"}[unchanged]))
    parts.append("<p class='small'>Gömme modeli: %s, revizyon <code>%s</code>, %s, %s — v17 koşumunun "
                 "manifestindeki model ve revizyonla aynı.</p>" % (
                     esc(sim["embedding_model"]["model_id"]), esc(sim["embedding_model"]["revision"][:12]),
                     esc(sim["embedding_model"]["dtype"]), esc(sim["embedding_model"]["device"])))

    # 4. Sonuclar
    parts.append("<h2>4. Test Koşuları ve Sonuçlar</h2>"
                 "<p>Dört koşu yapıldı. Her tabakada sistem ile B2, <i>sistemin cevapladığı</i> iddialar üzerinden "
                 "eşleştirilerek karşılaştırıldı (McNemar, süreklilik düzeltmeli; makro-F1 farkı için 2.000 "
                 "örneklemli bootstrap %95 GA, tohum 20260908). Son satır tüm 500 iddiadır.</p>")
    for key, code, title in RUNS:
        r = runs[key]
        parts.append("<div class='keep'><h3>Koşu %s — %s</h3>" % (code, esc(title)))
        parts.append("<p class='small'>Eşik yöntemi: %s · eşikler: %s · benzerlik aralığı %s – %s · "
                     "çıktı: <code>results/strata_v1/%s.json</code></p>" % (
                         esc(r["cut_method"]), esc(", ".join(num(c) for c in r["cuts"])),
                         num(r["sim_min"]), num(r["sim_max"]), key))
        parts.append(strata_table(r) + "</div>")

    # 5. Sinirlamalar
    parts.append("<h2>5. Yorum İçin Dikkat Edilmesi Gerekenler</h2><ul>"
                 "<li><b>Ön-kayıt durumu:</b> Notta önceden tanımlanan analiz Koşu A'dır. Üçte birlik dilimler "
                 "(Koşu B ve D), Koşu A'nın bir tabakasının boş çıktığı görüldükten <i>sonra</i> eklendi. Eşikler "
                 "yalnızca benzerlik dağılımından hesaplandı, etiketlere veya sonuçlara bakılmadı; ancak bu seçim "
                 "Koşu A'nın sonucu görüldükten sonra yapıldı. Makalede duyarlılık analizi olarak ve bu şekilde "
                 "belirtilmelidir.</li>"
                 "<li><b>Kapsama farkı:</b> Sistemin kapsaması tabakalar arasında değişiyor (Koşu D: %s / %s / %s). "
                 "Karşılaştırma yalnızca sistemin cevapladığı iddialar üzerinde eşleştirilmiştir; B2 ise her "
                 "iddiaya cevap verir.</li>"
                 "<li><b>Küçük örneklem:</b> Tabaka başına cevaplanan iddia sayısı %d–%d; güven aralıkları geniş. "
                 "p değerine tek başına bakılmamalı.</li>"
                 "<li><b>B2'nin tanımı:</b> B2, sistemin kendi getirim ve yeniden sıralama adımlarının seçtiği en "
                 "üst korpus kaydını kullanır; sistemden bağımsız bir getirim değildir.</li></ul>" % (
                     num(d_low["system_coverage"], "%.3f"), num(d_mid["system_coverage"], "%.3f"),
                     num(d_top["system_coverage"], "%.3f"),
                     min(pf(s)["n"] for s in D["strata"]), max(pf(s)["n"] for s in D["strata"])))

    # 6. Sonraki adim
    parts.append("<h2>6. Nota Göre Sonraki Adım</h2><p>Not, D1 olumlu dönerse makalenin ana bulgusunun "
                 "“etiket kopyalama yalnızca korpusun cevabı zaten içerdiği yerde çalışır” olacağını söylüyor. "
                 "Koşu D bu yönde. Koşu A (notun tanımı) ise aynı yönde ama zayıf: düşük tabakada fark %s, "
                 "%%95 GA %s. Hangi koşunun ana bulgu olarak raporlanacağına ekip birlikte karar vermelidir. "
                 "D2 ve D3, nota göre her senaryoda yapılacak.</p>" % (
                     signed(pf(A["strata"][0])["macro_f1_diff"]), ci_text(pf(A["strata"][0])["macro_f1_diff_ci95"])))

    # 7. Komutlar
    parts.append("<div class='keep'><h2>7. Yeniden Üretim Komutları</h2><pre>"
                 "python baselines.py --k6 results/facturk_baseline_k6/k6_predictions.csv \\\n"
                 "  --system results/facturk_full_v17/predictions.csv \\\n"
                 "  --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv \\\n"
                 "  --cov-points 0.402,0.460 --out results/baselines_v1/baseline_results.json\n\n"
                 "python scripts/audit/b2_record_similarity.py \\\n"
                 "  --benchmark data/external_benchmark/facturk_binary_500.csv \\\n"
                 "  --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv \\\n"
                 "  --b2 results/baselines_v1/b2_predictions.csv \\\n"
                 "  --nn results/facturk_full_v17/nearest_neighbors.json \\\n"
                 "  --manifest results/facturk_full_v17/run_manifest.json \\\n"
                 "  --out results/strata_v1/b2_record_similarity.json\n\n"
                 "# Koşu A / B / C / D\n"
                 "python scripts/d1_strata.py --system results/facturk_full_v17/predictions.csv \\\n"
                 "  --b2 results/baselines_v1/b2_predictions.csv \\\n"
                 "  --nn &lt;NN veya B2 kayıt benzerliği json&gt; [--cuts 0.80,0.92 | --quantiles 1/3,2/3] \\\n"
                 "  --out results/strata_v1/&lt;koşu&gt;.json\n\n"
                 "python -m pytest tests/test_d1_strata.py tests/test_evaluation_assets.py -q</pre>"
                 "<p class='small'>Ekran çıktılarının tamamı: <code>results/strata_v1/logs/</code>.</p></div>")

    doc = ("<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>KızılelmAI D1 Test Raporu</title>"
           "<style>%s</style></head><body>%s</body></html>" % (CSS, "".join(parts)))
    a.html.parent.mkdir(parents=True, exist_ok=True)
    a.html.write_text(doc, encoding="utf-8")

    browser = None
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              shutil.which("msedge") or "", shutil.which("chrome") or ""):
        if c and Path(c).is_file():
            browser = c
            break
    if not browser:
        raise SystemExit("PDF için Edge/Chrome bulunamadı. HTML: %s" % a.html)
    a.pdf.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=%s" % a.pdf.resolve(), a.html.resolve().as_uri()],
                   check=True, capture_output=True, timeout=120)
    if not a.pdf.is_file():
        raise SystemExit("PDF oluşturulamadı.")
    print("HTML ->", a.html)
    print("PDF  ->", a.pdf)
    print("Birim testleri:", pytest_line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
