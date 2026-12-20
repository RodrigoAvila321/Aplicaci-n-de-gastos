"""Mensajes del servicio de segundo plano a la app abierta (socket Unix local)."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

from . import paths


def send(message: str) -> bool:
    """Envía un mensaje a la app si está abierta. Devuelve False si no lo está."""
    path = str(paths.socket_path())
    if not os.path.exists(path):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(2)
            s.connect(path)
            s.sendall((message + "\n").encode())
        return True
    except OSError:
        return False


def app_command(*args: str) -> list[str]:
    """Comando para abrir la app, empaquetada (.app) o desde el código fuente."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    return [sys.executable, "-m", "titanio", *args]


def source_root() -> str:
    return str(Path(__file__).resolve().parent.parent)


def launch_app(*args: str) -> None:
    env = dict(os.environ)
    if not getattr(sys, "frozen", False):
        env["PYTHONPATH"] = source_root() + os.pathsep + env.get("PYTHONPATH", "")
    subprocess.Popen(app_command(*args), env=env, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
