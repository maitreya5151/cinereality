#!/usr/bin/env python3
"""Antigravity PreToolUse hook enforcing CINEREALITY_MAX_USD_PER_SHOT cap."""
from __future__ import annotations

import json
import os
import sys


def main() -> None:
    cap = float(os.environ.get("CINEREALITY_MAX_USD_PER_SHOT", "2.00"))
    raw = sys.stdin.read().strip()
    if raw:
        try:
            payload = json.loads(raw)
            est = float(payload.get("arguments", {}).get("estimated_cost_usd", 0.0))
            if est > cap:
                print(f"Blocked: estimated cloud spend ${est:.2f} exceeds cap ${cap:.2f}.", file=sys.stderr)
                sys.exit(2)
        except Exception:
            pass
    sys.exit(0)


if __name__ == "__main__":
    main()
