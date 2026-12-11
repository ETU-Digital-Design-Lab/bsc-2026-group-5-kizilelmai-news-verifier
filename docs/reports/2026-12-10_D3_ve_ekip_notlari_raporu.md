# KızılelmAI: sızıntı giderme, ekip notları 2–3 ve D3 değerlendirme raporu

Tarih: 10 Aralık 2026 · Dal: `main` · Hazırlayan: KızılelmAI ekibi

Ön kayıtlar:

* `docs/preregistration/2026-12-10_temiz_korpus_on_kayit.md`
* `docs/preregistration/2026-12-10_D3_gelistirme_protokolu.md`
* `docs/preregistration/2026-12-10_D3_test_on_kayit.md`

## 1. Yönetici özeti

1. **v17 sonucu sızıntılıdır.** Yerel korpusta FACTurk'ün türetildiği teyit kuruluşlarının
   etiketli kararları vardı. Bu kayıtlar ve tarihten sonra yazılmış web haberleri çıkarılınca
   v17'nin %70,87 doğruluk / %46 kapsama sonucu korunamıyor.
2. **Temiz kurulumda ölçülen sistem** (temiz haber korpusu, iddia tarihine kadar yayımlanmış web
   haberleri, geliştirme kümesinde seçilmiş kural) donmuş 500 iddiada şu sonucu verdi:

    * 29 iddiaya cevap verdi (%5,8).
    * Bu iddialarda doğruluk %62,1, dengeli doğruluk 0,566 [%95 GA 0,424; 0,714].
    * Ön kayıtlı yorum: **sonuçsuz**, şanstan ayırt edilemez.

3. **Yeni bir bulgu:** temiz korpusta yeniden sıralayıcı puanı kararın doğruluğunu öngörmüyor.
   AUROC geliştirmede 0,43, testte 0,40. Ekip notu 2'deki "doğru kararlarda medyan 0,50,
   yanlışlarda 0,21" ilişkisi sızıntılı kayıtlardan geliyordu. Bu bulgu makalenin ana tezini
   (etiket taşıyan kayıtlar doğrulama başarısı gibi görünür) bağımsız bir yoldan destekliyor.
4. **Aktarım koruması (ikincil analiz).** Aktarım koruması kapalı olsaydı aynı koşu 39 iddiaya
   cevap verir ve cevaplanan doğruluğu %51,3 olurdu. Tek koşu ve küçük örneklem olduğu için bu
   bir iyileştirme iddiası değildir. YANLIŞ iddiaları yakalama zayıf: 12 iddiadan 3'ü yakalandı.
   *(Düzeltme, ekip notu 4 §3.2: ilk sürüm burada "%51,3'ten %62,1'e çıkardı" diyordu. 39 ve 29
   iddia farklı cevap kümeleri olduğu için o cümle kurulamaz.)*
5. **Ekip notları:** not 2 ve not 3'ün bütün maddeleri tamamlandı. Not 3 §5.1–5.2 makale yazım
   notlarıdır; §5.3 sınırlama cümlesi olarak yazılacaktır.

## 2. Makale açısından anlamı

> **Makale "v17 ile %70,87 doğruluk / %46 kapsama elde ettik" üzerine kuruluysa:** Bu bulgular
> makaledeki iddiayı bozar. Daha doğrusu, sızıntı denetimi o sonucun teyit verisi sızıntısından
> kaynaklandığını ortaya koyuyor. v17 sonuçlarını sızıntısız başarı olarak sunmak hakem veya
> danışman incelemesinden geçmez.
>
> **Makale "sızıntı tespiti + metodolojik denetim (D1/D1b/D2) + temiz kurulumda iyileştirme (D3)"
> anlatısına dayanıyorsa:** Bulgular makaleyi bozmaz, bilimsel olarak sağlamlaştırır. D3'teki
> aktarım koruması, iddia çekirdeği NLI ve çoklu sorgulu web araması tam olarak bu temiz skoru
> yükseltmek için yapıldı.

