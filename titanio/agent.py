"""Servicio de segundo plano de macOS (launchd): sincroniza Gmail cada 5 minutos."""
from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from . import paths
from .ipc import app_command, source_root

LABEL = "cl.titanio.sync"
INTERVAL_SECONDS = 300


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def is_installed() -> bool:
    return plist_path().exists()


def build_plist() -> dict:
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin"}
    if not getattr(sys, "frozen", False):
        env["PYTHONPATH"] = source_root()
    if os.environ.get("TITANIO_HOME"):
        env["TITANIO_HOME"] = os.environ["TITANIO_HOME"]
    logs = paths.logs_dir()
    return {
        "Label": LABEL,
        "ProgramArguments": app_command("--sync"),
        "StartInterval": INTERVAL_SECONDS,
        "RunAtLoad": True,
        "ProcessType": "Background",
        "LimitLoadToSessionType": "Aqua",
        "EnvironmentVariables": env,
        "StandardOutPath": str(logs / "sync.log"),
        "StandardErrorPath": str(logs / "sync.log"),
    }


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def install() -> None:
    if sys.platform != "darwin":
        raise RuntimeError("El servicio de segundo plano solo existe en macOS")
    p = plist_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    domain = f"gui/{os.getuid()}"
    _launchctl("bootout", f"{domain}/{LABEL}")
    with open(p, "wb") as fh:
        plistlib.dump(build_plist(), fh)
    r = _launchctl("bootstrap", domain, str(p))
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "launchctl no pudo cargar el servicio")


def uninstall() -> None:
    if sys.platform == "darwin":
        _launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")
    plist_path().unlink(missing_ok=True)
