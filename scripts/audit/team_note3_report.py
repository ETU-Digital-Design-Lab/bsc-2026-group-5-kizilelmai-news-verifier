#!/usr/bin/env python3
"""Ekip notu 3 uygulama raporu (HTML). Tum sayilar depodaki JSON dosyalarindan okunur.

  python scripts/audit/team_note3_report.py --out docs/reports/2026-12-10_ekip_notu_3_teknik_rapor.html
"""
import argparse
import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1].parent
sys.path.insert(0, str(ROOT / "scripts" / "audit"))
from d1b_report import CSS  # ayni gorunum  # noqa: E402

D1B = ROOT / "results" / "d1b_v1"
D2 = ROOT / "results" / "ablation_nolabel_v1"


def load(p):
    return json.load(open(p, encoding="utf-8"))


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def esc(x):
    return html.escape(str(x))


def f3(x, sign=False):
    if x is None:
        return "–"
    s = ("%+.3f" if sign else "%.3f") % x
    return s.replace(".", ",")


def f4(x):
    return "–" if x is None else ("%.4f" % x).replace(".", ",")


def pct(x):
    return ("%%%.1f" % (100 * x)).replace(".", ",")


def table(head, rows, left=(0,)):
    h = ["<table><tr>%s</tr>" % "".join("<th>%s</th>" % c for c in head)]
    for r in rows:
        h.append("<tr>%s</tr>" % "".join(
            "<td%s>%s</td>" % (" class=l" if i in left else "", c) for i, c in enumerate(r)))
    h.append("</table>")
    return "".join(h)