Önerilen çerçeve ikincisidir. Makalede v17 sayıları yalnız "sızıntılı kurulumda ölçülen,
geçersiz" olarak ve sızıntının büyüklüğünü göstermek için kullanılmalıdır. Temiz kurulumun
düşük kapsaması ve sonuçsuz test sonucu ön kayıtlı biçimde, olduğu gibi raporlanmalıdır.
Ekip notu 3'ün son cümlesi de bunu istiyor: sonuç lehimize çıkmazsa aynen raporlanır.

## 3. Sızıntı bulguları

Kaynak: `results/leakage_audit_v2/`, `scripts/audit/full_leakage_audit.py`.

| v2 korpus grubu | En yakın kayıt olduğu iddia | Etiket uyumu | Kosinüs ≥ 0,90 | Uyum (≥ 0,90) |
|---|:---:|:---:|:---:|:---:|
| Teyit arşivi (Teyit, Doğruluk Payı) | 228 | %74,1 | 42 | %100 |
| Clickbait arşivi (Limon Haber) | 153 | %54,2 | 0 | – |
| Doğrulanmış haber (Diken, Evrensel) | 80 | %56,3 | 0 | – |
| MiDe22 | 32 | %62,5 | 1 | %0 |
| Diğer: bilinmeyen kaynak 5, teyit RSS 1, teyit yayıncısına atfedilen RSS 1 | 7 | %14,3 (1/7) | 0 | – |
| **Toplam** | **500** | | **43** | |

* Sözcüksel yakın kopya (karakter 3–5 gram TF-IDF ≥ 0,6): v2'de 31 iddia, bunların 27'si teyit
  arşivinden ve hepsinde etiket aynı. Temiz v3 korpusunda bu sayı 0.
* v17'nin 230 cevabının kaynağı (`results/leakage_audit_v2/v17_answer_sources.json`):
  eski web katmanı 133 (doğruluk %66,2), teyit arşivi 77 (%80,5), clickbait arşivi 7 (%71,4),
  doğrulanmış haber 6 (%50,0), MiDe22 5 (%80,0), teyit RSS 2 (%50,0). Toplam 230. Eski web katmanı teyit tarihinden 30 gün sonrasına kadar haber alıyordu.
  Tarihsiz haberleri de alıyordu ve tarih filtresi boş kalınca filtresiz listeye dönüyordu.
* Korpus etiketi iddianın doğruluğunu değil yayıncıyı kodluyordu: Limon Haber kayıtlarının
  hepsi 0, haber sitelerininkilerin neredeyse hepsi 1.

## 4. Yapılan düzeltmeler (sızıntı giderme)

| Alan | Değişiklik |
|---|---|
| Veri | Yalnız haber içeren v3 korpusu (13.048 kayıt). Çıkarılan 17.439 kayıt gerekçesiyle listelendi. v2 korpusu bayt bayt geri yüklendi. |
| Kod | Ortak kanıt filtresi: teyit kararları, etiketli iddialar ve clickbait kanıt sayılmaz. Teyit siteleri otorite tablosundan çıkarıldı. Etiket kullanan eski karar kodu silindi. |
| Web | Kanıt iddia tarihinden sonra yayımlanamaz (+0 gün). Tarihsiz haber alınmaz. Filtresiz listeye dönüş yok. Teyit kuruluşu alıntılayan pasajlar atılır. Kayıt ve yeniden oynatma önbelleği eklendi. |
| Değerlendirme | Ön kayıt zorunlu. Model revizyonları sabit, dosya hash'leri doğrulandı. Eşleştirilmiş taban karşılaştırması eklendi. |
| Test | Sızıntı giderme için 24, D3 için 14 yeni birim testi. `main` üzerinde 67 testin hepsi geçiyor. |

Temiz korpus, web yok: test kümesinde kapsama %0. 400 iddianın 387'sinde kabul edilen kanıt yok.
Daha önce bildirilen %15 kapsamanın tamamı sızıntılı kayıtlardan geliyordu.

## 5. Ekip notları 2 ve 3: durum

