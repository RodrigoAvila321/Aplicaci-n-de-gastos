from datetime import date, datetime, timedelta

import pytest

from titanio.budget import Ledger, Settings, compute, daily_history, savings_series
from titanio.calendar_cl import payday, paydays_between
from titanio.money import clp, millions, parse_digits, span_months


def settings(target="2028-12-31"):
    return Settings.from_dict({"goal_name": "Compra de un terreno", "goal_amount": 20_000_000,
                               "start_date": "2026-12-17", "base_balance": 1_406_085, "salary": 1_820_000,
                               "target_date": target})


def ts(d: date, h=12):
    s = settings()
    return datetime(d.year, d.month, d.day, h, tzinfo=s.tz).timestamp()


def test_paydays():
    assert payday(2026, 12) == date(2026, 12, 30)   # 31-12 es feriado bancario
    assert payday(2027, 1) == date(2027, 1, 29)     # 31 es domingo
    assert paydays_between(date(2026, 12, 17), date(2027, 2, 1)) == [date(2026, 12, 30), date(2027, 1, 29)]


def test_money():
    assert clp(1406085) == "$1.406.085"
    assert clp(-2750) == "-$2.750"
    assert millions(8_450_000) == "$8,45 M"
    assert parse_digits("$30.000.000") == 30_000_000
    assert span_months(14) == "1 año 2 meses"


def test_ahorro_como_widget():
    s = settings()
    led = Ledger.build(s, [(ts(date(2026, 12, 18)), 100_000), (ts(date(2026, 12, 31)), 20_000)], [(date(2027, 1, 5), 50_000)])
    snap = compute(s, led, date(2027, 1, 10))
    assert snap.salaries_paid == 1
    assert snap.saved_widget == 1_406_085 + 1_820_000 - 120_000
    assert snap.saved == snap.saved_widget + 50_000


def test_limite_diario_sin_gastos():
    s = settings()
    snap = compute(s, Ledger(), date(2026, 12, 20))
    prorate = 15 / 31
    required = (20_000_000 - 1_406_085) / (24 + prorate) * prorate
    income = 1_820_000 * prorate
    assert snap.months_left == 25
    assert snap.required_month == pytest.approx(required)
    assert snap.daily_limit == pytest.approx((income - required) / 12)
    # domingo 20-12: la semana termina hoy
    assert snap.weekly_limit == pytest.approx(snap.daily_limit)


def test_limite_se_recalcula_con_gastos():
    s = settings()
    d = date(2026, 12, 22)
    led0 = Ledger()
    led = Ledger.build(s, [(ts(date(2026, 12, 21)), 50_000), (ts(d), 10_000)], [])
    a, b = compute(s, led0, d), compute(s, led, d)
    assert b.daily_limit == pytest.approx(a.daily_limit - 50_000 / 10)
    assert b.spent_today == 10_000 and b.spent_week == 60_000
    assert b.weekly_limit == pytest.approx(50_000 + b.daily_limit * 6)


def test_sin_fecha_meta_no_hay_limites():
    snap = compute(settings(target=None), Ledger(), date(2026, 12, 20))
    assert snap.target_missing and snap.daily_limit is None and snap.weekly_limit is None


def test_meses_para_la_meta():
    s = settings()
    led = Ledger.build(s, [(ts(date(2026, 12, 18)), 300_000)], [])
    now = datetime(2027, 1, 16, 12, tzinfo=s.tz)
    snap = compute(s, led, now.date(), now)
    monthly = 300_000 / ((now.timestamp() - s.start_ts()) / 86400) * 30
    import math
    assert snap.months_to_goal == math.ceil((20_000_000 - snap.saved) / (1_820_000 - monthly))


def test_series():
    s = settings()
    led = Ledger.build(s, [(ts(date(2026, 12, 18)), 1000)], [])
    series = savings_series(s, led, date(2026, 12, 20))
    assert [v for _, v in series] == [1_406_085, 1_405_085, 1_405_085, 1_405_085]
    hist = daily_history(s, led, date(2026, 12, 20), 14)
    assert hist[0][0] == date(2026, 12, 17) and len(hist) == 4
