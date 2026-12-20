"""Arranque de la app y coordinación: datos, sincronización, alertas y mensajes del servicio."""
from __future__ import annotations

import sys
import time
from datetime import date

from PySide6.QtCore import QDate, QLocale, QObject, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette, QPixmap
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication, QDateEdit, QDialog, QHBoxLayout, QPushButton, QVBoxLayout

from .. import agent, alerts, gmail_client, ipc, paths
from ..alerts import Alert
from ..calendar_cl import month_end
from ..db import Store
from ..service import load
from . import theme
from .alert_overlay import AlertOverlay
from .context import Context
from .main_window import MainWindow
from .widgets import ChromeLabel, eyebrow, label, paint_logo
from .worker import Worker

SYNC_MS = 5 * 60 * 1000


def _sync_job():
    """Corre en un hilo aparte con su propia conexión a la base."""
    from ..budget import Settings
    from ..sync import sync_with_lock

    store = Store()
    try:
        return sync_with_lock(store, Settings.from_dict(store.settings()))
    finally:
        store.close()


class TargetDialog(QDialog):
    """Primer inicio: la fecha meta es necesaria para calcular los límites."""

    def __init__(self, goal_name: str, goal_amount: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fecha meta")
        self.setModal(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 24)
        lay.setSpacing(14)
        lay.addWidget(eyebrow("Objetivo principal", theme.STEEL, 12))
        lay.addWidget(ChromeLabel(goal_name, 30))
        lay.addWidget(label(f"¿Para cuándo quieres reunir {goal_amount}? Con esta fecha calculo cuánto debes ahorrar "
                            "cada mes y tus límites de gasto diario y semanal. Puedes cambiarla después en Objetivo.",
                            "Body", wrap=True))
        self.date = QDateEdit()
        self.date.setDisplayFormat("MM-yyyy")
        self.date.setCalendarPopup(True)
        t = date.today()
        self.date.setDate(QDate(t.year + 2, 12, 1))
        self.date.setMinimumDate(QDate(t.year, t.month, 1))
        lay.addWidget(label("Fecha meta (mes y año)", "Caption"))
        lay.addWidget(self.date)
        row = QHBoxLayout()
        row.addStretch(1)
        later = QPushButton("Más tarde")
        later.clicked.connect(self.reject)
        ok = QPushButton("Guardar fecha meta")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.accept)
        row.addWidget(later)
        row.addWidget(ok)
        lay.addLayout(row)
        self.setMinimumWidth(520)

    def chosen(self) -> date:
        q = self.date.date()
        return month_end(date(q.year(), q.month(), 1))


