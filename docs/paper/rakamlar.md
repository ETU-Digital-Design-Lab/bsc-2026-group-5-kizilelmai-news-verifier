# Makale rakamları (dondurulmuş)

Bu dosya `scripts/paper/freeze_numbers.py` tarafından üretilir; elle değiştirmeyin. Makaleye
giren her sayı burada bir kez geçer. Betik her sayıyı kaynak dosyasından yeniden hesaplar ve
biri tutmazsa durur. Commit, kaynak dosyayı en son değiştiren commit'tir.

Kural: bu listede olmayan bir sayı makaleye yazılmaz. Yeni sayı önce betiğe eklenir.

| Kimlik | Makaledeki yazım | Nerede | Kaynak dosya | Commit |
|---|---|---|---|---|
| `v17_coverage` | %46,0 | Giriş; Tablo 1 (v17, geçersiz) | `results/facturk_full_v17/metrics.json` | `d4c74a7` |
| `v17_accuracy` | %70,9 | Giriş; Tablo 1 (v17, geçersiz) | `results/facturk_full_v17/metrics.json` | `d4c74a7` |
| `v17_answered` | 230 | Tablo 1 | `results/facturk_full_v17/metrics.json` | `d4c74a7` |
| `v17_src_web` | 133 | Tablo 2 (v17 cevap kaynakları) | `results/leakage_audit_v2/v17_answer_sources.json` | `07e7b7f` |
| `v17_src_fc` | 77 | Tablo 2 (v17 cevap kaynakları) | `results/leakage_audit_v2/v17_answer_sources.json` | `07e7b7f` |
| `v17_src_fc_acc` | %80,5 | Tablo 2 (v17 cevap kaynakları) | `results/leakage_audit_v2/v17_answer_sources.json` | `07e7b7f` |
| `k1_fc_records` | 3.399 | Tablo 3, kanal 1 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k1_nearest_fc` | 228 | Tablo 3, kanal 1 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k1_nearest_fc_agree` | %74,1 | Tablo 3, kanal 1 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k1_cos090` | 42 | Tablo 3, kanal 1 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k1_lexical_copies_v2` | 31 | Tablo 3, kanal 1 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k1_lexical_copies_v3` | 0 | Tablo 3, kanal 1 (düzeltme sonrası) | `results/leakage_audit_e2/v3_d3test/leakage_audit.json` | `f1aa73f` |
| `k2_v_v2` | 0,91 | Tablo 3, kanal 2 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k2_v_v3` | 0,001 | Tablo 3, kanal 2 (düzeltme sonrası) | `results/leakage_audit_e2/v3_d3test/leakage_audit.json` | `f1aa73f` |
| `e1_v` | 1,00 | Bölüm: veri kümesi denetimi | `results/e1_dataset_audit/e1_summary.json` | `643f540` |
| `e1_publisher_acc` | %98,4 | Bölüm: veri kümesi denetimi | `results/e1_dataset_audit/e1_summary.json` | `643f540` |
| `e1_label_acc` | %94,8 | Bölüm: veri kümesi denetimi | `results/e1_dataset_audit/e1_summary.json` | `643f540` |
| `b2_dense_acc` | %63,6 | Tablo: etiket yayan taban | `results/d1b_v1/b2_dense_predictions.csv` | `5d8b1b2` |
| `k3_after_answered` | 48 | Tablo 3, kanal 3 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k3_dated_answered` | 130 | Tablo 3, kanal 3 | `results/leakage_audit_e2/v2/leakage_audit.json` | `f1aa73f` |
| `k4_gnews_dev` | 737 | Tablo 3, kanal 4 (737/737) | `results/d3_dev/web_cache_single.jsonl` | `82b17c3` |
| `k4_passages_dev` | 737 | Tablo 3, kanal 4 (737/737) | `results/d3_dev/web_cache_single.jsonl` | `82b17c3` |
| `k4_dogrula_dev` | 36 | Tablo 3, kanal 4 | `results/d3_dev/web_cache_single.jsonl` | `82b17c3` |
| `k4_dogrula_test` | 21 | Tablo 3, kanal 4 | `results/d3_test/web_cache_single.jsonl` | `888c05f` |
| `k5_nextday_dev` | 79 | Tablo 3, kanal 5 | `results/d3_dev/web_cache_single.jsonl` | `82b17c3` |
| `k5_nextday_test` | 43 | Tablo 3, kanal 5 | `results/d3_test/web_cache_single.jsonl` | `888c05f` |
| `v3_records` | 13.048 | Bölüm: düzeltmeler; kaynaklar | `data/corpus_snapshots/news_only_20261210_v3/snapshot_report.json` | `d41a170` |
| `v3_removed` | 17.439 | Bölüm: düzeltmeler | `data/corpus_snapshots/news_only_20261210_v3/snapshot_report.json` | `d41a170` |
| `dev_d3_answered` | 68 | Olumlu sonuç paragrafı | `results/d3_dev/selection/policy.json` | `82b17c3` |
| `dev_d3_acc` | %61,8 | Olumlu sonuç paragrafı | `results/d3_dev/selection/policy.json` | `82b17c3` |
| `dev_k_answered` | 57 | Olumlu sonuç paragrafı | `results/e34_dev/selection/e4_selection.json` | `14e40ce` |
| `dev_k_acc` | %71,9 | Olumlu sonuç paragrafı | `results/e34_dev/selection/e4_selection.json` | `14e40ce` |
| `test_d3_answered` | 29 | Tablo 4 (temiz değerlendirme) | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_d3_acc` | %62,1 | Tablo 4 | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_k_answered` | 23 | Tablo 4 | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_k_coverage` | %4,6 | Tablo 4; sonuç | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_k_acc` | %69,6 | Tablo 4 | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_k_bacc` | 0,62 | Tablo 4 | `results/e34_test/bootstrap_ci.json` | `14e40ce` |
| `test_k_bacc_ci` | [0,42; 0,85] | Tablo 4 | `results/e34_test/bootstrap_ci.json` | `14e40ce` |
| `test_k_false_caught` | 3/8 | Tablo 4 | `results/e34_test/e4_test_comparison.json` | `14e40ce` |
| `test_k_with_evidence` | 60 | Bölüm: kapsama tavanı (E3 + iddia türü) | `results/e34_test/run_K/responses.jsonl` | `14e40ce` |
| `test_d3_with_evidence` | 71 | Ek: D3 (iki kanal açık) | `results/d3_test/run/responses.jsonl` | `888c05f` |
| `t2_dangerous_k` | 15 | Bölüm: E5 (isteğe bağlı) | `results/e5_test/analysis/e5_test2_comparison.json` | `7de0f1d` |
| `t2_dangerous_e5` | 8 | Bölüm: E5 (isteğe bağlı) | `results/e5_test/analysis/e5_test2_comparison.json` | `7de0f1d` |
| `t2_mcnemar_p` | 0,016 | Bölüm: E5 (isteğe bağlı) | `results/e5_test/analysis/e5_test2_comparison.json` | `7de0f1d` |
| `frozen_e5_answered` | 14 | Bölüm: E5 (isteğe bağlı) | `results/e5_test/analysis/e5_frozen_comparison.json` | `7de0f1d` |
| `err14_kappa` | 0,20 | Sınırlamalar | `docs/annotation/2026-12-12_e4_14_hata_karsilastirma.json` | `cde8edc` |
