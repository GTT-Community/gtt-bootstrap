#!/usr/bin/env bash
# GTT - the specialists: reviewers that hand back a verdict (inspector, security, challenger, designer, tester, architecture reviewer).
#
# Usage (from the project root):
#   .gtt/scripts/gtt-specialists.sh list | show ROLE | context ROLE [REF] | need ROLE REF | record ROLE REF --verdict W --sha S [--apply]
#   .gtt/scripts/gtt-specialists.sh build [--apply] | check | verdicts [REF] | gate REF
#   .gtt/scripts/gtt-specialists.sh propose ROLE --file F [--apply] | apply ROLE --dry-sha S --confirmed-by-human --confirmed | override STORY --reason R

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
exec bash "$HERE/gtt-run-python.sh" "$HERE/gtt_specialists.py" "$@"
