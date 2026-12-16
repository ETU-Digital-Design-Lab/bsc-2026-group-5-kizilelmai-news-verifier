"""Claim-type analysis (team note 5, E5) on synthetic labels, before any human label exists.

The per-type numbers here are meaningless (labels are random); the test only
checks that the pipeline runs on the real result files and that totals add up
to the known run-level figures.
"""

import csv
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATS = ["görüntü", "atıf", "sayı", "mevzuat", "olay", "bilimsel", "diğer"]


def sheet(path: Path, labels: dict) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "iddia metni", "tür"])
        for cid, t in labels.items():
            w.writerow([cid, "x", t])


def test_synthetic_labels_reproduce_run_totals(tmp_path):
    with (ROOT / "data/external_benchmark/facturk_binary_500.csv").open(encoding="utf-8") as fh:
        ids = [r["benchmark_id"] for r in csv.DictReader(fh)]
    rng = random.Random(1)
    first = {i: rng.choice(CATS) for i in ids}
    second = {i: (t if rng.random() < 0.8 else rng.choice(CATS)) for i, t in first.items()}
    adjudicated = {i: first[i] for i in ids if first[i] != second[i]}
    sheet(tmp_path / "a.csv", first)
    sheet(tmp_path / "b.csv", {i: t.upper() for i, t in second.items()})  # case is ignored
    sheet(tmp_path / "adj.csv", adjudicated)
    (tmp_path / "cats.json").write_text(json.dumps({"status": "donmuş", "categories": CATS}), encoding="utf-8")

    out = tmp_path / "out"
    subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/annotation/claim_type_analysis.py"),
                    "--first", str(tmp_path / "a.csv"), "--second", str(tmp_path / "b.csv"),
                    "--adjudicated", str(tmp_path / "adj.csv"), "--categories", str(tmp_path / "cats.json"),
                    "--out", str(out)], check=True, capture_output=True)

    result = json.loads((out / "per_type.json").read_text(encoding="utf-8"))
    total = result["per_type"]["TOPLAM"]
    assert total["n"] == 500
    assert total["primary_has_evidence"]["k"] == 60          # run K, corrected pipeline
    assert total["secondary_coverage_K"]["k"] == 23
    assert total["descriptive_accuracy_K"]["correct"] == 16
    assert total["secondary_coverage_E5"]["k"] == 14
    assert total["b2_dense_v2_accuracy"] == 0.636
    assert sum(r["n"] for t, r in result["per_type"].items() if t != "TOPLAM") == 500
    agree = json.loads((out / "agreement.json").read_text(encoding="utf-8"))
    assert agree["n"] == 500 and 0 < agree["cohen_kappa"] < 1


def test_refuses_unfrozen_categories(tmp_path):
    (tmp_path / "cats.json").write_text(json.dumps({"status": "taslak", "categories": CATS}), encoding="utf-8")
    sheet(tmp_path / "a.csv", {"FACTURK-0001": "olay"})
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/annotation/claim_type_analysis.py"),
                           "--first", str(tmp_path / "a.csv"), "--second", str(tmp_path / "a.csv"),
                           "--categories", str(tmp_path / "cats.json"), "--out", str(tmp_path / "o")],
                          capture_output=True, text=True)
    assert proc.returncode != 0 and "frozen" in proc.stderr


def test_monte_carlo_when_cells_are_sparse():
    sys.path.insert(0, str(ROOT / "scripts/annotation"))
    from claim_type_analysis import chi_square
    sparse = chi_square([[1, 9], [0, 10], [6, 4]], resamples=5000)
    assert sparse["p_monte_carlo"] is not None and 0 < sparse["p_monte_carlo"] < 0.05
    dense = chi_square([[30, 70], [40, 60]])
    assert dense["p_monte_carlo"] is None
