# Ön kayıt: iddia türü etiketleme (ekip notu 5, E5)

Durum: **TASLAK.** 16 Aralık 2026. Kategori listesi pilottan sonra §2'de dondurulacak. Dondurma
ayrı bir commit'le yapılır. Etiketleme ancak o commit'ten sonra başlar.

Adlandırma: Ekip notu 5 bu işe "E5" diyor. Depoda "E5" adı zaten güvenilirlik iyileştirmeleri için
kullanılıyor (`2026-12-11_E5_iyilestirme_on_kayit.md`). Karışmasın diye dosya adlarında bu işe
**iddia türü** deniyor (`docs/annotation/iddia_turu/`, `results/iddia_turu/`).

## 0. Bu kayıttan önce yapılanlar

* Analiz betiği yazıldı ve sentetik (rastgele) etiketlerle sınandı:
  `scripts/annotation/claim_type_analysis.py`, `tests/test_claim_type_analysis.py`. Gerçek tür
  etiketi henüz yok. Betik, `categories.json` dosyasında `status` "donmuş" olmadıkça çalışmıyor.
* Kör etiketleme dosyaları üretildi: `scripts/annotation/claim_type_sheets.py`. Pilot için 30 dev
  iddiası, asıl iş için donmuş 500. Dosyalarda yalnız `id ; iddia metni ; tür` var.
* Run K'de (düzeltilmiş hat) kanıtı olan iddia sayısı bakıldı: 60/500. Ekip notu 5'teki 71/500,
  iki sızıntı kanalının henüz kapatılmadığı D3 koşusundan geliyor. Birincil sonuç run K'ye göre
  verilecek (§4). Tür etiketi olmadığı için bu bakış, türlere göre hiçbir şey göstermiyor.

## 1. Veri

* Etiketlenecek: donmuş 500 (`data/external_benchmark/facturk_binary_500.csv`, sha256
  `835ff48c…b3da1c`).
* Pilot: geliştirme kümesinden rastgele 30 iddia (tohum `20261216-pilot`). Pilot dev'den
  çekiliyor. Böylece kategori listesi, uygulanacağı iddialara bakılarak ayarlanmamış oluyor. Not
  "rastgele 30 iddia" diyor ve hangi kümeden alınacağını belirtmiyor.
* Yedek: 500 yetmezse dev'den rastgele 300 iddia (pilotla kesişmez; tohum `20261216-dev300`).
  "Yetmez" şu demek: §2'deki bir türde 30'dan az iddia var. Bu karar, kanıt ya da cevap sayılarına
  bakılmadan yalnız tür sayımlarına göre verilir.

## 2. Kategoriler

Başlangıç listesi (ekip notu 5 §3.1): görüntü, atıf, sayı, mevzuat, olay, bilimsel, diğer.

Karar sorusu: *Bu iddianın doğru mu yanlış mı olduğunu anlamak için neye bakmam gerekir?*

| Tür | Bakılacak şey |
|---|---|
| görüntü | Bir fotoğraf ya da video |
| atıf | Kimin ne söylediği ya da yaptığı |
| sayı | Bir rakam |
| mevzuat | Bir kanun, yönetmelik ya da resmî karar |
| olay | Bir olayın olup olmadığı |
| bilimsel | Bilimsel ya da tıbbi bir gerçek |
| diğer | Karar verilemiyor |

Birden fazla tür uyuyorsa, iddiayı **doğrulamak için ilk bakılacak şey** seçilir. Örnek: "Bakan X,
Y dedi" iddiası bir video üzerinden yayılıyorsa ve iddia metni videodan söz ediyorsa → görüntü.
Metin videodan söz etmiyorsa → atıf.

**Pilot sonrası dondurulan liste:** *(pilottan sonra doldurulacak)*

* Pilotu yapanlar ve tarih:
* Pilot uyumu (30 iddia, kappa):
* Listede yapılan değişiklik ve gerekçesi:

Dondurmadan sonra kategori eklenmez, birleştirilmez, adı değiştirilmez.

## 3. Kör etiketleme protokolü

1. İki ekip üyesi 500 iddiayı birbirinden bağımsız etiketler. Her biri yalnız kendi dosyasını
   görür (`frozen_<ad>.csv`).
