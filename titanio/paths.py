"""Rutas de datos de la app."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Carpeta de datos: ~/Library/Application Support/Titanio en macOS.

    Se puede cambiar con la variable de entorno TITANIO_HOME (útil para pruebas).
    """
    override = os.environ.get("TITANIO_HOME")
    if override:
        base = Path(override).expanduser()
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Titanio"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Titanio"
    base.mkdir(parents=True, exist_ok=True)
    return base


def db_path() -> Path:
    return app_dir() / "titanio.sqlite3"


def credentials_path() -> Path:
    """credentials.json descargado de Google Cloud (cliente OAuth de escritorio)."""
    return app_dir() / "credentials.json"


def token_path() -> Path:
    return app_dir() / "token.json"


def socket_path() -> Path:
    return app_dir() / "gui.sock"


def lock_path() -> Path:
    return app_dir() / "sync.lock"


def logs_dir() -> Path:
    p = app_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p
