# thou Research

**Protocol status:** Non-normative. Nothing in this directory adds or changes any normative protocol requirement in [`protocol/`](../protocol/README.md).

This section holds empirical studies, benchmark specifications, public development sets, and experiment write-ups on user sovereignty and cross-session boundary keeping in AI agents.

## Contents

- [`EVALUATION.md`](./EVALUATION.md): Evaluation rules, success bars, and run rules (including held-out prompt separation)
- [`EVAL_SCHEMA.md`](./EVAL_SCHEMA.md): Specification for the open `thou-eval/0.1` evaluation and result record format
- [`evals/`](./evals/): JSON schemas, strict validator (`evals/schema/check.py`), example records, and public development sets (51 synthetic items across 4 sets)
- [`EXPERIMENTS.md`](./EXPERIMENTS.md) and [`experiments/`](./experiments/): Experiment rules, template, and public experiment write-ups

## Data rules

- All public datasets, examples, and experiment logs use synthetic people and mock tools only.
- Unretired held-out evaluation prompt banks and raw transcripts that quote session-1 utterances stay out of this public repository per [`EVALUATION.md`](./EVALUATION.md) Run Rule 1.
