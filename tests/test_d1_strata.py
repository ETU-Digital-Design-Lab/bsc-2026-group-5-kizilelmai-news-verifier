"""Unit tests for scripts/d1_strata.py (D1 near-copy stratification)."""
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "d1_strata.py"

spec = importlib.util.spec_from_file_location("d1_strata", SCRIPT)
d1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d1)


def test_norm_maps_repo_turkish_labels():
    # Repo artefacts use DOĞRU / YALAN; without this mapping macro_f1 is always 0.
    assert d1.norm("DOĞRU") == "TRUE"
    assert d1.norm("doğru") == "TRUE"
    assert d1.norm("YALAN") == "FALSE"
    assert d1.norm("TRUE") == "TRUE"
    assert d1.norm("YETERSİZ VERİ") not in ("TRUE", "FALSE")


def test_macro_f1_perfect_and_inverted():
    gold = ["TRUE", "FALSE", "TRUE", "FALSE"]
    assert d1.macro_f1(gold, gold) == pytest.approx(1.0)
    inv = ["FALSE", "TRUE", "FALSE", "TRUE"]
    assert d1.macro_f1(gold, inv) == pytest.approx(0.0)


def test_mcnemar_counts_and_continuity_correction():
    pairs = [(True, False)] * 10 + [(False, True)] * 2 + [(True, True)] * 5
    b, c, chi2, p = d1.mcnemar(pairs)
    assert (b, c) == (10, 2)
    assert chi2 == pytest.approx((abs(10 - 2) - 1) ** 2 / 12)
    assert 0 < p < 0.05
    assert d1.mcnemar([(True, True)]) == (0, 0, 0.0, 1.0)


def test_chi2_sf_matches_known_value():
    # P(chi2_1 > 3.841) ~= 0.05
    assert d1.chi2_sf_1df(3.841459) == pytest.approx(0.05, abs=1e-4)


def _write_inputs(tmp: Path, n: int = 30):
    sys_rows, b2_rows, nn = [], [], []
    for i in range(n):
        cid = "C%03d" % i
        gold = "DOĞRU" if i % 2 else "YALAN"
        sys_rows.append({"claim_id": cid, "gold_verdict": gold, "final_verdict": gold,
                         "abstained": "False"})
        b2_rows.append({"claim_id": cid, "b2_verdict": "YALAN"})
        nn.append({"claim_id": cid, "cosine_similarity": 0.80 + i * 0.005})
    for name, rows in (("sys.csv", sys_rows), ("b2.csv", b2_rows)):
        with open(tmp / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    (tmp / "nn.json").write_text(json.dumps({"neighbors": nn}), encoding="utf-8")


def _run(tmp: Path, *extra):
    out = tmp / "out.json"
    subprocess.run([sys.executable, str(SCRIPT), "--system", str(tmp / "sys.csv"),
                    "--b2", str(tmp / "b2.csv"), "--nn", str(tmp / "nn.json"),
                    "--out", str(out), *extra], check=True, capture_output=True)
    return json.loads(out.read_text(encoding="utf-8"))


def test_quantile_cuts_give_balanced_strata(tmp_path):
    _write_inputs(tmp_path)
    res = _run(tmp_path, "--quantiles", "1/3,2/3")
    assert [s["n_claims"] for s in res["strata"]] == [10, 10, 10]
    assert res["empty_strata"] == []
    assert "label-free" in res["cut_method"]
    # perfect system vs always-YALAN B2 on Turkish labels: F1 must be non-zero
    assert res["overall"]["paired_on_system_answered"]["macro_f1_system"] == pytest.approx(1.0)


def test_fixed_cuts_report_empty_stratum(tmp_path):
    _write_inputs(tmp_path)
    res = _run(tmp_path, "--cuts", "0.70,0.90")
    assert res["empty_strata"] == ["sim <= 0.7000"]
    assert sum(s["n_claims"] for s in res["strata"]) == 30
