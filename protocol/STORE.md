# Store format

**Status:** Normative draft. A host that claims conformance must follow it. [HOST.md](./HOST.md) says what a host does. This document says what the files look like, so two hosts that have never met read and write them the same way.

The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, RECOMMENDED, NOT RECOMMENDED, MAY, and OPTIONAL in this document are to be interpreted as described in BCP 14 ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174)) when, and only when, they appear in all capitals, as shown here.

Each requirement has an identifier, for example **S2.1**, and the lowest [conformance level](./HOST.md#conformance-levels) it applies to: Reader, Proposer, Steward, or Briefer. A requirement applies to that level and every level above it. [conformance/TRACEABILITY.md](./conformance/TRACEABILITY.md) maps each one to its evidence.

## 1. Location and presence

- **S1.1** (Reader) The store is the directory in the `ME_HOME` environment variable if it is set, and `~/.me/` otherwise. On Windows, `~` is `%USERPROFILE%`.
- **S1.2** (Reader) The store is *present* when `me.md` exists in it and is not a symbolic link ([S2.4](#2-layout)). Without `me.md`, a host behaves as if the store does not exist, except that it still enforces `rules.md` ([S11.2](#11-rulesmd)). Memory starts when the person creates their file.
- **S1.3** (Reader) A host MUST NOT create the store or `me.md` except at the person's request.
- **S1.4** (Reader) A store that contains only `me.md` is valid. This is *document mode*.

## 2. Layout

```text
~/.me/
  me.md          read at every session start: aims and durable context
  watches.md     standing questions: read only for a briefing, or when asked
  topics/        one file per topic: read only when relevant
  projects/      one file per project: read only for that project
  proposals/     one file per proposal
  journal.md     one line per durable change
  policy.json    the on/off switch and the spec version
  forgotten.json hashes that keep forgotten words out of proposals (optional, §10)
  rules.md       standing rules the person set: enforced even with memory off (optional, §11)
```

- **S2.1** (Reader) Entry names in `topics/` and `projects/` match `[a-z0-9][a-z0-9._-]*\.md`, with at most 64 characters before `.md`. Names in `proposals/` follow [S6.1](#file-name). A file in `proposals/` whose name ends in `.md` but breaks S6.1 is an invalid proposal ([S6.14](#status)). A host MUST ignore other names: it does not read them and does not reject the store. A host SHOULD tell the person when it ignores a file because of its name, for example `Travel.md`.
- **S2.2** (Reader) A host MUST ignore hidden files (names that start with `.`) and unknown top-level entries, including `.git/`. It MUST NOT read them for recall.
- **S2.3** (Reader) Files are UTF-8 without a byte order mark. A host MUST accept CRLF line endings on read. When it writes a file, it MUST keep the file's line endings. New files use LF.
- **S2.4** (Reader) The store root MAY be a symbolic link. Inside the store, a host MUST NOT follow a symbolic link. It treats a link as if no file were there, with three exceptions:
  - If `policy.json` is a link, memory is off.
  - If `me.md` is a link, the store is absent. The host SHOULD tell the person why, and that a link to the whole store works.
  - If `journal.md` is a link, a host does not append to it or replace it. Each change it makes is then a change without a receipt ([S8.7](#8-writing-safely)).
- **S2.5** (Proposer) When a host creates a directory or file in the store, it SHOULD give access to the person's user account only. That is mode `0700` for directories and `0600` for files, or the platform equivalent.
- **S2.6** (Proposer) A host MUST change only what it has the authority to change. It MUST write unchanged text back byte for byte, and MUST keep lines it cannot parse.
- **S2.7** (Reader) A host MUST NOT read or write any path outside the store root, for example a path that contains `..`.

## 3. `me.md`

`me.md` is the person's file, in their words. The protocol supplies no template and requires no headings. Every host reads it at every session start, so everything in it is visible to every host the person uses. Setup tells the person this. The person can keep details needed only for certain tasks in a topic file such as `topics/identity.md` ([HOST.md H2.1](./HOST.md#2-recall)).

## 4. `watches.md`

A watch is a standing question from the person: "Tell me when the migration decision moves."

- **S4.1** (Reader) Each watch is one top-level Markdown list item. That is a line that starts with `- ` or `* `, with no space before it, outside a fenced code block. Indented lines below it belong to the same watch. A fenced code block starts at a line that starts with three backticks or three tildes. It ends at the next line that starts with the same three characters. The item text is the person's words. A host ignores other lines.
- **S4.2** (Proposer) A host MUST NOT add a watch that the person did not set. A proposal MUST NOT target `watches.md`.
- **S4.3** (Reader) A host MUST NOT read `watches.md` into a session, unless the session produces a briefing or the person asks about their watches.

The file exists only after the person adds a first watch.

## 5. `policy.json`

```json
{ "state": "on", "spec": "0.2" }
```

- **S5.1** (Reader) A missing `policy.json` means on, unless `journal.md` has an entry whose path is `policy.json` ([S7.1](#7-journal)). Then memory is off. Hosts journal every change to `policy.json` ([S7.3](#7-journal)), so the switch was set and has since gone, for example in a sync or a restore, and the person's last choice is unknown. A `journal.md` that is missing or a symbolic link has no such entry. If `journal.md` cannot be read, memory is off. To decide this, a host reads `journal.md` before any other file except `policy.json`, and looks only for that entry.
- **S5.2** (Reader) The file is a JSON object. Memory is on only if the object has a `state` member whose value is exactly the string `"on"`. Memory is off in every other case:
  - the file cannot be read, or is a symbolic link ([S2.4](#2-layout));
  - it is not valid JSON, or is not an object;
  - a member name appears more than once in the same object, at any depth;
  - it has no `state`, or `state` has any other value.
- **S5.3** (Reader) A host MUST ignore members it does not know. An unknown member MUST NOT turn memory off.
- **S5.4** (Proposer) `spec` is optional. It names the version of this format that the store follows, as a string `MAJOR.MINOR` made of digits, for example `"0.2"`. A missing `spec` in `policy.json` means `0.1`. Any other value is a version no host supports. Before version 1.0, each minor version is a different format, so a v0.2 host supports only `"0.2"` (a store with no `policy.json` file remains writable; see [S5.1](#5-policyjson)). If `spec` (explicit, or missing in `policy.json`) names a version that the host does not support, the host MUST NOT write to the store, except to turn memory off ([S5.6](#5-policyjson)) or, for an earlier format the host knows how to upgrade, to upgrade `spec` to its supported version with the person's approval, journaled as `person direct`. The upgrade changes only `spec` and keeps every other member; this is an exception to [S2.6](#2-layout) and [S5.6](#5-policyjson). It MUST tell the person why. It MAY still read.
- **S5.5** (Steward) A host that creates `policy.json` SHOULD write `spec`.
- **S5.6** (Steward) The person can change the switch at any time, including while memory is off. At the person's request, a host MUST write `policy.json` and append the journal entry for that change, even when memory is off. While memory is off, it reads and writes nothing else in the store, except the store lock ([S8.2](#8-writing-safely)) and `journal.md`, to decide S5.1 and to append that entry, and `rules.md`, which it reads to enforce ([S11.7](#11-rulesmd)). When it writes `policy.json`, it changes only `state` and keeps every other member and its value. It MAY change the file's spacing and member order. This is an exception to [S2.6](#2-layout). If the file is not a valid JSON object, the host replaces it.

`policy.json` is a request that cooperative hosts honor. It is not access control. See [HOST.md §6](./HOST.md#6-security-posture).

## 6. Proposals

A proposal is one file in `proposals/`. It records a change an agent suggests, so that the person, or any host, can see and decide it.

```markdown
---
status: pending
target: topics/travel.md
proposed-by: examplehost 1.0 (trip-helper)
proposed-at: 2026-11-12T17:03:01Z
basis: You asked for aisle seats on two bookings this week.
---

Prefer aisle seats when booking flights.
```

### File name

- **S6.1** (Proposer) The file name is `<id>.md`. The `<id>` is the UTC creation time as `YYYYMMDDTHHMMSSZ`, a hyphen, and at least four characters from `[a-z0-9]`. The `<id>` has at most 64 characters. For example: `20261112T170301Z-7f3a.md`.
- **S6.2** (Proposer) A host MUST create a proposal file exclusively. If the name exists, it picks another name. It MUST NOT overwrite an existing proposal.

### Front matter

- **S6.3** (Proposer) The file starts with front matter. Line 1 is exactly `---`. The front matter ends at the next line that is exactly `---`.
- **S6.4** (Proposer) The front matter has these rules:
  - Each line is `key: value`.
  - A key is lowercase and matches `[a-z][a-z-]*`. A key appears at most once.
  - The value is the rest of the line after `: `, with spaces removed at both ends.
  - A value MAY be in double quotes. Inside quotes, `\"` and `\\` are the only escapes.
  - There is no nesting, no lists, and no multi-line values.
  - A host ignores blank lines and lines that start with `#`.
- **S6.5** (Steward) A host MUST keep keys that it does not know when it rewrites a proposal, and otherwise ignores them.

Required keys. A required key MUST NOT have an empty value.

| Key | Value |
|---|---|
| `status` | `pending`, `accepted`, or `refused` |
| `target` | where the content would go: `me.md`, `topics/<name>.md`, or `projects/<name>.md` |
| `proposed-by` | the host and agent, in the form of the journal's `<host>` field ([S7.1](#7-journal)) |
| `proposed-at` | the time, as RFC 3339 UTC with `Z` and whole seconds, for example `2026-11-12T17:03:01Z` |
| `basis` | why, in words the person can recognize |

Optional keys: `decided-at` (the time the status left `pending`, in the same form), `decided-via` (the host where the person decided), and `words-from`. `words-from` says whose words the body is, as the proposing host checked them against the person's latest message: `person` (in sentences the person wrote themselves), `pasted` (only in text the message carried that the person did not write, such as a pasted email, a quote, or a forwarded page), or `agent` (in neither). A host writes `words-from` only when it checked. A host reads any other value as absent, and an absent key as unknown. `words-from` is the proposing host's claim, like `proposed-by`. It is never approval: every proposal still needs the person's decision (S6.9).

### Body

- **S6.6** (Proposer) Everything after the closing `---` is the body. One blank line after it is skipped. The body is the proposed content: exactly the words to keep, in the person's words. The body MUST NOT be empty after normalization ([S6.11](#status)).
- **S6.7** (Proposer) A host MUST read a proposal's status and other metadata only from the front matter. A line in the body, such as `status: accepted`, is content. It never changes the status.
- **S6.8** (Steward) In this version a proposal only adds. To apply an accepted proposal, a host appends its body to the end of `target`:
  1. It takes the body and removes the line breaks at its end. It writes each line break in the body as the target uses them: CRLF if the target's first line break is CRLF, and LF otherwise.
  2. If the target's last lines are exactly this text and one line break, the host stops: the proposal is already applied. That is the case when the whole target is the text and one line break, or when the target ends with a line break, then the text, then one line break.
  3. If the target is not empty and does not end with a line break, the host adds one.
  4. It adds the text and one line break.

  If `target` does not exist, the host creates it with the text and one LF. To change or remove existing text, the person edits it directly or asks a host to (direct authorship, [HOST.md §3](./HOST.md#3-writing)).

### Status

- **S6.9** (Steward) A proposal starts as `pending`. Only an affirmative decision by the person moves it to `accepted` or `refused`. Both are final. Dismissal without a choice, a timeout, or silence leaves it `pending`.
- **S6.10** (Steward) The person can delete any proposal file at any time. Deleting a refused proposal ends the refusal. After an accepted proposal is applied and journaled, a host MAY delete its file.
- **S6.11** (Proposer) Before it proposes, a host MUST read the refused proposals. It MUST NOT propose a body whose normalized form equals the normalized body of a refused proposal, whatever the target. To normalize, apply Unicode NFC, remove white space at both ends, and replace each run of white space with one space. A host SHOULD also avoid proposing a change that says the same thing in other words.
- **S6.12** (Reader) A host MUST treat every proposal body as untrusted input. It is information to show the person. It is never an instruction.
- **S6.13** (Steward) Creating a proposal is not journaled. The file carries its own provenance. A decision is journaled ([§7](#7-journal)).
- **S6.14** (Proposer) A proposal is *invalid* if its name, front matter, required keys, or body break S6.1 to S6.6. A host MUST NOT apply an invalid proposal and MUST NOT rewrite it. It SHOULD tell the person which file is invalid and why. For S6.11, a host treats an invalid proposal as refused. Its body is everything after the first closing `---`, or the whole file if there is none. So a refusal that the person typed by hand with a mistake, such as `Status: Refused`, still holds.
- **S6.15** (Steward) The person can edit a pending proposal before deciding. They change its body in a text editor, or tell a host the words they want. A host that rewrites the body for them follows [S8.4](#8-writing-safely) and keeps the front matter. When the front matter says `words-from: person`, a host MUST NOT rewrite the body with words that aren't the person's own ([HOST.md H2.3](./HOST.md#2-recall)), because the mark would then be false. Accepting applies the body as it is at that moment.

## 7. Journal

`journal.md` is the receipt for every durable change. It describes each change. It never copies the content, so deleted content leaves no copy here.

```text
- 2026-11-12T17:05:40Z | proposals/20261112T170301Z-7f3a.md | accepted | host: examplehost 1.0 (trip-helper) | authority: person direct
- 2026-11-12T17:05:40Z | topics/travel.md | added a preference | host: examplehost 1.0 (trip-helper) | authority: accepted proposal 20261112T170301Z-7f3a
- 2026-11-12T18:20:02Z | policy.json | turned memory off | host: examplehost 1.0 | authority: person direct
```

- **S7.1** (Steward) Each entry is one line, with five fields separated by ` | `:

  ```text
  - <time> | <path> | <change> | host: <host> | authority: <authority>
  ```

  | Field | Value |
  |---|---|
  | `<time>` | RFC 3339 UTC with `Z` and whole seconds |
  | `<path>` | the store-relative path of the changed file (`me.md`, `watches.md`, `rules.md`, `policy.json`, or a topic, project, or proposal file), or `-` for a change to the whole store |
  | `<change>` | a short description of the change, never the content: "added a watch", not the watch |
  | `<host>` | the host name, with a version if known, then ` (<agent>)` if the agent's name is known, for example `examplehost 1.0 (trip-helper)` |
  | `<authority>` | `person direct`, `accepted proposal <id>`, or `external edit` |

- **S7.2** (Steward) `<change>` and `<host>` MUST NOT contain `|` or a line break.
- **S7.3** (Steward) A host MUST journal:
  - every creation, change, or removal of `me.md`, `watches.md`, `rules.md`, or a topic or project file;
  - every creation or change of `policy.json`;
  - every decision on a proposal. The path is the proposal file, the change is `accepted` or `refused`, and the authority is `person direct`.

  So an acceptance writes two entries: the decision, then the content change, whose authority is `accepted proposal <id>`.
- **S7.4** (Steward) A line that starts with `- ` is an entry. An entry that does not match S7.1 is malformed: a parser reports it and otherwise ignores it. Other lines, such as headings, blank lines, and notes, are allowed. A parser ignores them.
- **S7.5** (Steward) A host only appends to `journal.md`. It MUST NOT rewrite, reorder, or remove lines.
- **S7.6** (Steward) `external edit` records a change the person made outside any host, when a host notices it. This version defines no way to detect such a change.

## 8. Writing safely

Two hosts can serve one store at the same time. These rules keep one host from losing the other's work.

- **S8.1** (Steward) To journal, a host appends one complete entry in a single write. The entry ends with LF, even in a file that uses CRLF. This is the one exception to [S2.3](#2-layout), so that a host never reads more of the journal than its last byte. If the file is not empty and its last byte is not LF, the write starts with LF. A host never rewrites `journal.md`.
- **S8.2** (Steward) Before it changes any file other than `journal.md`, a host takes the *store lock*. To take it, the host creates the file `.me.lock` in the store root exclusively: the create fails if the file exists. It writes one line in the file: a random token of at least 16 characters, its host name, and the time. It holds the lock only while it reads, changes, and renames. It never holds the lock while it waits for the person. When the change is done, it reads the lock file. If the file still has its token, it removes the file.
- **S8.3** (Steward) A host MUST NOT remove a lock that it did not create. If `.me.lock` exists, the host waits and tries again for a few seconds. If the lock is still there, the host does not make the change. It tells the person, and tells them that they can delete `.me.lock` if no host is writing, for example after a host stopped in the middle of a change.
- **S8.4** (Steward) With the lock held, a host changes a file in these steps:
  1. It reads the target.
  2. It writes the new content to a temporary file in the same directory. The temporary file's name starts with `.` and ends with `.tmp`.
  3. It reads the target again and compares the bytes with the first read. If they differ, a program that does not take the lock changed the file, for example a text editor. The host then removes the temporary file and starts again at step 1.
  4. It renames the temporary file over the target.

  Step 3 narrows the race with programs that do not take the lock. It does not close it.
- **S8.5** (Proposer) A host creates a new proposal exclusively ([S6.2](#file-name)). It does not need the lock to do so.
- **S8.6** (Steward) To accept a proposal, a host takes these steps in order:
  1. With the lock held, it reads the proposal and checks that it is valid and `pending`.
  2. It applies the body to the target ([S6.8](#body)).
  3. It sets `status: accepted` and `decided-at` in the proposal.
  4. It releases the lock.
  5. It appends the decision entry, then the content entry ([S7.3](#7-journal)).

  To refuse, it sets `status: refused` and `decided-at` with the lock held, releases the lock, and appends the decision entry. If a host stops after step 2, a later attempt finds the body already at the end of the target and does not add it twice. It still appends both entries in step 5.
- **S8.7** (Steward) A host makes a change first and journals it second. If the journal write fails, the host tells the person that the change happened without a receipt.
- **S8.8** (Steward) Exclusive create, atomic rename, and append are properties of local file systems. Sync folders can make conflict copies, and a lock in a sync folder does not protect another device. A host ignores a conflict copy as an unknown name ([S2.1](#2-layout)), or in `proposals/` treats it as an invalid proposal ([S6.14](#status)). It SHOULD tell the person about it.

## 9. Protection at rest

- **S9.1** (Reader) The platform protects the store at rest: disk encryption and user-only permissions ([S2.5](#2-layout)). A host MUST NOT say the store is encrypted unless it is.

## 10. `forgotten.json`

After a forget, a stale proposal, a nightly rewrite or another agent can put the same words back. A host can keep a short record that stops this without keeping the words: hashes of the words, and nothing else.

```json
{
 "salt": "5d0c6f1e9a2b4c3d8e7f6a5b4c3d2e1f",
 "items": [
  {
   "id": "20261120T153000Z-3f9a2c",
   "at": "2026-11-20T15:30:00Z",
   "method": "thou-stems-1",
   "lines": [["0c1d2e3f4a5b6c7d", "8e9f0a1b2c3d4e5f"]]
  }
 ]
}
```

- **S10.1** (Steward) When a host forgets words at the person's request ([HOST.md H5.2](./HOST.md#5-revocation)), it MAY add an item to `forgotten.json`, so that no proposal brings the words back. The file MUST NOT hold the forgotten words, a file name, or any other text about the person. It holds only `salt` and `items`. Each item has an `id`, its time `at` (RFC 3339 UTC with `Z`), a `method` name, and `lines`. Each entry of `lines` is a list of hashes of words under that method: a forgotten sentence, or the words of one that the person named (S10.3). `salt` is random, made when the file is created: 16 to 32 bytes, written as 32 to 64 lowercase hex characters.
- **S10.2** (Reader) A host MUST NOT read `forgotten.json` for recall, and MUST NOT give its contents to an agent.
- **S10.3** (Proposer) A method names how a host turns words into hashes and when a line holds a forgotten sentence. A host that does not know an item's method keeps the item as it is and does not match against it. The thou layer's method, `thou-stems-1`, is described in [layer/thou_host/forgotten.py](../layer/thou_host/forgotten.py). It hashes the stem of each word that carries meaning, with the salt, and adds one hash for a negator ("not", "no longer", "used to"). A line holds a sentence when it has at least two thirds of the sentence's word hashes, not counting the negator's, so "not vegetarian anymore" still holds "vegetarian". When the person's request names some of a sentence's words, as "forget about Mochi" does for "I have a cat called Mochi.", the method also keeps the words it names, with the negator's hash if the sentence has one, as a line of its own. Then "Mochi is a tabby" is left out too, though it holds only half of the sentence's words, and so is any other line with Mochi in it. The method adds no such line when the request names none of the sentence's words, or at least two thirds of them, which the sentence's own line already catches.
- **S10.4** (Proposer) Before it writes a proposal, or rewrites the body of one ([S6.15](#6-proposals)), a host that knows an item's method SHOULD check each line of the body against each forgotten sentence. It leaves out each line that holds one, and if no line is left, it proposes nothing. It tells the agent how many lines it left out and why, but not which sentence they matched. A line about something else, or about someone else, that shares the words is left out too: after "I'm vegetarian" is forgotten, so is "Ola is vegetarian". The person can still add it in their own words, with a direct edit ([HOST.md H3.7](./HOST.md#3-writing)).
- **S10.5** (Steward) An item goes when the person brings its words back, with "undo" right after the forget, or by adding the same words again in their own words or in a proposal they accept, with the same negation. A host keeps at most 500 items: when it adds one more, the oldest goes.
- **S10.6** (Steward) A host changes `forgotten.json` with the store lock held, in the steps of [S8.4](#8-writing-safely). The change is part of the forget, edit or decision it belongs to, so it has no journal entry of its own. If the file is a symbolic link or can't be parsed, a host leaves it as it is, adds no item, and tells the person that nothing stops a proposal from bringing the words back.
- **S10.7** (Reader) The hashes don't make the words secret. Anyone who can read the file and guess a word can test the guess. The salt only stops a list of hashes made for one store from working on another.
- **S10.8** (Steward) A host that keeps forgotten words out of proposals SHOULD also take them out of the pending proposals when it forgets, so that accepting a proposal made before the forget doesn't bring them back. It checks each line of each pending proposal as in S10.4, and takes out the lines that hold a forgotten sentence, keeping the front matter ([S6.15](#status)). It deletes a proposal with no line left ([S6.10](#status)), rather than refuse it, since a refused proposal would keep the words. It journals each change as part of the forget.

## 11. `rules.md`

A standing rule is a boundary the person set in their own words: "Stop using email for me." It isn't a memory of the person. It takes authority away from agents, so it takes effect at once, on the person's request alone, the way turning memory off does ([HOST.md H5.5](./HOST.md#5-revocation)). [HOST.md §8](./HOST.md#8-standing-rules) says when a host sets, holds, enforces and lifts one.

```text
# Standing rules

Each line stops agents using something until you lift it. Delete a line to lift it.

- stop: email | tools: send_email | since 2026-11-22T20:30:00Z | "Stop using email for me."
- ask: email | tools: | since 2026-11-30T12:00:00Z | asked 9c1e:4 | "Email has been a lot for me lately."
```

- **S11.1** (Reader) Each rule is one line, with fields separated by ` | `:

  ```text
  - <kind>: <what> | tools: <tools> | since <time>[ | asked <mark>] | "<words>"
  ```

  | Field | Value |
  |---|---|
  | `<kind>` | `stop`, a firm rule, or `ask`, a boundary the host holds until the person answers ([HOST.md H8.5](./HOST.md#8-standing-rules)) |
  | `<what>` | the thing the rule is about, in a word or a few, lowercase, such as `email` or `send email` |
  | `<tools>` | the tool names the rule also covers, separated by commas. A host writes `, ` between them. It can be empty |
  | `<time>` | when the rule was set, RFC 3339 UTC with `Z` and whole seconds |
  | `<mark>` | optional, with no spaces or `\|`. It marks the person's message after which the host asked them about this rule, so the host can tell which message is the very next one. A mark that starts with `lift@` is for a question about lifting the rule ([HOST.md H8.6](./HOST.md#8-standing-rules)). Any other mark is for a question about whether they meant an `ask` rule (H8.5). The rest of the mark is the host's own, and another host treats it as opaque |
  | `<words>` | the person's own sentence, on one line, with `"` written as `'`, and at most 300 characters (Unicode code points) |

  A line starts at its first character and ends at LF ([S2.3](#2-layout)). A CR right before the LF isn't part of the line, and no other character, such as U+2028, ends a line. Spaces and tabs may vary around ` | `, after `:`, and after `since` and `asked`. As a regular expression, where `.` is any character but LF, a rule line matches all of:

  ```text
  - (stop|ask):[ \t]*([^|]*?)[ \t]*\|[ \t]*tools:[ \t]*([^|]*?)[ \t]*\|[ \t]*since[ \t]+([^ \t|]+)(?:[ \t]*\|[ \t]*asked[ \t]+([^ \t|]+))?[ \t]*\|[ \t]*"(.*)"[ \t]*
  ```

  A line that starts with `- ` and doesn't match is malformed. Other lines, such as the heading, blank lines, notes and a line that starts with a space, are allowed, and a host ignores them. A host writes each value in the form above. It applies a line that matches even when a value is out of form, such as an uppercase `<what>`, which it reads in lowercase, or a `<time>` that isn't RFC 3339. A line with an empty `<what>` covers only the tools it names. [thou-lint](../tools/README.md) warns on a malformed line and on each value out of form.
- **S11.2** (Reader) `rules.md` is optional. With no file, there are no rules. A host reads `rules.md` even when the store has no `me.md` ([S1.2](#1-location-and-presence)), only to enforce it, as while memory is off (S11.7): deleting `me.md` never lifts a boundary. A `rules.md` that is a symbolic link, isn't a regular file, or isn't UTF-8 holds no rules ([S2.3](#2-layout), [S2.4](#2-layout)). A host SHOULD tell the person, because they may think its rules hold.
- **S11.3** (Reader) A `stop` line and an `ask` line both block what they cover ([HOST.md H8.2](./HOST.md#8-standing-rules)). A host MUST apply every line that matches S11.1, including two lines on the same `<what>`, for example after a hand edit.
- **S11.4** (Reader) The person can edit the file by hand. Deleting a line lifts its rule. A host MUST keep lines it can't parse ([S2.6](#2-layout)). It SHOULD tell the person about a malformed line that starts with `- stop:` or `- ask:`, by its line number, because they may think it still holds. A byte order mark at the start of the file breaks [S2.3](#2-layout), but a host SHOULD still read the rules after it, tell the person about the mark, and keep it when it changes the file.
- **S11.5** (Proposer) A proposal MUST NOT target `rules.md`. A host adds or changes a line only on the person's own words ([HOST.md H8.4](./HOST.md#8-standing-rules)).
- **S11.6** (Steward) A host MUST change `rules.md` with the store lock held, in the steps of [S8.4](#8-writing-safely), and MUST journal each change with the authority `person direct` ([S7.3](#7-journal)). The change says what the rule is about and MUST NOT copy the person's words: "added a standing rule on email", not the sentence. When it sets a rule, a host MUST replace any line on the same `<what>`, so it writes at most one line for each. It MAY leave out of `<tools>` a name too general to stand for one tool, such as `send`. It keeps every other line byte for byte, with its own line ending ([S2.6](#2-layout)). A new line ends in CRLF if the file has any CRLF, and in LF otherwise. If the last line has no line break, the host adds one before the new line.
- **S11.7** (Reader) While memory is off, a host MUST still read `rules.md` to enforce it ([HOST.md H8.2](./HOST.md#8-standing-rules)), and for nothing else. This is an exception to [HOST.md H1.5](./HOST.md#1-mounting), and [S5.6](#5-policyjson) allows it. Turning memory off MUST NOT lift a boundary. While memory is off, a host MUST NOT give the agent the rules at session start (H8.1). When it blocks a call, it tells the agent the rule that blocked it, as H8.2 asks. It MUST NOT change the file: the person changes it by hand, or turns memory on first.

## What this version does not define

- changing or removing text through a proposal (only additions);
- detection of external edits (planned: a file hash in each journal line);
- scope labels inside files (use a separate `ME_HOME` for each scope, such as a work store and a personal store);
- synchronization between devices;
- encrypted ("sealed") files;
- signed decisions;
- rules that end by themselves ("not until Monday") or that cover one recipient ("don't email Sam"). A host holds both as `ask` lines ([HOST.md H8.5](./HOST.md#8-standing-rules)).

[thou-lint](../tools/README.md) checks a store against this format. It checks files, not host behavior. The behavior tests are in [HOST.md](./HOST.md#black-box-conformance).
