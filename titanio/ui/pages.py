"""Pantallas Gastos, Ingresos, Objetivo y Ajustes."""
from __future__ import annotations

import subprocess
import sys
import webbrowser
from datetime import date, datetime

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QIntValidator, QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFileDialog, QFormLayout, QGridLayout,
                               QHBoxLayout, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from .. import agent, gmail_client, paths
from ..budget import Settings, compute
from ..calendar_cl import month_end, paydays_between
from ..money import clp, parse_digits
from . import theme
from .context import Context, ago, day_short, month_year, when
from .widgets import ChromeLabel, DataTable, Panel, eyebrow, label


def _digits_edit(placeholder: str = "") -> QLineEdit:
    e = QLineEdit()
    e.setPlaceholderText(placeholder)
    e.setValidator(QRegularExpressionValidator(QRegularExpression(r"[0-9.]{0,15}")))
    return e


def _field(title: str, w: QWidget, hint: str | None = None) -> QWidget:
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lb = label(title, "Caption")
    lb.setBuddy(w)
    lay.addWidget(lb)
    lay.addWidget(w)
    if hint:
        lay.addWidget(label(hint, "Muted", wrap=True))
    return box


def _page_header(eyebrow_text: str, title: str) -> QVBoxLayout:
    lay = QVBoxLayout()
    lay.setSpacing(6)
    lay.addWidget(eyebrow(eyebrow_text, theme.STEEL, 12))
    lay.addWidget(ChromeLabel(title, 34))
    return lay


def _date_edit(d: date | None = None, month_only: bool = False) -> QDateEdit:
    e = QDateEdit()
    e.setCalendarPopup(True)
    e.setDisplayFormat("MM-yyyy" if month_only else "dd-MM-yyyy")
    d = d or date.today()
    e.setDate(QDate(d.year, d.month, d.day))
    return e


def _qdate(e: QDateEdit) -> date:
    q = e.date()
    return date(q.year(), q.month(), q.day())


