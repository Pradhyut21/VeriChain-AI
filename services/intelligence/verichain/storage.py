import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def serialize(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS decisions (
                    id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, prepared TEXT NOT NULL,
                    result TEXT, outcome TEXT
                );
            """)

    def save_document(self, doc):
        with self.connect() as db:
            db.execute("INSERT INTO documents VALUES (?,?)", (doc["id"], serialize(doc)))

    def documents(self, ids):
        with self.connect() as db:
            return [
                json.loads(row[0])
                if (
                    row := db.execute(
                        "SELECT body FROM documents WHERE id=?", (str(id_),)
                    ).fetchone()
                )
                else None
                for id_ in ids
            ]

    def prepared(self, id_):
        with self.connect() as db:
            row = db.execute(
                "SELECT fingerprint,prepared,result FROM decisions WHERE id=?", (id_,)
            ).fetchone()
            return (
                (row[0], json.loads(row[1]), json.loads(row[2]) if row[2] else None)
                if row
                else None
            )

    def reserve(self, id_, fingerprint, prepared):
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO decisions(id,fingerprint,prepared) VALUES (?,?,?)",
                (id_, fingerprint, serialize(prepared)),
            )
        return self.prepared(id_)

    def finish(self, id_, result):
        with self.connect() as db:
            db.execute(
                "UPDATE decisions SET result=? WHERE id=? AND result IS NULL",
                (serialize(result), id_),
            )
        return self.get(id_)

    def get(self, id_):
        with self.connect() as db:
            row = db.execute(
                "SELECT result,outcome FROM decisions WHERE id=? AND result IS NOT NULL", (id_,)
            ).fetchone()
        return (
            {**json.loads(row[0]), "outcome": json.loads(row[1]) if row[1] else None}
            if row
            else None
        )

    def list(self, limit=50, offset=0, status=None):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT result,outcome FROM decisions
                WHERE result IS NOT NULL
                  AND (? IS NULL OR json_extract(result, '$.receipt.decision') = ?)
                ORDER BY rowid DESC LIMIT ? OFFSET ?
                """,
                (status, status, limit, offset),
            ).fetchall()
        return [
            {**json.loads(result), "outcome": json.loads(outcome) if outcome else None}
            for result, outcome in rows
        ]

    def outcome(self, id_, outcome):
        with self.connect() as db:
            db.execute(
                "UPDATE decisions SET outcome=? WHERE id=? AND outcome IS NULL",
                (serialize(outcome), id_),
            )

    def observations(self):
        with self.connect() as db:
            return db.execute("""
                SELECT json_extract(result,'$.synthetic'),
                       json_extract(result,'$.receipt.decision'),
                       json_extract(result,'$.reliability.raw'), outcome
                FROM decisions WHERE result IS NOT NULL
            """).fetchall()
