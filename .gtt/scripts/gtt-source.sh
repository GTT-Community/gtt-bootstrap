#!/usr/bin/env bash
# GTT - design sources - copy, version, register and verify them (docs/sources/); a source is immutable once registered.
# Also the document map: which original documents the project has, in what state, and which Epics came from each (map),
# and what the person decides about them (use, hide). The logic is in gtt_design.py and gtt_documents.py.
#
# A thin wrapper: the logic is in gtt_design.py (source). See that file for the usage.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-source.sh add|adopt FILE [--id ID] [--reference] [--apply] | verify | list | impact ID
#   .gtt/scripts/gtt-source.sh map [--json] | use ID_OR_PATH --mode build|reference [--apply] | hide PATH [--undo] [--apply]

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_design.py" source "$@"
