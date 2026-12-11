# thou

**Open protocol, research, and design for user sovereignty with AI agents.**

Your file says `me`. Your agents say `thou`.

<p align="center"><img src="./assets/before-after.png" width="320" alt="Marks aligned toward one person on the left and scattered on the right."></p>

`thou` defines rules that keep the person in charge of what AI agents know about them and what those agents do on their behalf. Your context, preferences, and standing boundaries live in plain Markdown files on your computer (`~/.me/`). You own those files, you control what enters them, and you can inspect, change, move, or turn them off at any time.

## Why thou

In 1923, the philosopher Martin Buber wrote in [*I and Thou*](https://plato.stanford.edu/entries/buber/) that we meet the world in two ways: as an *It*, something to inspect, classify, and use, or as a *Thou*, a whole person present in a relation. Buber wrote that a self that meets nothing as a *Thou* "has no present, only the past" (*I and Thou*, trans. Ronald Gregor Smith, 1937).

Most AI agents treat people as an *It*: they infer a hidden profile, keep it under their own rules, and act on who you were instead of who you are now. Software cannot meet you the way a human being can, because Buber's *I-Thou* belongs only to living beings. What a protocol can change is the record and who holds authority over it. The record is the past, and you remain the present. That is why your file is called `me.md` and the protocol is called `thou`.

## It, or thou

| | Agents that treat you as an *It* | User sovereignty in `thou` |
|---|---|---|
| **Authority** | The system's stored profile can override what you say now. | The person is the authority. What you say now overrides anything stored, except a standing rule you set yourself. |
| **Retention** | The agent saves what it inferred about you on its own. | Consent comes first. An agent can propose something it inferred, but it must wait for your approval. |
| **Refusal** | A rejected or deleted item can be inferred again later. | Refusals hold. When you reject a proposal, conforming agents do not propose those words again. |
| **Action** | Stored preferences can be treated as permission to act. | Context is not permission. Standing rules in `rules.md` narrow what an agent may do, and knowing you never lets it send, buy, publish, or approve anything. |
| **Revocation** | Turning off memory or deleting copies varies by product. | Revocation is real. One switch (`policy.json`) turns memory off across conforming agents while keeping your active boundaries in force. |

Read the full commitments in [`protocol/SOVEREIGNTY.md`](./protocol/SOVEREIGNTY.md).

## Repository sections

This repository separates the **protocol specification**, **research**, and **design explorations**:

| Section | Status | What it holds |
|---|---|---|
| [`protocol/`](./protocol/README.md) | Normative draft and guides | Sovereignty commitments (`SOVEREIGNTY.md`), host and store specs (`HOST.md`, `STORE.md`, `BRIEFING.md`), guides, design notes, and conformance fixtures |
| [`research/`](./research/README.md) | Non-normative | Empirical studies, sovereignty benchmark format (`thou-eval/0.1`), public development sets, and experiment logs |
| [`design/`](./design/README.md) | Non-normative | Visual and interface explorations, interaction prototypes, and expression notes (such as Field) |
| [`layer/`](./layer/README.md) | Reference implementation | Python host layer and hooks for Claude Code, goose, and Codex |
| [`tools/`](./tools/README.md) | Validator and tests | `thou-lint` store validator and repository test suite |

## Quickstart

- **Try the protocol by instruction:** Point an agent at [`protocol/SETUP.md`](./protocol/SETUP.md) and say, "Set up my me.md."
- **Enforce rules in code:** Install the reference host layer in [`layer/README.md`](./layer/README.md).

## Status

`thou` is an experimental draft, and no host claims full conformance yet. It is not a memory product, a cloud service, or employer telemetry. See [`CHANGELOG.md`](./CHANGELOG.md), [`CONTRIBUTING.md`](./CONTRIBUTING.md), [`GOVERNANCE.md`](./GOVERNANCE.md), and [`LICENSE`](./LICENSE) (Apache 2.0).

## Attribution

Led by **David Hamilton** (`@daveh-beep`). Built, evaluated, and independently fact-checked with AI models across multiple labs:

- **Claude** (Anthropic, `claude-sonnet-5-5`): implementation, experiment runs, filter design, and evaluation arm
- **Gemini** (Google, `gemini-4-neon`): orchestration, cross-family critique, Bank A prompt authoring/rating, and evaluation arm
- **GPT** (OpenAI, `gpt-6.2-sol` and `gpt-6-luna`): statistical review, Bank B/C prompt authoring, and evaluation arm
- **Kimi** (`kimi-k3-1-pro`) and **GLM** (`glm-5-3-flash`): independent code, figure, and fact-check audits
- **Qwen3** (`qwen3 30b-a3b`) and **gpt-oss** (`gpt-oss 20b`): open-weight evaluation arms and blind cross-family rating
