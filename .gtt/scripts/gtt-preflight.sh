#!/usr/bin/env bash
# GTT - preflight: what a promotion set or an approval would be refused for, rehearsed in a throwaway copy.
# Writes nothing in the project, approves nothing, freezes nothing: the agent may run it.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-preflight.sh [SET] [--approve EPIC-n ...] [--json]
#
# Exit 0 nothing would be refused, 1 something would be, 2 cannot run.

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_preflight.py" "$@"
