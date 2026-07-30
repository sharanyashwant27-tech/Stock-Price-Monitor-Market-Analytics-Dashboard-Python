"""Backward-compatible Streamlit entry — prefer streamlit_app.py at project root."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

runpy.run_path(str(_ROOT / "streamlit_app.py"), run_name="__main__")
