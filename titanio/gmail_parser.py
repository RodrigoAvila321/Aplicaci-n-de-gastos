"""Lectura de avisos bancarios, con las mismas reglas que el widget "Ahorro terreno".

- Remitentes: bancochile.cl y bancoestado.cl (sin publicidad ni mensajeria@correobancoestado.cl).
- Se excluyen abonos, depósitos, reembolsos, devoluciones, reversas, anulaciones y rechazos.
- Compras, cargos, giros, avances y pagos: monto y comercio desde el resumen (snippet).
- Transferencias y comprobantes de pago: se lee el cuerpo; las transferencias a una cuenta propia no cuentan.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser

BANKS = ("bancochile.cl", "bancoestado.cl")
EXCLUDED_SENDER = "mensajeria@correobancoestado.cl"


def gmail_query(after_ts: float) -> str:
    after = int(after_ts // 3600 * 3600)
    banks = " ".join(f"from:{b}" for b in BANKS)
    return f"{{{banks}}} -from:{EXCLUDED_SENDER} -category:promotions after:{after}"


@dataclass(frozen=True)
class Parsed:
    amount: int
    merchant: str


class NeedsBody:
    """El resumen no basta: hay que leer el cuerpo del correo."""


NEEDS_BODY = NeedsBody()

_SKIP = re.compile(r"recibi|abono|abonad|dep[oó]sit|reembols|devoluci|revers|anulad|rechazad", re.I)
_BODY = re.compile(r"transferencia|pago de comercios|comprobante de pago", re.I)
_KIND = re.compile(r"compra|cargo|giro|avance|pago", re.I)
_AMOUNT = re.compile(r"\$\s?([\d.]+)")
_MERCHANT = re.compile(r"\$\s?[\d.]+[^$]*? en (.+?)(?: el \d| asociado| a las|\.\s|$)")


def _amount_of(s: str) -> int:
    m = _AMOUNT.search(s)
    if not m:
        return 0
    digits = m.group(1).replace(".", "")
    return int(digits) if digits.isdigit() else 0


def title(s: str) -> str:
    s = re.sub(r"\*\s*", "* ", s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"(^|[\s*/-])([^\W\d_])", lambda m: m.group(1) + m.group(2).upper(), s)


def bank_of(sender: str) -> str | None:
    s = sender.lower()
    if "bancochile.cl" in s:
        return "Banco de Chile"
    if "bancoestado.cl" in s:
        return "BancoEstado"
    return None


def _sender_address(sender: str) -> str:
    m = re.search(r"<([^>]+)>", sender)
    return (m.group(1) if m else sender).strip()


def classify(subject: str, snippet: str, sender: str, labels: list[str] | tuple[str, ...] = ()) -> Parsed | NeedsBody | None:
    """None = no es un gasto; NEEDS_BODY = leer el cuerpo; Parsed = gasto."""
    subject, snippet = subject or "", html.unescape(snippet or "")
    text = f"{subject} {snippet}"
    if "CATEGORY_PROMOTIONS" in labels or re.match(r"mensajeria@", _sender_address(sender), re.I):
        return None
    if _SKIP.search(text):
        return None
    if _BODY.search(text):
        return NEEDS_BODY
    if not _KIND.search(text):
        return None
    amount = _amount_of(snippet)
    if not amount:
        return NEEDS_BODY
    m = _MERCHANT.search(snippet)
    merchant = title(m.group(1)) if m else ("Giro" if re.search(r"giro", text, re.I) else "Compra")
    return Parsed(amount, merchant)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


def from_body(body: str, subject: str = "") -> Parsed | None:
    """Monto y destino desde el cuerpo (tablas con '|' como las deja html_to_text)."""
    total = (re.search(r"\|\s*Monto(?: total)?\s*\|\s*\$\s?([\d.]+)", body, re.I)
             or re.search(r"monto[^$\d]{0,24}\$\s?([\d.]+)", body, re.I))
    digits = total.group(1).replace(".", "") if total else ""
    amount = int(digits) if digits.isdigit() else 0
    if not amount:
        return None
    to = re.search(r"Destino[\s\S]*?Nombre y Apellido\s*\|\s*([^|\n]+?)\s*\|", body)
    me = re.search(r"Estimado\(a\):\s*\*\s*([^*]+?)\s*\*", body)
    if to and me:
        a, b = _norm(me.group(1)), _norm(to.group(1))
        if a.startswith(b) or b.startswith(a):
            return None  # transferencia a una cuenta propia
    shop = re.search(r"Comercio\s*\|\s*([^|\n]+?)\s*\|", body)
    if to:
        merchant = "Transf. a " + title(" ".join(to.group(1).split()[:2]))
    elif shop:
        merchant = "Pago " + title(shop.group(1))
    else:
        merchant = title(subject or "Cargo")
    return Parsed(amount, merchant)


class _HtmlToText(HTMLParser):
    """Convierte el HTML del aviso en texto: celdas con '|', negritas con '*'."""

    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "table", "tbody", "thead"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        elif tag in ("td", "th"):
            self.out.append("| ")
        elif tag in ("b", "strong"):
            self.out.append("*")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("td", "th"):
            self.out.append(" ")
        elif tag == "tr":
            self.out.append("|\n")
        elif tag in ("b", "strong"):
            self.out.append("*")
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))

    def text(self) -> str:
        t = "".join(self.out)
        t = re.sub(r"[ \t]+", " ", t)
        return re.sub(r"\n\s*\n+", "\n", t).strip()


def html_to_text(markup: str) -> str:
    p = _HtmlToText()
    p.feed(markup)
    p.close()
    return p.text()
