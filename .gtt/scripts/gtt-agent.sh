#!/usr/bin/env bash
# GTT - the agent's own work on its plan (Stories), as declared operations. Never an Epic: that is the person's.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-agent.sh story-set REF --sha SHA --fields JSON [--apply]
#   .gtt/scripts/gtt-agent.sh story-add --epic EPIC-n --title T [--apply]

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_agent.py" "$@"
