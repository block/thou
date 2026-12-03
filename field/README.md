# Field

A host-agnostic reference interface for a `thou` briefing, for [experiment 0011](../experiments/0011-see-the-pull-in-a-field.md). This is a non-normative Layer 4 reference workflow and interface experiment, not a claim of thou protocol conformance: [BRIEFING.md](../BRIEFING.md) and [HOST.md](../HOST.md) leave the delivery surface open.

Field is a layer, not a marketplace plugin. Any customizable host can mount `field/engine.js` with a small `HostAdapter` and feed it a validated five-part briefing (`thou-field-briefing/1`).

The visual grammar, the key and the interaction rules for building on Field are in [DESIGN.md](./DESIGN.md).

## Architecture

1. **Core (`field/engine.js`, `field/adapter.js`, `field/styles.js`):** zero dependencies, zero host-product code, zero HTML injection.
   - `validateBriefing` + `frameFromBriefing` validate one canonical five-part briefing (`thou-field-briefing/1`) against host-supplied evidence, native context, and adapter-declared URL schemes, and project it into a versioned `Frame` (`thou-field-frame/1`).
   - `mountField` draws the marks around a center line: your moves sit closer and solid-filled, others' moves sit further out and outlined, the one suggested move is the only ringed mark, missing items are triangles, watched themes sit on a blue rim arc, and the outer edge shows source coverage (solid = read, dotted = partial, open = unread).
   - Hover works on every mark at every scope. Clicking a mark opens its source details and a validated navigation link back to the host's native view (navigation only; no writes).
2. **HostAdapter contract (`validateAdapter` in `field/adapter.js`):** every capability fails closed (`false` by default).
   ```js
   {
     name: "Host name",
     can: { act: false, tell: false, start: false, zoom: false, fullscreen: false },
     levels: ["You"],                 // required (>= 2 scopes) only when can.zoom is true
     allowedSchemes: ["https:"],      // URL schemes permitted for Open links; javascript:/data:/file:/vbscript:/blob: are always denied
     urlValidators: {},               // optional per-scheme structural validators
     read(scope),                     // -> Frame (thou-field-frame/1)
     open(mark, event),               // navigation only; no writes
     act(mark, verb),                 // optional: Done / Later / Ignore (B5 host state only)
     tell(text),                      // optional: host command or proposed note
     start(text, agent),              // optional: explicit Enter approval bound to agent + text
     checkRule(operation, payload),   // required when can.start is true: enforces rules.md stop/ask rules (H8.2/H8.7)
   }
   ```
   - Core `thou` owns only the **You** scope. Wider scopes are a Layer 5 host capability (`can.zoom: true`): live and ephemeral reads of items the viewer can already open, no store writes or persistence about other people, no per-person counts/scores/rankings, no blue aim coloring on outer scopes, and an explicit per-level coverage receipt (a wide level without its own receipt fails closed and draws nothing).
   - Agent dispatch (`can.start: true`) never selects a default agent silently; approval is bound to the explicit named agent and visible text on Enter, and hosts enforce `rules.md` (`checkRule`) even when memory is off.
3. **Surfaces:**
   - **Standalone local page (`field/build.mjs`, `field/page.js`):** builds one self-contained HTML file (`field/dist/field.html`) with `can: { act: true }` only (session-only B5 host state) and a Read as text toggle.
   - **Buzz local folder host (`../layer/buzz/`):** thin adapter over `field/adapter.js` and `field/engine.js`, installed via local folder import (`install.py`), with no marketplace listing.

## Boundaries enforced here

- **B2 (read-only):** drawing never writes to a `thou` store.
- **B3 (watches are instructions):** blue marks come only from `watches.md`, never inferred from activity, clicks, or hover.
- **B4 (attributable sources only):** every linked item must match host-supplied evidence and an adapter-declared URL scheme (with `javascript:`, `data:`, `file:`, `vbscript:`, and `blob:` hard-denied); unlinked `missing` items may omit `source.url` when naming a disclosed coverage source; source text is rendered as text only.
- **B5 (optional host state):** Done, Later, and Ignore stay in inspectable, clearable host state. Answering the suggested move never promotes a replacement `next` ring.
- **B6 (coverage receipt & blind spots):** `missing` items never count toward the field mark cap and unlinked blind spots stay visible as text in both Field and Read as text; the coverage receipt stays visible across zoom, open cards, and empty reads (`"Nothing found in what was read."` + receipt), with one-click parity to plain text.
- **H1.5 (memory off):** when `memory === "off"`, no `me.md` or `watches.md` entries are loaded, nothing is blue, and the surface states on screen that memory is off.

## Build and test

```sh
node --test field/tests/*.test.mjs
node field/build.mjs
open field/dist/field.html
```

Pass any `thou-field-briefing/1` bundle JSON as the first argument to draw your own read:

```sh
node field/build.mjs /path/to/briefing.json --out /tmp/field.html
```
