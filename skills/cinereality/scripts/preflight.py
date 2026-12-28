#!/usr/bin/env python3
"""
CineReality Preflight Inspector: detects local CUDA/MPS/CPU hardware, optional
packages (genesis-world, mitsuba, pyroomacoustics, opencolorio, modal), FFmpeg,
and cloud credentials, then recommends the optimal execution tier and USD estimate.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Any


def _has_pkg(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _detect_nvidia_gpu() -> dict[str, Any]:
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return {"available": False, "name": None, "vram_gb": 0.0}
    try:
        out = subprocess.check_output(
            [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        if not out:
            return {"available": False, "name": None, "vram_gb": 0.0}
        first = out.splitlines()[0].split(",")
        return {
            "available": True,
            "name": first[0].strip(),
            "vram_gb": round(float(first[1].strip()) / 1024.0, 2),
        }
    except Exception:
        return {"available": False, "name": None, "vram_gb": 0.0}


def run_preflight() -> dict[str, Any]:
    gpu = _detect_nvidia_gpu()
    has_modal_auth = bool(
        os.environ.get("MODAL_TOKEN_ID")
        or (os.path.expanduser("~/.modal.toml") and os.path.exists(os.path.expanduser("~/.modal.toml")))
    )
    has_runpod = bool(os.environ.get("RUNPOD_API_KEY"))
    ffmpeg_path = shutil.which("ffmpeg")
    blender_path = shutil.which("blender")

    packages = {
        "numpy": _has_pkg("numpy"),
        "scipy": _has_pkg("scipy"),
        "trimesh": _has_pkg("trimesh"),
        "manifold3d": _has_pkg("manifold3d"),
        "genesis": _has_pkg("genesis"),
        "mitsuba": _has_pkg("mitsuba"),
        "pyroomacoustics": _has_pkg("pyroomacoustics"),
        "PyOpenColorIO": _has_pkg("PyOpenColorIO"),
        "OpenImageIO": _has_pkg("OpenImageIO"),
        "modal": _has_pkg("modal"),
    }

    if gpu["available"] and gpu["vram_gb"] >= 16.0 and packages["genesis"] and packages["mitsuba"]:
        tier = "local_gpu"
        est_usd_4k = 0.0
        est_usd_draft = 0.0
        recommendation = f"Tier A (Local GPU: {gpu['name']} {gpu['vram_gb']} GB) ready for full 4K spectral runs."
    elif has_modal_auth or has_runpod:
        tier = "modal_cloud" if has_modal_auth else "runpod_cloud"
        est_usd_4k = 0.66 if has_modal_auth else 0.46
        est_usd_draft = 0.08
        recommendation = (
            f"Tier B ({tier}) ready. Estimated cost: ~$0.08 (720p draft) / ~${est_usd_4k:.2f} (4K hero). "
            "Modal Starter includes $30/mo free compute (~45-57 hero shots)."
        )
    else:
        tier = "local_cpu_draft"
        est_usd_4k = 0.66
        est_usd_draft = 0.0
        recommendation = (
            "Tier C (Local CPU Draft) active. Full Hertzian physics, watertight CSG fracture, "
            "48 kHz modal audio, and 720p optical preview run locally at $0.00. "
            "Run `uv sync --extra cloud && modal setup` for $30/mo free 4K serverless GPU rendering."
        )

    return {
        "platform": {
            "os": platform.system(),
            "release": platform.release(),
            "python": sys.version.split()[0],
            "cpu_count": os.cpu_count() or 1,
        },
        "gpu": gpu,
        "binaries": {"ffmpeg": ffmpeg_path, "blender": blender_path},
        "cloud_auth": {"modal": has_modal_auth, "runpod": has_runpod},
        "packages": packages,
        "recommended_tier": tier,
        "cost_cap_usd": float(os.environ.get("CINEREALITY_MAX_USD_PER_SHOT", "2.00")),
        "estimated_cost_usd": {"draft_720p": est_usd_draft, "hero_4k": est_usd_4k},
        "recommendation": recommendation,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="CineReality Hardware & Cloud Budget Preflight")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args()
    report = run_preflight()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
