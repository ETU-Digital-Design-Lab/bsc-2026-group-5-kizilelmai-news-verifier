# E1 — Kaynak veri kümesinin denetimi (ekip notu 4 §4)

Tarih: 11 Aralık 2026. Betik: `scripts/audit/e1_dataset_audit.py`. Çıktı:
`results/e1_dataset_audit/e1_summary.json`. Ön kayıt gerekmez; bu bir betimleme çalışmasıdır.

## Soru

Korpusumuzda bulduğumuz etiket–yayıncı bağı bizim kopyamızın mı, yoksa açık veri kümesinin
kendisinin mi özelliği? Bunu ayırmak için veri kümeleri bizim kopyamızdan değil, kaynağından
sabit bir revizyonla indirildi:

| Veri kümesi | Revizyon | Dosya sha256 |
|---|---|---|
| `isakulaksiz/turkish-fake-news-detection` (HF) | `65d927e7…` | `46db8678…f21627` |
| `ogozcelik/turkish-fake-news-detection` (MiDe22, HF) | `6b6bb457…` | JSON'da |
| `clickbaittr/turkish-clickbait-dataset` (GitHub) | `1ad823f1…` | JSON'da |

## 1. `isakulaksiz/turkish-fake-news-detection`

Dosyada 5.326 satır var (veri kartı ve makale 5.325 diyor). Sütunlar: `title`, `description`,
`status` (0 = sahte, 1 = gerçek), `update_log`, `Resource`. URL, tarih ve arşiv kimliği yok.

| `Resource` | status = 0 (sahte) | status = 1 (gerçek) |
|---|---|---|
| TeyitOrg-False | 2.845 | 0 |
| TeyitOrg-True | 0 | 211 |
| TRT | 0 | 2.270 |

* **Etiket kaynak sütunundan tamamen belirleniyor.** `Resource` × `status` için Cramér's V = 1,00.
  Yayıncı düzeyinde (TRT ve Teyit) V = 0,92.
* **Doğrulama kuruluşu payı.** Kayıtların %57,4'ü (3.056) Teyit'ten. Sahte sınıfın %100'ü Teyit
  kayıtlarından oluşuyor. Doğruluk Payı, Malumatfuruş ve Evrim Ağacı kaynaklı kayıt yok. Metinde
  "teyit" geçen kayıt sayısı 107; diğer üç kuruluşun adı hiç geçmiyor.
* **Yalnız metinden etiket kestirilebiliyor.** Karakter n-gram TF-IDF ve lojistik regresyon,
  5 katlı çapraz doğrulama:
    * `status` tahmini: doğruluk 0,948.
    * Yayıncı (TRT mi Teyit mi) tahmini: doğruluk 0,984.

  Yayıncı, etiketten daha kolay kestiriliyor. Sahte sınıfın tamamı tek yayıncıdan geldiği için
  bu veri kümesinde "sahte haberi tanımak" ile "Teyit'in yazım üslubunu tanımak" ayrılamıyor.

### Orijinal makale ne diyor

Kulaksız ve Coşkunçay, *Fake News Detection on Mainstream Media Using Natural Language
Processing*, Black Sea Journal of Engineering and Science 8 (2025) 214–224,
doi:10.34248/bsengineering.1527551. Tam metin okundu.

* Gerçek haberler TRT Gündem RSS'inden, sahte haberler Teyit.org'dan kazınmış.
* En iyi sonuç: TF-IDF ve SVM ile %93,12 doğruluk. Bölme rastgele: %80 eğitim, %20 test.
* Yazarlar iki yanlılığı görmüş:
    * Teyit'te gerçek/sahte oranının 211'e 2.845 olduğunu yazıp veriyi TRT haberleriyle
      genişletmişler.
    * Sahte kayıtlarda "iddia edildi" ifadesinin sık geçtiğini görüp ifadeyi nötr bir ifadeyle
      değiştirmişler.
* Makale, TRT ile Teyit metinleri arasındaki kosinüs benzerliğini 0,23 olarak hesaplıyor. Bu,
  iki kaynağın üslup olarak ayrıştığının göstergesidir.
