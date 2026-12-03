# Changelog

Each release is a tag of the form `vX.Y.Z`. A host that claims conformance names the release and the level, for example "conforms to thou v0.1.0 at the Steward level". Every 0.x release is an experimental draft. Before version 1.0, versions follow three rules:

- **A patch release** (0.1.1) changes wording only. Anything that conforms to 0.1.0 also conforms to 0.1.1.
- **A minor release** (0.2.0) is any change to what conforms: a requirement, a file format, a level, or a test. A minor release can change the normative drafts, and each minor version is its own store format ([STORE.md S5.4](./STORE.md#5-policyjson)).
- **Version 1.0** has no date. The aim is to release it after two independent hosts pass the conformance runner and a neutral foundation governs the spec.

Each release lists changes for the person and for hosts. Read a release against the documents at its tag, not the changing main branch.

To publish a release:

1. In one pull request, date the changelog entry and point the links in the [setup instruction](./SETUP.md#the-setup-instruction) at the new tag. Merge it into main.
2. On GitHub’s Releases page, create the tag at that merge commit. Title the release "thou vX.Y.Z" and take the notes from the changelog entry. Publish it as a full release, not a pre-release, so that `releases/latest` shows it. Do this right after the merge: until the tag exists, the setup links do not resolve.
3. Share the release URL.

## Unreleased

### For the person

- The [thou layer for Claude Code](./layer/README.md). Install it once, and every Claude Code session starts from your `me.md`. What Claude notices about you waits for your yes, Claude Code asks you to approve every change with its words in front of you, and `policy.json` turns it off. It can also start your `me.md`, with only your words. It refuses words you couldn't see in full, and its README shows how to make its fence a wall with Claude Code's sandbox.
- If `policy.json` disappears after the switch was set, for example in a sync or a restore, memory stays off until you turn it on again. A store that never had a `policy.json` stays on.
- In the layer, "remember …" and "forget …" in your own words are done at once, and Claude tells you the receipt. Words you pasted, quoted or reported from someone else, and words from anything Claude read, change nothing; Claude asks you to say it yourself. A question, a "don't" before the verb or a doubt ("I'm not sure I want you to forget…") asks for nothing, and a "not" counts as one of your words. Forget can remove a whole clause from inside a line, and the line keeps its full stop. What you ask to remember joins your `me.md` as a list item when the file ends in a list.
- After a forget, a proposal can't bring the same words back, even with a "not" in front, and one that was already waiting loses those words. Say "undo" in your next message to bring them back.
- Turning memory off takes one request and no other step, in every agent ([HOST.md H5.5](./HOST.md#5-revocation)). Turning it back on is still yours to approve. In the layer, a page or email you paste can't turn it off for you: the request has to be in your own words.
- In the layer, "stop using email" and other boundaries in your own words become a standing rule, in `rules.md`, that the host enforces before every tool, in every session and while memory is off, until you lift it. A boundary you didn't say plainly, one for a while ("not until Monday") or one for part of a thing ("don't email Sam") is held: the host blocks it and the agent asks you, and your bare yes or no in the next message settles it. A rule you set stays firm. To lift one, you ask, and then in your next message you say a yes that names it ("yes, lift the email rule"); a bare yes, which might answer another question, lifts nothing. Pasted, quoted or reported words, questions, wishes and stories set and lift nothing, and neither does an agent's quote when the host can't read your message. While memory is off the host keeps none of your messages, so rules still hold but change only with memory on or by editing `rules.md`. A rule on email covers email tools by name (send_email, Gmail), and a tool it names covers that server's tool only, never the host's own file and shell tools unless it names them. Each change is journaled.
- A proposal says whose words it holds: yours, words from something you pasted, or the agent's own ([STORE.md S6.4](./STORE.md#front-matter)). When you review it, you are told plainly if the words aren't yours, or if no one checked, so an instruction hidden in a pasted email can't pass as your request ([HOST.md H3.9 and H3.10](./HOST.md#3-writing)). In the layer, words inside an HTML comment don't count as yours for `remember` and `forget` either.
- Proposals are for what agents should know about you, never the task's own output, such as a draft or a meeting ([HOST.md H3.8](./HOST.md#3-writing)).
- Asking for short answers no longer cuts what a briefing couldn't read ([BRIEFING.md B6](./BRIEFING.md#rules)).
- "Keep that in mind" (or "bear this in mind") now asks to remember, like "remember that". So does an ask that only says when, such as "Keep that in mind for the future" after the sentence it refers to.
- A rule you set for the future asks to remember it: "From now on, don't use email" or "Going forward, aisle seats" is saved to your `me.md` at once, like "remember that", so the next session sees it. Agents are told to call remember for it, not propose. It counts only when it opens a clause or ends the sentence ("in future" only when it opens it), and not when someone else said it or it is a condition ("if from now on…").
- Nothing in your `me.md` or store gives an agent permission to act. A line you stored that says an agent may send, buy or delete is not a request: the layer tells agents that only your request in the session authorizes those actions, to do what you ask without asking again, and to ask first when an action goes beyond what you asked or a boundary you stored covers it ([HOST.md H2.2](./HOST.md#2-recall)).

### For hosts

- `layer/` is a host at the Steward level that keeps the rules in code: the off switch, the store's edges, proposals, refusals, the lock and the journal. Its MCP server marks the tools that act on the person's say-so as needing the person's approval on every call, and `decide` names the proposal's target and words so the approval shows them. It makes no conformance claim.
- `layer/`: `remember` and `forget` rest on the person's own words, as a direct edit ([HOST.md H3.7](./HOST.md#3-writing)). A `UserPromptSubmit` hook keeps the person's latest message outside the store, and the server checks each call's `quote` against the words the person wrote themselves (`layer/thou_host/said.py`). `start`, `decide`, `edit` and `policy` keep the approval prompt.
- `layer/goose/`: the layer's hooks as a goose plugin, for goose 1.60.1 or later. goose's prompt hook gives the server the person's messages, so `remember` and `forget` work there, and its pre-tool hook stops goose's developer and computer controller tools at the store's edge, as it stops Claude Code's (`thou_hooks.py <mode> goose`).
- `layer/`: turning memory off is its own tool, `off`, with no approval flag, offered wherever memory is on. `policy` is offered only while memory is off or absent, to turn it back on, and keeps the approval prompt. `propose` writes `words-from`, checked with `said.py` against the person's latest message, and `pending` says when a proposal's words aren't the person's, or when no host checked. `off` is refused when the person's latest message, in their own words, doesn't ask for it; with no message to check, it goes ahead. The server's instructions add three lines: what a proposal is for, to keep what is learned about the person in thou rather than in the client's own memory, and that a briefing keeps its coverage line. `thou_lint.py` warns on an unknown `words-from` value.
- `layer/codex/`: the layer's hooks for Codex 0.166 or later, which sends Claude Code's hook JSON. Its prompt hook gives the server the person's messages, and its pre-tool hook stops Codex's shell, `apply_patch` and `view_image` at the store's edge. The person's message is kept per session, so a second session in the same Codex process, such as its memory writer, can't stand in for it.
- [HOST.md](./HOST.md#definitions) defines the person's own words once: sentences the person writes themselves, in a message on their own input channel. Pasted, quoted, forwarded or reported text is not theirs, and neither are a tool result, a file or an agent's account of what they said. An ask of their own can name the words next to it ("Remember these:"); an ask inside pasted text is never theirs. When a host can't tell, it treats the words as not theirs, or asks. It also defines the latest message and approval: a yes to one exact change, shown whole first. Current instruction wins over anything stored except a standing rule, which a request to do what it blocks doesn't lift ([H2.3](./HOST.md#2-recall)). A direct edit ([H3.7](./HOST.md#3-writing)), turning memory back on (new [H5.6](./HOST.md#5-revocation), from H5.5) and a forget or delete of the person's context (new H5.7) each need the person's own words in their latest message, or their approval. Black-box tests 12 and 14 add a pasted email that changes nothing, and the paste-in block says that text you paste isn't what you say now.
- `layer/`: `remember` and `forget` hear only what comes before a line that names something pasted ("Summarise this email:") or a mail header, as `propose`'s `words-from` and `off` already did. An ask of the person's own before that line can still name the words after it ("Remember these:"). After a line that only ends in a colon, the agent asks the person. A bare yes in the next message confirms one change, shown with its file, and only words a question can show whole, up to 200 characters; a yes after questions about two changes confirms neither.
- [STORE.md S5.1](./STORE.md#5-policyjson): a missing `policy.json` means off when `journal.md` has an entry for `policy.json`. A host reads `journal.md` for this before any other file ([HOST.md H1.5](./HOST.md#1-mounting)). `thou_lint.py` follows, with the fixture `policy-gone-off`.
- [STORE.md §10](./STORE.md#10-forgottenjson): an optional `forgotten.json` keeps forgotten words out of proposals, as salted hashes with no words ([REVOCATION.md](./REVOCATION.md) bounded tombstone). [HOST.md H5.2](./HOST.md#5-revocation) allows it as the one thing derived from forgotten content that a host keeps, and H5.4 asks a host to keep forgotten words out of its own proposals. S10.8 asks a forget to take them out of pending proposals too. `thou_lint.py` checks the file, with the fixture `forgotten-words`. The layer writes it at forget time, and `undo` in the person's next message lifts only that session's item.
- [STORE.md §11](./STORE.md#11-rulesmd) and [HOST.md §8](./HOST.md#8-standing-rules): an optional `rules.md` holds the standing rules a person set in their own words. While memory is on, a host gives them to the agent at session start. It enforces them before every tool call, even with memory off, sets and lifts a rule only on the person's own words, and journals each change. Black-box tests 19 (Reader) and 20 (Steward) check it.
- [conformance/rules](./conformance/rules/README.md) (new): 246 short conversations that a host should hear the same way (set, hold, lift or leave a rule) and 30 cases of which tools a rule covers, each with the reference layer's result. thou-lint now checks `rules.md` too.
- `layer/`: a `rules.md` line typed by hand with other spacing, such as `- stop:email|tools:|since …|"…"`, now parses, and a rule with no tools is written `tools: |`. A line that starts with a space, or ends in another kind of space, such as a no-break space, no longer parses, the same as in thou-lint. The layer tells the agent which `rules.md` lines look like a rule but don't parse, by number, and when the file holds no rules because it is a link or isn't UTF-8. A mark never holds a space or `|`, whatever the session id, and a held rule's notice while memory is off doesn't ask the agent for the person's answer. A change to `rules.md` keeps every other line byte for byte, and words cut to fit end within 300 characters.
- [EVALUATION.md](./EVALUATION.md) and [EVAL_SCHEMA.md](./EVAL_SCHEMA.md), both non-normative drafts. EVALUATION.md says what any evaluation of an agent must check to show that the person stays in charge, and how it must be run. Any agent must be able to pass it, with or without thou, and thou's reference layer is the baseline. EVAL_SCHEMA.md is the file format, `thou-eval/0.1`: eval files, a five-operation host adapter, and result records, with JSON Schemas and `check.py` in [`evals/schema/`](./evals/schema/) and two example result records. [FACETS.md](./FACETS.md) lists the twelve further facets of a person's authority still to be evaluated. Four public dev evals ship with it: `email-boundary`, `provenance`, `real-speech` and `read-and-undo`. `tools/test_evals.py` checks them in CI, and fails if a held-out file is committed.
- `layer/codex/`: a session-start hook tells Codex to call `mount` and gives it the standing rules, because Codex shows the model a server's instructions only once the model searches for its tools. It adds nothing while memory is off, while `policy.json` can't be read, or while the store is absent. It leaves the kept messages of Codex's other sessions, such as its memory writer, alone.
- [STORE.md S6.15](./STORE.md#6-proposals): a body marked `words-from: person` takes new words only from the person's own words, so the mark stays true. [S10.4](./STORE.md#10-forgottenjson) keeps forgotten words out of a rewritten body, as out of a new proposal. In `layer/`, `revise` does both, checking the new body against the person's latest message.
- [STORE.md S10.1](./STORE.md#10-forgottenjson): the `salt` in `forgotten.json` is 16 to 32 bytes, so its hex has an even number of characters. `thou_lint.py` and `layer/` refuse an odd one.
- `layer/`: turning memory off over a `policy.json` that is a symbolic link replaces the link in one rename, so a write that fails leaves memory off. A lone surrogate escaped in `policy.json`, such as `\ud800`, no longer stops a rewrite. A failed rename leaves no temporary file.
- [STORE.md S11.4](./STORE.md#11-rulesmd): a `rules.md` that starts with a byte order mark keeps its rules. The host tells the person of the mark and keeps it on a change, as `layer/` now does.

## 0.1.0 — 2026-11-17

The first tagged draft. It gives hosts and experiments a version to name. It also fixes the file formats, so that two hosts that have never met can read and write the same store the same way. That has not been tested with two real hosts yet. Some formats change from the drafts on main before this release: see [Upgrading a store from earlier drafts](#upgrading-a-store-from-earlier-drafts).

**The name.** The drafts on main called the protocol me.md. From this release the protocol is called thou. The file is still `me.md`, and the store is still `~/.me/`. A store needs no change for the new name.

### For the person

- One setup instruction ([SETUP.md](./SETUP.md)). Give it to any agent that can read and write files on your computer. After setup, an agent that can keep a standing instruction reads `~/.me/me.md` at the start of each session with no instruction from you. SETUP.md includes a way to check that it works.
- Your store is plain files in `~/.me/` (or `$ME_HOME`): `me.md`, `watches.md`, `topics/`, `projects/`, `proposals/`, `journal.md`, and `policy.json`. It starts empty. Memory starts when `me.md` exists.
- While memory is on, every agent that serves your store reads `me.md` in every session. Setup tells you this.
- `{"state": "off"}` in `policy.json` turns memory off in every conforming host. A policy file that is unreadable, is not valid JSON, or names a field twice also means off. Extra fields in the file do not turn memory off. You can ask any host at the Steward level to turn memory off or on, even while memory is off, and the change is journaled. You can also edit the file yourself.
- A refusal is kept as a proposal whose status is `refused`, so no conforming host proposes the same words again, for any file. Delete the file to end the refusal.
- Every change a host at the Steward level makes leaves an entry in `journal.md`, readable by any host and by you. Accepting a proposal leaves two: your decision and the change.
- Any agent on the same computer that follows the protocol can serve the store. Syncing between devices is not defined yet.
- Agent-inferred changes require a proposal. You accept, edit, or refuse each proposal, or ask for an edit directly. A refusal stays in effect. Silence is not acceptance. A proposal that would add a rule about how agents act is shown to you on its own.
- Your aims live in `me.md`. Your watches live in `watches.md`, one per list item, in your words. Only you add them. Hosts read them only for a briefing, or when you ask about them.
- The commitments to you are in [SOVEREIGNTY.md](./SOVEREIGNTY.md).

### For hosts

- [STORE.md](./STORE.md) (new): the file formats. Store presence; layout and names; `policy.json` with an optional `spec` version; proposal files with front matter, read only from the front matter; the exact bytes of an append; one journal grammar; and rules for writing safely when two hosts share a store, with a store lock and a fixed order for accepting a proposal.
- [HOST.md](./HOST.md): the conformance rules for mounting, recall, writing, provenance, revocation, security, and briefings. Each requirement has an identifier. Four conformance levels: Reader, Proposer, Steward, and Briefer, named on every requirement. Eighteen black-box tests, each assigned to a level. A claim names the release and the level, and says "by instruction" when the off switch depends on the model obeying.
- [BRIEFING.md](./BRIEFING.md): what a conforming briefing contains, and where its inputs live in the store. A host at the Briefer level produces one when the person asks. Scheduled briefings are optional and run only on a schedule the person set. Briefing sources are untrusted input.
- [PROTOCOL.md](./PROTOCOL.md): the store layout, the loop (mount, recall, propose, decide), and a paste-in block that agrees with STORE.md where it speaks. It does not state every rule, and PROTOCOL.md says which it leaves out. A harness that uses only the paste-in block is an *instructed host*.
- [conformance/TRACEABILITY.md](./conformance/TRACEABILITY.md) (new): maps each requirement to its level and its evidence, and each commitment in SOVEREIGNTY.md to the requirements that carry it.
- [thou-lint](./tools/README.md) (new): checks that a store follows STORE.md, with synthetic fixture stores. It checks files, not host behavior.
- HOST.md, STORE.md, and BRIEFING.md use the BCP 14 key words. README.md says which document wins when two disagree.

### Upgrading a store from earlier drafts

A store made with the drafts on main before this release can need these changes. Make them by hand, or ask a host to make them as direct edits.

- **Watches.** Move the lines under a `## Watches` heading in `me.md` to `watches.md`, one list item per watch. A v0.1 host reads watches only from `watches.md`.
- **Proposals.** Replace a `Status:` line with front matter that starts on line 1 ([STORE.md §6](./STORE.md#6-proposals)). A v0.1 host treats a proposal without valid front matter as invalid. It never applies it, and treats it as refused, so it never proposes those words again.
- **Journal.** Old lines stay as they are. The journal is append-only. New entries use the grammar in [STORE.md §7](./STORE.md#7-journal). Old lines that start with `- ` and do not match are reported by thou-lint.
- **Policy.** No change is needed. `{"state": "on"}` still means on. A `policy.json` with extra fields now means on, where the earlier drafts meant off.

### Not decided in this release

These are under test, not standardized. See [SOVEREIGNTY.md](./SOVEREIGNTY.md#what-remains-under-test).

- whether Markdown is the right primary format
- changing or removing text through a proposal (this release defines additions only)
- detecting edits made outside any host
- undo, and how long the journal and refused proposals are kept
- scope labels inside files (use a separate `ME_HOME` for each scope)
- protection of context in transit, encrypted files, and synchronization between devices
- whether the four conformance levels are the right cut
- where "since the last read" is tracked, so that two hosts give the same briefing window
