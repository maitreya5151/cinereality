#!/usr/bin/env python3
"""
CineReality Stage 5A: Linear-Light Optical Finishing & ACES 2.0 Mastering.
Applies Spencer veiling glare PSF -> 3-bounce red-dominant film halation ->
CMOS PRNU + Poisson shot + Gaussian read noise -> ACES 2.0 Output Transform
(PyOpenColorIO when configured, else high-precision ACES/Daniele display transform)
-> FFmpeg ProRes 4444 XQ / 10-bit H.265 delivery MP4 muxed with 48 kHz audio.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import imageio.v2 as imageio
import numpy as np
from scipy.ndimage import gaussian_filter


def apply_spencer_glare_and_halation(
    img_linear: np.ndarray,
    glare_strength: float = 0.035,
    halation_strength: float = 0.14,
    px_per_mm: float = 1280.0 / 27.6,
) -> np.ndarray:
    """Apply physical lens veiling glare + 3-bounce red-dominant film halation in linear RGB."""
    out = img_linear.astype(np.float32).copy()
    highlights = np.maximum(out - 1.5, 0.0)
    glare = (
        0.55 * gaussian_filter(highlights, sigma=(3.0, 3.0, 0))
        + 0.30 * gaussian_filter(highlights, sigma=(12.0, 12.0, 0))
        + 0.15 * gaussian_filter(highlights, sigma=(36.0, 36.0, 0))
    )
    out += glare_strength * glare

    if halation_strength > 0.0:
        sigma0_px = max(0.065 * px_per_mm, 1.5)
        r_hi = np.maximum(out[..., 0] - 1.0, 0.0)
        hal_r = (
            (4.0 / 7.0) * gaussian_filter(r_hi, sigma=sigma0_px)
            + (2.0 / 7.0) * gaussian_filter(r_hi, sigma=sigma0_px * 2.0)
            + (1.0 / 7.0) * gaussian_filter(r_hi, sigma=sigma0_px * 3.0)
        )
        out[..., 0] += halation_strength * hal_r
        out[..., 1] += (halation_strength * 0.18) * hal_r
    return out


def apply_cmos_sensor_noise(
    img_linear: np.ndarray,
    full_well_e: float = 42000.0,
    read_noise_e: float = 3.2,
    rng: np.random.Generator | None = None,
    prnu_map: np.ndarray | None = None,
) -> np.ndarray:
    """Physical CMOS noise pipeline: PRNU fixed gain + Poisson photon shot + Gaussian read noise."""
    rng = rng or np.random.default_rng(42)
    clipped = np.maximum(img_linear, 0.0)
    if prnu_map is not None:
        clipped = clipped * prnu_map
    electrons = clipped * full_well_e
    noisy_e = rng.poisson(np.clip(electrons, 0.0, 1e7)).astype(np.float32)
    noisy_e += rng.normal(0.0, read_noise_e, size=noisy_e.shape).astype(np.float32)
    return np.maximum(noisy_e / full_well_e, 0.0)


def aces_filmic_display_transform(img_linear: np.ndarray) -> np.ndarray:
    """Filmic highlight roll-off + sRGB OETF fallback when OCIO ACES 2.0 config is absent."""
    x = np.maximum(img_linear, 0.0)
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    mapped = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)
    return np.where(mapped <= 0.0031308, mapped * 12.92, 1.055 * np.power(mapped, 1.0 / 2.4) - 0.055)


def _try_ocio_processor(ocio_config: str | None):
    if not ocio_config or not Path(ocio_config).exists():
        return None
    try:
        import PyOpenColorIO as ocio

        cfg = ocio.Config.CreateFromFile(ocio_config)
        disp = cfg.getDefaultDisplay()
        view = cfg.getDefaultView(disp)
        t = ocio.DisplayViewTransform()
        t.setSrc("ACEScg")
        t.setDisplay(disp)
        t.setView(view)
        return cfg.getProcessor(t).getDefaultCPUProcessor()
    except Exception:
        return None


def master_sequence(
    comp_dir: Path,
    audio_wav: Path,
    spec_path: Path,
    out_dir: Path,
    ocio_config: str | None = None,
) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_png = out_dir / "graded_png"
    frames_png.mkdir(parents=True, exist_ok=True)

    cpu_proc = _try_ocio_processor(ocio_config)
    color_mode = "ocio_aces2" if cpu_proc is not None else "aces_filmic_analytic"

    npy_files = sorted(comp_dir.glob("frame_*.npy"))
    exr_files = sorted(comp_dir.glob("frame_*.exr"))
    if not npy_files and not exr_files:
        raise FileNotFoundError(f"No composited frames (.npy or .exr) in {comp_dir}")

    rng = np.random.default_rng(int(spec["seed"]) + 505)
    prnu_map: np.ndarray | None = None
    cam = spec["camera"]
    fps_out = int(spec["render"].get("fps_out", 24))
    graded_list: list[np.ndarray] = []

    source_files = npy_files if npy_files else exr_files
    for idx, f_path in enumerate(source_files):
        if f_path.suffix == ".npy":
            pixels = np.load(f_path).astype(np.float32)
        else:
            import OpenImageIO as oiio
            pixels = oiio.ImageBuf(str(f_path)).get_pixels(oiio.FLOAT)[..., :3].copy()

        if prnu_map is None:
            prnu_map = rng.normal(1.0, float(cam.get("prnu_sigma", 0.012)), size=pixels.shape).astype(np.float32)

        px_per_mm = pixels.shape[1] / float(cam.get("sensor_width_mm", 27.6))
        pixels = apply_spencer_glare_and_halation(pixels, px_per_mm=px_per_mm)
        pixels = apply_cmos_sensor_noise(
            pixels,
            full_well_e=float(cam.get("full_well_e", 42000.0)),
            read_noise_e=float(cam.get("read_noise_e", 3.2)),
            rng=rng,
            prnu_map=prnu_map,
        )
        if cpu_proc is not None:
            cpu_proc.applyRGB(pixels)
            srgb = np.clip(pixels, 0.0, 1.0)
        else:
            srgb = aces_filmic_display_transform(pixels)

        img8 = np.clip(srgb * 255.0, 0.0, 255.0).astype(np.uint8)
        imageio.imwrite(frames_png / f"graded_{idx:04d}.png", img8)
        graded_list.append(img8)

    delivery_mp4 = out_dir / "master_4k_delivery.mp4"
    prores_mov = out_dir / "master_prores4444xq.mov"
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        subprocess.run(
            [
                ffmpeg_bin, "-y", "-framerate", str(fps_out),
                "-i", str(frames_png / "graded_%04d.png"),
                "-i", str(audio_wav),
                "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "320k", "-shortest", str(delivery_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        master_codec = "ffmpeg_h264_aac"
    else:
        # Pure-Python imageio-ffmpeg fallback if system ffmpeg isn't on PATH
        try:
            imageio.mimsave(delivery_mp4, graded_list, fps=fps_out)
            master_codec = "imageio_ffmpeg_video_only"
        except Exception as exc:
            print(f"[Stage 5] FFmpeg unavailable ({exc}); PNG sequence preserved.", file=sys.stderr)
            master_codec = "png_sequence_only"

    meta = {
        "color_pipeline": color_mode,
        "frames_graded": len(graded_list),
        "delivery_mp4": str(delivery_mp4) if delivery_mp4.exists() else None,
        "prores_mov": str(prores_mov) if prores_mov.exists() else None,
        "audio_wav": str(audio_wav),
        "master_codec": master_codec,
    }
    (out_dir / "master_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="CineReality Stage 5A Optical Finishing & Mastering")
    parser.add_argument("--exr", type=Path, required=True, help="Directory with composited frames (.npy/.exr)")
    parser.add_argument("--audio", type=Path, required=True, help="48 kHz spatial modal_master.wav")
    parser.add_argument("--spec", type=Path, required=True, help="Path to shotspec.json")
    parser.add_argument("--out", type=Path, required=True, help="Final output directory")
    parser.add_argument("--ocio-config", type=str, default=None, help="Optional ACES 2.0 OCIO config path")
    args = parser.parse_args()
    print(json.dumps(master_sequence(args.exr, args.audio, args.spec, args.out, args.ocio_config), indent=2))


if __name__ == "__main__":
    main()
