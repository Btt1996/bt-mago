#!/usr/bin/env python3
"""Restore a MAGO backup into a NEW database file. Nothing is replaced.

Stdlib only. The destination must not exist and there is no overwrite flag:
this script never touches a live database, never deletes WAL/SHM sidecars
and never swaps files in place. Putting the restored copy into service is a
deliberate manual step with the API stopped (docs/RAILWAY_PROOF.md), so the
database it replaces still exists if the restore turns out to be wrong.

    python scripts/restore_db.py --backup backup-2026-12-12.sqlite3 \
        --out /app/data/mago-restored.sqlite3
"""
import argparse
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
    ap.add_argument("--backup", required=True)
    ap.add_argument("--out", required=True, help="new file; must not already exist")
    args = ap.parse_args()
    backup, out = Path(args.backup), Path(args.out)
    print("Trial warning: treat trial data as disposable; a restore is only "
          "proven once the app has read a known session back from it.")
    if not backup.is_file():
        print(f"refusing: backup not found: {backup}", file=sys.stderr)
        return 2
    if out.exists() or Path(str(out) + "-wal").exists() or Path(str(out) + "-shm").exists():
        print(f"refusing: {out} already exists; restore to a new name. "
              "This script never overwrites or replaces a database.",
              file=sys.stderr)
        return 2
    result = integrity(backup)
    if result != "ok":
        print(f"refusing: backup integrity_check={result}", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{backup}?mode=ro", uri=True, timeout=10)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    result = integrity(out)
    print(f"restored: {out} ({out.stat().st_size} bytes) integrity_check={result}")
    if result != "ok":
        print("restore FAILED integrity_check; do not put this file in service",
              file=sys.stderr)
        return 1
    print("Next, manual and with the API stopped: point MAGO_DB_PATH at this "
          "file (or rename files by hand, keeping the old database), start "
          "the API, check /readyz and read a known conversation back.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