* Makale etiketin kaynakla birebir örtüştüğünü ve sınıflandırıcının kaynağı öğrenmiş olabileceğini
  tartışmıyor. Bizim metin-yalnız taban çizgimiz (%94,8), makalenin bildirdiği en iyi sonuca
  (%93,12) eşit ya da daha yüksek.

## 2. Diğer iki kaynak

* **ClickbaitTR.** Etiket tanım gereği hesap bazında veriliyor: Limon Haber hesabındaki her
  başlık "clickbait", Diken ve Evrensel hesaplarındaki her başlık "non-clickbait". Yayıncı ×
  etiket için Cramér's V = 1,00. Etiketin anlamı "tık tuzağı başlık"tır, "sahte haber" değildir.
  `src/ai_core/ingest/prep_30k_data.py` ise clickbait'i 0 (sahte), non-clickbait'i 1 (gerçek)
  olarak eşliyor. Metin-yalnız doğruluk (20.000 örnek) 0,964.
* **MiDe22.** Tweetler veri kümesi yazarlarınca doğrulama hükümlerinden etiketlenmiş. 2.663
  "Other" satırı korpusa alınmamış; True 669, False 1.732.

## 3. Bizim v2 korpusumuz kaynağa geri izlendi

Normalize metin eşleşmesiyle 30.487 kaydın kaynağı bulundu:

| Korpustaki grup | Kaynak | Kayıt |
|---|---|---|
| clickbait_archive | ClickbaitTR / Limon Haber | 12.161 |
| verified_news_archive | ClickbaitTR / Evrensel | 8.017 |
| verified_news_archive | ClickbaitTR / Diken | 4.919 |
| verified_news_archive | ClickbaitTR / Limon Haber | 2 |
| fact_check_archive | isakulaksiz / TeyitOrg-False | 1.775 |
| fact_check_archive | isakulaksiz / TRT | 1.476 |
| fact_check_archive | isakulaksiz / TeyitOrg-True | 148 |
| research_annotated_corpus | MiDe22 | 1.501 |
| unknown, fact_check_rss, rss_factcheck_publisher_attributed | eşleşmedi (RSS ile sonradan eklenmiş) | 488 |

Korpusta yayıncı × etiket için Cramér's V = 0,91.

**Yeni bulgu: yanlış yayıncı adı.** Korpusta `fact_check_archive` grubunun 3.399 kaydının
hepsinin yayıncı adı "Teyit / Dogruluk Payi Arşivi". Oysa bunların 1.476'sı TRT haberidir.
Ayrıca kaynakta Doğruluk Payı kaydı yoktur. Bu ad bizim göç betiğimizin ürünüdür
(`scripts/data/migrate_fill_provenance.py`; bkz. ekip notu 3 raporu §5.3). Makalede bu grup
"Teyit ve TRT kayıtları (isakulaksiz veri kümesi)" diye anılmalıdır.

**v17 cevapları, kaynağa göre.** v17'nin teyit arşivinden gelen 77 cevabı şöyle dağılıyor:

| Kaynak | Cevap | Doğru |
|---|---|---|
| TeyitOrg-True | 43 | 37 |
| TeyitOrg-False | 31 | 23 |
| TRT | 3 | 2 |

Yani bu 77 cevabın 74'ü doğrudan Teyit hüküm kaydına dayanıyor.

## 4. Literatür taraması

Tarama 11 Aralık 2026'da yapıldı.

| Kaynak | Sonuç |
|---|---|
| Hugging Face | Bu veri kümesini etiketiyle kullanan model ya da Space yok (API, `filter=dataset:…`: 0 ve 0). |
| Semantic Scholar | Makaleye 2 atıf var. Ayrıntılar aşağıda. |
| Google Scholar | Otomatik sorgu yapılamadı (bot engeli). 12 Aralık'ta tarayıcıdan elle bakıldı: makaleye 3 atıf var. Veri kümesinin adıyla (`"turkish-fake-news-detection" isakulaksiz`) aramada yalnız makalenin kendisi çıkıyor. |

