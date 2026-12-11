"""E2: the three channels of scripts/audit/leakage_audit.py on a toy benchmark."""

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write(path: Path, rows: list) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_three_channels(tmp_path):
    claims = [{"benchmark_id": "C1", "claim": "Bakan yarın tüm okulların tatil edileceğini açıkladı",
               "gold_label": "0", "date_published": "2024-01-10"},
              {"benchmark_id": "C2", "claim": "Belediye yeni metro hattının temelini attı",
               "gold_label": "1", "date_published": "2024-02-01"}]
    corpus = [{"id": "1", "text": "Bakan yarın tüm okulların tatil edileceğini açıkladı iddiası yalan",
               "label": "0", "publisher": "teyit.org"},
              {"id": "2", "text": "Belediye yeni metro hattının temelini attı", "label": "1", "publisher": "Haber A"},
              {"id": "3", "text": "Hava durumu yarın yağmurlu olacak", "label": "1", "publisher": "Haber A"},
              {"id": "4", "text": "Ünlü oyuncu hakkında şok iddia", "label": "0", "publisher": "Tık Tuzağı"}]
    evidence = [{"claim_id": "C1", "evidence_date": "2024-01-12", "answered": "1"},
                {"claim_id": "C2", "evidence_date": "2024-01-20", "answered": "1"}]
    write(tmp_path / "claims.csv", claims)
    write(tmp_path / "corpus.csv", corpus)
    write(tmp_path / "evidence.csv", evidence)
    out = tmp_path / "out"
    subprocess.run([sys.executable, str(ROOT / "scripts/audit/leakage_audit.py"),
                    "--claims", str(tmp_path / "claims.csv"), "--corpus", str(tmp_path / "corpus.csv"),
                    "--evidence", str(tmp_path / "evidence.csv"), "--out", str(out)],
                   check=True, capture_output=True)
    summary = json.loads((out / "leakage_audit.json").read_text(encoding="utf-8"))
    a = summary["a_verdict_records"]
    assert a["flagged_records"] == 1 and a["flagged_by_group"] == {"teyit.org": 1}
    assert a["claims_with_lexical_copy_ge_0.6"] == 2 and a["lexical_copy_label_agreement"] == 1.0
    assert summary["b_label_publisher"]["cramers_v_publisher_label"] == 1.0
    assert summary["c_post_claim_evidence"]["all"]["published_after_claim_date"] == 1
