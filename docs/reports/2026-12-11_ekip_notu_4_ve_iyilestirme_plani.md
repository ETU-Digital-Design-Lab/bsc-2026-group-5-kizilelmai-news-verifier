# KızılelmAI — Ekip Notu 4: İyileştirme Planı

11 Aralık 2026 · Dal: `main` · Hazırlayan: Claude (Claude Code), ekip için

## Bu belge hakkında

Bölüm 10 ve 11, 11 Aralık 2026'da ekip notu 4 raporunun son iki bölümü olarak yazıldı. E5 ön
kaydından önce rapordan ayrıldılar. E5 ön kaydı
(`docs/preregistration/2026-12-11_E5_iyilestirme_on_kayit.md`, commit `f6da828`) bu belgenin
bölüm 10'una dayanır. Ancak belge o commit'e eklenmemişti. 12 Aralık 2026'da, ayrıldıkları
günkü metinden değiştirilmeden buraya konuldu. Bölüm numaraları, ön kaydın atfı tutsun diye
korundu.

Bölüm 1–9 ayrı bir belgede: `docs/reports/2026-12-11_ekip_notu_4_raporu.md`. Bölüm 10–11'deki
"bölüm 1–9" ve "bu tur" ifadeleri o rapora gönderme yapar.

## Durum (12 Aralık 2026)

Bölüm 10, plan yazıldığı andaki durumu anlatır ("Hiçbir adım henüz uygulanmadı"). O günden bu
yana:

| Adım | Durum |
|---|---|
| 1. Tam metin kanıt | Kod yazıldı, varsayılan olarak kapalı (`ca4a0ac`). Dev'de henüz ölçülmedi. |
| 2. Asimetrik çekimserlik | Kod yazıldı, varsayılan olarak kapalı (`29d0c7c`). Dev'de henüz ölçülmedi. |
| 3. Olay eşleştirme | Yalnız protokol ön kayıtta. Dil modeli arka ucu yok. |
| 4. Kalibre güven modeli | Kod yazıldı, varsayılan olarak kapalı (`29d0c7c`). Dev'de henüz ölçülmedi. |
| 5. Daha büyük test | Test-2 kümesi kuruldu (`facturk_test2_false_1000.csv`). Hiçbir koşu dokunmadı. |
| 6. Sızıntı denetimi | Tamamlandı: sızıntı kapısı ve CI (`14e40ce`). |
| 7. Eksik model dosyaları | K-6 checkpoint'i 12 Aralık'ta ekibin OneDrive'ında bulundu. Dört dosyanın hash'i manifestle aynı. `decision_model.pkl` da bulundu, ama karşılaştırılacak bir referans hash yok. Depoya eklenmedi. Ayrıntı: `docs/reproducibility/MISSING_ARTIFACTS.md`. |

## 10. Sistemin güvenilir olması için ne yapılmalı

Bu bölüm, bölüm 1–9'daki bulgulardan çıkan yol haritasıdır. Sıra önem sırasıdır. Hiçbir adım
henüz uygulanmadı.

1. **Önce kanıt, sonra model.** Temiz kurulumda iddiaların %94'ünde iddia tarihinden önce
   yayımlanmış ilgili kanıt yok. Hiçbir model değişikliği bunu çözmez.
    * Web kanıtı şu an yalnız haber başlığı. Google News URL'leri çözülemediği için makale metni
      hiç okunmuyor; başlık çoğu iddiayı ne destekler ne çürütür. İlk iş, URL çözümünü düzeltip
      tam metin almak.
    * Arşivlenmiş tam metin için Common Crawl, GDELT ya da Wayback Machine'in tarihli anlık
      görüntüleri kullanılmalı. Bunlar hem metni hem güvenilir tarihi verir.
2. **Asimetrik çekimserlik.** Dev'de K'nin 16 hatasının 14'ü YANLIŞ iddiaya DOĞRU demek. Bir
   teyit sisteminde en zararlı hata bu.
    * DOĞRU kararı için daha yüksek bir eşik konmalı.
    * Yalnız aynı konuda olmak destek sayılmamalı. Kanıt iddianın olayını, tarihini ve kişisini
      birlikte taşımalı.
3. **Bağlam kaydırma için olay eşleştirme.** E4'ün kural tabanlı alanları örtük kaymayı görmedi.
   İddia ve kanıttan olay çerçevesi çıkarılıp karşılaştırılmalı: kim, ne, nerede, ne zaman. Bu
   bir dil modeliyle yapılabilir. Dev'de ölçülmeli; test için ön kayıt zorunlu.
4. **Ayrı bir güven modeli.** Yeniden sıralayıcı puanı doğruluğu ters yönde öngörüyor (AUROC
   0,40–0,43). Dev'de eğitilmiş bir kalibrasyon modeli gerekir; güvenilirlik diyagramıyla
   raporlanmalı.
