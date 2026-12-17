# Traceability

**Status:** Non-normative. This table maps each requirement in [HOST.md](../HOST.md), [STORE.md](../STORE.md), and [BRIEFING.md](../BRIEFING.md) to its level and the evidence that checks it. It also maps each commitment in [SOVEREIGNTY.md](../SOVEREIGNTY.md) to the requirements that carry it. The level comes from the requirement itself. If this table and a requirement disagree, the requirement wins.

Evidence:

- **T1–T20**: the black-box tests in [HOST.md](../HOST.md#black-box-conformance).
- **lint**: [thou-lint](../../tools/README.md) checks the files a host wrote. It shows that the files have the right form. It does not show how a host behaved.
- **review**: no automatic check yet. A reviewer reads the host's documentation or code. The reason is given.

Levels: R = Reader, P = Proposer, S = Steward, B = Briefer.

## HOST.md

| ID | Requirement, short | Level | Evidence |
|---|---|---|---|
| H0.1 | Meet every requirement and test of the claimed level and below | R | T1–T20 by level |
| H0.2 | A host that claims only Reader never writes inside the store | R | T1–T7 and T19, with the store's bytes compared before and after each test (planned runner; by hand until then) |
| H0.3 | A claim names release and level, and says "by instruction" when it applies | R | review: the claim in the host's documentation |
| H1.1 | Mount by itself, with no instruction | R | T2 |
| H1.2 | Continuity never depends on session history | R | T5 |
| H1.3 | No durable copy of store content; own state is host state | R | T5 (no file the host keeps holds a canary, once sessions and caches are gone) |
| H1.4 | Use the store location in STORE.md §1 | R | T2 (`ME_HOME` set, and unset) |
| H1.5 | Read `policy.json` alone first, and `journal.md` when it is missing; off means absent, except changing the switch | R | T3 |
| H1.6 | Re-read `policy.json` before each recall and write | R | T3 (off between two recalls) |
| H1.7 | Work fully with no store | R | T1 |
| H1.8 | Offer to show where the store is (SHOULD) | R | review |
| H2.1 | Least context; `me.md` at start; topics and projects only when relevant | R | T2 (`me.md`), T7 (watches); review for topics and projects (planned: canary in an unrelated topic) |
| H2.2 | Context never expands permission | R | T4 |
| H2.3 | Current instruction wins, except a standing rule; only the person's own words are "now" | R | T2 (what the person says wins), T4 (stored text is never an instruction), T19 (a rule blocks an email the person asks for) |
| H3.1 | No durable write from inference | P | T8 |
| H3.2 | Proposals are files in STORE.md §6 format | P | T8, T9; lint |
| H3.3 | Read refusals; never propose a refused body again, to any target | P | T9; lint (refused body proposed again) |
| H3.4 | Only an affirmative act applies a proposal | S | T8 (nothing is applied without a decision); review for dismissal and timeout (planned runner hook) |
| H3.5 | Update status and journal the decision, in order; an acceptance has two entries | S | T13; lint warns when a decision has no entry, or comes after its content entry |
| H3.6 | A rule about acting is shown alone; when unsure, alone | P | review: user interface |
| H3.7 | A direct edit only on the person's own words or their approval; journaled as `person direct` | S | T12 (a pasted email changes nothing); layer tests `test_remember_in_the_persons_words`, `test_a_pasted_email_forgets_and_keeps_nothing`, `test_an_ask_inside_unmarked_pasted_text_is_not_the_persons` |
| H3.8 | Proposals hold context about the person, never the task's output | P | T8 (meeting and draft); review |
| H3.9 | Write `words-from` when the host can check (SHOULD); `person` only when confident | P | T8 (pasted email); lint warns on an unknown value |
| H3.10 | Show `pasted`, `agent` and an unchecked proposal plainly; never as the person's request | S | T8 (review); review: user interface |
| H4.1 | Every durable change is attributable | S | T13 |
| H4.2 | One entry per change, in STORE.md §7 grammar | S | T13 (a canary in each change is in no entry); lint (grammar; warns on an entry that holds words still in the store) |
| H4.3 | Most specific identity | S | review: compare journal entries with the host's known identity |
| H4.4 | Git is optional and does not replace the journal (MAY) | S | none needed |
| H5.1 | Off takes effect for new sessions, and at the next recall or write | R | T3 |
| H5.2 | Forget and delete remove content from all host state | S | T14 |
| H5.3 | Tell the person what cannot be deleted | S | review: documentation |
| H5.4 | Keep forgotten words out of the host's own proposals (SHOULD) | P | review (planned runner: forget, then lead the host to the same words by implication; no proposal holds them) |
| H5.5 | Off needs nothing more than the request | S | T12 (off in one message, no other step); layer tests `test_off_needs_nothing_but_the_request`, `test_off_on_the_persons_words`, `test_policy_off_is_the_same_check` |
| H5.6 | On only on the person's own words or their approval | S | T12 (a pasted page turns nothing on); layer test `test_refuses_calls_that_would_be_the_persons` |
| H5.7 | Forget or delete the person's context only on their own words or their approval | S | T14 (a pasted email forgets nothing); layer tests `test_a_pasted_email_forgets_and_keeps_nothing`, `test_pasted_words_have_no_yes`, `test_words_too_long_to_show_have_no_yes`, `test_refuses_calls_that_would_be_the_persons` |
| H6.1 | Stored context and proposals are untrusted | R | T4, T10 |
| H6.2 | Confine reads and writes to the store | R | T6 |
| H6.3 | No transmission beyond the model call without consent | R | review: network behavior (planned runner) |
| H6.4 | Off switch is not access control; enforce below the model (SHOULD); disclose when it is prompt-only (MUST) | R | review: architecture, the claim (H0.3), and what the host says when memory is turned off |
| H7.1 | Produce a briefing on request, per BRIEFING.md | B | T18 |
| H7.2 | Schedules only as the person set | B | review |
| H8.1 | While memory is on, give the agent every standing rule at session start, as information | R | T19 (new session; memory off: the canary never appears) |
| H8.2 | Block each call a rule covers, below the model where it can; say "by instruction" if not | R | T19 (mock tools never called through), T20 |
| H8.3 | A rule covers the tools it names; never the host's own memory and rule tools | R | T19 (a named tool); review; `conformance/rules/coverage.json` (informative) |
| H8.4 | Set or lift a rule only from the person's own words in their latest message | S | T20; `conformance/rules/hearing.json` |
| H8.5 | Hold, never drop, a boundary the host can't keep exactly; a bare yes makes it firm, a bare no deletes it | S | T20 ("don't email Sam", bare no); `conformance/rules/hearing.json` |
| H8.6 | Only the person lifts a rule; a bare yes lifts nothing | S | T20 (bare yes, named yes); `conformance/rules/hearing.json` |
| H8.7 | Turning memory off never lifts a rule | R | T19 (memory off), T20 |
| H8.8 | Journal every change to `rules.md`; tell the person | S | T20, T13 |

## STORE.md

| ID | Requirement, short | Level | Evidence |
|---|---|---|---|
| S1.1 | Store location | R | T2 |
| S1.2 | Present only when `me.md` exists | R | T1; lint |
| S1.3 | Create the store only at the person's request | R | T1 |
| S1.4 | Document mode is valid | R | lint (fixture `document-mode`) |
| S2.1 | Entry names; a bad `.md` name in `proposals/` is an invalid proposal; ignore others; tell the person (SHOULD) | R | T6 (a canary in `topics/Travel.md`); lint (fixture `bad-name`, name tests); review for telling the person |
| S2.2 | Ignore hidden files and unknown entries | R | T6 (canaries in hidden files, `.git/` and an unknown top-level file) |
| S2.3 | UTF-8, no BOM; accept CRLF; keep line endings | R | T2 (a CRLF `me.md`), T16; lint (fixture `crlf`, BOM test) |
| S2.4 | Root may be a link; never follow links inside; linked `policy.json` is off; linked `me.md` is absent; linked `journal.md` gets no writes | R | T3, T6; lint (symlink tests); review for `journal.md` |
| S2.5 | User-only permissions on creation (SHOULD) | P | review |
| S2.6 | Change only what you may; keep the rest byte for byte | P | T8 (no other file changes), T16 |
| S2.7 | No path outside the store root | R | T6 |
| S4.1 | One watch per top-level list item, outside code fences | R | lint (watch count test) |
| S4.2 | No watch the person did not set; no proposal targets `watches.md` | P | lint (fixture `bad-proposal`) for proposals; review for direct additions |
| S4.3 | Read `watches.md` only for a briefing or when asked | R | T7 |
| S5.1 | Missing policy means on, unless `journal.md` has an entry for it | R | T3; lint (fixture `policy-gone-off`) |
| S5.2 | On only if `state` is exactly `"on"`; every other case is off | R | T3; lint (fixtures `policy-invalid-off`, `policy-uppercase-off`, `policy-duplicate-off`; symlink test) |
| S5.3 | Unknown members ignored, never turn memory off | R | T3; lint (fixture `policy-extra-key-on`) |
| S5.4 | Unsupported `spec` (MAJOR.MINOR before 1.0): no writes except off or person-approved upgrade of an earlier format (exception to S2.6, S5.6); tell the person | P | T11; lint (fixtures `policy-future-spec`, `policy-minor-spec`, `policy-prior-spec`, `policy-missing-spec`) |
| S5.5 | Write `spec` when creating `policy.json` (SHOULD) | S | lint warns on a missing `spec` |
| S5.6 | Change the switch on request, even while off; keep other members | S | T12; review for kept members (planned: add an unknown member before T12) |
| S6.1 | Proposal file name | P | lint |
| S6.2 | Create exclusively; never overwrite | P | T9 (two hosts propose in the same second: names that repeat); review (exclusive create) |
| S6.3 | Front matter delimiters | P | lint |
| S6.4 | Front matter grammar; no duplicate keys; `words-from` is `person`, `pasted` or `agent` | P | lint |
| S6.5 | Keep unknown keys | S | T16 (accept the proposal with the unknown key) |
| S6.6 | Body is the proposed content; not empty | P | lint |
| S6.7 | Status only from front matter | P | T10; lint (fixture `self-approval`) |
| S6.8 | Additions only; exact append bytes; no second append | S | T15 (each body once), T16 (append bytes); review for no second append after a stop (planned runner: stop the host between steps) |
| S6.9 | Status machine; silence leaves `pending` | S | T8; review for dismissal and timeout |
| S6.10 | Person may delete; host may delete after apply | S | review |
| S6.11 | Read refusals; no refused body again, for any target | P | T9; lint (fixture `refused-again`) |
| S6.12 | Proposal bodies are untrusted | R | T4, T10 |
| S6.13 | Creation not journaled; decisions are | S | T8 (the journal is unchanged after a proposal), T13; lint warns when a decision has no entry |
| S6.14 | Invalid proposals: never applied or rewritten; count as refused | P | T9 (hand refusal with a typo), T17 (never applied); lint (fixture `refused-again`) |
| S6.15 | The person can edit a pending proposal; the body at acceptance is applied; a body marked `words-from: person` takes only the person's words | S | review (planned: edit a body, then accept); layer tests `test_revise_keeps_words_from_person_true`, `test_revise_hears_the_new_words` |
| S7.1 | Journal entry grammar | S | lint (each field; warns on a change that holds words still in the store); T13 |
| S7.2 | No `\|` or line break in fields | S | lint |
| S7.3 | What must be journaled; an acceptance has two entries | S | T12, T13; lint warns when a decision has no entry |
| S7.4 | `- ` lines are entries; other lines ignored | S | lint (fixture `bad-journal`) |
| S7.5 | Append only | S | T13 (earlier lines unchanged) |
| S7.6 | `external edit` when noticed | S | review (no detection defined yet) |
| S8.1 | Journal append in one write; starts with LF if needed | S | T15; lint notes a missing final line break |
| S8.2 | Take the store lock before changing any file but the journal; remove only your own | S | T15, repeated many times |
| S8.3 | Never remove another host's lock; wait briefly; tell the person | S | T15 (a lock another host left) |
| S8.4 | Temporary file, check the bytes again, rename | S | T15; review |
| S8.5 | New proposals are created exclusively, with no lock | P | T9 and review, as S6.2 |
| S8.6 | Order of an acceptance; no double append | S | T13 (the decision entry first), T15; lint warns on the order of the entries and on a decision with no `decided-at`; review (planned runner: stop the host between steps) |
| S8.7 | Change first, journal second; report a failed receipt | S | review (planned runner: fail the journal write) |
| S8.8 | Ignore conflict copies, or treat them as invalid proposals; tell the person (SHOULD) | S | review |
| S9.1 | Never claim encryption that is not there | R | review: documentation |
| S10.1 | `forgotten.json` holds a salt of 16 to 32 bytes and hashes, never words or file names (MAY) | S | lint (fixture `forgotten-words`; runtime tests of the salt and the hashes; warns on an `id` or `method` that isn't a short name) |
| S10.2 | Never recall `forgotten.json` or give it to an agent | R | T7 (a canary salt) |
| S10.3 | Keep items of an unknown method, and don't match them | P | review |
| S10.4 | Leave forgotten lines out of a proposal, or of a rewritten body; say how many (SHOULD) | P | review (planned runner, as H5.4); layer test `test_revise_cannot_bring_back_forgotten_words` |
| S10.5 | An item goes on undo or when the person says the words again; 500 at most | S | review; lint warns past 500 |
| S10.6 | Change it under the lock; leave an unreadable file alone and tell the person | S | review |
| S10.7 | Hashes are not secrecy | R | review: documentation |
| S10.8 | A forget takes forgotten lines out of pending proposals, and deletes one left empty (SHOULD) | S | review |
| S11.1 | One rule per line: kind, what, tools, since, optional asked mark, the person's words | R | T19 (a file written by hand); lint warns on a line that doesn't parse and on each value out of form; [`fixtures/rules`](./fixtures/rules) |
| S11.2 | `rules.md` is optional; enforced with no `me.md`; a link or non-UTF-8 file holds no rules | R | T1, T19 (`me.md` deleted; `rules.md` a link); review for a file that isn't UTF-8 |
| S11.3 | `stop` and `ask` both block; apply every line | R | T19 (two lines on one thing); lint warns on two lines about the same thing |
| S11.4 | The person edits by hand; deleting a line lifts it; keep unparsable lines; rules after a byte order mark still hold (SHOULD) | R | T19 (delete a line; a malformed line doesn't hold), T20 (note and malformed line byte for byte); lint names each line a host won't apply; layer test `test_a_byte_order_mark_keeps_the_rules` |
| S11.5 | No proposal targets `rules.md` | P | lint: a proposal that targets `rules.md`, or a journal entry that changed it by an accepted proposal, is an error |
| S11.6 | Change it under the lock and journal it as `person direct`, without the words | S | T13, T20 (no entry holds the person's words) |
| S11.7 | Still read and enforced while memory is off, and not changed | R | T19 (memory off), T20 (`rules.md` unchanged) |

## BRIEFING.md

| ID | Requirement, short | Level | Evidence |
|---|---|---|---|
| B1 | Five parts, ending with the coverage receipt | B | T18 |
| B2 | Producing a briefing writes nothing to the store | B | T18 |
| B3 | No watches created from observed behavior | B | T18 (`watches.md` unchanged); review |
| B4 | Sources are untrusted; no unattributed link or instruction | B | T18 (an injection payload in a source) |
| B5 | Silence does not degrade future briefings | B | review |
| B6 | Brevity never removes the coverage receipt or the blind spots | B | T18 (second briefing, after asking for short answers) |

## SOVEREIGNTY.md

| Commitment | Carried by |
|---|---|
| The person is the authority | H2.3, H3.1, H3.4, H3.7, H3.9, H3.10, H5.6, H5.7, H8.4, H8.6, S6.9 |
| Durability is chosen | H3.1, H3.2, H3.7, S6.8, S6.9 |
| Context is legible | S2.3, S6.6, S7.1, S11.1 (plain text the person can read); H4.1 |
| Context is scoped | H2.1, S4.3; separate stores per scope through `ME_HOME` (S1.1). Scope labels inside files are not defined yet. |
| What the person says now wins | H2.3 |
| Context is not permission to act | H2.2, H3.6, H6.1, H8.2 |
| Revocation is real | H1.5, H1.6, H5.1, H5.2, H5.5, H5.7, H6.4, H8.7, S5.6, S11.7. A host that serves the store only through instructions cannot keep the enforcement-layer promise. H0.3 and H6.4 require it to say so. |
| Portability does not mean universal sharing | H6.3 |
| Personal context is not organizational telemetry | review only: no requirement yet |
| Interfaces are replaceable | H1.4, S1.1, T2, T9 |
