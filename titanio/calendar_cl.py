"""Feriados y día de pago, idénticos a los del widget "Ahorro terreno".

El sueldo llega el último día hábil del mes; el 31-12 se trata como feriado bancario.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

FIXED = {"01-01", "05-01", "05-21", "06-29", "07-16", "08-15", "09-18", "09-19",
         "10-12", "10-31", "11-01", "12-08", "12-25", "12-31"}


def easter(year: int) -> date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    x = h + l - 7 * m + 114
    return date(year, x // 31, x % 31 + 1)


def is_holiday(day: date) -> bool:
    e = easter(day.year)
    return day.strftime("%m-%d") in FIXED or day in (e - timedelta(days=2), e - timedelta(days=1))


def payday(year: int, month: int) -> date:
    for n in range(calendar.monthrange(year, month)[1], 0, -1):
        d = date(year, month, n)
        if d.weekday() < 5 and not is_holiday(d):
            return d
    return date(year, month, 1)


def paydays_between(start: date, end: date) -> list[date]:
    """Días de pago p con start <= p <= end."""
    out: list[date] = []
    y, m = start.year, start.month
    while date(y, m, 1) <= end:
        p = payday(y, m)
        if start <= p <= end:
            out.append(p)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_end(day: date) -> date:
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])
