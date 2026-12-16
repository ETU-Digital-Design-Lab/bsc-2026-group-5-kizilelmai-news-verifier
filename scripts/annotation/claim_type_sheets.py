"""Blind claim-type annotation sheets (team note 5, E5 claim-type labelling).

Writes sheets with exactly three columns: ``id;iddia metni;tür``. The sheet
carries nothing else: no gold label, no system verdict, no similarity score,
no evidence. The annotator sees only the claim sentence.

Sheets (semicolon separated, UTF-8 with BOM so Excel in a Turkish locale
opens them directly):

* ``pilot``: 30 claims drawn at random from the 1,000-claim development set.
  The pilot only tests whether the category list is enough. It is drawn from
  dev, not from the frozen 500, so that the category list is not tuned on the
  claims it will later be applied to.
* ``frozen``: all 500 frozen test claims, in a fixed shuffled order (so that
  annotators do not work in id order, which follows the source dataset).
* ``dev300``: 300 random development claims. Only if 500 claims prove too few
  (team note 5, section 3.5, note).

One file per annotator is written; the files are identical except for the
name, so that each annotator fills in their own copy.

Usage:
    python scripts/annotation/claim_type_sheets.py pilot --annotators A B
    python scripts/annotation/claim_type_sheets.py frozen --annotators A B
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "data/external_benchmark/facturk_binary_500.csv"
DEV = ROOT / "data/external_benchmark/facturk_dev_1000.csv"
OUT = ROOT / "docs/annotation/iddia_turu"

SEED = 20261216
HEADER = ["id", "iddia metni", "tür"]
SHEETS = {
    # name: (source file, sample size or None for all)
    "pilot": (DEV, 30),
    "frozen": (FROZEN, None),
    "dev300": (DEV, 300),
}


def read_claims(path: Path) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [(r["benchmark_id"], " ".join(r["claim"].split())) for r in csv.DictReader(fh)]


def build_rows(name: str) -> list[tuple[str, str]]:
    source, size = SHEETS[name]
    claims = read_claims(source)
    rng = random.Random(f"{SEED}-{name}")
    if name == "dev300":
        # Disjoint from the pilot claims, so the pilot does not count twice.
        pilot_ids = {cid for cid, _ in build_rows("pilot")}
        claims = [c for c in claims if c[0] not in pilot_ids]
    rows = rng.sample(claims, size) if size else claims[:]
    rng.shuffle(rows)
    return rows


def write_sheet(path: Path, rows: list[tuple[str, str]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh, delimiter=";")
        writer.writerow(HEADER)
        for cid, text in rows:
            writer.writerow([cid, text, ""])
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sheet", choices=sorted(SHEETS))
    parser.add_argument("--annotators", nargs="+", default=["etiketleyici1", "etiketleyici2"],
                        help="short names used in the file names; real names go in the JSON record")
    args = parser.parse_args()

    rows = build_rows(args.sheet)
    record = {
        "sheet": args.sheet,
        "source": SHEETS[args.sheet][0].relative_to(ROOT).as_posix(),
        "source_sha256": hashlib.sha256(SHEETS[args.sheet][0].read_bytes()).hexdigest(),
        "n": len(rows),
        "seed": f"{SEED}-{args.sheet}",
        "columns": HEADER,
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": {},
    }
    for who in args.annotators:
        path = OUT / f"{args.sheet}_{who}.csv"
        record["files"][path.name] = write_sheet(path, rows)
    (OUT / f"{args.sheet}_sheet_record.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
