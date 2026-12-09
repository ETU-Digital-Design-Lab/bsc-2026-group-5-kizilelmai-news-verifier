"""Unit tests for D1b scripts: scripts/d1b_curve.py and scripts/evaluation/b2_dense.py."""
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location("d1b_curve", ROOT / "scripts" / "d1b_curve.py")
cv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cv)


def test_nearest_rank_is_label_free_and_inclusive():
    vals = sorted([0.1 * i for i in range(1, 11)])
    assert cv.nearest_rank(vals, 0.05) == vals[0]
    assert cv.nearest_rank(vals, 0.50) == vals[4]
    assert cv.nearest_rank(vals, 0.95) == vals[9]


def _claims(n=40):
    out = []
    for i in range(n):
        gold = "TRUE" if i % 2 else "FALSE"
        out.append({"id": str(i), "sim": i / n, "gold": gold, "sys": gold,
                    "abst": i % 5 == 0, "b2": "FALSE"})
    return out


def test_curve_partitions_every_claim_and_counts_answered():
    pts = cv.curve(_claims(), 10, 90, n_boot=50, seed=1)
    assert len(pts) == 81
    for p in pts:
        assert p["below"]["n_claims"] + p["above"]["n_claims"] == 40
        assert p["below"]["n_answered"] <= p["below"]["n_claims"]
    # Perfect system vs constant-FALSE B2: delta must be positive wherever both classes exist.
    mid = next(p for p in pts if p["percentile"] == 50)
    assert mid["below"]["delta_f1"] > 0


def test_b2_dense_copies_nn_record_label(tmp_path):
    sysf = tmp_path / "sys.csv"
    with sysf.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["claim_id", "gold_verdict"])
        w.writerows([["C1", "DOĞRU"], ["C2", "YALAN"]])
    corp = tmp_path / "corpus.csv"
    with corp.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label"])
        w.writerows([["10", "a", "1"], ["11", "b", "0"]])
    nn = tmp_path / "nn.json"
    nn.write_text(json.dumps({"neighbors": [
        {"claim_id": "C1", "record_id": "11", "cosine_similarity": 0.9},
        {"claim_id": "C2", "record_id": "11", "cosine_similarity": 0.8}]}), encoding="utf-8")
    out = tmp_path / "out" / "b2d.csv"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluation" / "b2_dense.py"),
                    "--system", str(sysf), "--nn", str(nn), "--corpus", str(corp), "--out", str(out)],
                   check=True, capture_output=True)
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["b2_verdict"] for r in rows] == ["YALAN", "YALAN"]
    assert [r["b2_record_id"] for r in rows] == ["11", "11"]
