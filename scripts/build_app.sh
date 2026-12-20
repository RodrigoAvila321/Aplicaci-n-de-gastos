#!/bin/bash
# Construye dist/Titanio.app (ejecutar en el Mac).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller

rm -rf build/Titanio.iconset
QT_QPA_PLATFORM=offscreen python scripts/make_icon.py build/Titanio.iconset
iconutil -c icns build/Titanio.iconset -o build/Titanio.icns

pyinstaller --noconfirm --clean --windowed \
  --name Titanio \
  --icon build/Titanio.icns \
  --osx-bundle-identifier cl.titanio.app \
  --collect-data googleapiclient \
  --hidden-import PySide6.QtCharts \
  run_titanio.py

echo
echo "Listo: dist/Titanio.app"
echo "Muévela a /Aplicaciones. La primera vez ábrela con clic derecho › Abrir (no está firmada por Apple)."
