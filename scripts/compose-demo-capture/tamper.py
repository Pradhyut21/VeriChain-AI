"""Temporarily replace one payload in this disposable demo ledger."""
import json
import sqlite3
import sys
from pathlib import Path

db = Path("/data/core.sqlite")
backup = Path("/artifacts/tamper-backup.json")
assert db.is_file()

with sqlite3.connect(db) as connection:
    if sys.argv[1] == "alter":
        assert not backup.exists(), "Previous altered event must be restored first"
        event = connection.execute(
            "SELECT sequence, payload FROM events ORDER BY sequence LIMIT 1"
        ).fetchone()
        assert event, "A recorded decision is required"
        backup.write_text(json.dumps(event), encoding="utf-8")
        connection.execute("UPDATE events SET payload = '{}' WHERE sequence = ?", (event[0],))
    elif sys.argv[1] == "restore":
        sequence, original = json.loads(backup.read_text(encoding="utf-8"))
        connection.execute("UPDATE events SET payload = ? WHERE sequence = ?", (original, sequence))
    else:
        raise SystemExit("Use alter or restore.")
if sys.argv[1] == "restore":
    backup.unlink()
