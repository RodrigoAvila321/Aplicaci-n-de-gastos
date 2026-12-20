"""Base de datos SQLite local, compartida por la app y el servicio de segundo plano."""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from . import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expenses (
    id TEXT PRIMARY KEY,
    ts REAL NOT NULL,
    merchant TEXT NOT NULL,
    amount INTEGER NOT NULL,
    bank TEXT,
    source TEXT NOT NULL,          -- 'gmail' o 'manual'
    link TEXT,
    ignored INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS expenses_ts ON expenses(ts);
CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS incomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,             -- YYYY-MM-DD
    description TEXT NOT NULL,
    kind TEXT NOT NULL,
    amount INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS alert_state (
    key TEXT PRIMARY KEY,
    level INTEGER NOT NULL,
    last_fired REAL NOT NULL,
    acked_at REAL
);
"""

# Valores tomados del widget "Ahorro terreno". Editables en la pantalla Objetivo.
DEFAULTS: dict[str, Any] = {
    "goal_name": "Compra de un terreno",
    "goal_amount": 20_000_000,
    "start_date": "2026-12-17",
    "base_balance": 1_406_085,
    "salary": 1_820_000,
    "target_date": None,          # la app la pide en el primer inicio
    "threshold": 0.8,
    "realert_minutes": 30,
    "voice": True,
    "timezone": "America/Santiago",
}


@dataclass
class Expense:
    id: str
    ts: float
    merchant: str
    amount: int
    bank: str | None
    source: str
    link: str | None
    ignored: bool


@dataclass
class Income:
    id: int
    day: date
    description: str
    kind: str
    amount: int


class Store:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else paths.db_path()
        self.conn = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA busy_timeout=15000")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def data_version(self) -> int:
        """Cambia cuando otra conexión (p. ej. el servicio) guarda datos."""
        return int(self.conn.execute("PRAGMA data_version").fetchone()[0])

    # --- ajustes ---------------------------------------------------------
    def settings(self) -> dict[str, Any]:
        out = dict(DEFAULTS)
        for row in self.conn.execute("SELECT key, value FROM settings"):
            out[row["key"]] = json.loads(row["value"])
        return out

    def save_settings(self, values: dict[str, Any]) -> None:
        with self.tx():
            for k, v in values.items():
                self.conn.execute("INSERT INTO settings(key, value) VALUES(?, ?) "
                                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, json.dumps(v)))

    def meta(self, key: str, default: Any = None) -> Any:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set_meta(self, key: str, value: Any) -> None:
        self.conn.execute("INSERT INTO meta(key, value) VALUES(?, ?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    # --- transacciones ---------------------------------------------------
    class _Tx:
        def __init__(self, conn: sqlite3.Connection, immediate: bool):
            self.conn, self.immediate = conn, immediate

        def __enter__(self):
            self.conn.execute("BEGIN IMMEDIATE" if self.immediate else "BEGIN")
            return self.conn

        def __exit__(self, exc_type, *_):
            self.conn.execute("ROLLBACK" if exc_type else "COMMIT")
            return False

    def tx(self, immediate: bool = True) -> "Store._Tx":
        return Store._Tx(self.conn, immediate)

    # --- gastos ----------------------------------------------------------
    def is_known(self, msg_id: str) -> bool:
        q = "SELECT 1 FROM expenses WHERE id=? UNION ALL SELECT 1 FROM seen WHERE id=? LIMIT 1"
        return self.conn.execute(q, (msg_id, msg_id)).fetchone() is not None

    def mark_seen(self, msg_id: str, ts: float) -> None:
        self.conn.execute("INSERT OR IGNORE INTO seen(id, ts) VALUES(?, ?)", (msg_id, ts))

    def add_expense(self, id: str, ts: float, merchant: str, amount: int, bank: str | None,
                    source: str, link: str | None = None) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO expenses(id, ts, merchant, amount, bank, source, link, ignored, created) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, 0, ?)", (id, ts, merchant, int(amount), bank, source, link, time.time()))
        return cur.rowcount > 0

    def add_manual_expense(self, when: datetime, merchant: str, amount: int) -> str:
        eid = f"manual-{time.time_ns()}"
        self.add_expense(eid, when.timestamp(), merchant, amount, None, "manual")
        return eid

    def set_ignored(self, expense_id: str, ignored: bool) -> None:
        self.conn.execute("UPDATE expenses SET ignored=? WHERE id=?", (1 if ignored else 0, expense_id))

    def delete_expense(self, expense_id: str) -> None:
        self.conn.execute("DELETE FROM expenses WHERE id=? AND source='manual'", (expense_id,))

    def expenses(self, since_ts: float = 0, include_ignored: bool = True) -> list[Expense]:
        q = "SELECT * FROM expenses WHERE ts >= ?" + ("" if include_ignored else " AND ignored=0") + " ORDER BY ts DESC"
        return [Expense(r["id"], r["ts"], r["merchant"], r["amount"], r["bank"], r["source"], r["link"],
                        bool(r["ignored"])) for r in self.conn.execute(q, (since_ts,))]

    def prune_seen(self, before_ts: float) -> None:
        self.conn.execute("DELETE FROM seen WHERE ts < ?", (before_ts,))

    # --- ingresos extra --------------------------------------------------
    def add_income(self, day: date, description: str, kind: str, amount: int) -> int:
        cur = self.conn.execute("INSERT INTO incomes(day, description, kind, amount) VALUES(?, ?, ?, ?)",
                                (day.isoformat(), description, kind, int(amount)))
        return int(cur.lastrowid)

    def delete_income(self, income_id: int) -> None:
        self.conn.execute("DELETE FROM incomes WHERE id=?", (income_id,))

    def incomes(self) -> list[Income]:
        return [Income(r["id"], date.fromisoformat(r["day"]), r["description"], r["kind"], r["amount"])
                for r in self.conn.execute("SELECT * FROM incomes ORDER BY day DESC, id DESC")]

    # --- alertas ---------------------------------------------------------
    def alert_rows(self, keys: Iterable[str]) -> dict[str, sqlite3.Row]:
        keys = list(keys)
        if not keys:
            return {}
        marks = ",".join("?" * len(keys))
        return {r["key"]: r for r in self.conn.execute(f"SELECT * FROM alert_state WHERE key IN ({marks})", keys)}

    def put_alert(self, key: str, level: int, fired: float) -> None:
        self.conn.execute("INSERT INTO alert_state(key, level, last_fired, acked_at) VALUES(?, ?, ?, NULL) "
                          "ON CONFLICT(key) DO UPDATE SET level=excluded.level, last_fired=excluded.last_fired, "
                          "acked_at=NULL", (key, level, fired))

    def ack_alerts(self, keys: Iterable[str], when: float) -> None:
        for k in keys:
            self.conn.execute("UPDATE alert_state SET acked_at=? WHERE key=?", (when, k))
