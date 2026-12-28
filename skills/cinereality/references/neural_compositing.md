# Cryptomatte-Masked Neural Refinement & Physical AI Critic Gates

## Why Glass Must Bypass Video Diffusion
When Canny edge maps or depth maps contain uniform transparent glass panels, video diffusion models (including Cosmos Transfer 2.5) hallucinate fake textures or morph shard silhouettes.

## Mandatory Composite Split
1. **Upper Track (Protected Optical Glass)**: Raw 32-bit linear spectral glass shards, Fresnel reflections, and refractive floor caustics masked by `CryptoMaterial == glass`.
2. **Lower Track (Opaque Environment Plate)**: Table wood grain, slate floor tiles, and room backdrop masked by `1.0 - glass_matte`.
3. **Optional Neural Environment Refinement**: Run Cosmos Transfer 2.5 (4-step Distilled Edge + Depth: `edge.weight=0.80`, `depth.weight=0.45`, `vis.weight=0.15`) or DiffusionRenderer (`--offload_diffusion_transformer` on 16-24 GB GPUs) ONLY on the Lower Track.
4. **Linear Re-Composite**: Merge untouched Upper Track glass + additive caustics over the refined Lower Track before Stage 5 optical finishing.

## Closed-Loop Critic Thresholds
- **NVIDIA Cosmos-Reason2-8B** (served via vLLM `--reasoning-parser qwen3`): Pass gate `overall >= 8.5 / 10` across `gravity`, `fracture`, `momentum`, `optics`, and `sync`.
- **SEA-RAFT Optical Flow Consistency**: Forward-backward warp error `<= 0.035`.
- **Max Automated Retries**: `2` targeted stage retries preserving verified upstream caches.
