"""Number freeze for the paper (team note 5, section 6).

Every number that goes into the paper is listed here once: its value as it
will be written, where it goes, the output file it comes from, and the commit
that last changed that file. The script recomputes each value from its file
and fails if any differs, then writes ``docs/paper/rakamlar.md``.

Run before every paper revision:
    python -X utf8 scripts/paper/freeze_numbers.py          # check + write
    python -X utf8 scripts/paper/freeze_numbers.py --check  # check only

To add a number: add one ``N(...)`` line. Never type a number into the paper
that is not in this list.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs/paper/rakamlar.md"


@lru_cache(maxsize=None)
def js(rel: str) -> Any:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def jget(rel: str, *path):
    value = js(rel)
    for key in path:
        value = value[key]
    return value


@lru_cache(maxsize=None)
def cache_counts(rel: str) -> dict:
    """Passage counts in a recorded web cache: Google News URLs, fact-checker hits, next-day hits."""
    from dateutil import parser as dp
    from src.ai_core.layers.k2_web_retrieval import is_fact_check_publisher

    def parse(s):
        if not s:
            return None
        try:
            d = dp.parse(str(s))
        except (ValueError, OverflowError):
            return None
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

    rows = [json.loads(line) for line in (ROOT / rel).open(encoding="utf-8")]
    passages = [(r, e) for r in rows for e in r["evidence"]]
    out = {"passages": len(passages),
           "google_news_url": sum("news.google.com" in (e.get("source_url") or "") for _, e in passages),
           "dogrula": sum(is_fact_check_publisher(e.get("publisher", ""), e.get("text", ""))
                          and "doğrula" in (e.get("publisher", "") + e.get("text", "")).lower()
                          for _, e in passages),
           "next_day": 0}
    for r, e in passages:
        claim, pub = parse(r["claim_date"]), parse(e.get("published_at"))
        if claim and pub:
            day_end = claim.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            out["next_day"] += day_end <= pub < claim + timedelta(days=1)
    return out


def with_evidence(rel_run: str) -> int:
    n = 0
    with (ROOT / rel_run / "responses.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            n += bool((json.loads(line)["response"].get("decision") or {}).get("evidence_signals"))
    return n


def b2_accuracy() -> float:
    with (ROOT / "results/d1b_v1/b2_dense_predictions.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return sum(r["b2_verdict"] == r["gold_verdict"] for r in rows) / len(rows)


@dataclass
class N:
    id: str
    text: str            # exactly as written in the paper (Turkish decimal comma)
    where: str           # paper section / table
    source: str          # repo-relative output file
    compute: Callable[[], Any]
    fmt: Callable[[Any], str]


def pct(digits=1):
    return lambda x: f"%{100 * x:.{digits}f}".replace(".", ",")


def dec(digits=2):
    return lambda x: f"{x:.{digits}f}".replace(".", ",")


def thousands(x):
    return f"{int(x):,}".replace(",", ".")


def ci(digits=2):
    return lambda x: f"[{x[0]:.{digits}f}; {x[1]:.{digits}f}]".replace(".", ",")


def integer(x):
    return str(int(x))


V17 = "results/facturk_full_v17/metrics.json"
E2V2 = "results/leakage_audit_e2/v2/leakage_audit.json"
E2V3 = "results/leakage_audit_e2/v3_d3test/leakage_audit.json"
V2SRC = "results/leakage_audit_v2/v17_answer_sources.json"
E1 = "results/e1_dataset_audit/e1_summary.json"
V3 = "data/corpus_snapshots/news_only_20261210_v3/snapshot_report.json"
D3DEV = "results/d3_dev/selection/policy.json"
KDEV = "results/e34_dev/selection/e4_selection.json"
CMP = "results/e34_test/e4_test_comparison.json"
BOOT = "results/e34_test/bootstrap_ci.json"
E5T2 = "results/e5_test/analysis/e5_test2_comparison.json"
E5FR = "results/e5_test/analysis/e5_frozen_comparison.json"
ANN = "docs/annotation/2026-12-12_e4_14_hata_karsilastirma.json"
CDEV = "results/d3_dev/web_cache_single.jsonl"
CTEST = "results/d3_test/web_cache_single.jsonl"

NUMBERS = [
    # --- Sızıntılı arşiv koşusu (v17): yalnız sızıntının büyüklüğünü göstermek için
    N("v17_coverage", "%46,0", "Giriş; Tablo 1 (v17, geçersiz)", V17,
      lambda: jget(V17, "point_estimates", "coverage"), pct()),
    N("v17_accuracy", "%70,9", "Giriş; Tablo 1 (v17, geçersiz)", V17,
      lambda: jget(V17, "point_estimates", "answered_only", "accuracy"), pct()),
    N("v17_answered", "230", "Tablo 1", V17, lambda: jget(V17, "counts", "answered"), integer),
    N("v17_src_web", "133", "Tablo 2 (v17 cevap kaynakları)", V2SRC,
      lambda: jget(V2SRC, "by_group", "web", "answered"), integer),
    N("v17_src_fc", "77", "Tablo 2 (v17 cevap kaynakları)", V2SRC,
      lambda: jget(V2SRC, "by_group", "fact_check_archive", "answered"), integer),
    N("v17_src_fc_acc", "%80,5", "Tablo 2 (v17 cevap kaynakları)", V2SRC,
      lambda: jget(V2SRC, "by_group", "fact_check_archive", "accuracy"), pct()),
    # --- Kanal 1: teyit arşivi kayıtları
    N("k1_fc_records", "3.399", "Tablo 3, kanal 1", E2V2,
      lambda: jget(E2V2, "a_verdict_records", "flagged_by_group", "fact_check_archive"), thousands),
    N("k1_nearest_fc", "228", "Tablo 3, kanal 1", E2V2,
      lambda: jget(E2V2, "b_label_publisher", "nearest_record_semantic", "fact_check_archive", "claims"), integer),
    N("k1_nearest_fc_agree", "%74,1", "Tablo 3, kanal 1", E2V2,
      lambda: jget(E2V2, "b_label_publisher", "nearest_record_semantic", "fact_check_archive", "label_agreement"), pct()),
    N("k1_cos090", "42", "Tablo 3, kanal 1", E2V2,
      lambda: jget(E2V2, "b_label_publisher", "nearest_record_semantic", "fact_check_archive", "claims_sim_ge_0.9"), integer),
    N("k1_lexical_copies_v2", "31", "Tablo 3, kanal 1", E2V2,
      lambda: jget(E2V2, "a_verdict_records", "claims_with_lexical_copy_ge_0.6"), integer),
    N("k1_lexical_copies_v3", "0", "Tablo 3, kanal 1 (düzeltme sonrası)", E2V3,
      lambda: jget(E2V3, "a_verdict_records", "claims_with_lexical_copy_ge_0.6"), integer),
    # --- Kanal 2: etiket = yayıncı
    N("k2_v_v2", "0,91", "Tablo 3, kanal 2", E2V2,
      lambda: jget(E2V2, "b_label_publisher", "cramers_v_group_label"), dec()),
    N("k2_v_v3", "0,001", "Tablo 3, kanal 2 (düzeltme sonrası)", E2V3,
      lambda: jget(E2V3, "b_label_publisher", "cramers_v_group_label"), dec(3)),
    N("e1_v", "1,00", "Bölüm: veri kümesi denetimi", E1,
      lambda: jget(E1, "isakulaksiz", "cramers_v_resource_status"), dec()),
    N("e1_publisher_acc", "%98,4", "Bölüm: veri kümesi denetimi", E1,
      lambda: jget(E1, "isakulaksiz", "text_only_cv_predict_publisher", "accuracy"), pct()),
    N("e1_label_acc", "%94,8", "Bölüm: veri kümesi denetimi", E1,
      lambda: jget(E1, "isakulaksiz", "text_only_cv_predict_status", "accuracy"), pct()),
    N("b2_dense_acc", "%63,6", "Tablo: etiket yayan taban", "results/d1b_v1/b2_dense_predictions.csv",
      b2_accuracy, pct()),
    # --- Kanal 3: iddia tarihinden sonraki web kanıtı (v17)
    N("k3_after_answered", "48", "Tablo 3, kanal 3", E2V2,
      lambda: jget(E2V2, "c_post_claim_evidence", "answered", "published_after_claim_date"), integer),
    N("k3_dated_answered", "130", "Tablo 3, kanal 3", E2V2,
      lambda: jget(E2V2, "c_post_claim_evidence", "answered", "dated"), integer),
    # --- Kanal 4: kara liste hiç çalışmadı (Google News URL'leri), Doğrula başlıkları
    N("k4_gnews_dev", "737", "Tablo 3, kanal 4 (737/737)", CDEV, lambda: cache_counts(CDEV)["google_news_url"], integer),
    N("k4_passages_dev", "737", "Tablo 3, kanal 4 (737/737)", CDEV, lambda: cache_counts(CDEV)["passages"], integer),
    N("k4_dogrula_dev", "36", "Tablo 3, kanal 4", CDEV, lambda: cache_counts(CDEV)["dogrula"], integer),
    N("k4_dogrula_test", "21", "Tablo 3, kanal 4", CTEST, lambda: cache_counts(CTEST)["dogrula"], integer),
    # --- Kanal 5: ertesi günün haberi
    N("k5_nextday_dev", "79", "Tablo 3, kanal 5", CDEV, lambda: cache_counts(CDEV)["next_day"], integer),
    N("k5_nextday_test", "43", "Tablo 3, kanal 5", CTEST, lambda: cache_counts(CTEST)["next_day"], integer),
    # --- Temiz korpus
    N("v3_records", "13.048", "Bölüm: düzeltmeler; kaynaklar", V3, lambda: jget(V3, "record_count"), thousands),
    N("v3_removed", "17.439", "Bölüm: düzeltmeler", V3, lambda: jget(V3, "removed_count"), thousands),
    # --- Dev: kanal 4 ve 5 kapatılınca
    N("dev_d3_answered", "68", "Olumlu sonuç paragrafı", D3DEV,
      lambda: jget(D3DEV, "development_point", "n_answered"), integer),
    N("dev_d3_acc", "%61,8", "Olumlu sonuç paragrafı", D3DEV,
      lambda: jget(D3DEV, "development_point", "accuracy"), pct()),
    N("dev_k_answered", "57", "Olumlu sonuç paragrafı", KDEV,
      lambda: jget(KDEV, "control", "point", "n_answered"), integer),
    N("dev_k_acc", "%71,9", "Olumlu sonuç paragrafı", KDEV,
      lambda: jget(KDEV, "control", "point", "accuracy"), pct()),
    # --- Test (donmuş 500): temiz sonuç satırı K, karşılaştırma D3
    N("test_d3_answered", "29", "Tablo 4 (temiz değerlendirme)", CMP, lambda: jget(CMP, "D3_recorded", "answered"), integer),
    N("test_d3_acc", "%62,1", "Tablo 4", CMP, lambda: jget(CMP, "D3_recorded", "accuracy"), pct()),
    N("test_k_answered", "23", "Tablo 4", CMP, lambda: jget(CMP, "K", "answered"), integer),
    N("test_k_coverage", "%4,6", "Tablo 4; sonuç", CMP, lambda: jget(CMP, "K", "coverage"), pct()),
    N("test_k_acc", "%69,6", "Tablo 4", CMP, lambda: jget(CMP, "K", "accuracy"), pct()),
    N("test_k_bacc", "0,62", "Tablo 4", BOOT, lambda: jget(BOOT, "K", "balanced_accuracy"), dec()),
    N("test_k_bacc_ci", "[0,42; 0,85]", "Tablo 4", BOOT, lambda: jget(BOOT, "K", "ci95"), ci()),
    N("test_k_false_caught", "3/8", "Tablo 4", CMP, lambda: jget(CMP, "K", "false_caught"), str),
    N("test_k_with_evidence", "60", "Bölüm: kapsama tavanı (E3 + iddia türü)", "results/e34_test/run_K/responses.jsonl",
      lambda: with_evidence("results/e34_test/run_K"), integer),
    N("test_d3_with_evidence", "71", "Ek: D3 (iki kanal açık)", "results/d3_test/run/responses.jsonl",
      lambda: with_evidence("results/d3_test/run"), integer),
    # --- E5 güvenilirlik adımı (asimetrik çekimserlik), test-2
    N("t2_dangerous_k", "15", "Bölüm: E5 (isteğe bağlı)", E5T2, lambda: jget(E5T2, "K", "dangerous_errors"), integer),
    N("t2_dangerous_e5", "8", "Bölüm: E5 (isteğe bağlı)", E5T2, lambda: jget(E5T2, "E5", "dangerous_errors"), integer),
    N("t2_mcnemar_p", "0,016", "Bölüm: E5 (isteğe bağlı)", E5T2,
      lambda: jget(E5T2, "mcnemar_dangerous_error", "p_exact"), dec(3)),
    N("frozen_e5_answered", "14", "Bölüm: E5 (isteğe bağlı)", E5FR, lambda: jget(E5FR, "E5", "answered"), integer),
    # --- Nitel sınıflandırma uyumu (bulgu değil; yalnız sınırlama)
    N("err14_kappa", "0,20", "Sınırlamalar", ANN, lambda: jget(ANN, "cohen_kappa"), dec()),
]


@lru_cache(maxsize=None)
def last_commit(rel: str) -> str:
    out = subprocess.run(["git", "log", "-1", "--format=%h", "--", rel], cwd=ROOT,
                         capture_output=True, text=True).stdout.strip()
    return out or "commit'lenmemiş"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="only check, do not write the markdown")
    args = parser.parse_args()

    ids = [n.id for n in NUMBERS]
    assert len(ids) == len(set(ids)), "duplicate ids"
    rows, bad = [], []
    for n in NUMBERS:
        try:
            got = n.fmt(n.compute())
        except Exception as exc:  # noqa: BLE001 - report every failure, not only the first
            got = f"HATA: {type(exc).__name__}: {exc}"
        ok = got == n.text
        if not ok:
            bad.append(f"{n.id}: paper says {n.text!r}, file gives {got!r}")
        rows.append((n, ok))

    if bad:
        print("MISMATCH\n" + "\n".join(bad))
        sys.exit(1)
    print(f"{len(rows)} numbers match their source files")
    if args.check:
        return

    lines = [
        "# Makale rakamları (dondurulmuş)",
        "",
        "Bu dosya `scripts/paper/freeze_numbers.py` tarafından üretilir; elle değiştirmeyin. Makaleye",
        "giren her sayı burada bir kez geçer. Betik her sayıyı kaynak dosyasından yeniden hesaplar ve",
        "biri tutmazsa durur. Commit, kaynak dosyayı en son değiştiren commit'tir.",
        "",
        "Kural: bu listede olmayan bir sayı makaleye yazılmaz. Yeni sayı önce betiğe eklenir.",
        "",
        "| Kimlik | Makaledeki yazım | Nerede | Kaynak dosya | Commit |",
        "|---|---|---|---|---|",
    ]
    for n, _ in rows:
        lines.append(f"| `{n.id}` | {n.text} | {n.where} | `{n.source}` | `{last_commit(n.source)}` |")
    lines.append("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
