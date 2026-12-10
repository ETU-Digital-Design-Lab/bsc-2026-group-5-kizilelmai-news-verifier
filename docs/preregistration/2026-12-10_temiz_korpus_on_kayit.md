# Temiz korpus değerlendirmesi: ön kayıt (koşmadan önce yazıldı)

Tarih: 10 Aralık 2026. Dal: `fix/leakage-remediation`.
Bu dosya, aşağıdaki koşuların hiçbiri yapılmadan commit'lenir.
Koşudan sonra bu dosya değişmez. Bir sapma olursa rapor onu ayrıca yazar.

## Neden

D1b ve `results/leakage_audit_v2/` şunu gösterdi: v2 korpusundaki 3.399
"Teyit / Doğruluk Payı Arşivi" kaydı, FACTurk iddialarının etiketli yakın
kopyalarıdır. e5 kosinüs benzerliği ≥ 0,90 olan 42 iddianın hepsinde, en yakın
kaydın etiketi altın etiketle aynıdır. Bu nedenle v17 sonucu sızıntılıdır.

## Sabit girdiler

- Korpus: `data/corpus_snapshots/news_only_20261210_v3/` (13.048 kayıt; yalnız
  Diken, Evrensel, AA ve TRT Haber). Filtre: `src/shared/evidence_filter.py`.
  Filtre yalnız kaynak meta verisine bakar. Benchmark iddiaları ve altın
  etiketler filtreyi seçerken okunmadı.
- Bölmeler: `data/evaluation_splits/facturk_binary_500_v1/` (100 geliştirme,
  400 test; iddia kümesi örtüşmesi 0).
- Modeller: v17 ile aynı revizyonlar (e5-large `3d7cfbd`, bge-reranker-v2-m3
  `953dc6f`, xlm-roberta-large-xnli `b227ee8`). Dosya hash'leri doğrulanır.
- K-6: checkpoint diskte yok. K-6 yalnız danışman sinyalidir ve K5 kararını
  değiştirmez (`predict_classifier` docstring'i, `k6_influence_audit_v1`).
  Koşu `--allow-missing-k6` ile yapılır ve manifest bunu yazar.
- Web getirimi: birincil koşuda kapalı. Kapalı korpus tekrarlanabilir. Web
  koşusu ikincildir (aşağıda).
- Tohum 20260908, bootstrap 2000.

## Prosedür

1. Geliştirme kümesinde (100 iddia) kanıt özniteliği dışa aktarımı.
2. `fit_selective_policy.py --min-coverage 0.10` ile K5 eşiklerinin seçimi.
   Seçim yalnız geliştirme kümesini okur. 0,10 değeri, 2026-11-11
   politikasıyla aynıdır; temiz korpusta kapsamanın düşük olacağı beklenir.
   Hiçbir aday 0,10'u sağlamazsa 0,05 denenir ve rapor bunu yazar.
3. Bu politikayla test kümesinde (400 iddia) tek koşu. Test sonucu
   görüldükten sonra eşik, korpus veya kod değiştirilmez.

## Birincil ölçüt ve karşılaştırmalar

- Birincil: test kümesinde, sistemin cevapladığı iddialarda makro-F1 ve
  kapsama. İkisi birlikte raporlanır.
- İkincil: sınıf bazında recall, sınıf bazında çekimserlik (RET) oranı,
  doğruluk.
- Taban çizgileri (aynı 400 iddia):
  - B0: çoğunluk sınıfı.
  - B1: yalnız iddia metni (mevcut `results/facturk_baseline_k6/k6_predictions.csv`),
    sistemin kapsamasında kendi en güvenli iddialarıyla.
  - B2-dense-v3: temiz korpusta e5 en yakın kaydın etiketi. v3'te etiket
    yayıncıyı kodlar (neredeyse hepsi 1), bu yüzden B2 sızıntısının
    kapandığını gösteren bir kontroldür.
- Eşleştirilmiş testler: sistemin cevapladığı iddialarda sistem − B1 ve
  sistem − B2-dense-v3 için McNemar ve eşleştirilmiş bootstrap ΔF1 (%95 bandı).
  Üstünlük ancak p < 0,05 ve bant sıfırı dışlarsa iddia edilir.

## Ön kayıtlı yorum

- Kapsama v17'nin %46'sının çok altında kalırsa, bu sızıntının kapsamayı
  şişirdiğinin kanıtı olarak raporlanır, başarısızlık olarak gizlenmez.
- YALAN recall'u 0,5'in altında kalırsa, haber korpusunun çürütücü kanıt
  içermediği sonucu yazılır.
- Cevaplanan iddia sayısı 30'un altındaysa, makro-F1 bandı geniş olacağı için
  sonuç "belirsiz" olarak raporlanır; üstünlük iddia edilmez.

## İkincil: web koşusu

- `--enable-web-retrieval --web-cache results/clean_v3_web/web_cache.jsonl
  --web-max-days-after 0`. Kanıt yalnız FACTurk tarihine (teyit raporunun
  yayın tarihi) kadar yayınlanmış, tarihi okunabilen haberlerden gelir. Teyit
  kuruluşlarını alıntılayan pasajlar atılır.
- Aynı politika kullanılır. Önbellek commit'lenir ve koşu `replay` kipinde
  ağ olmadan yeniden üretilebilir.
- Bu koşu birincil sonucun yerine geçmez.
