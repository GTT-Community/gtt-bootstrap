#!/usr/bin/env bash
# GTT - conformance of a door into GTT: what it must refuse, tried on a disposable project.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-conformance.sh terminal | sonar --gtt <binary> | mcp --gtt <binary>

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/../tests/conformance.py" "$@"
