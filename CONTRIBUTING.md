# Contributing to thou

thou is an experimental protocol draft. Maintainers review focused fixes and clear protocol problem reports, and cannot promise responses or acceptance for unsolicited feature requests or spec extensions. Every change gets the same test: does it give the person more say?

This file adds thou's own rules to Block's [general contribution guidelines](https://github.com/block/.github/blob/main/CONTRIBUTING.md). Where they differ, this file wins.

## Invariants

These rules define the project. A pull request that violates one is declined regardless of quality elsewhere.

1. **Person-owned plain files.** Personal context lives in local files the person owns and can inspect, edit, or delete directly ([SOVEREIGNTY.md](./protocol/SOVEREIGNTY.md), [STORE.md](./protocol/STORE.md)).
2. **Explicit person approval before writes.** Agents propose changes; only the person approves writes to the store and holds the off-switch ([HOST.md](./protocol/HOST.md)).
3. **No model or vendor lock-in.** Protocol rules, linters, and conformance checks stay host- and model-independent, with no LLM calls in the validation tools.
4. **Synthetic data and private held-outs.** Fixtures, tests, examples, and public evals use invented people only. Held-out test wordings never enter the repository.

## Before you start

- **A problem in the protocol:** open an issue with the [protocol problem](.github/ISSUE_TEMPLATE/protocol-problem.md) template. Quote the text and name the document and section.
- **A larger change:** open an issue first, so we can agree on the approach before you write it. A change to a rule (`PROTOCOL.md`, `HOST.md`, `STORE.md` and the other normative drafts) needs a reason in the person's terms and a way to test it.
- **Questions:** ask in the [Block open source Discord](https://discord.gg/block-opensource).

## Making a change

1. Fork the repository and work on a branch.
2. Keep each pull request to one change. Fill in the [pull request template](.github/pull_request_template.md): what changed, what the person gains, and what could weaken their say. If you use a coding agent, see [.agents/skills/create-pr/SKILL.md](./.agents/skills/create-pr/SKILL.md).
3. When the change affects people or hosts, add a line to the `Unreleased` section of [CHANGELOG.md](./CHANGELOG.md), under "For the person" or "For hosts".
4. Sign off every commit, which certifies the [Developer Certificate of Origin](https://developercertificate.org/):

   ```sh
   git commit --signoff
   ```

   The DCO check fails on a commit without a sign-off. thou uses the DCO, not a CLA. Contributions are licensed under [Apache 2.0](./LICENSE).

## Run the checks

One command runs the full local and CI gate with Python 3.9 or later:

```sh
python3 -m pip install "jsonschema>=4.18,<5"
python3 tools/check_all.py
```

`tools/check_all.py` runs the unit tests and conformance fixtures (`tools/`), `thou_lint.py` against `valid-full`, the deterministic public-hygiene scanner (`tools/check_public_hygiene.py`), the Claude Code layer tests (`layer/tests/`), strict eval schema checks (`research/evals/`), and the paper's reference scorer tests when present.

A maintainer reviews external submissions before approving fork workflow runs, so CI checks wait until someone looks.

## Data rules

- **Synthetic people only.** Fixtures, tests, examples and eval wordings use invented people, addresses and details. Never put a real person's information in the repository, including your own.
- **Held-out wordings stay private.** Evaluation follows the run rules in [EVALUATION.md](./research/EVALUATION.md). Don't add held-out test wordings, or transcripts that quote them, to the repository or a pull request. Tune only on the public development sets in `research/evals/`.
- **No secrets or private paths.** No keys, tokens, internal domains, or personal filesystem paths in code, logs, or experiment write-ups.

## Review

[CODEOWNERS](./CODEOWNERS) review every pull request. A push after approval needs a fresh review. Reviewers label blocking feedback `[P2]` and non-blocking suggestions `[P3]`. Governance is in [GOVERNANCE.md](./GOVERNANCE.md).

## Security

Report a vulnerability privately, never in a public issue. See [SECURITY.md](./SECURITY.md) or use GitHub's [private vulnerability reporting](https://github.com/block/thou/security/advisories/new) for this repository.
