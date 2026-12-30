"""Run accessibility insertion separately; a failing AT-SPI must not kill dictation."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from linux_x11 import _insert_focused_text

try:
    sys.exit(0 if _insert_focused_text(sys.stdin.read()) else 1)
except Exception:
    sys.exit(1)
