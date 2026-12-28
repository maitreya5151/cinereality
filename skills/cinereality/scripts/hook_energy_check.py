#!/usr/bin/env python3
"""Antigravity PostToolUse hook auditing physics energy conservation after Stage 1."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    summary_path = Path("workspace/sim/physics_summary.json")
    if summary_path.exists():
        data = json.loads(summary_path.read_text(encoding="utf-8"))
        if not data.get("rollout", {}).get("energy_conserved", True):
            print("WARNING: Post-fracture kinetic energy exceeded 1.02x pre-impact KE.", file=sys.stderr)
            sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
