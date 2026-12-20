"""Estado compartido por las pantallas y utilidades de formato de fechas."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from ..budget import Ledger, Settings, Snapshot
from ..db import Store

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MONTHS_LONG = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
               "octubre", "noviembre", "diciembre"]


@dataclass
class Context:
    store: Store
    raw: dict[str, Any]
    settings: Settings
    ledger: Ledger
    snap: Snapshot
    gmail_connected: bool
    gmail_configured: bool
    agent_installed: bool
    last_sync: float | None


def day_short(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def month_year(d: date) -> str:
    return f"{MONTHS_LONG[d.month - 1]} {d.year}"


def when(ts: float, settings: Settings) -> str:
    dt = datetime.fromtimestamp(ts, settings.tz)
    today = datetime.now(settings.tz).date()
    if dt.date() == today:
        return f"Hoy {dt:%H:%M}"
    if dt.date() == today - timedelta(days=1):
        return f"Ayer {dt:%H:%M}"
    return f"{day_short(dt.date())} {dt:%H:%M}"


def ago(ts: float | None) -> str:
    if not ts:
        return "nunca"
    s = max(0, int(datetime.now().timestamp() - ts))
    if s < 60:
        return "hace segundos"
    if s < 3600:
        return f"hace {s // 60} min"
    if s < 86400:
        return f"hace {s // 3600} h"
    return f"hace {s // 86400} d"