class _Page(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(32, 28, 32, 32)
        self.root.setSpacing(20)
        self.ctx: Context | None = None


# --------------------------------------------------------------------------
class ExpensesPage(_Page):
    def __init__(self):
        super().__init__()
        self.root.addLayout(_page_header("Movimientos", "Gastos"))

        form_panel = Panel()
        fl = QHBoxLayout(form_panel)
        fl.setContentsMargins(20, 16, 20, 16)
        fl.setSpacing(12)
        self.m_desc = QLineEdit()
        self.m_desc.setPlaceholderText("Ej.: Almuerzo, feria, efectivo")
        self.m_date = _date_edit()
        self.m_amount = _digits_edit("12990")
        add = QPushButton("+ Agregar gasto manual")
        add.clicked.connect(self._add)
        fl.addWidget(_field("Detalle", self.m_desc), 3)
        fl.addWidget(_field("Fecha", self.m_date), 1)
        fl.addWidget(_field("Monto (CLP)", self.m_amount), 1)
        fl.addWidget(add, 0, Qt.AlignmentFlag.AlignBottom)
        self.root.addWidget(form_panel)

        panel = Panel()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(20, 18, 20, 16)
        top = QHBoxLayout()
        self.summary = label("", "H2")
        top.addWidget(self.summary)
        top.addStretch(1)
        self.toggle_btn = QPushButton("Descartar seleccionado")
        self.toggle_btn.clicked.connect(self._toggle)
        self.delete_btn = QPushButton("Eliminar manual")
        self.delete_btn.clicked.connect(self._delete)
        self.open_btn = QPushButton("Abrir en Gmail")
        self.open_btn.clicked.connect(self._open)
        for b in (self.toggle_btn, self.delete_btn, self.open_btn):
            top.addWidget(b)
        pl.addLayout(top)
        pl.addWidget(label("Si un aviso se leyó mal (por ejemplo, un pago de tarjeta que no es gasto), descártalo: "
                           "deja de contar en tus límites y en el ahorro.", "Muted", wrap=True))
        self.table = DataTable(["Fecha", "Comercio", "Banco", "Origen", "Monto"])
        self.table.setMinimumHeight(360)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        pl.addWidget(self.table, 1)
        self.root.addWidget(panel, 1)
        self._expenses = []

    def refresh(self, ctx: Context) -> None:
        self.ctx = ctx
        st = ctx.settings
        self._expenses = ctx.store.expenses(st.start_ts())
        active = [e for e in self._expenses if not e.ignored]
        self.summary.setText(f"{len(active)} gastos desde el {day_short(st.start_date)} · {clp(sum(e.amount for e in active))}")
        rows = []
        for e in self._expenses:
            dim = theme.TEXT_3 if e.ignored else None
            rows.append([
                (when(e.ts, st), {"color": theme.TEXT_2, "data": e.id}),
                (e.merchant, {"bold": True, "color": dim or theme.TEXT}),
                (e.bank or "—", {"color": dim or "#C9D1D9"}),
                ("Descartado" if e.ignored else ("Gmail" if e.source == "gmail" else "Manual"),
                 {"color": dim or ("#A9C9E6" if e.source == "gmail" else "#C9D1D9")}),
                (f"−{clp(e.amount)}", {"align": "right", "color": dim or theme.TEXT}),
            ])
        self.table.set_rows(rows)
        self._update_buttons()

    def _selected(self):
        r = self.table.currentRow()
        if r < 0 or not self.table.selectedItems():
            return None
        eid = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
        return next((e for e in self._expenses if e.id == eid), None)

    def _update_buttons(self) -> None:
        e = self._selected()
        self.toggle_btn.setEnabled(e is not None)
        self.toggle_btn.setText("Restaurar seleccionado" if e and e.ignored else "Descartar seleccionado")
        self.delete_btn.setEnabled(bool(e and e.source == "manual"))
        self.open_btn.setEnabled(bool(e and e.link))

    def _add(self) -> None:
        amount = parse_digits(self.m_amount.text())
        desc = self.m_desc.text().strip() or "Gasto manual"
        if not amount or not self.ctx:
            self.m_amount.setFocus()
            return
        d = _qdate(self.m_date)
        now = datetime.now(self.ctx.settings.tz)
        when_dt = now if d == now.date() else datetime(d.year, d.month, d.day, 12, tzinfo=self.ctx.settings.tz)
        self.ctx.store.add_manual_expense(when_dt, desc, amount)
        self.m_desc.clear()
        self.m_amount.clear()
        self.changed.emit()

    def _toggle(self) -> None:
        e = self._selected()
        if e and self.ctx:
            self.ctx.store.set_ignored(e.id, not e.ignored)
            self.changed.emit()

    def _delete(self) -> None:
        e = self._selected()
        if e and self.ctx and e.source == "manual":
            self.ctx.store.delete_expense(e.id)
            self.changed.emit()

    def _open(self) -> None:
        e = self._selected()
        if e and e.link:
            webbrowser.open(e.link)


# --------------------------------------------------------------------------
class IncomesPage(_Page):
    def __init__(self):
        super().__init__()
        self.root.addLayout(_page_header("Ingresos", "Sueldo y extras"))

        panel = Panel()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(24, 20, 24, 20)
        pl.setSpacing(14)
        top = QHBoxLayout()
        self.title = label("", "H2")
        top.addWidget(self.title)
        top.addStretch(1)
        self.total = label("", "Body")
        top.addWidget(self.total)
        pl.addLayout(top)
        self.salary_note = label("", "Muted", wrap=True)
        pl.addWidget(self.salary_note)

        form = QHBoxLayout()
        form.setSpacing(12)
        self.desc = QLineEdit()
        self.desc.setPlaceholderText("Ej.: Bono, venta, freelance")
        self.kind = QComboBox()
        self.kind.addItems(["Extra", "Bono", "Venta", "Otro"])
        self.day = _date_edit()
        self.amount = _digits_edit("150000")
        add = QPushButton("+ Agregar")
        add.setObjectName("Primary")
        add.clicked.connect(self._add)
        form.addWidget(_field("Descripción", self.desc), 3)
        form.addWidget(_field("Tipo", self.kind), 1)
        form.addWidget(_field("Fecha", self.day), 1)
        form.addWidget(_field("Monto (CLP)", self.amount), 1)
        form.addWidget(add, 0, Qt.AlignmentFlag.AlignBottom)
        pl.addLayout(form)

        self.table = DataTable(["Fecha", "Descripción", "Tipo", "Monto"])
        self.table.setMinimumHeight(300)
        self.table.itemSelectionChanged.connect(self._update)
        pl.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.del_btn = QPushButton("Eliminar ingreso extra")
        self.del_btn.clicked.connect(self._delete)
        bottom.addWidget(self.del_btn)
        pl.addLayout(bottom)
        self.root.addWidget(panel, 1)

    def refresh(self, ctx: Context) -> None:
        self.ctx = ctx
        st = ctx.settings
        today = ctx.snap.today
        self.title.setText(f"Ingresos desde el {day_short(st.start_date)}")
        self.salary_note.setText(f"El sueldo de {clp(st.salary)} se suma solo el último día hábil de cada mes, igual que "
                                 "en el widget del iPhone. Aquí registras los ingresos extra: cuentan en tu ahorro y en "
                                 "el presupuesto del mes en que los recibes.")
        rows = []
        pays = paydays_between(st.start_date, month_end(today))
        items = [(p, "Sueldo", "Automático", st.salary, None, p > today) for p in pays]
        items += [(i.day, i.description, i.kind, i.amount, i.id, False) for i in ctx.store.incomes()]
        items.sort(key=lambda x: x[0], reverse=True)
        total = 0
        for d, desc, kind, amount, iid, future in items:
            if not future and d >= st.start_date:
                total += amount
            color = theme.TEXT_3 if future else theme.OK
            rows.append([(d.strftime("%d-%m-%Y"), {"color": theme.TEXT_2, "data": iid}),
                         (desc + (" (programado)" if future else ""), {"bold": True}),
                         (kind, {"color": "#A9C9E6" if kind == "Automático" else "#F2C77E"}),
                         (clp(amount), {"align": "right", "color": color})])
        self.total.setText(f"Total recibido <b style='color:{theme.OK}'>{clp(total)}</b>")
        self.table.set_rows(rows)
        self._update()

    def _selected_id(self):
        r = self.table.currentRow()
        if r < 0 or not self.table.selectedItems():
            return None
        return self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)

    def _update(self) -> None:
        self.del_btn.setEnabled(self._selected_id() is not None)

    def _add(self) -> None:
        amount = parse_digits(self.amount.text())
        if not amount or not self.ctx:
            self.amount.setFocus()
            return
        self.ctx.store.add_income(_qdate(self.day), self.desc.text().strip() or self.kind.currentText(),
                                  self.kind.currentText(), amount)
        self.desc.clear()
        self.amount.clear()
        self.changed.emit()

    def _delete(self) -> None:
        iid = self._selected_id()
        if iid is not None and self.ctx:
            self.ctx.store.delete_income(int(iid))
            self.changed.emit()


