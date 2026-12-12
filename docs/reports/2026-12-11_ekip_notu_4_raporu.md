# KızılelmAI — Ekip Notu 4 Uygulama Raporu

11 Aralık 2026 · Dal: `main` · Hazırlayan: Claude (Claude Code), ekip için

## 1. Yönetici özeti

1. **Bölüm 3'teki dört düzeltme yapıldı.**
    * Sızıntı tablosu artık 500 iddiaya tamamlanıyor.
    * v17 cevaplarının kaynak dökümü 230'a tamamlanıyor.
    * Aktarım koruması cümlesi düzeltildi.
    * Ekip notu 2'deki sıralayıcı varsayımının yanlış olduğu kayda geçti.
    * Eksik iki model dosyası belgelendi. Dosyalar bu makinede yoktu; kimde varsa eklemesi gerekiyor.
2. **E1: sorun bizim kopyamızda değil, kaynak veri kümesinde.**
    * `isakulaksiz/turkish-fake-news-detection` veri kümesinde etiket, kaynak sütunundan birebir çıkıyor
      (Cramér's V = 1,00). Sahte sınıfın tamamı Teyit'ten geliyor.
    * Yalnız metne bakan basit bir sınıflandırıcı yayıncıyı %98,4 doğrulukla buluyor. Bu, veri
      kümesinin kendi makalesinin bildirdiği %93,12'den yüksek.
3. **Çalışırken iki yeni sızıntı bulundu ve düzeltildi.** İkisi de "temiz" D3 kurulumundaydı.
    * Teyit sitesi Doğrula'nın soru biçimli başlıkları web kanıtı olarak giriyordu: dev'de 36,
      testte 21 parça.
    * İddia tarihinde saat varsa ertesi günün haberleri kabul ediliyordu: dev'de 79, testte 43 parça.
4. **E2 tamamlandı.** Sızıntı denetimi tek bir betik hâline getirildi
   (`scripts/audit/leakage_audit.py`). Betik, raporun sızıntı tablosunu v2 korpusunda birebir
   üretiyor. README'ye kullanım örneği eklendi.
5. **E4 (bağlam uyumsuzluğu): geliştirme kümesinde benimseme eşiğini geçmedi.**
    * Yıl, yer ve sayı uyumsuzluğu, kararı belirleyen ilk üç kanıtta çok nadir görülüyor:
      171 parçadan 6'sında.
    * Ön kayıt gereği E4 test kolu koşulmadı.
6. **E3 (yeni kanıt kaynakları): hiçbir kaynak sonucu anlamlı değiştirmedi.**
    * Resmî Gazete ve TÜİK karara neredeyse hiç girmedi. Cevap sayısı 57'den 56'ya indi.
    * Kurum duyuruları 59 cevap verdi (+2) ve 3 yeni iddiadan 2'sini doğru bildi. Fark, tek
      iddia düzeyinde gürültüden ayırt edilemiyor.
    * Kurumun yanlış cevabında olası bir tarih sızıntısı bulundu: Google, tarihi sayfa
      başlığındaki ifadeden çıkarmış görünüyor.
    * Vikipedi bu turda ölçülmedi (API hız sınırı).
7. **Düzeltilmiş hatta test sonucu (K kolu):** 23 cevap (%4,6), doğruluk %69,6,
   dengeli doğruluk 0,621 [%95 GA 0,42; 0,85]. YANLIŞ iddiaların 8'inden 3'ü yakalandı. Kayıtlı D3
   sonucu 29 cevap, %62,1 idi. Çıkan 6 cevabın hepsi kirli kanıta dayanıyordu. Aralık hâlâ
   şanstan ayırt edilemiyor.

**Sonuç.** Sistem, bir iddiaya karar veren bir doğrulayıcı olarak henüz güvenilir değil.
Darboğaz model değil, iddia tarihinden önce yayımlanmış kanıtın yokluğu. Makalenin sağlam
katkısı denetim ve ölçüm tarafıdır. Güvenilirlik için yapılması gerekenler ve bunların
makaleye etkisi ayrı belgede: `docs/reports/2026-12-11_ekip_notu_4_ve_iyilestirme_plani.md`.
Ölçüm protokolü E5 ön kaydında: `docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md`.

## 2. Bölüm 3: dört küçük düzeltme

| Madde | Ne yapıldı | Commit |
|---|---|---|
| 3.1 Eksik 7 iddia | Sızıntı tablosuna "diğer" satırı eklendi: bilinmeyen kaynak 5, teyit RSS 1, teyit yayıncısına atfedilen RSS 1. Toplam 228 + 153 + 80 + 32 + 7 = 500. | `07e7b7f` |
| 3.1 v17 kaynak dökümü | Web 133 (%66,2), teyit arşivi 77 (%80,5), clickbait 7, doğrulanmış haber 6, MiDe22 5, teyit RSS 2. Toplam 230. Kaynak: `results/leakage_audit_v2/v17_answer_sources.json`. README de güncellendi. | `07e7b7f`, `f1aa73f` |
| 3.2 Aktarım koruması | "%51,3'ten %62,1'e çıkardı" cümlesi kaldırıldı. Yerine: "Aktarım koruması kapalı olsaydı aynı koşu 39 iddiaya cevap verir ve cevaplanan doğruluğu %51,3 olurdu. Tek koşu ve küçük örneklem olduğu için bu bir iyileştirme iddiası değildir." | `07e7b7f` |
| 3.3 Sıralayıcı varsayımı | D3 raporuna yazıldı: ekip notu 2'deki "doğru kararlarda medyan 0,50, yanlışlarda 0,21" ilişkisi sızıntılı kayıtlardan geliyordu. Temiz korpusta sinyal ters yönlü (AUROC dev 0,43, test 0,40). | `07e7b7f` |
| 3.4 Eksik dosyalar | K-6 checkpoint'i ve `decision_model.pkl` bu makinede, masaüstündeki ikinci depo kopyasında ve git geçmişinde yok. Bilinen hash'ler ve yapılacaklar `docs/reproducibility/MISSING_ARTIFACTS.md` içinde. | `07e7b7f` |

**3.4 için ekipten istenen:** dosyalar kimdeyse sha256 değerini hesaplasın. K-6 için beklenen
değer `7db7c255…5865`. Ardından dosyalar Git LFS'e ya da Drive'a konsun ve adresleri manifeste
yazılsın. Temiz kurulumun koşuları (D3, E3, E4) bu dosyalara bağlı değil.

## 3. E1: kaynak veri kümesinin denetimi

Ayrıntılı rapor: `docs/reports/2026-12-11_E1_kaynak_veri_kumesi_denetimi.md`. Veri kümesi bizim
kopyamızdan değil, Hugging Face'teki kaynağından sabit revizyonla indirildi.

| `Resource` | sahte (0) | gerçek (1) |
|---|---|---|
| TeyitOrg-False | 2.845 | 0 |
| TeyitOrg-True | 0 | 211 |
| TRT | 0 | 2.270 |

* **Etiket ile kaynak:** Cramér's V = 1,00; yayıncı düzeyinde 0,92.
* **Teyit payı:** kayıtların %57,4'ü Teyit'ten; sahte sınıfın %100'ü. Doğruluk Payı, Malumatfuruş
  ve Evrim Ağacı kaynaklı kayıt yok.
* **Yalnız metinle tahmin:** karakter n-gram + lojistik regresyon, 5 katlı çapraz doğrulama.
    * Etiket: %94,8.
    * Yayıncı: %98,4.
    * Veri kümesinin makalesi (Kulaksız ve Coşkunçay, 2025) %93,12 bildiriyor; bölme rastgele.
* **ClickbaitTR:** etiket, Twitter hesabına göre veriliyor (V = 1,00) ve "tık tuzağı" demek.
  Bizim hattımız bunu "sahte" olarak eşliyordu.
* **Bizim korpusumuz:** "Teyit / Doğruluk Payı Arşivi" adlı grubun 1.476 kaydı aslında TRT haberi.
  Ad bizim göç betiğimizin ürünü.
* **Literatür:**
    * Semantic Scholar'da makaleye 2 atıf var; ikisi de bu veri kümesini deney verisi olarak
      kullanmıyor.
    * Hugging Face'te bu veri kümesini kullanan model ya da Space yok.
    * Google Scholar (12 Aralık'ta tarayıcıdan bakıldı) 3 atıf gösteriyor: Semantic Scholar'ın
      iki atfı ve AbouGrad, Riaz ve Qadoos (2026). Üçüncüsü makaleye yalnız F1 tanımı için atıf
      yapıyor ve İngilizce veri kümeleri kullanıyor.

**Makale için:** sızıntı yalnız bizim hattımızın sorunu değil, bu veri kümesini kullanan her
çalışmanın riski. Bu, makalenin "metodolojik katkı" bölümünü güçlendirir.

## 4. Bu çalışmada bulunan iki yeni sızıntı

### 4.1 Teyit sitesi başlıkları (Doğrula)

D3 web önbelleklerindeki tüm web kanıtlarının URL'si çözülmemiş `news.google.com` adresiydi
(dev'de 737/737). Kara liste URL'ye baktığı için hiçbir teyit sitesini eleyemedi.

* "… mi gösteriyor? - Doğrula" biçimindeki başlıklar iddiayı tekrar ediyor. NLI modeli bunları
  "destek" olarak okuyor.
* D3 testinde cevaplanan 29 iddianın 5'inde ilk üç kanıttan biri Doğrula başlığıydı; bu 5'in
  yalnız 1'i doğru. Sızıntı sonucu yükseltmemiş, düşürmüş.
* **Düzeltme:** yayıncı adına (Google'ın `<source>` alanı ve başlığın " - Yayıncı" eki) göre filtre,
  önbellekten okurken de uygulanıyor (`91767a3`).

### 4.2 Ertesi günün haberi

Tarih sınırı "iddia zaman damgası + 1 gün" olarak hesaplanıyordu. İddia tarihinde saat varsa
(ör. 14:57), ertesi gün 14:57'ye kadar yayımlanan haberler kabul ediliyordu. Ayrıca tarih filtresi
önbellekten okurken uygulanmıyordu.

* Sorunu E2 betiğinin (c) kanalı buldu.
* **Düzeltme:** sınır artık iddianın takvim gününün sonu, önbellekte de uygulanıyor (`4957338`).
* Etkisi: dev'de 79, testte 43 parça elendi.

**Etki (dev, aynı karar kuralı):**

| Kurulum | Cevaplanan | Doğruluk | Dengeli doğruluk |
|---|---|---|---|
| D3 (kirli) | 68 | %61,8 | 0,608 |
| Düzeltilmiş (K) | 57 | %71,9 | 0,666 |

Her iki düzeltme de ön kayda, ölçümden önce eklendi
(`docs/preregistration/2026-12-11_E3_E4_on_kayit.md`, bölüm 0 ve 0b).

## 5. E2: yeniden kullanılabilir sızıntı denetimi

`scripts/audit/leakage_audit.py`. Girdi: bir iddia kümesi ve bir kanıt korpusu. Sütun adları
parametre olarak verilebiliyor. Üç kanal:

* **(a)** Teyit kararı içeren kayıtlar ve iddianın yakın kopyaları.
* **(b)** Etiket–yayıncı bağı ve her yayıncı grubunda en yakın kaydın etiket uyumu.
* **(c)** İddia tarihinden sonra yayımlanmış kanıt.

v2 korpusunda betik, raporun sızıntı tablosunu birebir üretiyor:

| Grup | En yakın kayıt olduğu iddia | Etiket uyumu | Kosinüs ≥ 0,90 | Uyum |
|---|---|---|---|---|
| Teyit arşivi | 228 | %74,1 | 42 | %100 |
| Clickbait arşivi | 153 | %54,2 | 0 | – |
| Doğrulanmış haber | 80 | %56,3 | 0 | – |
| MiDe22 | 32 | %62,5 | 1 | %0 |
| Diğer (5 + 1 + 1) | 7 | %14,3 | 0 | – |

Aynı koşuda:

* sözcüksel yakın kopya: 31 iddia;
* v17'nin tarihli 130 web kanıtından 48'i iddia tarihinden sonra yayımlanmış.

İki sayı da rapordakiyle aynı. Temiz v3 korpusunda:

* yakın kopya yok (0);
* etiket–yayıncı bağı V = 0,001;
* (c) kanalı, bölüm 4.2'deki sorunu D3 test kaydında buldu.

README'de kullanım örneği var. Sentetik veriyle bir birim testi eklendi.

## 6. E3: yeni kanıt kaynakları

Ön kayıt: `docs/preregistration/2026-12-11_E3_E4_on_kayit.md`, bölüm 3. Her kaynak tek başına
ölçüldü: düzeltilmiş dev taban koşusu artı bir kaynak; kontrol politikası K, sabit eşik.

* Kod: `src/ai_core/layers/k2_extra_sources.py`.
* Sonuçlar: `results/e34_dev/e3/e3_sources.json`.

FACTurk dev kümesi 1000 iddia içeriyor; 984'ünün tarihi var. Tarihsiz iddiaya hiçbir kaynak
kanıt getirmez, çünkü kanıtın iddiadan önce yayımlandığı gösterilemez.

| Kaynak | Kanıt getirdiği iddia | Kanıtı ilk üçe giren iddia | Cevaplanan | Kapsama farkı | Doğruluk | Dengeli doğruluk | YANLIŞ recall | Kaynak parçası birinci |
|---|---|---|---|---|---|---|---|---|
| Taban (K, kaynak yok) | – | – | 57 | – | %71,9 | 0,666 | 0,39 | – |
| Resmî Gazete | 252 | 2 | 56 | −0,1 puan | %71,4 | 0,665 | 0,39 | 0 |
| TÜİK | 89 | 0 | 56 | −0,1 puan | %71,4 | 0,665 | 0,39 | 0 |
| Kurum duyuruları | 650 | 12 | 59 | +0,2 puan | %71,2 | 0,681 | 0,42 | 3 |
| Vikipedi | ölçülmedi | | | | | | | |

Cevap kümesindeki değişimler (taban ile karşılaştırma):

| Kaynak | Yeni cevaplanan | Bunların doğru olanı | Artık cevaplanmayan | Kararı değişen |
|---|---|---|---|---|
| Resmî Gazete | 0 | 0 | 1 | 0 |
| TÜİK | 0 | 0 | 1 | 0 |
| Kurum duyuruları | 3 | 2 | 1 | 0 |

**Kaynak başına notlar:**

* **Resmî Gazete.** Günlük fihristler (iddiadan önceki 30 gün) sayı tarihiyle kesin tarihli ve
  değişmez; bu en temiz kaynak. 252 iddiaya madde getirdi, ama yeniden sıralayıcı neredeyse
  hepsini ilgisiz buldu. FACTurk iddiaları çoğunlukla mevzuat değil, görüntü ve söylenti iddiaları.
* **TÜİK.** Bülten sayfaları bir JavaScript uygulaması. Yalnız Google'ın dizinlediği başlıklar
  kullanılabildi; bu yüzden sayı iddialarını doğrulayacak içerik yok. İlk çekimde 148 iddia
  Google hatası yüzünden alınamadı; yeniden denemede tamamı alındı (984/984).
* **Kurum duyuruları.** `gov.tr` sayfaları, Google'ın yayın tarihiyle sınırlandı. DMM ve
  İletişim Başkanlığı hariç tutuldu; bunlar kanıt değil, hüküm yayımlıyor.
  **Eksik:** Google bu bağlantıyı otomatik trafik olarak engelledi (HTTP 503, "Sorry" sayfası).
  Üç denemeden sonra tarihli 984 iddianın 141'i (%14,3) için kurum sonucu alınamadı. Koşu bu
  iddialarda kurum kanıtı olmadan yapıldı. Kurumun etkisi bu yüzden biraz eksik ölçülmüş olabilir.
* **Vikipedi.** Ölçülmedi. Vikipedi API'si bu bağlantıyı hız sınırına takıyor (429,
  `retry-after` 53 sn). 1000 iddia ~4 saat sürecekti; ekip kararıyla bu turda çıkarıldı.
  Kod hazır (`vikipedi` kaynağı, iddia tarihindeki revizyon). Kısmi önbellekte 255 iddia var.

**İddia düzeyinde ne değişti:**

* **Kurum, yeni doğru cevaplar.** İki YANLIŞ iddia, tek bir kurum başlığıyla çürütüldü:
    * "ABD'den Fethullah Gülen'in iadesi istenmedi" (FACTURK-DEV-0400). Kanıt: Adalet Bakanlığı,
      "FETÖ lideri Gülen'in ABD'den resmen iadesi istendi". Gerçek bir çürütme.
    * "COVID-19'un pandemi olmadığı" (FACTURK-DEV-0063). Kanıt: yalnız "Pandemi - Sağlık
      Bakanlığı" başlığı. Sonuç doğru, ama kanıt zayıf: sayfanın adı, iddiaya bir yanıt değil.
* **Kurum, yeni yanlış cevap ve olası tarih sızıntısı.** "6 Şubat 2023'te Sakarya'da deprem
  meydana geldiği" (YANLIŞ, FACTURK-DEV-0337, iddia tarihi 13.02.2023). Sistem iki parçayla
  DOĞRU dedi:
    * AFAD'ın Kahramanmaraş depremleri raporu. Sakarya'dan söz etmiyor; bu bir bağlam kaydırma.
    * Orman Genel Müdürlüğü: "Sakarya'da '6 Şubat 2023 Deprem Şehitleri Hatıra Ormanı' fidanları
      toprakla buluşturuldu".
    * **Tarih sorunu:** Google, başlığında "6 Şubat 2023" geçen üç kurum sayfasına aynı zamanı vermiş
      (06.02.2023 08:00). Tarih büyük olasılıkla sayfanın yayınından değil, başlıktaki ifadeden
      geliyor. Hatıra ormanı haberi de muhtemelen iddiadan sonra yayımlandı. Bu, ön kayıttaki
      "kurum sayfalarının tarihi Google'ın tarihidir" sınırının somut bir örneği. Sızıntı kapısı bu
      parçayı yakalamadı: üç E3 koşusu da kapıdan sıfır ihlalle geçti, çünkü kapı da Google'ın
      tarihini kullanıyor. Kurum kaynağı test ya da sonuç için kullanılacaksa önce bu tarihler
      doğrulanmalı.
* **Kaybedilen cevap.** Resmî Gazete ve kurum, aynı DOĞRU iddiayı cevapsız bıraktırdı
  (FACTURK-DEV-0679, Anayasa Mahkemesi'nin soyadı kararı). İki kaynağın parçası da ilk üçe girdi
  ve NLI tarafından nötr okundu. Nötr parça destek oranını düşürdü; karar çekimserliğe döndü.
  Kurum parçası aslında doğrudan ilgili: Anayasa Mahkemesi'nin "Kadının Kocasının Soyadını
  Almasını Öngören Kuralın İptali" sayfası. Burada kusur kaynakta değil, NLI'da.
* **TÜİK'in kaybettiği cevap kaynaktan değil.** TÜİK parçası hiçbir iddiada ilk üçe girmedi.
  Kaybedilen iddia (FACTURK-DEV-0247) K politikasının eşiğini belirleyen iddia: eşik 0,271252,
  iddianın taban koşudaki sıralayıcı puanı da tam bu. TÜİK koşusunda aynı web parçası 0,270480
  aldı. Aday kümesi değişince sıralayıcı puanı virgülden sonra dördüncü basamakta oynuyor. Bu,
  eşiğe tam oturan iddialarda koşudan koşuya ±1 cevaplık gürültü demek.

**Yorum.**

* Darboğaz kaynak sayısı değil, ilgili kanıt. Kaynakların getirdiği parça çok, karara giren
  parça az: 252/2, 89/0, 650/12.
* FACTurk iddiaları çoğunlukla görüntü, söylenti ve sosyal medya iddiası. Resmî kaynaklar bu
  iddiaları nadiren doğrudan ele alıyor.
* Kurumun +2 cevabı tek iddia düzeyinde gürültüden ayırt edilemiyor: 3 yeni cevabın 2'si doğru,
  1'i yanlış ve olası tarih sızıntısı içeriyor; 1 doğru cevap kayboldu. Ön kayıt gereği hiçbir
  kaynak seçilmedi; E3 testte koşulmadı.
* Kaynakların daha işe yarar olması için iki şey gerekir. Birincisi başlık yerine tam metin
  (E5 adım 1). İkincisi, iddianın olayıyla parçanın olayını eşleştiren bir kontrol.

## 7. E4: bağlam uyumsuzluğu

Ön kayıt: aynı belge, bölüm 4.

* Kod: `src/shared/context_mismatch.py` ve `k5_decision.py` içindeki `context_mismatch_*`
  alanları.
* Mevcut "kritik uyumsuzluk" sinyali artık parça düzeyinde karar yoluna bağlanabiliyor.

Seçim çevrimdışı yapıldı (`results/e34_dev/selection/e4_selection.json`):

| Aday | Cevaplanan | Dengeli doğruluk | Doğruluk | YANLIŞ recall |
|---|---|---|---|---|
| K (kontrol, E4 yok) | 57 | 0,666 | %71,9 | 0,39 |
| ZAMAN, YER ya da SAYI (her iki mod) | 57 | 0,666 | %71,9 | 0,39 |
| KİŞİ / dört alan, nötr | 53 | 0,672 | %71,7 | 0,41 |
| KİŞİ / dört alan, çelişki | 53 | 0,636 | %67,9 | 0,43 |
| KRİTİK, çelişki | 50 | 0,600 | %60,0 | 0,60 |
| KRİTİK, nötr | < 50 | – | – | – |

* **Sonuç:** en iyi aday (KİŞİ, nötr) eşik olan 0,686'yı geçmedi. Ön kayıt gereği E4 test kolu
  koşulmadı.
* **Neden işe yaramadı:** kararı belirleyen 171 kanıt parçasında yıl uyumsuzluğu 1, yer 3, sayı 2
  parçada görüldü. Mevcut "kritik uyumsuzluk" sinyali ise 114 parçada tetikleniyor; bu çok gürültülü.

**Hata incelemesi (betimleyici, ön kayıtsız).** Dev'de K'nin 16 hatasının 14'ü, YANLIŞ iddiaya
DOĞRU demek. Bu 14 hatayı kendi okumama göre sınıfladım; insan onayı yok. (12 Aralık ekleme: bir
ekip üyesinin bağımsız etiketlemesiyle uyum düşük çıktı, 14 vakanın 4'ü, kappa 0,20. Aşağıdaki
tablo bulgu olarak kullanılmamalı. Ayrıntı: `docs/reports/2026-12-12_E5_raporu.md`, bölüm 0.)

| Hata türü | İddia |
|---|---|
| Bağlam kaydırma (zaman, kapsam, olay) | ~5 |
| NLI'nın çürüten parçayı destek okuması | 2 |
| Aktarım ya da görüş cümlesi | 2 |
| Teyit haberinin soru başlığı | 1 |
| Haberin kendisinin yanlışı tekrar etmesi | 1 |
| Bozuk veri (kesik iddia vb.) | 2 |
| Kelime çarpıtma ("yaktı" / "yıktı") | 1 |

Ekip notunun "bağlam kaydırma baskın biçimdir" tezi kısmen destekleniyor: hataların üçte biri
kadar. Ancak bu vakaların hiçbiri açık bir yıl, yer ya da sayı farkı taşımıyor; örtük bağlam
kaymaları. Kural tabanlı çıkarıcı bu yüzden yakalayamıyor. Örtük bağlam kaymasını yakalamak için
olay düzeyinde eşleştirme gerekir.

## 8. Test: düzeltilmiş hatta D3 politikası (K kolu)

Ön kayıt bölüm 5. 500 iddia, tek koşu, test web önbelleği tekrar oynatıldı, iki düzeltme açık.
Sonuçlar: `results/e34_test/`.

| Koşu | Cevaplanan | Kapsama | Doğruluk [%95 GA] | Dengeli doğruluk [%95 GA] | Makro-F1 | YANLIŞ yakalanan | DOĞRU yakalanan |
|---|---|---|---|---|---|---|---|
| D3 (kayıtlı, kirli kanıtla) | 29 | %5,8 | %62,1 [44,4; 79,2] | 0,566 [0,42; 0,72] | 0,542 | 3/12 | 15/17 |
| K (düzeltilmiş hat) | 23 | %4,6 | %69,6 [50,0; 89,5] | 0,621 [0,42; 0,85] | 0,625 | 3/8 | 13/15 |

* İki koşunun cevap kümeleri: 23 iddiayı ikisi de cevapladı. 6 iddiayı yalnız D3 cevapladı.
  Yalnız K'nin cevapladığı iddia yok.
* Bootstrap: 2.000 yeniden örnekleme, tohum 20260908 (`results/e34_test/bootstrap_ci.json`).

**Yorum.**

* Teyit başlıklarını ve ertesi günün haberlerini çıkarmak, D3'ün yanlış cevaplarının bir kısmını
  sildi. Kalan 23 cevabın doğruluğu yükseldi. Bu, dev'deki etkiyle aynı yönde (%61,8 → %71,9).
* 23 cevapla güven aralıkları çok geniş. Dengeli doğruluğun alt sınırı 0,42, yani şanstan ayırt
  edilemiyor. Bu bir iyileştirme iddiası değil, düzeltilmiş ölçümün kendisi.
* Ön kayıtlı E4 karşılaştırması yapılmadı, çünkü E4 dev'de benimsenmedi.
* Makalede temiz sonuç olarak bu satır (K) kullanılmalı. D3 satırı ise "iki gizli sızıntı
  kanalıyla" notuyla verilmeli.

## 9. Commit'ler

| Commit | İçerik |
|---|---|
| `07e7b7f` | Bölüm 3 düzeltmeleri |
| `643f540` | E1 veri kümesi denetimi |
| `91767a3` | Teyit yayıncısı filtresi |
| `5bbe619` | E3/E4 ön kaydı ve kod (ölçümden önce) |
| `4957338` | Gün sınırı düzeltmesi ve ön kayıt eki |
| `f1aa73f` | E2 denetim betiği, README |
| `3f84dbc` | E3 ölçüm ve test karşılaştırma betikleri (sonuçlardan önce) |
| Bu raporun commit'i | E3 koşuları (TÜİK, kurum), E3 sonuçları ve bu rapor |

Koşuların bir kısmı (dev taban koşusu, E4 seçimi, K test koşusu) E5 adım 6'nın commit'iyle
(`14e40ce`) birlikte depoya girdi.
