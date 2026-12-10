# D2 ön kaydı: etiket kapısı ablasyonu (koşulmadan önce yazıldı)

Tarih: 10 Aralık 2026. Kaynak: ekip notu 2 bölüm 4, ekip notu 3 bölüm 6.
Dal: `ablation/no-label-gate`. Taban commit: `d4c74a7` (v17).
Bu dosya, aşağıdaki koşulardan önce kendi commit'inde depoya girer ve sonra değiştirilmez.
Sapma olursa rapor ayrıca belirtir.

## Soru

Sistemin doğruluğunun ne kadarı çıkarımdan (NLI + kurallar), ne kadarı korpus kaydındaki
hazır etiketten geliyor?

## Kod tabanı

`d4c74a7` commit'indeki `engine.py`, `k5_decision.py`, `constants.py` ve diğer çıkarım
dosyaları, v17 manifestindeki (`results/facturk_full_v17/run_manifest.json`) SHA-256
değerleriyle birebir aynıdır. Yalnız kullanılmayan dört ingest betiği farklıdır.
Bu yüzden ablasyon `main` üzerinde değil, v17 kodu üzerinde yapılır.
(`main` üzerindeki motor 11 Kasım'da yeniden yazıldı. Orada etiket zaten kullanılmıyor,
ama eşikler ve karar kuralı da değişti; o motorla yapılan karşılaştırma temiz bir ablasyon olmaz.)

## Ablasyon (ortam değişkeni `KIZILELMAI_NO_LABEL_GATE=1`)

1. Katman 5 (`_raw_karar_motoru`): saklı etiket okunmaz. Her kayıt, eskiden yalnız
   `db_label == 1` kayıtlarına ayrılan çıkarım dalından geçer (entailment → ONAY,
   çelişki ya da kritik fark → RED, aksi halde KISMI ya da RET). Etiketi 0 olan kayıtlar için
   hükmü tersine çeviren dal hiç çalışmaz. Bu dalın hiçbir eşiği değişmez.
2. Katman 9 (`_calibrate_decision`): korpus etiketlerinin çoğunluğuna bakan blok kapatılır.
   Hüküm geri çekme (ONAY → KISMI) ve "kısmi görüş ayrılığı" cezası uygulanmaz.
   K-6 bölümü değişmez (K-6 hükmü hiç değiştirmez; bkz. `results/k6_influence_audit_v1`).
3. NLI atlama koşulundaki `label == 1` terimi kaldırılır. Diğer terimler (fark yok,
   benzerlik ≥ 0,88, yalanlama kelimesi yok) aynen kalır.

Hiçbir eşik değişmez. Aynı 500 iddia, aynı donmuş korpus (SHA-256 `fe3a2e3e…`), aynı tohum (20260908).

## Koşular

- **C (kontrol):** etiket kapısı açık (v17 davranışı), web tekrar oynatma.
- **A1 (birincil ablasyon):** yukarıdaki üç değişiklik, web tekrar oynatma.
- **A2 (duyarlılık):** A1 + NLI atlama tamamen kapalı (NLI her zaman çalışır).
  Gerekçe: 3. maddedeki terim kaldırılınca atlama, etiketi 0 olan kayıtlara da uygulanır.
  A2 bunun sonucu ne kadar etkilediğini gösterir.

## Ekip notundan sapmalar (önceden beyan)

- **Canlı web yerine tekrar oynatma.** v17'de web kanıtı seçilen 187 iddianın seçilen belgesi
  `results/facturk_full_v17/web_evidence_archive/` içinde tam metniyle arşivlidir. Bugün canlı
  arama yapılırsa arama motoru sonuçları Eylül'den farklı olur ve fark etiket kapısına değil
  web'e ait olur. Bu yüzden web getirimi arşivden okunur. Benzerlik ve yeniden sıralama
  puanları aynı modellerle yeniden hesaplanır. Arşivde kaydı olmayan iddia için web boş döner.
  Ablasyonun web'e gönderdiği ama v17'nin göndermediği iddia sayısı ayrıca raporlanır.
- **Eksik iki dosya.** K-6 denetim noktası (`src/ai_core/models/kizilelma_classifier_v1`) ve
  öğrenilmiş karar katmanı (`decision_model.pkl`) bu makinede yok (git'e girmemişler).
  v17'de ikisi de hiçbir hükmü değiştirmedi: K-6 için 0 değişiklik, yanıtlarda 0 "ML KATMANI".
  Koşular bu iki dosya olmadan yapılır. Etkisi C ile v17 karşılaştırmasında ölçülür.

## Geçerlilik ölçütü (kontrol)

C ile v17 aynı 500 iddiada karşılaştırılır. Hükümlerin (DOĞRU / YALAN / çekimser) en az
%95'i aynıysa tekrar oynatma geçerli sayılır. Altındaysa sonuçlar yine raporlanır,
ama bu eksik açıkça yazılır.

## Birincil analiz

- Birincil karşılaştırma: A1 − C. İkisi de aynı tekrar oynatmayı kullandığı için tek fark
  etiket kapısıdır. v17 ile karşılaştırma ayrıca verilir.
- Ölçüler: kapsama, cevaplanan iddialarda doğruluk, cevaplanan iddialarda makro-F1.
- Birincil istatistik: cevaplanan doğrulukta fark, Δacc = acc(A1) − acc(C).
  %95 GA: 500 iddia üzerinde 2000 bootstrap, tohum 20260908. Her örnekte iki koşunun
  doğruluğu kendi cevapladığı iddialarda hesaplanır.
- Eşleştirilmiş: ikisinin de cevapladığı iddialarda McNemar.
- D1b tablo düzeni (Koşu B dilimleri, 0,8385 / 0,8553): dilim, n, kapsama, doğruluk,
  makro-F1, B2'ye karşı ΔF1, %95 GA, McNemar p. Her koşu için ayrı.

## Ön kayıtlı yorum

- Δacc GA'sının tamamı −0,05'in altındaysa: doğruluğun önemli bir kısmı korpus etiketinden
  geliyor. Bu, "mimari fiilen etiket yayılımıdır" bulgusu olarak yayımlanır.
- Δacc GA'sı tamamen [−0,05; +0,05] içindeyse: çıkarım zinciri doğruluğu tek başına taşıyor.
- Diğer durumlar: belirsiz. Aynen raporlanır.
- Kapsama değişimi her cümlede doğrulukla birlikte yazılır.
- A2, A1 ile aynı yöndeyse sonuç NLI atlamaya duyarlı değildir. Değilse bu yazılır.
- Sonuç ne çıkarsa çıksın ölçüt ve yöntem değiştirilmez.
