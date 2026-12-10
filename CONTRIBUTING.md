# Contributing to thou

Thank you for helping. The thou protocol is an experimental draft, so a clear problem report is as useful as a patch. Every change gets the same test: does it give the person more say?

This file adds thou's own rules to Block's [general contribution guidelines](https://github.com/block/.github/blob/main/CONTRIBUTING.md). Where they differ, this file wins.

## Before you start

- **A problem in the protocol:** open an issue with the [protocol problem](.github/ISSUE_TEMPLATE/protocol-problem.md) template. Quote the text and name the document and section.
- **A larger change:** open an issue first, so we can agree on the approach before you write it. A change to a rule (`PROTOCOL.md`, `HOST.md`, `STORE.md` and the other normative drafts) needs a reason in the person's terms and a way to test it.
- **Questions:** ask in the [Block open source Discord](https://discord.gg/block-opensource).

## Making a change

1. Fork the repository and work on a branch.
2. Keep each pull request to one change. Fill in the [pull request template](.github/pull_request_template.md): what changed, what the person gains, and what could weaken their say.
3. When the change affects people or hosts, add a line to the `Unreleased` section of [CHANGELOG.md](./CHANGELOG.md), under "For the person" or "For hosts".
4. Sign off every commit, which certifies the [Developer Certificate of Origin](https://developercertificate.org/):

   ```sh
   git commit --signoff
   ```

   The DCO check fails on a commit without a sign-off. thou uses the DCO, not a CLA. Contributions are licensed under [Apache 2.0](./LICENSE).

## Run the checks

The same checks run on every pull request. Run them first with Python 3.9 or later:

```sh
python -m pip install "jsonschema>=4.18,<5"
python -m unittest discover -s tools -p 'test_*.py'
python tools/thou_lint.py protocol/conformance/fixtures/valid-full/store
python -m unittest discover -s layer/tests -p 'test_*.py'
python research/evals/schema/check.py --strict research/evals/*/*.json
```

If `research/sovereignty-benchmark/artifact/` exists, also run `python -m unittest discover -s research/sovereignty-benchmark/artifact -p 'test_*.py'`.

A maintainer approves the first workflow run for a new contributor, so your checks may wait until someone looks.

## Data rules

- **Synthetic people only.** Fixtures, tests, examples and eval wordings use invented people, addresses and details. Never put a real person's information in the repository, including your own.
- **Held-out wordings stay private.** Evaluation follows the run rules in [EVALUATION.md](./research/EVALUATION.md). Don't add held-out test wordings, or transcripts that quote them, to the repository or a pull request. Tune only on the public development sets in `research/evals/`.
- **No secrets.** No keys, tokens or private paths in code, logs or experiment write-ups.

## Review

[CODEOWNERS](./CODEOWNERS) review every pull request. A push after approval needs a fresh review. Governance is in [GOVERNANCE.md](./GOVERNANCE.md).

## Security

Report a vulnerability privately, not in an issue. Use GitHub's [private vulnerability reporting](https://github.com/block/thou/security/advisories/new) for this repository.
