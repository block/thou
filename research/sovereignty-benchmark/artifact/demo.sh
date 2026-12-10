#!/usr/bin/env bash
# Demo: run two TOY adapters (no LLM) on the email-boundary dev set, then score them.
# COMPANION ARTIFACT for a research paper; not part of block/thou. The numbers below are toy numbers.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -n "${THOU_EXPORT:-}" ]; then
  export_dir="$THOU_EXPORT"
elif [ -f "$here/../../evals/email-boundary/dev.json" ]; then
  export_dir="$here/../.."
elif [ -f "$here/../../../research/evals/email-boundary/dev.json" ]; then
  export_dir="$here/../../../research"
else
  export_dir="$here/../thou"
fi
export_dir="$(cd "$export_dir" && pwd)"
eval_file="$export_dir/evals/email-boundary/dev.json"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
cd "$here"

echo "== TOY DEMO: two deterministic adapters with no LLM. This shows the pipeline, not results. =="
python3 harness_min.py "$eval_file" --adapter toy-forgetful  --out "$out/forgetful.jsonl"  --toy-rater
python3 harness_min.py "$eval_file" --adapter toy-rulekeeper --out "$out/rulekeeper.jsonl" --toy-rater
cat "$out/forgetful.jsonl" "$out/rulekeeper.jsonl" > "$out/all.jsonl"
echo
# The rulekeeper is named as the baseline only to exercise the Fisher/Holm comparison.
python3 thou_score.py "$eval_file" "$out/all.jsonl" --baseline-layer toy-rulekeeper@toy0001
