# CineReality — Physics-First Photorealistic Cinema Skill for Google Antigravity

> Turn a single prompt like *"a glass falling from a table and breaking in a cinematic way"* into a physically solved, spectrally traced, acoustically synchronized, ACES 2.0-graded video — running on any laptop via zero-GPU local draft mode or ~$0.66/shot serverless cloud GPUs.

## Why Pure AI Video Breaks — And How CineReality Fixes It

End-to-end video diffusion models guess motion from statistical priors, causing glass shards to morph, teleport, lose reflections, and drift out of audio sync. **CineReality** packages a deterministic 5-stage physical-neural pipeline as an **Agent Plugins 1.1.0** bundle and **Agent Skill (`SKILL.md`)** for **Google Antigravity**:

| Stage | Engine | What It Guarantees |
| :--- | :--- | :--- |
| **1. Fracture & Dynamics** | Hertzian Mechanics + `manifold3d` CSG + **Genesis World 1.7** (w/ CPU Newtonian fallback) | True tensile failure (>55 MPa), watertight spiderweb shards, energy conservation (`<= 1.02x KE`), millisecond `contacts.json`. |
| **2. Spectral Optics** | **Mitsuba 3.10** (`cuda_spectral` / `llvm_spectral`) + Rubin (1985) BSDF (w/ linear preview fallback) | Exact soda-lime chromatic dispersion (`n_d = 1.52338`, Abbe `63.97`), `1.40x` emerald Beer-Lambert edge tint, prismatic caustics. |
| **3. Cryptomatte Protection** | Inverse `CryptoMaterial` matte + optional **Cosmos Transfer 2.5** / **DiffusionRenderer** | Refines ONLY the opaque room/table plate so diffusion never hallucinates or turns clear glass shards milky. |
| **4. Modal Room Audio** | Rayleigh-damped Modal Synth + **Pyroomacoustics** 3D RIR (w/ pure-NumPy ISM fallback) | Microsecond elastic crack burst + `4,442 ms` tumbler ring dropping to `29 ms` splinter sparkles locked to exact floor hits. |
| **5. Optics, ACES 2.0 & Critic** | Spencer Glare + 3-Bounce Halation + CMOS Noise + **ACES 2.0 OCIO** + **Cosmos-Reason2-8B** | Authentic Phantom Flex4K `85mm T2.0` `24->1000->24 fps` optical finish with closed-loop physical auditing. |

---

## 60-Second Install in Google Antigravity

### Option A: Windows (PowerShell)
```powershell
# Install globally for every Antigravity workspace
.\install.ps1 -Scope global

# Or install only for the current project workspace (.agents/plugins & .agents/skills)
.\install.ps1 -Scope workspace
```

### Option B: macOS / Linux
```bash
chmod +x install.sh
./install.sh global
```

### Option C: Antigravity CLI / Universal Skills CLI (after pushing to GitHub)
```bash
# Full Agent Plugin 1.1.0 (Skill + MCP Server + Hooks + Guardrail Rules)
agy plugin install https://github.com/maitreya5151/cinereality

# Portable SKILL.md only (Antigravity, Claude Code, Codex, Cursor)s
npx skills add maitreya5151/cinereality --skill cinereality
```

> **Important:** Start a **new** Google Antigravity session after installing so Antigravity registers the new skill metadata and `stdio` MCP server.

---

## Test Locally Immediately (Zero GPU Required)

```bash
uv sync
uv run python -m skills.cinereality.scripts.preflight --json
uv run python -m skills.cinereality.scripts.run_pipeline \
  --prompt "a soda-lime drinking glass falling from a wooden table and shattering on dark slate tiles" \
  --quality draft
```

This runs the entire 5-stage pipeline locally on CPU in seconds—generating watertight `.obj` glass shards, Hertzian stress telemetry, `contacts.json`, 48 kHz spatial stereo shattering audio (`modal_master.wav`), optical finishing, `master_4k_delivery.mp4`, and `audit.json`.

---

## Burst to 4K Hero Quality on Serverless Cloud GPUs (~$0.66/shot, $30/mo Free Tier)

No local RTX 4090/5090 required. Modal Starter includes **$30/month free compute** (~45–57 full 4K hero shots):

```bash
uv sync --extra cloud
modal setup
modal deploy skills/cinereality/scripts/modal_farm.py
modal run skills/cinereality/scripts/modal_farm.py --spec workspace/shotspec.json
```

For local NVIDIA RTX GPUs (16 GB+ VRAM):
```bash
uv sync --extra gpu --extra audio-room --extra color
```

---

## Repository Structure

```text
cinereality/
├── plugin.json                     # Agent Plugins 1.1.0 manifest
├── mcp.json                        # stdio MCP server configuration (uv run)
├── hooks.json                      # PreToolUse budget guard & PostToolUse energy check
├── pyproject.toml                  # Reproducible uv environment + optional GPU/cloud extras
├── install.ps1 / install.sh        # One-step Windows & Unix installers
├── mcp_server/
│   └── server.py                   # stdio FastMCP server + ui://cinereality/shot-inspector card
├── rules/
│   └── physical-video-guardrails.md
├── skills/cinereality/
│   ├── SKILL.md                    # Progressive-disclosure agent workflow (<250 lines)
│   ├── references/                 # Glass optics, Hertzian fracture, Phantom Flex4K, Cryptomatte
│   ├── assets/                     # Calibrated material & camera JSON presets
│   └── scripts/                    # Atomic black-box CLI stages + Modal serverless farm
├── evals/evals.json                # 20-query skill trigger evaluation suite
└── tests/test_cinereality.py       # Automated physics, optics, audio & schema pytest suite
```

## License

Apache-2.0 — see [LICENSE](LICENSE). Built to work with open physical AI tooling (Genesis World, Mitsuba 3, Pyroomacoustics, OpenColorIO, and optional NVIDIA Cosmos Transfer/Reason models).
