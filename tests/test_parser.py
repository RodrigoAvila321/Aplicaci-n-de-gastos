from titanio.gmail_parser import NEEDS_BODY, Parsed, classify, from_body, gmail_query, html_to_text, title


def test_compra_desde_snippet():
    r = classify("Compra con tarjeta de crédito",
                 "Te informamos que se ha realizado una compra por $12.990 en LIDER EXPRESS el 20/12/2026 13:42",
                 "Banco de Chile <enviodigital@bancochile.cl>")
    assert r == Parsed(12990, "Lider Express")


def test_giro_sin_comercio():
    r = classify("Giro en cajero", "Se realizó un giro por $40.000. Saludos", "BancoEstado <notificaciones@bancoestado.cl>")
    assert r == Parsed(40000, "Giro")


def test_excluye_abonos_y_publicidad():
    assert classify("Abono en tu cuenta", "Recibiste $50.000", "x@bancochile.cl") is None
    assert classify("Compra", "compra por $1.000 en X", "x@bancochile.cl", ["CATEGORY_PROMOTIONS"]) is None
    assert classify("Compra", "compra por $1.000 en X", "BancoEstado <mensajeria@correobancoestado.cl>") is None
    assert classify("Pago anulado", "Pago por $1.000 anulado", "x@bancochile.cl") is None


def test_sin_monto_pide_cuerpo():
    assert classify("Cargo en cuenta", "Se registró un cargo en tu cuenta", "x@bancochile.cl") is NEEDS_BODY


def test_transferencia_a_tercero():
    html = """<html><body><p>Estimado(a): <b>Rodrigo Ávila Pérez</b></p>
    <table><tr><td>Monto</td><td>$150.000</td></tr></table>
    <h3>Destino</h3><table><tr><td>Nombre y Apellido</td><td>JUAN PEREZ SOTO</td></tr></table></body></html>"""
    assert classify("Transferencia de fondos", "Comprobante", "x@bancochile.cl") is NEEDS_BODY
    assert from_body(html_to_text(html), "Transferencia") == Parsed(150000, "Transf. a Juan Perez")


def test_transferencia_a_cuenta_propia_no_cuenta():
    html = """<p>Estimado(a): <strong>Rodrigo Avila</strong></p>
    <table><tr><td>Monto total</td><td>$300.000</td></tr></table>
    <p>Destino</p><table><tr><td>Nombre y Apellido</td><td>Rodrigo Ávila Pérez</td></tr></table>"""
    assert from_body(html_to_text(html)) is None


def test_pago_de_comercio():
    html = "<table><tr><td>Comercio</td><td>ENEL DISTRIBUCION</td></tr><tr><td>Monto</td><td>$ 23.450</td></tr></table>"
    assert from_body(html_to_text(html)) == Parsed(23450, "Pago Enel Distribucion")


def test_query_igual_al_widget():
    q = gmail_query(1797476400.5)
    assert q == "{from:bancochile.cl from:bancoestado.cl} -from:mensajeria@correobancoestado.cl -category:promotions after:1797476400"


def test_title():
    assert title("SUPERMERCADO  LIDER*SANTIAGO") == "Supermercado Lider* Santiago"
