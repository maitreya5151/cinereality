---
name: cinereality
description: >
  Engineers physically accurate, photorealistic cinematic videos from natural-language
  prompts using deterministic rigid-body and brittle-fracture physics (Genesis World /
  Manifold3D), Hero Wavelength spectral path tracing (Mitsuba 3 / Blender Cycles),
  Cryptomatte-masked neural environment refinement (Cosmos Transfer 2.5 /
  DiffusionRenderer), physically synchronized modal fracture acoustics (Pyroomacoustics +
  MMAudio), ACES 2.0 optical finishing, and automated Physical AI video auditing
  (Cosmos-Reason2 + SEA-RAFT). Use when the user asks to generate a hyper-realistic
  physics video, shattering glass, brittle impact, slow-motion cinema shot, or physically
  grounded 3D-to-video scene. Trigger with "/cinereality" or phrases like "make a
  hyperrealistic video of", "glass falling and breaking", or "cinematic physics render".
license: Apache-2.0
compatibility: >
  Requires Python 3.12-3.14, uv, and ffmpeg. Runs locally on CUDA/ROCm/Metal GPUs,
  CPU draft mode, or zero-GPU laptops via Modal or RunPod serverless compute.
metadata:
  author: cinereality
  version: "1.0.0"
  category: physical-ai-video
allowed-tools: "Read Write Edit Bash(uv:*) Bash(ffmpeg:*) mcp(cinereality/*)"
---

# CineReality: Physics-First Photorealistic Cinema Engine

## Goal
Transform a brief natural-language prompt (e.g., *"a glass falling from a table and breaking in a cinematic way"*) into a physically verified, optically true, audio-synchronized 4K cinematic video with deterministic reproducibility and transparent cost control.

## Progressive Reference Map (Read Only On Demand)
- Soda-lime dispersion, Beer-Lambert iron tint, Fresnel/TIR, OpenPBR 1.1: `references/glass_optics.md`
- Hertzian impact math, Griffith toughness, Rayleigh modal damping: `references/fracture_materials.md`
- Phantom Flex4K optics, CoC, 1000 fps shutter ramp, ACES 2.0 OCIO: `references/camera_lenses.md`
- Cryptomatte glass-protection rule, Cosmos Transfer 2.5, Cosmos-Reason2: `references/neural_compositing.md`

## Deterministic 7-Step Execution Workflow

1. **Preflight Hardware & Budget Discovery**
   Run `uv run scripts/preflight.py --json` (or MCP tool `preflight_environment`).
   Resolve execution tier in strict priority order:
   - **Tier A (`local_gpu`)**: Local NVIDIA RTX GPU (`>=16 GB VRAM`, CUDA `>=12.2`).
   - **Tier B (`modal_cloud`)**: Serverless cloud (`MODAL_TOKEN_ID` or `RUNPOD_API_KEY` detected; default hard cap `$2.00/shot`).
   - **Tier C (`local_cpu_draft`)**: Zero-GPU laptop mode (runs local Hertzian fracture, watertight CSG, 720p preview render, full 48 kHz modal audio, and optical finishing locally, OR guides `modal setup` for $30/mo free 4K cloud renders).
   Always state the estimated cloud dollar cost and confirm with the user before dispatching any cloud job estimated above `$1.00`.

2. **Compile Prompt to Physical ShotSpec (`workspace/shotspec.json`)**
   Inspect CLI options with `uv run scripts/compile_shotspec.py --help`, then compile:
   `uv run scripts/compile_shotspec.py --prompt "<user prompt>" --out workspace/shotspec.json`
   Never invent arbitrary material constants; always load calibrated presets from `assets/materials/*.json` and `assets/cameras/*.json`. Lock one deterministic `seed` across all five stages.

3. **Hertzian Impact Audit, Watertight Fracture & Sub-Stepped Dynamics**
   Inspect flags with `uv run scripts/physics_fracture.py --help`, then execute:
   `uv run scripts/physics_fracture.py --spec workspace/shotspec.json --out workspace/sim/`
   Verify three mandatory physical invariants before advancing:
   - Peak Hertzian radial edge tensile stress exceeds material failure strength (`>55 MPa` for annealed soda-lime glass).
   - Pre-impact velocity matches free-fall kinematics (`sqrt(2*g*h)`) within `2%`.
   - Zero interpenetration or energy explosion (`post_fracture_KE <= 1.02 * pre_impact_KE`).
   Surface the generated 720p physics preview MP4 for visual sign-off unless `--auto-approve` was requested.