Atıf yapan çalışmalar (ilk ikisi Semantic Scholar'da da var, üçüncüsü yalnız Google Scholar'da):

* Kartal Çokal ve Ersoy, *LSTM ve BERT Modelleri ile Sahte Haber Tespiti*, USMTD 2025,
  doi:10.62301/usmtd.1698904. Tam metin okundu. Makaleye yalnız ilgili çalışmalar bölümünde
  atıf yapıyor. Kendi deneyi bir Kaggle veri kümesiyle yapılmış: Reuters gerçek, Politifact ve
  güvenilmez siteler sahte. %93 (LSTM) ve %98 (BERT) "başarı" bildiriyor. Kaynak–etiket bağını
  tartışmıyor. O veri kümesi de aynı yapıdadır: sınıflar ayrı yayıncılardan geliyor.
* Mutlu Cural, Karabulut ve Karagöz, SIU 2025, doi:10.1109/SIU66497.2025.11112123. Yalnız özet
  okundu. Veri FCTR, SOSYALAN, X-Fact, teyit.org ve dogrulukpayi.com'dan. Özette bu veri
  kümesinin kullanıldığına dair bir bilgi yok. Özet "üslup yanlılığı" (stylistic bias) analizi
  yapıldığını söylüyor.
* AbouGrad, Riaz ve Qadoos, *DistilBERT-Based Binary Classification NLP-Framework to Enhance
  Misinformation and Fake News Detection Accuracy Performance*, Iris Journal of Mathematics 1(2),
  2026, IJM.MS.ID.000508. Tam metin okundu. Veri kümeleri FakeNewsDataset, WELFake ve GossipCop;
  hepsi İngilizce. Makaleye yalnız F1 ölçütünün tanımında atıf yapıyor (kaynak 32).

**Sonuç.** Bu veri kümesiyle yüksek doğruluk bildiren tek yayın, veri kümesinin kendi makalesidir
(%93,12). Bulduğumuz başka bir yayın onu deney verisi olarak kullanmıyor. Sorun bizim
kopyamızın değil, veri kümesinin kendi tasarımının özelliğidir: etiket kaynak sütunundan birebir
çıkıyor (V = 1,00). Yalnız metinle eğitilmiş basit bir sınıflandırıcı, makalenin sonucunu
kaynak üslubunu öğrenerek yakalayabiliyor.

## Makale için önerilen cümle

"Korpusun 3.399 kaydı, etiketin kaynak sütunuyla birebir örtüştüğü (Cramér's V = 1,00) açık bir
veri kümesinden gelmektedir. Bu veri kümesinde sahte sınıfın tamamı tek bir doğrulama
kuruluşundan, gerçek sınıfın %92'si tek bir yayın kuruluşundan gelir. Yalnız metinden yayıncıyı
kestiren basit bir sınıflandırıcı %98,4 doğruluğa ulaşır. Bu, veri kümesiyle bildirilen yüksek
doğrulukların kaynak üslubunu öğrenmeyi de içerebileceğini gösterir. Sızıntı yalnız bizim hattımızın
değil, bu veri kümesini kullanan her çalışmanın riskidir."

## Sınırlar

* Metin eşleşmesi normalize edilmiş tam eşitliktir. 488 kayıt hiçbir kaynakla eşleşmedi. Bunlar
  RSS ile sonradan eklenen kayıtlardır.
* İkinci atıf yapan çalışmanın yalnız özeti okundu.
* Google Scholar otomatik sorgulanamadı. 12 Aralık'ta tarayıcıdan elle bakıldı (makale
  başlığıyla "Alıntılanma" listesi ve veri kümesi adıyla arama); sonuç yukarıdaki tabloda.
  Veri kümesini atıf vermeden kullanan çalışmalar bu yöntemle bulunamaz.

## Yeniden üretim

```bash
python scripts/audit/e1_dataset_audit.py --cache <boş bir klasör>
```

Betik dosyaları sabit revizyonlardan indirir, hash'leri JSON'a yazar ve aynı sayıları üretir.
