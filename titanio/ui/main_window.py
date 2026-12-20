"""Ventana principal: barra lateral de acero cepillado + pantallas."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QMainWindow, QPushButton, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import theme
from .context import Context, ago
from .dashboard import Dashboard
from .pages import ExpensesPage, IncomesPage, ObjectivePage, SettingsPage
from .widgets import BrushedPanel, ChromeLabel, LogoMark, Panel, eyebrow, icon, label

NAV = [("panel", "Panel"), ("gastos", "Gastos"), ("ingresos", "Ingresos"), ("objetivo", "Objetivo"), ("ajustes", "Ajustes")]


class MainWindow(QMainWindow):
    closing = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Titanio — Control de gastos")
        self.resize(1360, 920)
        self.setMinimumSize(1120, 760)

        root = QWidget()
        root.setObjectName("Root")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        side = BrushedPanel()
        side.setFixedWidth(256)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 24, 16, 20)
        sl.setSpacing(4)
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 0)
        brand.setSpacing(10)
        brand.addWidget(LogoMark(30))
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(ChromeLabel("TITANIO", 18, spacing=3.5))
        names.addWidget(eyebrow("Disciplina financiera", theme.TEXT_3, 10, spacing=0.9))
        brand.addLayout(names)
        brand.addStretch(1)
        sl.addLayout(brand)
        sl.addSpacing(24)

        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {}
        self.buttons: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        group.setExclusive(True)
        self.dashboard = Dashboard()
        self.expenses = ExpensesPage()
        self.incomes = IncomesPage()
        self.objective = ObjectivePage()
        self.settings_page = SettingsPage()
        widgets = {"panel": self.dashboard, "gastos": self.expenses, "ingresos": self.incomes,
                   "objetivo": self.objective, "ajustes": self.settings_page}
        for key, text in NAV:
            b = QPushButton("  " + text)
            b.setObjectName("Nav")
            b.setCheckable(True)
            b.setIcon(icon(key))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_page(k))
            group.addButton(b)
            sl.addWidget(b)
            self.buttons[key] = b
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(widgets[key])
            self.stack.addWidget(scroll)
            self.pages[key] = scroll
        sl.addStretch(1)

        status = Panel(radius=12)
        st = QVBoxLayout(status)
        st.setContentsMargins(14, 12, 14, 12)
        st.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.dot = label("")
        self.dot.setFixedSize(8, 8)
        row.addWidget(self.dot)
        self.gmail_lbl = label("", "Caption")
        f = self.gmail_lbl.font()
        f.setWeight(QFont.Weight.Medium)
        self.gmail_lbl.setFont(f)
        self.gmail_lbl.setStyleSheet("color: #C9D1D9;")
        row.addWidget(self.gmail_lbl)
        row.addStretch(1)
        st.addLayout(row)
        st.addWidget(label("Banco de Chile · BancoEstado", "Muted"))
        self.sync_lbl = label("", "Muted")
        st.addWidget(self.sync_lbl)
        sl.addWidget(status)

        h.addWidget(side)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.dashboard.go_to.connect(self.show_page)
        self.show_page("panel")

    def show_page(self, key: str) -> None:
        self.buttons[key].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])

    def refresh(self, ctx: Context) -> None:
        for page in (self.dashboard, self.expenses, self.incomes, self.objective, self.settings_page):
            page.refresh(ctx)
        color = theme.OK if ctx.gmail_connected else theme.WARN
        self.dot.setStyleSheet(f"background: {color}; border-radius: 4px;")
        self.gmail_lbl.setText("Gmail conectado" if ctx.gmail_connected else "Gmail sin conectar")
        mode = " · servicio activo" if ctx.agent_installed else ""
        self.sync_lbl.setText(f"Sincronizado {ago(ctx.last_sync)}{mode}")

    def closeEvent(self, e):
        self.closing.emit()
        super().closeEvent(e)
