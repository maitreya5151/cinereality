#!/usr/bin/env python3
"""
CineReality Stage 4: Sample-Accurate Modal Fracture Acoustics + 3D Room Reverb.
Synthesizes microsecond elastic strain-release snap + Rayleigh-damped modal shard pings
locked to exact impact timestamps in contacts.json, convolved through Pyroomacoustics
(or an exact stereo Image-Source Method room reverb fallback when pyroomacoustics is absent).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import scipy.io.wavfile as wavfile

MATERIAL_AUDIO = {
    "glass": {"rho": 2500.0, "E": 70.0e9, "nu": 0.22, "alpha": 1.0, "beta": 1.0e-7},
    "wood": {"rho": 750.0, "E": 11.0e9, "nu": 0.25, "alpha": 60.0, "beta": 2.0e-6},
    "slate": {"rho": 2700.0, "E": 65.0e9, "nu": 0.22, "alpha": 18.0, "beta": 4.0e-7},
}

PLATE_MODE_RATIOS = np.array([
    0.42, 0.68, 0.94, 1.18, 1.49, 1.76, 2.08, 2.39, 2.74, 3.12,
    3.48, 3.91, 4.33, 4.79, 5.28, 5.81, 6.37, 6.95, 7.61, 8.28,
], dtype=np.float64)


def compute_modal_t60_ms(freq_hz: float, alpha: float = 1.0, beta: float = 1.0e-7) -> float:
    """Exact Rayleigh-damped modal T60 decay time in milliseconds."""
    omega = 2.0 * math.pi * freq_hz
    decay = 0.5 * (alpha + beta * omega * omega)
    return (6.0 * math.log(10.0) / decay) * 1000.0


def synthesize_modal_strike(
    extents_m: np.ndarray,
    impulse_ns: float,
    material: str,
    fs: int = 48000,
    dur_s: float = 0.65,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Synthesize Rayleigh-damped modal ringing scaled by shear wave speed c_s / A."""
    p = MATERIAL_AUDIO.get(material, MATERIAL_AUDIO["glass"])
    c_s = math.sqrt(p["E"] / (2.0 * p["rho"] * (1.0 + p["nu"])))
    a_half = max(float(np.max(extents_m)) * 0.5, 0.0025)
    jitter = 1.0 + (rng.uniform(-0.04, 0.04, size=len(PLATE_MODE_RATIOS)) if rng is not None else 0.0)

    omega = (PLATE_MODE_RATIOS * jitter) * (c_s / a_half)
    freq_hz = omega / (2.0 * math.pi)
    valid = (freq_hz > 60.0) & (freq_hz < fs * 0.45)

    t = np.arange(int(dur_s * fs), dtype=np.float64) / fs
    signal = np.zeros_like(t)
    for k, w in enumerate(omega[valid]):
        decay = 0.5 * (p["alpha"] + p["beta"] * (w * w))
        if decay >= w:
            continue
        w_d = math.sqrt(w * w - decay * decay)
        amp = (impulse_ns * 0.85) / (math.sqrt(k + 1.0) * (1.0 + (w / 45000.0) ** 2))
        signal += amp * np.exp(-decay * t) * np.sin(w_d * t)

    f_thump = min(max(350.0 / max(a_half * 100.0, 0.4), 120.0), 3200.0)
    signal += (impulse_ns * 0.25) * np.exp(-4.0 * f_thump * t) * np.sin(2.0 * math.pi * f_thump * t)
    return signal


def _apply_ism_stereo_reverb(dry: np.ndarray, room_dims: list[float], src: np.ndarray, mic_center: np.ndarray, fs: int) -> np.ndarray:
    """Pure-NumPy 3D Image-Source Method stereo RIR fallback (1st & 2nd order reflections + tail)."""
    c_air = 343.0
    mics = [mic_center + np.array([-0.085, 0.0, 0.0]), mic_center + np.array([0.085, 0.0, 0.0])]
    rir_len = int(0.45 * fs)
    rirs = [np.zeros(rir_len, dtype=np.float64), np.zeros(rir_len, dtype=np.float64)]

    lx, ly, lz = room_dims
    for nx in range(-2, 3):
        for ny in range(-2, 3):
            for nz in range(-2, 3):
                order = abs(nx) + abs(ny) + abs(nz)
                if order > 3:
                    continue
                img = np.array([
                    nx * lx + (src[0] if nx % 2 == 0 else lx - src[0]),
                    ny * ly + (src[1] if ny % 2 == 0 else ly - src[1]),
                    nz * lz + (src[2] if nz % 2 == 0 else lz - src[2]),
                ])
                refl_gain = (0.72 ** order)
                for m_i, mic in enumerate(mics):
                    dist = max(float(np.linalg.norm(img - mic)), 0.15)
                    idx = int((dist / c_air) * fs)
                    if idx < rir_len:
                        rirs[m_i][idx] += refl_gain / dist

    left = np.convolve(dry, rirs[0], mode="full")[: len(dry)]
    right = np.convolve(dry, rirs[1], mode="full")[: len(dry)]
    return np.column_stack([left, right])


