# Sızıntı giderme ve temiz korpusla değerlendirme

Tarih: 10 Aralık 2026. Dal: `fix/leakage-remediation`.
Ön kayıt: `docs/preregistration/2026-12-10_temiz_korpus_on_kayit.md`.

## 1. Özet

v5–v17 arasındaki FACTurk-500 sonuçları sızıntılıdır. Yerel korpus, FACTurk'ün
türetildiği teyit kuruluşlarının etiketli kararlarını içeriyordu. Bu kayıtlar
çıkarıldığında sistem kapalı korpusla hiçbir iddiaya cevap veremiyor. Tarihli web
kanıtıyla 400 test iddiasının 29'una (%7,25) cevap veriyor. Bu 29 iddiada doğruluk
%75,9, makro-F1 0,607. Yanlış iddiaları tespit gücü zayıf: 8 YALAN iddianın 2'sini
doğru buluyor. Taban çizgilerine karşı hiçbir fark istatistiksel olarak anlamlı değil.

## 2. Bulgular

### 2.1 Korpus sızıntısı

`results/leakage_audit_v2/` (`scripts/audit/full_leakage_audit.py`):

| Korpus grubu (v2) | En yakın kayıt olduğu iddia | Etiket uyumu | Kosinüs ≥ 0,90 | Uyum (≥ 0,90) |
|---|:---:|:---:|:---:|:---:|
| `fact_check_archive` (Teyit / Doğruluk Payı) | 228 | %74,1 | 42 | %100 |
| `clickbait_archive` (Limon Haber) | 153 | %54,2 | 0 | – |
| `verified_news_archive` (Diken, Evrensel) | 80 | %56,3 | 0 | – |
| `research_annotated_corpus` (MiDe22) | 32 | %62,5 | 1 | %0 |

Leksik yakın kopya (karakter 3–5 gram TF-IDF ≥ 0,6): v2'de 31 iddia, 27'si teyit
arşivinden ve hepsinde etiket uyumu %100. Temiz v3 korpusunda 0 iddia.

Önceki denetim (`leakage_audit_v1`) yalnız Eylül'de eklenen 29 teyit kaydına
bakıyordu. 3.399 kayıtlık arşiv denetimin dışında kalmıştı.

### 2.2 v17 cevaplarının kaynağı

v17'nin 230 cevabının kanıt kaynağı: 133 eski web katmanı (doğruluk %66,2),
77 teyit arşivi (%80,5), 2 teyit RSS, 7 clickbait, 6 haber, 5 MiDe22. Eski web
katmanı teyit tarihinden 30 gün sonrasına kadar ve tarihsiz haberleri alıyordu.
Tarihli filtre boş kalırsa filtresiz listeye geri dönüyordu. Bu nedenle teyit
sonrası haberleri de görebiliyordu.

### 2.3 Diğer sorunlar

- Korpus etiketi iddianın doğruluğunu değil yayıncıyı kodluyordu: Limon Haber
  kayıtlarının hepsi 0, Diken/Evrensel/AA/TRT kayıtlarının neredeyse hepsi 1.
- `SOURCE_AUTHORITY_TABLE` teyit sitelerine en yüksek otoriteyi (0,97–0,98) veriyordu.
- Git `autocrlf`, v2 korpusunun satır sonlarını değiştirmişti. Depodaki dosya
  kayıtlı hash'le (`fe3a2e3e…`) eşleşmiyordu. İçerik aynıydı.
- Web yedek yolunda numpy dizisi K5'e gidiyor ve koşuyu düşürüyordu. Bu yol daha
  önce hiç çalışmamıştı.
- K-6 checkpoint'i ve değerlendirme model önbelleği diskte yoktu.

## 3. Yapılan değişiklikler

| Alan | Değişiklik | Dosya |
|---|---|---|
| Veri | v2 korpusu bayt bayt geri yüklendi; korpus CSV'leri için satır sonu dönüşümü kapatıldı | `.gitattributes` |
| Veri | Yalnız haber içeren v3 korpusu (13.048 kayıt; 17.439 kayıt gerekçesiyle listelendi) | `scripts/data/build_clean_corpus.py`, `data/corpus_snapshots/news_only_20261210_v3/` |
| Kod | Ortak kanıt filtresi; motor aday seçerken kanıt olmayan kayıtları atlar | `src/shared/evidence_filter.py`, `engine.py` |
| Kod | Teyit siteleri otorite tablosundan çıkarıldı | `engine.py` |
| Kod | Etiket kullanan erişilemez kod silindi (`_raw_karar_motoru`, `_calibrate_decision`); web adaylarındaki `label` alanları kaldırıldı | `engine.py`, `k2_web_retrieval.py` |
| Kod | Web: kanıt iddia tarihinden sonra yayınlanamaz (varsayılan 0 gün); tarihsiz haber yok; tarihli iddiada tarihsiz arama yok; filtresiz listeye geri dönüş yok; teyit alıntısı yapan pasajlar atılır; deterministik kimlikler; JSONL kayıt/yeniden oynatma önbelleği | `k2_web_retrieval.py` |
| Kod | K5 numpy dizisi hatası düzeltildi | `k5_decision.py`, `engine.py` |
| Kod | Varsayılan korpus ve veritabanı yükleme v3'e çevrildi; vektör boyutu 1024; teyit kaydı enjeksiyonu reddedilir | `engine.py`, `fast_populate_db.py`, `knowledge_store.py` |
| Değerlendirme | `--allow-missing-k6`, `--web-cache`, `--web-cache-mode`, `--web-max-days-after` | `evaluate_facturk_pipeline.py` |
| Değerlendirme | Tüm korpus sızıntı denetimi; ön kayıtlı karşılaştırma | `full_leakage_audit.py`, `compare_clean_run.py` |
| Test | 24 yeni test (filtre, otorite tablosu, zaman penceresi, önbellek, K5) | `tests/test_leakage_remediation.py` |
| Belge | README güncellendi; v5–v17 arşiv olarak işaretlendi | `README.md` |

