<div align="center">
  <img src="frontend/public/logo.png" alt="KızılelmAI Logo" width="150" height="150">
  <h1>KızılelmAI - Gelişmiş Haber ve İddia Doğrulama Motoru</h1>
  <p><strong>Yapay Zeka Destekli, Çok Katmanlı ve Zamana Duyarlı Hibrit Fact-Checking (Doğrulama) Sistemi</strong></p>
  <p>
    <a href="https://github.com/ETU-Digital-Design-Lab/bsc-2026-group-5-kizilelmai-news-verifier"><img src="https://img.shields.io/badge/GitHub-Repository-blue?logo=github" alt="Repo"></a>
    <img src="https://img.shields.io/badge/Benchmark-FACTurk--500-success" alt="FACTurk">
    <img src="https://img.shields.io/badge/Durum-Arastirma_asamasinda-lightgrey" alt="Durum">
    <img src="https://img.shields.io/badge/Python-3.10+-informational" alt="Python">
    <img src="https://img.shields.io/badge/PyTorch-CUDA_Accelerated-red?logo=pytorch" alt="PyTorch">
  </p>
</div>

---

> **Araştırma durumu (2026-12-10): v5–v17 sonuçları geçersizdir.**
> Eski yerel korpus (`local_csv_20260913_v2`), FACTurk-500'ün türetildiği teyit
> kuruluşlarının 3.399 etiketli kararını içeriyordu. e5 benzerliği ≥ 0,90 olan
> 42 iddianın hepsinde en yakın kaydın etiketi altın etiketle aynıdır
> (`results/leakage_audit_v2/`). Bu yüzden v17'nin %70,87 / 0,7078 sonucu
> sızıntılıdır.
>
> Temiz, yalnız haber içeren korpusla (`news_only_20261210_v3`), ön kayıtlı
> değerlendirmenin sonuçları (400 test iddiası):
>
> | Kurulum | Kapsama | Cevaplanan | Doğruluk | Makro-F1 | YALAN recall |
> |---|:---:|:---:|:---:|:---:|:---:|
> | Temiz korpus, web yok | %0,0 | 0 | – | – | – |
> | Temiz korpus + tarihli web kanıtı | %7,25 | 29 | %75,9 | 0,607 | 2/8 |
> | v17 (sızıntılı, arşiv; aynı 400 iddia) | %46,5 | 186 | %69,9 | 0,698 | 59/77 |
>
> Web koşusunda cevaplanan iddia sayısı 30'un altında. Taban çizgilerine
> karşı hiçbir fark anlamlı değil. Sistem şu an yanlış iddiaları
> güvenilir biçimde tespit edemiyor. Ayrıntı:
> `docs/reports/2026-12-10_sizinti_giderme_ve_temiz_degerlendirme.md`.


## 📌 Proje Hakkında ve Amaç

**KızılelmAI**, internette ve sosyal medyada yayılan haber ve iddiaların **gerçek mi, yanıltıcı mı yoksa asılsız mı** olduğunu saniyeler içinde kanıtlarıyla analiz eden yapay zeka tabanlı bir doğrulama motorudur.

Sistem, yüzeysel anahtar kelime eşleşmelerinin ötesine geçerek; **vektörel ve anlamsal hibrit arama (Dense + Sparse RAG)**, **zamana duyarlı açık web getirimi (Temporal Web Retrieval)**, **derin yeniden sıralama (Cross-Encoder Re-Ranking)**, **kaynak otorite puanlaması** ve **doğal dil çıkarımı (NLI)** katmanlarını bir araya getiren 10 katmanlı bir akıl yürütme mimarisi kullanır.

