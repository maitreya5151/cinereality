from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_agent_plugin_manifests_valid() -> None:
    for fname in ("plugin.json", "mcp.json", "hooks.json"):
        data = json.loads((REPO_ROOT / fname).read_text(encoding="utf-8"))
        assert data["$schema"].startswith("https://agent-plugins.org/schemas/1.1.0/")
    mcp_cfg = json.loads((REPO_ROOT / "mcp.json").read_text(encoding="utf-8"))
    assert mcp_cfg["mcpServers"]["cinereality"]["type"] == "stdio"


def test_skill_md_frontmatter_and_budget() -> None:
    skill_md = (REPO_ROOT / "skills/cinereality/SKILL.md").read_text(encoding="utf-8")
    lines = skill_md.splitlines()
    assert len(lines) < 500, "SKILL.md must stay under 500 lines"
    assert lines[0].strip() == "---"
    end_idx = lines[1:].index("---") + 1
    meta = yaml.safe_load("\n".join(lines[1:end_idx]))
    assert meta["name"] == "cinereality"
    assert 40 <= len(meta["description"]) <= 1024


def test_hertzian_impact_exceeds_soda_lime_strength() -> None:
    from skills.cinereality.scripts.compile_shotspec import compile_shotspec
    from skills.cinereality.scripts.physics_fracture import compute_hertzian_impact

    spec = compile_shotspec("glass falling on slate floor", quality="draft", seed=42)
    v_imp = math.sqrt(2.0 * 9.80665 * 0.75)
    res = compute_hertzian_impact(0.2931, v_imp, 0.005, spec["material"], spec["substrate"])
    assert res["will_fracture"] is True
    assert res["edge_tensile_mpa"] > 400.0
    assert 100.0 < res["tau_c_us"] < 350.0


def test_rubin_dispersion_and_beer_lambert_green_shift() -> None:
    from skills.cinereality.scripts.spectral_render import beer_lambert_rgb, rubin_soda_lime_ior

    n_violet = rubin_soda_lime_ior(400.0)
    n_d = rubin_soda_lime_ior(587.56)
    n_red = rubin_soda_lime_ior(700.0)
    assert n_violet > n_d > n_red
    assert abs(n_d - 1.52338) < 0.0005

    alpha = {"r": 9.0, "g": 1.5, "b": 4.0}
    t_wall = beer_lambert_rgb(0.0028, alpha)
    t_edge = beer_lambert_rgb(0.045, alpha)
    assert (t_wall[1] / t_wall[0]) < 1.05
    assert (t_edge[1] / t_edge[0]) > 1.35


def test_modal_t60_decay_drop_across_shard_sizes() -> None:
    from skills.cinereality.scripts.modal_acoustics import compute_modal_t60_ms

    t_tumbler = compute_modal_t60_ms(1150.0)
    t_splinter = compute_modal_t60_ms(15500.0)
    assert t_tumbler > 4000.0
    assert t_splinter < 40.0
    assert (t_tumbler / t_splinter) > 100.0


def test_optical_finishing_preserves_shape_and_bounds() -> None:
    from skills.cinereality.scripts.cinema_finish import (
        aces_filmic_display_transform,
        apply_cmos_sensor_noise,
        apply_spencer_glare_and_halation,
    )

    frame = np.full((64, 64, 3), 0.2, dtype=np.float32)
    frame[30:34, 30:34, :] = 6.0  # Specular glass glint
    glow = apply_spencer_glare_and_halation(frame)
    noisy = apply_cmos_sensor_noise(glow, rng=np.random.default_rng(1))
    srgb = aces_filmic_display_transform(noisy)
    assert srgb.shape == frame.shape
    assert float(np.min(srgb)) >= 0.0 and float(np.max(srgb)) <= 1.0
