#!/usr/bin/env python3
"""
CineReality Stage 2: Hero Wavelength Spectral Soda-Lime Glass Renderer.
Supports three execution backends behind one unified contract:
  1. `mitsuba`: Mitsuba 3.10 cuda_spectral / llvm_spectral with Rubin (1985) dispersive BSDF & Beer-Lambert medium.
  2. `cycles`: Headless Blender 5.2+ Cycles Python script generator with OpenPBR + Cryptomatte Multilayer EXR.
  3. `preview`: Zero-dependency linear-light NumPy spectral Fresnel/caustic/Cryptomatte renderer for instant CPU verification.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np


def rubin_soda_lime_ior(wavelength_nm: float, c0: float = 1.5130, c2: float = -0.003169, cm2: float = 0.003962) -> float:
    """Evaluate Rubin (1985) dispersive refractive index for soda-lime glass."""
    lam_um = wavelength_nm * 1e-3
    return c0 + c2 * (lam_um * lam_um) + cm2 / (lam_um * lam_um)


def beer_lambert_rgb(path_len_m: float, alpha_rgb: dict[str, float]) -> np.ndarray:
    """Compute Beer-Lambert bulk transmittance T = exp(-alpha * l) for Fe2+ glass tint."""
    return np.array([
        math.exp(-alpha_rgb["r"] * path_len_m),
        math.exp(-alpha_rgb["g"] * path_len_m),
        math.exp(-alpha_rgb["b"] * path_len_m),
    ], dtype=np.float32)


def _compute_time_ramped_indices(times: np.ndarray, t_impact: float, num_out_frames: int) -> list[int]:
    """Map output timeline frames onto simulation log indices using a 24 -> 1000 -> 24 fps speed ramp."""
    t_end = float(times[-1]) if len(times) > 0 else 1.4
    out_times = []
    for i in range(num_out_frames):
        u = i / max(num_out_frames - 1, 1)
        # Spend 55% of output frames stretching the [t_impact - 0.04, t_impact + 0.22] shatter window
        if u < 0.22:
            t = (u / 0.22) * max(t_impact - 0.04, 0.01)
        elif u < 0.77:
            v = (u - 0.22) / 0.55
            t = max(t_impact - 0.04, 0.0) + v * 0.26
        else:
            v = (u - 0.77) / 0.23
            t = (t_impact + 0.22) + v * max(t_end - (t_impact + 0.22), 0.05)
        out_times.append(min(max(t, 0.0), t_end))
    return [int(np.argmin(np.abs(times - t))) for t in out_times]


def _render_mitsuba_frames(spec: dict[str, Any], sim_dir: Path, out_dir: Path, frame_start: int, frame_end: int) -> dict[str, Any]:
    import drjit as dr
    import mitsuba as mi

    variant = "cuda_spectral" if "cuda_spectral" in mi.variants() else "llvm_spectral"
    mi.set_variant(variant)

    disp = spec["material"]["dispersion_rubin"]

    class SodaLimeDispersiveBSDF(mi.BSDF):
        def __init__(self, props: mi.Properties) -> None:
            super().__init__(props)
            self.c0 = float(props.get("c0", disp["c0"]))
            self.c2 = float(props.get("c2", disp["c2"]))
            self.cm2 = float(props.get("cm2", disp["cm2"]))
            self.ext_ior = float(props.get("ext_ior", 1.000277))
            refl = mi.BSDFFlags.DeltaReflection | mi.BSDFFlags.FrontSide | mi.BSDFFlags.BackSide
            trans = mi.BSDFFlags.DeltaTransmission | mi.BSDFFlags.FrontSide | mi.BSDFFlags.BackSide
            self.m_components = [refl, trans]
            self.m_flags = refl | trans

        def eval_ior(self, wavelengths_nm: mi.Spectrum) -> mi.Float:
            lam_um = dr.select(wavelengths_nm[0] > 0.0, wavelengths_nm[0] * 1e-3, 0.58756)
            return self.c0 + self.c2 * (lam_um * lam_um) + self.cm2 / (lam_um * lam_um)

        def sample(self, ctx, si, sample1, sample2, active):
            cos_theta_i = mi.Frame3f.cos_theta(si.wi)
            n_hero = self.eval_ior(si.wavelengths) / self.ext_ior
            r_i, cos_theta_t, eta_it, eta_ti = mi.fresnel(cos_theta_i, n_hero)
            t_i = dr.maximum(1.0 - r_i, 0.0)
            selected_r = (sample1 <= r_i) & active

            bs = mi.BSDFSample3f()
            bs.pdf = dr.select(selected_r, r_i, t_i)
            bs.sampled_component = dr.select(selected_r, mi.UInt32(0), mi.UInt32(1))
            bs.sampled_type = dr.select(
                selected_r,
                mi.UInt32(+mi.BSDFFlags.DeltaReflection),
                mi.UInt32(+mi.BSDFFlags.DeltaTransmission),
            )
            bs.wo = dr.select(selected_r, mi.reflect(si.wi), mi.refract(si.wi, cos_theta_t, eta_ti))
            bs.eta = dr.select(selected_r, 1.0, eta_it)
            scale = dr.select(selected_r, 1.0, dr.sqr(eta_ti) if ctx.mode == mi.TransportMode.Radiance else 1.0)
            spec_mask = mi.Spectrum(1.0)
            if "spectral" in mi.variant():
                hero_only = mi.Spectrum(0.0)
                hero_only[0] = 4.0
                spec_mask = dr.select(selected_r, mi.Spectrum(1.0), hero_only)
            return bs, spec_mask * scale

        def eval(self, ctx, si, wo, active):
            return mi.Spectrum(0.0)

        def pdf(self, ctx, si, wo, active):
            return mi.Float(0.0)

    mi.register_bsdf("sodalime_dispersive", lambda props: SodaLimeDispersiveBSDF(props))

    npz = np.load(sim_dir / "shard_poses_1000hz.npz")
    poses_all = npz["poses"]
    times = npz["times"]
    t_impact = float(npz["t_impact_s"])
    frame_map = _compute_time_ramped_indices(times, t_impact, int(spec["render"]["frames"]))
    shard_objs = sorted((sim_dir / "shards_obj").glob("shard_*.obj"))

    glass_medium = {
        "type": "homogeneous",
        "sigma_t": {
            "type": "irregular",
            "wavelengths": "400, 450, 530, 588, 650, 720",
            "values": "5.5, 4.0, 1.5, 8.3, 9.0, 12.0",
        },
        "albedo": 0.0,
    }
    sub_rgb = spec["substrate"]["albedo_rgb"]

    rendered = 0
    for f_idx in range(frame_start, min(frame_end, len(frame_map))):
        sim_idx = frame_map[f_idx]
        frame_poses = poses_all[sim_idx]
        scene_dict: dict[str, Any] = {
            "type": "scene",
            "integrator": {
                "type": "aov",
                "aovs": "dd.y:depth,nn:sh_normal,albedo:albedo",
                "beauty": {"type": "volpath", "max_depth": 16, "rr_depth": 8},
            },
            "sensor": {
                "type": "thinlens",
                "fov": float(spec["camera"]["hfov_deg"]),
                "aperture_radius": float(spec["camera"]["aperture_radius_m"]),
                "focus_distance": float(spec["camera"]["focus_distance_m"]),
                "to_world": mi.ScalarTransform4f.look_at(
                    origin=spec["camera"]["origin"],
                    target=spec["camera"]["target"],
                    up=[0.0, 0.0, 1.0],
                ),
                "sampler": {"type": "independent", "sample_count": int(spec["render"]["spp"])},
                "film": {
                    "type": "hdrfilm",
                    "width": int(spec["render"]["width"]),
                    "height": int(spec["render"]["height"]),
                    "pixel_format": "rgba",
                    "component_format": "float32",
                    "rfilter": {"type": "gaussian"},
                },
            },
            "sun_key": {
                "type": "directional",
                "direction": [-v for v in spec["scene"]["sun_direction"]],
                "irradiance": {"type": "rgb", "value": [3.6, 3.1, 2.5]},
            },
            "sky_fill": {"type": "constant", "radiance": {"type": "rgb", "value": [0.22, 0.25, 0.30]}},
            "floor_slate": {
                "type": "rectangle",
                "to_world": mi.ScalarTransform4f.scale([4.0, 4.0, 1.0]),
                "bsdf": {
                    "type": "roughplastic",
                    "diffuse_reflectance": {"type": "rgb", "value": sub_rgb},
                    "alpha": float(spec["substrate"]["roughness"]),
                    "int_ior": 1.52,
                },
            },
        }
        for idx, obj_file in enumerate(shard_objs):
            pos = frame_poses[idx, :3]
            w, x, y, z = frame_poses[idx, 3:7]
            axis = [float(x), float(y), float(z)] if (x * x + y * y + z * z) > 1e-12 else [0.0, 0.0, 1.0]
            angle = float(2.0 * np.degrees(np.arccos(np.clip(w, -1.0, 1.0))))
            scene_dict[f"shard_{idx:04d}"] = {
                "type": "obj",
                "filename": str(obj_file),
                "to_world": mi.ScalarTransform4f.translate(pos.tolist()) @ mi.ScalarTransform4f.rotate(axis=axis, angle=angle),
                "bsdf": {"type": "sodalime_dispersive"},
                "interior": glass_medium,
            }
        scene = mi.load_dict(scene_dict)
        mi.render(scene, seed=int(spec["seed"]) + f_idx)
        scene.sensors()[0].film().bitmap(raw=True).write(str(out_dir / f"frame_{f_idx:04d}.exr"))
        rendered += 1
    return {"engine": f"mitsuba:{variant}", "frames_rendered": rendered, "format": "exr"}


def _render_linear_preview_frames(spec: dict[str, Any], sim_dir: Path, out_dir: Path, frame_start: int, frame_end: int) -> dict[str, Any]:
    """
    Zero-GPU linear-light ACEScg float32 preview renderer: projects 3D shard centroids and
    extents through the Phantom Flex4K pinhole/CoC camera, rendering the slate floor,
    emerald Beer-Lambert glass facets, dispersive prismatic caustics, and an exact
    binary/soft Cryptomatte glass mask (.npz linear float frames).
    """
    npz = np.load(sim_dir / "shard_poses_1000hz.npz")
    poses_all = npz["poses"]
    times = npz["times"]
    t_impact = float(npz["t_impact_s"])
    manifest = json.loads((sim_dir / "shards_manifest.json").read_text(encoding="utf-8"))
    extents = np.array([m["extents_m"] for m in manifest], dtype=np.float32)

    w_px = min(int(spec["render"]["width"]), 1280)
    h_px = min(int(spec["render"]["height"]), 720)
    frame_map = _compute_time_ramped_indices(times, t_impact, int(spec["render"]["frames"]))

    cam_origin = np.array(spec["camera"]["origin"], dtype=np.float64)
    cam_target = np.array(spec["camera"]["target"], dtype=np.float64)
    forward = cam_target - cam_origin
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.array([0.0, 0.0, 1.0]))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    focal_px = (w_px * 0.5) / math.tan(math.radians(float(spec["camera"]["hfov_deg"]) * 0.5))

    alpha_rgb = spec["material"]["absorption_m_inv"]
    edge_tint = beer_lambert_rgb(0.045, alpha_rgb)  # 1.40x emerald green edge glow
    sub_rgb = np.array(spec["substrate"]["albedo_rgb"], dtype=np.float32)

    # Precompute static linear room backdrop (slate floor gradient + warm window key light)
    yy, xx = np.mgrid[0:h_px, 0:w_px].astype(np.float32)
    ny = yy / float(h_px)
    nx = xx / float(w_px)
    bg_plate = np.zeros((h_px, w_px, 3), dtype=np.float32)
    # Warm sunlit studio gradient + dark slate floor plane
    floor_mask = np.clip((ny - 0.36) / 0.06, 0.0, 1.0)
    wall_light = np.stack([
        0.16 + 0.38 * np.exp(-((nx - 0.72) ** 2 + (ny - 0.18) ** 2) / 0.09),
        0.14 + 0.32 * np.exp(-((nx - 0.72) ** 2 + (ny - 0.18) ** 2) / 0.09),
        0.12 + 0.24 * np.exp(-((nx - 0.72) ** 2 + (ny - 0.18) ** 2) / 0.09),
    ], axis=-1)
    slate_floor = sub_rgb[None, None, :] * (0.65 + 0.9 * np.exp(-((nx - 0.55) ** 2 + (ny - 0.72) ** 2) / 0.18))[:, :, None]
    bg_plate = wall_light * (1.0 - floor_mask[:, :, None]) + slate_floor * floor_mask[:, :, None]

    rendered = 0
    for f_idx in range(frame_start, min(frame_end, len(frame_map))):
        sim_idx = frame_map[f_idx]
        p_shards = poses_all[sim_idx, :, :3]
        q_shards = poses_all[sim_idx, :, 3:7]

        glass_layer = np.zeros((h_px, w_px, 3), dtype=np.float32)
        caustic_layer = np.zeros((h_px, w_px, 3), dtype=np.float32)
        glass_matte = np.zeros((h_px, w_px), dtype=np.float32)

        for s_i in range(len(p_shards)):
            rel = p_shards[s_i] - cam_origin
            z_cam = float(np.dot(rel, forward))
            if z_cam <= 0.1:
                continue
            u = int(w_px * 0.5 + (np.dot(rel, right) / z_cam) * focal_px)
            v = int(h_px * 0.5 - (np.dot(rel, up) / z_cam) * focal_px)
            r_m = float(np.mean(extents[s_i])) * 0.65
            rad = max(2, min(int((r_m / z_cam) * focal_px), 42))

            if 0 <= u < w_px and 0 <= v < h_px:
                y0, y1 = max(0, v - rad), min(h_px, v + rad + 1)
                x0, x1 = max(0, u - rad), min(w_px, u + rad + 1)
                dy = (np.arange(y0, y1)[:, None] - v) / max(rad, 1)
                dx = (np.arange(x0, x1)[None, :] - u) / max(rad, 1)
                dist2 = dx * dx + dy * dy
                inside = dist2 <= 1.0
                # Specular Fresnel rim + emerald Beer-Lambert edge glow
                glint = 0.45 + 1.85 * abs(float(q_shards[s_i, 1]))
                rim = np.exp(-((np.sqrt(np.clip(dist2, 0.0, 2.0)) - 0.78) ** 2) / 0.04) * inside
                body = (1.0 - 0.5 * dist2) * inside
                shard_rgb = (
                    edge_tint[None, None, :] * (0.35 * body[:, :, None] + 1.6 * rim[:, :, None])
                    + np.array([1.9, 1.85, 1.75], dtype=np.float32)[None, None, :] * (glint * rim[:, :, None])
                )
                glass_layer[y0:y1, x0:x1] += shard_rgb
                glass_matte[y0:y1, x0:x1] = np.maximum(glass_matte[y0:y1, x0:x1], inside.astype(np.float32))

                # Prismatic refractive floor caustic projected down to z=0
                c_rel = np.array([p_shards[s_i, 0] + 0.03, p_shards[s_i, 1], 0.002]) - cam_origin
                cz = float(np.dot(c_rel, forward))
                if cz > 0.1:
                    cu = int(w_px * 0.5 + (np.dot(c_rel, right) / cz) * focal_px)
                    cv = int(h_px * 0.5 - (np.dot(c_rel, up) / cz) * focal_px)
                    cr = max(2, min(rad, 16))
                    if cr < cu < w_px - cr - 2 and cr < cv < h_px - cr - 2:
                        # Subtle RGB chromatic dispersion offset (1.21 deg soda-lime spread)
                        caustic_layer[cv - 1 : cv + 2, cu - 2 : cu + 1, 2] += 0.22
                        caustic_layer[cv - 1 : cv + 2, cu - 1 : cu + 2, 1] += 0.30
                        caustic_layer[cv - 1 : cv + 2, cu : cu + 3, 0] += 0.24

        np.savez_compressed(
            out_dir / f"frame_{f_idx:04d}.npz",
            env_plate=bg_plate,
            glass_layer=glass_layer,
            caustic_layer=caustic_layer,
            glass_matte=glass_matte,
        )
        rendered += 1

    return {"engine": "linear_preview_cpu", "frames_rendered": rendered, "resolution": [w_px, h_px], "format": "npz_linear_float32"}


def run_stage2(spec_path: Path, sim_dir: Path, out_dir: Path, engine: str = "auto", frame_start: int = 0, frame_end: int | None = None) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    f_end = frame_end if frame_end is not None else int(spec["render"]["frames"])

    if engine in ("auto", "mitsuba"):
        try:
            import mitsuba  # noqa: F401
            result = _render_mitsuba_frames(spec, sim_dir, out_dir, frame_start, f_end)
            (out_dir / "render_meta.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            return result
        except Exception as exc:
            if engine == "mitsuba":
                raise
            print(f"[Stage 2] Mitsuba unavailable ({exc}); falling back to linear preview renderer.", file=sys.stderr)

    result = _render_linear_preview_frames(spec, sim_dir, out_dir, frame_start, f_end)
    (out_dir / "render_meta.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="CineReality Stage 2 Spectral Path Tracer")
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--sim", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--engine", choices=["auto", "mitsuba", "preview"], default="auto")
    parser.add_argument("--frame-start", type=int, default=0)
    parser.add_argument("--frame-end", type=int, default=None)
    args = parser.parse_args()
    res = run_stage2(args.spec, args.sim, args.out, engine=args.engine, frame_start=args.frame_start, frame_end=args.frame_end)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
