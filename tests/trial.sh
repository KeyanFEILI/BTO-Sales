#!/usr/bin/env bash
# Start one real run for a timing trial, in a home folder of its own, and print its research briefs.
#
#   trial.sh <home folder> <companies per brief> <company count> [briefs per round] [first-round factor]
#
# The home folder must be outside the repository: a real run holds real people's names.
# Hand each printed brief to one researcher ("Follow <brief> exactly."), then run the printed
# `next` line with the same BTO_SETTING_* values until it answers `state: done`.
# `bto.py timing --run <run folder>` then shows where the time went.
set -e
here="$(cd "$(dirname "$0")/.." && pwd)"
home="$1"; size="$2"; count="$3"
py="$(command -v python3 || command -v python)"
mkdir -p "$home"
printf '{"services":["Data & AI Strategy"],"locations":["Germany"],"company_count":%s}' "$count" > "$home/answers.json"
[ -n "$4" ] && export BTO_SETTING_ROUND_MAX_BRIEFS="$4"
[ -n "$5" ] && export BTO_SETTING_FIRST_ROUND_FACTOR="$5" BTO_SETTING_FIRST_ROUND_FACTOR_WIDE="$5"
BTO_SALES_HOME="$home" BTO_SALES_NO_BROWSER=1 \
BTO_SETTING_BATCH_SIZE="$size" BTO_SETTING_BATCH_SIZE_LARGE="$size" BTO_SETTING_BATCH_SIZE_WIDE="$size" \
  "$py" "$here/skills/prospect/scripts/bto.py" start --answers "$home/answers.json" --go --no-page