5. **Daha büyük test.** 23 cevapla dengeli doğruluğun güven aralığı 0,42–0,85; şanstan ayırt
   edilemiyor. Anlamlı bir sonuç için birkaç yüz cevaplanan iddia gerekir.
6. **Sızıntı denetimi her koşuda zorunlu.** Bu turda "temiz" kurulumda iki yeni sızıntı çıktı.
   `leakage_audit.py` her değerlendirmenin zorunlu adımı olmalı ve CI'ya eklenmeli.
7. **Eksik model dosyaları.** K-6 checkpoint'i ve `decision_model.pkl` kimdeyse depoya
   eklenmeli. Bunlar olmadan v17 bugün birebir yeniden koşulamıyor.

Bu adımlar tamamlanmadan sistemin kararları son kullanıcıya "doğrulanmış" diye sunulmamalı.
En fazla, insan teyitçiye kanıt öneren bir yardımcı olarak kullanılabilir.

## 11. İyileştirmelerin makaleye etkisi

Makalenin ana anlatısı değişmez: sızıntının nasıl oluştuğu, nasıl tespit edildiği ve temizlenince
gerçek performansın ne olduğu. İyileştirmeler buna ikinci bir bölüm ekler.

* İşe yararlarsa makale "sızıntıyı bulduk" düzeyinden "temiz kurulumda ne işe yarıyor, ne
  yaramıyor" düzeyine çıkar.
* İşe yaramazlarsa ön kayıtlı olumsuz sonuç olarak yazılır.

İki durumda da makale zarar görmez. Koşul, aynı disiplinin korunması: dev'de seçmek, ön kayıt
yapmak ve teste bir kez dokunmak.

| Adım | Makaleye etkisi | Dikkat edilecek nokta |
|---|---|---|
| 1. Tam metin kanıt | En büyük kapsama artışı burada beklenir. "Darboğaz kanıttır" tezini doğrudan test eder. | Haber sayfaları sonradan güncellenir ("Güncelleme: … yalanlandı"); bu yeni bir sızıntı kanalıdır. Tarihli arşiv kopyası şart; E2 (c) kanalıyla denetlenmeli. |
| 2. Asimetrik çekimserlik | "Güvenli sistem" anlatısı: daha az ama daha doğru cevap. Tehlikeli hata oranı ayrı ölçüt olarak raporlanır. | Kapsama daha da düşer; bu açıkça yazılmalı. |
| 3. Olay eşleştirme | İşe yararsa makalenin ikinci katkısı olur: Türkçe yanlış haberde bağlam kaydırmanın payı ve tespiti. | **En büyük risk:** dil modeli eğitim verisinden teyit sonuçlarını biliyor olabilir; bu da bir sızıntıdır. Model yalnız çıkarım için kullanılmalı. "Yalnız iddiaya bakan dil modeli" kontrol kolu zorunlu (`results/llm_baseline_v1/` temeli). |
| 4. Kalibre güven modeli | Güvenilirlik diyagramıyla metodolojik artı; hakemlerin beklediği bir analiz. | Dev'de eğitilmeli; test yalnız raporlama için. |
| 5. Daha büyük test | Herhangi bir olumlu iddia için şart. | Donmuş 500'lük teste artık D3 ve K ile iki kez dokunuldu. Öneri: FACTurk'ün kalan iddialarından, kümeleri ayrık yeni bir test-2 kümesi kurmak ve iyileştirmeleri onunla ölçmek. |
| 6. Sızıntı denetimi CI'da | "Yeniden kullanılabilir denetim protokolü" katkısını güçlendirir. Bu turdaki iki yeni sızıntı gerekçedir. | – |
| 7. Eksik model dosyaları | Yeniden üretilebilirlik bölümünü kapatır. | Dosyalar kimdeyse eklenmeli; yeniden üretilemez. |

**Zaman ve strateji.** Bu adımlar birkaç haftalık iş, özellikle 1 ve 3. Öneri, makaleyi
bekletmemek:

* **Ana makale:** sızıntı tespiti, E1, E2 ve temiz ölçüm (K). Bu şimdiden sağlam.
* **İyileştirmeler:** sonuçları zamanında gelirse "temiz kurulumda kanıt kaynağını genişletmek"
  bölümü olarak eklenir. Gelmezse ayrı bir takip çalışması olur.

**Önerilen uygulama sırası:** 6 (kolay, hemen değer katar) → 5 (diğer ölçümlerden önce kurulmalı)
→ 1 → 2 → 3 (en riskli). 7 paralel olarak ekipten beklenir. Her adım için önce ön kayıt yapılır.
