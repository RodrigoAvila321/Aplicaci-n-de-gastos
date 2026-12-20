"""Pantalla principal."""
from __future__ import annotations

from datetime import timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ..budget import daily_history, ideal_series, savings_series
from ..calendar_cl import paydays_between
from ..money import clp, span_months
from . import theme
from .charts import DailyChart, ProgressChart
from .context import Context, day_short, month_year, when
from .widgets import ChromeLabel, DataTable, KpiCard, Panel, eyebrow, icon, label, metric_bar, set_bar


class Dashboard(QWidget):
    sync_requested = Signal()
    go_to = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 32)
        root.setSpacing(20)

        # Aviso de configuración pendiente
        self.banner = Panel()
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(18, 12, 12, 12)
        self.banner_text = label("", "Body", wrap=True)
        bl.addWidget(self.banner_text, 1)
        self.banner_btn = QPushButton("Ir a Ajustes")
        bl.addWidget(self.banner_btn)
        self.banner_btn.clicked.connect(lambda: self.go_to.emit(self.banner_btn.property("target") or "ajustes"))
        root.addWidget(self.banner)

        # Encabezado: objetivo principal
        head = QHBoxLayout()
        head.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(eyebrow("Objetivo principal", theme.STEEL, 12))
        self.goal_title = ChromeLabel("", 38)
        left.addWidget(self.goal_title)
        left.addSpacing(4)
        self.goal_bar = metric_bar(big=True)
        self.goal_bar.setMaximumWidth(560)
        left.addWidget(self.goal_bar)
        self.goal_text = label("", "Body", wrap=True)
        left.addWidget(self.goal_text)
        self.goal_sub = label("", "Caption", wrap=True)
        left.addWidget(self.goal_sub)
        head.addLayout(left, 1)
        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.sync_btn = QPushButton(" Sincronizar Gmail")
        self.sync_btn.setIcon(icon("sync", theme.TEXT))
        self.sync_btn.clicked.connect(self.sync_requested.emit)
        add = QPushButton("+ Registrar ingreso")
        add.setObjectName("Primary")
        add.clicked.connect(lambda: self.go_to.emit("ingresos"))
        btns.addWidget(self.sync_btn)
        btns.addWidget(add)
        bw = QWidget()
        bw.setLayout(btns)
        head.addWidget(bw, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(head)

        # Indicadores
        grid = QGridLayout()
        grid.setSpacing(16)
        self.k_day = KpiCard("Gasto de hoy")
        self.k_week = KpiCard("Gasto semanal")
        self.k_month = KpiCard("Gastado este mes")
        self.k_req = KpiCard("Ahorro requerido / mes", with_bar=False)
        for i, k in enumerate((self.k_day, self.k_week, self.k_month, self.k_req)):
            grid.addWidget(k, 0, i)
            grid.setColumnStretch(i, 1)
        root.addLayout(grid)

        # Gráficos
        charts = QHBoxLayout()
        charts.setSpacing(16)
        p1 = Panel()
        l1 = QVBoxLayout(p1)
        l1.setContentsMargins(20, 18, 20, 12)
        t1 = QHBoxLayout()
        t1.addWidget(label("Progreso hacia la meta", "H2"))
        t1.addStretch(1)
        t1.addWidget(self._legend("Ahorro real", "#ECEFF2", dashed=False))
        t1.addWidget(self._legend("Trayectoria ideal", theme.STEEL, dashed=True))
        l1.addLayout(t1)
        self.progress_chart = ProgressChart()
        l1.addWidget(self.progress_chart, 1)
        charts.addWidget(p1, 3)

        p2 = Panel()
        l2 = QVBoxLayout(p2)
        l2.setContentsMargins(20, 18, 20, 12)
        l2.addWidget(label("Gasto diario vs límite", "H2"))
        self.daily_sub = label("", "Caption")
        l2.addWidget(self.daily_sub)
        self.daily_chart = DailyChart()
        l2.addWidget(self.daily_chart, 1)
        lg = QHBoxLayout()
        lg.addWidget(self._legend("Gasto", theme.SILVER, False))
        lg.addWidget(self._legend("Límite", theme.WARN, True))
        lg.addWidget(self._legend("Exceso", theme.DANGER, False, dot=True))
        lg.addStretch(1)
        l2.addLayout(lg)
        charts.addWidget(p2, 2)
        root.addLayout(charts)

        # Movimientos
        p3 = Panel()
        l3 = QVBoxLayout(p3)
        l3.setContentsMargins(20, 18, 20, 14)
        t3 = QHBoxLayout()
        t3.addWidget(label("Últimos movimientos", "H2"))
        t3.addStretch(1)
        more = QPushButton("Ver todos →")
        more.setObjectName("Link")
        more.clicked.connect(lambda: self.go_to.emit("gastos"))
        t3.addWidget(more)
        l3.addLayout(t3)
        self.table = DataTable(["Fecha", "Detalle", "Banco", "Origen", "Monto"])
        self.table.fit_to_rows()
        l3.addWidget(self.table)
        root.addWidget(p3)
        root.addStretch(1)

    @staticmethod
    def _legend(text: str, color: str, dashed: bool, dot: bool = False) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(8, 0, 0, 0)
        lay.setSpacing(6)
        mark = label("")
        if dot:
            mark.setFixedSize(8, 8)
            mark.setStyleSheet(f"background: {color}; border-radius: 4px;")
        else:
            mark.setFixedSize(16, 3)
            style = "dashed" if dashed else "solid"
            mark.setStyleSheet(f"border-top: 2px {style} {color};")
        lay.addWidget(mark, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(label(text, "Caption"))
        return w

    def set_syncing(self, on: bool) -> None:
        self.sync_btn.setEnabled(not on)
        self.sync_btn.setText(" Sincronizando…" if on else " Sincronizar Gmail")

    def refresh(self, ctx: Context) -> None:
        s, snap, st = ctx.snap, ctx.snap, ctx.settings

        # Aviso
        if not ctx.gmail_connected:
            self.banner_text.setText("Conecta Gmail para leer automáticamente los avisos de compras de "
                                     "Banco de Chile y BancoEstado.")
            self.banner_btn.setText("Conectar Gmail")
            self.banner_btn.setProperty("target", "ajustes")
            self.banner.set_state("warn")
            self.banner.show()
        elif snap.target_missing:
            self.banner_text.setText("Define tu fecha meta para calcular tus límites diario y semanal.")
            self.banner_btn.setText("Definir fecha meta")
            self.banner_btn.setProperty("target", "objetivo")
            self.banner.set_state("warn")
            self.banner.show()
        else:
            self.banner.hide()

        # Encabezado
        self.goal_title.setText(st.goal_name)
        set_bar(self.goal_bar, snap.share, "goal")
        pct = f"{snap.share * 100:.1f}".replace(".", ",")
        self.goal_text.setText(f"<b style='color:#F2F5F8'>{clp(snap.saved)}</b> de {clp(st.goal_amount)} · {pct}%"
                               + (f" · meta {month_year(st.target_date)}" if st.target_date else ""))
        if snap.months_to_goal == 0:
            pace = "¡Meta lograda!"
        elif snap.months_to_goal is None:
            pace = "A este ritmo tu gasto supera al sueldo"
        else:
            pace = f"Faltan {span_months(snap.months_to_goal)} para tu terreno a tu ritmo actual"
        extra = f" · incluye {clp(snap.extras_total)} de ingresos extra (el widget del iPhone no los cuenta)" if snap.extras_total else ""
        self.goal_sub.setText(f"{pace} · Gastado desde {day_short(st.start_date)}: {clp(snap.spent_total)}{extra}")

        th = st.threshold
        # Hoy
        self.k_day.value.setText(clp(snap.spent_today))
        if snap.daily_limit is None:
            set_bar(self.k_day.bar, 0)
            self.k_day.set_badge(None)
            self.k_day.caption.setText("Define tu fecha meta para ver el límite")
            self.k_day.set_state("")
        else:
            r = snap.daily_ratio
            state = theme.state_for(r, th)
            set_bar(self.k_day.bar, r, state)
            self.k_day.set_badge(f"{round(min(r, 9.99) * 100)}%", state)
            self.k_day.set_state(state)
            left = snap.daily_limit - snap.spent_today
            tail = f"quedan {clp(left)}" if left >= 0 else f"te pasaste por {clp(-left)}"
            self.k_day.caption.setText(f"Límite diario {clp(snap.daily_limit)} · {tail}")

        # Semana
        self.k_week.value.setText(clp(snap.spent_week))
        week_end = snap.week_start + timedelta(days=6)
        if snap.weekly_limit is None:
            set_bar(self.k_week.bar, 0)
            self.k_week.set_badge(None)
            self.k_week.caption.setText(f"Semana lun {snap.week_start.day} – dom {week_end.day}")
            self.k_week.set_state("")
        else:
            r = snap.weekly_ratio
            state = theme.state_for(r, th)
            set_bar(self.k_week.bar, r, state)
            self.k_week.set_badge(f"{round(min(r, 9.99) * 100)}%", state)
            self.k_week.set_state(state)
            self.k_week.caption.setText(f"Límite semanal {clp(snap.weekly_limit)} · lun {snap.week_start.day} – dom {week_end.day}")

        # Mes
        self.k_month.value.setText(clp(snap.spent_month))
        if snap.month_budget is None:
            set_bar(self.k_month.bar, 0)
            self.k_month.caption.setText(f"{snap.days_left_month} días restantes")
        else:
            r = snap.spent_month / snap.month_budget if snap.month_budget > 0 else (9.99 if snap.spent_month else 0)
            state = theme.state_for(r, th)
            set_bar(self.k_month.bar, r, state)
            self.k_month.set_badge(f"{round(min(r, 9.99) * 100)}%", state)
            self.k_month.caption.setText(f"Presupuesto {clp(max(0, snap.month_budget))} · disponible "
                                         f"{clp(snap.available_month)} · {snap.days_left_month} días")

        # Ahorro requerido
        if snap.required_month is None:
            self.k_req.value.setText("—")
            self.k_req.caption.setText("Define tu fecha meta en Objetivo")
        else:
            self.k_req.value.setText(clp(snap.required_month))
            self.k_req.caption.setText(f"Para llegar a {clp(st.goal_amount)} en {month_year(st.target_date)} "
                                       f"({snap.months_left} meses)")
            if snap.month_budget is not None and snap.month_budget < 0:
                self.k_req.caption.setText(self.k_req.caption.text() + ". Tus ingresos no alcanzan: revisa la fecha meta.")
                self.k_req.set_state("danger")
            else:
                self.k_req.set_state("")

        # Gráficos
        self.progress_chart.update_data(savings_series(st, ctx.ledger, snap.today), ideal_series(st), st.goal_amount)
        hist = daily_history(st, ctx.ledger, snap.today, 14)
        over = sum(1 for _, sp, lim in hist if lim is not None and sp > lim)
        self.daily_sub.setText(f"Últimos {len(hist)} días · " + (f"{over} sobre el límite" if over else "sin excesos"))
        self.daily_chart.update_data(hist)

        # Movimientos
        rows = []
        for e in ctx.store.expenses(st.start_ts())[:12]:
            rows.append((e.ts, [
                (when(e.ts, st), {"color": theme.TEXT_2}),
                (e.merchant, {"bold": True, "color": theme.TEXT_3 if e.ignored else theme.TEXT}),
                (e.bank or "—", {"color": "#C9D1D9"}),
                ("Descartado" if e.ignored else "Gmail" if e.source == "gmail" else "Manual",
                 {"color": theme.TEXT_3 if e.ignored else "#A9C9E6" if e.source == "gmail" else "#C9D1D9"}),
                (f"−{clp(e.amount)}", {"align": "right", "color": theme.TEXT_3 if e.ignored else theme.TEXT}),
            ]))
        from datetime import datetime
        for inc in ctx.store.incomes():
            t = datetime(inc.day.year, inc.day.month, inc.day.day, 8, tzinfo=st.tz).timestamp()
            rows.append((t, [(day_short(inc.day), {"color": theme.TEXT_2}), (inc.description, {"bold": True}),
                             ("—", {"color": "#C9D1D9"}), (f"Ingreso · {inc.kind}", {"color": theme.OK}),
                             (f"+{clp(inc.amount)}", {"align": "right", "color": theme.OK})]))
        for p in paydays_between(st.start_date, snap.today):
            t = datetime(p.year, p.month, p.day, 8, tzinfo=st.tz).timestamp()
            rows.append((t, [(day_short(p), {"color": theme.TEXT_2}), ("Sueldo", {"bold": True}),
                             ("—", {"color": "#C9D1D9"}), ("Ingreso · automático", {"color": theme.OK}),
                             (f"+{clp(st.salary)}", {"align": "right", "color": theme.OK})]))
        rows.sort(key=lambda r: r[0], reverse=True)
        self.table.set_rows([cells for _, cells in rows[:8]])
