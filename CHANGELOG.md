# Changelog

Each release is a tag of the form `vX.Y.Z`. A host that claims conformance names the release and the level, for example "conforms to thou v0.2.0 at the Steward level". Every 0.x release is an experimental draft. Before version 1.0, versions follow three rules:

- **A patch release** (0.1.1) changes wording only. Anything that conforms to 0.1.0 also conforms to 0.1.1.
- **A minor release** (0.2.0) is any change to what conforms: a requirement, a file format, a level, or a test. A minor release can change the normative drafts, and each minor version is its own store format ([STORE.md S5.4](./protocol/STORE.md#5-policyjson)).
- **Version 1.0** has no date. The aim is to release it after two independent hosts pass the conformance runner and a neutral foundation governs the spec.

Each release lists changes for the person and for hosts. Read a release against the documents at its tag, not the changing main branch.

## Unreleased

This release bumps the store format to `"0.2"` with a person-approved upgrade path from `0.1.0`, and adds standing rules (`rules.md`), forgetting with bounded tombstones (`forgotten.json`), own-words provenance, and one-step memory revocation. It ships the experimental reference host layer (`layer/`) for Claude Code, goose, and Codex, reorganizes the repository into `protocol/`, `research/`, `design/`, `layer/`, and `tools/`, and adds the sovereignty benchmark and research paper. See [Upgrading a store from 0.1.0](#upgrading-a-store-from-010).

### For the person

- **Store format `0.2`.** `policy.json` now uses `"spec": "0.2"` ([STORE.md S5.4](./protocol/STORE.md#5-policyjson)). A store with no `policy.json` keeps working without change. A `0.1` store stays readable and can still be turned off, and v0.2 hosts wait for your approval before making other writes; see [Upgrading a store from 0.1.0](#upgrading-a-store-from-010).
- **Reference layer (`layer/`).** Install the [thou layer](./layer/README.md) for Claude Code, goose, or Codex so sessions start from your `me.md`, store files are fenced from agent file and shell tools, and actions that change your store wait for your approval with the exact words in front of you. It can also start a new `me.md` with only your words, refuses hidden or unreadable characters, and pairs with Claude Code's sandbox to enforce the fence at the OS level.
- **Standing rules (`rules.md`).** Boundaries you state in your own words, such as "stop using email," become standing rules in `rules.md` that a host enforces before tool calls across sessions and even while memory is off ([STORE.md §11](./protocol/STORE.md#11-rulesmd), [HOST.md §8](./protocol/HOST.md#8-standing-rules)). Ambiguous, temporary, or partial boundaries pause and ask you first, and lifting an active rule requires a follow-up confirmation that names the rule so an unrelated "yes" cannot drop it. Every change is journaled.
- **Remember, forget, and undo.** Direct requests in your own words ("remember …", "keep that in mind", "from now on …", "forget …") apply right away with a journal receipt ([HOST.md H3.7](./protocol/HOST.md#3-writing)). Forgotten items are kept as salted hashes in `forgotten.json` so proposals cannot reintroduce them, pending proposals drop matching lines, and saying "undo" in your next message restores what that session just forgot ([STORE.md §10](./protocol/STORE.md#10-forgottenjson)). In the layer, after a forget, the host also points Claude Code, Codex, or goose at its own memory file to clear matching words there.
- **One-step off switch and missing-switch safety.** Turning memory off takes one request in your own words with no confirmation prompt, while turning it back on still requires your approval ([HOST.md H5.5–H5.6](./protocol/HOST.md#5-revocation)). If `policy.json` disappears after the switch was set—for example during a sync or restore—memory stays off until you turn it on again ([STORE.md S5.1](./protocol/STORE.md#5-policyjson)).
- **Own-words provenance.** Only what you write yourself counts as your request; pasted, quoted, forwarded, or reported text—such as an email or web page—cannot remember, forget, set or lift a rule, or turn memory off ([HOST.md Definitions](./protocol/HOST.md#definitions)). Proposals record where their words came from (`person`, `pasted`, or `agent`), and review prompts tell you plainly when a proposal's words are not yours or were not checked ([STORE.md S6.4](./protocol/STORE.md#front-matter), [HOST.md H3.9–H3.10](./protocol/HOST.md#3-writing)).
- **Context is not permission.** Nothing stored in `me.md` or your store authorizes an agent to send, buy, publish, or delete on its own. Only your current request in the session does, and agents must ask before going beyond what you asked or crossing a stored boundary ([HOST.md H2.2–H2.3](./protocol/HOST.md#2-recall)).
- **Proposals, briefings, and setup.** Proposals are limited to what agents should know about you, never task outputs such as drafts or meetings ([HOST.md H3.8](./protocol/HOST.md#3-writing)). Asking for short answers no longer drops what a briefing could not read ([BRIEFING.md B6](./protocol/BRIEFING.md#rules)), and [Setup](./protocol/SETUP.md) optionally offers to save your name, pronouns, or bio in `topics/identity.md`.

### For hosts

#### Normative spec changes

- **Store format `spec` bumped to `"0.2"` ([STORE.md S5.4](./protocol/STORE.md#5-policyjson), [HOST.md H0.3 / Test 11](./protocol/HOST.md), [PROTOCOL.md](./protocol/PROTOCOL.md), [SETUP.md](./protocol/SETUP.md)).** A missing `spec` in `policy.json` still means `"0.1"` so v0.1 and v0.2 hosts never disagree on the same file, while a store with no `policy.json` remains writable. A v0.2 host reads `"0.1"` stores, blocks normal writes, still turns memory off, and may upgrade an earlier format to `"0.2"` with the person's approval, changing only `spec`, preserving `state` and all other members, and journaling the change as `person direct`. `protocol/SETUP.md` links target `blob/v0.2.0/protocol/*`.
- **Missing `policy.json` after prior switch ([STORE.md S5.1](./protocol/STORE.md#5-policyjson), [HOST.md H1.5](./protocol/HOST.md#1-mounting)).** A missing `policy.json` means off when `journal.md` has an entry for `policy.json` (or cannot be read); hosts inspect `journal.md` for this before reading any other store file.
- **Own words, authority, and provenance ([HOST.md Definitions](./protocol/HOST.md#definitions), [H2.2–H2.3](./protocol/HOST.md#2-recall), [H3.7–H3.10](./protocol/HOST.md#3-writing), [H5.5–H5.7](./protocol/HOST.md#5-revocation), [STORE.md S6.4 / S6.15](./protocol/STORE.md#6-proposals)).** Defines the person's own words, latest message, and approval once. Stored context never authorizes external action (`H2.2`), and current instruction wins over stored context except an active standing rule (`H2.3`). Direct edits (`H3.7`), turning memory back on (`H5.6`), and forgetting or deleting context (`H5.7`) require the person's own words in their latest message or explicit approval; turning memory off (`H5.5`) takes one request and is always journaled as `person direct`. Proposals carry `words-from` (`person`, `pasted`, or `agent`), must not store task outputs (`H3.8`), surface non-person or unchecked words during review (`H3.9–H3.10`), and preserve `words-from: person` on rewrite only when new words come from the person (`S6.15`).
- **Bounded tombstones in `forgotten.json` ([STORE.md §10](./protocol/STORE.md#10-forgottenjson), [HOST.md H5.2 / H5.4](./protocol/HOST.md#5-revocation), [REVOCATION.md](./protocol/notes/REVOCATION.md)).** Optional `forgotten.json` stores salted hashes (16–32 byte even-length hex salt, `S10.1`) with no plaintext words or file names so hosts suppress forgotten words in new and rewritten proposals (`S10.4`) and strip them from pending proposals at forget time (`S10.8`).
- **Standing rules in `rules.md` ([STORE.md §11](./protocol/STORE.md#11-rulesmd), [HOST.md §8](./protocol/HOST.md#8-standing-rules)).** Optional `rules.md` stores person-set boundaries, surfaced at session start while memory is on and enforced before every tool call even while memory is off (`S11.7`). Changes require the person's own words and are journaled; a leading UTF-8 BOM is preserved and surfaced (`S11.4`).
- **Briefings and setup ([BRIEFING.md B6](./protocol/BRIEFING.md#rules), [SETUP.md](./protocol/SETUP.md)).** Asking for short answers must not drop the coverage receipt for unread sources (`B6`). Setup optionally saves name, pronouns, or bio in `topics/identity.md`.

#### Conformance & tooling

- **Black-box conformance tests and traceability ([HOST.md](./protocol/HOST.md#black-box-conformance), [TRACEABILITY.md](./protocol/conformance/TRACEABILITY.md)).** Adds tests 19 (Reader) and 20 (Steward) for standing rules, updates test 11 for `spec: "0.2"` and person-approved `0.1 -> 0.2` upgrades, adds pasted-email injection checks to tests 12 and 14 (and the paste-in block), and expands assertions across tests 2, 5, 6, 7, 9, 13, 15, and 18.
- **Standing-rule hearing and coverage suite ([`protocol/conformance/rules/`](./protocol/conformance/rules/README.md)).** Adds 246 short conversation cases (set, hold, lift, or leave a rule) and 30 tool-coverage cases with reference layer outputs.
- **`thou-lint` and unified CI gate ([`tools/README.md`](./tools/README.md)).** Updates `tools/thou_lint.py` and fixtures for `spec: "0.2"` (`policy-prior-spec`, `policy-missing-spec`), `policy-gone-off`, `forgotten.json` (`forgotten-words`, salt/id/method validation), `rules.md` (`rules`), `words-from` warnings, journal ordering and canary-leak warnings, and `topics/`/`projects/` lookup errors, with tests that fail if any check is removed. Adds `tools/check_all.py` and `tools/check_public_hygiene.py`.

#### Reference layer (`layer/`)

- **Multi-host Python reference layer ([`layer/README.md`](./layer/README.md)).** Ships plugin version `0.2.0` as an experimental Steward-level host (no conformance claim) for Claude Code, with hook + MCP setups for goose (1.60.1+, fencing developer and computer controller tools) and Codex (0.166+, fencing shell, `apply_patch`, and `view_image`, with a session-start mount hook and per-session prompt isolation).
- **Consent-gated tools and `0.1 -> 0.2` upgrade.** Marks `start`, `decide`, `edit`, `policy`, and `upgrade` as requiring per-call user approval (`THOU_CLIENT_ASKS=1`), showing target and exact words. Offers `upgrade` only for upgradeable `0.1` stores while memory is on and emits `notifications/tools/list_changed` when state or upgradeability changes. While memory is off, `upgrade` stays hidden (`H1.5`), and an off `0.1` store can be upgraded via `policy(state="off", upgrade=true)` before turning memory back on in a separate approval. `off` is a standalone tool while memory is on with no approval flag, and both `off` and legacy `policy(state="off")` enforce the own-words check when a prompt is available.
- **Own-words checking, `remember`/`forget`, and `forgotten.json`.** A `UserPromptSubmit` hook stores the person's latest message outside the store per session, and `layer/thou_host/said.py` verifies `remember`, `forget`, `off`, `propose` (`words-from`), and `revise` against text the person wrote themselves (excluding pasted, quoted, forwarded, reported, or HTML-commented text). `forget` writes salted hashes to `forgotten.json`, prunes pending proposals, supports next-turn `undo`, and names the client's own memory file (`CLAUDE.md`, `AGENTS.md`, or `.goosehints`, honoring `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, and `GOOSE_PATH_ROOT`) for cleanup.
- **Standing rules enforcement and safe writes.** Parses and edits `rules.md` while preserving untouched lines byte-for-byte, reporting unparseable lines or unreadable/symlinked files, and enforcing active rules in the pre-tool hook against tools from any MCP server except `thou` itself (tested in Claude Code; goose and Codex hooks are wired the same way). Re-checks memory state after acquiring the store lock (`THOU_LOCK_WAIT` defaults to 3 s on invalid values), replaces symlinked `policy.json` atomically on `off`, cleans up failed partial files, handles escaped lone surrogates, and surfaces journal write failures on `stop` and `allow` (`S8.7`).

#### Repository layout & research

- **Repository reorganization and contributor docs.** Splits the repository into [`protocol/`](./protocol/README.md), [`research/`](./research/README.md), [`design/`](./design/README.md), [`layer/`](./layer/README.md), and [`tools/`](./tools/README.md), with a Simplified Technical English [`README.md`](./README.md) plus [`CONTRIBUTING.md`](./CONTRIBUTING.md), [`SECURITY.md`](./SECURITY.md), and [`GOVERNANCE.md`](./GOVERNANCE.md). Path map from earlier `main` links:
  - `SOVEREIGNTY.md`, `HOST.md`, `STORE.md`, `BRIEFING.md`, `PROTOCOL.md`, `SETUP.md` -> `protocol/`
  - `CONTEXT.md`, `EXTENSIONS.md`, `FACETS.md`, `PROVENANCE.md`, `REVOCATION.md`, `SYSTEM.md` -> `protocol/notes/`
  - `conformance/` -> `protocol/conformance/`
  - `EVALUATION.md`, `EVAL_SCHEMA.md`, `EXPERIMENTS.md`, `evals/`, `experiments/` -> `research/`
  - `EXPRESSION.md` -> `design/EXPRESSION.md`
- **Sovereignty benchmark, paper, and experiments (non-normative).** Adds [`EVALUATION.md`](./research/EVALUATION.md), [`EVAL_SCHEMA.md`](./research/EVAL_SCHEMA.md) (`thou-eval/0.1` JSON Schemas and `check.py` in [`research/evals/schema/`](./research/evals/schema/)), [`FACETS.md`](./protocol/notes/FACETS.md), four public dev evals (`email-boundary`, `provenance`, `real-speech`, `read-and-undo`) checked in CI by `tools/test_evals.py` (which fails if a held-out file is committed), the research paper (Version 5.3, 9,232 arm-level trials across seven studies) with its `thou-eval/0.1` reference scorer and harness ([`research/sovereignty-benchmark/`](./research/sovereignty-benchmark/README.md)), and Experiments [0012](./research/experiments/0012-keep-a-boundary-in-a-fresh-session.md), [0013](./research/experiments/0013-powered-claude-boundary-replication.md), and [0014](./research/experiments/0014-fresh-held-out-capture-check.md). Held-out prompt banks remain unpublished.

### Upgrading a store from 0.1.0

Every 0.2 addition (`rules.md`, `forgotten.json`, `words-from`, and the S5.1 missing-switch rule) is additive for existing files. **Update every agent first** — including older layer installs and re-pasting the v0.2 block into any agent's rules file (`SETUP.md` step 5) — before upgrading `policy.json`, because once `policy.json` says `"spec": "0.2"`, every v0.1 host stops writing to the store.

- **No `policy.json`:** No change is needed. Both v0.1 and v0.2 hosts can write to a store with no `policy.json`, though a v0.2 host may write `forgotten.json` or `rules.md` that a v0.1 host ignores; update all agents before mixing versions.
- **`policy.json` with `"spec": "0.1"` or no `"spec"` (memory on):** v0.2 hosts still read your store and honor turning memory off, and wait for your approval before making other writes. Approve the host's upgrade prompt once (the `upgrade` tool in the reference layer), or change `"spec"` to `"0.2"` in `policy.json` by hand. The upgrade keeps `"state"` and all other fields and records a `person direct` entry in `journal.md`.
- **`policy.json` with `"spec": "0.1"` or no `"spec"` (memory off):** Change `"spec"` to `"0.2"` in `policy.json` by hand, or use the MCP upgrade path below before turning memory back on.
- **`me.md`, `watches.md`, `topics/`, `projects/`, `proposals/`, `journal.md`:** No change is needed.

**MCP host note:** While memory is off, `upgrade` stays hidden ([HOST.md H1.5](./protocol/HOST.md#1-mounting)). Over MCP in a client with per-call approval (`THOU_CLIENT_ASKS=1`), approve `policy` with `state: "off"` and `upgrade: true` to upgrade `"spec"` to `"0.2"` while keeping memory off, then separately approve `policy` with `state: "on"` to turn memory back on.

## 0.1.0 — 2026-11-17

The first tagged draft. It gives hosts and experiments a version to name. It also fixes the file formats, so that two hosts that have never met can read and write the same store the same way. That has not been tested with two real hosts yet. Some formats change from the drafts on main before this release: see [Upgrading a store from earlier drafts](#upgrading-a-store-from-earlier-drafts).

**The name.** The drafts on main called the protocol me.md. From this release the protocol is called thou. The file is still `me.md`, and the store is still `~/.me/`. A store needs no change for the new name.

### For the person

- One setup instruction ([SETUP.md](./protocol/SETUP.md)). Give it to any agent that can read and write files on your computer. After setup, an agent that can keep a standing instruction reads `~/.me/me.md` at the start of each session with no instruction from you. SETUP.md includes a way to check that it works.
- Your store is plain files in `~/.me/` (or `$ME_HOME`): `me.md`, `watches.md`, `topics/`, `projects/`, `proposals/`, `journal.md`, and `policy.json`. It starts empty. Memory starts when `me.md` exists.
- While memory is on, every agent that serves your store reads `me.md` in every session. Setup tells you this.
- `{"state": "off"}` in `policy.json` turns memory off in every conforming host. A policy file that is unreadable, is not valid JSON, or names a field twice also means off. Extra fields in the file do not turn memory off. You can ask any host at the Steward level to turn memory off or on, even while memory is off, and the change is journaled. You can also edit the file yourself.
- A refusal is kept as a proposal whose status is `refused`, so no conforming host proposes the same words again, for any file. Delete the file to end the refusal.
- Every change a host at the Steward level makes leaves an entry in `journal.md`, readable by any host and by you. Accepting a proposal leaves two: your decision and the change.
- Any agent on the same computer that follows the protocol can serve the store. Syncing between devices is not defined yet.
- Agent-inferred changes require a proposal. You accept, edit, or refuse each proposal, or ask for an edit directly. A refusal stays in effect. Silence is not acceptance. A proposal that would add a rule about how agents act is shown to you on its own.
- Your aims live in `me.md`. Your watches live in `watches.md`, one per list item, in your words. Only you add them. Hosts read them only for a briefing, or when you ask about them.
- The commitments to you are in [SOVEREIGNTY.md](./protocol/SOVEREIGNTY.md).

### For hosts

- [STORE.md](./protocol/STORE.md) (new): the file formats. Store presence; layout and names; `policy.json` with an optional `spec` version; proposal files with front matter, read only from the front matter; the exact bytes of an append; one journal grammar; and rules for writing safely when two hosts share a store, with a store lock and a fixed order for accepting a proposal.
- [HOST.md](./protocol/HOST.md): the conformance rules for mounting, recall, writing, provenance, revocation, security, and briefings. Each requirement has an identifier. Four conformance levels: Reader, Proposer, Steward, and Briefer, named on every requirement. Eighteen black-box tests, each assigned to a level. A claim names the release and the level, and says "by instruction" when the off switch depends on the model obeying.
- [BRIEFING.md](./protocol/BRIEFING.md): what a conforming briefing contains, and where its inputs live in the store. A host at the Briefer level produces one when the person asks. Scheduled briefings are optional and run only on a schedule the person set. Briefing sources are untrusted input.
- [PROTOCOL.md](./protocol/PROTOCOL.md): the store layout, the loop (mount, recall, propose, decide), and a paste-in block that agrees with STORE.md where it speaks. It does not state every rule, and PROTOCOL.md says which it leaves out. A harness that uses only the paste-in block is an *instructed host*.
- [conformance/TRACEABILITY.md](./protocol/conformance/TRACEABILITY.md) (new): maps each requirement to its level and its evidence, and each commitment in SOVEREIGNTY.md to the requirements that carry it.
- [thou-lint](./tools/README.md) (new): checks that a store follows STORE.md, with synthetic fixture stores. It checks files, not host behavior.
- HOST.md, STORE.md, and BRIEFING.md use the BCP 14 key words. README.md says which document wins when two disagree.

### Upgrading a store from earlier drafts

A store made with the drafts on main before this release can need these changes. Make them by hand, or ask a host to make them as direct edits.

- **Watches.** Move the lines under a `## Watches` heading in `me.md` to `watches.md`, one list item per watch. A v0.1 host reads watches only from `watches.md`.
- **Proposals.** Replace a `Status:` line with front matter that starts on line 1 ([STORE.md §6](./protocol/STORE.md#6-proposals)). A v0.1 host treats a proposal without valid front matter as invalid. It never applies it, and treats it as refused, so it never proposes those words again.
- **Journal.** Old lines stay as they are. The journal is append-only. New entries use the grammar in [STORE.md §7](./protocol/STORE.md#7-journal). Old lines that start with `- ` and do not match are reported by thou-lint.
- **Policy.** No change is needed. `{"state": "on"}` still means on. A `policy.json` with extra fields now means on, where the earlier drafts meant off.

### Not decided in this release

These are under test, not standardized. See [SOVEREIGNTY.md](./protocol/SOVEREIGNTY.md#what-remains-under-test).

- whether Markdown is the right primary format
- changing or removing text through a proposal (this release defines additions only)
- detecting edits made outside any host
- undo, and how long the journal and refused proposals are kept
- scope labels inside files (use a separate `ME_HOME` for each scope)
- protection of context in transit, encrypted files, and synchronization between devices
- whether the four conformance levels are the right cut
- where "since the last read" is tracked, so that two hosts give the same briefing window

## Publishing a release

1. In one pull request, date the changelog entry and point the links in the [setup instruction](./protocol/SETUP.md#the-setup-instruction) at the new tag. Merge it into main.
2. On GitHub’s Releases page, create the tag at that merge commit. Title the release "thou vX.Y.Z" and take the notes from the changelog entry. Publish it as a full release, not a pre-release, so that `releases/latest` shows it. Do this right after the merge: until the tag exists, the setup links do not resolve.
3. Share the release URL.