class Controller(QObject):
    def __init__(self, app: QApplication, show_alert: bool):
        super().__init__()
        self.app = app
        self.store = Store()
        self.window = MainWindow()
        self.overlay = AlertOverlay()
        self.overlay.acknowledged.connect(self._acknowledged)
        self._version = -1
        self._worker: Worker | None = None
        self.ctx: Context | None = None

        w = self.window
        w.dashboard.sync_requested.connect(self.start_sync)
        w.settings_page.sync_requested.connect(self.start_sync)
        w.settings_page.test_alert.connect(self.test_alert)
        for page in (w.expenses, w.incomes, w.objective, w.settings_page):
            page.changed.connect(self.refresh)

        self.server = QLocalServer(self)
        QLocalServer.removeServer(str(paths.socket_path()))
        self.server.listen(str(paths.socket_path()))
        self.server.newConnection.connect(self._on_connection)

        self.reload_timer = QTimer(self, interval=15_000)
        self.reload_timer.timeout.connect(self._reload_if_changed)
        self.reload_timer.start()
        self.alert_timer = QTimer(self, interval=60_000)
        self.alert_timer.timeout.connect(self.check_alerts)
        self.alert_timer.start()
        self.sync_timer = QTimer(self, interval=SYNC_MS)
        self.sync_timer.timeout.connect(self._periodic_sync)
        self.sync_timer.start()

        self.refresh()
        w.show()
        QTimer.singleShot(300, lambda: self._startup(show_alert))

    # --- arranque --------------------------------------------------------
    def _startup(self, show_alert: bool) -> None:
        if self.ctx and self.ctx.settings.target_date is None:
            from ..money import clp
            dlg = TargetDialog(self.ctx.settings.goal_name, clp(self.ctx.settings.goal_amount), self.window)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.store.save_settings({"target_date": dlg.chosen().isoformat()})
                self.refresh()
        if show_alert:
            self.check_alerts(force_show=True)
        else:
            self.check_alerts()
        if gmail_client.is_connected() and not agent.is_installed():
            self.start_sync()

    # --- datos -----------------------------------------------------------
    def build_context(self) -> Context:
        settings, ledger, snap = load(self.store)
        return Context(store=self.store, raw=self.store.settings(), settings=settings, ledger=ledger, snap=snap,
                       gmail_connected=gmail_client.is_connected(), gmail_configured=gmail_client.is_configured(),
                       agent_installed=agent.is_installed(), last_sync=self.store.meta("last_sync"))

    def refresh(self) -> None:
        self.ctx = self.build_context()
        self.window.refresh(self.ctx)
        self._version = self.store.data_version()

    def _reload_if_changed(self) -> None:
        v = self.store.data_version()
        if v != self._version:
            self.refresh()
            self.check_alerts()
        elif self.ctx and self.ctx.snap.today != date.today():
            self.refresh()   # cambio de día: límites nuevos

    # --- sincronización --------------------------------------------------
    def _periodic_sync(self) -> None:
        if gmail_client.is_connected() and not agent.is_installed():
            self.start_sync()

    def start_sync(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        if not gmail_client.is_connected():
            self.window.show_page("ajustes")
            return
        self.window.dashboard.set_syncing(True)
        self._worker = Worker(_sync_job, self)
        self._worker.done.connect(self._sync_done)
        self._worker.start()

    def _sync_done(self, result, error: str) -> None:
        self.window.dashboard.set_syncing(False)
        self.refresh()
        if error:
            self.window.sync_lbl.setText(f"Error al sincronizar: {error[:60]}")
        self.check_alerts()

    # --- alertas ---------------------------------------------------------
    def check_alerts(self, force_show: bool = False) -> None:
        if not self.ctx:
            return
        cands = alerts.candidates(self.ctx.snap, self.ctx.settings.threshold)
        if not cands:
            return
        due = alerts.claim(self.store, cands, time.time(), int(self.ctx.raw.get("realert_minutes", 30)))
        if due or (force_show and not self.overlay.isVisible()):
            self.overlay.show_alerts(cands, self.ctx.settings.goal_name, bool(self.ctx.raw.get("voice", True)))

    def test_alert(self, level: int) -> None:
        snap = self.ctx.snap if self.ctx else None
        limit = (snap.daily_limit if snap and snap.daily_limit else 22_900)
        spent = limit * (0.8 if level == 80 else 1.12)
        demo = Alert("prueba", "dia", level, spent / limit, spent, limit)
        self.overlay.show_alerts([demo], self.ctx.settings.goal_name if self.ctx else None,
                                 bool(self.ctx.raw.get("voice", True)) if self.ctx else True)

    def _acknowledged(self, acked: list) -> None:
        real = [a for a in acked if a.key != "prueba"]
        if real:
            alerts.acknowledge(self.store, real)

    # --- mensajes del servicio -------------------------------------------
    def _on_connection(self) -> None:
        sock = self.server.nextPendingConnection()
        if sock is None:
            return

        def read():
            msg = bytes(sock.readAll()).decode(errors="ignore").strip()
            if msg == "alert":
                self.refresh()
                self.check_alerts(force_show=True)
            elif msg == "reload":
                self.refresh()
                self.check_alerts()
            elif msg == "show":
                self.window.showNormal()
                self.window.raise_()
                self.window.activateWindow()

        sock.readyRead.connect(read)
        sock.disconnected.connect(sock.deleteLater)


def app_icon() -> QIcon:
    pm = QPixmap(512, 512)
    pm.fill(QColor(0, 0, 0, 0))
    from PySide6.QtGui import QLinearGradient, QPainter, QPainterPath
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bg = QPainterPath()
    bg.addRoundedRect(24, 24, 464, 464, 104, 104)
    g = QLinearGradient(0, 0, 0, 512)
    g.setColorAt(0, QColor("#2A2F36"))
    g.setColorAt(1, QColor("#0D0F12"))
    p.fillPath(bg, g)
    p.translate(106, 106)
    paint_logo(p, 300)
    p.end()
    return QIcon(pm)


def run(show_alert: bool = False) -> int:
    # Si ya hay una ventana abierta, se le avisa y no se abre otra.
    if ipc.send("alert" if show_alert else "show"):
        return 0
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Chile))
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Titanio")
    app.setApplicationDisplayName("Titanio")
    app.setStyle("Fusion")
    pal = app.palette()
    for role, color in ((QPalette.ColorRole.Window, theme.BG), (QPalette.ColorRole.Base, "#0E1013"),
                        (QPalette.ColorRole.Text, theme.TEXT), (QPalette.ColorRole.WindowText, theme.TEXT),
                        (QPalette.ColorRole.Button, "#1E2328"), (QPalette.ColorRole.ButtonText, theme.TEXT),
                        (QPalette.ColorRole.Highlight, "#34506B"), (QPalette.ColorRole.HighlightedText, "#FFFFFF")):
        pal.setColor(role, QColor(color))
    app.setPalette(pal)
    app.setStyleSheet(theme.QSS)
    app.setWindowIcon(app_icon())
    ctrl = Controller(app, show_alert)  # noqa: F841 (mantiene vivo el controlador)
    return app.exec()
