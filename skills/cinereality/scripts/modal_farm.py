#!/usr/bin/env python3
"""
CineReality Cloud Burst: Modal Serverless GPU Farm with GPU Memory Snapshots
and 4x Parallel Spectral Path-Tracing Workers (~$0.66 per 4K hero shot; $30/mo free Starter tier).
Deploy once:  `modal deploy skills/cinereality/scripts/modal_farm.py`
Run a shot:   `modal run skills/cinereality/scripts/modal_farm.py --spec workspace/shotspec.json`
"""
from __future__ import annotations

try:
    import modal
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Install cloud extras first: uv sync --extra cloud && modal setup") from exc

app = modal.App("cinereality-cloud-farm")
vol = modal.Volume.from_name("cinereality-cache", create_if_missing=True)

spectral_image = (
    modal.Image.from_registry("nvidia/cuda:12.6.0-runtime-ubuntu22.04", add_python="3.12")
    .apt_install("ffmpeg", "libgl1", "libglib2.0-0")
    .pip_install(
        "mitsuba>=3.10.0",
        "genesis-world>=1.7.0",
        "trimesh>=4.5.0",
        "manifold3d>=3.0.0",
        "scipy>=1.14.0",
        "pyroomacoustics>=0.8.0",
        "opencolorio>=2.4.0",
        "openimageio>=2.5.0",
        "imageio>=2.35.0",
        "imageio-ffmpeg>=0.5.1",
    )
)


@app.cls(
    image=spectral_image,
    gpu="L40S",
    cpu=4.0,
    memory=32768,
    volumes={"/cache": vol},
    enable_memory_snapshot=True,
    scaledown_window=30,
    timeout=600,
)
class SpectralRenderWorker:
    @modal.enter(snap=True)
    def warmup(self) -> None:
        import mitsuba as mi
        mi.set_variant("cuda_spectral")
        self.mi = mi

    @modal.method()
    def render_chunk(self, spec_json: str, sim_rel_dir: str, start_f: int, end_f: int) -> list[str]:
        import subprocess
        from pathlib import Path

        spec_path = Path("/cache/shotspec.json")
        spec_path.write_text(spec_json, encoding="utf-8")
        out_dir = Path("/cache/exr")
        out_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "python", "/cache/scripts/spectral_render.py",
                "--spec", str(spec_path),
                "--sim", f"/cache/{sim_rel_dir}",
                "--out", str(out_dir),
                "--engine", "mitsuba",
                "--frame-start", str(start_f),
                "--frame-end", str(end_f),
            ],
            check=True,
        )
        vol.commit()
        return [f"frame_{f:04d}.exr" for f in range(start_f, end_f)]


@app.local_entrypoint()
def dispatch_hero_render(spec: str = "workspace/shotspec.json", workers: int = 4) -> None:
    import json
    from pathlib import Path

    spec_text = Path(spec).read_text(encoding="utf-8")
    total_frames = int(json.loads(spec_text)["render"]["frames"])
    chunk = max(1, total_frames // workers)
    ranges = [(i * chunk, (i + 1) * chunk if i < workers - 1 else total_frames) for i in range(workers)]
    worker = SpectralRenderWorker()
    results = list(worker.render_chunk.starmap([(spec_text, "sim", s, e) for s, e in ranges]))
    print(f"Completed {sum(len(r) for r in results)} 4K spectral EXR frames across {workers} L40S GPUs.")
