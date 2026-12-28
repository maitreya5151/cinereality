# CineReality Physical Video Guardrails

- **Never fabricate physical constants or benchmark metrics.** Load material elasticity, fracture toughness, Sellmeier/Rubin optical dispersion, and Rayleigh damping strictly from `skills/cinereality/assets/materials/*.json`.
- **Enforce the Cryptomatte Optical Protection Rule.** Clear refractive glass, liquids, and caustics must NEVER be fed unmasked into an end-to-end video diffusion pass.
- **Enforce deterministic seeds.** Propagate `shotspec.json["seed"]` identically to fracture Voronoi sampling, physics rollout, spectral Monte Carlo sampling, modal phase jitter, and CMOS sensor PRNU maps.
- **Respect spend guardrails.** Never dispatch cloud GPU compute exceeding `CINEREALITY_MAX_USD_PER_SHOT` (default `$2.00`) without explicit user approval.
- **Keep MCP stdio clean.** All server diagnostics must log exclusively to `stderr`.
