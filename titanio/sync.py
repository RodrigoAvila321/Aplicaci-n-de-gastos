"""Sincronización de gastos desde Gmail."""
from __future__ import annotations

import fcntl
import logging
import time
from dataclasses import dataclass, field
from typing import Protocol

from . import paths
from .budget import Settings
from .db import Store
from .gmail_parser import NEEDS_BODY, Parsed, bank_of, classify, from_body, gmail_query

log = logging.getLogger("titanio.sync")


class MailSource(Protocol):
    def list_ids(self, query: str) -> list[str]: ...
    def metadata(self, msg_id: str): ...
    def body_text(self, msg_id: str) -> str: ...


@dataclass
class SyncResult:
    busy: bool = False
    new_expenses: list[tuple[str, int]] = field(default_factory=list)
    checked: int = 0
    errors: list[str] = field(default_factory=list)


class SyncLock:
    """Evita que la app y el servicio sincronicen a la vez."""

    def __init__(self) -> None:
        self.fh = open(paths.lock_path(), "w")

    def __enter__(self) -> bool:
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False

    def __exit__(self, *_):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def run_sync(store: Store, source: MailSource, settings: Settings, now: float | None = None) -> SyncResult:
    now = now or time.time()
    result = SyncResult()
    start = settings.start_ts()
    since = max(start, float(store.meta("since", 0) or 0))
    ids = source.list_ids(gmail_query(since))
    done = True
    for msg_id in ids:
        if store.is_known(msg_id):
            continue
        result.checked += 1
        try:
            info = source.metadata(msg_id)
            if info.ts < start:
                store.mark_seen(msg_id, info.ts)
                continue
            c = classify(info.subject, info.snippet, info.sender, info.labels)
            if c is NEEDS_BODY:
                c = from_body(source.body_text(msg_id), info.subject)
            if isinstance(c, Parsed):
                if store.add_expense(msg_id, info.ts, c.merchant, c.amount, bank_of(info.sender), "gmail", info.link):
                    result.new_expenses.append((c.merchant, c.amount))
            else:
                store.mark_seen(msg_id, info.ts)
        except Exception as e:  # un correo raro no debe frenar al resto
            done = False
            log.exception("No se pudo leer el correo %s", msg_id)
            result.errors.append(f"{msg_id}: {e}")
    if done:
        # como el widget: la próxima búsqueda parte 6 horas antes de ahora
        store.set_meta("since", max(start, now - 6 * 3600))
        store.prune_seen(max(start, now - 6 * 3600) - 3 * 86400)
    store.set_meta("last_sync", now)
    return result


def sync_with_lock(store: Store, settings: Settings) -> SyncResult:
    from .gmail_client import GmailClient

    with SyncLock() as got:
        if not got:
            return SyncResult(busy=True)
        return run_sync(store, GmailClient(), settings)
