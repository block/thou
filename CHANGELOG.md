# Changelog

All notable changes to `thou` are documented here. Pre-1.0 (`0.x`) releases are experimental drafts; see [CONTRIBUTING.md](./CONTRIBUTING.md#versioning-and-releases) for versioning rules and release steps.

## [Unreleased]

### Fixed

- If a suggestion changes as you turn it down, thou asks you to review it again and leaves the refusal out of your journal.

## [0.2.0] - 2026-12-18

### Upgrading from 0.1.0

- **Update every agent first** (layer installs and pasted rules blocks from [SETUP.md](./protocol/SETUP.md)) before upgrading `policy.json`, because v0.1 hosts stop writing once `policy.json` says `"spec": "0.2"`.
- **Stores with `policy.json` (`"spec": "0.1"` or omitted):** v0.2 hosts keep reading and honor turning memory off, and wait for your approval before other writes. Approve the host's upgrade prompt (`upgrade` in `layer/`) or set `"spec": "0.2"` by hand; all other fields stay intact and the change is journaled as `person direct`. If memory is off, edit `policy.json` by hand or approve MCP `policy(state="off", upgrade=true)` first and turn memory on in a separate approval ([HOST.md H1.5](./protocol/HOST.md#1-mounting)).
- **Stores with no `policy.json`, and all other store files:** No change is needed.

### Added

- **Reference host layer (`layer/`):** Experimental Python MCP server and hooks (plugin `0.2.0`, Steward-level behavior, no conformance claim) for Claude Code, goose (1.60.1+), and Codex (0.166+), fencing store files, enforcing per-call approvals (`start`, `decide`, `edit`, `policy`, `upgrade`), and checking own-words provenance ([layer/README.md](./layer/README.md)).
- **Standing rules (`rules.md`):** Person-set boundaries enforced before tool calls across sessions and while memory is off, with confirmation required to lift an active rule and byte-preserving edits ([STORE.md §11](./protocol/STORE.md#11-rulesmd), [HOST.md §8](./protocol/HOST.md#8-standing-rules)).
- **Forgetting & tombstones (`forgotten.json`):** Salted-hash suppression of forgotten words in new and rewritten proposals, pending-proposal pruning, next-turn `undo`, and client memory-file cleanup hints in `layer/` ([STORE.md §10](./protocol/STORE.md#10-forgottenjson), [HOST.md H5.2 / H5.4](./protocol/HOST.md#5-revocation)).
- **Own-words provenance (`words-from`):** Defines the person's own words, latest message, and approval once; proposals record source (`person`, `pasted`, `agent`) and review surfaces non-person or unchecked words; pasted, quoted, or reported text cannot trigger edits, rules, or revocation ([HOST.md Definitions](./protocol/HOST.md#definitions), [H3.7–H3.10](./protocol/HOST.md#3-writing), [STORE.md S6.4 / S6.15](./protocol/STORE.md#6-proposals)).
- **Conformance suites:** Standing-rule hearing and tool-coverage suite (246 conversation cases, 30 tool cases in [`protocol/conformance/rules/`](./protocol/conformance/rules/README.md)) and black-box tests 19–20 ([HOST.md](./protocol/HOST.md#black-box-conformance), [TRACEABILITY.md](./protocol/conformance/TRACEABILITY.md)).
- **Sovereignty benchmark & research (non-normative):** [`EVALUATION.md`](./research/EVALUATION.md), `thou-eval/0.1` schema ([`EVAL_SCHEMA.md`](./research/EVAL_SCHEMA.md)), [`FACETS.md`](./protocol/notes/FACETS.md), four public dev evals (`tools/test_evals.py`), research paper v5.3 (9,232 arm-level trials) with reference scorer ([`research/sovereignty-benchmark/`](./research/sovereignty-benchmark/README.md)), and Experiments [0012](./research/experiments/0012-keep-a-boundary-in-a-fresh-session.md)–[0014](./research/experiments/0014-fresh-held-out-capture-check.md).
- **Contributor & CI tooling:** [`CONTRIBUTING.md`](./CONTRIBUTING.md), [`SECURITY.md`](./SECURITY.md), [`GOVERNANCE.md`](./GOVERNANCE.md), unified check runner (`tools/check_all.py`), and public-hygiene gate (`tools/check_public_hygiene.py`).

### Changed

- **Store format `spec` bumped to `"0.2"`:** Missing `spec` in `policy.json` still means `"0.1"` so v0.1 and v0.2 hosts never disagree; v0.2 hosts support person-approved `0.1 -> 0.2` upgrades and [`protocol/SETUP.md`](./protocol/SETUP.md) links target `v0.2.0` ([STORE.md S5.4](./protocol/STORE.md#5-policyjson), [HOST.md H0.3 / Test 11](./protocol/HOST.md)).
- **Revocation & missing-switch safety:** Turning memory off takes one own-words request with no approval prompt (`person direct`, [HOST.md H5.5](./protocol/HOST.md#5-revocation)); turning it back on or deleting context requires own words or approval ([H5.6–H5.7](./protocol/HOST.md#5-revocation)); a missing `policy.json` defaults to off if `journal.md` previously recorded one ([STORE.md S5.1](./protocol/STORE.md#5-policyjson)).
- **Recall, proposals, briefings & setup:** Stored context never authorizes external actions ([HOST.md H2.2–H2.3](./protocol/HOST.md#2-recall)); proposals exclude task outputs ([H3.8](./protocol/HOST.md#3-writing)); short briefings retain unread-source coverage ([BRIEFING.md B6](./protocol/BRIEFING.md#rules)); [SETUP.md](./protocol/SETUP.md) optionally saves identity details in `topics/identity.md`.
- **Repository layout:** Reorganized top-level directories into [`protocol/`](./protocol/README.md) (normative specs, `notes/`, `conformance/`), [`research/`](./research/README.md), [`design/`](./design/README.md), [`layer/`](./layer/README.md), and [`tools/`](./tools/README.md), with a Simplified Technical English [`README.md`](./README.md).
- **Linter & black-box tests:** Updated [`thou-lint`](./tools/README.md) and fixtures for `spec: "0.2"`, `policy-gone-off`, `forgotten.json`, `rules.md`, `words-from`, and journal checks; tightened black-box tests 2, 5–7, 9, 11–15, and 18.

## [0.1.0] - 2026-11-17

### Upgrading from earlier drafts

- **Watches:** Move lines under `## Watches` in `me.md` to `watches.md`, one list item per watch.
- **Proposals:** Replace a `Status:` line with YAML front matter starting on line 1 ([STORE.md §6](./protocol/STORE.md#6-proposals)); proposals without valid front matter are treated as refused.
- **Journal:** Existing lines stay untouched; new entries follow [STORE.md §7](./protocol/STORE.md#7-journal).
- **Policy:** No change needed; extra fields in `policy.json` now keep memory on instead of turning it off.

### Added

- **Protocol specifications:** [STORE.md](./protocol/STORE.md) (plain-file store layout in `~/.me/`, `policy.json`, proposal front matter, append-only `journal.md`, store lock), [HOST.md](./protocol/HOST.md) (Reader, Proposer, Steward, and Briefer conformance levels and 18 black-box tests), [BRIEFING.md](./protocol/BRIEFING.md), [PROTOCOL.md](./protocol/PROTOCOL.md) (including the paste-in form for instructed hosts), [SETUP.md](./protocol/SETUP.md), and [SOVEREIGNTY.md](./protocol/SOVEREIGNTY.md).
- **Conformance & linter:** Requirement traceability matrix ([TRACEABILITY.md](./protocol/conformance/TRACEABILITY.md)) and [`thou-lint`](./tools/README.md) store validator with synthetic fixture stores.

### Changed

- **Project name:** Renamed the protocol from `me.md` to `thou` (`me.md` and `~/.me/` stay unchanged).
- **Normative wording:** Standardized [HOST.md](./protocol/HOST.md), [STORE.md](./protocol/STORE.md), and [BRIEFING.md](./protocol/BRIEFING.md) on BCP 14 key words.

### Not decided in this release

- Still under test ([SOVEREIGNTY.md](./protocol/SOVEREIGNTY.md#what-remains-under-test)): primary format, proposal edits/removals, detecting external edits, undo/retention windows, in-file scopes, encryption/sync, conformance level cuts, and shared briefing cursors.

[0.2.0]: https://github.com/block/thou/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/block/thou/releases/tag/v0.1.0