### Temel Prensipler ve Değer Önerisi:
* **Seçici Tahmin ve Güvenilirlik (Selective Prediction):** Sistem her iddiaya körü körüne tahmin yürütmez. Bilinmeyen veya güvenilir birincil kanıtı bulunmayan iddialarda rastgele tahmin (halüsinasyon) üretmek yerine dürüstçe **çekimser kalır (Abstain / RET)**.
* **Zamansal Uçurumu Aşma (Temporal Gap Bridge):** Statik haber korpusunun (13.048 kayıt, ağırlıkla 2021 ve öncesi) kapsayamadığı güncel iddialarda (2022–2026), birincil haber kaynaklarını Google News RSS üzerinden anlık tarayan etik ve dinamik web getirim katmanı devrededir.
* **Sızıntı Denetimi:** Teyit kuruluşlarının kararları kanıt olarak kullanılmaz. Yerel korpusta (`src/shared/evidence_filter.py`), web getiriminde (kara liste ve teyit alıntısı filtresi) ve otorite tablosunda dışlanırlar. Web kanıtı yalnız iddia tarihine kadar yayınlanmış, tarihi okunabilen haberlerden gelir. Denetim: `scripts/audit/full_leakage_audit.py`.
* **Dondurulmuş Yerel Korpus Güvencesi:** Yerel korpus (`news_only_20261210_v3`, 13.048 satır) hash'lidir ve bayt bayt sabittir (`.gitattributes` satır sonu dönüşümünü engeller). Web kanıtı önbelleğe kaydedilir ve değerlendirme ağsız yeniden oynatılabilir.

---

## 🏗️ Çok Katmanlı Sistem Mimarisi

KızılelmAI'nin akıl yürütme hattı (reasoning pipeline) aşağıdaki veri akış şemasına sahiptir:

```mermaid
graph TD
    A["Kullanıcı Sorgusu / İddia Metni"] --> K1["Katman 1: Girdi & Niyet Normalizasyonu\n(Türkçe Karakter Düzeltme & Intent Analizi)"]
    K1 --> K7["Katman 7: Bağlam Hafızası\n(Context Buffer / Takip Soruları)"]
    K7 --> K2{"Katman 2: Hibrit Arama (RAG)"}
    
    K2 -->|"Dense: Cosine Similarity"| VDB[("multilingual-e5-large (1024d)\nPostgreSQL pgvector / RAM")]
    K2 -->|"Sparse: Kelime Frekansı"| BM["Rank-BM25-Okapi Arama"]
    
    VDB --> RRF["Reciprocal Rank Fusion\n(RRF k=60 Sabit Harmanlama)"]
    BM --> RRF
    
    RRF --> K3["Katman 3: Re-Ranking (The Sniper)\nBAAI/bge-reranker-v2-m3\n(Ham Olasılık Kalibrasyonu)"]
    
    K3 --> CHK{"Yerel Korpus Kanıtı\nYeterli mi?"}
    CHK -->|"Evet"| K8["Katman 8: Kaynak Otorite Ağırlıklandırması"]
    CHK -->|"Hayır (Nötr / Boş)"| K2W["Katman 2B: Dinamik Web Getirimi (K2-Web)\nGoogle News RSS + Trafilatura\n(Teyit Siteleri Kara Listeli)"]
    K2W --> K8
    
    K8 --> K9["Katman 9: Konsensüs & Çapraz Analiz\n(Top-3 Kaynak Uyum Tespiti)"]
    K9 --> K4["Katman 4: Mantıksal Çıkarım (NLI)\njoeddav/xlm-roberta-large-xnli\n[0: Çelişki, 1: Nötr, 2: Destek]"]
    
    K4 --> K5["Katman 5: Seçici Karar Motoru\n(Risk Skoru, Mantıksal & Zaman Filtreleri)"]
    K7 -.->|"Yardımcı Sinyal"| K6["Katman 6: Ön Sezgi Sınıflandırıcı\n(kizilelma_classifier_v1)"]
    
    K5 --> OUT["Kullanıcı Arayüzü & API\n(Hüküm, Güven %, Risk %, Kaynak Kanıtı)"]
    K6 -.->|"Raporlama"| OUT
```

### Katmanların Görev Dağılımı ve Modüler Mimari:

