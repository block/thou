# Field design

Field draws a person's briefing as a field around them. This page sets out its visual grammar and interaction rules, so a host can build on Field or draw its own version and keep the same meaning. The code in [`engine.js`](./engine.js) is the reference. When this page and the code differ, the code is right and this page needs fixing.

This is Layer 4 reference material ([EXTENSIONS.md](../EXTENSIONS.md)). It is not protocol and does not claim conformance. The protocol rules it follows are in [BRIEFING.md](../BRIEFING.md), [HOST.md](../HOST.md) and [SOVEREIGNTY.md](../SOVEREIGNTY.md).

<p align="center"><img src="./design/plates.png" width="720" alt="Eight square-ish plates in black and white, each drawing the field of fine needles around a ringed centre point, with a small key underneath naming each shape on it."></p>

The plates above explore the vocabulary. They are drawings, not screenshots: the engine draws a calmer version of the same grammar.

## Key

Every mark means one thing. The engine draws this key on screen (`KEY_ROWS` in `engine.js`), and a host should keep these words:

| Mark | Means |
|---|---|
| Ringed solid mark | Do this first. There is only ever one. |
| Solid | Your move |
| Outline | Someone else's move |
| Blue | You watch this |
| Circle | A person |
| Square | Something to read |
| Bar | A meeting |
| Triangle | Stuck or missing |
| Arc with a head | An agent's work under way |

And the field itself:

| Element | Means |
|---|---|
| The centre line | You. It is where you type. |
| Needles | Attention. They lean toward what matters now. |
| Distance from centre | Closeness to you. Your moves sit near and others' sit further out. |
| Outer edge | Coverage. Solid where a source was read, dotted where it was partly read, open where it wasn't read. |
| Blue arc on the rim | A theme you watch, from `watches.md` only |
| A ring spreading out | You changed scope |

## Colour and type

- Black and white do the work. Blue is the only colour, and it means "you watch this". Use `#002FA7` on white and `#4570FF` on black (`FIELD_BLUE`). Don't use blue for selection, emphasis or links.
- Light is the default and dark follows the host. The engine reads the host's theme and does not pick one.
- Use the host's UI font for words and a monospace font for labels on the field. Words on the field stay short: a verb and who, or a place.
- No numbers on the field. A count of open items, answered items or people turns the field into a scoreboard.

## Interaction

- **Open calm.** The first frame is the line and the key, with nothing moving that the person didn't cause. Marks arrive after the field, not with it.
- **Show little, disclose more.** The field shows at most five marks by default, or fourteen when expanded. Missing items are always shown and never count toward that cap. Hover shows a short label, a click opens the detail, and nothing opens by itself.
- **One first move.** Exactly one mark wears the ring. Answering it with Done, Later or Ignore never promotes another mark into its place.
- **Open in the host.** Every mark with a source opens it in the host's own view: in Buzz, the thread. Field is a way in, not a replacement. Opening a mark only navigates and writes nothing.
- **Read as text.** One click shows the same read as a plain list in the same order, with the same receipt. The drawing must never hold anything the text doesn't.
- **Say what wasn't read.** The coverage receipt stays on screen through zoom, open cards and empty reads. An empty read says "Nothing found in what was read." and gives the receipt. A calm, empty picture must never stand in for "all clear".
- **Zoom is an event.** If a host turns on wider scopes (`can.zoom`), changing scope sends a ring outward and the marks re-settle. Scroll or `-` and `+` move one level. Only You is composed against your aims: wider scopes have no blue and no first move, and each level shows its own receipt or draws nothing.
- **Hover on others shows the item, not the person.** At wider scopes, hovering a mark shows its title, source and age. Never show a person card, an activity count, a ranking or an idle marker.
- **Start an agent in words.** If a host turns on `can.start`, typing `@agent` and a task on the line and pressing Enter approves exactly that agent and that text. Nothing is chosen for the person. `rules.md` is checked first, even when memory is off.
- **Respect stillness.** With reduced motion on, the field draws once and doesn't animate. Every mark stays reachable by keyboard: Tab moves between marks, Enter opens one, and Escape closes it.

## Layering Field onto a host

1. Validate a `thou-field-briefing/1` bundle with your host's evidence ledger (`validateBriefing`), then project it to a frame (`frameFromBriefing`).
2. Mount `mountField(el, options)` with a `HostAdapter`. Every capability is off until you turn it on. The contract is in [README.md](./README.md#architecture).
3. Pass your own URL schemes for Open links. `javascript:`, `data:`, `file:`, `vbscript:` and `blob:` are always refused.
4. Keep the key words above, or translate them in full. Don't drop rows.

For Buzz, [`layer/buzz/`](../layer/buzz/README.md) does all four steps and installs by local folder import. For a page with no host, `node field/build.mjs` writes one self-contained HTML file from a briefing.

## What would break the design

Field fails if it reads faster than the list but less accurately, if an empty field looks like "all clear", or if answered moves start to feel like a score. [Experiment 0011](../experiments/0011-see-the-pull-in-a-field.md) tests for each of these. A change to this page should say which of them it makes more or less likely.
