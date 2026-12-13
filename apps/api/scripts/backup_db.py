#!/usr/bin/env python3
"""Back up the MAGO SQLite database with the online backup API.

Stdlib only. Never copies the live file raw (WAL would be torn), never
overwrites anything: the destination must be a new file, and there is no
flag to change that. A backup tool that can destroy the previous backup is
how the only copy gets lost; pick a new timestamped name instead.

    python scripts/backup_db.py --out /app/data/backup-2026-12-12.sqlite3
    python scripts/backup_db.py --db /path/mago.sqlite3 --out /path/new.sqlite3

The result is a plain, UNENCRYPTED SQLite file containing transcripts.
Encrypt it yourself before it leaves the host (docs/RAILWAY_PROOF.md).
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path


def integrity(path: Path) -> str:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=os.environ.get("MAGO_DB_PATH", "/app/data/mago.sqlite3"))
    ap.add_argument("--out", required=True, help="new file; must not already exist")
    args = ap.parse_args()
    source, out = Path(args.db), Path(args.out)
    print("Trial warning: Railway trial volumes are deleted 30 days after "
          "credit expiration. This backup only counts once a copy exists "
          "off Railway, encrypted, and a restore has been tested.")
    if not source.is_file():
        print(f"refusing: database not found: {source}", file=sys.stderr)
        return 2
    if out.exists() or Path(str(out) + "-wal").exists():
        print(f"refusing: {out} already exists; choose a new name. "
              "This script never overwrites a backup.", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)  # consistent online snapshot, WAL included
    finally:
        dst.close()
        src.close()
    result = integrity(out)
    print(f"backup: {out} ({out.stat().st_size} bytes) integrity_check={result}")
    if result != "ok":
        print("backup FAILED integrity_check; do not rely on this file", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