2. Etiketleyen kişi, iddianın altın etiketini, sistemin cevap verip vermediğini, verdiği cevabı ve
   kanıtı **görmez**. Etiketleme bitene kadar `results/` altındaki koşu dosyalarına bakmaz.
   Etiketleyenler bu projede daha önce koşu çıktılarıyla çalışmış olabilir. Bu durum §6'da
   sınırlama olarak yazılır.
3. Dosyalar, karşılaştırma yapılmadan önce oldukları gibi commit'lenir (D1b-4 ve 14 hata
   etiketlemesindeki gibi).
4. Uyum: ham uyum ve Cohen kappa (`agreement.json`).
5. Uyuşmazlıkları üçüncü bir kişi çözer. Bu kişi yalnız iddia metnini ve iki etiketi görür.
   Kararı `frozen_hakem.csv` dosyasına yazılır.
6. Etiketleyenlerin adları, tarihler ve hangi dosyayı kimin doldurduğu
   `frozen_annotation_record.json` dosyasına yazılır.

Kappa 0,40'ın altında çıkarsa sonuçlar yine raporlanır. Ancak tür bazındaki farklar makalede
bulgu olarak değil, "düşük uyumlu ön sonuç" olarak verilir.

## 4. Ölçütler

Bütün sayılar mevcut koşu dosyalarından okunur. Hiçbir koşu yeniden yapılmaz.

| Düzey | Ölçüt | Kaynak |
|---|---|---|
| **Birincil** | Her türde, en az bir kabul edilmiş kanıt parçası olan iddia oranı (`decision.evidence_signals` boş değil). Wilson %95 GA. Tek bir genel test: tür × kanıt var/yok ki-kare. | `results/e34_test/run_K` (60/500) |
| İkincil | Her türde cevaplanan iddia oranı (kapsama) | run K (23/500) ve E5 politikası (`results/e5_test/frozen_E5`, 14/500) |
| Yalnız betimleyici | Her türde cevaplanan iddialarda doğruluk. 10'dan az cevap varsa "güç yetersiz" notu. Bu sayılardan doğruluk iddiası çıkarılmaz. | run K, E5 |
| Taban | B2-dense (v2 korpusunda en yakın kaydın etiketini kopyalama) doğruluğu. En yakın kaydı teyit arşivinde olan iddia sayısı. v2'de sözcüksel yakın kopyası (≥ 0,6) olan iddia sayısı. | `results/d1b_v1/b2_dense_predictions.csv`, `results/leakage_audit_v2/claim_nearest_records.csv` |

Bağlam için D3 koşusu (71/500, iki sızıntı kanalı açık) yalnız ekte verilir.

## 5. Yorum kuralları

* Makalenin iddiası doğruluk üzerine değil, **kanıtın varlığı** üzerine kurulur: hangi tür
  iddialar metin kanıtıyla doğrulanabiliyor, hangileri doğrulanamıyor.
* Ki-kare p < 0,05 ise: "kanıt bulunma oranı iddia türüne göre değişiyor" denir. Hangi türlerin
  farklı olduğu yalnız Wilson aralıklarıyla betimlenir. Türler arasında ikili test yapılmaz.
* Ki-kare anlamlı değilse: "bu örneklemle türler arasında fark gösterilemedi" denir. "Fark yok"
  denmez.
* Beklenen değeri 5'in altında olan hücre oranı %20'yi geçerse ki-kare yerine aynı tablo için
  Monte Carlo kesin testi (Fisher–Freeman–Halton, 100.000 örnek, tohum 20261216) raporlanır.
* B2 analizi betimleyicidir. Ekip notunun beklentisi: teyit arşivi sızıntısı görüntü ve söylenti
  (olay) iddialarında yoğunlaşıyor. Doğru da çıksa yanlış da çıksa aynen yazılır.

## 6. Sınırlar (şimdiden bilinen)

* Run K'de 60 kanıtlı iddia var. Tür başına ortalama 8–9 kanıtlı iddia düşüyor. Bu yüzden
  aralıklar geniş olacak.
* Cevaplanan 23 iddia (E5'te 14) türlere bölündüğünde tür başına 0–6 cevap kalır. Doğruluk
  sütunu bu yüzden yalnız betimleyicidir.
* Tür, iddia metninden atanır. Bazı iddialar görsel kaynaklıdır ama metinde bundan söz edilmez.
  Bu iddialar "görüntü" yerine "olay" ya da "atıf" olarak etiketlenebilir. Bu sapma, görüntü
  türünün payını olduğundan az gösterir.
