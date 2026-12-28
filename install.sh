#!/usr/bin/env bash
set -euo pipefail

SCOPE="${1:-global}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$SCOPE" == "global" ]]; then
  PLUGIN_DST="$HOME/.gemini/config/plugins/cinereality"
  SKILL_DST="$HOME/.gemini/config/skills/cinereality"
else
  PLUGIN_DST="$PWD/.agents/plugins/cinereality"
  SKILL_DST="$PWD/.agents/skills/cinereality"
fi

mkdir -p "$(dirname "$PLUGIN_DST")" "$(dirname "$SKILL_DST")"
rm -rf "$PLUGIN_DST" "$SKILL_DST"
cp -R "$REPO_ROOT" "$PLUGIN_DST"
cp -R "$REPO_ROOT/skills/cinereality" "$SKILL_DST"

echo "[CineReality] Plugin installed to: $PLUGIN_DST"
echo "[CineReality] Skill  installed to: $SKILL_DST"

if command -v uv >/dev/null 2>&1; then
  (cd "$PLUGIN_DST" && uv sync)
else
  echo "Install uv (https://docs.astral.sh/uv/) then run 'uv sync' inside $PLUGIN_DST"
fi

echo "Done! Start a fresh Google Antigravity session and prompt: /cinereality a glass falling from a table and breaking"
