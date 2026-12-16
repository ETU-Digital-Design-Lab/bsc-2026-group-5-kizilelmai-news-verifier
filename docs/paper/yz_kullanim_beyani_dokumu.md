# Yapay zekâ kullanımı: yazılı döküm (ekip notu 5 §5.3)

Durum: **TASLAK.** Depodaki kayıtlardan çıkarılabilen kısım dolduruldu. `[EKİP]` ile işaretli
yerleri ekip doldurmalı; o yerler depodan bilinemiyor. Tamamlanınca Latif Akçay'a gönderilecek.

## 1. Hangi araç

* **Claude Code** (Anthropic; model Claude Opus 5.5). Ekip üyesinin bilgisayarında, depoda
  çalışan bir kodlama aracı olarak kullanıldı.
* Analiz içinde dil modeli **kullanılmadı.** Sistemin bütün katmanları (e5 gömme, yeniden
  sıralayıcı, XLM-R NLI, K-6 sınıflandırıcı) sabit revizyonlu açık modellerdir. Dil modeli tabanı
  (`results/llm_baseline_v1/`) yalnız taklit (MOCK) çıktıyla duruyor; hiç koşulmadı ve makaleye
  girmeyecek.
* Kavram önerisi (olay eşleştirme, E5 adım 3) dil modeli gerektirdiği için ölçülmedi.
* `[EKİP]` Başka bir araç kullanıldı mı (ChatGPT, Gemini, Copilot, çeviri aracı vb.)? Hangi
  aşamada?

## 2. Hangi aşamalarda kullanıldı

Depodaki iz: 9–13 Aralık 2026 arasındaki 52 commit'in 49'unda `Co-Authored-By: Claude`
satırı var. Satır taşımayan 3 commit: iki D1b HTML raporu ve bir birleştirme (merge) commit'i.
9 Aralık'tan önceki 90 commit'te YZ izi yok. Ancak bu, o dönemde YZ kullanılmadığını göstermez;
yalnızca commit mesajlarında iz olmadığını gösterir.

| Aşama | Claude Code ne yaptı | Kayıt |
|---|---|---|
| Kod yazımı | Sızıntı giderme kodu, kanıt filtreleri, tarih sınırı düzeltmeleri, E2 denetim betiği, E3/E4/E5 kodu, birim testleri | 9–16 Aralık commit'leri |
| Analiz betikleri ve koşular | Değerlendirme, seçim ve karşılaştırma betiklerini yazdı; koşuları başlattı; bootstrap ve McNemar hesaplarını yaptı | `scripts/evaluation/`, `results/` |
| Ön kayıt metinleri | Ekip notlarındaki tasarımdan ön kayıt metinlerini yazdı; ölçümden önce commit'ledi | `docs/preregistration/` (9 dosya) |
| Rapor üretimi | Ekip notu raporlarını, E1/E5 raporlarını ve bu raporların PDF'lerini yazdı | `docs/reports/`; raporların kapağında "Hazırlayan: Claude (Claude Code)" |
| Nitel sınıflandırma | 14 hatalı iddiayı sınıfladı. Bu sınıflandırma insan onayından geçmedi; insanla uyum kappa 0,20 çıktı. | `docs/annotation/2026-12-12_e4_14_hata_*` |
| Literatür | Semantic Scholar ve Hugging Face'te veri kümesine atıfları taradı | E1 raporu. Google Scholar taramasını ekip üyesi tarayıcıdan yaptı. |
| Metin düzenleme (makale) | `[EKİP]` Makale metninde kullanıldı mı? Hangi bölümlerde? | |
| 9 Aralık öncesi (v5–v17, Eylül raporları) | `[EKİP]` | Depoda iz yok |

## 3. İnsan tarafından verilen kararlar

| Karar | Kim | Kayıt |
|---|---|---|
| Deney tasarımı (D1–D3, E1–E6, iddia türü): hipotez, kollar, birincil ölçüt, eşikler | Ekip notları 2–5, Latif Akçay | Ekip notu PDF'leri |
| Ön kayıtların onayı | `[EKİP]` Kim okudu ve onayladı? | |
| Bir deneyi durdurma ya da kapsam dışı bırakma (ör. Vikipedi kaynağının çıkarılması, model dosyalarının depoya konmaması) | "Ekip kararı" olarak geçiyor; `[EKİP]` kim? | E3 raporu, `MISSING_ARTIFACTS.md` |
| Sonuçların yorumu ve makalenin çerçevesi ("ölçümün güvenilirliği") | Latif Akçay (ekip notu 5 §8), `[EKİP]` | |
| D1b-4 en üst dilim incelemesi | İbrahim Sinan Akbulut, 10 Aralık 2026 | `results/d1b_v1/d1b4_top_stratum_review.json` |
| 14 hata etiketlemesi (Claude'un etiketlerine kör) | `[EKİP]` (dosyada "insan1") | `docs/annotation/2026-12-12_e4_14_hata_etiketleme_insan1_ham.xlsx` |
| İddia türü etiketlemesi | `[EKİP]` iki etiketleyici ve bir hakem | `docs/annotation/iddia_turu/` |

## 4. Hangi çıktılar insan onayından geçti

* **Geçti:** D1b-4 incelemesi (İbrahim Sinan Akbulut). Ekip notu raporlarının her biri ekip
  danışmanınca denetlendi; ekip notu 4 ve 5 bu denetimlerin sonucudur.
* **İnsanla karşılaştırıldı, uyum düşük:** 14 hata sınıflandırması. Makalede bulgu olarak
  kullanılmayacak.
* **Geçmedi:** Kodun ve betiklerin satır satır insan incelemesi kayıtlı değil. Güvence birim
  testlerinden geliyor; ayrıca bazı sayılar bağımsız betiklerle yeniden üretildi (E2 betiği,
  `freeze_numbers.py`). `[EKİP]` Kod incelemesi yapıldıysa kim, hangi kısımda?

## 5. Makale için önerilen beyan (İngilizce taslak)

> **Use of AI tools.** We used Claude Code (Anthropic, Claude Opus 5.5), an AI coding assistant,
> to write and test analysis code, to run the evaluation scripts, to draft pre-registration
> documents from the authors' study designs, and to draft internal reports. All study designs,
> pre-registered hypotheses and decision rules, the interpretation of results and the final text
> were decided by the authors. Pre-registrations were committed before the corresponding
> measurements. Qualitative labels produced by the AI tool were compared with blind human labels
> and, where agreement was low, were not used as findings. Every number in the paper is
> regenerated from versioned output files by a script in the public repository. No language
> model is part of the evaluated system. `[EKİP: makale metninde dil düzenlemesi için kullanıldıysa
> buraya ekleyin.]`

Neden: Şu anki beyan ("language editing, grammar and text organisation") gerçeğin yalnız küçük
bir kısmını anlatıyor. Ekip notu 5'in dediği gibi, gerçeğe uymayan beyan makaleyi geri çektirebilir.