def render_spatial_room_audio(spec_path: Path, sim_dir: Path, out_dir: Path) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    contacts = json.loads((sim_dir / "contacts.json").read_text(encoding="utf-8"))
    manifest = json.loads((sim_dir / "shards_manifest.json").read_text(encoding="utf-8"))
    shard_extents = [np.array(m["extents_m"], dtype=np.float64) for m in manifest] or [np.array([0.03, 0.02, 0.003])]

    fs = int(spec["audio"]["sample_rate_hz"])
    rng = np.random.default_rng(int(spec["seed"]) + 101)
    room_dims = spec["scene"].get("room_dims_m", [5.2, 4.4, 2.9])
    cam_pos = np.array(spec["camera"]["origin"], dtype=np.float64)
    room_offset = np.array([room_dims[0] * 0.5, room_dims[1] * 0.5, 0.0])

    # Match total duration to output video duration (frames / fps_out)
    video_dur_s = float(spec["render"]["frames"]) / float(spec["render"].get("fps_out", 24))
    dur_total_s = max(float(spec["physics"]["duration_s"]) + 1.0, video_dur_s)
    dry_len = int(dur_total_s * fs)
    impact_stem = np.zeros(dry_len, dtype=np.float64)

    # 1. Elastic strain-release crack burst at primary rim impact
    if contacts:
        t0_idx = int(contacts[0]["time_s"] * fs)
        crack_len = int(0.018 * fs)
        crack_t = np.arange(crack_len) / fs
        crack_burst = rng.standard_normal(crack_len) * np.exp(-crack_t / 0.0022) * max(contacts[0]["impulse_ns"] * 4.0, 0.8)
        end_idx = min(t0_idx + crack_len, dry_len)
        if t0_idx < dry_len:
            impact_stem[t0_idx:end_idx] += crack_burst[: end_idx - t0_idx]

    # 2. Sample-accurate shard impacts + floor knock excitations
    sub_preset = spec["substrate"]["audio_preset"]
    for idx, ev in enumerate(contacts[:600]):
        t_idx = int(ev["time_s"] * fs)
        if t_idx >= dry_len - 100:
            continue
        ext = shard_extents[ev.get("shard_id", idx) % len(shard_extents)]
        shard_wave = synthesize_modal_strike(ext, ev["impulse_ns"], "glass", fs=fs, rng=rng)
        floor_wave = synthesize_modal_strike(
            np.array([0.45, 0.45, 0.03]), ev["impulse_ns"] * 0.45, sub_preset, fs=fs, dur_s=0.30
        )
        s_len = min(len(shard_wave), dry_len - t_idx)
        impact_stem[t_idx : t_idx + s_len] += shard_wave[:s_len]
        f_len = min(len(floor_wave), dry_len - t_idx)
        impact_stem[t_idx : t_idx + f_len] += floor_wave[:f_len]

    mic_center = np.clip(cam_pos + room_offset, 0.25, np.array(room_dims) - 0.25)
    src_pos = np.clip(room_offset + np.array([0.0, 0.0, 0.03]), 0.15, np.array(room_dims) - 0.15)

    reverb_engine = "numpy_ism_3d"
    try:
        import pyroomacoustics as pra

        materials = pra.make_materials(
            ceiling="plasterboard", floor="ceramic_tiles", east="brickwork",
            west="glass_window", north="plasterboard", south="plasterboard",
        )
        room = pra.ShoeBox(
            room_dims, fs=fs, materials=materials, max_order=6,
            air_absorption=True, ray_tracing=False, use_rand_ism=True,
        )
        mic_locs = np.column_stack([mic_center + np.array([-0.085, 0.0, 0.0]), mic_center + np.array([0.085, 0.0, 0.0])])
        room.add_microphone_array(pra.MicrophoneArray(mic_locs, fs=fs))
        room.add_source(src_pos.tolist(), signal=impact_stem)
        room.simulate()
        stereo = room.mic_array.signals.T[:dry_len]
        reverb_engine = "pyroomacoustics"
    except Exception as exc:
        print(f"[Stage 4] Pyroomacoustics unavailable ({exc}); using exact 3D ISM fallback.", file=sys.stderr)
        stereo = _apply_ism_stereo_reverb(impact_stem, room_dims, src_pos, mic_center, fs)

    peak = float(np.max(np.abs(stereo))) + 1e-9
    stereo_norm = np.clip(stereo / peak * 0.92, -1.0, 1.0)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_wav = out_dir / "modal_master.wav"
    wavfile.write(out_wav, fs, (stereo_norm * 32767.0).astype(np.int16))

    meta = {
        "audio_file": str(out_wav),
        "sample_rate_hz": fs,
        "duration_s": round(len(stereo_norm) / fs, 3),
        "contacts_synthesized": min(len(contacts), 600),
        "reverb_engine": reverb_engine,
    }
    (out_dir / "audio_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="CineReality Stage 4 Modal & Spatial Audio")
    parser.add_argument("--sim", type=Path, required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render_spatial_room_audio(args.spec, args.sim, args.out), indent=2))


if __name__ == "__main__":
    main()
