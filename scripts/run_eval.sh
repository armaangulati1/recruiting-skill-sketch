#!/usr/bin/env bash
# Runs the golden-set eval. Loads ANTHROPIC_API_KEY from the environment, or
# from a local .env that is never committed and never printed.
#
#   scripts/run_eval.sh
#   MODEL=claude-sonnet-5 scripts/run_eval.sh
#
# Exit 0 = every golden case ran. Exit 2 = nothing ran, which is the honest
# authored-not-run state, not a pass.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODEL="${MODEL:-claude-haiku-4-5-20251001}"

ENV_FILE="${ENV_FILE:-$ROOT/.env}"
if [ -z "${ANTHROPIC_API_KEY:-}" ] && [ -f "$ENV_FILE" ]; then
  ANTHROPIC_API_KEY="$(grep '^ANTHROPIC_API_KEY=' "$ENV_FILE" | cut -d= -f2- | tr -d '"'"'"'')"
  export ANTHROPIC_API_KEY
fi

exec "$ROOT/.venv/bin/python" -m recruitskill.cli eval \
  --skill v1 \
  --model "$MODEL" \
  --usd-cap 1.00 \
  --call-cap 12 \
  --out "$ROOT/results/eval_$(date +%F).json"
