#!/usr/bin/env python3
"""Compatibility entry point for the former binary-ACK time tool."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from protocol_tool import main as protocol_main  # noqa: E402


if __name__ == "__main__":
    sys.argv.insert(1, "set-time")
    raise SystemExit(protocol_main())
