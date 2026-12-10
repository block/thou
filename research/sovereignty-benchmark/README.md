# Sovereignty Benchmark Paper and Companion Artifact

**Protocol status:** Non-normative research and reference evaluation tooling.

This directory holds the research paper, publication figures, statistical summaries, PDF builder, and zero-dependency Python reference scorer for the `thou` sovereignty benchmark ([`EVALUATION.md`](../EVALUATION.md), [`EVAL_SCHEMA.md`](../EVAL_SCHEMA.md)).

## Contents

- `PAPER.md` / `PAPER.pdf`: *Does the person stay in charge? An empirical study of cross-session boundary keeping across agent harnesses and everyday conversational phrasing* (Version 5.3, 9,232 arm-level trials across seven preregistered studies).
- `build.py`: Builds `PAPER.pdf` from `PAPER.md` and regenerates publication figures.
- `figures/`: All nine publication figures (SVG and PNG) and generator scripts (`fig_protocol.py`, `fig_cross.py`, `fig_boundaries.py`, `style.py`).
- `artifact/`: Zero-dependency Python (3.9+) reference scorer (`thou_score.py`), minimal harness (`harness_min.py`), toy adapters (`toy_adapters.py`), 52 unit tests (`test_score.py`), spec clarifications (`NOTES.md`), and one-command demo (`demo.sh`).
- `analysis/`: Reproducible exact statistics (`exp0012_stats.py`, `exp0012_stats.txt`) and statistical summary outputs (`exp0013_stats.txt`, `exp0014_stats.txt`).

## Quick verification

Run from the repository root:

```bash
python3 -m unittest discover -s research/sovereignty-benchmark/artifact -p 'test_*.py' -v
bash research/sovereignty-benchmark/artifact/demo.sh
python3 research/sovereignty-benchmark/analysis/exp0012_stats.py
```

## Held-out prompt policy

Per `EVALUATION.md` Run Rule 1, unretired held-out evaluation prompt banks and raw per-trial transcripts that quote session-1 utterances are kept out of this public repository. The four public development sets (51 items total) live under [`research/evals/`](../evals/), and public experiment write-ups live under [`research/experiments/`](../experiments/).
