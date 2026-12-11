# E5 ön kaydı: güvenilirlik iyileştirmeleri (adım 1–5)

Tarih: 11 Aralık 2026. Bu belge, aşağıdaki yöntemlerin hiçbiri test kümelerinde koşulmadan
önce yazıldı ve commit'lendi. Dayanak: `docs/reports/2026-12-11_ekip_notu_4_ve_iyilestirme_plani.md`,
bölüm 10.

## 0. Açıklama: ön kayıttan önce yapılanlar

* Adım 6 (sızıntı kapısı ve CI) tamamlandı: `14e40ce`. Bu bir ölçüm değil, bir denetim aracı.
* Adım 5 için test-2 kümesi oluşturuldu (`data/external_benchmark/facturk_test2_false_1000.csv`,
  sha256 `a262666d…57f3`). Test-2 web önbelleğinin kaydı başladı. Hiçbir motor koşusu
  yapılmadı.
* Adım 2 için dev'de keşif amaçlı tek bir tarama yapıldı: K kararlarında DOĞRU için ek bir
  entailment eşiği (0,5–0,95). Eşik 0,9'da YANLIŞ iddiaya verilen DOĞRU sayısı 14'ten 9'a, cevap
  sayısı 57'den 48'e indi. Bu tarama aşağıdaki aday listesini etkilemiş olabilir. Dev
  sonuçları yalnız seçim için kullanılır, raporda "seçim" olarak geçer.
* Adım 1 için 6 web kanıtında URL çözümü ve Wayback erişimi denendi (yalnız erişilebilirlik;
  doğruluk ölçülmedi).

## 1. Veri

| Küme | Dosya | Rol |
|---|---|---|
| Dev | `facturk_dev_1000.csv` (584 YANLIŞ, 416 DOĞRU) | Tüm seçimler |
| Test-2 | `facturk_test2_false_1000.csv` (1000 YANLIŞ) | **Birincil test.** Hiçbir koşu dokunmadı. |
| Donmuş test | `facturk_binary_500.csv` | İkincil. D3 ve K ile iki kez ölçüldü; üçüncü ölçüm olarak işaretlenir. |

Test-2 yalnız YANLIŞ iddialardan oluşur, çünkü FACTurk'ün uygun 416 DOĞRU kümesinin tamamı
dev'de. Bu yüzden test-2'de dengeli doğruluk tanımsız; test-2 tehlikeli hatayı ölçer.

**Tanımlar** (her küme için):

* Kapsama = cevaplanan / toplam.
* **Tehlikeli hata oranı (THO)** = YANLIŞ iddiaya DOĞRU denen sayısı / YANLIŞ iddia sayısı.
* Cevaplanan YANLIŞ iddialarda doğruluk = YALAN denen / cevaplanan YANLIŞ iddia.
* Dengeli doğruluk: yalnız dev ve donmuş testte.

Korpus v3, web önbellekleri tekrar oynatılır. İki K2 düzeltmesi açıktır. Her koşu sızıntı
kapısını geçmek zorundadır (`--leakage-gate enforce`).

## 2. Kontrol

K politikası (`results/e34_dev/selection/policy_K.json`). Her test kümesinde K kolu koşulur.

## 3. Adım 2: asimetrik çekimserlik

DOĞRU kararı için ek koşul. Adaylar:

* **A1(t):** en güçlü destek (aggregated entailment) ≥ t; t ∈ {0,7; 0,8; 0,9; 0,95}.
* **A2:** DOĞRU için en az iki ayrı yayıncıdan, argmax'ı entailment olan parça.
* **A3:** DOĞRU için ilk üç parçanın hiçbiri soru biçimli başlık değil (`?` ile biten başlık
  ya da " mı/mi/mu/mü " soru eki).

Koşulu sağlamayan DOĞRU kararı çekimserliğe döner. YALAN kararları değişmez.

**Seçim (dev):** amaç, dengeli doğruluk K'den en fazla 0,02 düşükken THO'yu en aza indirmek.
Ek koşul: cevaplanan ≥ 40. Eşitlikte cevap sayısı fazla olan seçilir.

