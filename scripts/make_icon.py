"""Genera el ícono .iconset de Titanio (después: iconutil -c icns)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from titanio.ui.app import app_icon  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "build/Titanio.iconset")
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
icon = app_icon()
for size in (16, 32, 128, 256, 512):
    icon.pixmap(size, size).save(str(out / f"icon_{size}x{size}.png"))
    icon.pixmap(size * 2, size * 2).save(str(out / f"icon_{size}x{size}@2x.png"))
print(f"Íconos en {out}")
