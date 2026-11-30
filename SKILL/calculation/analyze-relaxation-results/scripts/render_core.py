"""Compatibility import for the shared structure renderer."""
import sys
from pathlib import Path
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from structure_render_core import *  # noqa: F401,F403
