"""The D3 development set must stay disjoint from the frozen 500-claim test set."""

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "data" / "external_benchmark" / "facturk_dev_1000.csv"
TEST = ROOT / "data" / "external_benchmark" / "facturk_binary_500.csv"
MANIFEST = ROOT / "data" / "external_benchmark" / "facturk_dev_1000_manifest.json"


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", str(text).casefold()).strip()


def test_dev_set_size_and_labels():
    dev = pd.read_csv(DEV)
    assert len(dev) == 1000
    assert set(dev["gold_label"]) == {0, 1}
    assert dev["benchmark_id"].is_unique
    assert dev["source_claim_cluster"].is_unique


def test_dev_set_disjoint_from_test_set():
    dev = pd.read_csv(DEV)
    test = pd.read_csv(TEST)
    assert not set(dev["source_report_id"]) & set(test["source_report_id"])
    assert not set(dev["source_claim_cluster"]) & set(test["source_claim_cluster"])
    assert not {_norm(c) for c in dev["claim"]} & {_norm(c) for c in test["claim"]}


def test_manifest_records_zero_overlap():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert all(v == 0 for v in manifest["overlap_with_test"].values())
    assert manifest["source_sha256"].startswith("9e488625")
