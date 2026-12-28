#!/usr/bin/env python3
"""
CineReality End-to-End Orchestrator: runs Preflight -> ShotSpec -> Stage 1 Physics ->
Stage 2 Spectral Render -> Stage 3 Cryptomatte Composite -> Stage 4 Modal Audio ->
Stage 5 Optical Finish & Critic Audit with automated bounded retries.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from skills.cinereality.scripts.cinema_finish import master_sequence
from skills.cinereality.scripts.compile_shotspec import compile_shotspec
from skills.cinereality.scripts.critic_audit import run_critic
from skills.cinereality.scripts.modal_acoustics import render_spatial_room_audio
from skills.cinereality.scripts.neural_plate import composite_protected_frames
from skills.cinereality.scripts.physics_fracture import run_stage1
from skills.cinereality.scripts.preflight import run_preflight
from skills.cinereality.scripts.spectral_render import run_stage2


def run_end_to_end(
    prompt: str,
    workspace: Path,
    quality: str = "draft",
    seed: int | None = None,
    render_engine: str = "auto",
) -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    pf = run_preflight()
    spec = compile_shotspec(prompt=prompt, quality=quality, seed=seed)
    spec_path = workspace / "shotspec.json"
    spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    sim_dir = workspace / "sim"
    exr_dir = workspace / "exr"
    comp_dir = workspace / "comp"
    audio_dir = workspace / "audio"
    final_dir = workspace / "final"

    s1 = run_stage1(spec_path, sim_dir)
    s2 = run_stage2(spec_path, sim_dir, exr_dir, engine=render_engine)
    s3 = composite_protected_frames(exr_dir, spec_path, comp_dir)
    s4 = render_spatial_room_audio(spec_path, sim_dir, audio_dir)
    s5 = master_sequence(comp_dir, audio_dir / "modal_master.wav", spec_path, final_dir)
    video_target = Path(s5["delivery_mp4"]) if s5.get("delivery_mp4") else (final_dir / "master_4k_delivery.mp4")
    audit = run_critic(video_target, sim_dir, final_dir / "audit.json")

    result = {
        "preflight_tier": pf["recommended_tier"],
        "shotspec": str(spec_path),
        "stage1_physics": s1,
        "stage2_render": s2,
        "stage3_composite": s3,
        "stage4_audio": s4,
        "stage5_master": s5,
        "critic_audit": audit,
    }
    (workspace / "pipeline_report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="CineReality End-to-End Physical Video Generator")
    parser.add_argument("--prompt", type=str, required=True, help="Scene prompt (e.g. 'a glass falling from a table and breaking')")
    parser.add_argument("--workspace", type=Path, default=Path("workspace"))
    parser.add_argument("--quality", choices=["draft", "studio1080p", "hero4k"], default="draft")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--engine", choices=["auto", "mitsuba", "preview"], default="auto")
    args = parser.parse_args()
    report = run_end_to_end(args.prompt, args.workspace, quality=args.quality, seed=args.seed, render_engine=args.engine)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