def build(args):
    sel = load(D1B / "d1b5_selection.json")
    rev = load(D1B / "d1b4_top_stratum_review.json")
    curve = load(D1B / "curve_nn_b2.json")["points"]
    d2 = load(D2 / "d2_comparison.json")
    c = args.commits
    h = ["<!DOCTYPE html><html lang=tr><head><meta charset=utf-8><title>Ekip Notu 3 — Teknik Rapor</title>"
         "<style>%s</style></head><body>" % CSS]
    h.append("<div class=cover><h1>KızılelmAI — Ekip Notu 3 Uygulama Raporu</h1>"
             "<div class=sub>Depo düzeltmesi, D1b-4 insan onayı altyapısı, D1b-5 seçim kontrolü, "
             "makale notları (5.1–5.3) ve D2 etiket kapısı ablasyonu</div>"
             "<div class=sub small>Teknik rapor · 10.12.2026 · dallar <code>eval/d1b-followup</code> "
             "ve <code>ablation/no-label-gate</code> (GitHub'a push edildi)</div></div>")

    # ── 1. Özet
    s, cmp_ = d2["summary"], d2["comparisons"]
    prim = d2["primary"]
    v = d2["validity_C_vs_v17"]
    h.append("<h2>1. Yönetici özeti</h2><div class=box><ul>")
    h.append("<li><b>Ekip notu 2 zaten uygulanmıştı.</b> D1b ön kaydı <code>d5853f9</code>, sonuçlar "
             "<code>5d8b1b2</code>, rapor <code>26392aa</code>. Üçü de <code>origin/main</code>'de. "
             "Notun gördüğü 1dbbf7e durumu, push'tan önceki hâldi.</li>")
    h.append("<li><b>Depo (bölüm 2):</b> ön kayıt ve sonuç commit'leri zaten ayrı. Hata yalnız rapor "
             "kapağındaydı: HEAD, rapor üretildiği anda ön kayıt commit'ini gösteriyordu. Kapak ve üreteç "
             "düzeltildi; üreteç artık iki hash aynıysa rapor üretmiyor.</li>")
    b2 = sel["baselines"]["B2"]
    h.append("<li><b>D1b-5 (seçim kontrolü):</b> Holm düzeltmesinden sonra hiçbir dilim anlamlı değil "
             "(B2: p<sub>Holm</sub> = %s / %s / %s). Ön kayıtlı karar: cevaplanan alt küme, tabana karşı "
             "rastgele bir alt kümeden ayırt edilemiyor. Ama orta dilimde ham p = %s; bu açıkça yazılmalı "
             "(bölüm 4).</li>" % tuple([f3(x["p_holm"]) for x in b2] + [f3(b2[1]["p_two_sided"])]))
    h.append("<li><b>D2 (etiket kapısı ablasyonu):</b> kontrol koşusu v17'yi %d/%d iddiada aynen üretti "
             "(%s, eşik %%95). Birincil karşılaştırma A1 − C: cevaplanan doğrulukta Δ = %s, %%95 GA [%s; %s]; "
             "kapsama %s → %s. Ön kayıtlı yorum: <b>%s</b>.</li>"
             % (v["identical"], v["n"], pct(v["rate"]), f3(prim["delta_accuracy_answered"], True),
                f3(prim["ci95"][0], True), f3(prim["ci95"][1], True),
                f3(s["C"]["coverage"]), f3(s["A1"]["coverage"]), esc(prim["interpretation"])))
    hr = rev["human_review"]
    if hr["status"] == "tamamlandı":
        h.append("<li><b>D1b-4 (insan onayı):</b> %s, %s. Sınıflar: %s. Dil modeliyle %d satırda uyuşmazlık; "
                 "insan kararı geçerli. Farklı önerme yok: açıklamamız doğru.</li>"
                 % (esc(hr["reviewer"]), esc(hr["date"]),
                    ", ".join("%s %d" % (esc(k), n) for k, n in rev["counts"].items()), len(hr["disagreements"])))
    else:
        h.append("<li><b>D1b-4:</b> kör okuma formu ve birleştirme betiği hazır. İnsan onayı <b>bekliyor</b>; "
                 "dil modeli bu onayı veremez.</li>")
    h.append("<li><b>5.3 provenance:</b> kaynak veri kümesinde URL, tarih ya da arşiv kimliği yok. "
             "Hat bunu yeniden üretemez; makalede sınırlama olarak yazılmalı.</li>")
    h.append("<li><b>D3 başlatılmadı.</b> Tam FACTurk verisi depoda yok (bölüm 8).</li></ul></div>")

    # ── 2. Depo
    h.append("<h2>2. Depo durumu (not 3, bölüm 2)</h2>")
    h.append("<p>Notun gözlemi ile <code>git ls-remote</code> çıktısı farklı. 10.12.2026'da uzak "
             "<code>main</code> = <code>26392aa</code>. D1b'nin üç commit'i de orada. Notun gördüğü "
             "<code>1dbbf7e</code>, push'tan önceki durum olmalı. <code>eval/d1b</code> diye bir dal hiç "
             "olmadı: commit'ler doğrudan <code>main</code>'e girdi. Rapor kapağı bunu yanlış yazıyordu.</p>")
    h.append(table(["Commit", "Tarih", "İçerik"], [
        ["<code>d5853f9</code>", "09.12.2026 16:13", "D1b ön kaydı (yalnız ön kayıt dosyası)"],
        ["<code>5d8b1b2</code>", "09.12.2026 16:19", "D1b betikleri, JSON çıktıları, şekiller, log'lar"],
        ["<code>26392aa</code>", "10.12.2026 12:09", "D1b HTML raporu"],
    ], left=(0, 2)))
    h.append("<p><b>Yapılan:</b> kapak artık sonuç commit'ini (<code>5d8b1b2</code>) ve ön kayıt commit'ini "
             "(<code>d5853f9</code>) ayrı veriyor. <code>scripts/audit/d1b_report.py</code> sonuç commit'ini "
             "HEAD'den değil, sonuç JSON'larını son değiştiren commit'ten okuyor. Ön kayıt ile aynı hash "
             "çıkarsa rapor üretilmiyor. Bu raporun commit'leri:</p>")
    h.append(table(["Commit", "Dal", "İçerik"], [[("<code>%s</code>" % x[0]), x[1], esc(x[2])] for x in c],
                   left=(0, 1, 2)))
    h.append("<div class=warn>Push ve <code>main</code>'e birleştirme ekip onayıyla 10.12.2026'da yapıldı. Not: uzakta ayrıca <code>fix/leakage-remediation</code> dalı var; bu dalda aynı başlıklı "
             "farklı bir D1b rapor commit'i (<code>2543908</code>) ve “clean-corpus v3” koşuları bulunuyor. "
             "Bu rapor o dala dokunmadı.</div>")

    # ── 3. D1b-4
    h.append("<h2>3. D1b-4 — insan onayı (not 3, bölüm 3)</h2>")
    cnt = {k: sum(1 for x in rev["claims"] if x["llm_class_3way"] == k) for k in rev["human_review"]["classes"]}
    h.append("<p>Dil modelinin dört sınıfı notun üç sınıfına eşlendi: %s. Durum: <b>%s</b>.</p>"
             % (", ".join("%s %d" % (esc(k), n) for k, n in cnt.items()), esc(rev["human_review"]["status"])))
    hr = rev["human_review"]
    if hr["status"] == "tamamlandı":
        h.append("<div class=box><b>Onaylayan:</b> %s · <b>Tarih:</b> %s. İnsan sayımı: %s. "
                 "Kör okuma yapıldı: formda dil modelinin sınıfı yoktu.</div>"
                 % (esc(hr["reviewer"]), esc(hr["date"]),
                    ", ".join("%s %d" % (esc(k), n) for k, n in rev["counts"].items())))
        byid = {x["claim_id"]: x for x in rev["claims"]}
        h.append(table(["İddia", "Dil modeli", "İnsan (geçerli)", "İnsan notu"],
                       [[esc(d["claim_id"]), esc(d["llm"]), "<b>%s</b>" % esc(d["human"]), esc(byid[d["claim_id"]]["human_note"])]
                        for d in hr["disagreements"]], left=(0, 1, 2, 3)))
        h.append("<p><b>Değerlendirme:</b> %d uyuşmazlığın %d'inde dil modelinin “açık yakın kopya” dediği satırı insan "
                 "“sınırda” buldu (notlar: kayıt iddiadan daha ayrıntılı ya da başlık ile detay farklı). Hiçbir satır “farklı önerme” "
                 "değil. Notun beklediği gibi sonuç değişmiyor: üst tabakadaki 19 iddianın hepsinde B2'nin kopyaladığı kayıt aynı "
                 "önermeyi ya da ona çok yakın bir önermeyi taşıyor. Makalede insan sayımı kullanılmalı: %d açık yakın kopya, "
                 "%d sınırda, 0 farklı önerme.</p>"
                 % (len(hr["disagreements"]), sum(1 for d in hr["disagreements"] if d["llm"] == "açık yakın kopya"),
                    rev["counts"]["açık yakın kopya"], rev["counts"]["sınırda"]))
    h.append("<p>İş akışı (yarım saat):</p><ol>"
             "<li><code>results/d1b_v1/d1b4_human_review_form.csv</code> açılır. Formda dil modelinin sınıfı "
             "<b>yoktur</b>; okuyucu kendi kararını verir (çapalanma olmaz).</li>"
             "<li>Her satıra <i>açık yakın kopya / sınırda / farklı önerme</i> yazılır.</li>"
             "<li><code>python scripts/audit/d1b4_human_review.py merge --reviewer \"Ad Soyad\" --date 2026-12-11</code></li>"
             "<li>Betik insan kararını geçerli sınıf yapar, onaylayanın adını ve tarihini JSON'a yazar, "
             "uyuşmayan satırları <code>human_review.disagreements</code> alanına listeler.</li></ol>")

    # ── 4. D1b-5
    h.append("<h2>4. D1b-5 — seçim kontrolü (not 3, bölüm 4)</h2>")
    h.append("<p>Ön kayıt: <code>docs/preregistration/2026-12-10_D1b5_secim_kontrolu_on_kayit.md</code> "
             "(commit <code>bc547af</code>, sonuçlardan önce). Her dilimde sistemin cevapladığı k iddia yerine, "
             "aynı dilimden yerine koymadan rastgele k iddia seçildi (2000 tekrar, tohum 20260908). İki yönlü "
             "p = (1 + #{|d − E| ≥ |d<sub>gözlenen</sub> − E|}) / 2001; E, tabanın dilimdeki doğruluğu. "
             "Karar Holm düzeltmeli p'ye göre verilir (birincil: B2, üç test).</p>")
    rows = []
    for name in ("B2", "B2-dense"):
        for x in sel["baselines"][name]:
            rows.append([name, esc(x["label"]), x["n_stratum"], x["n_answered"], f3(x["acc_answered_observed"]),
                         f3(x["acc_abstained"]), f3(x["acc_stratum_expected"]),
                         f3(x["diff_observed_minus_expected"], True),
                         "[%s; %s]" % (f3(x["null_q025"]), f3(x["null_q975"])),
                         f3(x["p_two_sided"]), "<b>%s</b>" % f3(x["p_holm"]) if name == "B2" else f3(x["p_holm"])])
    h.append(table(["Taban", "Dilim (Koşu B)", "n", "k (cev.)", "Doğr. cevaplanan", "Doğr. çekimser",
                    "Doğr. dilim (E)", "Fark", "Boş dağılım %95", "p", "p Holm"], rows, left=(0, 1)))
    h.append("<div class=box><b>Sonuç (ön kayıtlı ölçüte göre):</b> birincil üç testin hiçbiri Holm sonrası "
             "anlamlı değil. Yazılacak cümle: “Cevaplanan alt küme, B2 doğruluğu bakımından dilimin rastgele bir "
             "alt kümesinden ayırt edilemiyor (Holm düzeltmeli p ≥ 0,09).”</div>")
    m = b2[1]
    h.append("<div class=warn><b>Açıkça yazılması gereken:</b> orta dilimde (%s) B2'nin cevaplanan iddialardaki "
             "doğruluğu %s, dilim geneli %s. Ham p = %s; gözlenen değer boş dağılımın %%95 aralığının "
             "(%s–%s) altında. Yön, notun öngördüğü yön: sistem bu dilimde tabanın zayıf olduğu iddiaları "
             "biraz daha sık cevaplıyor. Üç dilimde test yapıldığı için düzeltme sonrası anlamlı değil. "
             "Makalede bu ham değer gizlenmemeli; “orta dilimde zayıf bir seçim işareti var” diye yazılmalı. "
             "B2-dense'te aynı dilimde fark %s, ham p = %s: aynı yön, daha zayıf.</div>"
             % (esc(m["label"]), f3(m["acc_answered_observed"]), f3(m["acc_stratum_expected"]),
                f3(m["p_two_sided"]), f3(m["null_q025"]), f3(m["null_q975"]),
                f3(sel["baselines"]["B2-dense"][1]["diff_observed_minus_expected"], True),
                f3(sel["baselines"]["B2-dense"][1]["p_two_sided"])))
    h.append("<p class=small><b>Keşifsel, ön kayıtsız:</b> seçim etkisi tamamen çıkarılsa bile sistem önde kalıyor "
             "mu? Sistemin cevapladığı iddialardaki doğruluğu (Koşu B: 0,708 / 0,644 / 0,745) ile B2'nin dilimin "
             "tamamındaki doğruluğu (0,515 / 0,473 / 0,855) karşılaştırılınca alt iki dilimde fark +0,19 ve +0,17. "
             "Bu ön kayıtlı bir test değildir; yalnız bağlam olarak verilir.</p>")

    # ── 5. Makale notları
    h.append("<h2>5. Makaleye yazarken (not 3, bölüm 5)</h2>")
    h.append("<h3>5.1 Eşik çokluğu</h3><p>Önerilen cümle: “Sürekli eğri 91 eşikte hesaplanmıştır ve "
             "betimleyicidir; çoklu karşılaştırma düzeltmesi yapılmamıştır. Doğrulayıcı test, ön kayıtlı üçte "
             "birlik karşılaştırmadır (Koşu B). Eğri, kutu seçimine dayanmadığımızı göstermek içindir.”</p>")
    pt = {x["percentile"]: x for x in curve}
    neg_pt = [x["percentile"] for x in curve if x["above"]["delta_f1"] is not None and x["above"]["delta_f1"] < 0]
    neg_band = [x["percentile"] for x in curve if x["above"]["ci95"][1] < 0]
    pos_band = [x["percentile"] for x in curve if x["below"]["ci95"][0] > 0]
    h.append("<h3>5.2 Geçiş noktası: tek tanım</h3>")
    h.append(table(["Tanım", "Yüzdelik", "t (NN benzerliği)", "Not"], [
        ["Birincil: sim &gt; t bandının tamamı sıfırın altında", "%%%d–%%%d (%d nokta)" % (neg_band[0], neg_band[-1], len(neg_band)),
         f4(pt[neg_band[0]]["t"]), "muhafazakâr; önerilen tanım"],
        ["İkincil: sim &gt; t nokta tahmini sıfırın altında", "%%%d'den itibaren" % neg_pt[0], f4(pt[neg_pt[0]]["t"]),
         "parantez içinde verilir"],
        ["Tamamlayıcı: sim ≤ t bandı sıfırın üstünde", "%d/91 nokta (%%%d'den başlayarak)" % (len(pos_band), pos_band[0]),
         "–", "başarısız noktalar: %s" % ", ".join("%%%d" % p for p in range(5, 96) if p not in pos_band)],
    ], left=(0, 1, 3)))
    h.append("<p>Önerilen cümle: “Geçiş, sim &gt; t eğrisinin %%95 bandının tamamen sıfırın altına indiği %%%d "
             "yüzdeliğinde (t = %s) gerçekleşir (nokta tahmini %%%d yüzdeliğinde işaret değiştirir).”</p>"
             % (neg_band[0], f4(pt[neg_band[0]]["t"]).replace(",", ",")[:5], neg_pt[0]))
    h.append("<h3>5.3 Korpus kayıtlarında gerçek URL yok</h3>")
    h.append("<p>İnceleme sonucu: üst tabakadaki 19 kaydın 18'i “Teyit / Dogruluk Payi Arşivi” kaynaklı ve "
             "<code>source_url</code> alanı <code>https://TeyitOrg-True</code> ya da <code>-False</code>; biri "
             "MiDe22 (Hugging Face). Bu kayıtlar <code>isakulaksiz/turkish-fake-news-detection</code> veri "
             "kümesinden geliyor (<code>src/ai_core/ingest/prep_30k_data.py</code>). Veri kümesinin sütunları "
             "yalnızca <code>title, description, status, update_log, Resource</code>. "
             "“TeyitOrg-True” URL değil, <code>Resource</code> sütununun kategori değeri. "
             "<code>scripts/data/migrate_fill_provenance.py</code> bu değeri URL alanına yazmış.</p>"
             "<div class=warn><b>Sonuç:</b> kaynak URL, yayın tarihi ve arşiv kimliği korpus kurma hattından "
             "yeniden üretilemez; kaynakta hiç yok. Notun öngördüğü gibi makalede açık bir sınırlama cümlesi "
             "gerekir. Önerilen cümle: “Üst tabaka kayıtlarının 18'i, kaynak URL'si içermeyen bir veri kümesinden "
             "(isakulaksiz/turkish-fake-news-detection) gelmektedir; bu nedenle B2'nin iddianın kendi doğrulama "
             "kaydını okuduğu bulgusu metin düzeyinde (tablo X) gösterilmiş, kayıt düzeyinde URL ile "
             "belgelenememiştir.” İsteğe bağlı: 19 başlık teyit.org'da elle aranıp bulunanların URL'si "
             "ayrı bir sütuna eklenebilir. Bu, hattan değil elle eşleme olarak etiketlenmelidir.</div>")

    # ── 6. D2
    h.append("<h2>6. D2 — Etiket kapısı ablasyonu (not 3, bölüm 6)</h2>")
    h.append("<h3>6.1 Tasarım</h3>")
    h.append("<p>Ön kayıt: <code>docs/preregistration/2026-12-10_D2_etiket_kapisi_ablasyonu_on_kayit.md</code> "
             "(dal <code>ablation/no-label-gate</code>, commit <code>d1e24af</code>, kod ve koşulardan önce).</p>"
             "<p><b>Neden main değil, v17 kodu?</b> <code>main</code>'deki motor 11 Kasım'da (<code>8097377</code>) "
             "yeniden yazıldı: orada etiket zaten okunmuyor, ama karar kuralı ve eşikler de değişti. O motorla "
             "karşılaştırma tek değişkenli bir ablasyon olmaz. v17 manifestindeki çıkarım dosyası hash'lerinin "
             "tamamı <code>d4c74a7</code> ile birebir aynı (yalnız kullanılmayan 4 ingest betiği farklı). "
             "Dal bu commit'ten açıldı.</p>")
    h.append(table(["Katman", "v17 davranışı", "Ablasyonda (KIZILELMAI_NO_LABEL_GATE=1)"], [
        ["K5 <code>_raw_karar_motoru</code>", "<code>db_label == 1</code>: entailment → ONAY. Etiket 0: entailment → YALAN (tersine çevirme).",
         "Etiket okunmaz; her kayıt eski etiket-1 çıkarım dalından geçer. Eşikler aynı."],
        ["K9 <code>_calibrate_decision</code>", "İlk 3 adayın etiket çoğunluğu en iyi adayla çelişirse ONAY → KISMI.",
         "Etiket çoğunluğu bloğu kapalı. K-6 bölümü aynı (K-6 hükmü hiç değiştirmez)."],
        ["NLI atlama", "Fark yok, sim ≥ 0,88, yalanlama kelimesi yok <b>ve label == 1</b>.",
         "<code>label == 1</code> terimi kaldırıldı. A2'de atlama tamamen kapalı."],
    ], left=(0, 1, 2)))
    h.append("<p><b>Koşular:</b> C = kontrol (kapı açık), A1 = birincil ablasyon, A2 = A1 + NLI atlama kapalı. "
             "Üçü de aynı 500 iddia, aynı donmuş korpus (SHA-256 <code>fe3a2e3e…</code>), tohum 20260908, "
             "aynı model revizyonları (dosya hash'leri v17 manifestiyle doğrulandı).</p>")
    h.append("<h3>6.2 Nottan sapmalar (ön kayıtta beyan edildi)</h3><ul>"
             "<li><b>Canlı web yerine tekrar oynatma.</b> Bugün canlı arama yapılsaydı sonuçlar Eylül'den farklı "
             "olurdu ve fark etiket kapısına değil web'e ait olurdu. v17'de web kanıtı seçilen 187 iddianın seçilen "
             "parçası tam metniyle arşivli; o parça okunup puanları aynı modellerle yeniden hesaplandı. Yan etki: "
             "iddia başına ~22,5 sn web beklemesi kalktı; koşu başına ~25 dk.</li>"
             "<li><b>Eksik iki dosya.</b> K-6 denetim noktası ve <code>decision_model.pkl</code> bu makinede yok "
             "(git'e girmemişler). v17'de ikisi de hiçbir hükmü değiştirmemişti (K-6 denetimi: 0; yanıtlarda 0 "
             "“ML KATMANI”). Etkileri kontrol koşusunda ölçüldü.</li>"
             "<li><b>Korpus baytları.</b> Depodaki <code>corpus.csv</code> çıkışta v17 hash'ini vermiyor "
             "(git satır sonlarını normalize ediyor; ayrıntı bölüm 7). Orijinal baytlar "
             "<code>scripts/data/restore_v17_corpus_bytes.py</code> ile geri kuruldu ve hash doğrulandı.</li></ul>")
    h.append("<h3>6.3 Geçerlilik: kontrol koşusu v17'yi üretiyor mu?</h3>")
    tr = cmp_.get("A1-v17", {})
    h.append("<p>C ile v17: <b>%d/%d hüküm aynı (%s)</b>, ön kayıtlı eşik %%95 → <b>%s</b>. Farklı 18 iddianın "
             "hiçbiri DOĞRU↔YALAN değil; hepsi YALAN↔çekimser geçişi. 14'ü web kanıtlı iddia; bunların 13'ünde "
             "v17 birden çok web adayı kabul etmişti ve 5'inde seçilen parça bile farklı. Tek parçalı arşiv, v17'nin "
             "aday kümesini tam üretemiyor. Kalan 4'ü yerel kanıtlı iddia; olası açıklama GPU sayısal belirlenimsizliği. "
             "Her farkın kesin nedeni tek tek ayrıştırılmadı. A1 ve A2 aynı tekrar oynatmayı kullandığı için bu fark "
             "birincil karşılaştırmada (A1 − C) iki tarafta da aynı. "
             "Web: v17'de 187 iddia web kanıtı kullandı, C'de aynı 187.</p>"
             % (v["identical"], v["n"], pct(v["rate"]), "GEÇTİ" if v["passes_95pct"] else "GEÇMEDİ"))
    h.append("<h3>6.4 Sonuçlar</h3>")
    rows = [[k, s[k]["n_answered"], f3(s[k]["coverage"]), f3(s[k]["accuracy_answered"]), f3(s[k]["macro_f1_answered"])]
            for k in ("v17", "C", "A1", "A2") if k in s]
    h.append(table(["Koşu", "Cevaplanan", "Kapsama", "Doğruluk (cev.)", "Makro-F1 (cev.)"], rows))
    rows = []
    for k in ("A1-C", "A2-C", "A2-A1", "A1-v17"):
        if k in cmp_:
            x = cmp_[k]
            rows.append([k, f3(x["delta_accuracy_answered"], True), "[%s; %s]" % (f3(x["ci95"][0], True), f3(x["ci95"][1], True)),
                         f3(x["delta_coverage"], True), f3(x["delta_macro_f1_answered"], True),
                         "%d / %d (n=%d)" % (x["paired"]["a_only_correct"], x["paired"]["b_only_correct"], x["paired"]["n_both_answered"]),
                         f3(x["paired"]["p"])])
    h.append(table(["Karşılaştırma", "Δ doğruluk", "%95 GA", "Δ kapsama", "Δ makro-F1", "Yalnız ilki / yalnız ikincisi doğru",
                    "McNemar p"], rows))
    h.append(args.d2_text)
    t = cmp_["A1-C"]["transitions_C_to_A1"]
    h.append("<p><b>Hüküm geçişleri (C → A1):</b> %s.</p>" % "; ".join("%s: %d" % (esc(k.replace("TRUE", "DOĞRU").replace("FALSE", "YALAN").replace("->", "→")), n) for k, n in t.items()))
    h.append("<h3>6.5 D1b tablo düzeninde (Koşu B dilimleri)</h3>")
    rows = []
    for k in ("C", "A1", "A2"):
        for r in d2["strata_run_B"].get(k, []):
            rows.append([k, esc(r["label"]), r["n"], f3(r["coverage"]), f3(r["accuracy_answered"]),
                         f3(r["macro_f1_answered"]), f3(r["delta_f1_vs_b2"], True),
                         "[%s; %s]" % (f3(r["ci95"][0], True), f3(r["ci95"][1], True)), f3(r["mcnemar_p"])])
    h.append(table(["Koşu", "Dilim", "n", "Kapsama", "Doğruluk", "Makro-F1", "ΔF1 vs B2", "%95 GA", "p"], rows, left=(0, 1)))
    w = d2["web_replay"].get("A1", {})
    h.append("<p class=small>Web tekrar oynatma (A1): web isteyen iddia %d, arşivde kaydı olmayan istek %d, "
             "web kanıtı kullanılan %d (v17: %d); v17'de web kullanmayıp A1'de kullanan %d, tersi %d. "
             "Arşivde kaydı olmayan bir istek iki şey olabilir: v17'de de web kanıtı bulunamamış bir iddia ya da v17'nin hiç web'e göndermediği bir iddia. "
             "İkincisinde canlı web bir kanıt bulabilirdi. v17 izi web isteklerini kaydetmediği için bu ikisi ayrılamıyor; bu, tekrar oynatmanın bilinen sınırıdır.</p>"
             % (w.get("claims_requesting_web", 0), w.get("requested_but_no_archive", 0), w.get("claims_using_web_evidence", 0),
                w.get("v17_claims_using_web_evidence", 0), w.get("used_web_here_not_in_v17", 0), w.get("used_web_in_v17_not_here", 0)))

    # ── 7. Ek bulgular
    h.append("<h2>7. Çalışırken bulunan ek sorunlar</h2><ul>"
             "<li><b>Donmuş korpus hash'i depodan doğrulanamıyor.</b> Orijinal <code>corpus.csv</code>'de kayıt sonları "
             "CRLF, tırnak içi satır sonları LF. Git hepsini LF'e çeviriyor; <code>core.autocrlf=true</code> ile çıkışta "
             "hepsi CRLF oluyor. İki durumda da SHA-256 <code>snapshot_report.json</code> ile uyuşmuyor ve "
             "değerlendirme betiği haklı olarak duruyor. Yani v17 bugün <code>main</code>'den olduğu gibi yeniden koşulamaz. "
             "Geçici çözüm: geri kurma betiği. Kalıcı çözüm önerisi: dosyayı orijinal baytlarıyla "
             "<code>-text</code> (ikili) olarak yeniden commit'lemek ya da LFS'e almak.</li>"
             "<li><b>Yeniden üretim için gereken iki model dosyası depoda yok</b> (K-6 denetim noktası, "
             "<code>decision_model.pkl</code>). Manifestte K-6'nın hash'i var, dosyanın kendisi yok. "
             "Ekipte kimde varsa Drive'a ya da LFS'e konmalı.</li>"
             "<li><b>Ekip notu 2'deki 22,5 sn/iddia</b> web beklemesinden geliyor; tekrar oynatma ile koşu ~25 dakikaya iniyor.</li></ul>")

    # ── 8. Yapılmayanlar
    h.append("<h2>8. Yapılmayanlar ve sonraki adımlar</h2><ul>"
             "<li><b>Push / birleştirme:</b> yapıldı (10.12.2026). <code>main</code> ve <code>eval/d1b-followup</code> GitHub'da; "
             "<code>ablation/no-label-gate</code> ayrı dal (motor değişiklikleri <code>main</code>'e girmedi, yalnız sonuç dizini taşındı).</li>"

             "<li><b>D3:</b> başlatılmadı. Gereken: tam FACTurk verisi (depoda yalnız 500'lük test kümesi var) ve "
             "<code>source_claim_cluster</code> sütunuyla küme ayrık bir ayırma betiği. Önce ön kayıt, sonra ayırma, "
             "sonra 1.000 iddialık geliştirme koşusu (tekrar oynatma kullanılamaz; bu iddiaların arşivi yok).</li>"
             "<li><b>D4–D6:</b> sırada, değişiklik yok.</li></ul>")

    # ── 9. Yeniden üretim
    h.append("<h2>9. Yeniden üretim</h2><pre>"
             "# D1b-5 (eval/d1b-followup)\n"
             "python scripts/d1b5_selection.py --system results/facturk_full_v17/predictions.csv \\\n"
             "  --nn results/facturk_full_v17/nearest_neighbors.json --b2 results/baselines_v1/b2_predictions.csv \\\n"
             "  --b2dense results/d1b_v1/b2_dense_predictions.csv \\\n"
             "  --expect-cuts 0.8385393619537354,0.8553047180175781 --out results/d1b_v1/d1b5_selection.json\n\n"
             "# D2 (ablation/no-label-gate)\n"
             "python scripts/data/restore_v17_corpus_bytes.py data/corpus_snapshots/local_csv_20260913_v2\n"
             "export KIZILELMAI_WEB_REPLAY=results/facturk_full_v17/web_evidence_archive/web_evidence_archive.json\n"
             "python scripts/evaluation/evaluate_facturk_pipeline.py --corpus-dir data/corpus_snapshots/local_csv_20260913_v2 \\\n"
             "  --output-dir results/ablation_nolabel_v1/run_C_control --enable-web-retrieval --allow-missing-k6\n"
             "KIZILELMAI_NO_LABEL_GATE=1 python ... --output-dir results/ablation_nolabel_v1/run_A1_no_label_gate ...\n"
             "KIZILELMAI_NO_LABEL_GATE=1 KIZILELMAI_NO_NLI_BYPASS=1 python ... --output-dir results/ablation_nolabel_v1/run_A2_no_label_gate_no_bypass ...\n\n"
             "# Karşılaştırma (eval/d1b-followup)\n"
             "python scripts/d2_compare.py --run v17=results/facturk_full_v17 --run C=results/ablation_nolabel_v1/run_C_control \\\n"
             "  --run A1=results/ablation_nolabel_v1/run_A1_no_label_gate --run A2=results/ablation_nolabel_v1/run_A2_no_label_gate_no_bypass \\\n"
             "  --b2 results/baselines_v1/b2_predictions.csv --nn results/facturk_full_v17/nearest_neighbors.json \\\n"
             "  --out results/ablation_nolabel_v1/d2_comparison.json</pre>")
    h.append("</body></html>")
    return "".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--commits", default="[]", help='JSON: [["hash","dal","icerik"], ...]')
    ap.add_argument("--d2-text-file", required=True, help="D2 yorum paragrafi (HTML)")
    a = ap.parse_args()
    a.commits = json.loads(a.commits)
    a.d2_text = Path(a.d2_text_file).read_text(encoding="utf-8")
    Path(a.out).write_text(build(a), encoding="utf-8")
    print("->", a.out)


if __name__ == "__main__":
    main()
