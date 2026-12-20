"""Tareas en segundo plano sin congelar la interfaz."""
from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    done = Signal(object, str)   # resultado, mensaje de error ('' si no hubo)

    def __init__(self, fn: Callable[[], Any], parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self) -> None:
        try:
            self.done.emit(self.fn(), "")
        except Exception as e:  # se informa en la interfaz
            self.done.emit(None, str(e) or e.__class__.__name__)
