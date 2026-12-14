"""Vercel Serverless ASGI entrypoint for MediCare."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "medicare-backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import create_app  # noqa: E402

# Vercel manages request lifecycle per invocation; database connects lazily and pools cleanly.
app = create_app(use_lifespan=False)
