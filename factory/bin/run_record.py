#!/usr/bin/env python3
"""The orchestrator's tool for one factory run: `python3 factory/bin/run_record.py --help`.

The logic is in `factory/records.py`; this file only makes it runnable from anywhere.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory.records import main

if __name__ == "__main__":
    raise SystemExit(main())
