#!/usr/bin/env python3
"""Thin CLI launcher for the Vanguard formal verification suite.
@satisfies REQ-VG-006-02
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
