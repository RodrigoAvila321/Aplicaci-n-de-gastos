"""Punto de entrada.

    python -m titanio            abre la app
    python -m titanio --sync     sincroniza Gmail y revisa alertas (lo usa el servicio de launchd)
    python -m titanio --alert    abre la app mostrando la alerta
"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--sync" in argv:
        from .service import background_sync

        return background_sync()
    from .ui.app import run

    return run(show_alert="--alert" in argv)


if __name__ == "__main__":
    sys.exit(main())
