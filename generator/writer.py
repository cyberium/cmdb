"""Stage 4, write side: the output database, created from the DDL and overwritten each run.

Foreign keys are checked after the build (tools/audit.py, PRAGMA foreign_key_check),
not while inserting: tables are filled in dependency-free order. An insert that
breaks a constraint (PK, NOT NULL, CHECK) is counted and reported, never silent.
"""
from __future__ import annotations

import re
import sqlite3
from collections import Counter
from pathlib import Path


class Writer:
    def __init__(self, path: Path, ddl: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.executescript(ddl.read_text(encoding="utf-8"))
        self.db.execute("PRAGMA foreign_keys = OFF")
        self.cols: dict[str, list[str]] = {}
        for (t,) in self.db.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
            self.cols[t] = [r[1] for r in self.db.execute(f'PRAGMA table_info("{t}")')]
        # (table, column) -> (mask word 1|2, bit) of the override mask (D19)
        self.override_bits = {(t, c): (w, b) for t, c, w, b in self.db.execute(
            "SELECT table_name, column_name, mask_word, bit_index FROM meta_override_column")}
        self.errors: Counter = Counter()
        self.samples: dict = {}

    def insert(self, table: str, rows) -> int:
        """Insert dict rows (missing keys = NULL); returns the number inserted."""
        cols = self.cols[table]
        q = f'INSERT INTO "{table}" ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})'
        n = 0
        for r in rows:
            try:
                self.db.execute(q, [r.get(c) for c in cols])
                n += 1
            except sqlite3.IntegrityError as err:
                msg = re.sub(r"\d+", "N", str(err))
                self.errors[(table, msg)] += 1
                self.samples.setdefault((table, msg), {c: r.get(c) for c in cols[:6]})
        return n

    def query(self, sql: str, args=()):
        return self.db.execute(sql, args)

    def commit(self) -> None:
        self.db.commit()

    def write_errors(self, path: Path) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("table\terror\tcount\tsample\n")
            for (t, m), n in sorted(self.errors.items()):
                fh.write(f"{t}\t{m}\t{n}\t{self.samples[(t, m)]}\n")
