# Depoda olmayan iki dosya (ekip notu 4 §3.4)

Durum: 11 Aralık 2026. Bu iki dosya olmadan üçüncü bir taraf v17'yi (sızıntılı arşiv koşusu)
birebir yeniden koşamaz. Temiz kurulumun koşuları (`results/clean_v3_*`, `results/d3_*`) bu iki
dosyaya bağlı değildir. Temiz koşular K-6 olmadan yapıldı (`--allow-missing-k6`);
`decision_model.pkl` motor tarafından hiç okunmaz.

| Dosya | Beklenen yol | Bilinen hash | Bugünkü durum |
|---|---|---|---|
| K-6 checkpoint (`kizilelma_classifier_v1`) | `src/ai_core/models/kizilelma_classifier_v1/` | `model.safetensors` sha256 `7db7c2556a91d5b4384551ae2173e6e0e48b9d87f2455b2e16e57a5248d85865` (442.499.040 bayt). Diğer dosyalar: `kizilelma_classifier_v1_checkpoint_manifest.json` | Bu makinede ve masaüstündeki ikinci depo kopyasında yok. Git geçmişinde hiç yok. |
| `decision_model.pkl` | `src/ai_core/engine/decision_model.pkl` (`scripts/data/train_classifier.py` üretir) | Kayıtlı hash yok | Bu makinede yok. Git geçmişinde hiç yok. Hiçbir koşu manifesti bu dosyanın hash'ini kaydetmemiş. |

## Aranan yerler

* Bu depo: `git log --all -- <yol>`. İki yol da hiç commit'lenmemiş.
* `C:\Users\sinan\` altında dosya adı taraması (6 düzey; `Desktop\bsc-2026-group-5-kizilelmai-news-verifier`
  kopyası dahil). Sonuç yok.
* Hugging Face önbelleği ve `.runtime/evaluation_models`. Yalnız e5, reranker ve NLI modelleri var.

## Yapılması gereken (dosyası olan ekip üyesi)

1. Dosyaları bulan kişi sha256 hesaplar. K-6 için hash yukarıdakiyle aynı olmalıdır; değilse bu
   checkpoint v17'nin checkpoint'i değildir.
2. Dosyalar Git LFS ile eklenir (`.gitattributes` zaten `*.safetensors` için LFS tanımlı;
   `*.pkl` için `git lfs track "*.pkl"` eklenir). LFS kotası yetmezse dosyalar ekibin Drive
   klasörüne konur.
3. Bu tabloya indirme adresi ve doğrulanmış hash yazılır.

`decision_model.pkl` bulunamazsa makalede şu cümle kullanılmalıdır: "v17 koşusu, depoya girmemiş
ve hash'i kaydedilmemiş bir karar modeli dosyasını yüklüyordu; dosya kayıp olduğu için v17
birebir yeniden koşulamaz. Koşunun yanıtlarında bu katmanın hiçbir hükmü değiştirmediği
görülmektedir (D2 kontrol koşusu, 482/500 aynı hüküm)."
