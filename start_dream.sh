#!/usr/bin/env bash
# start_dream.sh -- Start the LLM dream harness for an overnight session.
#
# Usage:
#   ./start_dream.sh                          # until stopped, no personality
#   ./start_dream.sh --duration 480           # 8 hours
#   ./start_dream.sh --duration 480 --personality nux_moschata
#   ./start_dream.sh --duration 240 --personality agaricus_muscarius --seed 5
#
# All args after the script are passed to dream_harness.py.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check model exists
MODEL="${DREAM_MODEL:-$HOME/models/hermes3-3b-q5_k_m.gguf}"
if [[ ! -f "$MODEL" ]]; then
  echo "Error: model not found at $MODEL" >&2
  exit 1
fi

# Check llama-server
SERVER="${DREAM_LLAMA_SERVER:-$HOME/llama.cpp/build/bin/llama-server}"
if [[ ! -x "$SERVER" ]]; then
  echo "Error: llama-server not found at $SERVER" >&2
  exit 1
fi

# Stop any existing dream server
pkill -f "llama-server.*dream" 2>/dev/null || true
pkill -f "dream_harness.py" 2>/dev/null || true
sleep 1

echo "Starting LLM Dream Harness..."
echo "  Model: $(basename "$MODEL")"
echo "  Args: $*"
echo ""

python3 dream_harness.py "$@"