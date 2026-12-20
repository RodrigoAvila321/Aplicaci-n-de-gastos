"""Reglas de alerta (80% y 100% del límite diario y semanal) y avisos de macOS."""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

from .budget import Snapshot
from .db import Store
from .money import clp

LEVELS = (100, 80)


@dataclass(frozen=True)
class Alert:
    key: str          # p. ej. 'dia:2026-12-20' o 'semana:2026-12-14'
    period: str       # 'dia' o 'semana'
    level: int        # 80 o 100
    ratio: float
    spent: float
    limit: float

    @property
    def label(self) -> str:
        return "diario" if self.period == "dia" else "semanal"

    @property
    def remaining(self) -> float:
        return self.limit - self.spent


def candidates(snap: Snapshot, threshold: float = 0.8) -> list[Alert]:
    """Alertas que corresponden ahora según el gasto y los límites."""
    out: list[Alert] = []
    pairs = (("dia", snap.today.isoformat(), snap.spent_today, snap.daily_limit, snap.daily_ratio),
             ("semana", snap.week_start.isoformat(), snap.spent_week, snap.weekly_limit, snap.weekly_ratio))
    for period, pid, spent, limit, r in pairs:
        if limit is None or spent <= 0:
            continue
        level = 100 if r >= 1.0 else 80 if r >= threshold else 0
        if level:
            out.append(Alert(f"{period}:{pid}", period, level, r, spent, limit))
    return out


def claim(store: Store, alerts: list[Alert], now: float | None = None, realert_minutes: int = 30) -> list[Alert]:
    """Decide, en una sola transacción, qué alertas hay que lanzar ahora y las marca como lanzadas.

    Se lanza si: es nueva, subió de 80% a 100%, o pasaron 'realert_minutes' desde que se
    lanzó o se reconoció y el gasto sigue sobre el umbral.
    """
    now = now or time.time()
    wait = realert_minutes * 60
    due: list[Alert] = []
    with store.tx():
        rows = store.alert_rows(a.key for a in alerts)
        for a in alerts:
            row = rows.get(a.key)
            if row is None or a.level > row["level"]:
                due.append(a)
            elif now - max(row["last_fired"], row["acked_at"] or 0) >= wait:
                due.append(a)
        for a in due:
            store.put_alert(a.key, a.level, now)
    return due


def acknowledge(store: Store, alerts: list[Alert], now: float | None = None) -> None:
    store.ack_alerts([a.key for a in alerts], now or time.time())


def headline(alerts: list[Alert]) -> tuple[str, str]:
    worst = max(alerts, key=lambda a: (a.level, a.ratio))
    if worst.level >= 100:
        t = f"Límite {worst.label} superado"
        m = f"Gastaste {clp(worst.spent)} de {clp(worst.limit)}. Te pasaste por {clp(-worst.remaining)}."
    else:
        t = f"Vas en el {round(worst.ratio * 100)}% de tu límite {worst.label}"
        m = f"Te quedan solo {clp(worst.remaining)} de {clp(worst.limit)}."
    return t, m


# --- avisos nativos de macOS ---------------------------------------------
def _osascript_quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def notify(title: str, message: str, sound: str = "Basso") -> None:
    if sys.platform != "darwin":
        return
    script = (f"display notification {_osascript_quote(message)} with title {_osascript_quote('Titanio · ' + title)} "
              f"sound name {_osascript_quote(sound)}")
    subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def speak(text: str) -> None:
    if sys.platform != "darwin" or not shutil.which("say"):
        return
    # 'Paulina' es la voz en español incluida en macOS; si no está, usa la del sistema.
    voices = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
    cmd = ["say", "-v", "Paulina", text] if "Paulina" in voices else ["say", text]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


ALARM_SOUND = "/System/Library/Sounds/Sosumi.aiff"
DANGER_SOUND = "/System/Library/Sounds/Basso.aiff"
