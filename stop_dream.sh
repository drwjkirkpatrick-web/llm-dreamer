#!/usr/bin/env bash
# stop_dream.sh -- Gracefully stop a running dream session.
set -euo pipefail

# Stop the harness (sends SIGTERM for graceful shutdown)
pkill -TERM -f "dream_harness.py" 2>/dev/null && echo "Dream harness stopped." || echo "No dream harness running."

# Stop the dream llama-server (dedicated port 8090)
pkill -f "llama-server.*8090" 2>/dev/null && echo "Dream server stopped." || echo "No dream server running."