#!/usr/bin/env bash
# GTT order of execution - the person's list of Epics (gtt-domain/order.md) and the one answer to "what comes next". A thin wrapper: the logic
# is in gtt_order.py.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-order.sh show [--json]                           the order, what comes next, why an Epic is skipped
#   .gtt/scripts/gtt-order.sh set --sha SHA --list EPIC-n,EPIC-m [--apply]   the person's act (`gtt order`, Sonar): save the whole list; --clear removes it
#   .gtt/scripts/gtt-order.sh move EPIC-n --first|--last|--before X|--after X|--out --sha SHA [--apply]   the same act for one Epic
#   .gtt/scripts/gtt-order.sh ask [--apply]                           the agent asks the order once, in the engine's words
#
# Exit 0 = ok, 1 = refused, 2 = cannot run, 3 = the list changed since it was shown, 4 = a person's proof is missing.

set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_order.py" "$@"
