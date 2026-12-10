"""Unit tests for scripts/d1b5_selection.py (D1b-5 selection check)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("d1b5", ROOT / "scripts" / "d1b5_selection.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_random_selection_is_not_significant():
    correct = [i % 2 == 0 for i in range(100)]
    answered = [i % 3 == 0 for i in range(100)]   # unrelated to correctness
    r = m.permutation_test(correct, answered)
    assert r["p_two_sided"] > 0.2


def test_adversarial_selection_is_significant():
    correct = [i < 50 for i in range(100)]
    answered = [i >= 60 for i in range(100)]      # picks only baseline errors
    r = m.permutation_test(correct, answered)
    assert r["acc_answered_observed"] == 0.0
    assert r["p_two_sided"] < 0.001


def test_expected_is_stratum_accuracy_and_deterministic():
    correct = [i % 4 == 0 for i in range(40)]
    answered = [i < 10 for i in range(40)]
    r1 = m.permutation_test(correct, answered)
    r2 = m.permutation_test(correct, answered)
    assert r1 == r2
    assert r1["acc_stratum_expected"] == 0.25
    assert abs(r1["null_mean"] - 0.25) < 0.02


def test_degenerate_returns_none():
    assert m.permutation_test([True, False], [False, False]) is None
    assert m.permutation_test([True, False], [True, True]) is None


def test_holm():
    assert m.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