4. **Spectral Path Tracing & Multilayer OpenEXR Separation**
   Execute `uv run scripts/spectral_render.py --spec workspace/shotspec.json --sim workspace/sim/ --out workspace/exr/` (or dispatch 4x L40S workers via `modal run scripts/modal_farm.py`).
   Render in linear `ACEScg` 32-bit float using Hero Wavelength Spectral Sampling (`cuda_spectral` in Mitsuba 3.10 or Blender 5.2+ Cycles with OpenPBR + Shadow Caustics) with Rubin (1985) dispersive IOR and Beer-Lambert $	ext{Fe}^{2+}$ bulk absorption. Export beauty, depth, normal, and `CryptoMaterial` mattes.

5. **Cryptomatte-Masked Neural Environment Refinement (Strict Optical Protection)**
   **CRITICAL RULE:** Never pass clear refractive glass shards directly through a video diffusion model; edge-free glass facets cause geometric hallucination and milky surfaces.
   Run `uv run scripts/neural_plate.py --exr workspace/exr/ --spec workspace/shotspec.json --out workspace/comp/`.
   - Extract the inverse `CryptoMaterial` glass matte to isolate the opaque room/table/floor plate.
   - Refine ONLY the opaque environment plate via Cosmos Transfer 2.5 (4-step Distilled Edge `edge.weight=0.80`, `vis.weight=0.15`) or DiffusionRenderer when photographic room enhancement is enabled.
   - Re-composite raw linear spectral glass shards, Fresnel reflections, and refractive caustics over the refined plate in 32-bit linear float space.

6. **Physically Synchronized Modal Fracture Acoustics & 3D Room Reverb**
   Execute `uv run scripts/modal_acoustics.py --sim workspace/sim/ --spec workspace/shotspec.json --out workspace/audio/`.
   - Synthesize 48 kHz elastic strain-release crack burst + Rayleigh-damped modal shard strikes locked to exact millisecond timestamps and impulses in `contacts.json`.
   - Convolve dry 3D source positions through `pyroomacoustics` (or exact Image-Source Method fallback) matching room dimensions and wall absorption.
   - If MMAudio micro-foley is enabled, enforce negative prompt `"music, speech, talking, singing"` and mix at `-14 dB` under the sample-accurate modal stem.

7. **Optical Finishing, ACES 2.0 Mastering & Closed-Loop Physical AI Critic**
   Execute `uv run scripts/cinema_finish.py --exr workspace/comp/ --audio workspace/audio/modal_master.wav --spec workspace/shotspec.json --out workspace/final/` followed by `uv run scripts/critic_audit.py --video workspace/final/master_4k_delivery.mp4 --sim workspace/sim/ --out workspace/final/audit.json`.
   - Apply strictly in linear light: Spencer veiling glare PSF -> 3-bounce red-dominant film halation -> CMOS shot/PRNU/read noise -> `PyOpenColorIO` ACES 2.0 Output Transform -> FFmpeg ProRes 4444 XQ archival `.mov` + 10-bit H.265 `.mp4`.
   - Quality gate: `overall >= 8.5/10` AND `temporal_warp_error <= 0.035`.
   - On failure: diagnose `defect_stage` from `audit.json`, adjust ONLY that stage's parameters while preserving upstream caches, and retry up to 2 times.

## Error Handling & Guardrails

| Failure Condition | Automated Recovery Action |
| :--- | :--- |
| Shards explode or jitter at impact | Tighten collision margin to `0.2 mm`, enable convex proxies, raise substeps to `4000 Hz`. |
| Glass looks milky or morphs after neural pass | Enforce inverse `CryptoMaterial` glass mask; disable neural pass on glass; cap `vis.weight <= 0.15`. |
| Audio drifts or adds background music | Re-anchor dry modal hits strictly to `contacts.json`; enforce MMAudio negative prompt. |
| Local GPU OOM or no CUDA GPU | Switch to `local_cpu_draft` for instant preview or burst 4K stages to `scripts/modal_farm.py`. |
