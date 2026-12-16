# İddia türü etiketleme (ekip notu 5, E5)

Ön kayıt: `docs/preregistration/2026-12-16_iddia_turu_on_kayit.md`.

## Sıra

1. **Pilot (yaklaşık 1 saat).** İki kişi `pilot_etiketleyici1.csv` ve `pilot_etiketleyici2.csv`
   dosyalarını birbirinden bağımsız doldurur. Dosyalarda dev kümesinden 30 iddia var. Sonra
   ikisi birlikte bakar: kategoriler yetiyor mu, bir boşluk var mı?
2. **Dondurma.** Gerekirse `categories.json` dosyasındaki liste değiştirilir. Ardından `status`
   alanı `"donmuş"` yapılır, ön kaydın §2'si doldurulur ve ikisi tek bir commit'le kaydedilir.
3. **Etiketleme (kişi başı yaklaşık 2 saat).** Herkes kendi `frozen_<ad>.csv` dosyasını
   doldurur. Kendi adınla bir kopya için:
   `python scripts/annotation/claim_type_sheets.py frozen --annotators <ad1> <ad2>`.
   Dolan dosyalar, karşılaştırma yapılmadan önce oldukları gibi commit'lenir.
4. **Hakem.** Analiz betiği uyuşmayan iddiaları `agreement.json` dosyasına yazar. Üçüncü kişi bu
   iddialar için `frozen_hakem.csv` (`id;tür`) dosyasını doldurur. Bu kişi iddia metnini ve iki
   etiketi görür. Altın etiketi ve sistemin cevabını görmez.
5. **Analiz:**
   `python -X utf8 scripts/annotation/claim_type_analysis.py --first <dosya1> --second <dosya2> --adjudicated <hakem dosyası>`

## Kurallar

* `tür` sütununa yalnız şu sözcüklerden biri yazılır: görüntü, atıf, sayı, mevzuat, olay,
  bilimsel, diğer. Büyük ya da küçük harf fark etmez.
* Sorulacak tek soru: *Bu iddianın doğru mu yanlış mı olduğunu anlamak için neye bakmam
  gerekir?* Rehber `categories.json` içinde.
* Etiketleme bitene kadar `results/` klasörüne, altın etikete ya da sistemin cevaplarına
  bakılmaz. İddianın doğru mu yanlış mı olduğuna karar vermek gerekmez.
* İddia başına 10–15 saniye yeterli. Emin değilsen ilk aklına geleni yaz.
* Etiketleyenlerin adları ve tarihler `frozen_annotation_record.json` dosyasına yazılır.

Dosyalar `;` ile ayrılmış, UTF-8 (BOM'lu) CSV'dir. Türkçe Excel'de çift tıklayınca doğrudan açılır.
