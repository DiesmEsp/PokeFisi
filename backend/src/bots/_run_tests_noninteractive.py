import builtins
from pathlib import Path
import sys

# Ensure repo root and backend are in path (similar logic to test_bots)
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BACKEND_DIR = ROOT / "backend"
if BACKEND_DIR.exists() and str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import importlib

mod = importlib.import_module('backend.src.bots.test_bots')
old_input = builtins.input
builtins.input = lambda prompt='': ''
try:
    mod.main()
finally:
    builtins.input = old_input
