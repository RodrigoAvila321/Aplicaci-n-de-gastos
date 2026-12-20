"""Lógica compartida: cargar datos, calcular y revisar alertas."""
from __future__ import annotations

import logging
import time
from datetime import date, datetime

from . import alerts, ipc
from .budget import Ledger, Settings, Snapshot, compute
from .db import Store

log = logging.getLogger("titanio")


def load(store: Store, today: date | None = None) -> tuple[Settings, Ledger, Snapshot]:
    settings = Settings.from_dict(store.settings())
    expenses = [(e.ts, e.amount) for e in store.expenses(settings.start_ts(), include_ignored=False)]
    extras = [(i.day, i.amount) for i in store.incomes()]
    ledger = Ledger.build(settings, expenses, extras)
    now = datetime.now(settings.tz)
    snap = compute(settings, ledger, today or now.date(), now)
    return settings, ledger, snap


def background_sync() -> int:
    """Lo que ejecuta el servicio de launchd cada 5 minutos."""
    from .gmail_client import GmailNotConnected, is_connected
    from .sync import sync_with_lock

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    store = Store()
    try:
        settings = Settings.from_dict(store.settings())
        if is_connected():
            try:
                r = sync_with_lock(store, settings)
                if r.busy:
                    log.info("Otra sincronización está en curso")
                else:
                    log.info("Revisados %d correos, %d gastos nuevos", r.checked, len(r.new_expenses))
                    if r.new_expenses:
                        ipc.send("reload")
            except GmailNotConnected as e:
                log.warning("%s", e)
                if store.meta("warned_gmail") != date.today().isoformat():
                    alerts.notify("Reconecta Gmail", "Abre Titanio › Ajustes para volver a autorizar Gmail.")
                    store.set_meta("warned_gmail", date.today().isoformat())
            except Exception:
                log.exception("Falló la sincronización")
        check_alerts_from_background(store)
    finally:
        store.close()
    return 0


def check_alerts_from_background(store: Store) -> None:
    raw = store.settings()
    settings, _, snap = load(store)
    due = alerts.claim(store, alerts.candidates(snap, settings.threshold), time.time(), int(raw["realert_minutes"]))
    if not due:
        return
    title, message = alerts.headline(due)
    alerts.notify(title, message)
    if not ipc.send("alert"):
        ipc.launch_app("--alert")
