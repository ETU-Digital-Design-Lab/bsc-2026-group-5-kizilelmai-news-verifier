# D3 test ön kaydı: donmuş 500 iddiada tek ölçüm

Tarih: 10 Aralık 2026 · Dal: `main`

Bu dosya, test kümesinin web önbelleği doldurulmadan ve test koşusu yapılmadan önce
commit'lenmiştir. Test kümesi bu koşudan sonra D3 kuralını değiştirmek için kullanılmayacaktır
(ekip notu 2 §5, ekip notu 3 §7: "sonucu beğenmezseniz geri dönüp kuralı değiştirmek yok").

## 1. Geliştirme aşamasının sonucu (protokol: `2026-12-10_D3_gelistirme_protokolu.md`)

* Seçim sonucu: **hedef karşılanmadı.** Hiçbir aday, en az 50 cevaplanan iddiada 0,70 dengeli
  doğruluğa ulaşmadı. Protokolün 4.3 maddesi uygulandı: en az 50 cevaplanan iddia olan
  noktalar arasında dengeli doğruluğu en yüksek aday seçildi.
* Seçilen aday: **tek sorgu, ham hipotez, aktarım koruması açık.** τ = 0,27125 (yön üretilen
  iddialar içindeki en düşük puan). Dev sonucu: 68 cevaplanan iddia (kapsama %6,8),
  doğruluk 0,618, dengeli doğruluk 0,608, makro-F1 0,563, YANLIŞ recall 0,273, DOĞRU recall 0,943.
* Politika dosyası: `results/d3_dev/selection/policy.json`; seçim kaydı ve bütün eğriler
  `results/d3_dev/selection/` altında.
* Dev'de görülen ve testte doğrulanacak gözlem: bir yön üretilen iddialarda, ilk üç kanıtın en
  yüksek yeniden sıralayıcı olasılığının doğruluğu ayırt etme gücü (AUROC) seçilen varyantta
  0,428'dir. Diğer varyantlarda değer 0,365–0,446 aralığındadır. Değer 0,5'in altında olduğu
  için, yüksek puan yanlış kararla birlikte gidiyor. Ekip notu 2'deki "doğru kararlarda medyan
  0,50, yanlışlarda 0,21" ilişkisi v17 (sızıntılı korpus) koşusundan ölçülmüştü.
* Aktarım koruması dev'de dört koşulun hepsinde dengeli doğruluğu artırdı
  (0,545–0,566 → 0,584–0,608). Çoklu sorgu, kabul edilen kanıtı olan iddia sayısını 159'dan
  177'ye çıkardı ama dengeli doğruluğu artırmadı. Çekirdek hipotezin etkisi ±0,004'ün altında kaldı.

### Eşdeğerlik kontrolü (protokol §5)

Seçilen politika dev kümesinde motorla replay kipinde koşuldu (`results/d3_dev/run_equivalence/`,
karşılaştırma `results/d3_dev/equivalence.json`). 1.000 iddianın 999'unda motor ile çevrimdışı
hesap aynı karar verdi. Tek fark FACTURK-DEV-0461'de çıktı: çevrimdışı hesap çekimser, motor
DOĞRU (altın etiket DOĞRU).

Nedeni motorun ikinci şans yolu. İlk geçişte yerel korpus adayından karar çıkmazsa motor web
getirimini bir kez daha dener. Eşiksiz politikalı koşuda bu iddia yerel kanıtla bir yön aldığı
için ikinci geçiş hiç tetiklenmemişti. Seçilen politikada yerel karar nötr kapısına takıldı;
ikinci geçiş web'den kanıt buldu (yeniden sıralayıcı olasılığı 0,997, NLI desteği 1,0).

Bu bir hata değil, motorun belgelenmiş davranışıdır. Kural değiştirilmedi. **Sapma:** testte
motor bu yolla birlikte koşulacak. Geçerli dev noktası motorun ürettiği noktadır: 69 cevaplanan
iddia, doğruluk 0,623, dengeli doğruluk 0,609, makro-F1 0,566.

## 2. Test koşusu (bir kez)

1. `scripts/evaluation/warm_web_cache.py` tek sorgu kipinde çalışır.
   Çıktı: `results/d3_test/web_cache_single.jsonl`, pencere +0 gün.
2. `evaluate_facturk_pipeline.py` şu ayarlarla çalışır:
   * `--claims data/external_benchmark/facturk_binary_500.csv` (sha256 `835ff48c…`), 500 iddianın tamamı
   * `--corpus-dir data/corpus_snapshots/news_only_20261210_v3`
   * `--decision-policy results/d3_dev/selection/policy.json`
   * `--enable-web-retrieval --web-cache-mode replay --web-max-days-after 0 --allow-missing-k6`
   * çıktı: `results/d3_test/run/`
3. Önbellek ve çıktılar ayrı bir commit'e girer.

Not: 10 Aralık'taki önceki temiz koşu 500 iddianın 100'ünü politika uydurmak için kullanmıştı.
D3 kuralı bu 100 iddiaya bakılarak türetilmedi; kural tamamen FACTurk dev kümesinde türetildi.
Bu yüzden test 500 iddianın tamamıdır.

## 3. Birincil analiz

Cevaplanan iddialarda dengeli doğruluk, %95 bootstrap güven aralığıyla (2000 tekrar, tohum
20260908). Yanında kapsama, doğruluk, makro-F1 ve sınıf başına recall raporlanır.

Yorum kuralları:
* Cevaplanan iddia sayısı 30'un altındaysa sonuç **sonuçsuz** sayılır.
* Dengeli doğruluğun güven aralığı alt sınırı 0,50'nin üstündeyse sonuç **şanstan iyi**,
  değilse **şanstan ayırt edilemez** diye yazılır.
* Dev'de hedef karşılanmadığı için sonuç her durumda "hedefe ulaşmayan kural" olarak
  raporlanır. "Başarılı" sözcüğü kullanılmaz.

## 4. İkincil analizler (betimleyici)

* Cevaplanan iddialarda aynı iddialar üzerinde eşleştirilmiş karşılaştırma yapılır
  (`compare_clean_run.py`). Karşılaştırılan tabanlar: B0 (çoğunluk), B1 (K-6 yalnız iddia,
  varsa) ve B2-dense (v3 korpusu). Rapor McNemar testini ve bootstrap ΔF1 değerini içerir.
* Referans olarak 10 Aralık temiz web koşusu ve v17 aynı iddialar üzerinde gösterilir.
  v17 sızıntılıdır ve yalnız karşılaştırma için verilir.
* Sıralama puanının doğruluğu ayırt etme gücü: testte yön üretilen bütün iddialar üzerinde
  AUROC hesaplanır. Bu analiz için motor kayıtlarından eşiksiz politika yeniden hesaplanır.
  Dev'den beklenen değer 0,5'in altındadır.