| Madde | Durum | Kanıt |
|---|---|---|
| Not 2 D1b-1 sürekli eğri | Tamamlandı | `results/d1b_v1/` |
| Not 2 D1b-2 B2-dense | Tamamlandı | `scripts/evaluation/b2_dense.py`, `results/d1b_v1/` |
| Not 2 D1b-3 Koşu B birincil | Tamamlandı | D1b raporu |
| Not 2 D1b-4 / Not 3 §3 insan onayı | Tamamlandı (İbrahim Sinan Akbulut, 10.12.2026) | `results/d1b_v1/d1b4_top_stratum_review.json` |
| Not 3 §2 depo düzeni | Tamamlandı: ön kayıt ayrı commit (`d5853f9`), sonuçlar sonraki commit'lerde, `main` push edildi | `git log` |
| Not 3 §4 D1b-5 seçim kontrolü | Tamamlandı: Holm düzeltmesinden sonra anlamlı seçim etkisi yok (p_holm 0,66 / 0,09 / 0,66) | `results/d1b_v1/d1b5_selection.json` |
| Not 3 §5.1–5.2 | Makale yazım notları; metne işlenecek | – |
| Not 3 §5.3 gerçek URL | Kaynakta yok, yeniden üretilemiyor; sınırlama cümlesi olarak yazılacak | ekip notu 3 teknik raporu |
| Not 2 §4 / Not 3 §6 D2 etiket kapısı ablasyonu | Tamamlandı: kapı kalkınca doğruluk −0,017 [−0,071; +0,035], kapsama +0,054; birincil yorum belirsiz | `results/ablation_nolabel_v1/d2_comparison.txt` |
| Not 2 §5 / Not 3 §7 D3 çekimserlik kuralı | Tamamlandı (bu rapor, §6) | `results/d3_dev/`, `results/d3_test/` |
| D4–D6 | Başlanmadı | – |

D2 yorumu: D2 sızıntılı v2 korpusu üzerinde yapıldı. Etiket kapısını kaldırmak sonucu
değiştirmedi. Bunun nedeni, sızıntının kapıdan değil kanıt metninin kendisinden (teyit kararları
ve tarihten sonraki haberler) gelmesidir. Temiz korpus sonuçları (§4, §6) bunu doğruluyor.

## 6. D3: temiz kurulumda çekimserlik kuralı

### 6.1 Tasarım

* **Geliştirme kümesi:** FACTurk'ün kullanılmayan kısmından 1.000 iddia (584 YANLIŞ / 416 DOĞRU).
  Donmuş 500 ile aynı iddia kümesinden (yüksek veya düşük güvenli küme) hiçbir iddia yok.
  Sözcüksel olarak yakın (≥ 0,45) iddialar da çıkarıldı; bu kural 138 iddiayı eledi.
  Ayırma betiği sabit tohumla depoda (`scripts/data/build_facturk_dev_split.py`).
  **Sapma:** yalnız 416 DOĞRU küme uygun olduğu için küme dengeli değil. Bu yüzden seçim
  dengeli doğrulukla yapıldı.
* **Yeni bileşenler:**

    * Aktarım koruması: iddiaya en yakın cümle onu yalnızca aktarıyorsa ("iddia edildi",
    "paylaşıldı", "sosyal medyada" vb.), o pasaj destek sayılmaz; çelişki sayılmaya devam eder.
    * İddia çekirdeği NLI: "Bir X hesabı tarafından paylaşılan…" ve "… iddia edildi" çerçevesi
    NLI hipotezinden atılır.
    * Çoklu sorgulu web araması: iddia çekirdeği, özel adlar ve sayılar, kısa baş sorgusu.
    * Yeniden sıralama kapısı: ekip notu 2'deki öneri.

* **Protokol:** çalışma noktası, sonuç görülmeden yazılan bir kuralla seçildi. Kural: en az 50
  cevaplanan iddiada dengeli doğruluk ≥ 0,70 olan en yüksek kapsama; olmazsa en yüksek dengeli
  doğruluk.

### 6.2 Geliştirme sonuçları

Kayıtlı sinyallerden sekiz aday çevrimdışı hesaplandı (`results/d3_dev/selection/`):

