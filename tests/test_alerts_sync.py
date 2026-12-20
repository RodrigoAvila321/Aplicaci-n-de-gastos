from dataclasses import dataclass
from datetime import date, datetime

from titanio import alerts
from titanio.budget import Ledger, Settings, compute
from titanio.db import Store
from titanio.sync import run_sync


def make_settings():
    return Settings.from_dict({"goal_name": "Terreno", "goal_amount": 20_000_000, "start_date": "2026-12-17",
                               "base_balance": 1_406_085, "salary": 1_820_000, "target_date": "2028-12-31"})


def test_alertas_80_y_100_con_reaviso(tmp_path):
    s = make_settings()
    store = Store(tmp_path / "t.db")
    d = date(2026, 12, 22)
    base = compute(s, Ledger(), d)
    t = datetime(2026, 12, 22, 12, tzinfo=s.tz).timestamp()
    led = Ledger.build(s, [(t, int(base.daily_limit * 0.85))], [])
    snap = compute(s, led, d)
    c = alerts.candidates(snap)
    assert [(a.period, a.level) for a in c] == [("dia", 80)]
    assert alerts.claim(store, c, now=1000) == c
    assert alerts.claim(store, c, now=1100) == []          # sigue visible, sin reconocer
    alerts.acknowledge(store, c, now=1200)
    assert alerts.claim(store, c, now=1200 + 60) == []      # reconocida hace poco
    assert alerts.claim(store, c, now=1200 + 1800) == c     # vuelve a los 30 min
    led2 = Ledger.build(s, [(t, int(base.daily_limit * 1.2))], [])
    c2 = alerts.candidates(compute(s, led2, d))
    assert alerts.claim(store, c2, now=1200 + 1801)[0].level == 100   # sube a 100%: avisa de inmediato


@dataclass
class Info:
    id: str
    ts: float
    subject: str
    snippet: str
    sender: str
    labels: list

    @property
    def link(self):
        return "https://mail.google.com/mail/u/0/#all/" + self.id


class FakeSource:
    def __init__(self, msgs, bodies):
        self.msgs, self.bodies, self.queries = msgs, bodies, []

    def list_ids(self, q):
        self.queries.append(q)
        return list(self.msgs)

    def metadata(self, i):
        return self.msgs[i]

    def body_text(self, i):
        return self.bodies[i]


def test_sync_guarda_y_no_duplica(tmp_path):
    s = make_settings()
    store = Store(tmp_path / "t.db")
    t = s.start_ts() + 86400
    msgs = {
        "a": Info("a", t, "Compra", "compra por $12.990 en LIDER EXPRESS el 18/12", "x@bancochile.cl", []),
        "b": Info("b", t, "Abono", "Recibiste $10.000", "x@bancoestado.cl", []),
        "c": Info("c", t, "Transferencia de fondos", "", "x@bancoestado.cl", []),
        "old": Info("old", s.start_ts() - 10, "Compra", "compra por $1.000 en X", "x@bancochile.cl", []),
    }
    src = FakeSource(msgs, {"c": "| Monto | $5.000 |\nDestino\n| Nombre y Apellido | ANA DIAZ |"})
    r = run_sync(store, src, s, now=t + 100)
    assert sorted(r.new_expenses) == [("Lider Express", 12990), ("Transf. a Ana Diaz", 5000)]
    r2 = run_sync(store, src, s, now=t + 400)
    assert r2.new_expenses == [] and r2.checked == 0
    assert {e.bank for e in store.expenses()} == {"Banco de Chile", "BancoEstado"}
