---
name: create-pr
description: >-
  Create a GitHub pull request for the block/thou repository from the current
  branch: inspect merge-base changes, enforce CONTRIBUTING.md invariants, run
  the full repository check suite, ensure DCO commit sign-off, push safely, and
  open a draft pull request.
---

# Create PR

Create a GitHub pull request for `block/thou` from the current branch. Open a
draft pull request unless the contributor explicitly asks for a ready pull
request and every check has passed.

Keep agent-authored pull requests easy to review: state what changed in human
terms, show what the person gains or could lose, prove every invariant holds,
and include exact validation results.

## Step 1: Resolve Base Branch

Identify the base branch before staging or writing the pull request body.

1. Use the repository default branch (`origin/main` unless another base branch
   is explicitly targeted).
2. Fetch the base ref if it may be stale. If the branch is behind the base,
   rebase or merge cleanly before opening the pull request.

Use merge-base semantics for all branch summaries:

```sh
git merge-base origin/main HEAD
git log origin/main..HEAD --oneline
git diff origin/main...HEAD --stat
```

## Step 2: Check Scope And Invariants

Run `git status --short --branch` and review `git diff origin/main...HEAD`.

- Keep each pull request to one focused change. Never stage unrelated local
  edits.
- Confirm the change honors every invariant in `CONTRIBUTING.md`:
  1. Person-owned plain files (`SOVEREIGNTY.md`, `STORE.md`).
  2. Explicit person approval before store writes (`HOST.md`).
  3. No model or vendor lock-in; no LLM calls in validation tools.
  4. Synthetic people only; zero held-out test wordings; zero secrets, internal
     domains, or personal paths.

## Step 3: Check Changelog

If the change affects people or hosts, add a concise bullet under `Unreleased`
in `CHANGELOG.md` ("For the person" or "For hosts"). Maintenance-only changes
do not need a changelog entry.

## Step 4: Verify DCO Sign-Off

Every commit in `block/thou` must include a Developer Certificate of Origin
sign-off:

```sh
git commit --signoff
```

Inspect `git log --format=fuller origin/main..HEAD` to confirm every outgoing
commit carries `Signed-off-by` and clean public commit metadata.

## Step 5: Run The Full Check Suite

Run the single local and CI gate with Python 3.9 or later:

```sh
python3 -m pip install "jsonschema>=4.18,<5"
python3 tools/check_all.py
```

Fix every failure before pushing. Do not skip checks.

## Step 6: Write The Pull Request Title And Body

Use an imperative title under 72 characters. Fill out
`.github/pull_request_template.md` directly and concisely in plain prose:

- **What changed** and **Human outcome** in plain words.
- **Status of this change** checkbox matching the PR scope.
- **Sovereignty impact**, **Reversibility and migration**, and **Privacy and
  security** answered honestly (write `N/A` where truly maintenance-only).
- **Validation** showing the exact `python3 tools/check_all.py` result.
- Include a brief list of changed files and why each changed.

## Step 7: Push And Open A Draft PR

Push the branch to your fork (or origin branch if you have write access), then
open a draft pull request against the resolved base branch:

```sh
git push -u <remote> HEAD
gh pr create --draft --base main
```

Share the pull request URL and note any open questions or follow-ups for
maintainers. Maintainers review external submissions before approving fork CI
runs and use `[P2]` for blocking notes and `[P3]` for non-blocking suggestions.