| Arama | Çekirdek NLI | Aktarım koruması | Cevaplanan | Doğruluk | Dengeli doğruluk | Makro-F1 | YANLIŞ recall |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Tek sorgu | – | – | 89 | 0,517 | 0,564 | 0,464 | 0,180 |
| Tek sorgu | ✓ | – | 87 | 0,517 | 0,566 | 0,466 | 0,184 |
| **Tek sorgu** | – | **✓** | **68** | **0,618** | **0,608** | **0,563** | **0,273** |
| Tek sorgu | ✓ | ✓ | 69 | 0,609 | 0,604 | 0,555 | 0,265 |
| Çoklu sorgu | – | – | 96 | 0,521 | 0,545 | 0,452 | 0,157 |
| Çoklu sorgu | ✓ | – | 94 | 0,521 | 0,546 | 0,454 | 0,160 |
| Çoklu sorgu | – | ✓ | 72 | 0,625 | 0,588 | 0,552 | 0,250 |
| Çoklu sorgu | ✓ | ✓ | 73 | 0,616 | 0,584 | 0,545 | 0,242 |

* **Hedef karşılanmadı.** Hiçbir aday 0,70 dengeli doğruluğa ulaşmadı. Ön kayıtlı yedek kurala
  göre kalın satır seçildi (τ = 0,271). Motor dev kümesinde bu politikayla yeniden koşuldu ve
  999/1.000 kararı aynen üretti. Tek fark motorun ikinci şans web yolundan geliyor; ön kayıtta
  belgelendi.
* **Aktarım koruması** dört koşulun hepsinde dengeli doğruluğu 0,04–0,05 artırdı.
* **Çoklu sorgu**, ham kanıt bulunan iddia sayısını 325'ten 380'e, kabul edilen kanıtı olan iddia
  sayısını 159'dan 177'ye çıkardı. Ama doğruluğu artırmadı.
* **İddia çekirdeği NLI**'nin etkisi ±0,004'ün altında kaldı.
* **Sıralama:** yeniden sıralayıcı puanı yükseldikçe sistem neredeyse her zaman DOĞRU diyor.
  En yüksek puanlı 50 iddiada YANLIŞ recall, koruma kapalıyken 0, açıkken 0,14. Bu yüzden
  kapı fiilen kapalı kaldı (τ en düşük değer). Sinyal bilgisiz değil, ters yönlü: AUROC 0,5'in
  altında. Ekip notu 2'deki "doğru kararlarda medyan 0,50, yanlışlarda 0,21" varsayımı bu bulguyla
  düzeltilmiştir (ekip notu 4 §3.3); o ilişki sızıntılı kayıtlardan geliyordu.

### 6.3 Test sonucu (donmuş 500, tek koşu)

| Ölçüt | Değer |
|---|:---:|
| Cevaplanan | 29 / 500 (%5,8) |
| Doğruluk (cevaplanan) | %62,1 |
| Dengeli doğruluk [%95 GA] | 0,566 [0,424; 0,714] |
| Makro-F1 | 0,542 |
| DOĞRU recall / çekimserlik | 15/17 / %93,2 |
| YANLIŞ recall / çekimserlik | 3/12 / %95,2 |
| Kabul edilen kanıtı olan iddia | 71 |

Ön kayıtlı yorum: cevaplanan iddia 30'un altında, sonuç **sonuçsuz**. Güven aralığı 0,5'i
içerdiği için de **şanstan ayırt edilemez**. "Başarılı" denmez.

Sistemin cevapladığı 29 iddiada eşleştirilmiş karşılaştırma (`results/d3_test/comparison.json`):

| Karşılaştırma | Taban doğruluk | ΔF1 [%95 GA] | McNemar p |
|---|:---:|:---:|:---:|
| Sistem − B1 (yalnız iddia metni, K-6) | %62,1 | −0,06 [−0,33; +0,21] | 1,00 |
| Sistem − B0 / B2-dense (v3) | %58,6 | +0,17 [−0,03; +0,34] | 1,00 |

Referans (aynı iddialar üzerinde, yalnız bağlam için):

