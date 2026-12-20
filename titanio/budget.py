"""Cálculo del ahorro y de los límites diario y semanal.

Ahorro (igual que el widget "Ahorro terreno"):
    ahorro = saldo de partida + sueldos recibidos − total gastado (+ ingresos extra, solo en el Mac)
    gasto mensual estimado = total gastado ÷ días desde el inicio × 30
    meses para la meta = (meta − ahorro) ÷ (sueldo − gasto mensual), hacia arriba

Límites (plan aprobado: monto + fecha meta):
    ahorro requerido del mes = lo que falta al iniciar el mes ÷ meses que quedan hasta la fecha meta
    presupuesto del mes      = ingresos del mes − ahorro requerido
    límite diario            = (presupuesto − gastado en el mes antes de hoy) ÷ días que quedan del mes
    límite semanal           = gastado en la semana antes de hoy + límite diario × días que quedan de la semana
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from .calendar_cl import month_end, paydays_between


@dataclass(frozen=True)
class Settings:
    goal_name: str
    goal_amount: int
    start_date: date
    base_balance: int
    salary: int
    target_date: date | None
    threshold: float = 0.8
    timezone: str = "America/Santiago"

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Settings":
        t = d.get("target_date")
        return cls(
            goal_name=str(d["goal_name"]),
            goal_amount=int(d["goal_amount"]),
            start_date=date.fromisoformat(d["start_date"]),
            base_balance=int(d["base_balance"]),
            salary=int(d["salary"]),
            target_date=date.fromisoformat(t) if t else None,
            threshold=float(d.get("threshold", 0.8)),
            timezone=str(d.get("timezone", "America/Santiago")),
        )

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def start_ts(self) -> float:
        return datetime.combine(self.start_date, datetime.min.time(), self.tz).timestamp()


@dataclass
class Ledger:
    """Gastos por día y extras por día, desde la fecha de inicio."""
    spent: dict[date, int] = field(default_factory=dict)
    extras: dict[date, int] = field(default_factory=dict)

    @classmethod
    def build(cls, settings: Settings, expenses: Iterable[tuple[float, int]],
              extras: Iterable[tuple[date, int]]) -> "Ledger":
        led = cls()
        tz = settings.tz
        for ts, amount in expenses:
            d = datetime.fromtimestamp(ts, tz).date()
            if d >= settings.start_date:
                led.spent[d] = led.spent.get(d, 0) + int(amount)
        for d, amount in extras:
            if d >= settings.start_date:
                led.extras[d] = led.extras.get(d, 0) + int(amount)
        return led

    def spent_between(self, a: date, b: date) -> int:
        """Gasto con a <= día <= b."""
        return sum(v for d, v in self.spent.items() if a <= d <= b)

    def extras_between(self, a: date, b: date) -> int:
        return sum(v for d, v in self.extras.items() if a <= d <= b)


@dataclass
class Snapshot:
    today: date
    saved: int                 # ahorro en el Mac (incluye extras)
    saved_widget: int          # ahorro como lo calcula el widget (sin extras)
    extras_total: int
    spent_total: int
    spent_month: int
    spent_today: int
    spent_week: int
    salaries_paid: int
    share: float               # avance hacia la meta, 0..1
    months_to_goal: int | None  # a tu ritmo actual; None si el gasto supera al sueldo
    monthly_spend_estimate: float
    target_missing: bool
    months_left: int | None
    required_month: float | None
    month_income: float | None
    month_budget: float | None
    available_month: float | None
    days_left_month: int
    daily_limit: float | None
    weekly_limit: float | None
    week_start: date

    @property
    def daily_ratio(self) -> float:
        return ratio(self.spent_today, self.daily_limit)

    @property
    def weekly_ratio(self) -> float:
        return ratio(self.spent_week, self.weekly_limit)


def ratio(spent: float, limit: float | None) -> float:
    if limit is None:
        return 0.0
    if limit <= 0:
        return 0.0 if spent <= 0 else 9.99
    return spent / limit


def saved_on(settings: Settings, ledger: Ledger, day: date, with_extras: bool = True) -> int:
    """Ahorro al cierre de 'day'."""
    start = settings.start_date
    if day < start:
        return settings.base_balance
    v = (settings.base_balance + len(paydays_between(start, day)) * settings.salary
         - ledger.spent_between(start, day))
    if with_extras:
        v += ledger.extras_between(start, day)
    return v


def compute(settings: Settings, ledger: Ledger, today: date, now: datetime | None = None) -> Snapshot:
    start = settings.start_date
    now = now or datetime.combine(today, datetime.min.time(), settings.tz) + timedelta(hours=12)

    spent_total = ledger.spent_between(start, today)
    extras_total = ledger.extras_between(start, today)
    salaries = len(paydays_between(start, today))
    saved_widget = settings.base_balance + salaries * settings.salary - spent_total
    saved = saved_widget + extras_total

    days_since = max(1.0, (now.timestamp() - settings.start_ts()) / 86400)
    monthly_spend = spent_total / days_since * 30
    net = settings.salary - monthly_spend
    if saved >= settings.goal_amount:
        months_to_goal: int | None = 0
    elif net > 0:
        months_to_goal = math.ceil((settings.goal_amount - saved) / net)
    else:
        months_to_goal = None

    m_start = today.replace(day=1)
    m_end = month_end(today)
    period_start = max(m_start, start)
    days_in_month = (m_end - m_start).days + 1
    prorate = ((m_end - period_start).days + 1) / days_in_month
    days_left = (m_end - today).days + 1
    spent_month = ledger.spent_between(period_start, today)
    spent_today = ledger.spent.get(today, 0) if today >= start else 0
    week_start = today - timedelta(days=today.weekday())
    spent_week = ledger.spent_between(max(week_start, start), today)

    target_missing = settings.target_date is None
    months_left = required = income = budget = available = daily = weekly = None
    if not target_missing:
        t = settings.target_date
        months_left = max(1, (t.year - today.year) * 12 + (t.month - today.month) + 1)
        saved_at_start = saved_on(settings, ledger, period_start - timedelta(days=1))
        remaining = max(0, settings.goal_amount - saved_at_start)
        required = remaining / (months_left - 1 + prorate) * prorate
        income = settings.salary * prorate + ledger.extras_between(period_start, m_end)
        budget = income - required
        spent_before = ledger.spent_between(period_start, today - timedelta(days=1))
        daily = max(0.0, (budget - spent_before) / days_left)
        available = budget - spent_month
        week_before = ledger.spent_between(max(week_start, start), today - timedelta(days=1))
        weekly = week_before + daily * (7 - today.weekday())

    return Snapshot(
        today=today, saved=saved, saved_widget=saved_widget, extras_total=extras_total,
        spent_total=spent_total, spent_month=spent_month, spent_today=spent_today, spent_week=spent_week,
        salaries_paid=salaries, share=max(0.0, min(1.0, saved / settings.goal_amount)) if settings.goal_amount else 0.0,
        months_to_goal=months_to_goal, monthly_spend_estimate=monthly_spend, target_missing=target_missing,
        months_left=months_left, required_month=required, month_income=income, month_budget=budget,
        available_month=available, days_left_month=days_left, daily_limit=daily, weekly_limit=weekly,
        week_start=week_start,
    )


def savings_series(settings: Settings, ledger: Ledger, today: date) -> list[tuple[date, int]]:
    """Ahorro acumulado real, un punto por día desde el inicio."""
    out = []
    d = settings.start_date
    while d <= today:
        out.append((d, saved_on(settings, ledger, d)))
        d += timedelta(days=1)
    return out


def ideal_series(settings: Settings) -> list[tuple[date, float]]:
    """Trayectoria ideal: del saldo de partida al inicio hasta la meta en la fecha meta."""
    if not settings.target_date:
        return []
    return [(settings.start_date, float(settings.base_balance)), (settings.target_date, float(settings.goal_amount))]


def daily_history(settings: Settings, ledger: Ledger, today: date, days: int = 14) -> list[tuple[date, int, float | None]]:
    """(día, gastado, límite de ese día) de los últimos 'days' días."""
    out = []
    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        if d < settings.start_date:
            continue
        snap = compute(settings, ledger, d)
        out.append((d, ledger.spent.get(d, 0), snap.daily_limit))
    return out
