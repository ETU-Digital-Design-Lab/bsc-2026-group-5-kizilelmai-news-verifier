# E6: Çözüm paketi (makalenin "ne yapalım" bölümü)

Ekip notu 5 §4. Bu belgedeki sayılar `docs/paper/rakamlar.md` dosyasında geçer ve
`scripts/paper/freeze_numbers.py` ile kaynak dosyalardan yeniden üretilir. Bir istisna var: kanal 4'teki
"29 cevabın 5'i, bunların 1'i doğru" sayısı. Bu sayı ekip notu 4 raporundan alındı ve henüz
dondurma listesine eklenmedi; makaleye girecekse önce oraya eklenmeli.

## 4.1 Beş kanal, beş düzeltme

Beş kanal üç ayrı denetimde bulundu: korpus denetimi (10 Aralık), D3 web önbelleği (11 Aralık) ve
E2 betiğinin (c) kanalı (11 Aralık).

| # | Kanal | Nasıl bulundu | Kapsamı | Sonuca etkisi | Düzeltme |
|---|---|---|---|---|---|
| 1 | **Teyit kararları kanıt korpusunda.** Korpusta FACTurk'ün türetildiği teyit kuruluşlarının etiketli kararları vardı. | Tüm korpus denetimi: her iddianın en yakın kaydı ve sözcüksel yakın kopyalar. Önceki denetim yalnız Eylül'de eklenen 29 kayda bakıyordu. | v2'de 3.399 teyit kaydı. 228 iddianın en yakın kaydı teyit arşivinde (etiket uyumu %74,1). Kosinüsü ≥ 0,90 olan 42 iddianın tamamında etiket aynı. 31 iddianın sözcüksel yakın kopyası var. | v17'nin 230 cevabının 77'si teyit arşivinden geliyordu (doğruluk %80,5). Kapalı korpusta ölçülen kapsamanın tamamı bu kayıtlardan geliyordu. | Yalnız haber içeren v3 korpusu: 13.048 kayıt; 17.439 kayıt gerekçesiyle çıkarıldı. Ortak kanıt filtresi kuruldu. Teyit siteleri otorite tablosundan çıkarıldı. v3'te yakın kopya 0. |
| 2 | **Korpus etiketi yayıncıyı kodluyor.** Limon Haber kayıtlarının hepsi 0, haber sitelerininkilerin neredeyse hepsi 1. Kaynak veri kümesinde de aynı durum var. | Etiket–grup bağı (Cramér's V). E1: kaynak veri kümesinin denetimi. | v2'de V = 0,91. Kaynak veri kümesinde (isakulaksiz) V = 1,00. Yalnız metne bakan bir sınıflandırıcı yayıncıyı %98,4 doğrulukla buluyor. | Etiket yayan taban (en yakın kaydın etiketini kopyalama) v2'de %63,6 doğruluk veriyor; modelden hiçbir şey öğrenmeden. | Korpus etiketleri karar yolundan çıkarıldı; etiket kullanan eski kod silindi. Clickbait kanıt sayılmıyor. v3'te V = 0,001. |
| 3 | **İddia tarihinden sonraki web kanıtı.** Eski web katmanı teyit tarihinden 30 gün sonrasına kadar ve tarihsiz haber alıyordu. Tarih filtresi boş kalınca filtresiz listeye dönüyordu. | E2 (c) kanalı: kanıtın yayın tarihi ile iddia tarihinin karşılaştırılması. | v17'nin cevaplarında tarihli 130 web kanıtından 48'i iddia tarihinden sonra yayımlanmış. | v17'nin 230 cevabının 133'ü web katmanından geliyordu. | Kanıt iddia tarihinden sonra yayımlanamaz (+0 gün). Tarihsiz haber yok. Filtresiz listeye dönüş yok. |
| 4 | **Kara liste hiç çalışmadı.** Bütün web kanıtlarının URL'si çözülmemiş `news.google.com` adresiydi. URL'ye bakan kara liste bu yüzden hiçbir teyit sitesini eleyemedi. Teyit sitesi Doğrula'nın soru biçimli başlıkları ("… mi gösteriyor? - Doğrula") kanıt olarak giriyordu. | D3 web önbelleğinde kanıtların yayıncı alanına elle bakıldı. | Dev önbelleğinde 737 parçanın 737'si Google News URL'si. Doğrula başlığı: dev'de 36, testte 21 parça. | D3 testinde cevaplanan 29 iddianın 5'inde ilk üç kanıttan biri Doğrula başlığıydı; bunların yalnız 1'i doğru. Sızıntı sonucu düşürmüştü. | Yayıncı adına göre filtre: Google'ın `<source>` alanı ve başlıktaki " - Yayıncı" eki. Filtre önbellekten okurken de uygulanıyor (`91767a3`). |
| 5 | **Ertesi günün haberi.** Tarih sınırı "iddia zaman damgası + 1 gün" idi. İddia tarihinde saat varsa (ör. 14:57) ertesi gün 14:57'ye kadar yayımlanan haber kabul ediliyordu. Tarih filtresi önbellekten okurken çalışmıyordu. | E2 betiğinin (c) kanalı, D3 test kaydında. | Dev'de 79, testte 43 parça. | Kanal 4 ile birlikte: §4.4. | Sınır artık iddianın takvim gününün sonu. Önbellekte de uygulanıyor (`4957338`). |

**Kanal 4 için makaleye girecek cümle** (aynı hatayı yapan herkesin kendi sisteminde arayacağı
şey):

> Google News RSS returns every hit under an unresolved `news.google.com/rss/articles/…` URL.
> A domain blacklist applied to these URLs therefore matches nothing: in our development cache
> all 737 web passages carried such a URL, and the fact-checker blacklist removed none of them.
> Filtering must use the publisher name (the RSS `<source>` element or the " – Publisher"
> suffix of the title), and must be applied again when cached results are replayed.

## 4.2 Ölçüm protokolü kutusu

> **Kutu: Türkçe doğrulama sistemlerini ölçmek için dört kural**
>
> 1. **Etiket yayan tabanı raporlayın.** Her iddia için kanıt korpusundaki en yakın kaydın
>    etiketini kopyalayan taban, sistemle aynı tabloda verilmeli. Bu taban yüksekse korpus
>    cevabı taşıyordur. Bizde v2 korpusunda %63,6.
> 2. **Benzerlik dilimlerine göre raporlayın.** Tek bir ortalama, iddiaya çok benzeyen kayıtlarla
>    (sızıntı) hiç benzemeyen kayıtları (gerçek doğrulama) birbirine karıştırır. D1'de iki zıt
>    etki ortalamada birbirini götürüyordu.
> 3. **Kanıtı, iddia tarihine kadar sınırlı ve donmuş olarak, iddia kümesiyle birlikte dağıtın.**
>    Canlı arama yeniden üretilemez. Tarih sınırı iddianın takvim gününün sonudur. Önbellekten
>    okurken de uygulanır. Filtre URL'ye değil yayıncıya bakar.
> 4. **Analizi koşmadan önce yazın.** Ön kayıt, sonuçlardan önceki ayrı bir commit'tir. Seçim
>    yalnız geliştirme kümesinde yapılır. Test kümesine bir kez bakılır.

Bizim beş kanalımız örnektir; protokol geneldir.

## 4.3 Yayımlanacak kaynaklar

| Kaynak | Yer | Durum |
|---|---|---|
| Denetim betiği (E2) | `scripts/audit/leakage_audit.py`, README'de kullanım örneği, `tests/test_e2_leakage_audit.py` | Hazır |
| Temizlenmiş korpus | `data/corpus_snapshots/news_only_20261210_v3/` — 13.048 kayıt, sha256 `ab2994c0f34a3d83b9ffc1865ad5b41d1a2c96595c2903cde610fd62b0fe6d63`; çıkarılan kayıtlar `removed_records.csv` içinde | Hash'li. **Sürüm numarası ve yayın yeri (ör. Zenodo DOI) eksik.** |
| Donmuş 500 iddia | `data/external_benchmark/facturk_binary_500.csv`, sha256 `835ff48cbbcb6e0b8c20823c0e5ca2e8375d38384dd0882b682e9e9408b3da1c` | Hazır. FACTurk'ün lisansı kayıtta MIT (`data/evaluation_registry/facturk_binary_500_v1.dataset.json`). |
| Donmuş web kanıtı | `results/d3_test/web_cache_single.jsonl`, `results/d3_dev/web_cache_single.jsonl` | Hazır (kanal 4 ve 5 filtreleri yeniden oynatmada uygulanıyor) |
| İddia türü etiketleri | `docs/annotation/iddia_turu/` | Etiketleme bekliyor |
| Lisans ve atıf biçimi | README | **Eksik.** README'de yalnız genel bir "akademik araştırma" cümlesi var. |

**Ekip kararı gereken iki konu:**

1. **Kodun lisansı.** Hangi lisans (ör. MIT, Apache-2.0) seçileceğine ekip karar vermeli.
2. **Verinin yeniden dağıtımı.** v3 korpusu üçüncü tarafların haber metinlerini (Evrensel, Diken
   vb., ClickbaitTR kaynaklı) ve FACTurk iddialarını içeriyor. Bu metinleri yeniden dağıtma
   hakkımız, kaynak veri kümelerinin lisansına bağlı. Bu yüzden önce kaynak lisanslar
   kontrol edilmeli. Lisans uygun değilse yalnız kayıt kimlikleri ve URL'ler, bir de bunlardan
   korpusu yeniden kuran betik dağıtılır.

## 4.4 Olumlu sonuç paragrafı (taslak)

> Removing the leaks did not lower accuracy; it raised it. Closing channels 4 and 5 removed
> fact-checker question headlines and next-day news from the evidence. Under the same decision
> rule, the system then answered fewer claims and answered them better: on the development set
> 57 instead of 68 claims, accuracy 71.9 % instead of 61.8 %; on the frozen test set 23 instead
> of 29 claims, accuracy 69.6 % instead of 62.1 %. The fact-checker headlines repeat the claim as
> a question, and the NLI model reads them as support, which pushes the system toward the wrong
> answer. A clean pipeline is therefore not only the honest choice but can also be the better
> one. With 23 answers the confidence interval is wide (balanced accuracy 0.62
> [0.42; 0.85]); we report the direction, not an improvement claim.

Son cümle bilerek orada: test farkı istatistik olarak gösterilemiyor. Kanıtı doğrultuda: dev ve
test aynı yönde.
