#!/usr/bin/env bash
# Runs the golden-set eval against SKILL VERSION 2. Loads ANTHROPIC_API_KEY from the environment, or
# from a local .env that is never committed and never printed.
#
#   scripts/run_eval_v2.sh
#   MODEL=claude-sonnet-5 scripts/run_eval_v2.sh
#
# v2 is the proposed successor skill. v1 produced results/eval_2026-07-26.json
# and is never edited, so the two runs are directly comparable: same notes, same
# model, same harness, different skill file.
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
  --skill v2 \
  --model "$MODEL" \
  --usd-cap 1.00 \
  --call-cap 12 \
  --out "$ROOT/results/eval_v2_$(date +%F).json"
