#!/usr/bin/env python3
"""
CineReality ShotSpec Compiler: converts a natural-language prompt and optional
overrides into a deterministic, physically calibrated shotspec.json backed by
the verified material and camera registries in assets/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def _pick_material(prompt_lower: str) -> str:
    if any(k in prompt_lower for k in ("crystal", "wine glass", "champagne", "goblet")):
        return "lead_crystal"
    if any(k in prompt_lower for k in ("tempered", "safety glass", "windshield", "screen")):
        return "tempered_glass"
    return "soda_lime_annealed"


def _pick_substrate(prompt_lower: str) -> str:
    if any(k in prompt_lower for k in ("wood", "oak", "walnut floor", "hardwood", "parquet")):
        return "oak_hardwood"
    if any(k in prompt_lower for k in ("marble", "granite", "travertine")):
        return "marble_floor"
    if any(k in prompt_lower for k in ("concrete", "cement", "garage", "pavement")):
        return "concrete_slab"
    return "slate_stone_tile"


def compile_shotspec(
    prompt: str,
    quality: str = "draft",
    seed: int | None = None,
    material_override: str | None = None,
    substrate_override: str | None = None,
    table_height_m: float = 0.75,
    neural_env: bool = True,
) -> dict[str, Any]:
    prompt_lower = prompt.lower()
    mat_key = material_override or _pick_material(prompt_lower)
    sub_key = substrate_override or _pick_substrate(prompt_lower)

    mat_path = ASSETS_DIR / "materials" / f"{mat_key}.json"
    if not mat_path.exists():
        raise FileNotFoundError(f"Unknown material preset: {mat_key}")
    material = json.loads(mat_path.read_text(encoding="utf-8"))

    substrates = json.loads((ASSETS_DIR / "materials" / "substrates.json").read_text(encoding="utf-8"))
    if sub_key not in substrates:
        raise FileNotFoundError(f"Unknown substrate preset: {sub_key}")
    substrate = substrates[sub_key]

    camera = json.loads(
        (ASSETS_DIR / "cameras" / "phantom_flex4k_85mm_t2.json").read_text(encoding="utf-8")
    )

    if seed is None:
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:8]
        seed = int(digest, 16) % 1000000

    if quality == "hero4k":
        render_cfg = {"width": 4096, "height": 2160, "spp": 256, "fps_out": 24, "frames": 144, "neural_env_refinement": neural_env}
        substep_hz = 2400
    elif quality == "studio1080p":
        render_cfg = {"width": 1920, "height": 1080, "spp": 128, "fps_out": 24, "frames": 96, "neural_env_refinement": neural_env}
        substep_hz = 2400
    else:
        render_cfg = {"width": 1280, "height": 720, "spp": 32, "fps_out": 24, "frames": 72, "neural_env_refinement": False}
        substep_hz = 1200

    return {
        "schema_version": "1.0.0",
        "seed": int(seed),
        "prompt": prompt,
        "quality": quality,
        "geometry": {
            "shape": "tumbler",
            "height": 0.115,
            "r_out": 0.039,
            "t_wall": 0.0028,
            "t_base": 0.010,
            "contact_radius_eff_m": 0.005,
        },
        "material": material,
        "substrate": substrate,
        "scene": {
            "table_height_m": float(table_height_m),
            "room_dims_m": [5.2, 4.4, 2.9],
            "hdri_path": str(ASSETS_DIR / "hdri" / "late_afternoon_window_4k.exr"),
            "hdri_scale": 1.2,
            "sun_direction": [0.55, 0.35, 0.76],
        },
        "physics": {
            "gravity_m_s2": 9.80665,
            "substep_hz": substep_hz,
            "duration_s": 1.40,
            "tip_vx_m_s": 0.45,
            "tip_omega_rad_s": 4.5,
            "restitution": 0.25,
            "friction": 0.32,
        },
        "camera": camera,
        "render": render_cfg,
        "audio": {
            "sample_rate_hz": 48000,
            "enable_mmaudio_foley": False,
            "mmaudio_mix_db": -14.0,
            "mmaudio_negative_prompt": "music, speech, talking, singing",
        },
        "critic": {
            "min_overall_score": 8.5,
            "max_temporal_warp_error": 0.035,
            "max_retries": 2,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile natural-language prompt to shotspec.json")
    parser.add_argument("--prompt", type=str, required=True, help="Cinematic scene prompt")
    parser.add_argument("--out", type=Path, required=True, help="Destination path for shotspec.json")
    parser.add_argument("--quality", choices=["draft", "studio1080p", "hero4k"], default="draft")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--material", type=str, default=None)
    parser.add_argument("--substrate", type=str, default=None)
    parser.add_argument("--table-height", type=float, default=0.75)
    parser.add_argument("--no-neural-env", action="store_true")
    args = parser.parse_args()

    spec = compile_shotspec(
        prompt=args.prompt,
        quality=args.quality,
        seed=args.seed,
        material_override=args.material,
        substrate_override=args.substrate,
        table_height_m=args.table_height,
        neural_env=not args.no_neural_env,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "shotspec": str(args.out), "seed": spec["seed"], "material": spec["material"]["name"], "substrate": spec["substrate"]["name"]}, indent=2))


if __name__ == "__main__":
    main()
