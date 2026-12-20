"""Prueba de humo: la interfaz se construye, se llena con datos y se dibuja sin caerse."""
import os
from datetime import datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def qapp():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_ventana_y_alerta(qapp):
    from titanio.alerts import Alert
    from titanio.db import Store
    from titanio.ui import app as A
    from titanio.ui.alert_overlay import AlertOverlay

    store = Store()
    store.save_settings({"target_date": "2028-12-31"})
    tz = A.load(store)[0].tz
    store.add_expense("x1", datetime(2026, 12, 18, 12, tzinfo=tz).timestamp(), "Copec", 25400, "BancoEstado", "gmail")
    store.close()

    A.Controller._startup = lambda self, show: None
    qapp.setStyleSheet(A.theme.QSS)
    assert not A.app_icon().isNull()
    ctrl = A.Controller(qapp, False)
    for key in ("panel", "gastos", "ingresos", "objetivo", "ajustes"):
        ctrl.window.show_page(key)
        qapp.processEvents()
        assert not ctrl.window.grab().isNull()

    ov = AlertOverlay()
    ov._present = lambda: None
    ov.show_alerts([Alert("dia:x", "dia", 100, 1.2, 12000, 10000)], "Terreno", voice=False)
    ov.resize(1200, 800)
    ov.show()
    qapp.processEvents()
    assert not ov.grab().isNull()
    got = []
    ov.acknowledged.connect(got.append)
    ov.input.setText("no")
    ov._confirm()
    assert got == [] and not ov.btn.isEnabled()
    ov.input.setText("entiendo")
    ov._confirm()
    assert len(got) == 1 and not ov.isVisible()
    ctrl.window.close()
    ctrl.server.close()
