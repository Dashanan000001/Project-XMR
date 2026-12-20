"""Create an exclusive, portable SQLite snapshot without starting the application."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def backup(source: Path, target: Path):
    uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    sidecars = [Path(str(target) + suffix) for suffix in ("-wal", "-shm", "-journal")]
    if any(os.path.lexists(path) for path in sidecars):
        raise FileExistsError("Choose a fresh destination without SQLite sidecars")
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if not db.execute("SELECT fingerprint FROM account WHERE id=1").fetchone():
            raise ValueError("Missing account binding")
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        completed = False
        try:
            with closing(sqlite3.connect(target)) as copy:
                db.backup(copy)
                # Close as a self-contained snapshot, independent of source WAL files.
                copy.execute("PRAGMA journal_mode=DELETE")
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Backup integrity check failed")
                if copy.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Backup contains inconsistent references")
            completed = True
        finally:
            if not completed:
                target.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        backup(args.source, args.destination)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Backup failed. {exc}\n")
    print(f"Backup verified at {args.destination}")
