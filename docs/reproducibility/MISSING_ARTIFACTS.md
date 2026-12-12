# Depoda olmayan iki dosya (ekip notu 4 §3.4)

Durum: 12 Aralık 2026. İki dosya da bulundu ama depoya eklenmedi. Ekibin kararıyla ekibin
OneDrive klasöründe duruyorlar. v17'yi (sızıntılı arşiv koşusu) yeniden koşmak isteyen kişi
dosyaları oradan alıp aşağıdaki beklenen yollara koyar. Her iki yol da `.gitignore` kapsamındadır
(`models/` ve `*.pkl`).

Temiz kurulumun koşuları (`results/clean_v3_*`, `results/d3_*`, `results/e34_*`) bu iki dosyaya
bağlı değildir. Temiz koşular K-6 olmadan yapıldı (`--allow-missing-k6`); `decision_model.pkl`
motor tarafından hiç okunmaz.

| Dosya | Beklenen yol | Hash | Durum |
|---|---|---|---|
| K-6 checkpoint (`kizilelma_classifier_v1`) | `src/ai_core/models/kizilelma_classifier_v1/` | Manifestle aynı (aşağıda) | Bulundu, doğrulandı |
| `decision_model.pkl` | `src/ai_core/engine/decision_model.pkl` (`scripts/data/train_classifier.py` üretir) | sha256 `974ca4589e37b3c5428bc233f372718d8775607340ff4c42787ad2419a145779` (316.967 bayt) | Bulundu, doğrulanamadı |

## Nerede bulundu

12 Aralık 2026'da, OneDrive geri dönüşüm kutusundaki `kizilelmAI` klasöründe (4 Aralık'ta
silinmiş) bulundu. Klasör geri yüklendi. Yollar, OneDrive kökü olan `Dosyalarım` altında:

* `kizilelmAI/src/ai_core/models/kizilelma_classifier_v1/`
* `kizilelmAI/src/ai_core/engine/decision_model.pkl`

17 Eylül'de silinmiş `kizilelmAI.7z` arşivi de aynı gün geri yüklendi; içi incelenmedi.

## K-6 doğrulaması

Dört dosyanın sha256'sı `kizilelma_classifier_v1_checkpoint_manifest.json` ile aynı:

| Dosya | sha256 |
|---|---|
| `config.json` | `ed96ea2786b180850f964d26e3c071b792ce3cd4ccf1d3b8026955f71feed4df` |
| `model.safetensors` (442.499.040 bayt) | `7db7c2556a91d5b4384551ae2173e6e0e48b9d87f2455b2e16e57a5248d85865` |
| `tokenizer.json` | `36c9681b1c49c34f83550432b4eb73b66609ab2895c6a2fdcf1f99adf3d2eb36` |
| `tokenizer_config.json` | `5c7e36e741163f505d90bf15e2b111ca3f967c14836eaf1e37d177efa29136a6` |

GitHub'daki `mervenatlgn/kizilelmAI` deposunda bulunan `kizilelma_model_v1/` klasörü farklı bir
modeldir. Config ve tokenizer hash'leri tutmuyor; v17'nin checkpoint'i değildir.

## `decision_model.pkl` neden doğrulanamıyor

Hiçbir koşu manifesti bu dosyanın hash'ini kaydetmemiş. Dosyanın değiştirilme zamanı 15 Eylül
2026, 11:45; v17 koşusu aynı gün 15:02'de yapıldı. Bu yüzden v17'nin yüklediği dosya olması
olasıdır, ama kanıtlanamaz. Yukarıdaki hash bundan sonraki koşular için referanstır.

Makalede şu cümle kullanılabilir: "v17 koşusunun yüklediği karar modeli dosyası depoya girmemişti
ve hash'i kaydedilmemişti. Koşu tarihinden önce değiştirilmiş bir kopyası bulundu, ancak koşunun
kullandığı dosya olduğu doğrulanamaz. Koşunun yanıtlarında bu katmanın hiçbir hükmü değiştirmediği
görülmektedir (D2 kontrol koşusu, 482/500 aynı hüküm)."

## Aranan yerler (11–12 Aralık)

* Bu depo: `git log --all -- <yol>`. İki yol da hiç commit'lenmemiş.
* `C:\Users\sinan\` altında dosya adı taraması (masaüstündeki ikinci depo kopyası dahil) ve
  Windows geri dönüşüm kutusu. Sonuç yok.
* Hugging Face önbelleği ve `.runtime/evaluation_models`. Yalnız e5, reranker ve NLI modelleri var.
* `mervenatlgn/kizilelmAI` (GitHub): 4 dal, 20 PR ref'i, 92 commit. Ağırlık yok; `.gitignore`
  `models/` ve `*.safetensors` dışlıyor.
* OneDrive geri dönüşüm kutusu: bulundu (yukarıda).
