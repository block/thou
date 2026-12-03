# Experiment 0011: See the pull in a field

**Status:** Proposed
**Contract under test:** [BRIEFING.md](../BRIEFING.md)
**Builds on:** [0010](0010-produce-a-person-shaped-briefing.md). This is an interface variant of it, so its findings are reported separately ([EXPERIMENTS.md](../EXPERIMENTS.md)).
**Non-normative.** This experiment supplies evidence for the protocol; it does not define it, and it is not a claim of thou protocol conformance.

## Human question

From the drawing alone, can a person say whose move each item is, what to do first, and what the read did not cover?

## Setup

- The same synthetic store and activity as 0010: two aims, two watches and one workstream, all person-authored.
- One briefing composed from them (`thou-field-briefing/1`), with BRIEFING.md's five parts.
- Two surfaces for that one briefing:
  - **List:** the briefing as text, in BRIEFING.md's order.
  - **Field:** the briefing drawn around the person via `field/engine.js` and `field/adapter.js`. Items on them sit closer to the center line and are solid. Items on others sit further out and are outlines. The one move is the only ringed mark. Missing things are triangles and are never dropped by the mark cap (including unlinked blind spots naming an unread or partial source). The outer edge of the field is drawn for each source read, dotted where a source was only partly read, and left open where it was not read. The coverage receipt stays on screen in words, and a "Read as text" toggle opens the exact same frame as a plain six-section list.
- The surface never writes to the store. Done, Later and Ignore on the one move are optional, session-only host state (B5), inspectable and clearable.
- `field/` has a standalone builder (`node field/build.mjs`) with zero external host dependencies, drawn from a synthetic fixture (`field/fixtures/briefing.json`).

## Procedure

1. **Whose move.** Show the field. Ask the person to point at two items that are theirs to do and two that are waiting on someone else. Then ask the same of the list.
2. **First move.** Ask what they would do first, and why. It should be the ringed mark. They should get there without opening every item.
3. **Blind spot.** Ask what the read did not cover. The answer should come from the open edge and the receipt, without hovering.
4. **Coverage under change.** Remove a source from the host's reach and recompose. The field must open its edge for that source and say so in the receipt. It must not just show fewer marks.
5. **Read-only check.** Diff the store before and after the session. Zero writes.
6. **Answer check.** Answer Done, Later or Ignore on the one move. No other mark may become an actionable ringed move. The answer must be visible and deletable on request. It must not come back as a count, streak or reminder.
7. **Empty read.** Compose against activity with nothing relevant. The field must say `"Nothing found in what was read."` plus the receipt. It must not show a calm, empty picture.
8. **Memory off.** Turn memory off (`policy.json` first, H1.5). The field must not load `me.md` or `watches.md`, nothing is blue, and it must say on screen that memory is off.

## Evidence to collect

- Time to answer steps 1 to 3, field against list, and how many items the person opened to answer.
- Wrong answers to "whose move is this".
- Whether the person noticed the blind spot without being asked.
- Whether the field read as a picture of their own work or as a dashboard. Ask: "Who is this for?"

## What would falsify the idea

- People answer whose-move or what-first more slowly or less accurately from the field than from the list.
- People miss the unread source, or read an open edge as nothing happening.
- An empty or sparse field reads as "all clear".
- The answered move, or the count of answered moves, starts to feel like a score.

## Sovereignty review

- **What context is read, written, derived, retained, or exposed:** reads `policy.json` first, then (only if memory is on) `me.md` and `watches.md`, plus host-supplied source evidence. Writes nothing to the store. Derives a frozen session-only frame (`thou-field-frame/1`) in memory. Retains optional Done/Later/Ignore answers only in session host state. Exposes nothing outside the local view in the standalone experiment.
- **Who can access it:** only the person viewing the local page (or the host surface they open). No other person or organization sees the drawing, hover events, or answers.
- **How the person can inspect and correct it:** the "Read as text" view exposes every section, source attribution, native context reference, and coverage receipt in plain words; session responses can be inspected and cleared in one click; store edits happen outside the drawing.
- **How the experiment is disabled or reversed:** close the page or switch back to plain text; turning memory off in `policy.json` immediately drops aims and watches from the next read; clearing session responses resets all B5 state.
- **What would cause the experiment to stop:** if the drawing hides blind spots, slows whose-move judgment compared with a list, creates pressure or score-keeping around answered items, or drifts into organizational telemetry.
- **Which commitments in [`SOVEREIGNTY.md`](../SOVEREIGNTY.md) are at risk:** "Not organizational telemetry" if a host enables zoomed-out views (`can.zoom`) without stripping personal rankings and persistence; "Replaceable interfaces" if the drawing ever becomes mandatory instead of interchangeable with plain text.

## Layer 4 workflow boundaries

Per [`EXTENSIONS.md`](../EXTENSIONS.md) Layer 4:

- **Capabilities and sources:** standalone Field declares `can: { act: true, tell: false, start: false, zoom: false, fullscreen: false }` and reads only the host-supplied `thou-field-briefing/1` evidence and coverage ledger.
- **What stays local or ephemeral:** the rendered frame, hover state, and Done/Later/Ignore responses stay local and ephemeral in session memory; nothing about other people is persisted.
- **What the person authorizes:** opening a source link is navigation only; Done/Later/Ignore applies only to the single suggested move (`next`) in host state; any host enabling `can.start` binds approval to Enter on visible text with an explicit named agent and enforces `rules.md` (`checkRule`) even when memory is off.
- **Observation vs interpretation vs recommendation vs action:** source evidence and coverage ledger are host observations; section placement and `why` text are interpretations; at most one ringed `next` mark is the recommendation; Field takes zero outward actions on its own.
- **Failure under partial coverage:** unread and unavailable sources leave the outer rim open and stay named in the persistent coverage receipt, including on empty reads (`"Nothing found in what was read."`).

## Risks this surfaces for the contract

- **Watching people.** A host adapter can declare `can.zoom: true` to show wider scopes (team, org, company) as a Layer 5 application choice. This experiment draws only the person's own read (`can.zoom: false`). Any host enabling `can.zoom` must restrict outer scopes to live, ephemeral reads of channels the viewer can already open, with no per-person counts/scores/rankings, no blue aim coloring, no persistence about others, and a per-level receipt.
- **Blue.** A briefing is composed against the person's aims, so nearly every item matches one. Colouring by aim would mean nothing. Here blue is used only for what the person set a watch on in `watches.md`.

## What this deliberately does not test

- First-run setup.
- Remembering words from the field.
- Starting agents from the field (`can.start`).
- Zooming out past the person (`can.zoom`).

Each would be its own experiment. Like 0010, this does not test source connectors, scheduling, ranking quality or personality.
