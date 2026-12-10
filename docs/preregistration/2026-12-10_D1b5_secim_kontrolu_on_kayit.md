# D1b-5 ön kaydı: seçim kontrolü (analiz koşulmadan önce yazıldı)

Tarih: 10 Aralık 2026. Kaynak: ekip notu 3, bölüm 4.
Bu dosya, aşağıdaki analiz koşulmadan önce kendi commit'inde depoya girer.
Koşudan sonra bu dosyada değişiklik yapılmaz. Sapma olursa rapor ayrıca belirtir.

## Soru

Sistemin cevapladığı iddialar, B2'nin doğruluğu bakımından tabakanın rastgele bir
alt kümesinden farklı mı? Başka deyişle: sistem, tabanın zaten zayıf olduğu
iddiaları cevaplamayı mı seçiyor?

## Sabit girdiler (değişmez)

- Sistem: `results/facturk_full_v17/predictions.csv` (500 iddia, `abstained` sütunu).
- B2 (mevcut): `results/baselines_v1/b2_predictions.csv`.
- B2-dense: `results/d1b_v1/b2_dense_predictions.csv`.
- Tabakalayıcı: `results/facturk_full_v17/nearest_neighbors.json` (NN benzerliği, Koşu B).
- Dilimler: benzerlik dağılımının üçte birlik dilimleri, en yakın sıra yöntemi.
  Sınırlar Koşu B ile aynıdır: 0,8385 ve 0,8553 (`results/strata_v1/d1_strata_nn_tertile.json`).
  Betik sınırları yeniden hesaplar ve bu değerlerle aynı olduğunu doğrular.

## Yöntem

Her dilim s ve her taban B ∈ {B2, B2-dense} için:

- A_s: dilimde sistemin cevapladığı iddialar. k = |A_s|.
- Gözlenen değer: B'nin A_s üzerindeki doğruluğu.
- Boş dağılım: dilimden yerine koymadan, rastgele k iddia seçilir. B'nin bu alt kümedeki
  doğruluğu hesaplanır. 2000 tekrar.
- Tohum: 20260908. Her (dilim, taban) çifti için üreteç bu tohumla yeniden başlatılır.
- Beklenen değer E: B'nin dilimin tamamındaki doğruluğu (rastgele alt kümenin tam beklentisi).
- İki yönlü p-değeri: p = (1 + #{|d_i − E| ≥ |d_obs − E|}) / (2000 + 1).
  Karşılaştırma 1e-12 toleransla yapılır.
- Ek betimsel değerler: B'nin çekimser kalınan iddialardaki doğruluğu, boş dağılımın
  %2,5 ve %97,5 yüzdelikleri, d_obs − E farkı.

## Birincil analiz ve hipotez

- Birincil: mevcut B2, Koşu B, üç dilim (üç test).
- H0: Cevaplanan alt küme, B2 doğruluğu bakımından dilimin rastgele bir alt kümesinden ayırt edilemez.
- H1: Ayırt edilir (iki yönlü).
- İkincil: aynı üç test B2-dense ile.

## Değerlendirme ölçütü

- Her test için α = 0,05. Ham p-değerleri ve üç birincil test üzerinde Holm düzeltmeli
  p-değerleri birlikte raporlanır. Karar Holm düzeltmeli değere göre verilir.
- Hiçbir birincil test Holm sonrası anlamlı değilse: "cevaplanan alt küme, tabana karşı
  rastgele bir alt kümeden ayırt edilemiyor" yazılır.
- En az biri anlamlıysa: seçim etkisi o dilimde var demektir. Bu, sonuç bölümünde
  D1 bulgusuyla birlikte ve aynı ağırlıkla raporlanır. Yön de yazılır
  (cevaplananlarda B2 daha kötü mü, daha iyi mi).
- B2-dense sonucu B2 ile çelişirse bu da aynen yazılır.
- Sonuç ne çıkarsa çıksın yöntem ve ölçüt değiştirilmez.