# --------------------------------------------------------------------------
class ObjectivePage(_Page):
    def __init__(self):
        super().__init__()
        self.root.addLayout(_page_header("Configuración", "Objetivo"))
        row = QHBoxLayout()
        row.setSpacing(20)

        form_panel = Panel()
        fl = QVBoxLayout(form_panel)
        fl.setContentsMargins(24, 20, 24, 20)
        fl.setSpacing(16)
        fl.addWidget(label("Objetivo principal", "H2"))
        self.name = QLineEdit()
        fl.addWidget(_field("Nombre del objetivo", self.name))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.amount = _digits_edit()
        self.amount_hint = label("", "Muted")
        self.amount.textChanged.connect(lambda t: self.amount_hint.setText("Se muestra como " + clp(parse_digits(t))))
        amount_box = _field("Monto meta (CLP, solo dígitos)", self.amount)
        amount_box.layout().addWidget(self.amount_hint)
        self.target = _date_edit(month_only=True)
        self.base = _digits_edit()
        self.start = _date_edit()
        self.salary = _digits_edit()
        self.threshold = QSpinBox()
        self.threshold.setRange(50, 95)
        self.threshold.setSuffix(" %")
        top = Qt.AlignmentFlag.AlignTop
        grid.addWidget(amount_box, 0, 0, top)
        grid.addWidget(_field("Fecha meta (mes y año)", self.target), 0, 1, top)
        grid.addWidget(_field("Saldo de partida", self.base), 1, 0, top)
        grid.addWidget(_field("Fecha de inicio", self.start), 1, 1, top)
        grid.addWidget(_field("Sueldo mensual", self.salary, "Llega el último día hábil del mes"), 2, 0, top)
        grid.addWidget(_field("Umbral de alerta", self.threshold), 2, 1, top)
        fl.addLayout(grid)
        self.voice = QCheckBox("Aviso por voz cuando superes el 100% del límite")
        fl.addWidget(self.voice)
        btns = QHBoxLayout()
        save = QPushButton("Guardar objetivo")
        save.setObjectName("Primary")
        save.clicked.connect(self._save)
        btns.addWidget(save)
        self.saved_lbl = label("", "Muted")
        btns.addWidget(self.saved_lbl)
        btns.addStretch(1)
        fl.addLayout(btns)
        fl.addStretch(1)
        row.addWidget(form_panel, 6)

        calc = Panel()
        cl = QVBoxLayout(calc)
        cl.setContentsMargins(24, 20, 24, 20)
        cl.setSpacing(4)
        cl.addWidget(label("Cómo se calculan tus límites", "H2"))
        self.calc_rows: list[tuple] = []
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
        for key, text in (("remaining", "Falta para la meta (al iniciar el mes)"), ("months", "÷ Meses restantes"),
                          ("required", "= Ahorro requerido este mes"), ("income", "Ingresos del mes"),
                          ("budget", "= Presupuesto de gasto del mes"), ("daily", "Disponible ÷ días restantes"),
                          ("weekly", "Límite semanal (lun–dom)")):
            v = label("—", "Body")
            v.setAlignment(Qt.AlignmentFlag.AlignRight)
            form.addRow(label(text, "Caption"), v)
            self.calc_rows.append((key, v))
        cl.addSpacing(8)
        cl.addLayout(form)
        cl.addSpacing(10)
        cl.addWidget(label("El límite diario se recalcula cada día: si gastas menos, los días siguientes tienes más margen; "
                           "si te excedes, el exceso se reparte entre los días que quedan del mes. En el primer mes "
                           "(desde la fecha de inicio) el sueldo y el ahorro requerido se prorratean.", "Muted", wrap=True))
        cl.addStretch(1)
        row.addWidget(calc, 5)
        self.root.addLayout(row)
        self.root.addStretch(1)

    def refresh(self, ctx: Context) -> None:
        self.ctx = ctx
        raw, st, snap = ctx.raw, ctx.settings, ctx.snap
        self.name.setText(st.goal_name)
        self.amount.setText(str(st.goal_amount))
        t = st.target_date or date(date.today().year + 2, 12, 31)
        self.target.setDate(QDate(t.year, t.month, 1))
        self.base.setText(str(st.base_balance))
        self.start.setDate(QDate(st.start_date.year, st.start_date.month, st.start_date.day))
        self.salary.setText(str(st.salary))
        self.threshold.setValue(round(st.threshold * 100))
        self.voice.setChecked(bool(raw.get("voice", True)))
        values = {}
        if snap.required_month is not None:
            from datetime import timedelta
            from ..budget import saved_on
            period_start = max(snap.today.replace(day=1), st.start_date)
            values = {
                "remaining": clp(max(0, st.goal_amount - saved_on(st, ctx.ledger, period_start - timedelta(days=1)))),
                "months": str(snap.months_left),
                "required": clp(snap.required_month),
                "income": clp(snap.month_income),
                "budget": clp(snap.month_budget),
                "daily": f"{clp(snap.daily_limit)} / día",
                "weekly": clp(snap.weekly_limit),
            }
        for key, v in self.calc_rows:
            v.setText(values.get(key, "Falta la fecha meta" if key == "months" else "—"))
            if key == "daily":
                v.setStyleSheet(f"color: {theme.WARN}; font-weight: 600;")

    def _save(self) -> None:
        if not self.ctx:
            return
        q = self.target.date()
        target = month_end(date(q.year(), q.month(), 1))
        goal = parse_digits(self.amount.text())
        if goal <= 0:
            self.amount.setFocus()
            return
        self.ctx.store.save_settings({
            "goal_name": self.name.text().strip() or "Mi objetivo",
            "goal_amount": goal,
            "target_date": target.isoformat(),
            "base_balance": parse_digits(self.base.text()),
            "start_date": _qdate(self.start).isoformat(),
            "salary": parse_digits(self.salary.text()),
            "threshold": self.threshold.value() / 100,
            "voice": self.voice.isChecked(),
        })
        self.saved_lbl.setText("Guardado")
        self.changed.emit()


