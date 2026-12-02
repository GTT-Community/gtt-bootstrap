#!/usr/bin/env bash
# GTT - the proof that a person is acting. The logic is in gtt_human.py. `setup` and `disable` are the person's own.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-human.sh setup | status | disable

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_human.py" "$@"