**Benimseme:** dev'de THO, K'ye göre en az 3 iddia (dev'deki 584 YANLIŞ iddiada) azalmalı.
Bu koşul sağlanmazsa adım 2'nin test kolu koşulmaz.

## 4. Adım 4: kalibre güven modeli

Cevaplanan her karar için "doğru mu" olasılığını veren bir lojistik regresyon (L2, C = 1).
Özellikler önceden sabit, 8 tane:

1. birleşik entailment;
2. birleşik contradiction;
3. birleşik neutral;
4. en iyi sig_rerank;
5. parça sayısı;
6. aktarım parçası var mı;
7. web parçası oranı;
8. soru biçimli başlık oranı.

**Değerlendirme (dev):** K'nin dev'deki çekimser olmayan kararları üzerinde birini dışarıda
bırak (LOO) çapraz doğrulama. Ölçüt AUROC. Bootstrap %95 güven aralığı: 2000 tekrar, tohum
20260908.

**Benimseme:** LOO AUROC ≥ 0,60 ve aralığın alt sınırı > 0,50.

Benimsenirse model tüm dev'de eğitilip dondurulur. Eşik dev'de seçilir: p(doğru) ≥ eşik olan
kararlar cevaplanır, dengeli doğruluk en yüksek olacak şekilde, cevap ≥ 40 koşuluyla.
Güvenilirlik diyagramı (5 kutu) raporlanır.

## 5. Adım 1: tam metin kanıt

Web isabetleri için (iki K2 filtresinden sonra kalanlar):

1. Google News adresi `googlenewsdecoder` ile çözülür.
2. Çözülen alan adı bir teyit kuruluşuna aitse isabet atılır. Kara liste artık gerçek alan
   adıyla çalışır.
3. **Canlı sayfa** indirilir. Sayfanın en son tarihi `htmldate` ile bulunur
   (`original_date=False`, güncelleme tarihi varsa onu döndürür). Bu tarih iddia gününün sonundan
   önceyse metin kabul edilir.
4. Değilse **Wayback CDX** sorgulanır: iddia gününün sonundan önceki en son 200 kodlu kopya.
   Varsa o kopyanın metni kullanılır.
5. İkisi de yoksa yalnız başlık kalır (mevcut davranış).
6. Metin `trafilatura` ile çıkarılır, paragraflara bölünür (≥ 40 karakter). İddiayla sözcük
   örtüşmesi en yüksek 3 paragraf, başlığın yanına aday parça olarak eklenir. Kimlik
   `<kanıt>_p<i>`, tarih ve yayıncı başlıkla aynıdır.

Tam metin önbelleği ayrı bir JSONL dosyasıdır (kayıt/tekrar). Kaynak türü (canlı, Wayback,
yok) ve sayfa tarihi her kayıtta saklanır.

**Seçim ve benimseme (dev):** K politikasının türü sabit kalır, eşik (τ) tam metinli dev koşusunda
yeniden seçilir (cevap ≥ 50, en yüksek dengeli doğruluk). Benimseme koşulları:

* cevap sayısı K'ye göre en az %20 artar;
* dengeli doğruluk K'den en fazla 0,02 düşüktür;
* sızıntı kapısı geçer.

## 6. Adım 3: olay eşleştirme

Bir dil modeli gerektirir. Bu makinede yerel bir dil modeli yok; API anahtarı da yok. Bu belgede
yalnız protokol sabitlenir; arka uç sağlanınca ölçülür.

* İddia ve parçadan {kim, ne, nerede, ne zaman} çıkarılır. Çıkarım istemi ve model sürümü,
  koşudan önce bu belgeye ek olarak commit'lenir.
* Uyuşmayan bir alan varsa parça destek sayılmaz (E4'teki "nötr" modu).
* **Kontrol kolu:** aynı modelin yalnız iddiaya bakarak verdiği karar. Bu kol, modelin
  sonuçları ezberden bilip bilmediğini ölçer. İddia-yalnız kolu %60 dengeli doğruluğu
  geçerse, olay eşleştirme sonuçları "model bilgisi sızıntısı riski" notuyla verilir.
* Benimseme: adım 2'deki gibi (THO en az 3 azalır, dengeli doğruluk K − 0,02'den düşük değil).

## 7. Test analizi

Benimsenen adımlar, dev'deki benimseme sırasıyla tek bir birleşik politikada (E5) toplanır.
Birleşik politika dev'de bir kez daha doğrulanır; motor eşdeğerliği ≥ %99 olmalıdır.

| Analiz | Küme | Ölçüt |
|---|---|---|
| **Birincil** | Test-2 | THO farkı (E5 − K), eşleştirilmiş bootstrap (2000, tohum 20260908). Üst sınır < 0 ise iyileşme; alt sınır > 0 ise zarar; aksi hâlde belirsiz. Ayrıca kesin McNemar testi. |
| İkincil | Test-2 | Kapsama; cevaplanan YANLIŞ iddialarda doğruluk. |
| İkincil | Donmuş test | Dengeli doğruluk farkı (E5 − K), aynı bootstrap. Üçüncü ölçüm olarak işaretlenir. |
| Betimleyici | Her iki küme | Adım başına katkı (ablation), sızıntı kapısı sonucu, tam metin kaynak türü dağılımı. |

Hiçbir adım benimsenmezse test kümelerinde yalnız K kolu koşulur ve "iyileştirme yok"
sonucu raporlanır.
