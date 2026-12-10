#!/usr/bin/env python3
"""Donmus korpusun v17 baytlarini geri kurar (SHA-256 fe3a2e3e...).

Orijinal dosyada kayit sonlari CRLF, tirnak icindeki satir sonlari LF idi.
Git bunlari LF'e normalize eder; core.autocrlf=true ile cikista hepsi CRLF olur.
Iki durumda da hash snapshot_report.json ile uyusmaz ve degerlendirme durur.
Bu betik tirnak durumunu izleyerek orijinal baytlari yeniden uretir ve dogrular.

  python scripts/data/restore_v17_corpus_bytes.py data/corpus_snapshots/local_csv_20260913_v2
"""
import hashlib
import json
import sys
from pathlib import Path

d = Path(sys.argv[1])
p = d / "corpus.csv"
want = json.loads((d / "snapshot_report.json").read_text(encoding="utf-8"))["corpus_sha256"]
b = p.read_bytes().replace(b"\r\n", b"\n")
out, q = bytearray(), False
for ch in b:
    if ch == 34:
        q = not q
    if ch == 10 and not q:
        out += b"\r\n"
    else:
        out.append(ch)
got = hashlib.sha256(bytes(out)).hexdigest()
if got != want:
    sys.exit("Geri kurulamadi: %s != %s" % (got, want))
p.write_bytes(bytes(out))
print("ok", got)
