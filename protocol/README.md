# thou Protocol

This section holds the normative drafts, implementation guides, design notes, and conformance fixtures for the `thou` protocol.

## Normative drafts

These four documents define the protocol rules. When documents disagree, `HOST.md` and `STORE.md` win, then `BRIEFING.md`, then the guides, then the design notes. Any rule that breaks a commitment in `SOVEREIGNTY.md` is a bug to fix.

- [`SOVEREIGNTY.md`](./SOVEREIGNTY.md): Commitments to the person
- [`HOST.md`](./HOST.md): Host conformance rules, levels, and black-box tests
- [`STORE.md`](./STORE.md): File formats (`me.md`, `policy.json`, proposals, journal, `rules.md`, safe writes)
- [`BRIEFING.md`](./BRIEFING.md): Format for a person-shaped briefing

## Guides

- [`PROTOCOL.md`](./PROTOCOL.md): Store overview, host loop, and paste-in instruction block
- [`SETUP.md`](./SETUP.md): Setup procedure for creating `~/.me/me.md`

## Design notes (non-normative)

Background notes in [`notes/`](./notes/) explain design choices without adding host requirements:

- [`CONTEXT.md`](./notes/CONTEXT.md): Shared vocabulary
- [`EXTENSIONS.md`](./notes/EXTENSIONS.md): Open-source boundary and candidate extensions
- [`FACETS.md`](./notes/FACETS.md): Conformance and capability facets
- [`PROVENANCE.md`](./notes/PROVENANCE.md): Background for `HOST.md` §4
- [`REVOCATION.md`](./notes/REVOCATION.md): Background for `HOST.md` §5
- [`SYSTEM.md`](./notes/SYSTEM.md): Conceptual system map

## Conformance

- [`conformance/TRACEABILITY.md`](./conformance/TRACEABILITY.md): Maps requirements in `HOST.md`, `STORE.md`, `BRIEFING.md`, and `SOVEREIGNTY.md` to tests and fixtures
- [`conformance/fixtures/`](./conformance/fixtures/): Synthetic stores checked by `tools/thou_lint.py`
- [`conformance/rules/`](./conformance/rules/README.md): Deterministic standing-rule hearing cases
