# D3 geliştirme protokolü: çekimserlik kuralı, aktarım koruması ve çoklu sorgu

Tarih: 10 Aralık 2026 · Dal: `fix/leakage-remediation`

Bu dosya, geliştirme kümesindeki hiçbir koşunun sonucu görülmeden commit'lenmiştir.
Geliştirme kümesinde hangi varyantın ve hangi çalışma noktasının seçileceğini önceden
sabitler. Test kümesi ön kaydı (seçilen değerlerle) ayrı bir dosyada, test koşusundan
önce yazılacaktır.

Kaynak: ekip notu 2 §5 ve ekip notu 3 §7 (D3); 10 Aralık temiz korpus değerlendirmesinin
zayıf noktaları (aktarım cümlelerinin destek sayılması, kanıt bulunamayan iddiaların çokluğu).

## 1. Sabit girdiler

| Girdi | Değer |
|---|---|
| Geliştirme kümesi | `data/external_benchmark/facturk_dev_1000.csv`, sha256 `281574bf…`, 584 YANLIŞ / 416 DOĞRU, commit `6dec7fc` |
| Test kümesi | `data/external_benchmark/facturk_binary_500.csv`, sha256 `835ff48c…` (bu aşamada okunmaz) |
| Korpus | `data/corpus_snapshots/news_only_20261210_v3/` (13.048 haber kaydı, sha256 `ab2994c0…`) |
| Modeller | `.runtime/evaluation_models/models.json` (v17 ile aynı sabit revizyonlar) |
| Web penceresi | iddia tarihi −2 gün … iddia tarihi (+0 gün); tarihsiz sonuç alınmaz |
| K-6 | yok (`--allow-missing-k6`); hükmü hiçbir koşulda değiştirmez |

## 2. Geliştirme koşuları

Her iki koşu da önce `scripts/evaluation/warm_web_cache.py` ile web önbelleğini doldurur,
sonra motoru `--web-cache-mode replay` ile çalıştırır.

* **R-tek:** tek sorgu (önceki sistem).
* **R-çok:** çoklu sorgu (iddia çekirdeği, özel adlar ve sayılar, kısa baş).

Motor, serbest bir politika ile çalışır: tüm K5 eşikleri kapalıdır (`min_evidence_strength`
0, `min_nli_probability` 0, `min_nli_margin` 0, `max_risk` 1, `min_top_rerank` 0). Böylece
kanıtı olan her iddia için bir yön üretilir ve her kanıt parçası için şu değerler
kaydedilir:
* ham hipotezle NLI olasılıkları;
* çekirdek hipotezle NLI olasılıkları;
* yeniden sıralayıcı olasılığı, benzerlik ve otorite;
* aktarım bayrağı.

## 3. Karar varyantları (çevrimdışı, kayıtlı sinyallerden)

Her koşu için dört varyant hesaplanır. Hipotez iki türlüdür: ham veya çekirdek. Aktarım
koruması da kapalı veya açık olur; dört varyant bu ikisinin birleşimidir. Bütün varyantlarda
şu iki kural sabittir:

* Yön, K5 ile aynı biçimde hesaplanır: ilk üç kanıtın ağırlıklı NLI toplamında
  destek > çelişki ise DOĞRU, değilse YANLIŞ.
* Parametresiz yön kapısı uygulanır: toplamda nötr olasılık, destek ve çelişkinin
  büyüğünden küçük değilse iddia çekimser kalır.

Sıralama ölçütü (ekip notu 2 §5): ilk üç kanıtın en yüksek yeniden sıralayıcı olasılığı
(`top_sig_rerank`). Eşik τ, bir yön üretilen iddiaların bu ölçüt değerleri üzerinde gezdirilir.
Cevaplanan küme, ölçütü τ'dan büyük veya eşit olan iddialardır.

## 4. Seçim kuralı

Birincil metrik: cevaplanan iddialarda **dengeli doğruluk**, yani iki sınıfın recall
ortalaması. Geliştirme kümesi dengesiz olduğu için düz doğruluk kullanılmaz. Makro-F1 ikincil
olarak raporlanır.

1. Sekiz aday vardır: iki koşu ve her birinde dört varyant. Her aday için, cevaplanan iddia
   sayısı en az 50 ve dengeli doğruluk en az 0,70 olan en düşük τ bulunur (en yüksek kapsama).
2. Bu koşulu sağlayan adaylar arasında cevaplanan iddia sayısı en büyük olan seçilir.
   Eşitlik olursa daha az bileşen içeren aday seçilir; sıra tek sorgu, ham hipotez, koruma
   kapalı şeklindedir.
3. Hiçbir aday koşulu sağlamazsa seçim şöyle yapılır: cevaplanan iddia sayısı en az 50 olan
   noktalar arasında dengeli doğruluğu en yüksek olan aday ve τ. Rapor bu durumda
   "hedef karşılanmadı" diye yazar.
4. Hiçbir adayda 50 cevaplanan iddia yoksa D3 kuralı test edilmez ve bu sonuç olarak raporlanır.

## 5. Eşdeğerlik kontrolü

Seçilen politika (varyant bayrakları + τ, diğer eşikler 0) dev kümesinde motorla replay
kipinde bir kez daha koşulur. Motorun kararları çevrimdışı hesapla birebir aynı olmalıdır.
Fark varsa sayısı ve nedeni rapora yazılır. Fark sıfır değilse test koşusu, fark açıklanana
kadar yapılmaz.

## 6. Bu protokolün dışında kalanlar

* Test kümesi bu aşamada hiçbir biçimde okunmaz ve koşulmaz.
* 2B (yeni kanıt kaynakları) bu protokolün kapsamı dışındadır.
* Bu protokolden her sapma rapora yazılır.