* **Çekirdek Motor (`engine.py`):** Modüler Mixin yapısı ile hafifletilmiştir:
  - [`text_heuristics.py`](file:///src/ai_core/engine/text_heuristics.py): `TextAnalysisMixin` (Normalizasyon, kelime çapası, tarih/sayı fark analizi).
  - [`knowledge_store.py`](file:///src/ai_core/engine/knowledge_store.py): `KnowledgeStoreMixin` (PostgreSQL ve yerel CSV senkronizasyonu).
  - [`response_generator.py`](file:///src/ai_core/engine/response_generator.py): `ResponseGeneratorMixin` (Yanıt formatlama ve kanal tespiti).
* **Katman 2B (Dinamik Web Getirimi - `k2_web_retrieval.py`):** Sosyal medya gürültüsünden ve teyit şablonlarından arındırılmış sorgularla birincil haber kaynaklarından gerçek zamanlı kanıt toplar.
* **Katman 3 (Yeniden Sıralama):** `BAAI/bge-reranker-v2-m3` Cross-Encoder modeliyle aday kanıtları hassas olarak sıralar.
* **Katman 4 (Doğal Dil Çıkarımı):** `joeddav/xlm-roberta-large-xnli` modeli üzerinden iddia ve kanıt metni arasındaki mantıksal ilişkiyi (Destek/Çelişki/Nötr) doğrular.
* **Katman 5 (Seçici Karar & Eşik Motoru):** Yetersiz kanıtta çekimser kalarak yanlış tahmin üretmez; güçlü kanıt varlığında **ONAY (Doğru)** veya **RED (Yalan)** kararı verir.

---

## 🔬 Değerlendirme Sonuçları ve Benchmark Karşılaştırması

### Güncel sonuç: D3 (2026-12-10, ön kayıtlı, donmuş 500 iddia)

Çekimserlik kuralı, aktarım koruması ve sorgu varyantları, test kümesiyle iddia kümesi ve
sözcük düzeyinde ayrık 1.000 iddialık FACTurk geliştirme kümesinde seçildi
(`data/external_benchmark/facturk_dev_1000.csv`). Seçim protokolü ve test ön kaydı:
`docs/preregistration/2026-12-10_D3_gelistirme_protokolu.md`,
`docs/preregistration/2026-12-10_D3_test_on_kayit.md`. Test bir kez koşuldu.

| Kurulum | Kapsama | Cevaplanan | Doğruluk | Dengeli doğruluk [%95 GA] | Makro-F1 | YALAN recall | Artefakt |
|---|:---:|:---:|:---:|:---:|:---:|:---:|---|
| D3: temiz korpus + tarihli web + aktarım koruması | %5,8 | 29 / 500 | %62,1 | 0,566 [0,424; 0,714] | 0,542 | 3/12 | `results/d3_test/` |

Ön kayıtlı yorum: **sonuçsuz** (cevaplanan iddia sayısı 30'un altında) ve şanstan ayırt
edilemez. Temiz korpusta yeniden sıralayıcı puanı doğruluğu öngörmüyor: AUROC geliştirmede
0,43, testte 0,40. v17'deki öngörü gücü sızıntılı kayıtlardan geliyordu. Ayrıntı:
`docs/reports/2026-12-10_D3_ve_ekip_notlari_raporu.md`.

### Önceki temiz sonuç (2026-12-10, ön kayıtlı)

Ön kayıt: `docs/preregistration/2026-12-10_temiz_korpus_on_kayit.md`. Korpus: `news_only_20261210_v3`.
Bölme: 100 geliştirme / 400 test iddiası (`data/evaluation_splits/facturk_binary_500_v1/`).
K5 eşikleri yalnız geliştirme kümesinde seçildi.

| Kurulum | Kapsama | Cevaplanan | Doğruluk | Makro-F1 | DOĞRU recall | YALAN recall | Artefakt |
|---|:---:|:---:|:---:|:---:|:---:|:---:|---|
| Temiz korpus, web yok | %0,0 | 0 / 400 | – | – | – | – | `results/clean_v3_test/` |
| Temiz korpus + tarihli web | %7,25 | 29 / 400 | %75,9 | 0,607 | 20/21 | 2/8 | `results/clean_v3_web/test/` |
| B1: yalnız iddia metni (K-6), tam | %100 | 400 | %56,3 | 0,562 | 117/200 | 108/200 | `results/facturk_baseline_k6/` |

Sistemin cevapladığı 29 iddiada eşleştirilmiş karşılaştırma: sistem − B1 için ΔF1 = +0,09
[−0,23, +0,41], McNemar p = 0,18. Sistem − çoğunluk sınıfı için ΔF1 = +0,19 [−0,02, +0,37].
Hiçbir fark anlamlı değil. Ayrıntı: `docs/reports/2026-12-10_sizinti_giderme_ve_temiz_degerlendirme.md`.

### Arşiv: FACTurk-500 koşumları v5–v17 (sızıntılı korpus, geçersiz)

Aşağıdaki koşular `local_csv_20260913_v2` (veya öncesi) korpusuyla yapıldı. Bu korpus teyit
kuruluşlarının etiketli kararlarını içerdiği için sayılar performans kanıtı değildir.
Yalnız tarihsel kayıt olarak tutulur.

| Koşum | Açıklama | Cevaplanan İddia (Kapsama) | Çekimser (RET) | Doğru / Cevaplanan | Cevaplanan Doğruluk | Macro-F1 | Bootstrap %95 GA | Durum |
|:---:|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **v5** | Erken Temel Sistem (Baseline) | 266 / 500 (%53.2) | 234 (%46.8) | 147 / 266 | %55.26 | 0.5382 | [0.492, 0.612] | Arşiv |
| **v6** | K-4 Doğrulama Koşumu | 273 / 500 (%54.6) | 227 (%45.4) | 148 / 273 | %54.21 | 0.5275 | [0.483, 0.601] | Arşiv |
| **v7** | Büyük Model Geçiş Koşumu | 269 / 500 (%53.8) | 231 (%46.2) | 144 / 269 | %53.53 | 0.5074 | [0.475, 0.595] | Arşiv |
| **v8** | Yüksek Kapsama Zorlama | 402 / 500 (%80.4) | 98 (%19.6) | 228 / 402 | %56.72 | 0.5647 | [0.518, 0.615] | Arşiv |
| **v9** | Referans Yüksek Kapsam Koşumu | 403 / 500 (%80.6) | 97 (%19.4) | 229 / 403 | %56.82 | 0.5657 | [0.519, 0.616] | Arşiv |
| **v12** | Kapalı Korpus Temiz Sistem (Kapalı RAG) | 201 / 500 (%40.2) | 299 (%59.8) | 136 / 201 | %67.66 | 0.6750 | [0.6087, 0.7366] | Arşiv |
| **v13** | Zamana Duyarlı Hibrit Sistem | 258 / 500 (%51.6) | 242 (%48.4) | 168 / 258 | %65.12 | 0.6476 | [0.5909, 0.7085] | Arşiv |
| **v14** | Aday Sınırı 40 + Karar Modeli | 285 / 500 (%57.0) | 215 (%43.0) | 177 / 285 | %62.11 | 0.6197 | [0.5625, 0.6750] | Analiz Edildi |
| **v15** | Kesin Filtreli Yüksek Doğruluk Koşumu | 168 / 500 (%33.6) | 332 (%66.4) | 126 / 168 | **%75.00** | **0.7487** | [0.6818, 0.8132] | Maksimum Doğruluk |
| **v16** | Esnek Web Fallback Koşumu | 217 / 500 (%43.4) | 283 (%56.6) | 157 / 217 | **%72.35** | **0.7235** | [0.6620, 0.7793] | Yüksek Denge |
| **v17** | **Gelişmiş Varlık ve Framing Temizlemeli Sistem** | **230 / 500 (%46.0)** | **270 (%54.0)** | **163 / 230** | **%70.87** | **0.7078** | **[0.6490, 0.7668]** | Arşiv (sızıntılı) |

> **Not:** v17'nin 230 cevabının kaynağı: eski web katmanı 133 (doğruluk %66), teyit arşivi 77
> (%81), clickbait arşivi 7, doğrulanmış haber 6, MiDe22 5, teyit RSS 2
> (`results/leakage_audit_v2/v17_answer_sources.json`). Eski web katmanı teyit tarihinden 30 gün sonrasına kadar ve tarihsiz
> haberleri de alıyordu, yani teyit sonrası haberleri görebiliyordu. Etiket kopyalayan B2 taban
> çizgisi, benzerliğin yüksek olduğu iddialarda v17'yi geçiyordu (`results/d1b_v1/`).

### Sızıntı denetimi (E2): başka bir veri kümesinde kullanım

`scripts/audit/leakage_audit.py`, bir iddia kümesi ile bir kanıt korpusunu üç kanalda denetler:

* (a) korpusta teyit kararı ve iddianın yakın kopyası;
* (b) etiket–yayıncı bağı ve en yakın kaydın etiket uyumu;
* (c) iddia tarihinden sonra yayımlanmış kanıt.

Sütun adları parametredir. v2 korpusunda D3 raporundaki sızıntı tablosunu birebir üretir:

```bash
python scripts/audit/leakage_audit.py \
  --claims data/external_benchmark/facturk_binary_500.csv \
  --corpus data/corpus_snapshots/local_csv_20260913_v2/corpus.csv --group-col label_provenance \
  --nearest-neighbors results/facturk_full_v17/nearest_neighbors.json \
  --evidence results/facturk_full_v17/responses.jsonl --out results/leakage_audit_e2/v2
```

Yakın komşu dosyası yoksa `--embedding-model <yol>` ile model kendisi çalıştırılır. Başka veri
kümeleri için `--claim-col`, `--label-col`, `--publisher-col`, `--claim-date-col` verilir.

---

## 📁 Dizin ve Dosya Haritası

Projeye dahil olan araştırmacı ve geliştiricilerin aradıkları dosyalara kolayca ulaşabilmesi için yapı aşağıdaki şekilde organize edilmiştir:

```text
├── README.md                 # Ana tanıtım, mimari ve kılavuz (Bu dosya)
├── requirements.txt          # Python bağımlılıkları
├── docker-compose.yml        # PostgreSQL (pgvector), Redis, API ve Web servisleri
├── Dockerfile                # Backend konteynır tanımı
│
├── docs/                     # 📚 Dokümantasyon ve Akademik Raporlar
│   ├── README.md             # Dokümantasyon indeksi ve rapor listesi
│   ├── AUTHORITY_POLICY.md   # Kaynak güvenilirlik ve otorite politikası
│   ├── reports/              # Tarihli resmi teknik raporlar ve analizler
│   └── reproducibility/      # Checkpoint hash'leri ve model manifestoları
│
├── results/                  # 📊 Deney ve Değerlendirme Artefaktları
│   ├── README.md             # Tüm benchmark koşumlarının özet haritası
│   ├── d3_dev/               # D3 geliştirme koşuları, seçim eğrileri, eşdeğerlik kontrolü
│   ├── d3_test/              # Güncel: D3 tek test koşusu (donmuş 500), web önbelleği
│   ├── clean_v3_test/        # Temiz korpus, web yok (ön kayıtlı)
│   ├── clean_v3_web/         # Temiz korpus + tarihli web, web önbelleği
│   ├── leakage_audit_v2/     # Tüm korpus sızıntı denetimi
│   ├── facturk_full_v5..v17/ # Arşiv: sızıntılı korpusla koşular (geçersiz)
│   ├── facturk_ablation_v1/  # İzolasyon ve Ablasyon Deneyleri
│   ├── k4_fix_v1/            # K-4 NLI Matematiksel Doğrulama Raporu (Gate 1 & 2)
│   ├── selective_v1/         # Hata Taksonomisi ve Seçici Tahmin Analizi
│   └── latency_v1/           # GPU/CPU Donanım Seviyesi Gecikme Ölçümleri
│
├── data/                     # 💾 Veri Setleri ve Korpus
│   ├── corpus_snapshots/     # news_only_20261210_v3 (13.048 haber kaydı, güncel); v1/v2 arşiv
│   ├── external_benchmark/   # Bağımsız FACTurk-500 test seti
│   └── deprecated/           # Geri çekilen eski sentetik test setleri
│
├── src/                      # 💻 Kaynak Kodlar
│   ├── ai_core/              # Yapay Zeka Çekirdeği
│   │   ├── engine/           # 10 Katmanlı Akıl Yürütme Motoru (engine.py)
│   │   ├── models/           # Yerel yardımcı modeller (kizilelma_classifier_v1)
│   │   └── ingest/           # Veri hazırlama ve kazıyıcı modülleri
│   ├── backend/              # FastAPI Servisi, Router'lar ve Middleware
│   └── shared/               # Ortak veritabanı ve yardımcı fonksiyonlar
│
├── scripts/                  # 🛠️ Değerlendirme ve Denetim Betikleri
│   ├── audit/                # Veri seti ve etiketçi denetim araçları
│   ├── evaluation/           # Benchmark, ablasyon ve gecikme ölçüm betikleri
│   └── data/                 # Model ve korpus indirme araçları
│
└── tests/                    # 🧪 Birim ve Entegrasyon Testleri
```

---

## 🚀 Kurulum ve Çalıştırma

### Yöntem A: Doğrudan Python ile Çalıştırma (Geliştirici Modu)

1. **Gereksinimler:** Python 3.10+, CUDA destekli GPU (tercihen) veya modern çok çekirdekli CPU.
2. **Bağımlılıkları Yükleyin:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Motor Canlılık / Doğrulama Testi (Smoke Test):**
   ```bash
   python -c "from src.ai_core.engine.engine import KizilelmaEngine; e = KizilelmaEngine(); print(e.ask('Türkiye uzaya ilk astronotunu gönderdi.'))"
   ```
4. **FastAPI Backend Sunucusunu Başlatın:**
   ```bash
   python src/backend/app.py
   ```
   * Swagger Arayüzü: `http://127.0.0.1:5000/docs`

### Yöntem B: Docker ile Tek Komutla Kurulum

```bash
docker compose up --build -d
```
* **Kullanıcı Arayüzü:** `http://localhost`
* **API / Backend:** `http://localhost:5000/docs`

---

## 🛠️ Kullanılan Temel Modeller ve Kütüphaneler

| Görev | Model / Kütüphane | Yapılandırma / Rol |
|---|---|---|
| **Dense Retrieval** | `intfloat/multilingual-e5-large` | 1024 boyut, FP16, `query:` / `passage:` şablonu |
| **Sparse Retrieval** | `rank_bm25 (BM25Okapi)` | Kelime frekansı ve Türkçe morfolojik normalizasyon |
| **Re-Ranking** | `BAAI/bge-reranker-v2-m3` | Cross-Encoder, Sigmoid yumuşatma (`sig_rerank`) |
| **Mantıksal Çıkarım (NLI)** | `joeddav/xlm-roberta-large-xnli` | 3 sınıflı çıkarım (Çelişki, Nötr, Destek) |
| **Yardımcı Sınıflandırıcı** | `kizilelma_classifier_v1` | 12 katman BERT mimarisi (Danışman sinyal) |
| **Backend & Veritabanı** | FastAPI, PostgreSQL 16 (pgvector), Redis | Asenkron API, vektörel dizinleme ve önbellekleme |

---

## ⚖️ Lisans ve Akademik Atıf

Bu proje Erzurum Teknik Üniversitesi bünyesinde akademik araştırma ve geliştirme amacıyla üretilmiştir. Projenin değerlendirme metrikleri ve raporları bağımsız denetime açıktır.