## 4. Temiz değerlendirme

Modeller v17 ile aynı revizyonlar; dosya hash'leri doğrulandı. Bölme 100
geliştirme ve 400 test iddiası. K5 eşikleri yalnız geliştirme kümesinde seçildi.

### 4.1 Kapalı korpus (web yok)

Geliştirme kümesinde 100 iddianın 92'si için alaka eşiğini geçen tek bir kanıt
pasajı yok. NLI yalnız 2 iddiada yön veriyor. Ön kayıtlı kapsama alt sınırları
(0,10 ve 0,05) sağlanamadı. **Sapma:** test koşusu kodda 2026-11-11'den beri
sabit olan varsayılan K5 eşikleriyle yapıldı (`results/clean_v3_policy.json`).
Test kümesinde 400 iddianın 387'sinde kanıt yok. Kapsama %0.

Sonuç: 2026-11-11 tarihli kanıta dayalı koşudaki %15 kapsamanın tamamı
sızıntılı kayıtlardan geliyordu.

### 4.2 Temiz korpus + tarihli web

Geliştirmede seçilen politika: kapsama 0,11, makro-F1 0,53 (n = 11).

| Ölçüt (400 test iddiası) | Değer |
|---|:---:|
| Cevaplanan | 29 (%7,25) |
| Doğruluk (cevaplanan) | %75,9 |
| Makro-F1 (cevaplanan) | 0,607 |
| DOĞRU: recall / çekimserlik | 20/21 / %89,5 |
| YALAN: recall / çekimserlik | 2/8 / %96,0 |
| Herhangi bir kanıt bulunan iddia | 85 |

Eşleştirilmiş karşılaştırma (sistemin cevapladığı 29 iddia):

| Karşılaştırma | Taban doğruluk | ΔF1 [%95 bandı] | McNemar p |
|---|:---:|:---:|:---:|
| Sistem − B1 (yalnız iddia metni) | %55,2 | +0,09 [−0,23, +0,41] | 0,18 |
| Sistem − çoğunluk sınıfı | %72,4 | +0,19 [−0,02, +0,37] | 1,00 |

Ön kayıtlı yorum: cevaplanan iddia 30'un altında, sonuç **belirsiz**. Üstünlük
iddia edilmez. YALAN recall'u 0,5'in altında: haber metinleri yanlış iddiayı
aktardığında NLI bunu "destek" olarak okuyor. Geliştirme kümesinde sistemin
DOĞRU dediği 8 iddianın 5'i aslında YALAN'dı.

Web önbelleği (`results/clean_v3_web/web_cache.jsonl`, 499 iddia) koşunun ağsız
yeniden oynatılmasını sağlar (`--web-cache-mode replay`). Önbelleğin kayıt ve
yeniden oynatma davranışı birim testleriyle doğrulandı. 400 iddialık tam yeniden
oynatma bu oturumda tamamlanmadı: GPU başka bir koşuyla paylaşılıyordu.

## 5. Yapılamayanlar

- **MiDe22 genişletmesi:** kamuya açık sürüm yalnız Tweet kimliği içeriyor.
  Metinleri çekmek X API erişimi ve lisans/etik protokolü gerektiriyor.
- **D1b-4 insan onayı:** sınıflandırmayı bir dil modeli yaptı. Bir ekip üyesinin
  19 iddiayı elle onaylaması gerekiyor.
- **K-6 checkpoint'i:** diskte yok. K-6 kararı etkilemediği için koşular onsuz yapıldı.
  Yeniden eğitilen bir model eskisinin aynısı olmayacağı için yeniden eğitilmedi.
- **Canlı veritabanı:** PostgreSQL bu ortamda yok. `fast_populate_db.py`
  güncellendi ama çalıştırılmadı. Sunucu kurulurken veritabanı v3'ten yeniden
  doldurulmalı.

## 6. Önerilen sonraki adımlar

1. Yanlış iddia tespiti için çürütücü kanıt kaynağı ekleyin. Resmi açıklamalar,
   kurum verileri ve iddiadan önce yayınlanmış haberler kullanılabilir. Teyit
   kararları kullanılmamalı.
2. NLI'yi "haber iddiayı aktarıyor" ile "haber iddiayı doğruluyor" ayrımı için
   değerlendirin. Örneğin aktarım kalıplarında ("iddia edildi", "paylaşıldı")
   desteği zayıflatan bir kural geliştirme kümesinde test edilebilir.
3. Değerlendirmeyi en az bir bağımsız Türkçe kaynakla ve nüanslı etiketlerle
   genişletin. Bu yapılmadan yayın iddiası çıkarmayın.
4. Web sayfalarını paralel indirin. İddia başına sürenin yaklaşık 5,5 sn'si ağda geçiyor.