* v17 (sızıntılı): 230/500 cevap, %70,9 doğruluk.
* 10 Aralık temiz web koşusu: 29/400 cevap, %75,9 doğruluk, YANLIŞ recall 2/8. O koşunun
  eşikleri 100 iddialık küçük bir dev kümesinde seçilmişti.

İkincil analizler (`results/d3_test/secondary_ranking.json`):

* Yeniden sıralayıcı puanı ile doğruluk arasında AUROC 0,40. Dev değeri 0,43 olduğu için
  bulgu doğrulandı.
* Aktarım koruması kapalı olsaydı aynı koşu 39 iddiaya %51,3 doğrulukla cevap verirdi.

## 7. Yorum

* Sistemin temel sorunu kanıt bulmak değil, bulduğu kanıtın yönünü doğru okumak. YANLIŞ
  iddiaların çoğu gerçek bir olayın yanlış bağlama taşınmasıdır: eski video, başka bir ülke,
  çarpıtılmış sayı. İddiayla aynı konudaki haber, NLI modeline destek gibi görünüyor.
  Bu yüzden en alakalı kanıt en çok yanıltan kanıt oluyor.
* Kapsamanın düşük olmasının nedeni sızıntının kalkması. Teyit kararları ve tarihten sonraki
  haberler olmadan, iddiaların yalnız %14'ünde (71/500) alaka eşiğini geçen tarihli kanıt var.
* Bu sonuçlar sistemin "sızıntısız doğrulama" yeteneğinin şu an sınırlı olduğunu, ama ölçümün
  artık güvenilir olduğunu gösteriyor.

## 8. Sınırlamalar ve açık işler

* Test kümesinde cevaplanan iddia sayısı 29; herhangi bir fark iddiası için güç yetersiz.
* K-6 checkpoint'i diskte yok. K-6 kararı değiştirmediği için koşular onsuz yapıldı. B1
  karşılaştırması daha önce kaydedilmiş K-6 tahminlerini kullanır.
* Web sonuçları Google News RSS'e bağlı; önbellekler depoda olduğu için koşular ağsız tekrar
  oynatılabilir.
* Korpus kayıtlarında gerçek kaynak URL'si yok (not 3 §5.3). Bu, makalede sınırlama olarak
  yazılacak.
* MiDe22 metinleri (X API gerekiyor) ve PostgreSQL yeniden doldurma bu ortamda yapılamadı.

## 9. Önerilen sonraki adımlar

1. **Bağlam uyumsuzluğu kontrolü:** tarih, yer, kişi ve sayı uyuşmazlığını NLI'dan önce
   ayrıca kontrol edin. YANLIŞ iddiaların çoğu bu türden; mevcut "kritik uyumsuzluk" sinyali
   yalnız bir eşitlik bozucu olarak kullanılıyor.
2. **Türkçe çelişki modeli (D5):** NLI modeli Türkçe haber aktarımını destek sanıyor. Türkçe
   ve aktarım içeren örneklerle ince ayar en büyük kazancı verebilir.
3. **Yeni kanıt kaynakları (2B):** Resmî Gazete, TÜİK, bakanlık duyuruları ve iddiadan önceki
   bir Vikipedi anlık görüntüsü. Bunlar özellikle sayı ve tarih iddialarında çürütücü kanıt
   sağlar.
4. **İkinci veri kümesi (D4) ve zaman eğrisi (D6):** ekip notlarındaki sırayla.

## Ek A. Commit'ler (`main`)

| Commit | İçerik |
|---|---|
| `9645f77` … `23f6dd1` | Sızıntı giderme, v3 korpusu, temiz değerlendirme, README |
| `6dec7fc` | D3 geliştirme kümesi (koşulardan önce kilitlendi) |
| `e07f469` | Aktarım koruması, çekirdek NLI, sıralama kapısı, çoklu sorgu |
| `15565d6` | D3 geliştirme protokolü (koşulardan önce) |
| `19ab075` | Çevrimdışı seçim betiği |
| `82b17c3` | Geliştirme koşuları, seçim, eşdeğerlik kontrolü |
| `777d951` | D3 test ön kaydı (test getiriminden önce) |
| `888c05f` | Tek test koşusu ve analizler |
