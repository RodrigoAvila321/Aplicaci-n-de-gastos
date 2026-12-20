"""Lanzador usado por PyInstaller para la Titanio.app."""
import sys

from titanio.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