# --------------------------------------------------------------------------
class SettingsPage(_Page):
    test_alert = Signal(int)
    sync_requested = Signal()

    def __init__(self):
        super().__init__()
        self.root.addLayout(_page_header("Ajustes", "Conexiones y alertas"))

        g = Panel()
        gl = QVBoxLayout(g)
        gl.setContentsMargins(24, 20, 24, 20)
        gl.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(label("Gmail", "H2"))
        self.gmail_badge = label("", "Badge")
        top.addWidget(self.gmail_badge)
        top.addStretch(1)
        gl.addLayout(top)
        self.gmail_text = label("", "Body", wrap=True)
        gl.addWidget(self.gmail_text)
        gb = QHBoxLayout()
        self.pick_btn = QPushButton("1. Elegir credentials.json…")
        self.pick_btn.clicked.connect(self._pick_credentials)
        self.connect_btn = QPushButton("2. Conectar Gmail")
        self.connect_btn.setObjectName("Primary")
        self.connect_btn.clicked.connect(self._connect)
        self.disconnect_btn = QPushButton("Desconectar")
        self.disconnect_btn.clicked.connect(self._disconnect)
        self.sync_btn = QPushButton("Sincronizar ahora")
        self.sync_btn.clicked.connect(self.sync_requested.emit)
        for b in (self.pick_btn, self.connect_btn, self.sync_btn, self.disconnect_btn):
            gb.addWidget(b)
        gb.addStretch(1)
        gl.addLayout(gb)
        gl.addWidget(label("Permiso de solo lectura (gmail.readonly). Solo se consultan los avisos de bancochile.cl y "
                           "bancoestado.cl, con las mismas reglas que el widget \"Ahorro terreno\". El token queda en tu Mac.",
                           "Muted", wrap=True))
        self.root.addWidget(g)

        a = Panel()
        al = QVBoxLayout(a)
        al.setContentsMargins(24, 20, 24, 20)
        al.setSpacing(10)
        top2 = QHBoxLayout()
        top2.addWidget(label("Sincronización en segundo plano", "H2"))
        self.agent_badge = label("", "Badge")
        top2.addWidget(self.agent_badge)
        top2.addStretch(1)
        al.addLayout(top2)
        self.agent_text = label("", "Body", wrap=True)
        al.addWidget(self.agent_text)
        ab = QHBoxLayout()
        self.agent_btn = QPushButton()
        self.agent_btn.clicked.connect(self._toggle_agent)
        ab.addWidget(self.agent_btn)
        ab.addStretch(1)
        al.addLayout(ab)
        self.root.addWidget(a)

        t = Panel()
        tl = QVBoxLayout(t)
        tl.setContentsMargins(24, 20, 24, 20)
        tl.setSpacing(10)
        tl.addWidget(label("Alertas", "H2"))
        tl.addWidget(label("Al 80% del límite diario o semanal: notificación de macOS, alarma en bucle, el ícono rebota en el "
                           "Dock y aparece un aviso a pantalla completa que solo se cierra escribiendo ENTIENDO. Si sigues "
                           "sobre el umbral, vuelve cada 30 minutos. Al 100% se suma un aviso por voz.", "Body", wrap=True))
        tb = QHBoxLayout()
        b80 = QPushButton("Probar alerta 80%")
        b80.clicked.connect(lambda: self.test_alert.emit(80))
        b100 = QPushButton("Probar alerta 100%")
        b100.setObjectName("Danger")
        b100.clicked.connect(lambda: self.test_alert.emit(100))
        folder = QPushButton("Abrir carpeta de datos")
        folder.clicked.connect(self._open_folder)
        for b in (b80, b100, folder):
            tb.addWidget(b)
        tb.addStretch(1)
        tl.addLayout(tb)
        self.root.addWidget(t)
        self.root.addStretch(1)

    def refresh(self, ctx: Context) -> None:
        self.ctx = ctx
        if ctx.gmail_connected:
            self.gmail_badge.setText("Conectado")
            theme.repolish(self.gmail_badge, "ok")
            self.gmail_text.setText(f"Última sincronización: {ago(ctx.last_sync)}.")
        elif ctx.gmail_configured:
            self.gmail_badge.setText("Falta autorizar")
            theme.repolish(self.gmail_badge, "warn")
            self.gmail_text.setText("credentials.json listo. Presiona \"Conectar Gmail\": se abrirá el navegador para "
                                    "que autorices el acceso de solo lectura.")
        else:
            self.gmail_badge.setText("Sin conectar")
            theme.repolish(self.gmail_badge, "warn")
            self.gmail_text.setText("Primero elige el archivo credentials.json que descargaste de Google Cloud "
                                    "(la guía está en el README, sección \"Conectar Gmail\").")
        self.connect_btn.setEnabled(ctx.gmail_configured and not ctx.gmail_connected)
        self.disconnect_btn.setEnabled(ctx.gmail_connected)
        self.sync_btn.setEnabled(ctx.gmail_connected)

        if ctx.agent_installed:
            self.agent_badge.setText("Activo")
            theme.repolish(self.agent_badge, "ok")
            self.agent_text.setText("Un servicio de macOS revisa Gmail cada 5 minutos, aunque la app esté cerrada, y lanza "
                                    "las alertas. Al abrir Titanio, ya está al día.")
            self.agent_btn.setText("Desactivar servicio")
        else:
            self.agent_badge.setText("Inactivo")
            theme.repolish(self.agent_badge, "warn")
            self.agent_text.setText("Mientras la app esté abierta, sincroniza cada 5 minutos. Activa el servicio para "
                                    "sincronizar y recibir alertas también con la app cerrada.")
            self.agent_btn.setText("Activar servicio (recomendado)")
        self.agent_btn.setObjectName("" if ctx.agent_installed else "Primary")
        theme.repolish(self.agent_btn)

    def _pick_credentials(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elige credentials.json", "", "JSON (*.json)")
        if path:
            from pathlib import Path
            gmail_client.install_client_secret(Path(path))
            self.changed.emit()

    def _connect(self) -> None:
        from .worker import Worker

        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Esperando autorización en el navegador…")
        self._worker = Worker(gmail_client.connect_interactive, self)
        self._worker.done.connect(self._connected)
        self._worker.start()

    def _connected(self, _result, error: str) -> None:
        self.connect_btn.setText("2. Conectar Gmail")
        if error:
            QMessageBox.warning(self, "Gmail", f"No se pudo conectar Gmail:\n{error}")
        self.changed.emit()
        if not error:
            self.sync_requested.emit()

    def _disconnect(self) -> None:
        gmail_client.disconnect()
        self.changed.emit()

    def _toggle_agent(self) -> None:
        try:
            if agent.is_installed():
                agent.uninstall()
            else:
                agent.install()
        except Exception as e:
            QMessageBox.warning(self, "Servicio", f"No se pudo cambiar el servicio:\n{e}")
        self.changed.emit()

    def _open_folder(self) -> None:
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(paths.app_dir())])
