#!/usr/bin/env bash
# GTT - notes: the person's own notebook about the development, before anything is an idea they launch.
#
# A thin wrapper: the logic is in gtt_notes.py. See that file for the usage.
#
# Usage (from the project root):
#   .gtt/scripts/gtt-notes.sh add --topic T (--text X | --file F) [--doc PATH] [--ref REF] [--apply]
#   .gtt/scripts/gtt-notes.sh link --topic T --entry KEY --idea IDEA-n [--apply] | index [--apply] | list [--json]
#
# Exit 0 = ok, 1 = refused, 2 = cannot run, 3 = STALE (the note changed since it was read).

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_notes.py" "$@"
