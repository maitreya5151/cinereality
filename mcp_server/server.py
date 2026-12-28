#!/usr/bin/env python3
"""
CineReality Local stdio MCP Server for Google Antigravity (Agent Plugins 1.1.0).
All diagnostics strictly log to stderr so stdout carries pure JSON-RPC frames.
Exposes atomic pipeline stages, end-to-end shot generation, and the interactive
MCP App preview card at `ui://cinereality/shot-inspector`.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

# Guarantee pure stdio JSON-RPC framing
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="[cinereality-mcp] %(message)s")
logger = logging.getLogger("cinereality")

try:
    from fastmcp import FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP  # type: ignore

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from skills.cinereality.scripts.cinema_finish import master_sequence
from skills.cinereality.scripts.compile_shotspec import compile_shotspec as _compile_shotspec
from skills.cinereality.scripts.critic_audit import run_critic
from skills.cinereality.scripts.modal_acoustics import render_spatial_room_audio
from skills.cinereality.scripts.neural_plate import composite_protected_frames
from skills.cinereality.scripts.physics_fracture import run_stage1
from skills.cinereality.scripts.preflight import run_preflight
from skills.cinereality.scripts.run_pipeline import run_end_to_end
from skills.cinereality.scripts.spectral_render import run_stage2

mcp = FastMCP(name="cinereality")


def _enforce_budget(estimated_usd: float) -> None:
    cap = float(os.environ.get("CINEREALITY_MAX_USD_PER_SHOT", "2.00"))
    if estimated_usd > cap:
        raise ValueError(f"Estimated cloud spend ${estimated_usd:.2f} exceeds hard cap ${cap:.2f}.")


@mcp.tool()
def preflight_environment() -> dict[str, Any]:
    """Inspect local GPU/CPU hardware, optional physics/render packages, FFmpeg, and Modal cloud budget."""
    return run_preflight()


@mcp.tool()
def compile_shotspec(
    prompt: str,
    workspace: str = "workspace",
    quality: str = "draft",
    seed: int | None = None,
    material: str | None = None,
    substrate: str | None = None,
) -> dict[str, Any]:
    """Compile a natural-language prompt into a calibrated physical shotspec.json."""
    ws = Path(workspace)
    ws.mkdir(parents=True, exist_ok=True)
    spec = _compile_shotspec(
        prompt=prompt, quality=quality, seed=seed, material_override=material, substrate_override=substrate
    )
    out = ws / "shotspec.json"
    out.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return {"shotspec_path": str(out), "seed": spec["seed"], "material": spec["material"]["name"], "substrate": spec["substrate"]["name"], "quality": quality}


@mcp.tool()
def run_physics_fracture(spec_path: str = "workspace/shotspec.json", out_dir: str = "workspace/sim") -> dict[str, Any]:
    """Run Stage 1: Hertzian impact stress check, watertight manifold3d Voronoi fracture, and rigid-body rollout."""
    return run_stage1(Path(spec_path), Path(out_dir))


@mcp.tool()
def render_spectral_pass(
    spec_path: str = "workspace/shotspec.json",
    sim_dir: str = "workspace/sim",
    out_dir: str = "workspace/exr",
    engine: str = "auto",
) -> dict[str, Any]:
    """Run Stage 2: Hero Wavelength spectral glass path tracing (Mitsuba 3.10 or linear preview fallback)."""
    return run_stage2(Path(spec_path), Path(sim_dir), Path(out_dir), engine=engine)


@mcp.tool()
def synthesize_modal_audio(
    spec_path: str = "workspace/shotspec.json",
    sim_dir: str = "workspace/sim",
    out_dir: str = "workspace/audio",
) -> dict[str, Any]:
    """Run Stage 4: Rayleigh-damped modal glass fracture synthesis + 3D room impulse response reverb."""
    return render_spatial_room_audio(Path(spec_path), Path(sim_dir), Path(out_dir))


@mcp.tool()
def composite_and_master(
    spec_path: str = "workspace/shotspec.json",
    exr_dir: str = "workspace/exr",
    audio_wav: str = "workspace/audio/modal_master.wav",
    out_dir: str = "workspace/final",
) -> dict[str, Any]:
    """Run Stage 3 Cryptomatte glass-protected composite + Stage 5A optical finishing & ACES 2.0 mastering."""
    comp_dir = Path(out_dir).parent / "comp"
    c_meta = composite_protected_frames(Path(exr_dir), Path(spec_path), comp_dir)
    m_meta = master_sequence(comp_dir, Path(audio_wav), Path(spec_path), Path(out_dir))
    return {"composite": c_meta, "master": m_meta}


@mcp.tool()
def audit_physical_realism(
    video_path: str = "workspace/final/master_4k_delivery.mp4",
    sim_dir: str = "workspace/sim",
    out_path: str = "workspace/final/audit.json",
) -> dict[str, Any]:
    """Run Stage 5B: Cosmos-Reason2-8B + temporal continuity physics audit returning JSON repair hints."""
    return run_critic(Path(video_path), Path(sim_dir), Path(out_path))


@mcp.tool()
def run_full_cinereality_shot(
    prompt: str,
    workspace: str = "workspace",
    quality: str = "draft",
    seed: int | None = None,
    render_engine: str = "auto",
) -> dict[str, Any]:
    """Run the complete 5-stage CineReality physical cinema pipeline from a single natural-language prompt."""
    est_usd = 0.66 if quality == "hero4k" else 0.0
    _enforce_budget(est_usd)
    return run_end_to_end(prompt=prompt, workspace=Path(workspace), quality=quality, seed=seed, render_engine=render_engine)


@mcp.resource("ui://cinereality/shot-inspector")
def shot_inspector_card() -> str:
    """Single-file lightweight MCP App telemetry card for Google Antigravity."""
    report_path = Path("workspace/pipeline_report.json")
    data = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    hertz = data.get("stage1_physics", {}).get("hertzian_audit", {})
    roll = data.get("stage1_physics", {}).get("rollout", {})
    audit = data.get("critic_audit", {})
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>CineReality Shot Inspector</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;background:#0a0a0a;color:#f7f7f5;margin:0;padding:20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:14px}}
.card{{background:#141414;border:1px solid #262626;border-radius:10px;padding:14px}}
.k{{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#8e8e93}}
.v{{font-size:20px;font-weight:700;margin-top:6px;color:#fff}}
.ok{{color:#30d158}} .badge{{display:inline-block;padding:3px 9px;border-radius:999px;background:#0f3d2e;color:#4ade80;font-size:12px;font-weight:600}}
</style></head><body>
<div style="display:flex;justify-content:space-between;align-items:center">
  <h2 style="margin:0;font-size:18px;letter-spacing:-.02em">CineReality Physical Shot Telemetry</h2>
  <span class="badge">{'PASS' if audit.get('pass') else 'READY'}</span>
</div>
<div class="grid">
  <div class="card"><div class="k">Hertzian Stress</div><div class="v">{hertz.get('edge_tensile_mpa', '--')} MPa</div></div>
  <div class="card"><div class="k">Watertight Shards</div><div class="v">{roll.get('num_shards', '--')}</div></div>
  <div class="card"><div class="k">Energy Ratio</div><div class="v class="ok">{roll.get('energy_ratio', '--')}x</div></div>
  <div class="card"><div class="k">Critic Score</div><div class="v">{audit.get('overall', '--')} / 10</div></div>
</div></body></html>"""


if __name__ == "__main__":
    mcp.run(transport="stdio")
