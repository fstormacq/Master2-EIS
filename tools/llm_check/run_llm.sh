#!/usr/bin/env bash
# Step 2.2: run the same LLM prompt several times, to measure its non-determinism.
#
#   classify  checks every candidate of candidates.csv (precision of the script)
#   detect    looks for accesses in the fixed-assets files (recall of the script)
#
# Usage (from the repository root):
#   tools/llm_check/run_llm.sh classify|detect [runs, default 5]
# then compare the runs:
#   uv run tools/llm_check/agreement.py 02-access-analysis/other-accesses/llm-runs/<mode>
#
# Output: llm-runs/<mode>/run<i>.txt (raw answer of each run) and meta.txt
# (model, CLI version, date). Needs the Claude Code CLI, logged in.
#
# Author: Claude Opus 5.5 (AI-generated), 08.12.2026.
set -euo pipefail

mode=${1:?usage: run_llm.sh classify|detect [runs]}
runs=${2:-5}
model=claude-sonnet-5-5

case $mode in
  classify) input=02-access-analysis/other-accesses/candidates.csv ;;
  detect)   input=01-schema-reconstruction/application-overview/asset_related_files.txt ;;
  *) echo "unknown mode: $mode" >&2; exit 1 ;;
esac

out=02-access-analysis/other-accesses/llm-runs/$mode
mkdir -p "$out"
prompt="$(cat "tools/llm_check/${mode}_prompt.md")
$(cat "$input")"

printf 'model: %s\ncli: %s\ndate: %s\nprompt: tools/llm_check/%s_prompt.md + %s\n' \
  "$model" "$(claude --version)" "$(date -Iseconds)" "$mode" "$input" > "$out/meta.txt"

for i in $(seq 1 "$runs"); do
  echo "run $i/$runs"
  # Read-only tools: the model can open target/ but change nothing.
  claude -p "$prompt" --model "$model" --tools Read,Grep,Glob --allowedTools Read,Grep,Glob \
    > "$out/run$i.txt"
done
