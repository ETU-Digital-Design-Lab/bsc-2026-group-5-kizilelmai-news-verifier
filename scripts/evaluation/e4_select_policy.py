#!/usr/bin/env python3
"""E4: control threshold and context-mismatch candidate, chosen offline on dev.

Implements docs/preregistration/2026-12-11_E3_E4_on_kayit.md, sections 2 and 4.
Input: a development run made with the open policy, whose responses.jsonl
carry per-passage signals. Passage texts come from the web caches and the
corpus. Rows of runs made before E4 have no ``context_conflicts`` /
``critical_mismatch``; they are computed here with the engine's own code
(``src.shared.context_mismatch`` and ``TextAnalysisMixin.akilli_fark_analizi``).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))
csv.field_size_limit(10**9)

from d3_select_policy import MIN_ANSWERED, OPEN, metrics, rel, sha256  # noqa: E402
from src.ai_core.engine.text_heuristics import split_numbers_letters  # noqa: E402
from src.ai_core.layers.k5_decision import make_evidence_decision  # noqa: E402
from src.shared.context_mismatch import conflicts  # noqa: E402

CONTROL_VARIANT = {"strip_claim_framing": False, "attribution_guard": True}
FIELD_SETS = [("ZAMAN",), ("YER",), ("SAYI",), ("KISI",), ("ZAMAN", "YER", "SAYI", "KISI"), ("KRITIK",)]
MODES = ["neutral", "contradiction"]
ADOPTION_MARGIN = 0.02
CRITICAL = {"SAYI", "ZAMAN AŞIMI", "YER", "KİŞİ", "KRİTİK UNVAN", "KİŞİ/YER/UNVAN"}


def candidate_policy(fields: tuple, mode: str) -> dict:
    if fields == ("KRITIK",):
        return {"critical_mismatch_mode": mode}
    return {"context_mismatch_fields": list(fields), "context_mismatch_mode": mode}


def load_texts(caches: list, corpus: Path) -> dict:
    texts = {}
    for cache in caches:
        with cache.open(encoding="utf-8") as handle:
            for line in handle:
                for item in json.loads(line)["evidence"]:
                    texts[str(item["id"])] = item["text"]
    with corpus.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            texts[str(row["id"])] = row["text"]
    return texts


def critical_probe(models: Path):
    from sentence_transformers import SentenceTransformer
    from src.ai_core.engine.text_heuristics import TextAnalysisMixin

    class Probe(TextAnalysisMixin):
        pass

    probe = Probe()
    probe.search_model = SentenceTransformer(json.loads(models.read_text(encoding="utf-8"))["embedding"]["path"])
    return probe


def load_rows(run_dir: Path, claims: dict, texts: dict, models: Path) -> tuple:
    rows, missing, probe = [], 0, None
    with (run_dir / "responses.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            entry = json.loads(line)
            claim = claims[entry["claim_id"]]
            query = split_numbers_letters(claim["claim"])  # the text the engine works with
            signals = []
            for signal in (entry["response"].get("decision") or {}).get("evidence_signals") or []:
                signal = dict(signal)
                text = texts.get(str(signal["source_id"]))
                if text is None:
                    missing += 1
                    text = ""
                if "context_conflicts" not in signal:
                    signal["context_conflicts"] = sorted(conflicts(query, text)) if text else []
                if "critical_mismatch" not in signal:
                    probe = probe or critical_probe(models)
                    signal["critical_mismatch"] = bool(text) and probe.akilli_fark_analizi(query, text)[3] in CRITICAL
                signals.append(signal)
            rows.append({"claim_id": entry["claim_id"], "gold": int(claim["gold_label"]), "signals": signals})
    return rows, missing


def curve(rows: list, extra: dict) -> list:
    decided = []
    for row in rows:
        if not row["signals"]:
            continue
        signals = [dict(s, nli_probs=s["nli_probs_raw"]) for s in row["signals"]]
        decision = make_evidence_decision(signals, policy={**OPEN, **CONTROL_VARIANT, **extra})
        if decision["status"] in {"ONAY", "RED"}:
            decided.append((float(decision["evidence"]["top_sig_rerank"]), row["gold"],
                            1 if decision["status"] == "ONAY" else 0))
    decided.sort(key=lambda x: -x[0])
    points, out = [], []
    for i, (score, gold, pred) in enumerate(decided):
        points.append((gold, pred))
        if i + 1 < len(decided) and decided[i + 1][0] == score:
            continue
        out.append({"tau": score, "coverage": len(points) / len(rows), **metrics(points)})
    return out


def best(points: list):
    eligible = [p for p in points if p["n_answered"] >= MIN_ANSWERED]
    return max(eligible, key=lambda p: (p["balanced_accuracy"], p["n_answered"])) if eligible else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--claims", type=Path, default=ROOT / "data/external_benchmark/facturk_dev_1000.csv")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--web-cache", type=Path, action="append", required=True)
    parser.add_argument("--corpus", type=Path, default=ROOT / "data/corpus_snapshots/news_only_20261210_v3/corpus.csv")
    parser.add_argument("--models", type=Path, default=ROOT / ".runtime/evaluation_models/models.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    with args.claims.open(encoding="utf-8-sig", newline="") as handle:
        claims = {r["benchmark_id"]: r for r in csv.DictReader(handle)}
    rows, missing = load_rows(args.run, claims, load_texts(args.web_cache, args.corpus), args.models)
    if len(rows) != len(claims):
        raise SystemExit(f"{len(rows)} responses for {len(claims)} claims")
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "row_features.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps({"claim_id": row["claim_id"], "signals": [
                {"source_id": s["source_id"], "context_conflicts": s["context_conflicts"],
                 "critical_mismatch": s["critical_mismatch"]} for s in row["signals"]]}, ensure_ascii=False) + "\n")

    control_points = curve(rows, {})
    control = best(control_points)
    candidates = []
    with (args.out / "risk_coverage_curves.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["candidate", "tau", "coverage", "n_answered", "accuracy", "balanced_accuracy",
                         "macro_f1", "recall_false", "recall_true"])
        for label, extra, points in [("K", {}, control_points)] + [
                (f"{'+'.join(f)}|{m}", candidate_policy(f, m), None) for f in FIELD_SETS for m in MODES]:
            points = points if points is not None else curve(rows, extra)
            for p in points:
                writer.writerow([label] + [round(p[k], 6) for k in
                                           ("tau", "coverage", "n_answered", "accuracy", "balanced_accuracy",
                                            "macro_f1", "recall_false", "recall_true")])
            if label != "K":
                fields = label.split("|")[0].split("+")
                candidates.append({"candidate": label, "policy_extra": extra, "best": best(points),
                                   "n_fields": len(fields), "mode": label.split("|")[1],
                                   "n_with_direction": points[-1]["n_answered"] if points else 0})

    eligible = [c for c in candidates if c["best"]]
    chosen = max(eligible, key=lambda c: (c["best"]["balanced_accuracy"], -c["n_fields"],
                                          c["mode"] == "neutral", c["best"]["n_answered"])) if eligible else None
    adopted = bool(chosen and control and
                   chosen["best"]["balanced_accuracy"] >= control["balanced_accuracy"] + ADOPTION_MARGIN)
    n_rows = sum(len(r["signals"]) for r in rows)
    flagged = {f: sum(f in s["context_conflicts"] for r in rows for s in r["signals"]) for f in
               ("ZAMAN", "YER", "SAYI", "KISI")}
    flagged["KRITIK"] = sum(bool(s["critical_mismatch"]) for r in rows for s in r["signals"])
    summary = {
        "protocol": "docs/preregistration/2026-12-11_E3_E4_on_kayit.md",
        "run": rel(args.run), "claims_sha256": sha256(args.claims),
        "passages": n_rows, "passages_without_text": missing, "passages_flagged": flagged,
        "control": {"variant": CONTROL_VARIANT, "point": control},
        "candidates": candidates, "chosen": chosen, "adoption_margin": ADOPTION_MARGIN, "adopted": adopted,
    }
    (args.out / "e4_selection.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    base_doc = {"selection_split": "held_out_development", "selection_file": rel(args.out / "e4_selection.json"),
                "web_multi_query": False}
    (args.out / "policy_K.json").write_text(json.dumps({**base_doc, "development_point": control, "policy": {
        **OPEN, **CONTROL_VARIANT, "min_top_rerank": control["tau"]}}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    if adopted:
        (args.out / "policy_E4.json").write_text(json.dumps({**base_doc, "development_point": chosen["best"],
                                                             "policy": {**OPEN, **CONTROL_VARIANT,
                                                                        **chosen["policy_extra"],
                                                                        "min_top_rerank": chosen["best"]["tau"]}},
                                                            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"passages {n_rows}, without text {missing}, flagged {flagged}")
    print(f"K: n={control['n_answered']} bal={control['balanced_accuracy']:.3f} acc={control['accuracy']:.3f} "
          f"tau={control['tau']:.4f}")
    for c in candidates:
        b = c["best"] or {}
        print(f"{c['candidate']:<34} directed={c['n_with_direction']:>4} n={b.get('n_answered', 0):>4} "
              f"bal={b.get('balanced_accuracy', 0):.3f} acc={b.get('accuracy', 0):.3f} "
              f"rF={b.get('recall_false', 0):.3f} tau={b.get('tau', 0):.4f}")
    print("CHOSEN:", chosen and chosen["candidate"], "ADOPTED:", adopted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
