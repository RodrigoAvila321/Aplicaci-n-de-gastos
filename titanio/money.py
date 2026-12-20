"""Formato de pesos chilenos."""
from __future__ import annotations


def clp(n: float) -> str:
    """1406085 -> '$1.406.085'; negativos con '-$'."""
    v = round(n)
    s = f"{abs(v):,}".replace(",", ".")
    return ("-$" if v < 0 else "$") + s


def millions(n: float) -> str:
    """8450000 -> '$8,45 M' (como el widget)."""
    v = abs(n) / 1e6
    s = f"{v:.1f}" if v >= 10 else f"{v:.2f}"
    return ("-$" if n < 0 else "$") + s.replace(".", ",") + " M"


def parse_digits(text: str) -> int:
    """Acepta '30.000.000', '$30000000' o '30000000' y devuelve el entero."""
    digits = "".join(ch for ch in str(text) if ch.isdigit())
    return int(digits) if digits else 0


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def span_months(n: int) -> str:
    """Meses en texto, en años y meses si pasa de 12 (igual que el widget)."""
    if n <= 12:
        return plural(n, "mes", "meses")
    years, rest = divmod(n, 12)
    if n >= 120 or not rest:
        return plural(years, "año", "años")
    return plural(years, "año", "años") + " " + plural(rest, "mes", "meses")
