#!/usr/bin/env bash
set -euo pipefail
if ! command -v uv >/dev/null 2>&1; then
  echo "[brotato-agent-kit] uv is not installed."
  echo "Install via: curl -LsSf https://astral.sh/uv/install.sh | sh"
  echo "Then restart your terminal / Harness and re-run ./bootstrap.sh."
  exit 1
fi
uv sync
uv run brotato-kit setup --check --json
echo ""
echo "To apply mod deployment / user config merge, run:"
echo "  uv run brotato-kit setup --yes"
